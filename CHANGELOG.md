# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/), versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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

### Changed
- Installer wizard in English (Inno Setup has no official Latvian translation).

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
