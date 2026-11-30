import pytest

from latvian_dictationapp.numbers_lv import normalize_numbers, parse_number
from latvian_dictationapp.textproc import TextProcessor


@pytest.mark.parametrize("words,value", [
    ("trīs", 3), ("divdesmit pieci", 25), ("simts divdesmit", 120), ("divi simti", 200),
    ("divsimt trīspadsmit", 213), ("trīs tūkstoši pieci simti", 3500), ("vienpadsmit", 11),
    ("deviņdesmit deviņi", 99), ("nulle", 0), ("četrām", 4),
])
def test_parse_number(words, value):
    v, n = parse_number(words.split(), 0)
    assert v == value and n == len(words.split())


def test_two_separate_numbers_are_not_glued():
    assert parse_number(["divi", "trīs"], 0) == (2, 1)


@pytest.mark.parametrize("spoken,written", [
    ("izmērs trīs komats pieci centimetri", "izmērs 3,5 cm"),
    ("mezgls trīs reiz divi milimetri", "mezgls 3 x 2 mm"),
    ("divi līdz trīs centimetri", "2–3 cm"),
    ("divdesmit pieci procenti", "25 %"),
    ("nulle komats septiņi centimetri", "0,7 cm"),
    ("divi komats divdesmit pieci cm", "2,25 cm"),
    ("3 komats 5 centimetri", "3,5 cm"),
    ("L četri", "L4"),
    ("L4 L5", "L4-L5"),
    ("Th divpadsmit", "Th12"),
    ("divi mezgli", "divi mezgli"),
    ("vienā pusē", "vienā pusē"),
    ("četrdesmit gadus vecs", "40 gadus vecs"),
])
def test_normalize(spoken, written):
    assert normalize_numbers(spoken) == written


def test_in_pipeline_with_commands():
    tp = TextProcessor(punctuation={"komats": ",", "punkts": "."})
    t = tp.apply("Kreisās plaušas augšējā daivā mezgls trīs komats pieci reiz divi centimetri punkts "
                 "diska protrūzija L četri L pieci komats sašaurinājums divdesmit procenti punkts")
    assert t == ("Kreisās plaušas augšējā daivā mezgls 3,5 x 2 cm. "
                 "Diska protrūzija L4-L5, sašaurinājums 20 %.")


def test_degrees_attach():
    tp = TextProcessor()
    assert tp.apply("leņķis trīsdesmit grādi") == "Leņķis 30°"


def test_numbers_can_be_disabled():
    tp = TextProcessor(numbers_to_digits=False)
    assert tp.apply("trīs centimetri") == "Trīs centimetri"
