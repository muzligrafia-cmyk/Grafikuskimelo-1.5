# -*- mode: python ; coding: utf-8 -*-
"""
Build recipe for A Grafikuskímélő.

    pyinstaller app.spec --noconfirm

Produces dist/Grafikuskimelo/ - a folder holding the .exe and everything it
needs. Zip that folder and hand it out.

A folder build, not a single .exe, on purpose: a one-file build unpacks
itself to a temporary directory on every launch, which is slow and is the
shape antivirus software tends to object to.
"""

import os
import sys

APP_NAME = "Grafikuskimelo"
ON_MAC = sys.platform == "darwin"
ICON = os.path.join("branding", "icon.ico")
SPLASH_IMAGE = os.path.join("branding", "splash.png")

# Read-only files that travel inside the build. On first run the app copies
# sheets, templates and assets out next to the .exe so they can be edited;
# fonts and branding stay where they are.
datas = [
    ("fonts", "fonts"),
    ("branding", "branding"),
    ("sheets", "sheets"),
    ("templates", "templates"),
    ("assets", "assets"),
    ("sample_data.xlsx", "."),
    ("GUIDE.md", "."),
]

hiddenimports = [
    "editor", "editor_model", "ui", "linkicons",
    "pdfplumber", "pdfrw", "pikepdf", "pypdfium2", "zxingcpp",
    "svglib", "reportlab.graphics.barcode",
    "PIL._tkinter_finder",
]

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "numpy.testing", "pytest", "tkinter.test"],
    noarchive=False,
)

pyz = PYZ(a.pure)

# The template editor is a screen of the same app now (the Templates tab),
# so there is one program. Grafikuskimelo.exe --editor opens it on that tab.

# Shown by the bootloader while the app unpacks - before Python is running,
# which is exactly the gap the app's own splash cannot cover. The app closes
# this one the moment it starts and puts up its own, with the progress bar.
# PyInstaller does not support this on macOS; there the app's own splash is
# the only one, which is fine - Mac builds start fast enough not to need it.
splash_parts = []
if not ON_MAC:
    splash = Splash(
        SPLASH_IMAGE,
        binaries=a.binaries,
        datas=a.datas,
        text_pos=None,
        always_on_top=True,
    )
    splash_parts = [splash]

exe = EXE(
    pyz,
    a.scripts,
    *splash_parts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,              # UPX makes antivirus software nervous
    console=False,          # no black console window behind the app
    disable_windowed_traceback=False,
    # Windows wants .ico; macOS wants .icns. The .icns is built from the same
    # SVG - see README.
    icon=os.path.join("branding", "icon.icns") if ON_MAC else ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    *([splash.binaries] if not ON_MAC else []),
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

if ON_MAC:
    # Wrap the folder into a proper .app so it double-clicks like anything
    # else on a Mac. Unsigned, so first launch is right-click > Open.
    app = BUNDLE(
        coll,
        name=APP_NAME + ".app",
        icon=os.path.join("branding", "icon.icns"),
        bundle_identifier="hu.muzli.grafikuskimelo",
    )
