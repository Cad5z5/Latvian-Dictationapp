# Latvian-Dictationapp

> **Early alpha, work in progress. Not a medical device.** Every transcript must be checked by a qualified
> person before use. Provided "AS IS" with no warranty, support or update obligation; see [DISCLAIMER.md](DISCLAIMER.md).
>
> **Agrīna alfa versija. Nav medicīniska ierīce.** Katrs teksts pirms lietošanas ir jāpārbauda.
> Bez garantijām, atbalsta vai atjauninājumu saistībām, sk. [DISCLAIMER.md](DISCLAIMER.md).

Simple, reliable, fully offline Latvian speech-to-text dictation. Built for medical reporting
(radiology first), open to every specialty.

*Bezsaistes latviešu valodas diktēšanas programma mediķiem. Runa netiek sūtīta internetā.*

- **Accurate Latvian** with correct diacritics (ā, č, ē, ģ, ī, ķ, ļ, ņ, š, ū, ž), using the
  University of Latvia AI Lab model [`whisper-large-v3-lv-late-cv19`](https://huggingface.co/AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19)
  run locally by [whisper.cpp](https://github.com/ggml-org/whisper.cpp).
- **Offline.** No network access after installation. Audio and text stay on the PC.
- **Compact.** About 2.5 GB of GPU memory and 1 GB of RAM in normal use, so it fits a 6 GB GPU and 12 GB of RAM.
  It falls back to the CPU automatically when no GPU is available.
- **Made for dictation:** a global hotkey (Ctrl+Alt+Space) dictates into any program; Latvian voice commands
  ("punkts", "komats", "jauna rindiņa", "dzēst pēdējo vārdu"...); medical vocabulary packs; autosave and crash recovery.
- **Windows 11** installer and **Ubuntu** 22.04/24.04 setup script.

## Quick start

| | |
|---|---|
| Windows 11 | Download `Latvian-Dictationapp-<version>-setup.exe` and `ggml-model-q8_0.bin` into one folder and run the setup ([step by step](docs/WINDOWS_TEST_GUIDE.md)). Smart App Control: see [docs/SIGNING_AND_STORE.md](docs/SIGNING_AND_STORE.md). |
| Ubuntu | `./scripts/setup_ubuntu.sh` |
| Check speed and memory | In the app: *Palīdzība → Sistēmas pārbaude*, or `Latvian-Dictationapp --selftest [recording.wav]` |

How to use it: [docs/USER_GUIDE.md](docs/USER_GUIDE.md) (latviski).

## Documentation

| Document | Contents |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, design decisions, memory budget |
| [docs/BUILD.md](docs/BUILD.md) | Development setup, tests, building the Windows installer and the Ubuntu install |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Lietotāja ceļvedis: diktēšana, balss komandas, vārdnīcas |
| [docs/WINDOWS_QUICKSTART_LV.md](docs/WINDOWS_QUICKSTART_LV.md) | Uzstādīšana Windows 11 datorā ārstam (latviski) |
| [docs/WINDOWS_TEST_GUIDE.md](docs/WINDOWS_TEST_GUIDE.md) | Step-by-step: download, install and run the system check on Windows |
| [docs/SIGNING_AND_STORE.md](docs/SIGNING_AND_STORE.md) | Code signing, Smart App Control and the Microsoft Store |
| [docs/PRIVACY.md](docs/PRIVACY.md) | Privacy policy (no network, no telemetry) |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones and planned work |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute code and vocabulary packs |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Licenses of the model and libraries |

## Repository layout

```
latvian_dictationapp/   application (Python, PySide6)
  engine.py             whisper.cpp server process: start, GPU->CPU fallback, transcription
  audio.py              microphone capture, pause-based chunking
  textproc.py           voice commands, corrections, diacritics, spacing/capitals
  journal.py            autosave and crash recovery (SQLite)
  controller.py         ties everything together
  desktop.py            global hotkey, paste into other programs
  ui/                   main window, tray, dialogs
data/                   default voice commands, correction table, vocabulary packs (data/vocab/)
scripts/                fetch_assets.py (model + binaries), setup_ubuntu.sh
packaging/              PyInstaller spec, Inno Setup script, Windows build script
tests/                  pytest suite
docs/                   documentation
```

The model files (1-2 GB) are not stored in git; `scripts/fetch_assets.py` downloads them.

## License and credits

Apache License 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party components and the speech model
keep their own licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The speech model is the work of the
AI Lab of the University of Latvia ([AiLab.lv](https://ailab.lv)); speech recognition runs on
[whisper.cpp](https://github.com/ggml-org/whisper.cpp).

This is a personal project shared as is. There is no maintenance or support commitment; forks are welcome.
