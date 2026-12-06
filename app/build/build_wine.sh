#!/usr/bin/env bash
# Reproducible cross-build of the Windows executable on Linux using Wine.
# This is how the released dist/SteeringDesignStudio was produced.
# (On Windows, use build_windows.bat instead - it is simpler.)
#
# Requirements: wine 9.x, python3 + pip, py-rattler (pip install py-rattler),
#               x86_64-w64-mingw32-gcc (only for the build-host ICU forwarder)
# Steps:
#   1. Windows CPython 3.12 (and ICU) from conda-forge win-64 via py-rattler
#   2. Windows wheels (win_amd64, cp312) from PyPI, installed offline
#   3. PyInstaller run by the Windows interpreter under Wine
# Wine gaps handled here (NOT application issues - Windows 10/11 has these system DLLs):
#   * Wine's ucrtbase.dll lacks crealf  -> Microsoft UCRT from conda is preferred (override n,b)
#   * Wine has no icuuc.dll (Windows' system ICU used by Qt 6). PyInstaller's PySide6 hook must
#     import QtCore at build time to collect the Qt plugins, so a forwarding icuuc.dll is placed
#     in the Wine prefix (make_icu_forwarder.sh).  It is never copied into the application.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WB="${WB:-$HOME/winbuild}"
export WINEPREFIX="$WB/wineprefix" WINEDEBUG=-all
mkdir -p "$WB/wheels"

python3 - <<PY
import asyncio
from rattler import solve, install, Platform
async def main():
    for specs, dest in ((["python 3.12.*", "pip"], "$WB/pyenv"), (["icu"], "$WB/icuenv")):
        recs = await solve(sources=["conda-forge"], specs=specs, platforms=[Platform("win-64"), Platform("noarch")])
        await install(recs, target_prefix=dest, platform=Platform("win-64"))
asyncio.run(main())
PY
wineboot -i >/dev/null 2>&1 || true

PIPW="--platform win_amd64 --python-version 3.12 --implementation cp --only-binary=:all:"
pip download -q --dest "$WB/wheels" $PIPW numpy==2.5.4 scipy==1.18.1 matplotlib==3.11.2 \
    PySide6-Essentials==6.12.0 openpyxl==3.1.5 reportlab==5.1.0 pyinstaller pyinstaller-hooks-contrib
pip download -q --dest "$WB/wheels" $PIPW --no-deps pefile pywin32-ctypes colorama

"$ROOT/build/make_icu_forwarder.sh" "$WB"

export WINEDLLOVERRIDES="ucrtbase=n,b;icuuc=n"
export WINEPATH="$(winepath -w "$WB/pyenv/Library/bin")"   # libffi, zlib, ... found by PyInstaller
# NOTE: under Wine, pipe output (| cat); redirecting to a file gives Python invalid std handles.
wine "$WB/pyenv/python.exe" -m pip install --no-index --find-links "$(winepath -w "$WB/wheels")" \
    numpy scipy matplotlib PySide6-Essentials openpyxl reportlab pyinstaller 2>&1 | cat
wine "$WB/pyenv/python.exe" -m PyInstaller --noconfirm \
    --distpath "$(winepath -w "$ROOT/dist")" --workpath "$(winepath -w "$ROOT/build/work")" \
    "$(winepath -w "$ROOT/build/SteeringDesignStudio.spec")" 2>&1 | cat
echo "Built: $ROOT/dist/SteeringDesignStudio/SteeringDesignStudio.exe"
