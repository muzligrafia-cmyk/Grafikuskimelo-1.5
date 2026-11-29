"""
strings.py  --  every piece of text the app shows, in one place.

The app is written in English. To show another language, the words are
looked up at the moment they are displayed, through T(). The lookup table
comes from two plain text files in the lang folder:

    lang/en.txt   one English string per line, in a fixed order
    lang/hu.txt   the same lines, translated, in exactly the same order

Line 37 of hu.txt is the Hungarian for line 37 of en.txt. That is the whole
scheme - no keys, no markup. A missing or empty line falls back to English,
so a half-finished translation still runs.

Strings that contain a line break are written with a literal backslash-n in
the files. make_strings.py rebuilds en.txt from the code, appending any new
strings at the end so existing line numbers never move.
"""

import os

LANG_DIR = None
_table = {}
_language = "en"


def _unescape(line):
    return line.rstrip("\n").replace("\\n", "\n")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return [_unescape(l) for l in f]


def setup(lang_dir, language):
    """Load the translation for `language`. "en" (or anything missing) means
    the app shows its own English."""
    global LANG_DIR, _table, _language
    LANG_DIR = lang_dir
    _language = language or "en"
    _table = {}
    if _language == "en":
        return
    en_path = os.path.join(lang_dir, "en.txt")
    xx_path = os.path.join(lang_dir, f"{_language}.txt")
    if not (os.path.exists(en_path) and os.path.exists(xx_path)):
        return
    english = _read(en_path)
    other = _read(xx_path)
    for source, translated in zip(english, other):
        if source and translated.strip():
            _table[source] = translated


def T(text):
    """The displayed form of an English string."""
    return _table.get(text, text)


def language():
    return _language


def available(lang_dir):
    """Language codes that have a file in the lang folder, English first."""
    codes = ["en"]
    if os.path.isdir(lang_dir):
        for name in sorted(os.listdir(lang_dir)):
            if name.endswith(".txt") and name != "en.txt":
                codes.append(name[:-4])
    return codes
