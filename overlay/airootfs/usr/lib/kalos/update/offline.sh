#!/usr/bin/bash
# The update's screen runs the update. If the screen cannot start, the update runs without it.
# (apply.py removes /system-update as its first act, so the link still being there means it never ran.)
cd /usr/lib/kalos/update || exit 1
cage -s -- /usr/bin/python screen.py
if [[ -L /system-update ]] && [[ ! -e /run/kalos-update/started ]]; then
  echo "Updating KalOS. Do not turn off the computer." > /dev/tty1
  /usr/bin/python -u apply.py offline
fi
exit 0
