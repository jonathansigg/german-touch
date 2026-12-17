#!/usr/bin/env bash
# Linux installer: copies <name>.dll and <name>/*.ftp, *.ftt into the mods folder of a runner (VODKA, larp).
#   install.sh [-u] [-n name] [-d dll] [-f patch folder] <runner folder>
# By default the files come from the mods folder next to this script (the release zip layout).
# -u removes the mod. Files named *.LOCAL.ftp/ftt stay.
set -euo pipefail
name=german-touch uninstall=0 dll='' files=''
while getopts 'un:d:f:' o; do
    case $o in u) uninstall=1;; n) name=$OPTARG;; d) dll=$OPTARG;; f) files=$OPTARG;; *) exit 2;; esac
done
shift $((OPTIND - 1))
[ $# = 1 ] || { echo "usage: $0 [-u] [-n name] [-d dll] [-f patch folder] <runner folder>" >&2; exit 2; }
root=${1%/}
[ "$(basename "$root")" = mods ] && root=$(dirname "$root")
if [ -f "$root/vodka.exe" ] || [ -f "$root/larp.exe" ] || [ -f "$root/bin/larp.exe" ]; then mods=$root/mods
else echo "no runner in $root (looked for vodka.exe, larp.exe, bin/larp.exe)" >&2; exit 1; fi

payload=$(cd "$(dirname "$0")" && pwd)/mods
dll=${dll:-$payload/$name.dll}; files=${files:-$payload/$name}
sub=$mods/$name

remove() {
    rm -f "$mods/$name.dll" "$mods/$name.log"
    [ -d "$sub" ] && find "$sub" -maxdepth 1 -type f \( -name '*.ftp' -o -name '*.ftt' \) ! -name '*.LOCAL.*' -delete
    [ -d "$sub" ] && rmdir --ignore-fail-on-non-empty "$sub"
    return 0
}

if [ $uninstall = 1 ]; then remove; echo "removed from $mods"; exit 0; fi
[ -f "$dll" ] || { echo "missing $dll: extract the whole zip first" >&2; exit 1; }
ls "$files"/*.ftp >/dev/null 2>&1 || { echo "no .ftp in $files: extract the whole zip first" >&2; exit 1; }
remove
mkdir -p "$sub"
cp "$dll" "$mods/$name.dll"
find "$files" -maxdepth 1 -type f \( -name '*.ftp' -o -name '*.ftt' \) -exec cp -t "$sub" {} +
ls "$mods"/*iospy*.dll >/dev/null 2>&1 && echo "warning: an iospy DLL in $mods hooks the same function; rename it to .off"
echo "installed: $mods"
echo "Start the game as usual and check that $name is enabled on the launcher's Mods page."
echo "The mod writes mods/$name.log: it should say 'ready' when the cutscene loads."
