# Contributing

Contributions of any kind are welcome: code, vocabulary packs for other specialties, voice commands,
documentation, test recordings, bug reports.

Please note: this is a personal project shared as is. Issues and pull requests may not get an answer, and
there is no release schedule. If you need something changed, forking the repository and continuing in your own
direction is perfectly fine and encouraged (Apache-2.0 allows it; keep the LICENSE and NOTICE files).

## Ground rules

- **Never commit patient data.** Test recordings and texts must be synthetic or fully anonymized.
- The app must stay **fully offline**. No telemetry, update checks or network calls (other than the local engine).
- Keep the memory budget: the default configuration must fit **6 GB VRAM and 12 GB RAM**.
- Large binary files (models, whisper.cpp builds) are not committed; `scripts/fetch_assets.py` downloads them.

## Workflow

1. Open an issue describing the change (or pick an existing one).
2. Create a branch: `feature/<short-name>` or `fix/<short-name>`.
3. Make the change with tests; run `QT_QPA_PLATFORM=offscreen python -m pytest -q`.
4. Update the docs that the change affects and add a line to `CHANGELOG.md` under *Unreleased*.
5. Open a pull request; CI must be green.

Code style: Python 3.10+, type hints, line length 120 (`ruff` settings in `pyproject.toml`).
User-facing text is in Latvian; code, comments and developer docs in English.

## Vocabulary packs

See [data/vocab/README.md](data/vocab/README.md). A new specialty is one text file,
`data/vocab/<specialty>_lv.txt`. Please write terms exactly as they should appear in a report, with correct
diacritics, and star only the terms the model most often gets wrong.

## Voice commands

Defined in `data/voice_commands_lv.json`. New commands need a test in `tests/test_textproc.py`. Choose phrases
that do not occur in normal medical sentences.

## Reporting recognition errors

Include: what was said, what was recognized, the model (q8_0/q5_0), GPU or CPU, and if possible a short
anonymized 16 kHz WAV recording.
