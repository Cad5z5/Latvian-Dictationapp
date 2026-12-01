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


def test_confidence_calibration_table():
    from latvian_dictationapp.evaluate import _word_samples, calibration, wrong_flags
    ref, hyp = "Cista kreisajā nierē.", "Cista kreisā nierē."
    assert wrong_flags(ref, hyp) == [False, True, False]
    samples = _word_samples(hyp, [(0, 5, 0.9), (6, 12, 0.1), (13, 18, 0.5)], wrong_flags(ref, hyp))
    assert samples == [(0.9, False), (0.1, True), (0.5, False)]
    table = calibration(samples)
    assert "| p < 0.15 | 1/3 | 100% | 100% |" in table


def test_evaluate_noise_filter_keeps_length():
    import numpy as np

    from latvian_dictationapp.evaluate import apply_noise_filter
    pcm = (np.random.default_rng(0).standard_normal(16000) * 1000).astype("<i2").tobytes()
    assert len(apply_noise_filter(pcm, "gentle")) == len(pcm)
