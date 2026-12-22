#!/bin/sh
unset CDPATH
p=$0
while [ -L "$p" ]; do
  target=$(readlink -- "$p"; printf x)
  target=${target%?x}
  case $target in
    /*) p=$target ;;
    *) p=$(dirname -- "$p")/$target ;;
  esac
done
folder=$(cd -P -- "$(dirname -- "$p")" && pwd -P) || exit 1
exec python3 -B "$folder/status_dashboard.py" "$@"
