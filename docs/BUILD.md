# Build and development

## Development setup

Python 3.10 or newer (3.12 recommended).

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
# Ubuntu only: sudo apt install libportaudio2
```

Engine binaries and a model for running from source:

```bash
# model (1.66 GB) into ./assets/models
python scripts/fetch_assets.py --models q8_0
# Windows: prebuilt whisper.cpp CUDA build into ./assets/whisper
python scripts/fetch_assets.py --models "" --whisper windows-cuda
# Ubuntu: build whisper.cpp yourself (see scripts/setup_ubuntu.sh) or use the installed one
```

Run from source, pointing the app at the assets folder:

```bash
LVDICT_HOME=$PWD/assets PYTHONPATH=. python -m latvian_dictationapp
# data/ is taken from the source tree when LVDICT_HOME has none
```

Environment variables:

| Variable | Meaning |
|---|---|
| `LVDICT_HOME` | Install folder with `whisper/`, `models/`, `data/` |
| `LVDICT_USER_DIR` | Override the user data folder |
| `LVDICT_WHISPER_SERVER` | Explicit path to `whisper-server` |

## Tests

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

The engine test runs against a real `whisper-server` when these are set (CI does this on Ubuntu):

```bash
export LVDICT_TEST_SERVER=/path/to/whisper.cpp/build/bin/whisper-server
export LVDICT_TEST_MODEL=/path/to/whisper.cpp/models/for-tests-ggml-tiny.bin
```

## Self-test on a real machine

In the app: *Palīdzība → Sistēmas pārbaude* (records 20 s of the user's voice or uses synthetic audio, shows a
copyable report). Step-by-step for non-developers: [WINDOWS_TEST_GUIDE.md](WINDOWS_TEST_GUIDE.md).

From a terminal:

```bash
Latvian-Dictationapp --selftest                 # synthetic audio, current settings
Latvian-Dictationapp --selftest recording.wav   # 16 kHz mono WAV of real dictation
Latvian-Dictationapp --selftest --q5 --cpu      # other model / force CPU
```

It prints the device (GPU name or CPU), load time, real-time factor, recognized text, peak VRAM and peak RAM,
and checks them against 6 GB / 12 GB. Exit code 0 means within limits. Convert a recording with
`ffmpeg -i in.m4a -ar 16000 -ac 1 out.wav`.

## Accuracy evaluation

Put test recordings in a folder as pairs `case.wav` (16 kHz mono) + `case.txt` (reference report text), then:

```bash
Latvian-Dictationapp --evaluate path/to/folder --out report.md
```

It prints WER, CER (sensitive to diacritics) and how many vocabulary terms in the reference were recognized.
Never commit real patient recordings.

## Windows 11 installer

On a Windows build PC with internet, Python 3.12 and [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1          # q8_0 model only
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -WithQ5  # both models
```

Steps: virtual environment, tests, PyInstaller (`packaging/Latvian-Dictationapp.spec`), download of model,
whisper.cpp v1.9.2 CUDA build and VC++ runtime (`scripts/fetch_assets.py`), Inno Setup
(`packaging/installer.iss`).

Other switches: `-BuildBootloader` (compile PyInstaller's launcher, fewer antivirus false alarms), `-Msix`
(Microsoft Store package), `-SkipTests`.

Output in `dist/`: `Latvian-Dictationapp-<version>-setup.exe` (~0.8 GB, program, engine, VC++ runtime) and
`ggml-model-q8_0.bin`. The setup copies the model when it sits in the same folder; otherwise the app asks for it
on first start. With `-Msix` also `Latvian-Dictationapp-<version>.msix`. The installer works without internet.

Alternatively run the **Windows installer** GitHub Actions workflow (Actions tab, "Run workflow"), add the label
`build-installer` to a pull request, or push a tag `v*`. Test builds replace the pre-release `test-build`
(plain files, no zip); tags attach the files to a GitHub Release.

Signing and the Store: [SIGNING_AND_STORE.md](SIGNING_AND_STORE.md). Unsigned builds are blocked by Windows
Smart App Control.

## Ubuntu 22.04 / 24.04

```bash
./scripts/setup_ubuntu.sh            # CUDA if nvcc exists, else Vulkan if available, else CPU
./scripts/setup_ubuntu.sh --cpu
./scripts/setup_ubuntu.sh --models q8_0,q5_0
./scripts/setup_ubuntu.sh --offline /media/usb/assets   # models from a folder made by fetch_assets.py
```

The script installs packages, builds whisper.cpp v1.9.2, creates a virtual environment, installs a launcher
(`~/.local/bin/Latvian-Dictationapp`), a menu entry, a GNOME shortcut Ctrl+Alt+Space that runs
`Latvian-Dictationapp --toggle`, and finishes with the self-test.

NVIDIA GPU on Ubuntu: install the driver and `nvidia-cuda-toolkit` before running the script.

## Release checklist

1. Update `__version__` in `latvian_dictationapp/__init__.py` and `pyproject.toml`.
2. Update `CHANGELOG.md`.
3. Tests green in CI.
4. `--selftest` with a real dictation recording on the reference PC; record VRAM/RAM in `docs/ARCHITECTURE.md`.
5. Tag `vX.Y.Z` and push; the workflow attaches the Windows installer to the release.
