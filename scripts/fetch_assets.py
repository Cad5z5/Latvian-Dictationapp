#!/usr/bin/env python3
"""Download the large binary assets that are NOT stored in git.

Run once on a machine with internet (the build machine). The result is copied
into the installer, so the installed app never needs a network connection.

  python scripts/fetch_assets.py --models q8_0            # model only -> assets/models
  python scripts/fetch_assets.py --models q8_0,q5_0 --whisper windows-cuda
  python scripts/fetch_assets.py --whisper windows-cpu

Assets:
  models/ggml-model-q8_0.bin   AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19 (Apache-2.0), 1.66 GB
  models/ggml-model-q5_0.bin   same model, 5-bit, 1.08 GB
  whisper/                      whisper.cpp v1.9.2 prebuilt Windows binaries (MIT)
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

# v1.9.2 is the newest whisper.cpp release that ships prebuilt Windows binaries.
WHISPER_VERSION = "v1.9.2"
HF_REPO = "AiLab-IMCS-UL/whisper-large-v3-lv-late-cv19"
# Pinned to the model revision this app was built and tested against.
HF_REVISION = "94d86513ea085c962af2bd689dd7d1122496e16d"
MODELS = {"q8_0": "ggml-model-q8_0.bin", "q5_0": "ggml-model-q5_0.bin"}
# Checked on first download (CI build of 2026-11-30); a mismatch stops the build.
MODEL_SHA256 = {"q8_0": "07f42f9860e00f0cf7f6c773c6aac9e8199fee3419965664d60f0be25e7f0d8d"}
WHISPER_ZIPS = {
    "windows-cuda": "whisper-cublas-12.4.0-bin-x64.zip",  # CUDA 12.4 incl. runtime DLLs + CPU backends
    "windows-cpu": "whisper-bin-x64.zip",
}


def download(url: str, dst: Path) -> None:
    if dst.exists() and dst.stat().st_size > 0:
        print(f"  already there: {dst}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    print(f"  {url}\n  -> {dst}")
    req = urllib.request.Request(url, headers={"User-Agent": "Latvian-Dictationapp-fetch/1.0"})
    with urllib.request.urlopen(req) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        step = max(total // 20, 1 << 20)
        nxt = step
        while True:
            buf = r.read(1 << 20)
            if not buf:
                break
            f.write(buf)
            done += len(buf)
            if total and done >= nxt:
                nxt += step
                print(f"  {done / 2**20:6.0f} / {total / 2**20:.0f} MiB", flush=True)
    if total and tmp.stat().st_size != total:
        raise SystemExit(f"incomplete download: {url}")
    tmp.replace(dst)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", default="assets", help="output folder (default: assets/)")
    ap.add_argument("--models", default="q8_0", help="comma list: q8_0,q5_0 (empty = none)")
    ap.add_argument("--whisper", choices=sorted(WHISPER_ZIPS), help="also fetch prebuilt whisper.cpp")
    ap.add_argument("--vcredist", action="store_true",
                    help="also fetch the Microsoft Visual C++ runtime installer (needed by whisper.cpp on Windows)")
    a = ap.parse_args()
    dest = Path(a.dest)

    for q in filter(None, a.models.split(",")):
        name = MODELS[q]
        print(f"model {q}:")
        download(f"https://huggingface.co/{HF_REPO}/resolve/{HF_REVISION}/{name}", dest / "models" / name)
        digest = sha256(dest / "models" / name)
        print(f"  sha256 {digest}")
        if q in MODEL_SHA256 and digest != MODEL_SHA256[q]:
            raise SystemExit(f"checksum mismatch for {name}: expected {MODEL_SHA256[q]}")

    if a.whisper:
        z = WHISPER_ZIPS[a.whisper]
        print(f"whisper.cpp {WHISPER_VERSION} ({a.whisper}):")
        zpath = dest / "downloads" / z
        download(f"https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_VERSION}/{z}", zpath)
        out = dest / "whisper"
        shutil.rmtree(out, ignore_errors=True)
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(out)
        # the zip contains a Release/ folder; flatten it
        server = next(out.rglob("whisper-server.exe"), None)
        if server is None:
            raise SystemExit("whisper-server.exe not found in the zip")
        if server.parent != out:
            for p in server.parent.iterdir():
                shutil.move(str(p), out / p.name)
        # keep only what the app needs: the server and its libraries
        keep_exe = {"whisper-server.exe"}
        drop_dll = ("SDL2", "parakeet", "nvblas")
        for p in list(out.iterdir()):
            if p.is_dir() or (p.suffix == ".exe" and p.name not in keep_exe) or \
                    (p.suffix == ".dll" and p.name.startswith(drop_dll)):
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        size = sum(p.stat().st_size for p in out.iterdir()) / 2**20
        print(f"  extracted to {out} ({size:.0f} MiB)")
        print("  files:", ", ".join(sorted(p.name for p in out.iterdir() if p.is_file())))
    if a.vcredist:
        print("Microsoft Visual C++ 2015-2022 runtime (x64):")
        download("https://aka.ms/vs/17/release/vc_redist.x64.exe", dest / "redist" / "vc_redist.x64.exe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
