"""Accuracy evaluation on a folder of test recordings.

  Latvian-Dictationapp --evaluate FOLDER [--q5] [--cpu] [--noise-filter off|gentle|strong] [--out report.md]

--noise-filter runs the recordings through the app's microphone noise filter first (default: off, the
recordings as they are). Run once with "off" and once with "gentle" to see whether the filter helps.

FOLDER holds pairs:  case1.wav + case1.txt  (16 kHz mono WAV, reference text in UTF-8).
The reference is written as the final report should look ("Plaušu lauki ... nekonstatē.").
Speak punctuation commands in the recording as you normally would.

Reports per case and overall:
  WER   word error rate after lowercasing and removing punctuation
  CER   character error rate (shows diacritic errors: "lūzums" vs "luzums" is 1 char)
  terms share of vocabulary terms in the reference that appear in the output
and a confidence calibration table: for each probability threshold, how many shown
words would be tinted and how many of those really were wrong (precision), and how
many of the wrong words would be tinted (recall). Use it to tune
confidence_low / confidence_bad in settings.json.
Never put real patient recordings in the repository.
"""
from __future__ import annotations

import difflib
import re
import sys
import time
import wave
from pathlib import Path

from latvian_dictationapp import confidence, config
from latvian_dictationapp.engine import WhisperServerEngine
from latvian_dictationapp.textproc import TextProcessor, build_prompt, load_vocabularies


def _words(s: str) -> list[str]:
    return re.findall(r"\d+(?:[.,]\d+)*|[^\W_]+", s.lower())


def edit_distance(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(ref: str, hyp: str) -> float:
    r = _words(ref)
    return edit_distance(r, _words(hyp)) / max(len(r), 1)


def cer(ref: str, hyp: str) -> float:
    r = " ".join(_words(ref))
    return edit_distance(list(r), list(" ".join(_words(hyp)))) / max(len(r), 1)


def term_recall(ref: str, hyp: str, terms: list[str]) -> tuple[int, int]:
    r, h = " ".join(_words(ref)), " ".join(_words(hyp))
    present = [t for t in terms if " ".join(_words(t)) and f" {' '.join(_words(t))} " in f" {r} "]
    found = [t for t in present if f" {' '.join(_words(t))} " in f" {h} "]
    return len(found), len(present)


THRESHOLDS = (0.05, 0.1, 0.15, 0.2, 0.3, 0.45, 0.6)


def wrong_flags(ref: str, hyp: str) -> list[bool]:
    """For every word of `hyp` (as _words splits it): True if it does not match the reference."""
    r, h = _words(ref), _words(hyp)
    bad = [True] * len(h)
    for a, b, n in difflib.SequenceMatcher(None, r, h, autojunk=False).get_matching_blocks():
        for k in range(n):
            bad[b + k] = False
    return bad


def calibration(samples: list[tuple[float, bool]]) -> list[str]:
    """samples: (probability, wrong) per shown word -> markdown table lines."""
    total_wrong = sum(w for _, w in samples)
    lines = ["| Threshold | Words tinted | Of those wrong | Wrong words caught |", "|---|---|---|---|"]
    for t in THRESHOLDS:
        flagged = [w for p, w in samples if p < t]
        prec = sum(flagged) / len(flagged) if flagged else 0.0
        rec = sum(flagged) / total_wrong if total_wrong else 0.0
        lines.append(f"| p < {t:.2f} | {len(flagged)}/{len(samples)} | {prec:.0%} | {rec:.0%} |")
    return lines


def _word_samples(text: str, spans: list[tuple[int, int, float]], wrong: list[bool]) -> list[tuple[float, bool]]:
    starts = {m.start(): i for i, m in enumerate(re.finditer(r"\d+(?:[.,]\d+)*|[^\W_]+", text.lower()))}
    return [(p, wrong[starts[s]]) for s, _e, p in spans if s in starts and starts[s] < len(wrong)]


def apply_noise_filter(pcm16: bytes, mode: str) -> bytes:
    """The app's microphone noise filter applied to a recording, in 60 ms blocks like the microphone."""
    import numpy as np

    from latvian_dictationapp.audio import NoiseFilter
    x = np.frombuffer(pcm16, "<i2").astype(np.float32) / 32768
    f = NoiseFilter(mode)
    y = np.concatenate([f.process(x[i:i + 960]) for i in range(0, len(x), 960)] + [f.flush()])
    return (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()


def run(argv: list[str]) -> int:
    folder = next((Path(a) for i, a in enumerate(argv) if not a.startswith("-")
                   and (i == 0 or argv[i - 1] not in ("--out", "--noise-filter"))), None)
    if not folder or not folder.is_dir():
        print(__doc__)
        return 2
    out_path = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    nf = argv[argv.index("--noise-filter") + 1] if "--noise-filter" in argv else "off"
    s = config.Settings.load()
    quant = "q5_0" if "--q5" in argv else s.model
    server, model = config.find_server_binary(), config.find_model(quant)
    if not server or not model:
        print(f"missing: server={server} model={model}")
        return 2
    packs = config.vocab_packs()
    files = [config.user_file("medical_terms_lv.txt")] + [packs[n] for n in s.vocab_packs if n in packs]
    vocab = load_vocabularies(files)
    terms = [t for _, t in vocab]
    eng = WhisperServerEngine(server, model, use_gpu="--cpu" not in argv and s.use_gpu, threads=s.threads,
                              beam_size=s.beam_size)
    device = eng.start()
    rows, tw, te, tc, tce, tf, tp_ = [], 0, 0, 0, 0, 0, 0
    samples: list[tuple[float, bool]] = []
    try:
        for wav in sorted(folder.glob("*.wav")):
            ref_file = wav.with_suffix(".txt")
            if not ref_file.exists():
                continue
            ref = ref_file.read_text(encoding="utf-8").strip()
            with wave.open(str(wav), "rb") as w:
                if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
                    print(f"skip {wav.name}: needs 16 kHz mono 16-bit")
                    continue
                pcm = w.readframes(w.getnframes())
            if nf != "off":
                pcm = apply_noise_filter(pcm, nf)
                secs = w.getnframes() / 16000
            tp = TextProcessor.from_files(config.user_file("voice_commands_lv.json"),
                                          config.user_file("corrections_lv.txt"), files,
                                          config.user_file("templates_lv.txt"))
            text, t0 = "", time.perf_counter()
            # 25 s pieces, like the app's chunker
            step = 25 * 16000 * 2
            spans: list[tuple[int, int, float]] = []
            for k in range(0, len(pcm), step):
                tr = eng.transcribe_detailed(pcm[k:k + step], build_prompt(vocab, context=text))
                before, text = text, tp.apply(tr.text, text)
                start = next((i for i, (x, y) in enumerate(zip(before, text)) if x != y), min(len(before), len(text)))
                spans += confidence.word_probabilities(text, start, len(text), tr.words)
            samples += _word_samples(text, spans, wrong_flags(ref, text))
            dt = time.perf_counter() - t0
            rw, rc = _words(ref), " ".join(_words(ref))
            e_w = edit_distance(rw, _words(text))
            e_c = edit_distance(list(rc), list(" ".join(_words(text))))
            f, p = term_recall(ref, text, terms)
            tw, te, tc, tce, tf, tp_ = tw + len(rw), te + e_w, tc + len(rc), tce + e_c, tf + f, tp_ + p
            rows.append((wav.stem, secs, dt, e_w / max(len(rw), 1), e_c / max(len(rc), 1), f, p, ref, text))
            print(f"{wav.stem}: WER {e_w / max(len(rw), 1):.1%}  CER {e_c / max(len(rc), 1):.1%}  terms {f}/{p}")
    finally:
        eng.stop()
    if not rows:
        print("no .wav + .txt pairs found")
        return 2
    lines = [f"# Evaluation: {model.name} on {device}, noise filter {nf}", "",
             f"Overall: **WER {te / max(tw, 1):.1%}**, CER {tce / max(tc, 1):.1%}, "
             f"vocabulary terms recognized {tf}/{tp_}", "",
             "| Case | Audio s | Time s | WER | CER | Terms |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {a:.0f} | {t:.1f} | {w:.1%} | {c:.1%} | {f}/{p} |" for n, a, t, w, c, f, p, _, _ in rows]
    if samples:
        lines += ["", "## Confidence calibration", "",
                  f"Current settings: unsure below {s.confidence_low:.2f} (yellow), "
                  f"likely wrong below {s.confidence_bad:.2f} (red).", ""]
        lines += calibration(samples)
    lines += ["", "## Differences", ""]
    for n, *_rest, ref, hyp in rows:
        lines += [f"### {n}", "", f"- reference: {ref}", f"- output: {hyp}", ""]
    report = "\n".join(lines)
    print("\n" + report.split("## Differences")[0])
    if out_path:
        out_path.write_text(report, encoding="utf-8")
        print(f"written {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
