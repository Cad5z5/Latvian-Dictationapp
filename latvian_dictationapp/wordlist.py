"""The doctor's own word list and correction table, edited from the app.

Both stay plain UTF-8 text files in the user folder (so contributors, packs and
older versions keep working):
  medical_terms_lv.txt   one term per line, "*" in front = given to the model first
  corrections_lv.txt     "heard wrong => correct" per line
The comment block at the top of a file is kept when the app rewrites it.

`correction_offer` decides whether a fix the doctor made is worth a
"Remember this?" question. It is deliberately strict: a saved correction changes
that word in every later dictation, so a typo or a change of meaning must not
end up there.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path

from latvian_dictationapp.textproc import load_corrections, load_vocabulary, strip_diacritics

_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def _header(path: Path) -> list[str]:
    """Leading comment and blank lines of a file."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            break
        out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return out


def _write(path: Path, header: list[str], body: list[str]) -> None:
    lines = header + ([""] if header and body else []) + body
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- terms
def read_terms(path: Path) -> list[tuple[bool, str]]:
    """(important, term) in file order."""
    return load_vocabulary(path)


def write_terms(path: Path, terms: list[tuple[bool, str]]) -> None:
    seen, body = set(), []
    for star, term in terms:
        term = " ".join(term.split())
        if term and term.lower() not in seen:
            seen.add(term.lower())
            body.append(("*" if star else "") + term)
    _write(path, _header(path), body)


def add_term(path: Path, term: str, important: bool = False) -> bool:
    """Append a term unless it is already there. Returns True if added."""
    term = " ".join(term.split())
    terms = read_terms(path)
    if not term or any(t.lower() == term.lower() for _, t in terms):
        return False
    write_terms(path, terms + [(important, term)])
    return True


# ---------------------------------------------------------------- corrections
def read_corrections(path: Path) -> list[tuple[str, str]]:
    return load_corrections(path)


def write_corrections(path: Path, pairs: list[tuple[str, str]]) -> None:
    seen, body = set(), []
    for wrong, right in pairs:
        wrong, right = " ".join(wrong.split()), " ".join(right.split())
        if wrong and "=>" not in wrong and "=>" not in right and wrong.lower() not in seen:
            seen.add(wrong.lower())
            body.append(f"{wrong} => {right}")
    _write(path, _header(path), body)


def add_correction(path: Path, wrong: str, right: str) -> bool:
    """Add or update `wrong => right`. Returns True if the table changed."""
    wrong, right = " ".join(wrong.split()), " ".join(right.split())
    if not wrong or not right or wrong == right:
        return False
    pairs = read_corrections(path)
    for i, (w, r) in enumerate(pairs):
        if w.lower() == wrong.lower():
            if r == right:
                return False
            pairs[i] = (wrong, right)
            break
    else:
        pairs.append((wrong, right))
    write_corrections(path, pairs)
    return True


# ---------------------------------------------------------------- "Remember this?"
@dataclass
class Offer:
    wrong: str
    right: str
    correction: bool   # offer "remember the correction" (else only "add the word to my list")


def correction_offer(old: str, new: str, known_terms: set[str] | None = None) -> Offer | None:
    """Should the app ask "Remember this?" after `old` was replaced by `new`?

    No offer when the edit is not a recognition fix:
      * either side empty, longer than 3 words, or only digits/punctuation
      * only upper/lower case changed
      * the words sound nothing alike ("kreisā" -> "labā" is a change of meaning)
    A correction is only offered for words of 4+ letters, because a saved
    correction of a short word would change that word everywhere.
    """
    old_w, new_w = _WORD.findall(old), _WORD.findall(new)
    if not old_w or not new_w or len(old_w) > 3 or len(new_w) > 3:
        return None
    if all(w.isdigit() for w in old_w + new_w):
        return None
    o, n = " ".join(old_w), " ".join(new_w)
    if o.lower() == n.lower():
        return None
    a, b = strip_diacritics(o.lower()), strip_diacritics(n.lower())
    similar = a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6
    if not similar:
        return None
    correction = len(o.replace(" ", "")) >= 4 and not any(w.isdigit() for w in old_w)
    if not correction and known_terms is not None and n.lower() in known_terms:
        return None  # nothing to learn: the word is already known and a correction is not offered
    return Offer(o, n, correction)
