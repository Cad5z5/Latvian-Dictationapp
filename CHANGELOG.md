# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/), versions follow
[Semantic Versioning](https://semver.org/).

## [0.1.2] - 2026-12-06

### Added
- Automatic gain for quiet microphones, before pause detection (x1 to x16, slow, never raises silence,
  instantly lowered before clipping), and each phrase is brought to the same loudness for the speech engine.
  Measured on a real quiet USB headset recording, also at half and a quarter of its level: word error rate
  went from 1-5% / 9-11% / 60% to 0% at all three levels. Settings: *Automātiski pastiprināt klusu mikrofonu*.
  Tested and left out: an 80 Hz high-pass (no gain on a noise-gated headset) and spectral noise suppression
  (slightly worse on that headset).

## [0.1.1] - 2026-12-06

### Added (usability)
- Microphone level meter: thin bar that is green (good), amber (too quiet) or red (too loud) while you speak,
  with a status-bar hint after ~3 s of too-quiet speech. *Skats → Mikrofona skaļuma josla* hides it.
- Confidence highlighting: words the model was unsure about get a barely visible light yellow background,
  likely errors light red. Display only; disappears when the word is edited. *Skats → Iezīmēt neskaidros vārdus*
  turns it off. `--evaluate` prints a calibration table for the thresholds.
- Dictation goes in at the cursor; a selected word or phrase is replaced by what is said (kept if nothing is said).
- "Atcerēties?" bar after replacing a word by voice or typing: remember the correction or add the word to the
  personal list. Strict filter (no offer for a change of meaning, numbers, case only, long edits).
- Recent dictations panel (button *Pēdējie*): last 5 dictations kept automatically (new dictation, closing,
  crash), reopen and continue, *Saglabāt* to keep one, delete one or all.
- Settings: recent dictation count and automatic deletion (default 7 days), display switches, and a
  *Mani vārdi un labojumi…* button.

- Noise filter for the microphone (*Iestatījumi → Trokšņu slāpēšana*: off (default) / gentle / strong),
  for rooms with steady noise. Off by default: on a real recording from a noise-gated USB headset it gave no
  gain (WER 4.0 % vs 1.3 % without a prompt). It runs after the automatic gain:
  removes hum and rumble below ~80 Hz and turns down steady background noise by at most 9 dB (14 dB strong),
  keeping quiet "s/š/f" word endings. About 0.1 s of processor time per minute of audio. Diagnostics still
  save the unfiltered sound. `--evaluate … --noise-filter gentle` compares accuracy with and without it.
- Microphone quality in the status bar while recording ("Mikrofons: labi / par klusu / par skaļu /
  trokšņains fons") and a one-time hint when the room is noisy.
- Settings window scrolls on small screens.

### Changed (usability)
- *Medicīniskā vārdnīca*: personal terms and corrections are edited as lists with Add / Delete buttons
  instead of raw text. The files and their format are unchanged.
- History holds the last 5 dictations instead of 50 and replaces the *Iepriekšējie diktāti* dialog.
  Declining crash recovery keeps the text in recent dictations instead of deleting it.
- Deleted dictations are overwritten in the database file (SQLite `secure_delete`).
- The engine asks whisper-server for `verbose_json` (same text, plus token probabilities).
- Dictated text is applied to the editor as a minimal edit, so the cursor and scroll position stay put.

### Fixed
- Quiet USB headsets (speech rms about 0.02, with a noise gate that outputs silence between sounds): about 70%
  of the speech was never recognised, so after the first words nothing appeared. Soft speech sounds raised the
  adaptive noise floor until the speech threshold was above the voice itself. The noise floor now rises slowly
  and falls quickly, the threshold never exceeds 0.4x the speaking level, and the absolute minimum is 0.004.
  Found from the diagnostics of a real test (55 s recorded, only 16 s recognised; 50 of 52 s in the new test).
- The made-up-text filter dropped a real short phrase; it now needs 4+ words at over 6 words per second.
- The window title shows the version, so an old installation is easy to spot.
- Windows, GTX 1660 Ti + 4-core PC: after the first words, text stopped appearing and "Apstrādā…" stayed on
  for minutes. Recognition fell further and further behind the speech: live previews used the full, slow
  decoding (beam 5 with retries) on every growing phrase, and the engine ran at below-normal priority next to
  other busy programs. Now:
  - the engine runs at normal priority again;
  - previews use one fast pass and are switched off automatically on a PC that is too slow for them
    (measured right after loading, and again while dictating);
  - when phrases pile up, the waiting ones are recognised in fast mode so the text catches up;
  - a request that gets no answer restarts the stuck engine and retries once, instead of waiting forever;
  - "Apstrādā…" no longer stays on after a last phrase that held no words;
  - the log records how long each phrase took, how many were waiting, and the GPU memory and load when it
    is slow (for *Palīdzība → Saglabāt diagnostiku*).
- Windows, 4-core PC with GPU: dictation came out garbled, with words cut in half ("devi*") and many short
  pieces. Quiet consonants counted as pauses (the voice level was taken from the loudest sound instead of the
  average), so phrases were cut mid-word. The speech engine also used every processor thread at normal
  priority. It now uses half the threads (at most 4) on the GPU at below-normal priority, and the microphone
  gets a larger buffer. Lost audio blocks are counted and logged.

### Added
- *Palīdzība → Saglabāt diagnostiku*: a zip on the desktop with the last recording, its chunk list and raw
  text, and the log files.
- Settings: live preview on/off, splitting at short pauses on/off, keep the last recording for diagnostics.

### Fixed (earlier)
- Windows: the installed program did not start (PyInstaller 6.11 could not bundle NumPy 2.5). Updated to PyInstaller 6.22.3;
  fatal start-up errors are now written to app.log.
- Made-up sentences from a click or breath at the start of recording are dropped (too many words for the audio length).
- Closing the terminal or logging out quits cleanly, so the dictation goes to history instead of crash recovery.
- Linux: the speech engine was killed about a second after it started (it was tied to a short-lived thread),
  so the first phrase of every session waited for a restart. The engine now starts from a long-lived thread.
- After *Sistēmas pārbaude* the app's engine is started again (it stayed stopped until the next chunk).
- Chunk numbers no longer restart with each recording, so a second recording no longer overwrites the first
  one's crash-recovery entries.
- Recording start/stop is logged with its source (button, F9, hotkey, tray, push-to-talk) and each chunk's length.

### Added
- Radiology pack: 17 more terms and phrases (neuro, abdominal, chest report phrasing) from the project owner, merged with the first list into one deduplicated list (138 terms).
- Test that dictates a complete chest X-ray report with spoken punctuation.
- In-app system check (*Palīdzība → Sistēmas pārbaude*): voice or synthetic test, speed, VRAM, RAM, copyable report.
- Step-by-step Windows test guide for non-developers (`docs/WINDOWS_TEST_GUIDE.md`).
- Windows installer workflow also runs on pull requests labelled `build-installer`.
- Numbers and units to digits ("trīs komats pieci centimetri" → "3,5 cm", "L četri L pieci" → "L4-L5"), setting to turn it off.
- Report templates by voice ("veidne krūškurvis norma"), editable in *Medicīniskā vārdnīca → Veidnes*.
- Push-to-talk: hold a key or a foot pedal to dictate.
- `--evaluate FOLDER`: WER, CER and vocabulary-term recall on test recordings.
- Microsoft Store package (`build_windows.ps1 -Msix`), Store and signing guide (`docs/SIGNING_AND_STORE.md`), privacy policy (`docs/PRIVACY.md`).
- Optional code signing of every program file, `setup.exe` and the uninstaller (`SIGNTOOL_ARGS`, `packaging/sign.ps1`).
- PyInstaller launcher compiled from source (`-BuildBootloader`) to avoid antivirus false alarms.
- The app asks for the model file on first start if it is missing, and copies it into the user profile.
- App icon and Store logos generated at build time (`packaging/make_icons.py`).

### Changed
- Live preview: words appear while you speak (GPU), corrected when the phrase is finished.
- Continuous reading is split at short (300 ms) pauses once a chunk is over 5 s, and pauses are found relative
  to the voice level in noisy rooms. Before, every chunk waited for the 25 s limit (found in the first real test).
- Punctuation default is now *automatic + spoken*: the model's punctuation and capitals are kept, "punkts" etc.
  still override them. Existing settings are migrated.
- Recognition prompt puts vocabulary terms related to the current report first.
- Vocabulary packs can ship corrections (`data/vocab/<pack>.corrections.txt`); corrections accept `stem*`
  patterns that keep the word ending. Radiology pack: corrections and terms from the first real test
  (processus uncinatus, sfenoidālie, crista galli, Šmorļa trūce, starpskriemeļu, retrolistēze, …).
- Diacritic restoration no longer changes word endings ("mugurkaula" stayed valid, was turned into "mugurkaulā").
- "TH12" → "Th12"; number ranges keep their hyphen ("2,5-3 mm").
- CPU threads default to automatic instead of 4 (CPU mode was slower than real time on a 16-thread PC).
- Installer wizard in English (Inno Setup has no official Latvian translation).
- Windows download is now one `setup.exe` (~0.8 GB) plus the plain model file next to it, published on a
  GitHub pre-release `test-build`. No 2 GB zip and no split `-1.bin` any more (Smart App Control blocked the
  zip tools).

## [0.1.0] - 2026-11-30

First working version.

### Added
- Offline Latvian dictation with AiLab `whisper-large-v3-lv-late-cv19` (q8_0 default, q5_0 option) through
  whisper.cpp v1.9.2 `whisper-server`; automatic GPU (CUDA) → CPU fallback; crash restart.
- Pause-based chunking for near-live text.
- Latvian voice commands for punctuation, new lines/paragraphs and editing ("dzēst pēdējo vārdu", "atsaukt").
- Radiology vocabulary pack (from the project owner's term list), personal vocabulary, correction table,
  diacritic restoration.
- Autosave every 2 s and crash recovery including re-recognition of unprocessed audio.
- PySide6 main window (Latvian UI), tray icon, global hotkey Ctrl+Alt+Space with paste into the focused program,
  history of the last 50 dictations.
- `--selftest` benchmark for speed, VRAM and RAM against the 6 GB / 12 GB limits.
- Windows 11 offline installer (PyInstaller + Inno Setup, build script and GitHub Actions workflow).
- Ubuntu 22.04/24.04 setup script (builds whisper.cpp with CUDA, Vulkan or CPU; GNOME shortcut for Wayland).
- Test suite (text rules, chunking, journal, real whisper.cpp server round trip, UI smoke test) and CI.
- Documentation: architecture, build, user guide (Latvian), roadmap, contributing, third-party notices.
