from pathlib import Path

import pytest

from latvian_dictationapp.textproc import TextProcessor, build_prompt, load_vocabulary, strip_diacritics

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def tp():
    return TextProcessor.from_files(DATA / "voice_commands_lv.json", DATA / "corrections_lv.txt",
                                    DATA / "vocab" / "radiology_lv.txt", punctuation_mode="spoken")


def test_spoken_punctuation_and_capitals(tp):
    out = tp.apply("plaušu lauki bez svaigām infiltratīvām izmaiņām punkts sirds ēna normas robežās punkts")
    assert out == "Plaušu lauki bez svaigām infiltratīvām izmaiņām. Sirds ēna normas robežās."


def test_model_punctuation_removed_in_spoken_mode(tp):
    out = tp.apply("Šķembains lūzums. Komats bez dislokācijas, punkts.")
    assert out == "Šķembains lūzums, bez dislokācijas."


def test_model_punctuation_kept_in_auto_mode():
    tp = TextProcessor(punctuation={"punkts": "."}, punctuation_mode="auto")
    assert tp.apply("Mīkstie audi, bez izmaiņām.") == "Mīkstie audi, bez izmaiņām."


def test_new_line_and_paragraph(tp):
    out = tp.apply("Atradne jauna rindiņa labā plauša bez izmaiņām punkts jauna rindkopa secinājums kols norma")
    assert out == "Atradne\nLabā plauša bez izmaiņām.\n\nSecinājums: norma"


def test_chunks_join_with_spacing_and_case(tp):
    t = tp.apply("Spondiloze")
    t = tp.apply("Ar osteofītiem komats", t)
    t = tp.apply("Diska protrūzija punkts", t)
    assert t == "Spondiloze ar osteofītiem, diska protrūzija."


def test_diacritic_restoration(tp):
    assert tp.apply("skembains luzums") == "Šķembains lūzums"
    # words not in the vocabulary are left alone
    assert tp.apply("lapa") == "Lapa"


def test_corrections_table():
    tp = TextProcessor(corrections=[("medi astinums", "mediastinums")])
    assert tp.apply("medi astinums nepaplašināts") == "Mediastinums nepaplašināts"


def test_actions(tp):
    t = tp.apply("labās plaušas augšējā daiva punkts kreisā plauša")
    t = tp.apply("dzēst pēdējo vārdu", t)
    assert t == "Labās plaušas augšējā daiva. Kreisā"
    t = tp.apply("dzēst pēdējo teikumu", t)
    assert t == "Labās plaušas augšējā daiva. "
    t2 = tp.apply("mīkstie audi bez izmaiņām", t)
    assert t2 == "Labās plaušas augšējā daiva. Mīkstie audi bez izmaiņām"
    assert tp.apply("atsaukt", t2) == t


def test_brackets_dash_and_numbers(tp):
    t = tp.apply("izmērs 3,5 cm atvērt iekavas iepriekš 2.8 cm aizvērt iekavas punkts")
    assert t == "Izmērs 3,5 cm (iepriekš 2.8 cm)."
    t = tp.apply("L4 defise L5 domuzīme diska trūce")
    assert t == "L4-L5 – diska trūce"


def test_hallucinations_dropped(tp):
    assert tp.apply("Paldies, ka skatījāties!", "Teksts.") == "Teksts."
    assert tp.apply("", "Teksts.") == "Teksts."


def test_strip_diacritics():
    assert strip_diacritics("ģķļņšžāēīū") == "gklnszaeiu"


def test_prompt_budget_and_priority():
    vocab = load_vocabulary(DATA / "vocab" / "radiology_lv.txt")
    p = build_prompt(vocab, max_chars=600, context="Teksts ir šeit")
    assert len(p) <= 640
    assert p.startswith("šķembains lūzums")  # starred first
    assert p.endswith("Teksts ir šeit")


def test_packs_merge_personal_first(tmp_path):
    from latvian_dictationapp.textproc import load_vocabularies
    mine = tmp_path / "mine.txt"
    mine.write_text("*mans termins\nšķembains lūzums\n", encoding="utf-8")
    v = load_vocabularies([mine, DATA / "vocab" / "radiology_lv.txt"])
    assert v[0] == (True, "mans termins")
    assert sum(1 for _, t in v if t == "šķembains lūzums") == 1


def test_full_chest_xray_report(tp):
    """Example report from the project owner, dictated with spoken punctuation."""
    t = tp.apply("plaušu lauki bez svaigām infiltratīvām izmaiņām punkts pleiras izsvīdums netiek konstatēts punkts")
    t = tp.apply("pneimotorakss netiek konstatēts punkts", t)
    t = tp.apply("secinājums kols akūtas radioloģiskas patoloģijas pazīmes nekonstatē punkts jauna rindkopa", t)
    t = tp.apply("bez būtiskas dinamikas salīdzinājumā ar iepriekšējo izmeklējumu punkts jauna rindkopa", t)
    t = tp.apply("radioloģiska aina stabila punkts", t)
    assert t == ("Plaušu lauki bez svaigām infiltratīvām izmaiņām. Pleiras izsvīdums netiek konstatēts. "
                 "Pneimotorakss netiek konstatēts. Secinājums: akūtas radioloģiskas patoloģijas pazīmes nekonstatē."
                 "\n\nBez būtiskas dinamikas salīdzinājumā ar iepriekšējo izmeklējumu.\n\nRadioloģiska aina stabila.")


def test_model_capitals_and_missing_diacritics_in_report(tp):
    # Whisper output with its own punctuation and capitals, some diacritics lost
    t = tp.apply("Encefalomalacija, periventrikulars. Punkts. Glioze. Hidronefroze nav. Punkts.")
    assert t == "Encefalomalācija periventrikulārs. Glioze hidronefroze nav."
    # restoration needs the exact word form: other inflections are left as recognized
    assert tp.apply("periventrikulara") == "Periventrikulara"


def test_templates_by_voice():
    from latvian_dictationapp.textproc import load_templates
    tpl = load_templates(DATA / "templates_lv.txt")
    assert "veidne krūškurvis norma" in tpl
    tp = TextProcessor.from_files(DATA / "voice_commands_lv.json", None, DATA / "vocab" / "radiology_lv.txt",
                                  DATA / "templates_lv.txt")
    t = tp.apply("Krūškurvja rentgenogramma kols jauna rindiņa veidne krūškurvis norma")
    assert t.startswith("Krūškurvja rentgenogramma:\nPlaušu lauki bez svaigām infiltratīvām izmaiņām.")
    assert t.endswith("Secinājums: akūtas radioloģiskas patoloģijas pazīmes nekonstatē.")
    t = tp.apply("jauna rindkopa Veidne, bez dinamikas.", t)
    assert t.endswith("\n\nBez būtiskas dinamikas salīdzinājumā ar iepriekšējo izmeklējumu. Radioloģiska aina stabila.")


def test_prompt_prefers_terms_related_to_the_report():
    vocab = load_vocabulary(DATA / "vocab" / "radiology_lv.txt")
    p = build_prompt(vocab, context="Abpusēji augšžokļa dobumi pneimatizēti. Sfenoidālie dobumi brīvi.")
    assert p.startswith("sfenoidālie dobumi")
    assert "augšžokļa dobumi" in p


@pytest.fixture
def auto():
    return TextProcessor.from_files(DATA / "voice_commands_lv.json",
                                    [DATA / "corrections_lv.txt", DATA / "vocab" / "radiology_lv.corrections.txt"],
                                    DATA / "vocab" / "radiology_lv.txt")


def test_auto_punctuation_is_default_and_keeps_model_punctuation(auto):
    t = auto.apply("Encefalomalacija, periventrikulars. Glioze. Hidronefroze nav punkts")
    assert t == "Encefalomalācija, periventrikulārs. Glioze. Hidronefroze nav."


def test_radiology_pack_corrections(auto):
    raw = ("Abpusēji procesus un cinatus. Svenoidālie dobumi pneimatizēti, svenoetmoidālais recess brīvs. "
           "Augšokļa dobumi. Olfakti faktorās bedres asimetriskas dēļ krista gali deviācijas. "
           "Ct mugurkaulu jostas daļai no TH12 līdz S3 līmenim. Neliela šmorļa trūce. "
           "Starp skriemeļu atveres brīvas. L2 retro listēze 3 mm. Dzelteno saišu hipertrūzija trofijas. Spondilartrozes dēļ.")
    assert auto.apply(raw) == (
        "Abpusēji processus uncinatus. Sfenoidālie dobumi pneimatizēti, sfenoetmoidālais recess brīvs. "
        "Augšžokļa dobumi. Olfaktorās bedres asimetriskas dēļ crista galli deviācijas. "
        "CT mugurkaula jostas daļai no Th12 līdz S3 līmenim. Neliela Šmorļa trūce. "
        "Starpskriemeļu atveres brīvas. L2 retrolistēze 3 mm. Dzelteno saišu hipertrofijas. Spondiloartrozes dēļ.")


def test_number_ranges_keep_their_hyphen(tp):
    assert tp.apply("izvelvējums līdz 2,5-3 mm") == "Izvelvējums līdz 2,5-3 mm"


def test_second_test_fixes(auto):
    raw = ("Deguna starp siena. Sfenoetmoidālais sreces brīvs, krista gala deviācijas. L1 līdz L2 līmenī. "
           "No Th12 līdz S3 līmenim. L2 retrolistēze-3 mm. Diska pseidoprotrūzija-dorsāli, protorūzija-foramināli, "
           "izteiktā kreisajā pusē, spondyloartrozes dēļ.")
    assert auto.apply(raw) == (
        "Deguna starpsiena. Sfenoetmoidālais recess brīvs, crista galli deviācijas. L1-L2 līmenī. "
        "No Th12 līdz S3 līmenim. L2 retrolistēze 3 mm. Diska pseidoprotrūzija dorsāli, protrūzija foramināli, "
        "izteiktāk kreisajā pusē, spondiloartrozes dēļ.")
