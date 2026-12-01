"""Confidence highlighting: token probabilities from whisper-server -> tinted words."""
import pytest

from latvian_dictationapp.confidence import LIKELY_WRONG, UNSURE, level, marks, words_from_response
from latvian_dictationapp.engine import EngineError, parse_response
from latvian_dictationapp.textproc import TextProcessor

# Shape of whisper.cpp v1.9.2 whisper-server verbose_json (examples/server/server.cpp):
# segments[].words[] holds one entry per token, multi-byte UTF-8 tokens already merged.
REPLY = {
    "task": "transcribe", "language": "latvian", "duration": 3.0,
    "text": " Plaušu lauki bez sveno idālām izmaiņām.",
    "segments": [{"id": 0, "text": " Plaušu lauki bez sveno idālām izmaiņām.", "tokens": [1, 2, 3],
                  "words": [
                      {"word": " Pla", "probability": 0.99}, {"word": "ušu", "probability": 0.97},
                      {"word": " lauki", "probability": 0.95}, {"word": " bez", "probability": 0.98},
                      {"word": " sven", "probability": 0.30}, {"word": "o", "probability": 0.8},
                      {"word": " id", "probability": 0.10}, {"word": "ālām", "probability": 0.6},
                      {"word": " izmaiņām", "probability": 0.92}, {"word": ".", "probability": 0.5},
                  ], "avg_logprob": -0.2, "no_speech_prob": 0.01}],
}


def test_tokens_become_words_with_lowest_probability():
    assert words_from_response(REPLY) == [
        ("Plaušu", 0.97), ("lauki", 0.95), ("bez", 0.98), ("sveno", 0.30), ("idālām", 0.10), ("izmaiņām", 0.92)]


def test_reply_without_tokens_gives_plain_text():
    t = parse_response({"text": " Sirds ēna normāla. "})
    assert t.text == "Sirds ēna normāla." and t.words == []
    with pytest.raises(EngineError):
        parse_response({"error": "bad audio"})


def test_levels():
    assert level(0.9) == 0 and level(0.3) == UNSURE and level(0.1) == LIKELY_WRONG
    assert level(0.3, low=0.2, bad=0.1) == 0


def test_marks_follow_the_shown_text_after_corrections():
    tp = TextProcessor(corrections=[("sveno idālām", "sfenoidālām")], punctuation_mode="auto")
    words = words_from_response(REPLY)
    before = "Iepriekš. "
    text = tp.apply(REPLY["text"], before)
    assert text == "Iepriekš. Plaušu lauki bez sfenoidālām izmaiņām."
    tints = marks(text, len(before), len(text), words)
    assert [(text[s:e], lv) for s, e, lv in tints] == [("sfenoidālām", LIKELY_WRONG)]


def test_spoken_commands_and_numbers_do_not_shift_tints():
    words = [("izmērs", 0.99), ("trīs", 0.2), ("komats", 0.9), ("pieci", 0.9), ("centimetri", 0.9),
             ("punkts", 0.05), ("cista", 0.3)]
    tp = TextProcessor(punctuation={"punkts": "."}, punctuation_mode="auto")
    text = tp.apply("izmērs trīs komats pieci centimetri punkts cista")
    assert text == "Izmērs 3,5 cm. Cista"
    got = [(text[s:e], lv) for s, e, lv in marks(text, 0, len(text), words)]
    assert ("Cista", UNSURE) in got
    assert all(w != "Izmērs" for w, _ in got)
