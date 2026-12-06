"""Turns raw Whisper output into dictated text.

Pipeline for every recognized chunk:
  1. drop known Whisper hallucinations ("Paldies, ka skatījāties!" on silence ...)
  2. apply the user's correction table (wrong => right)
  3. restore missing Latvian diacritics for vocabulary words
  4. turn spoken commands ("punkts", "jauna rindiņa", "dzēst pēdējo vārdu") into
     punctuation or edit actions
  5. append to the existing text with correct spacing and capitalization

The processor works on plain strings and has no Qt dependency so it can be
unit tested on its own.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from latvian_dictationapp.numbers_lv import normalize_numbers

# Latvian letters with diacritics and their plain forms.
_LV_STRIP = str.maketrans("āčēģīķļņšūžĀČĒĢĪĶĻŅŠŪŽ", "acegiklnsuzACEGIKLNSUZ")

# A "word" is letters/digits, optionally joined by inner hyphens, or a number
# with a decimal separator or a range (3.5 / 3,5 / 2,5-3). Everything else that is not space is
# punctuation produced by the model.
_TOKEN_RE = re.compile(r"\d+(?:[.,–-]\d+)+|[^\W_]+(?:-[^\W_]+)*|[^\w\s]", re.UNICODE)

# Phrases Whisper is known to invent on silence or noise (Latvian + English).
DEFAULT_HALLUCINATIONS = [
    "paldies, ka skatījāties",
    "paldies par skatīšanos",
    "paldies par uzmanību",
    "subtitrus veidoja",
    "subtitri",
    "turpinājums sekos",
    "abonējiet kanālu",
    "thank you for watching",
    "thanks for watching",
    "subtitles by",
    "you",
]

SENTENCE_END = (".", "?", "!")
UNIT_SYMBOLS = {"%", "°"}

# kinds of inserted punctuation
PUNCT, OPEN, CLOSE, JOINER, DASH, NEWLINE = "punct", "open", "close", "joiner", "dash", "newline"


def strip_diacritics(s: str) -> str:
    s = s.translate(_LV_STRIP)
    # any other combining marks
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _kind_for(symbol: str) -> str:
    if symbol.startswith("\n"):
        return NEWLINE
    if symbol in ("(", "["):
        return OPEN
    if symbol in (")", "]"):
        return CLOSE
    if symbol in ("-", "/"):
        return JOINER
    if symbol.strip() in ("–", "—"):
        return DASH
    return PUNCT


@dataclass
class Token:
    kind: str  # "word", "auto" (model punctuation), "cmd" (spoken punctuation), "action"
    text: str
    sub: str = ""  # punctuation kind or action name


@dataclass
class TextProcessor:
    punctuation: dict[str, str] = field(default_factory=dict)
    actions: dict[str, str] = field(default_factory=dict)
    corrections: list[tuple[str, str]] = field(default_factory=list)
    vocabulary: list[str] = field(default_factory=list)
    hallucinations: list[str] = field(default_factory=lambda: list(DEFAULT_HALLUCINATIONS))
    # "auto":   keep the model's punctuation; spoken commands ("punkts") override it
    # "spoken": only spoken commands produce punctuation (model punctuation removed)
    punctuation_mode: str = "auto"
    commands_enabled: bool = True
    numbers_to_digits: bool = True
    templates: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._history: list[str] = []
        self._build()

    # ------------------------------------------------------------------ setup
    def _build(self) -> None:
        self._commands: dict[tuple[str, ...], tuple[str, str]] = {}
        for phrase, symbol in self.punctuation.items():
            self._commands[self._key(phrase)] = ("cmd", symbol)
        for phrase, action in self.actions.items():
            self._commands[self._key(phrase)] = ("action", action.lstrip("@"))
        for phrase, body in self.templates.items():
            if self._key(phrase):
                self._commands[self._key(phrase)] = ("template", body)
        self._max_cmd = max((len(k) for k in self._commands), default=0)

        # "wrong => right" on whole words; a trailing * on both sides keeps the word ending,
        # so one line covers every inflected form ("sveno* => sfeno*")
        self._corr = []
        for wrong, right in self.corrections:
            words = wrong.split()
            stem = words[-1].endswith("*") and right.endswith("*")
            if stem:
                words[-1] = words[-1].rstrip("*")
                right = right.rstrip("*")
            body = r"\s+".join(map(re.escape, words))
            pat = re.compile(r"(?<!\w)" + body + (r"(\w*)" if stem else r"(?!\w)"), re.IGNORECASE | re.UNICODE)
            self._corr.append((pat, right, stem))

        # diacritic restoration map: plain form -> correct form, only if unambiguous
        words: dict[str, set[str]] = {}
        self._known = set()
        self._keep_case = {w.lower(): w for term in self.vocabulary for w in _TOKEN_RE.findall(term)
                           if w[0].isupper()}
        for term in self.vocabulary:
            for w in _TOKEN_RE.findall(term.lower()):
                if not w[0].isalpha():
                    continue
                self._known.add(w)
                words.setdefault(strip_diacritics(w), set()).add(w)
        # Not when the only difference is in the last two letters: Latvian case endings differ there
        # ("mugurkaula" genitive vs "mugurkaulā" locative), so both forms are valid words.
        self._restore = {plain: form for plain, forms in words.items() if len(forms) == 1
                         for form in forms
                         if form != plain and plain not in self._known and form[:-2] != plain[:-2]}

        self._halluc = [self._norm(h) for h in self.hallucinations if h.strip()]

    @staticmethod
    def _key(phrase: str) -> tuple[str, ...]:
        return tuple(w.lower() for w in _TOKEN_RE.findall(phrase) if w[0].isalnum())

    @staticmethod
    def _norm(s: str) -> str:
        return " ".join(w.lower() for w in _TOKEN_RE.findall(s) if w[0].isalnum())

    @classmethod
    def from_files(cls, commands_json: Path | None, corrections_txt: Path | list[Path] | None,
                   vocabulary_txt: Path | list[Path] | None, templates_txt: Path | None = None,
                   **kw) -> TextProcessor:
        punct, actions = {}, {}
        if commands_json and Path(commands_json).exists():
            data = json.loads(Path(commands_json).read_text(encoding="utf-8"))
            punct = data.get("punctuation", {})
            actions = data.get("actions", {})
        return cls(punctuation=punct, actions=actions,
                   corrections=load_corrections_files(corrections_txt),
                   vocabulary=[t for _, t in load_vocabularies(vocabulary_txt)],
                   templates=load_templates(templates_txt), **kw)

    # -------------------------------------------------------------- pipeline
    def is_hallucination(self, raw: str) -> bool:
        n = self._norm(raw)
        if not n:
            return True
        return any(n == h or (len(h) > 8 and n.startswith(h)) for h in self._halluc)

    def correct(self, raw: str) -> str:
        # Whisper sometimes writes a pause as a hyphen: "retrolistēze-3 mm", "protrūzija-foramināli".
        # Latvian words are rarely hyphenated, so split word-number and long lowercase word pairs.
        s = re.sub(r"\b([^\W\d_]{4,})-(?=\d)", r"\1 ", raw)
        s = re.sub(r"\b([^\W\d_A-ZĀČĒĢĪĶĻŅŠŪŽ]{6,})-(?=[^\W\d_A-ZĀČĒĢĪĶĻŅŠŪŽ]{6,}\b)", r"\1 ", s)
        for pat, right, stem in self._corr:
            s = pat.sub((lambda m, r=right: r + m.group(1)) if stem else (lambda m, r=right: r), s)
        if self._restore:
            def fix(m: re.Match) -> str:
                w = m.group(0)
                lw = w.lower()
                if lw in self._known or lw not in self._restore:
                    return w
                good = self._restore[lw]
                if w.isupper() and len(w) > 1:
                    return good.upper()
                if w[0].isupper():
                    return good[0].upper() + good[1:]
                return good
            s = re.sub(r"[^\W\d_]+", fix, s)
        return s

    def tokenize(self, text: str) -> list[Token]:
        raw = [Token("word" if t[0].isalnum() else "auto", t) for t in _TOKEN_RE.findall(text)]
        if not (self.commands_enabled and self._commands):
            return raw
        out: list[Token] = []
        i = 0
        while i < len(raw):
            t = raw[i]
            if t.kind == "word":
                matched = False
                # collect up to _max_cmd following words, skipping model punctuation
                idx, words = [], []
                j = i
                while j < len(raw) and len(words) < self._max_cmd:
                    if raw[j].kind == "word":
                        idx.append(j)
                        words.append(raw[j].text.lower())
                    j += 1
                for n in range(len(words), 0, -1):
                    hit = self._commands.get(tuple(words[:n]))
                    if hit:
                        kind, val = hit
                        # drop model punctuation directly before the command
                        while out and out[-1].kind == "auto" and out[-1].text not in UNIT_SYMBOLS:
                            out.pop()
                        if kind == "cmd":
                            out.append(Token("cmd", val, _kind_for(val)))
                        elif kind == "template":
                            out.append(Token("template", val))
                        else:
                            out.append(Token("action", "", val))
                        i = idx[n - 1] + 1
                        # and directly after it
                        while i < len(raw) and raw[i].kind == "auto" and raw[i].text not in UNIT_SYMBOLS:
                            i += 1
                        matched = True
                        break
                if matched:
                    continue
            out.append(t)
            i += 1
        return out

    def apply(self, raw: str, text: str = "", capitalize_start: bool = True) -> str:
        """Append recognized chunk `raw` to `text` and return the new text."""
        if self.is_hallucination(raw):
            return text
        before = text
        text_in = self.correct(raw.strip())
        if self.numbers_to_digits:
            text_in = normalize_numbers(text_in)
        tokens = self.tokenize(text_in)
        result = text
        cap_next = self._at_sentence_start(result, capitalize_start)
        for tok in tokens:
            if tok.kind == "action":
                result = self._action(tok.sub, result)
                cap_next = self._at_sentence_start(result, capitalize_start)
                continue
            if tok.kind == "template":
                result = self._insert_block(result, tok.text)
                cap_next = self._at_sentence_start(result, True)
                continue
            if tok.kind == "auto" and tok.text in UNIT_SYMBOLS:
                t = result.rstrip(" ")
                result = t + tok.text if tok.text == "°" else t + " " + tok.text
                cap_next = False
                continue
            if tok.kind == "auto":
                if self.punctuation_mode != "auto":
                    continue
                result, cap_next = self._punct(result, tok.text, _kind_for(tok.text), cap_next)
                continue
            if tok.kind == "cmd":
                result, cap_next = self._punct(result, tok.text, tok.sub, cap_next)
                continue
            word = tok.text
            proper = self._keep_case.get(word.lower())
            if proper:
                word = proper
            if cap_next:
                word = word[0].upper() + word[1:]
            elif proper:
                pass
            elif self._is_titlecase(word):
                # the model capitalized after punctuation we removed / at chunk start
                word = word[0].lower() + word[1:]
            result = self._join_word(result, word)
            cap_next = False
        if result != before:
            self._history.append(before)
            del self._history[:-200]
        return result

    def preview(self, raw: str, text: str = "", capitalize_start: bool = True) -> str:
        """Like apply(), for the live preview of a chunk still being spoken: leaves the undo history alone."""
        saved = list(self._history)
        try:
            return self.apply(raw, text, capitalize_start)
        finally:
            self._history = saved

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _is_titlecase(w: str) -> bool:
        return len(w) > 1 and w[0].isupper() and w[1:].islower() and w.isalpha()

    @staticmethod
    def _at_sentence_start(text: str, capitalize_start: bool) -> bool:
        t = text.rstrip(" ")
        if not t:
            return capitalize_start
        return t.endswith(SENTENCE_END) or t.endswith("\n")

    @staticmethod
    def _join_word(text: str, word: str) -> str:
        if not text:
            return word
        last = text[-1]
        if last in " \n(\"[-/" or text.endswith(" – "):
            # opening quote: no space; closing quote already followed by space logic
            if last == '"' and text.count('"') % 2 == 0:
                return text + " " + word
            return text + word
        return text + " " + word

    @staticmethod
    def _insert_block(text: str, block: str) -> str:
        block = block.strip("\n")
        if not text or text.endswith(("\n", " ")):
            return text + block
        return text + " " + block

    def _punct(self, text: str, sym: str, kind: str, cap_next: bool) -> tuple[str, bool]:
        if kind == NEWLINE:
            return text.rstrip(" ") + sym, True
        if kind == DASH:
            return text.rstrip(" ") + " – ", cap_next
        if kind == JOINER:
            return text.rstrip(" ") + sym, cap_next
        if kind == OPEN:
            t = text.rstrip(" ")
            return (t + " " if t and not t.endswith("\n") else t) + sym, cap_next
        if kind == CLOSE:
            return text.rstrip(" ") + sym, cap_next
        if sym == '"':
            if text.count('"') % 2 == 0:  # opening
                t = text.rstrip(" ")
                return (t + " " if t and not t.endswith("\n") else t) + sym, cap_next
            return text.rstrip(" ") + sym, cap_next
        # . , ? ! : ;
        t = text.rstrip(" ")
        if not t:
            return text, cap_next
        if t[-1] in ".,?!:;" and sym in ".,?!:;":
            t = t[:-1]  # replace model/duplicate punctuation
        return t + sym, sym in SENTENCE_END

    def _action(self, name: str, text: str) -> str:
        if name == "delete_last_word":
            t = text.rstrip()
            m = re.search(r"[^\W_]+(?:-[^\W_]+)*[^\w\s]*$", t)
            if m:
                t = t[:m.start()]
            return t.rstrip(" ")
        if name == "delete_last_sentence":
            t = text.rstrip()
            t = t.rstrip(".?!")
            cut = max(t.rfind(c) for c in (".", "?", "!", "\n"))
            if cut < 0:
                return ""
            return t[:cut + 1] + (" " if t[cut] != "\n" else "")
        if name == "undo_last":
            if self._history:
                return self._history.pop()
            return text
        return text

    def reset_history(self) -> None:
        self._history.clear()


# ---------------------------------------------------------------- file loading
def load_vocabulary(path: Path | None) -> list[tuple[bool, str]]:
    """Returns (starred, term) pairs."""
    if not path or not Path(path).exists():
        return []
    out = []
    seen = set()
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        star = line.startswith("*")
        term = line.lstrip("*").strip()
        if term and term.lower() not in seen:
            seen.add(term.lower())
            out.append((star, term))
    return out


def load_vocabularies(paths: Path | list[Path] | None) -> list[tuple[bool, str]]:
    """Merge several vocabulary files; earlier files win on duplicates."""
    if paths is None:
        return []
    if isinstance(paths, (str, Path)):
        paths = [Path(paths)]
    out, seen = [], set()
    for p in paths:
        for star, term in load_vocabulary(p):
            if term.lower() not in seen:
                seen.add(term.lower())
                out.append((star, term))
    return out


def load_templates(path: Path | None) -> dict[str, str]:
    """'## spoken phrase' header lines, followed by the text to insert."""
    if not path or not Path(path).exists():
        return {}
    out: dict[str, str] = {}
    name, body = None, []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("##"):
            if name and "".join(body).strip():
                out[name] = "\n".join(body).strip()
            name, body = line.lstrip("#").strip(), []
        elif line.startswith("#") and name is None:
            continue
        elif name is not None:
            body.append(line.rstrip())
    if name and "".join(body).strip():
        out[name] = "\n".join(body).strip()
    return out


def load_corrections(path: Path | None) -> list[tuple[str, str]]:
    if not path or not Path(path).exists():
        return []
    out = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        wrong, right = (p.strip() for p in line.split("=>", 1))
        if wrong:
            out.append((wrong, right))
    return out


def load_corrections_files(paths: Path | list[Path] | None) -> list[tuple[str, str]]:
    """Several correction tables; earlier files first (the user's own table wins)."""
    if paths is None:
        return []
    if isinstance(paths, (str, Path)):
        paths = [Path(paths)]
    return [c for p in paths for c in load_corrections(p)]


def build_prompt(vocab: list[tuple[bool, str]], max_chars: int = 600, context: str = "") -> str:
    """Whisper's prompt holds ~224 tokens. Latvian costs ~1 token per 2-3 chars,
    so stay around 600 chars: terms related to what is being dictated first (they
    share a word stem with the recent text), then starred terms, then the rest, then
    the tail of what was dictated so far for continuity."""
    tail = context[-160:]
    if len(context) > 160:
        tail = tail.split(" ", 1)[-1]  # start at a whole word
    budget = max_chars - len(tail)
    recent = {w[:6] for w in re.findall(r"[^\W\d_]{5,}", context[-1500:].lower())}

    def related(term: str) -> bool:
        return any(w[:6] in recent for w in re.findall(r"[^\W\d_]{5,}", term.lower()))

    order = [t for star, t in vocab if star and related(t)] + \
            [t for star, t in vocab if not star and related(t)] + \
            [t for star, t in vocab if star and not related(t)] + \
            [t for star, t in vocab if not star and not related(t)]
    parts: list[str] = []
    used = 0
    for term in order:
        if used + len(term) + 2 > budget:
            continue
        parts.append(term)
        used += len(term) + 2
    prompt = ", ".join(parts)
    if prompt:
        prompt += "."
    if tail:
        prompt = (prompt + " " + tail).strip()
    return prompt
