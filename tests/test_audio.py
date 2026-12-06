import numpy as np

from latvian_dictationapp.audio import SAMPLE_RATE, Segmenter


def tone(sec, amp=0.2, f=220):
    t = np.arange(int(SAMPLE_RATE * sec)) / SAMPLE_RATE
    return (amp * np.sin(2 * np.pi * f * t)).astype(np.float32)


def silence(sec, amp=0.001):
    return (np.random.default_rng(0).standard_normal(int(SAMPLE_RATE * sec)) * amp).astype(np.float32)


def run(signal, **kw):
    chunks = []
    seg = Segmenter(on_chunk=chunks.append, **kw)
    for i in range(0, len(signal), 960):  # feed in 60 ms blocks like the recorder
        seg.feed(signal[i:i + 960])
    seg.flush()
    return chunks


def test_splits_at_pauses():
    sig = np.concatenate([silence(1), tone(2), silence(1), tone(1.5), silence(0.3)])
    chunks = run(sig, silence_ms=700)
    audio = [c for c in chunks if c.pcm16]
    assert len(audio) == 2
    assert 2.0 <= audio[0].seconds <= 2.8
    assert chunks[-1].final and not chunks[-1].pcm16


def test_silence_only_produces_no_audio():
    chunks = run(silence(3))
    assert [c for c in chunks if c.pcm16] == []
    assert chunks[-1].final


def test_short_click_ignored():
    sig = np.concatenate([silence(1), tone(0.1), silence(1)])
    assert [c for c in run(sig) if c.pcm16] == []


def test_long_speech_is_split_below_max():
    sig = np.concatenate([tone(30), silence(1)])
    audio = [c for c in run(sig, max_chunk_s=10) if c.pcm16]
    assert len(audio) >= 3
    assert all(c.seconds <= 10.1 for c in audio)
    assert abs(sum(c.seconds for c in audio) - 30) < 1.5


def test_flush_emits_speech_in_progress():
    chunks = run(np.concatenate([silence(0.5), tone(1.2)]))
    audio = [c for c in chunks if c.pcm16]
    assert len(audio) == 1 and audio[0].final


def test_continuous_reading_splits_at_short_pauses():
    # 2.5 s phrases with only 350 ms breaths between them, for 30 s: no 700 ms pause at all
    sig = np.concatenate([np.concatenate([tone(2.5), silence(0.35)]) for _ in range(11)])
    chunks = [c for c in run(sig) if c.pcm16]
    assert len(chunks) >= 3
    assert max(c.seconds for c in chunks) < 9


def test_pause_found_in_noisy_room():
    # background noise loud enough to count as "speech" for the absolute threshold
    noise = silence(30, amp=0.02)
    sig = noise.copy()
    for start in np.arange(0.5, 29, 3.0):
        a = int(start * SAMPLE_RATE)
        sig[a:a + int(2.5 * SAMPLE_RATE)] += tone(2.5, amp=0.3)[: len(sig[a:a + int(2.5 * SAMPLE_RATE)])]
    chunks = [c for c in run(sig) if c.pcm16]
    assert max(c.seconds for c in chunks) < 12


def test_partials_while_speaking_and_unique_seq_across_recordings():
    parts, chunks = [], []
    seg = Segmenter(on_chunk=chunks.append, on_partial=lambda seq, pcm: parts.append((seq, len(pcm))))
    for _ in range(2):  # two recordings
        seg.reset()
        sig = np.concatenate([silence(0.3), tone(3.0), silence(1.0)])
        for i in range(0, len(sig), 960):
            seg.feed(sig[i:i + 960])
        seg.flush()
    assert len(parts) >= 4
    assert parts[1][1] > parts[0][1]  # growing audio of the same chunk
    seqs = [c.seq for c in chunks]
    assert len(seqs) == len(set(seqs))


def test_implausible_short_chunks():
    from latvian_dictationapp.controller import implausible
    assert implausible("Un tās ir mūsu dzīvnieki.", 0.8)
    assert not implausible("Punkts.", 0.5)
    assert not implausible("Bez dinamikas.", 0.9)
    assert not implausible("Deguna starpsiena bez būtiskas deviācijas un vēl daži vārdi", 6.0)


def test_quiet_consonants_do_not_cut_words():
    # loud vowels with 270 ms quiet stretches (like "sf", "š"): one continuous phrase, no cuts
    syll = np.concatenate([tone(0.15, amp=0.3), tone(0.27, amp=0.04, f=3000)])
    sig = np.concatenate([silence(0.5)] + [syll] * 30 + [silence(1)])  # 12.6 s of speech
    audio = [c for c in run(sig, silence_ms=700, max_chunk_s=20) if c.pcm16]
    assert len(audio) == 1, [round(c.seconds, 1) for c in audio]


def test_recorder_keeps_last_recording(tmp_path):
    import wave

    from latvian_dictationapp.audio import Recorder
    rec = Recorder(Segmenter())
    rec.last_audio = tone(1.0)
    assert rec.save_last(tmp_path / "a.wav")
    with wave.open(str(tmp_path / "a.wav")) as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (16000, 1, 16000)
    assert not Recorder(Segmenter()).save_last(tmp_path / "b.wav")


def _rms(a):
    return float(np.sqrt(np.mean(a * a)))


def test_noise_filter_keeps_length_and_clean_speech():
    from latvian_dictationapp.audio import NoiseFilter
    sr = 16000
    t = np.arange(3 * sr) / sr
    tone = (0.3 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    for n in (48000, 1000, 100):
        f = NoiseFilter("gentle")
        assert len(np.concatenate([f.process(tone[:n]), f.flush()])) == n
    f = NoiseFilter("gentle")
    out = np.concatenate([f.process(tone[i:i + 960]) for i in range(0, len(tone), 960)] + [f.flush()])
    assert np.max(np.abs(out[:8000] - tone[:8000])) < 0.05   # speech at the very start is not cut
    assert NoiseFilter("off").process(tone) is tone


def test_noise_filter_removes_hum_and_hiss_but_keeps_fricatives():
    """Background noise down, quiet high-frequency "s"/"š" sounds (word endings) kept."""
    from latvian_dictationapp.audio import NoiseFilter
    sr, rng = 16000, np.random.default_rng(0)
    n = 6 * sr
    noise = (0.01 * rng.standard_normal(n) + 0.05 * np.sin(2 * np.pi * 50 * np.arange(n) / sr)).astype(np.float32)
    speech = np.zeros(n, np.float32)
    tt = np.arange(sr) / sr
    for k in range(2, 6):
        voiced = 0.15 * np.sin(2 * np.pi * 300 * tt) * (tt < 0.6)
        fric = np.convolve(0.02 * rng.standard_normal(sr) * ((tt > 0.6) & (tt < 0.75)), [1, -1], "same")
        speech[k * sr:(k + 1) * sr] += (voiced + fric).astype(np.float32)
    x = speech + noise
    f = NoiseFilter("gentle")
    out = np.concatenate([f.process(x[i:i + 960]) for i in range(0, n, 960)] + [f.flush()])
    assert _rms(out[:2 * sr]) < 0.35 * _rms(x[:2 * sr])          # noise-only part: > 9 dB quieter
    for k in range(2, 6):
        a, b = k * sr + int(0.6 * sr), k * sr + int(0.75 * sr)
        assert 0.8 < _rms(out[a:b]) / _rms(speech[a:b]) < 1.3       # fricative level kept


def test_noise_filter_is_cheap():
    import time

    from latvian_dictationapp.audio import NoiseFilter
    x = np.random.default_rng(1).standard_normal(60 * 16000).astype(np.float32) * 0.05
    f = NoiseFilter("strong")
    t0 = time.perf_counter()
    for i in range(0, len(x), 960):
        f.process(x[i:i + 960])
    assert time.perf_counter() - t0 < 2.0   # 60 s of audio; about 0.1 s on a desktop CPU
def test_quiet_gated_microphone_keeps_all_speech():
    # the doctor's USB headset: speech rms ~0.02, soft sounds ~0.009, and a noise gate that outputs
    # exact zeros between sounds. The noise floor used to climb above the voice and drop 70% of it.
    rng = np.random.default_rng(1)
    z = lambda s: np.zeros(int(SAMPLE_RATE * s), np.float32)  # noqa: E731
    parts = [z(1)]
    for i in range(150):
        parts += [tone(0.15, 0.027 * rng.uniform(0.7, 1.3)), tone(0.12, 0.013 * rng.uniform(0.6, 1.2), 3000),
                  z(0.03 if i % 3 else 0.09)]
        if i % 25 == 24:
            parts.append(z(0.6))
    sig = np.concatenate([*parts, z(1)])
    audio = [c for c in run(sig, max_chunk_s=20) if c.pcm16]
    speech = len(sig) / SAMPLE_RATE - 2 - 5 * 0.6
    assert sum(c.seconds for c in audio) > 0.9 * speech, [round(c.seconds, 1) for c in audio]


def _quiet_headset(scale):
    rng = np.random.default_rng(1)
    z = lambda s: np.zeros(int(SAMPLE_RATE * s), np.float32)  # noqa: E731
    parts = [z(1)]
    for i in range(150):
        parts += [tone(0.15, 0.027 * rng.uniform(0.7, 1.3)), tone(0.12, 0.013 * rng.uniform(0.6, 1.2), 3000),
                  z(0.03 if i % 3 else 0.09)]
        if i % 25 == 24:
            parts.append(z(0.6))
    sig = np.concatenate([*parts, z(1)]) * scale
    return (np.round(sig * 32767) / 32767).astype(np.float32)  # as the 16-bit sound card delivers it


def test_auto_gain_keeps_speech_at_a_quarter_of_the_level():
    from latvian_dictationapp.audio import AutoGain
    sig = _quiet_headset(0.25)
    speech = len(sig) / SAMPLE_RATE - 2 - 5 * 0.6
    agc = AutoGain()
    chunks = []
    seg = Segmenter(on_chunk=chunks.append, max_chunk_s=20)
    for i in range(0, len(sig), 960):
        seg.feed(agc.process(sig[i:i + 960]))
    seg.flush()
    assert sum(c.seconds for c in chunks if c.pcm16) > 0.9 * speech
    assert 4 < agc.gain <= 16


def test_auto_gain_leaves_silence_and_loud_speech_alone():
    from latvian_dictationapp.audio import AutoGain
    agc = AutoGain()
    for _ in range(200):
        agc.process(silence(0.06, amp=0.0005))      # quiet room: no pumping up of noise
    assert agc.gain == 1.0
    loud = tone(0.06, amp=0.9)
    assert np.max(np.abs(agc.process(loud))) <= 0.95 + 1e-6


def test_normalize_pcm16():
    from latvian_dictationapp.audio import normalize_pcm16
    quiet = (tone(1.0, amp=0.01) * 32767).astype("<i2").tobytes()
    out = np.frombuffer(normalize_pcm16(quiet), "<i2").astype(np.float32) / 32768
    assert 0.08 < float(np.sqrt(np.mean(out * out))) < 0.12
    assert normalize_pcm16(b"\0\0" * 100) == b"\0\0" * 100


def test_quiet_gated_microphone_with_auto_gain_and_noise_filter():
    """The doctor's quiet gated headset through the full chain (gain, then the gentle noise filter):
    soft speech must not be lost."""
    from latvian_dictationapp.audio import AutoGain, NoiseFilter
    for scale in (1.0, 0.25):
        sig = _quiet_headset(scale)
        speech = len(sig) / SAMPLE_RATE - 2 - 5 * 0.6
        agc, f, chunks = AutoGain(), NoiseFilter("gentle"), []
        seg = Segmenter(on_chunk=chunks.append, max_chunk_s=20)
        for i in range(0, len(sig), 960):
            out = f.process(agc.process(sig[i:i + 960]))
            if len(out):
                seg.feed(out)
        seg.feed(f.flush())
        seg.flush()
        assert sum(c.seconds for c in chunks if c.pcm16) > 0.9 * speech, scale
