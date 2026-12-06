"""Spoken Latvian numbers and units -> report notation.

  "trīs komats pieci centimetri"         -> "3,5 cm"
  "trīs reiz divi milimetri"             -> "3 x 2 mm"
  "divi līdz trīs centimetri"            -> "2–3 cm"
  "divdesmit pieci procenti"             -> "25 %"
  "L četri"  / "L4 L5"                   -> "L4" / "L4-L5"
  "divi mezgli"                          -> unchanged (small counts stay as words)

Rules: a group of numbers is written in digits when it has a unit, a decimal,
a multiplication or range, a value of 10 or more, or follows a vertebra letter.
Otherwise the words are left alone, following common report style.
Runs before voice-command handling, so "komats" between two numbers is a
decimal comma, not a spoken comma.
"""
from __future__ import annotations

import re

_UNITS_1_9 = {1: "vien", 2: "div", 3: "trij", 4: "četr", 5: "piec", 6: "seš", 7: "septiņ", 8: "astoņ", 9: "deviņ"}
_ENDINGS = ("i", "as", "u", "iem", "ām", "os", "ās", "s", "a", "am", "ai", "ā")

ONES: dict[str, int] = {"nulle": 0, "nulles": 0, "trīs": 3}
for _v, _stem in _UNITS_1_9.items():
    for _e in _ENDINGS:
        ONES[_stem + _e] = _v
ONES["viens"] = 1
# generated forms that are not real number words
for _w in ("trijs", "trija", "divs", "piecs", "sešs"):
    ONES.pop(_w, None)

_PREFIX = {"div": 2, "trīs": 3, "četr": 4, "piec": 5, "seš": 6, "septiņ": 7, "astoņ": 8, "deviņ": 9}
TEENS = {"desmit": 10, "vienpadsmit": 11}
TEENS.update({p + "padsmit": v + 10 for p, v in _PREFIX.items()})
TENS = {p + "desmit": v * 10 for p, v in _PREFIX.items()}
HUNDREDS = {"simts": 100, "simt": 100, "simtu": 100, "simti": 100, "simtiem": 100}
HUNDREDS.update({p + s: v * 100 for p, v in _PREFIX.items() for s in ("simt", "simts")})
THOUSANDS = {"tūkstotis": 1000, "tūkstoš": 1000, "tūkstoši": 1000, "tūkstošiem": 1000, "tūkstošu": 1000}

UNIT_RE = [
    (re.compile(r"^milimetr\w*$"), "mm"),
    (re.compile(r"^centimetr\w*$"), "cm"),
    (re.compile(r"^mililitr\w*$"), "ml"),
    (re.compile(r"^procent\w*$"), "%"),
    (re.compile(r"^grād\w*$"), "°"),
    (re.compile(r"^(mm|cm|ml|%|°|hu)$"), None),  # already written as a unit
]
VERTEBRA = {"C", "Th", "T", "L", "S"}
MULT = {"reiz", "x", "×", "uz"}
RANGE = {"līdz"}
DECIMAL = {"komats"}

_TOKEN = re.compile(r"\d+(?:[.,–-]\d+)*|[^\W_]+(?:-[^\W_]+)*|[^\w\s]", re.UNICODE)


def _is_numword(w: str) -> bool:
    lw = w.lower()
    return lw in ONES or lw in TEENS or lw in TENS or lw in HUNDREDS or lw in THOUSANDS or w.isdigit()


def parse_number(words: list[str], i: int) -> tuple[int | None, int]:
    """Parse a Latvian cardinal starting at words[i]. Returns (value, words consumed)."""
    total, cur, j = 0, 0, i
    seen = False
    last = None  # magnitude class of the last part, to stop at "divi trīs"
    while j < len(words):
        w = words[j].lower()
        if words[j].isdigit() and not seen:
            return int(words[j]), 1
        if w in THOUSANDS:
            total += (cur or 1) * 1000
            cur, last, seen = 0, "k", True
        elif w in HUNDREDS:
            # "divi simti" = 200, "divsimt" = 200
            if HUNDREDS[w] == 100 and cur and last == "1":
                cur = cur * 100
            elif last in (None, "k"):
                cur += HUNDREDS[w]
            else:
                break
            last, seen = "100", True
        elif w in TENS or w in TEENS:
            if last in (None, "k", "100"):
                cur += TENS.get(w) or TEENS[w]
                last = "10" if w in TENS else "teen"
                seen = True
            else:
                break
        elif w in ONES:
            if last in (None, "k", "100", "10"):
                cur += ONES[w]
                last, seen = "1", True
            else:
                break
        else:
            break
        j += 1
    if not seen:
        return None, 0
    return total + cur, j - i


def _unit(word: str) -> str | None:
    lw = word.lower()
    for pat, sym in UNIT_RE:
        if pat.match(lw):
            return sym or word
    return None


_LEVELS = [f"C{i}" for i in range(1, 8)] + [f"Th{i}" for i in range(1, 13)] + \
    [f"L{i}" for i in range(1, 6)] + [f"S{i}" for i in range(1, 6)]


def _adjacent(a: str, b: str) -> bool:
    a, b = re.sub(r"^T(?=\d)", "Th", a), re.sub(r"^T(?=\d)", "Th", b)
    return a in _LEVELS and b in _LEVELS and _LEVELS.index(b) == _LEVELS.index(a) + 1


def _join_levels(out: list[str]) -> list[str]:
    """'L1 līdz L2 līmenī' -> 'L1-L2 līmenī' for neighbouring levels (a disc level), but not
    'no Th12 līdz S3' (an examined range)."""
    res: list[str] = []
    i = 0
    while i < len(out):
        if (i + 2 < len(out) and out[i + 1].lower() == "līdz" and _adjacent(out[i], out[i + 2])
                and not (res and res[-1].lower() == "no")):
            res.append(out[i] + "-" + out[i + 2])
            i += 3
            continue
        res.append(out[i])
        i += 1
    return res


def normalize_numbers(text: str) -> str:
    toks = _TOKEN.findall(text)
    out: list[str] = []
    i = 0
    while i < len(toks):
        t = toks[i]
        # "TH12", "th12", "Th 12" -> "Th12"
        m = re.fullmatch(r"(?i)(th)(\d+)", t)
        if m:
            t = toks[i] = "Th" + m.group(2)
        elif t.lower() == "th" and t != "Th":
            t = toks[i] = "Th"
        # vertebra: "L" + number
        if t in VERTEBRA and i + 1 < len(toks):
            v, n = parse_number(toks, i + 1)
            if v is not None and 0 < v < 30:
                label = f"{t}{v}"
                if out and re.fullmatch(r"(C|Th|T|L|S)\d+", out[-1]):
                    out[-1] = out[-1] + "-" + label
                else:
                    out.append(label)
                i += 1 + n
                continue
        if re.fullmatch(r"(C|Th|T|L|S)\d+", t) and out and re.fullmatch(r"(C|Th|T|L|S)\d+", out[-1]):
            out[-1] = out[-1] + "-" + t
            i += 1
            continue

        v, n = parse_number(toks, i) if not re.fullmatch(r"\d+[.,]\d+", t) else (t, 1)
        if v is None:
            out.append(t)
            i += 1
            continue
        # build a group: number (connector number)* [unit]
        parts = [str(v)]
        big = isinstance(v, int) and v >= 10
        forced = isinstance(v, str)
        j = i + n
        while j < len(toks):
            c = toks[j].lower()
            if c in DECIMAL | MULT | RANGE and j + 1 < len(toks):
                if c in DECIMAL and toks[j + 1].isdigit():
                    frac, m = toks[j + 1], 1
                elif c in DECIMAL:
                    # read the decimal digits as spoken: "divdesmit pieci" -> 25
                    fv, m = parse_number(toks, j + 1)
                    frac = None if fv is None else str(fv)
                else:
                    fv, m = (int(toks[j + 1]), 1) if toks[j + 1].isdigit() else parse_number(toks, j + 1)
                    frac = None if fv is None else str(fv)
                if frac is None:
                    break
                if c in DECIMAL:
                    parts[-1] = f"{parts[-1]},{frac}"
                else:
                    parts += ["x" if c in MULT else "–", frac]
                    big = big or int(re.sub(r"\D.*", "", frac) or 0) >= 10
                forced = True
                j += 1 + m
                continue
            break
        unit = _unit(toks[j]) if j < len(toks) else None
        if unit or forced or big:
            group = " ".join(parts).replace(" – ", "–")
            out.append(group)
            if unit:
                out.append(unit)
                j += 1
            i = j
        else:
            out.extend(toks[i:i + n])
            i += n
    return " ".join(_join_levels(out))
