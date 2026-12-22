#!/bin/sh
# Writes the two pictures from towpath.html. It needs a headless Chromium; name it in CHROME.
set -eu
cd "$(dirname "$0")"
: "${CHROME:?set CHROME to a headless Chromium}"
shot() { "$CHROME" --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=1.5 \
  --window-size="$3" --screenshot="$PWD/$2" "file://$PWD/towpath.html?only=$1" 2>/dev/null; }
shot parts parts.png 1600,1160
shot thread one-thread.png 1600,710
