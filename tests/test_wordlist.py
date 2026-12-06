from latvian_dictationapp import wordlist
from latvian_dictationapp.textproc import load_corrections


def test_terms_keep_header_and_skip_duplicates(tmp_path):
    p = tmp_path / "terms.txt"
    p.write_text("# Mana vārdnīca\n# comment\n\n*pneimotorakss\nmediastīns\n", encoding="utf-8")
    assert wordlist.add_term(p, "  processus   uncinatus ")
    assert not wordlist.add_term(p, "Mediastīns")
    assert p.read_text(encoding="utf-8") == ("# Mana vārdnīca\n# comment\n\n*pneimotorakss\nmediastīns\n"
                                             "processus uncinatus\n")
    assert wordlist.read_terms(p)[0] == (True, "pneimotorakss")


def test_corrections_add_and_update(tmp_path):
    p = tmp_path / "corr.txt"
    p.write_text("# Labojumu tabula\n", encoding="utf-8")
    assert wordlist.add_correction(p, "sveno", "sfeno")
    assert not wordlist.add_correction(p, "sveno", "sfeno")
    assert wordlist.add_correction(p, "Sveno", "sfēno")
    assert load_corrections(p) == [("Sveno", "sfēno")]
    assert p.read_text(encoding="utf-8").startswith("# Labojumu tabula\n")
    wordlist.write_corrections(p, [("a => b", "c"), ("", "x"), ("medi astinums", "mediastinums")])
    assert load_corrections(p) == [("medi astinums", "mediastinums")]


def test_remember_offer_only_for_recognition_fixes():
    o = wordlist.correction_offer("sveno", "sfeno")
    assert o and o.correction and (o.wrong, o.right) == ("sveno", "sfeno")
    assert wordlist.correction_offer("mugurkaula", "mugurkaulā").correction       # diacritics
    assert wordlist.correction_offer("kreisā", "labā") is None                     # change of meaning
    assert wordlist.correction_offer("Plaušu", "plaušu") is None                   # only case
    assert wordlist.correction_offer("3", "4") is None                             # numbers
    assert wordlist.correction_offer("viens divi trīs četri", "x") is None         # too long
    assert wordlist.correction_offer("", "sfeno") is None
    short = wordlist.correction_offer("ar", "ār")
    assert short is not None and not short.correction                             # short word: no rule
    assert wordlist.correction_offer("ar", "ār", known_terms={"ār"}) is None
    assert wordlist.correction_offer("sveno.", "sfeno,").right == "sfeno"
