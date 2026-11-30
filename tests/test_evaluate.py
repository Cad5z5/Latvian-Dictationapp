from latvian_dictationapp.evaluate import cer, term_recall, wer


def test_wer_and_cer():
    ref = "Šķembains lūzums ar dislokāciju."
    assert wer(ref, "šķembains lūzums ar dislokāciju") == 0
    assert wer(ref, "šķembains luzums ar dislokāciju") == 0.25
    assert 0 < cer(ref, "šķembains luzums ar dislokāciju") < 0.05


def test_term_recall():
    terms = ["šķembains lūzums", "pneimotorakss", "pleiras izsvīdums"]
    f, p = term_recall("Šķembains lūzums. Pneimotorakss nav.", "skembains lūzums. Pneimotorakss nav.", terms)
    assert (f, p) == (1, 2)
