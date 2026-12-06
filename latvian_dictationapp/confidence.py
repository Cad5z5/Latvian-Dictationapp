"""Word confidence from whisper.cpp token probabilities.

whisper-server (``response_format=verbose_json``) reports every token of the
recognized text with the probability the model gave it. A word is as reliable as
its least certain token. The text the doctor sees has been through corrections,
diacritic restoration, number formatting and voice commands, so the model's words
are matched to the shown words by aligning the two word sequences.

Thresholds (see docs/ARCHITECTURE.md, "Confidence highlighting"):
  p >= low          normal, no tint
  bad <= p < low    unsure  (light yellow)
  p < bad           likely wrong (light red)
No Qt here, so it is unit tested on its own.
"""
from __future__ import annotations

import difflib
import re

from latvian_dictationapp.textproc import strip_diacritics

_WORD = re.compile(r"[^\W_]+", re.UNICODE)

NORMAL, UNSURE, LIKELY_WRONG = 0, 1, 2
DEFAULT_LOW = 0.45
DEFAULT_BAD = 0.15


def _norm(w: str) -> str:
    return strip_diacritics(w.lower()).replace("�", "")


def words_from_response(data: dict) -> list[tuple[str, float]]:
    """(word, probability) for every word of a verbose_json reply; [] when there are no token data."""
    tokens: list[tuple[str, float]] = []
    for seg in data.get("segments") or []:
        for t in seg.get("words") or []:
            text, p = t.get("word"), t.get("probability")
            if isinstance(text, str) and isinstance(p, (int, float)):
                tokens.append((text, float(p)))
    words: list[tuple[str, float]] = []
    cur, cur_p = "", 1.0
    for text, p in tokens:
        if text.startswith("[") and text.endswith("]"):
            continue  # special tokens such as [_BEG_]
        starts_new = text[:1].isspace()
        has_word = bool(_WORD.search(text))
        if starts_new or not has_word:
            if cur:
                words.append((cur, cur_p))
            cur, cur_p = "", 1.0
        if has_word:
            cur += text.strip()
            cur_p = min(cur_p, p)
    if cur:
        words.append((cur, cur_p))
    # a token word such as "retrolistēze-3" counts as two words, like in the shown text
    return [(sub, p) for w, p in words for sub in _WORD.findall(w)]


def word_probabilities(text: str, start: int, end: int,
                       raw_words: list[tuple[str, float]]) -> list[tuple[int, int, float]]:
    """Match the model's words to the words of text[start:end] (the newly added text).

    Returns (start, end, probability) for every shown word that could be matched.
    Words the model said but that are not shown (voice commands like "punkts") are
    ignored; shown words that came from a rewrite ("trīs komats pieci" -> "3,5")
    get the lowest probability of the words they came from.
    """
    if not raw_words or end <= start:
        return []
    shown = [(m.start() + start, m.end() + start, m.group()) for m in _WORD.finditer(text[start:end])]
    a = [_norm(w) for w, _ in raw_words]
    b = [_norm(w) for _, _, w in shown]
    out: list[tuple[int, int, float]] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out += [(shown[j][0], shown[j][1], raw_words[i][1]) for i, j in zip(range(i1, i2), range(j1, j2))]
        elif op == "replace" and j2 - j1 <= 4 and i2 - i1 <= 6:
            p = min(raw_words[i][1] for i in range(i1, i2))
            out += [(shown[j][0], shown[j][1], p) for j in range(j1, j2)]
    return out


def level(p: float, low: float = DEFAULT_LOW, bad: float = DEFAULT_BAD) -> int:
    if p < bad:
        return LIKELY_WRONG
    if p < low:
        return UNSURE
    return NORMAL


def marks(text: str, start: int, end: int, raw_words: list[tuple[str, float]],
          low: float = DEFAULT_LOW, bad: float = DEFAULT_BAD) -> list[tuple[int, int, int]]:
    """(start, end, level) for the words of text[start:end] that should be tinted."""
    return [(s, e, lv) for s, e, p in word_probabilities(text, start, end, raw_words)
            if (lv := level(p, low, bad)) != NORMAL]
