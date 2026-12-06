#!/usr/bin/env bash
# BUILD/TEST HOST ONLY (Wine).  Windows 10 1903+/11 provide icuuc.dll in System32; Wine does not.
# Builds an icuuc.dll that forwards the converter API used by Qt 6 to conda-forge's versioned ICU
# and installs it into the Wine prefix.  Never shipped with the application.
set -euo pipefail
WB="$1"
S="$WB/wineprefix/drive_c/windows/system32"
T="$(mktemp -d)"
V=$(ls "$WB/icuenv/Library/bin" | sed -n 's/^icuuc\([0-9][0-9]\)\.dll$/\1/p' | head -1)
names="ucnv_open ucnv_close UCNV_FROM_U_CALLBACK_SUBSTITUTE UCNV_TO_U_CALLBACK_SUBSTITUTE ucnv_reset
ucnv_getMaxCharSize ucnv_getName ucnv_getToUCallBack ucnv_getFromUCallBack ucnv_setToUCallBack
ucnv_setFromUCallBack ucnv_cbToUWriteUChars ucnv_toUnicode ucnv_cbFromUWriteUChars ucnv_toUCountPending
ucnv_fromUCountPending ucnv_getStandardName ucnv_getAvailableName ucnv_countAvailable ucnv_fromUnicode"
{ echo "LIBRARY icuuc.dll"; echo "EXPORTS"; for n in $names; do echo "  $n = icuuc$V.${n}_$V"; done; } > "$T/icuuc.def"
printf '#include <windows.h>\nBOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID p){return TRUE;}\n' > "$T/shim.c"
x86_64-w64-mingw32-gcc -shared -o "$T/icuuc.dll" "$T/shim.c" "$T/icuuc.def" -nostdlib -lkernel32 -Wl,--entry,DllMain
cp "$T/icuuc.dll" "$WB/icuenv/Library/bin/icuuc$V.dll" "$WB/icuenv/Library/bin/icudt$V.dll" "$S/"
echo "ICU forwarder installed in $S"
