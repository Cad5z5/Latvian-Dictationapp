#!/usr/bin/env bash
# Installs Latvian-Dictationapp for the current user on Ubuntu 22.04 / 24.04.
#
#   ./scripts/setup_ubuntu.sh                 # auto: CUDA if nvcc is found, else Vulkan if available, else CPU
#   ./scripts/setup_ubuntu.sh --cpu           # force CPU build
#   ./scripts/setup_ubuntu.sh --models q8_0,q5_0
#   ./scripts/setup_ubuntu.sh --offline DIR   # use a folder prepared by fetch_assets.py (models/) instead of downloading
#
# Result:
#   ~/.local/opt/Latvian-Dictationapp/        app, venv, whisper/ (built from source), models/, data/
#   ~/.local/bin/Latvian-Dictationapp         launcher
#   ~/.local/share/applications/Latvian-Dictationapp.desktop
#   GNOME shortcut Ctrl+Alt+Space -> Latvian-Dictationapp --toggle  (works on Wayland and X11)
#
# Internet is needed only during setup (apt, pip, whisper.cpp source, model). The app itself is offline.
set -euo pipefail

WHISPER_VERSION="v1.9.2"
APP="Latvian-Dictationapp"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${LVDICT_PREFIX:-$HOME/.local/opt/$APP}"
BACKEND="auto"
MODELS="q8_0"
OFFLINE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cpu) BACKEND="cpu" ;;
    --cuda) BACKEND="cuda" ;;
    --vulkan) BACKEND="vulkan" ;;
    --models) MODELS="$2"; shift ;;
    --offline) OFFLINE="$2"; shift ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
  shift
done

say() { printf '\n\033[1;34m== %s\033[0m\n' "$*"; }

say "System packages"
PKGS=(build-essential cmake git python3-venv python3-dev libportaudio2 libxcb-cursor0 libegl1 wl-clipboard)
missing=()
for p in "${PKGS[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
if (( ${#missing[@]} )); then
  sudo apt-get update
  sudo apt-get install -y "${missing[@]}"
fi

if [[ "$BACKEND" == "auto" ]]; then
  if command -v nvcc >/dev/null 2>&1; then BACKEND="cuda"
  elif command -v glslc >/dev/null 2>&1 && dpkg -s libvulkan-dev >/dev/null 2>&1; then BACKEND="vulkan"
  else BACKEND="cpu"; fi
fi
if [[ "$BACKEND" == "cpu" ]] && command -v nvidia-smi >/dev/null 2>&1; then
  echo "NOTE: NVIDIA GPU found but no CUDA toolkit (nvcc). For GPU speed: sudo apt install nvidia-cuda-toolkit"
  echo "      (or: sudo apt install libvulkan-dev glslc  for the Vulkan backend), then re-run this script."
fi

say "Building whisper.cpp $WHISPER_VERSION ($BACKEND)"
mkdir -p "$DEST"
BUILD="$DEST/build/whisper.cpp"
if [[ ! -d "$BUILD/.git" ]]; then
  git clone --depth 1 --branch "$WHISPER_VERSION" https://github.com/ggml-org/whisper.cpp "$BUILD"
fi
CMAKE_ARGS=(-DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF -DGGML_NATIVE=ON -DBUILD_SHARED_LIBS=ON
            -DCMAKE_INSTALL_RPATH='$ORIGIN' -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON)
case "$BACKEND" in
  cuda) CMAKE_ARGS+=(-DGGML_CUDA=ON) ;;
  vulkan) CMAKE_ARGS+=(-DGGML_VULKAN=ON) ;;
esac
cmake -S "$BUILD" -B "$BUILD/build-$BACKEND" "${CMAKE_ARGS[@]}"
cmake --build "$BUILD/build-$BACKEND" -j"$(nproc)" --target whisper-server
rm -rf "$DEST/whisper"
mkdir -p "$DEST/whisper"
cp -a "$BUILD/build-$BACKEND/bin/." "$DEST/whisper/"

say "Application files"
rsync -a --delete --exclude '.git' --exclude 'assets' --exclude 'build' --exclude 'dist' \
  --exclude '__pycache__' --exclude '.venv*' "$SRC/" "$DEST/app/" 2>/dev/null || {
  rm -rf "$DEST/app"; mkdir -p "$DEST/app"
  (cd "$SRC" && tar --exclude=.git --exclude=assets --exclude=build --exclude=dist -cf - .) | (cd "$DEST/app" && tar xf -)
}
rm -rf "$DEST/data"
cp -a "$SRC/data" "$DEST/data"

say "Python environment"
python3 -m venv "$DEST/venv"
"$DEST/venv/bin/pip" install --quiet --upgrade pip
"$DEST/venv/bin/pip" install --quiet -r "$DEST/app/requirements.txt"

say "Speech model(s): $MODELS"
mkdir -p "$DEST/models"
if [[ -n "$OFFLINE" ]]; then
  cp -n "$OFFLINE"/models/ggml-model-*.bin "$DEST/models/"
else
  "$DEST/venv/bin/python" "$SRC/scripts/fetch_assets.py" --models "$MODELS" --dest "$DEST"
fi

say "Launcher and menu entry"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
cat > "$HOME/.local/bin/$APP" <<EOF
#!/usr/bin/env bash
export LVDICT_HOME="$DEST"
export PYTHONPATH="$DEST/app"
exec "$DEST/venv/bin/python" -m latvian_dictationapp "\$@"
EOF
chmod +x "$HOME/.local/bin/$APP"
cat > "$HOME/.local/share/applications/$APP.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$APP
Comment=Bezsaistes latviešu valodas diktēšana
Exec=$HOME/.local/bin/$APP
Icon=audio-input-microphone
Terminal=false
Categories=Office;Utility;Accessibility;
EOF

if command -v gsettings >/dev/null 2>&1 && gsettings list-schemas | grep -q org.gnome.settings-daemon.plugins.media-keys; then
  say "GNOME shortcut Ctrl+Alt+Space"
  KEY=org.gnome.settings-daemon.plugins.media-keys
  PATH_ID="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/latvian-dictationapp/"
  current=$(gsettings get $KEY custom-keybindings)
  if [[ "$current" != *"latvian-dictationapp"* ]]; then
    if [[ "$current" == "@as []" || "$current" == "[]" ]]; then new="['$PATH_ID']"
    else new="${current%]}, '$PATH_ID']"; fi
    gsettings set $KEY custom-keybindings "$new"
  fi
  S="$KEY.custom-keybinding:$PATH_ID"
  gsettings set "$S" name "$APP"
  gsettings set "$S" command "$HOME/.local/bin/$APP --toggle"
  gsettings set "$S" binding "<Control><Alt>space"
fi

if [[ "${XDG_SESSION_TYPE:-}" == "wayland" ]] && ! command -v wtype >/dev/null && ! command -v ydotool >/dev/null; then
  echo
  echo "NOTE (Wayland): to paste text into other apps automatically, install ydotool and enable its service;"
  echo "      without it the text is put on the clipboard and you paste with Ctrl+V."
fi

say "Self-test"
"$HOME/.local/bin/$APP" --selftest || echo "Self-test reported a problem (see above)."
echo
echo "Installed. Start it from the app menu or run: $APP"
