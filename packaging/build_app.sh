#!/usr/bin/env bash
# Build a double-clickable application with PyInstaller.
#   macOS : dist/Gibbs Profile.app
#   Linux : dist/Gibbs Profile/Gibbs Profile   (folder with the executable)
#
# Everything is installed into a private virtual environment inside this
# repository (.build-venv), never into the system Python, so deleting the
# cloned folder afterwards removes every trace of the build.
# LaTeX (MacTeX / TeX Live) is NOT bundled; it must be installed separately.
#
# Override the interpreter with:  PYTHON=/path/to/python3 packaging/build_app.sh
# Use the previous icon (PyInstaller's default) with:  GIBBS_ICON=previous packaging/build_app.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"
VENV="$ROOT/.build-venv"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "error: $PYTHON not found. Install Python 3.9 or newer (python.org or Homebrew)." >&2
    exit 1
fi
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "error: Python 3.9 or newer is required (found $("$PYTHON" --version 2>&1))." >&2
    exit 1
fi

echo "==> Creating build environment in $VENV"
rm -rf "$VENV" build dist
"$PYTHON" -m venv "$VENV"
VPY="$VENV/bin/python"

echo "==> Installing Gibbs Profile and PyInstaller (this downloads a few hundred MB)"
"$VPY" -m pip install --quiet --upgrade pip
# Only ready-made binary packages (wheels): nothing is compiled, so no compilers,
# Rust or OpenSSL headers are needed. pip picks the newest versions that ship a
# wheel for this Mac (e.g. on Intel Macs cryptography >= 49 has no wheel, so an
# older numbers-parser that does not need it is chosen). odfpy is pure Python and
# only published as source, so it is the single exception.
"$VPY" -m pip install --quiet --only-binary=:all: --no-binary=odfpy ".[app]" pyinstaller

if [ "${GIBBS_ICON:-}" = "previous" ]; then
    ICON="$ROOT/Icon/previous/AppIcon.icns"
else
    ICON="$ROOT/Icon/AppIcon.icns"
fi

echo "==> Building the application"
"$VPY" -m PyInstaller --noconfirm --clean --windowed --name "Gibbs Profile" \
    --collect-submodules gibbsapp \
    --collect-all numbers_parser \
    --hidden-import odf --hidden-import openpyxl \
    --exclude-module tkinter --exclude-module matplotlib \
    --osx-bundle-identifier org.plotmech.gibbsprofile \
    --icon "$ICON" \
    --collect-data gibbsapp \
    packaging/launch.py

if [ "$(uname)" = "Darwin" ]; then
    APP="$ROOT/dist/Gibbs Profile.app"
else
    APP="$ROOT/dist/Gibbs Profile"
fi
if [ ! -e "$APP" ]; then
    echo "error: build finished but $APP is missing" >&2
    exit 1
fi
if [ "$(uname)" = "Darwin" ]; then
    # Version shown in Finder (Get Info) and in the About window.
    VERSION="$("$VPY" -c 'import gibbsapp; print(gibbsapp.__version__)')"
    PLIST="$APP/Contents/Info.plist"
    /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST" 2>/dev/null \
        || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$PLIST"
    /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST" 2>/dev/null \
        || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$PLIST"
    # Editing Info.plist invalidates PyInstaller's ad-hoc signature: sign again.
    codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true
fi
echo "==> Built: $APP (version $("$VPY" -c 'import gibbsapp; print(gibbsapp.__version__)'))"
