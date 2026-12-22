#!/bin/sh
# Puts Towpath and its Plannotator on this computer, in the versions that were tried together.
#   ./install.sh [--yes]              the same as `towpath install`, see installer/towpath
#   ./install.sh [--remove] <folder>  only the guides, into that folder or out of it
set -eu
here=$(cd "$(dirname "$0")" && pwd)
case ${1:-} in
  ''|--yes) exec "$here/installer/towpath" install "$@";;
  --remove) [ -n "${2:-}" ] || exec "$here/installer/towpath" remove; "$here/installer/guides" "$@"; echo "Towpath is gone from $2";;
  -*) echo "install.sh [--yes], or install.sh [--remove] <folder>" >&2; exit 2;;
  *) "$here/installer/guides" "$1"
     echo "Towpath $(git -C "$here" describe --always --dirty 2> /dev/null || echo '(no version)') is in $1";;
esac
