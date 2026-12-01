# Roadmap

Status legend: ✅ done · 🔄 in progress · ⏳ planned

## M1. Core dictation (v0.1) 🔄

- ✅ Model selection within 6 GB VRAM / 12 GB RAM (AiLab cv19 q8_0, q5_0 option)
- ✅ whisper.cpp engine process with GPU → CPU fallback and crash restart
- ✅ Pause-based chunking, near-live text
- ✅ Latvian voice commands, correction table, diacritic restoration
- ✅ Radiology vocabulary pack, personal vocabulary, pack selection
- ✅ Autosave and crash recovery
- ✅ Main window, tray, global hotkey, copy/insert, history
- ✅ Self-test (speed, VRAM, RAM)
- ✅ Windows installer build (local script + GitHub Actions), Ubuntu setup script
- ⏳ **Acceptance on the reference PC** (GTX 1660 Ti): installer runs offline, `--selftest` within limits,
  real dictation of 10 radiology reports, measure word error rate on medical terms

## M2. Accuracy for medical text (v0.2) 🔄

- ✅ WER/CER/term-recall evaluation tool (`--evaluate FOLDER`)
- ⏳ Collect a small test set of anonymized radiology dictations with reference text
- ⏳ Tune the prompt budget and starred terms per pack using that test set
- ✅ Numbers and units: "trīs komats pieci centimetri" → "3,5 cm"; vertebra levels "L četri L pieci" → "L4-L5"
- ⏳ Inflection-aware diacritic restoration (today only the exact vocabulary word form is restored,
  e.g. "periventrikulārs" but not "periventrikulāra")
- ✅ Report templates inserted by voice command ("veidne krūškurvis norma")

## M3. Usability (v0.3) 🔄

- ✅ Push-to-talk mode (hold a key)
- ⏳ Hotkey recorder in Settings instead of a text field
- ✅ Microphone level meter (too quiet / good / too loud) with a too-quiet hint; can be hidden
- ✅ Confidence highlighting of unsure words (light yellow / light red), with an off switch
- ✅ Personal word list and corrections edited as lists in the app (no file editing)
- ✅ Recent dictations panel (last 5, autosaved, reopen and continue, save, auto-delete, delete all)
- ✅ Dictate at the cursor and replace a selected word by voice or typing
- ✅ "Remember this?" after a correction (correction rule or personal word, never silent)
- ⏳ Tune confidence thresholds on a real dictation (`--evaluate` calibration table)
- ✅ Foot pedal support (pedals that send a key work with push-to-talk)
- ⏳ Smart App Control: Microsoft Store package (build ready, needs a Partner Center account) and code signing of the direct download (SignPath or own certificate); see docs/SIGNING_AND_STORE.md

## M4. Community and specialties ⏳

- More vocabulary packs: cardiology, neurology, general practice, surgery (contributions welcome)
- Pack format versioning and an in-app pack import
- Optional fine-tuning recipe on user-recorded medical dictation (outside the app, documented)

## Open questions

- Code signing certificate owner for public releases.
- Whether to make the repository public (licensing is ready: Apache-2.0 and compatible third-party licenses).
