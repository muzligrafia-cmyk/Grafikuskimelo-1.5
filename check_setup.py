"""
check_setup.py -- run this if the app won't start.

It checks everything the app needs and tells you, in plain words, what is
missing and what to do about it. It changes nothing on your computer.

Run with:  python check_setup.py
"""

import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))

problems = []
notes = []


def ok(message):
    print("  [ ok ]  " + message)


def bad(message, fix):
    print("  [ !! ]  " + message)
    problems.append((message, fix))


print()
print("Sticker Sheet Builder -- setup check")
print("=" * 58)
print()

# --- 1. Python itself ------------------------------------------------------
print("Python")
version = sys.version_info
if version >= (3, 9):
    ok(f"Python {version.major}.{version.minor}.{version.micro}")
else:
    bad(f"Python {version.major}.{version.minor} is too old.",
        "Install Python 3.9 or newer from python.org.")

# --- 2. tkinter ------------------------------------------------------------
try:
    import tkinter  # noqa: F401
    ok("tkinter (the window system) is available")
except ImportError:
    bad("tkinter is missing.",
        "On Windows: reinstall Python from python.org and make sure\n"
        "          'tcl/tk and IDLE' stays ticked during setup.\n"
        "          On a Mac: install Python from python.org, not Homebrew,\n"
        "          or run: brew install python-tk\n"
        "          On Linux: sudo apt install python3-tk")

# --- 3. the libraries ------------------------------------------------------
print()
print("Libraries")
REQUIRED = [
    ("reportlab", "reportlab", "draws the PDF"),
    ("openpyxl", "openpyxl", "reads .xlsx spreadsheets"),
    ("svglib", "svglib", "places SVG barcodes"),
    ("PIL", "pillow", "reads images"),
    ("pdfplumber", "pdfplumber", "reads client barcode sheets"),
    ("pdfrw", "pdfrw", "places PDF barcodes on labels"),
    ("pikepdf", "pikepdf", "trims barcodes out of client sheets"),
]
OPTIONAL = [
    ("pypdfium2", "pypdfium2", "shows the live preview"),
    ("zxingcpp", "zxing-cpp", "reads what the square code says"),
]

missing = []
for module, package, purpose in REQUIRED:
    try:
        __import__(module)
        ok(f"{package} -- {purpose}")
    except ImportError:
        missing.append(package)
        bad(f"{package} is not installed -- {purpose}",
            "See the pip command at the bottom.")

for module, package, purpose in OPTIONAL:
    try:
        __import__(module)
        ok(f"{package} -- {purpose}")
    except ImportError:
        missing.append(package)
        print(f"  [ -- ]  {package} is not installed -- {purpose}")
        notes.append(f"Without {package} the app still works, "
                     "but the preview panel stays empty.")

# --- 4. the files ----------------------------------------------------------
print()
print("Files and folders")
NEEDED = [
    ("app.py", "file", "the window"),
    ("labelgen.py", "file", "the PDF engine"),
    ("barcodesheet.py", "file", "the barcode sheet reader"),
    ("editor.py", "file", "the template editor"),
    ("editor_model.py", "file", "the template editor's layout engine"),
    ("splash.py", "file", "the loading screen"),
    ("strings.py", "file", "the translation lookup"),
    ("applog.py", "file", "the log writer"),
    ("ui.py", "file", "the look of the window and its pictograms"),
    ("editor.py", "file", "the template editor"),
    ("editor_model.py", "file", "the editor's layout model"),
    ("thumbnails.py", "file", "the pictures in the Pick windows"),
    ("thumbnails.py", "file", "the pictures in the Pick windows"),
    ("branding", "dir", "the icon and splash artwork"),
    ("sheets", "dir", "paper layouts"),
    ("templates", "dir", "label designs"),
    ("fonts", "dir", "the Acumin fonts"),
    ("assets", "dir", "images and barcodes"),
]

for name, kind, purpose in NEEDED:
    path = os.path.join(APP_DIR, name)
    exists = os.path.isdir(path) if kind == "dir" else os.path.isfile(path)
    if exists:
        ok(f"{name} -- {purpose}")
    else:
        bad(f"{name} is missing -- {purpose}",
            "Re-extract the zip. Keep the folder structure exactly as it is;\n"
            "          the app looks for these by name, next to app.py.")

# --- 5. the fonts specifically --------------------------------------------
FONTS = [
    "acumin-pro-extra-condensed-bold.ttf",
    "Acumin-Pro-ExtraCond-Reg.ttf",
]
for font in FONTS:
    path = os.path.join(APP_DIR, "fonts", font)
    if os.path.isfile(path) and os.path.getsize(path) > 10000:
        ok(f"fonts/{font}")
    elif os.path.isfile(path):
        bad(f"fonts/{font} is there but looks damaged (too small).",
            "Download it again -- it is a binary file and can be corrupted\n"
            "          if it was saved as text.")
    else:
        bad(f"fonts/{font} is missing.",
            "Put the .ttf file in the 'fonts' folder next to app.py.")

# --- 6. can the sheets and templates actually be read? --------------------
print()
print("Definitions")
try:
    import json
    import glob
    sheets = glob.glob(os.path.join(APP_DIR, "sheets", "*.json"))
    templates = glob.glob(os.path.join(APP_DIR, "templates", "*.json"))
    for path in sheets + templates:
        with open(path, encoding="utf-8") as f:
            json.load(f)
    if sheets:
        ok(f"{len(sheets)} paper layout(s) found")
    else:
        bad("No paper layouts in the 'sheets' folder.",
            "There should be at least one .json file in there.")
    if templates:
        ok(f"{len(templates)} template(s) found")
    else:
        bad("No templates in the 'templates' folder.",
            "There should be at least one .json file in there.")
except Exception as exc:
    bad(f"A definition file could not be read: {exc}",
        "One of the .json files has a typo in it.")

# --- verdict ---------------------------------------------------------------
print()
print("=" * 58)
if not problems:
    print()
    print("  Everything checks out. Start the app with:")
    print()
    print("      python app.py")
    print()
    for note in notes:
        print("  Note: " + note)
    print()
else:
    print()
    print(f"  {len(problems)} thing(s) need fixing:")
    print()
    for i, (message, fix) in enumerate(problems, start=1):
        print(f"  {i}. {message}")
        print(f"     -> {fix}")
        print()

if missing:
    print("  To install what's missing, copy and paste this line:")
    print()
    print("      " + sys.executable + " -m pip install " + " ".join(sorted(set(missing))))
    print()
