#!/usr/bin/env bash
set -euo pipefail

# Usage: rename_files.sh [-n] [directory]
# -n : dry-run (show actions, don't rename)
# directory : target directory (default: current dir)

dry_run=false
while getopts ":n" opt; do
  case $opt in
    n) dry_run=true ;;
    *) echo "Usage: $0 [-n] [directory]" >&2; exit 1 ;;
  esac
done
shift $((OPTIND-1))

dir="${1:-.}"
dir=$(realpath "$dir")

unique_target() {
  local target="$1"
  if [ ! -e "$target" ]; then
    printf '%s' "$target"
    return
  fi
  local d base name ext n
  d=$(dirname -- "$target")
  base=$(basename -- "$target")
  if [[ "$base" == .* && "$base" != *.* ]]; then
    # hidden file with no other dots, treat whole as name
    name="$base"
    ext=""
  else
    name="${base%.*}"
    ext=""
    if [[ "$base" == *.* ]]; then ext=".${base##*.}"; fi
  fi
  n=1
  while [ -e "$d/$name"_"$n$ext" ]; do n=$((n+1)); done
  printf '%s' "$d/$name"_"$n$ext"
}

# process depth-first so files are renamed before their parent dirs
find "$dir" -depth -print0 |
while IFS= read -r -d '' path; do
  base=$(basename -- "$path")
  newbase=$(printf '%s' "$base" | tr '[:upper:]' '[:lower:]' | sed 's/ /_/g')
  if [ "$base" = "$newbase" ]; then
    continue
  fi
  target="$(dirname -- "$path")/$newbase"
  target="$(unique_target "$target")"
  if $dry_run; then
    printf "Would rename: '%s' -> '%s'\n" "$path" "$target"
  else
    mv -v -- "$path" "$target"
  fi
done