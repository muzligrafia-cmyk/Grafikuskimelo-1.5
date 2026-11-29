#!/bin/bash
# Double-click this on a Mac. If it opens in a text editor instead,
# right-click it > Open With > Terminal, or run once:  chmod +x START.command
cd "$(dirname "$0")"

echo
echo "  Starting the template editor..."
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "  Python 3 is not installed. Get it from https://www.python.org/downloads/"
  echo "  (the python.org installer includes tkinter, which the app needs)."
  read -p "  Press Enter to close."
  exit 1
fi

if ! python3 -c "import tkinter" 2>/dev/null; then
  echo "  This Python has no tkinter. Install Python from python.org rather than"
  echo "  Homebrew, or run:  brew install python-tk"
  read -p "  Press Enter to close."
  exit 1
fi

if [ ! -f ".installed" ]; then
  echo "  First run - installing what it needs. This takes a minute."
  python3 -m pip install --upgrade pip
  python3 -m pip install -r requirements.txt || { echo "  Install failed. Run: python3 check_setup.py"; read -p "  Press Enter."; exit 1; }
  echo done > .installed
fi

python3 editor.py || { echo; echo "  The app closed with an error. Run: python3 check_setup.py"; read -p "  Press Enter."; }
