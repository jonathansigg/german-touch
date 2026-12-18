#!/usr/bin/env bash
# Linux version of build.ps1: builds <name>.dll with the MinGW-w64 cross compiler, -t runs the offline test under Wine.
#   dll/build.sh [-n name] [-v version] [-t] [-d dist] [-w work] [-s scene]
# -t needs <work>/<scene>/bank_original.awc and bank_dub.awc and <dist>/patches/<scene>-audio-*.ftp.
set -euo pipefail
name=german-touch version=dev test=0 dist='' work='' scene=ch01-cs02
while getopts 'n:v:td:w:s:' o; do
    case $o in n) name=$OPTARG;; v) version=$OPTARG;; t) test=1;; d) dist=$OPTARG;; w) work=$OPTARG;; s) scene=$OPTARG;;
               *) exit 2;; esac
done
here=$(cd "$(dirname "$0")" && pwd); root=$(dirname "$here")
gcc=${MINGW_GCC:-x86_64-w64-mingw32-gcc}
command -v "$gcc" >/dev/null || { echo "$gcc not found: install mingw-w64-gcc" >&2; exit 1; }
dist=${dist:-$root/dist}; work=${work:-$root/work}
mkdir -p "$dist"
"$gcc" -O2 -Wall -shared -DFT_VERSION="\"$version\"" -o "$dist/$name.dll" "$here/mod.c" -static-libgcc -Wl,--kill-at
echo "built $dist/$name.dll ($version)"

if [ $test = 1 ]; then
    command -v wine >/dev/null || { echo "wine not found" >&2; exit 1; }
    t=$dist/test; rm -rf "$t"; mkdir -p "$t/mods/$name"
    "$gcc" -O2 -Wall -o "$t/test_ft.exe" "$here/tests/test_ft.c" -static
    cp "$dist/$name.dll" "$t/mods/"
    ftp=$(ls "$dist/patches/$scene"-audio-*.ftp 2>/dev/null | grep -v -- '-gsw.ftp$' | head -n1)
    [ -n "$ftp" ] || { echo "no $scene-audio-*.ftp in $dist/patches" >&2; exit 1; }
    cp "$ftp" "$t/mods/$name/"
    off=0x${ftp##*-}; off=${off%.ftp}                  # <scene>-audio-<archive>-<offset>
    w() { winepath -w "$1" 2>/dev/null; }
    code=0
    # Mundart test: a synthetic -gsw patch of the same range that restores the original bytes (the test must tell it
    # from the default patch). A second run without it checks the fallback to the default patch.
    t2=$dist/test_fallback; rm -rf "$t2"; mkdir -p "$t2/mods/$name"
    cp "$dist/$name.dll" "$t2/mods/"; cp "$ftp" "$t2/mods/$name/"
    python3 -I "$here/tests/make_gsw_ftp.py" "$ftp" "$t/mods/$name/$(basename "${ftp%.ftp}")-gsw.ftp"
    WINEDEBUG=-all wine "$t/test_ft.exe" "$(w "$t/mods/$name.dll")" "$(w "$t/story000.rpf")" \
        "$(w "$work/$scene/bank_original.awc")" "$(w "$work/$scene/bank_dub.awc")" "$off" gsw || code=$?
    cp "$t/test_ft.exe" "$t2/"
    WINEDEBUG=-all wine "$t2/test_ft.exe" "$(w "$t2/mods/$name.dll")" "$(w "$t/story000.rpf")" \
        "$(w "$work/$scene/bank_original.awc")" "$(w "$work/$scene/bank_dub.awc")" "$off" fallback || code=$?
    rm -rf "$t2"
    head -n 8 "$t/mods/$name.log" 2>/dev/null || true
    rm -f "$t/story000.rpf"
    [ $code = 0 ] || { echo 'test failed' >&2; exit 1; }
fi
