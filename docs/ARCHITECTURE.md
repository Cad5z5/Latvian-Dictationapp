# Architecture

## Goals and constraints

| Requirement | How it is met |
|---|---|
| Excellent Latvian accuracy, correct diacritics | AiLab `whisper-large-v3-lv-late-cv19` (WER 3.2% Common Voice, 12.8% broadcast media, normalized) + vocabulary prompt + diacritic restoration |
| Fully offline | Model and engine installed locally; the engine listens only on `127.0.0.1`; no network code in the app |
| Under 6 GB VRAM and 12 GB RAM | 8-bit quantized model (1.66 GB) in whisper.cpp; about 2.5 GB VRAM and 1 GB RAM (to be confirmed on the target PC with `--selftest`) |
| Windows 11 + Ubuntu | Python/PySide6 app; prebuilt whisper.cpp CUDA build on Windows, source build on Ubuntu |
| Reference PC | Windows 11, i5-4690K (4 threads, AVX2), 16 GB RAM, GeForce GTX 1660 Ti 6 GB |

## Components

```mermaid
flowchart LR
  mic[Microphone] --> rec[Recorder<br/>sounddevice 16 kHz]
  rec --> seg[Segmenter<br/>pause detection]
  seg -->|chunk audio| jr[(Journal<br/>SQLite + WAV)]
  seg -->|chunk audio| worker[Transcriber thread]
  worker -->|HTTP 127.0.0.1| srv[whisper-server<br/>child process<br/>CUDA / CPU]
  srv -->|raw text| worker
  worker --> tp[TextProcessor<br/>commands, corrections,<br/>diacritics, spacing]
  tp --> ui[Main window<br/>editor]
  ui -->|autosave 2 s| jr
  hk[Global hotkey] --> ctl[Controller]
  ctl --> rec
  ui -->|Insert / hotkey stop| paste[Clipboard + Ctrl+V<br/>into focused app]
```

| Module | Responsibility |
|---|---|
| `engine.py` | Starts `whisper-server` on a random localhost port, waits for `/health`, detects whether a GPU backend is active (from the log), falls back to `--no-gpu` if the GPU start fails, restarts the server once if it crashes mid-request, sends chunks to `/inference`. On Windows the server is put in a Job Object (killed with the app); on Linux it gets `PR_SET_PDEATHSIG`. |
| `audio.py` | `Recorder`: 16 kHz mono capture. `Segmenter`: energy-based voice activity detection with an adaptive noise floor; ends a chunk after a 700 ms pause (300 ms once the chunk is over 5 s, because people reading continuously rarely pause longer), treats frames far below the recent voice level as pauses (noisy rooms), splits speech longer than 20 s at the quietest point, keeps 300 ms pre-roll. Every second of speech it hands the chunk-so-far to the live preview. |
| `textproc.py` | Pure-Python text pipeline (no Qt): hallucination filter, user corrections table, diacritic restoration from the vocabulary, numbers, spoken punctuation, edit commands and templates, spacing and capitalization, Whisper prompt construction. |
| `numbers_lv.py` | Latvian number words and units to report notation ("3,5 cm", "L4-L5"); runs before voice commands so "komats" between numbers is a decimal comma. |
| `journal.py` | SQLite (WAL) session log: editor text every 2 s, chunk audio before recognition, chunk results. Unfinished sessions are offered for recovery at start; audio is deleted as soon as it is recognized. |
| `controller.py` | Owns the engine, recorder, journal and text processor; runs the transcriber thread; exposes Qt signals to the UI. |
| `desktop.py` | Global hotkey and push-to-talk (pynput) and Ctrl+V injection; Wayland fallbacks (`wtype`, `ydotool`, clipboard only). |
| `ui/` | Main window, tray icon, settings, vocabulary editor, history. Latvian UI. |
| `selftest.py` | Headless benchmark: load time, real-time factor, peak VRAM (nvidia-smi) and RAM (psutil) against the limits. |
| `evaluate.py` | `--evaluate`: WER, CER and term recall on a folder of test recordings. |
| `main.py` | Entry point, single instance via `QLocalServer`, `--toggle`, `--selftest`, `--minimized`. |

## Key decisions

**D1. Model: AiLab cv19, q8_0 default, q5_0 optional, no q4.**
AiLab publishes whisper.cpp files for this model (q4_0, q4_1, q4_k, q5_0, q8_0, f16). 8-bit is practically
lossless for Whisper; 4-bit is known to cost accuracy, which matters for a lower-resource language and medical
terms. The medium-size AiLab model (WER 15.9%) is clearly worse and is not used.

**D2. whisper.cpp as a child process (`whisper-server`) rather than Python bindings.**
Uses the official prebuilt Windows CUDA release unchanged (no compiler or CUDA toolkit needed to build the
installer); a GPU driver crash cannot take down the app or lose the dictation; GPU to CPU fallback is a restart
with `-ng`. Cost: one localhost HTTP call per chunk (about 1 ms), negligible next to inference.

**D3. whisper.cpp pinned to v1.9.2.**
The newest release with prebuilt Windows binaries (`whisper-cublas-12.4.0-bin-x64.zip`, which bundles the CUDA
runtime DLLs and CPU backends for every x86 level, including Haswell). Ubuntu builds the same tag from source.
CUDA 12.4 supports the GTX 1660 Ti (Turing, compute capability 7.5).

**D4. Chunked "near-live" recognition.**
Whisper is not a streaming model. Cutting at natural pauses gives text a moment after each phrase, keeps
every request under Whisper's 30 s window, and makes crash recovery per chunk possible. The previous text tail is
passed in the prompt so chunks stay consistent.

**D4b. Live preview (GPU only).**
While a chunk is still being spoken, its audio so far is recognized about once a second and shown in the
editor; the final recognition of the finished chunk replaces it. Previews are never queued (only the newest is
kept) and final chunks always go first, so previews cannot delay the real text. On CPU, recognition is barely
faster than real time, so previews are off there.

**D4d. Quiet microphones: gain before pause detection.**
A real USB headset delivered speech at rms ~0.02 with a noise gate (exact zeros between sounds). Pause detection
needs a usable level, so `audio.AutoGain` raises the signal before the Segmenter: the gain follows the
90th-percentile level of the last 3 s towards rms 0.05, x1..x16, rises slowly only while there is sound,
drops at once before clipping. Each finished chunk is then normalised to rms 0.1 (-20 dBFS, peak 0.95) for the
engine. The raw microphone sound is kept for diagnostics. Measured on that recording (75 words): WER 0% at full,
half and quarter level with gain, versus 1-5%, 9-11% and 60% without. A high-pass filter and spectral noise
suppression were measured too and are not on by default.

**D4c. Never fall behind the speech.**
Each request costs one full 30 s encoder pass, however short the audio, so a slow GPU (GTX 1660 Ti) can fall
behind. Previews therefore use one fast pass (beam 1, no temperature retries) and are switched off when a short
pass takes over 1.5 s after loading or a preview takes over 2.5 s. When a finished chunk is recognised while the
next is already waiting, the waiting ones use the fast pass until the queue is empty. Final chunks time out after
max(45 s, 6 × audio length); a timeout restarts the engine and retries once in fast mode. Every chunk's audio
length, recognition time and queue length is logged, plus nvidia-smi memory and load when it is slow.

**D5. Vocabulary through the prompt plus safe post-processing.**
Whisper's prompt has room for about 224 tokens (about 600 characters): terms sharing a word stem with the last part of the report go first, then starred terms, then the rest. After
recognition only safe fixes are applied: the user's explicit correction table, pack corrections (with `stem*` patterns for inflected forms), and restoring diacritics when a
word matches a vocabulary word exactly except for diacritics that are not in the ending. Fuzzy matching is deliberately not used: Latvian is
highly inflected ("lūzums", "lūzuma", "lūzumu"), and fuzzy matching would "correct" valid word forms.

**D6. Spoken punctuation by default.**
In medical dictation the doctor controls punctuation ("punkts", "komats"). The model's own punctuation is dropped
in this mode to avoid doubling ("lūzums.. "). An "auto" mode keeps both.

**D7. Vocabulary packs.**
The shared project serves any specialty: `data/vocab/<specialty>_lv.txt` packs are selectable in Settings;
a personal list is always added on top. Radiology is the first pack.

**D8. Privacy.**
No telemetry, no update checks, no network sockets except the localhost engine port. Audio is written to disk
only until it is recognized (crash safety) and can be disabled (`keep_audio_until_done`). Finished texts are
kept in a local history of the last 50 dictations in the user profile.

## Memory budget

| Configuration | Model file | Expected VRAM | Expected RAM (app + engine) |
|---|---|---|---|
| q8_0, GPU | 1.66 GB | ~2.3-2.8 GB | ~1 GB |
| q5_0, GPU | 1.08 GB | ~1.7-2.2 GB | ~1 GB |
| q8_0, CPU fallback | 1.66 GB | 0 | ~2.5-3 GB |

Measured 2026-12-01 on an Ubuntu 24.04 PC (RTX 3060 12 GB, 16 threads, whisper.cpp v1.9.2 CUDA build, q8_0,
synthetic 10 s audio):

| Configuration | Load | Speed | VRAM (engine) | RAM peak |
|---|---|---|---|---|
| q8_0, GPU | 2.8 s | 29× real time | 2721 MiB | 597 MiB |
| q8_0, CPU, 4 threads, beam 5 | 1.3 s | 0.7× real time | 0 | 2827 MiB |

CPU threads now default to automatic (all threads up to 4, else threads − 2, at most 8).

Limits: 6 GB VRAM, 12 GB RAM. The reference-PC values are still estimates until measured with `Latvian-Dictationapp --selftest` on the
reference PC; results go into this table.

## Data locations

| | Windows | Ubuntu |
|---|---|---|
| Program | `C:\Program Files\Latvian-Dictationapp\` | `~/.local/opt/Latvian-Dictationapp/` |
| Models | `<program>\models\` | `<program>/models/` |
| User data (settings, personal vocabulary, corrections, journal, logs) | `%APPDATA%\Latvian-Dictationapp\` | `~/.local/share/Latvian-Dictationapp/` |

## Threading

- PortAudio callback thread: copies audio into a queue only.
- Recorder thread: runs the Segmenter, writes chunk audio to the journal, queues jobs.
- Transcriber thread: one job at a time (keeps order, bounds GPU memory), emits a Qt signal.
- GUI thread: text processing, editor, autosave timer, clipboard, paste.
