#!/bin/sh
# Puts Towpath and its Plannotator on this computer, in the versions that were tried together.
#   ./install.sh [--yes]              the same as `towpath install`, see installer/towpath
#   ./install.sh --remove [--yes]     the same as `towpath remove`
#   ./install.sh [--remove] <folder>  only the guides, into that folder or out of it. A new folder needs a / in its name
set -eu
here=$(cd "$(dirname "$0")" && pwd)
usage() { sed -n '3,5s/^# *//p' "$0" >&2; exit 2; }
folder() { case $1 in -*) usage;; */*) ;; *) [ -d "$1" ] || usage;; esac; }
case ${1:-} in
  ''|--yes) exec "$here/installer/towpath" install "$@";;
  --remove)
    case ${2:-} in ''|--yes) shift; exec "$here/installer/towpath" remove "$@";; esac
    folder "$2"; "$here/installer/guides" "$@"; echo "Towpath is gone from $2";;
  *) folder "$1"; "$here/installer/guides" "$1"
     echo "Towpath $(git -C "$here" describe --always --dirty 2> /dev/null || echo '(no version)') is in $1";;
esac
