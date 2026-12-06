"""Settings and file locations.

Install layout (Windows installer and Ubuntu setup both produce it):
  <install>/                     app files (read-only)
  <install>/data/                default vocabulary, commands
  <install>/whisper/             whisper.cpp binaries (whisper-server[.exe] + libs)
  <install>/models/              ggml model files
User data (per user, writable):
  Windows: %APPDATA%/Latvian-Dictationapp      Linux: ~/.local/share/Latvian-Dictationapp
    settings.json, medical_terms_lv.txt, corrections_lv.txt, voice_commands_lv.json,
    journal.sqlite3 (autosave), logs/
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from latvian_dictationapp import APP_NAME

MODELS = {
    "q8_0": "ggml-model-q8_0.bin",  # 1.66 GB, default, near-lossless
    "q5_0": "ggml-model-q5_0.bin",  # 1.08 GB, low-memory option
}
MODEL_REPO = "AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19"


def install_dir() -> Path:
    env = os.environ.get("LVDICT_HOME")
    if env:
        return Path(env)
    if getattr(sys, "frozen", False):  # PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    """Bundled default data. Falls back to the source tree when running from a checkout."""
    d = install_dir() / "data"
    if d.is_dir():
        return d
    return Path(__file__).resolve().parent.parent / "data"


def user_dir() -> Path:
    env = os.environ.get("LVDICT_USER_DIR")
    if env:
        p = Path(env)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
    else:
        p = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def user_file(name: str) -> Path:
    """User-editable copy of a data file, created from the bundled default on first use."""
    dst = user_dir() / name
    if not dst.exists():
        src = data_dir() / name
        if src.exists():
            shutil.copyfile(src, dst)
    return dst


def find_server_binary() -> Path | None:
    exe = "whisper-server.exe" if sys.platform == "win32" else "whisper-server"
    env = os.environ.get("LVDICT_WHISPER_SERVER")
    candidates = [Path(env)] if env else []
    candidates += [install_dir() / "whisper" / exe,
                   install_dir() / "whisper" / "bin" / exe,
                   install_dir() / "whisper" / "Release" / exe]
    for c in candidates:
        if c.exists():
            return c
    found = shutil.which(exe)
    return Path(found) if found else None


def find_model(quant: str) -> Path | None:
    name = MODELS.get(quant, MODELS["q8_0"])
    for base in (install_dir() / "models", user_dir() / "models"):
        if (base / name).exists():
            return base / name
    return None


def vocab_packs() -> dict[str, Path]:
    """Available vocabulary packs: name -> file. User packs override bundled ones."""
    packs: dict[str, Path] = {}
    for base in (data_dir() / "vocab", user_dir() / "vocab"):
        if base.is_dir():
            for f in sorted(base.glob("*.txt")):
                if not f.stem.endswith(".corrections"):
                    packs[f.stem] = f
    return packs


def pack_title(path: Path) -> str:
    """First comment line of a pack, e.g. 'Radioloģija / Radiology vocabulary pack (Latvian)'."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            first = f.readline().strip()
        return first.lstrip("#").strip() or path.stem
    except OSError:
        return path.stem


def auto_threads(requested: int = 0, gpu: bool = False) -> int:
    """CPU threads for the engine. 0 = automatic.

    On the GPU the processor does little of the work: all threads but one, 2 to 4. On the CPU: all threads on small CPUs,
    otherwise leave two for the app and the system; whisper.cpp gains little beyond 8."""
    if requested > 0:
        return requested
    n = os.cpu_count() or 4
    if gpu:
        return max(2, min(n - 1, 4))
    return n if n <= 4 else min(n - 2, 8)


@dataclass
class Settings:
    model: str = "q8_0"            # q8_0 | q5_0
    use_gpu: bool = True
    threads: int = 0  # 0 = automatic (see auto_threads)
    input_device: str = ""         # sounddevice name, "" = default
    punctuation_mode: str = "auto"  # auto (model + spoken) | spoken (only spoken)
    voice_commands: bool = True
    numbers_to_digits: bool = True  # "trīs komats pieci centimetri" -> "3,5 cm"
    hotkey: str = "<ctrl>+<alt>+<space>"
    push_to_talk_key: str = ""     # e.g. "<f8>" or a foot pedal key; "" = off
    insert_on_hotkey_stop: bool = True
    restore_clipboard: bool = True
    capitalize_start: bool = True
    keep_audio_until_done: bool = True  # keep chunk audio on disk for crash recovery
    silence_ms: int = 700          # pause that ends a chunk (300 ms once a chunk is over 5 s)
    max_chunk_s: float = 20.0
    live_preview: bool = True      # show words while speaking (GPU only)
    auto_gain: bool = True         # raise a quiet microphone before pause detection
    normalize_chunks: bool = True  # bring each phrase to the same loudness for the speech engine
    noise_filter: str = "off"      # off | gentle | strong: high-pass + light noise reduction (audio.NoiseFilter)
    short_pauses: bool = True      # also end a chunk at a short pause once it is over 5 s long
    save_last_recording: bool = True  # keep the last recording in memory for "Saglabāt diagnostiku"
    beam_size: int = 5
    show_level_meter: bool = True  # thin microphone level bar under the buttons
    confidence_highlight: bool = True  # tint words the model was unsure about
    confidence_low: float = 0.45   # below: light yellow ("unsure")
    confidence_bad: float = 0.15   # below: light red ("likely wrong")
    recent_keep: int = 5           # recent dictations kept (saved ones are kept until deleted)
    recent_max_days: int = 7       # recent dictations older than this are deleted; 0 = never
    show_recent_panel: bool = False
    vocab_packs: list = field(default_factory=lambda: ["radiology_lv"])
    window_geometry: str = ""
    extra: dict = field(default_factory=dict)
    settings_version: int = 2

    @classmethod
    def load(cls) -> Settings:
        p = user_dir() / "settings.json"
        s = cls()
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                names = {f.name for f in fields(cls)}
                for k, v in data.items():
                    if k in names:
                        setattr(s, k, v)
                if data.get("settings_version", 1) < 2:
                    # 0.1.0 defaulted to spoken-only punctuation, which left text without any
                    # punctuation when the doctor did not say "punkts"
                    s.punctuation_mode = "auto"
                    s.settings_version = 2
            except (OSError, ValueError):
                pass
        return s

    def save(self) -> None:
        p = user_dir() / "settings.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)
