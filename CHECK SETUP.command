#!/bin/bash
# Double-click this on a Mac if the app will not start. It only looks;
# it changes nothing. Right-click > Open With > Terminal if it opens in
# a text editor instead.
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo
  echo "  Python 3 is not installed. Get it from https://www.python.org/downloads/"
  read -p "  Press Enter to close."
  exit 1
fi
python3 check_setup.py
echo
read -p "  Press Enter to close."
