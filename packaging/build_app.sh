#!/usr/bin/env bash
# Build a double-clickable application with PyInstaller.
#   macOS : dist/Gibbs Profile.app
#   Linux : dist/Gibbs Profile/Gibbs Profile   (folder with the executable)
# LaTeX (MacTeX / TeX Live) is NOT bundled; it must be installed separately.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install --upgrade pyinstaller
python3 -m pip install -e ".[app]"
python3 -m PyInstaller --noconfirm --windowed --name "Gibbs Profile" \
    --collect-submodules gibbsapp \
    --hidden-import numbers_parser --hidden-import odf --hidden-import openpyxl \
    --osx-bundle-identifier org.plotmech.gibbsprofile \
    packaging/launch.py
echo "Built: dist/"
