"""
app.py  --  Sticker Sheet Builder

The window your project managers see. All the actual PDF work lives in
labelgen.py; this file is only the controls around it.

Run with:  python app.py
"""

import os
import re
import copy
import uuid
import datetime
import sys
import json
import glob
import traceback
import subprocess
import zipfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import labelgen as lg
import barcodesheet as bs
import splash as splashmod
import thumbnails as th
import ui
from PIL import Image, ImageTk
import applog
from applog import log
import strings
from strings import T


# Where things live differs between running the source and running a build.
# Anything the app writes to has to sit next to the .exe, because a packaged
# bundle is read-only; anything it only reads can come from either place.
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR


def resource(*parts):
    """A read-only file: next to the app if present, otherwise from the build."""
    beside = os.path.join(APP_DIR, *parts)
    if os.path.exists(beside):
        return beside
    return os.path.join(BUNDLE_DIR, *parts)


def seed_from_bundle(folder):
    """Give a fresh install its starting sheets, templates and assets.

    A packaged app ships copies of these inside itself. The first time it
    runs they get copied out to where the user can see and edit them; after
    that the copies next to the .exe are the real ones and are left alone.
    """
    import shutil
    target = os.path.join(APP_DIR, folder)
    source = os.path.join(BUNDLE_DIR, folder)
    os.makedirs(target, exist_ok=True)
    if source == target or not os.path.isdir(source):
        return
    for name in os.listdir(source):
        destination = os.path.join(target, name)
        if not os.path.exists(destination):
            try:
                shutil.copy2(os.path.join(source, name), destination)
            except OSError:
                pass


applog.setup(APP_DIR)
LANG_DIR = None     # set below, once resource() exists
SHEET_DIR = os.path.join(APP_DIR, "sheets")
TEMPLATE_DIR = os.path.join(APP_DIR, "templates")
ASSET_DIR = os.path.join(APP_DIR, "assets")
JOB_DIR = os.path.join(APP_DIR, "jobs")
AUTOSAVE_DIR = os.path.join(JOB_DIR, "autosaves")
OUT_DIR = os.path.join(APP_DIR, "out")

FONTS = {
    "acumin_display": resource("fonts", "acumin-pro-extra-condensed-bold.ttf"),
    "acumin_text": resource("fonts", "Acumin-Pro-ExtraCond-Reg.ttf"),
}



# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def trim(value):
    """1.0 -> '1',  74.25 -> '74.25'."""
    return f"{float(value):g}"


def fmt_cmyk(cmyk):
    """[0.0, 0.0, 100.0, 0.0] -> '0,0,100,0'."""
    return ",".join(trim(v) for v in cmyk)


def cmyk_to_hex(cmyk):
    """Rough screen preview of a CMYK colour. Not colour-managed - it is
    only there so the swatch in the window looks about right."""
    c, m, y, k = [float(v) / 100.0 for v in cmyk]
    r = round(255 * (1 - c) * (1 - k))
    g = round(255 * (1 - m) * (1 - k))
    b = round(255 * (1 - y) * (1 - k))
    return f"#{r:02x}{g:02x}{b:02x}"


def colour_name(cmyk):
    for name, preset in COLOUR_PRESETS:
        if [float(v) for v in cmyk] == [float(v) for v in preset]:
            return name
    return fmt_cmyk(cmyk).replace(",", "/")


def make_swatch(hex_colour, size=13):
    """A small solid square, so the colour can be seen and not just read."""
    img = tk.PhotoImage(width=size, height=size)
    img.put(hex_colour, to=(0, 0, size, size))
    # A thin grey edge, so white and very pale colours are still visible.
    img.put("#999999", to=(0, 0, size, 1))
    img.put("#999999", to=(0, size - 1, size, size))
    img.put("#999999", to=(0, 0, 1, size))
    img.put("#999999", to=(size - 1, 0, size, size))
    return img


def has_colour_block(template):
    """Does this design actually have a block the user picks the colour of?

    Single Image templates do not, so the colour picker and the Colour column
    are hidden for them rather than sitting there doing nothing.
    """
    if not template:
        return False
    return any(el.get("type") == "rect" and el.get("source") == "user_color"
               for el in template.get("elements", []))


def slugify(name):
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    return slug or "sheet"


def as_float(text, default=0.0):
    try:
        return float(str(text).replace(",", ".").strip())
    except (TypeError, ValueError):
        return default


SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(data):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError:
        pass                        # a settings file is a convenience, never a blocker


SETTINGS = load_settings()
LANG_DIR = resource("lang")
strings.setup(LANG_DIR, SETTINGS.get("language", "en"))

# These lists are built with T(), so they must come after the language is
# loaded - otherwise the colour names and dropdown choices stay English.
# Colours offered for the coloured block, as [C, M, Y, K] percentages.
COLOUR_PRESETS = [
    (T("Yellow"),  [0, 0, 100, 0]),
    (T("Cyan"),    [100, 0, 0, 0]),
    (T("Magenta"), [0, 100, 0, 0]),
    (T("Red"),     [0, 100, 100, 0]),
    (T("Green"),   [100, 0, 100, 0]),
    (T("Blue"),    [100, 100, 0, 0]),
    (T("White"),   [0, 0, 0, 0]),
]

# How wide each column should be in the sticker list. Anything not named
# here falls back to DEFAULT_WIDTH.
COLUMN_WIDTHS = {
    "product_type": 100,
    "window": 62,
    "size": 50,
    "type": 50,
    "code": 55,
    "frame": 60,
    "type_style": 120,
    "instore_name": 130,
    "project_name": 130,
    "product_name": 150,
    "ident": 250,
    "image": 118,
    "barcode": 175,
}
DEFAULT_WIDTH = 120
COPIES_WIDTH = 92
STRETCHY = {"ident"}          # the column that absorbs any spare width

# How to treat a page that a sticker only partly fills.
MODE_SECTIONED = T("One sticker type per page")
MODE_CONTINUOUS = T("Fill every slot, no waste")
MODE_LABELS = [MODE_SECTIONED, MODE_CONTINUOUS]

# Above this many pages the app stops and asks, so nobody sends 600 sheets
# to a printer because they typed an extra zero.
BIG_JOB_PAGES = 50

# What to draw so the sheet can be cut up.
CUT_NONE = T("None")
CUT_SHARED = T("Between labels that touch")
CUT_ALL = T("Around every label")
CUT_LABELS = [CUT_NONE, CUT_SHARED, CUT_ALL]
CUT_KEYS = {CUT_NONE: "none", CUT_SHARED: "shared", CUT_ALL: "all"}

# Where a label sits when its cell is bigger than it is.
ACROSS_LABELS = [(T("Left"), "left"), (T("Center"), "center"), (T("Right"), "right")]
DOWN_LABELS = [(T("Top"), "top"), (T("Center"), "center"), (T("Bottom"), "bottom")]

# How each language file is labelled on the toggle. Anything not listed
# here shows its code.
LANGUAGE_NAMES = {"en": "English", "hu": "Magyar"}

# Marks a template that will not fit the chosen paper.
TOO_BIG = "\u26a0 "

PAGE_PRESETS = [
    ("A4  (210 x 297)", 210.0, 297.0),
    ("A3  (297 x 420)", 297.0, 420.0),
    ("A5  (148 x 210)", 148.0, 210.0),
    ("Letter  (215.9 x 279.4)", 215.9, 279.4),
    (T("Custom"), None, None),
]

IMAGE_TYPES = [(T("Images"), "*.png *.jpg *.jpeg *.tif *.tiff"), (T("All files"), "*.*")]
ARTWORK_TYPES = [(T("Artwork"), "*.svg *.pdf *.png *.jpg *.jpeg *.tif *.tiff"),
                 (T("All files"), "*.*")]
SHEET_TYPES = [(T("Barcode sheet PDF"), "*.pdf"), (T("All files"), "*.*")]
DATA_TYPES = [(T("Spreadsheets"), "*.xlsx *.xlsm"), (T("All files"), "*.*")]


def remembered_dir(kind, fallback):
    """The folder the user last picked this kind of file from, if it still
    exists - a network drive can be offline, a folder can be renamed."""
    folder = SETTINGS.get("last_dir_" + kind)
    if folder and os.path.isdir(folder):
        return folder
    return fallback


def remember_dir(kind, path):
    if path:
        SETTINGS["last_dir_" + kind] = os.path.dirname(os.path.abspath(path))
        save_settings(SETTINGS)


def open_in_explorer(path):
    """Show the finished file in the OS file browser."""
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception:
        pass


def ask_three(parent, title, message, buttons):
    """A question with more than two answers.

    buttons is a list of (label, key). Returns the chosen key, or None if the
    window was closed. tkinter's messagebox only knows yes/no/cancel, and
    "Cancel" is the wrong word for "keep the paper I had".
    """
    result = {"key": None}
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.resizable(False, False)
    body = ttk.Frame(win, padding=(20, 16, 20, 14))
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=message, wraplength=440, justify="left").pack(anchor="w")
    row = ttk.Frame(body)
    row.pack(anchor="e", pady=(16, 0))

    def choose(key):
        result["key"] = key
        win.destroy()

    for index, (label, key) in enumerate(buttons):
        ttk.Button(row, text=label, command=lambda k=key: choose(k)).grid(
            row=0, column=index, padx=(6 if index else 0, 0))
    win.bind("<Escape>", lambda e: choose(None))
    win.protocol("WM_DELETE_WINDOW", lambda: choose(None))
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_height()) // 3
    win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    win.grab_set()
    parent.wait_window(win)
    return result["key"]


class CentredDialog(tk.Toplevel):
    def _centre_on(self, parent):
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 5
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")


# ---------------------------------------------------------------------------
# the row editor dialog
# ---------------------------------------------------------------------------

class SettingsDialog(CentredDialog):
    """The few preferences there are: language, and how eagerly the live
    sticker preview redraws."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(T("Settings"))
        self.resizable(False, False)
        self.transient(app)
        body = ttk.Frame(self, padding=20)
        body.grid(row=0, column=0)

        row = 0
        langs = strings.available(LANG_DIR)
        if len(langs) > 1:
            ttk.Label(body, text=T("Language"), font=ui.font(10, "semibold")).grid(
                row=row, column=0, sticky="w")
            row += 1
            app.lang_switch = ui.Segmented(
                body, [(c, LANGUAGE_NAMES.get(c, c.upper()), None) for c in langs],
                app._pick_language, small=True)
            app.lang_switch.grid(row=row, column=0, sticky="w", pady=(6, 16))
            app.lang_switch.select(strings.language())
            row += 1

        ttk.Label(body, text=T("Live sticker preview"), font=ui.font(10, "semibold")).grid(
            row=row, column=0, sticky="w")
        row += 1
        self.delay_var = tk.StringVar(value=SETTINGS.get("preview_delay", "instant"))
        for value, text in (("instant", T("Update as I type")),
                            ("relaxed", T("Update a moment after I stop typing"))):
            ttk.Radiobutton(body, text=text, value=value, variable=self.delay_var,
                            command=self._delay_chosen).grid(
                row=row, column=0, sticky="w", pady=(6, 0))
            row += 1
        ttk.Label(body, text=T("If the preview feels slow while you type, pick the second one."),
                  foreground="#777", wraplength=320, justify="left").grid(
            row=row, column=0, sticky="w", pady=(6, 0))
        row += 1

        ttk.Label(body, text=T("Your work"), font=ui.font(10, "semibold")).grid(
            row=row, column=0, sticky="w", pady=(18, 0))
        row += 1
        self.autosave_var = tk.BooleanVar(value=SETTINGS.get("autosave", True))
        ttk.Checkbutton(body, text=T("Save my work automatically"), variable=self.autosave_var,
                        command=self._work_chosen).grid(row=row, column=0, sticky="w", pady=(6, 0))
        row += 1
        ttk.Label(body, text=T("The sticker list is copied into the jobs folder as you work, under the date and a random id, so a crash or a closed window loses nothing. Old copies tidy themselves away."),
                  foreground="#777", wraplength=320, justify="left").grid(
            row=row, column=0, sticky="w", pady=(4, 0))
        row += 1
        self.confirm_var = tk.BooleanVar(value=SETTINGS.get("confirm_quit", True))
        ttk.Checkbutton(body, text=T("Ask before quitting with unsaved stickers"),
                        variable=self.confirm_var, command=self._work_chosen).grid(
            row=row, column=0, sticky="w", pady=(10, 0))
        row += 1
        ttk.Button(body, text=T("Show autosaved jobs"), command=self._show_autosaves).grid(
            row=row, column=0, sticky="w", pady=(10, 0))
        row += 1

        ttk.Button(body, text=T("Close"), command=self.destroy).grid(
            row=row, column=0, sticky="e", pady=(18, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._centre_on(app)
        self.grab_set()

    def _work_chosen(self):
        SETTINGS["autosave"] = bool(self.autosave_var.get())
        SETTINGS["confirm_quit"] = bool(self.confirm_var.get())
        save_settings(SETTINGS)
        if SETTINGS["autosave"]:
            self.app._queue_autosave()

    def _show_autosaves(self):
        os.makedirs(AUTOSAVE_DIR, exist_ok=True)
        self.app._open_file(AUTOSAVE_DIR)

    def _delay_chosen(self):
        SETTINGS["preview_delay"] = self.delay_var.get()
        save_settings(SETTINGS)

    def destroy(self):
        self.app.lang_switch = None
        super().destroy()


class QuitDialog(CentredDialog):
    """Asked on the way out when the sticker list has not been saved anywhere."""

    def __init__(self, app, count):
        super().__init__(app)
        self.choice = None
        self.title(T("Quit without saving?"))
        self.resizable(False, False)
        self.transient(app)
        body = ttk.Frame(self, padding=20)
        body.grid(row=0, column=0)
        ttk.Label(body, text=T("You have {n} sticker(s) that have not been saved as a job or made into a PDF.\n\nIf you quit now they will be lost.").format(n=count),
                  wraplength=380, justify="left").grid(row=0, column=0, columnspan=3, sticky="w")
        self.dont_ask_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text=T("Don't ask me again"), variable=self.dont_ask_var).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(14, 0))
        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=3, sticky="e", pady=(16, 0))
        ttk.Button(buttons, text=T("Stay"), command=lambda: self._pick(None)).pack(side="left", padx=4)
        ttk.Button(buttons, text=T("Quit anyway"), command=lambda: self._pick("quit")).pack(side="left", padx=4)
        ttk.Button(buttons, text=T("Save job, then quit"), style="Accent.TButton",
                   command=lambda: self._pick("save")).pack(side="left", padx=4)
        self.bind("<Escape>", lambda e: self._pick(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self._pick(None))
        self._centre_on(app)
        self.grab_set()

    @property
    def dont_ask(self):
        return self.dont_ask_var.get()

    def _pick(self, choice):
        self.choice = choice
        self.destroy()


class _TextVar:
    """Lets a multi-line Text box answer .get() like an ordinary Entry's variable."""

    def __init__(self, widget):
        self.widget = widget

    def get(self):
        return self.widget.get("1.0", "end-1c")

    def set(self, value):
        self.widget.delete("1.0", "end")
        self.widget.insert("1.0", value)


class RowDialog(CentredDialog):
    """Add or edit one sticker."""

    SKETCH = 340

    def _is_multiline(self, key):
        """True when the template lets this field run over several lines."""
        for el in (self.template or {}).get("elements", []):
            if el.get("source") == "column:" + key and el.get("type") == "text_block":
                return bool(el.get("wrap")) and int(el.get("max_lines", 1)) > 1
        return False

    def __init__(self, parent, fields, row=None, title=None,
                 per_page=0, colour=True, template=None):
        super().__init__(parent)
        self.title(title or T("Add sticker"))
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.template = template
        self.fields = fields
        self.numbers = {key: n for n, (key, _, _) in enumerate(fields, start=1)}
        self.sketch_photo = None
        self._active = None
        self._preview_job = None
        row = row or {}

        self.vars = {}
        self.per_page = per_page
        self.wants_colour = colour
        self.colour = list(row.get("window_block_color", [0, 0, 100, 0]))

        outer = ttk.Frame(self, padding=16)
        outer.grid(row=0, column=0, sticky="nsew")
        body = ttk.Frame(outer)
        body.grid(row=0, column=0, sticky="n")

        # The design, drawn beside the form, with each field's area numbered
        # to match its row. Clicking into a field lights its area up, so
        # nobody has to remember which box "Ident" is.
        if template is not None:
            side = ttk.Frame(outer, padding=(20, 0, 0, 0))
            side.grid(row=0, column=1, sticky="n")
            ttk.Label(side, text=T("Where each field goes"),
                      foreground="#555").grid(row=0, column=0, sticky="w", pady=(0, 6))
            self.sketch = tk.Label(side, background="white", relief="solid",
                                   borderwidth=1)
            self.sketch.grid(row=1, column=0)
            self._draw_sketch(None)

        r = 0
        for key, label, kind in fields:
            ttk.Label(body, text=T(label)).grid(
                row=r, column=0, sticky="w", pady=4, padx=(0, 10))
            if isinstance(kind, tuple) and kind[0] == "choice":
                options = kind[1]
                current = str(row.get(key, "")).strip()
                match = next((o for o in options if o.lower() == current.lower()),
                             options[0])
                var = tk.StringVar(value=match)
                self.vars[key] = var
                combo = ttk.Combobox(body, textvariable=var, values=options, width=24,
                                     state="readonly")
                combo.grid(row=r, column=1, sticky="w", pady=4)
                combo.bind("<FocusIn>", lambda e, k=key: self._draw_sketch(k))
                r += 1
                continue

            if kind == "text" and self._is_multiline(key):
                # A box several lines tall: Enter starts a new line here
                # instead of closing the window. Ctrl+Enter closes it.
                box = tk.Text(body, width=46, height=3, wrap="word", undo=True,
                              font=ttk.Style().lookup("TEntry", "font") or "TkDefaultFont",
                              relief="solid", borderwidth=1, padx=3, pady=2)
                box.insert("1.0", str(row.get(key, "")))
                box.grid(row=r, column=1, sticky="we", pady=4)
                box.bind("<Return>", lambda e: (e.widget.insert("insert", "\n"), "break")[1])
                box.bind("<KP_Enter>", lambda e: (e.widget.insert("insert", "\n"), "break")[1])
                box.bind("<Control-Return>", lambda e: (self._ok(), "break")[1])
                box.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
                box.bind("<Shift-Tab>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])
                box.bind("<FocusIn>", lambda e, k=key: self._draw_sketch(k))
                self.vars[key] = _TextVar(box)
                r += 1
                continue

            var = tk.StringVar(value=str(row.get(key, "")))
            self.vars[key] = var
            entry = ttk.Entry(body, textvariable=var, width=46)
            entry.grid(row=r, column=1, sticky="we", pady=4)
            entry.bind("<FocusIn>", lambda e, k=key: self._draw_sketch(k))

            if kind == "image":
                ttk.Button(body, text=T("Browse..."), width=10,
                           command=lambda v=var: self._browse(v, IMAGE_TYPES)
                           ).grid(row=r, column=2, padx=(8, 0))
            elif kind == "artwork":
                picks = ttk.Frame(body)
                picks.grid(row=r, column=2, padx=(8, 0), sticky="w")
                ttk.Button(picks, text=T("Browse..."), width=10,
                           command=lambda v=var: self._browse(v, ARTWORK_TYPES)
                           ).grid(row=0, column=0)
                ttk.Button(picks, text=T("From sheet..."), width=13,
                           command=lambda v=var: self._from_sheet(v)
                           ).grid(row=0, column=1, padx=(4, 0))
            r += 1

        # How many to print. Blank keeps the old behaviour: one full sheet.
        ttk.Label(body, text=T("Copies")).grid(row=r, column=0, sticky="w",
                                            pady=4, padx=(0, 10))
        copies = ttk.Frame(body)
        copies.grid(row=r, column=1, sticky="w", pady=4)
        self.copies_var = tk.StringVar(value=str(row.get("custom_amount", "")).strip())
        entry = ttk.Entry(copies, textvariable=self.copies_var, width=10)
        entry.grid(row=0, column=0)
        self.copies_note = ttk.Label(copies, text=T(""), foreground="#777")
        self.copies_note.grid(row=0, column=1, padx=(10, 0))
        self.copies_var.trace_add("write", lambda *a: self._copies_changed())
        self._copies_changed()
        r += 1

        if not self.wants_colour:
            self.colour_var = tk.StringVar(value=colour_name(self.colour))
            self.cmyk_var = tk.StringVar(value=fmt_cmyk(self.colour))
            self.swatch = None
            self._finish(body, r)
            return

        ttk.Label(body, text=T("Block colour")).grid(row=r, column=0, sticky="w",
                                                  pady=4, padx=(0, 10))
        picker = ttk.Frame(body)
        picker.grid(row=r, column=1, sticky="w", pady=4)

        self.colour_var = tk.StringVar(value=colour_name(self.colour))
        combo = ttk.Combobox(picker, textvariable=self.colour_var, width=14,
                             state="readonly",
                             values=[n for n, _ in COLOUR_PRESETS])
        combo.grid(row=0, column=0)
        combo.bind("<<ComboboxSelected>>", self._preset_chosen)
        combo.bind("<FocusIn>", lambda e: self._draw_sketch("__colour__"))

        ttk.Label(picker, text=T("  or C,M,Y,K ")).grid(row=0, column=1)
        self.cmyk_var = tk.StringVar(value=fmt_cmyk(self.colour))
        cmyk_entry = ttk.Entry(picker, textvariable=self.cmyk_var, width=14)
        cmyk_entry.grid(row=0, column=2)
        cmyk_entry.bind("<KeyRelease>", self._cmyk_typed)

        self.swatch = tk.Label(body, width=6, relief="solid", borderwidth=1,
                               background=cmyk_to_hex(self.colour))
        self.swatch.grid(row=r, column=2, sticky="we", padx=(8, 0), pady=4)
        r += 1


        self._finish(body, r)

    def _finish(self, body, r):
        # redraw the preview whenever anything is typed, picked or pasted
        for var in self.vars.values():
            if isinstance(var, _TextVar):
                for seq in ("<KeyRelease>", "<<Paste>>", "<<Cut>>", "<<Undo>>"):
                    var.widget.bind(seq, self._queue_preview, add="+")
            else:
                var.trace_add("write", self._queue_preview)
        self._draw_sketch(None)
        ttk.Separator(body, orient="horizontal").grid(
            row=r, column=0, columnspan=3, sticky="we", pady=12)
        r += 1

        buttons = ttk.Frame(body)
        buttons.grid(row=r, column=0, columnspan=3, sticky="e")
        ttk.Button(buttons, text=T("Cancel"), command=self.destroy).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text=T("OK"), style="Accent.TButton", command=self._ok).grid(row=0, column=1)

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self._centre_on(self.master)
        self.grab_set()

    def _draw_sketch(self, highlight):
        """Show the label. The active field is outlined; everything else is
        the label as it will print, redrawn as the fields change."""
        self._active = highlight
        self._render_now()

    def _queue_preview(self, *_):
        """Redraw soon. 'As I type' redraws on the very next idle moment
        (typing bursts merge into one redraw); 'a moment after' waits for a
        pause - the Settings gear has the choice."""
        if self.template is None:
            return
        if self._preview_job is not None:
            try:
                self.after_cancel(self._preview_job)
            except tk.TclError:
                pass
        delay = 1 if SETTINGS.get("preview_delay", "instant") == "instant" else 250
        self._preview_job = self.after(delay, self._render_now)

    def _current_row(self):
        row = {k: v.get().strip() for k, v in self.vars.items()}
        if self.wants_colour:
            row["window_block_color"] = self.colour
        return row

    def _render_now(self):
        self._preview_job = None
        if self.template is None:
            return
        from PIL import Image, ImageTk
        try:
            image = self._live_image()
        except Exception:
            log.exception("live preview failed, showing the sketch")
            image = None
        try:
            if image is None:
                image = th.template_thumbnail(self.template, self.SKETCH,
                                              highlight=self._active)
            flat = Image.new("RGB", image.size, "white")
            flat.paste(image, mask=image.split()[3])
            self.sketch_photo = ImageTk.PhotoImage(flat, master=self)
            self.sketch.configure(image=self.sketch_photo)
        except Exception:
            self.sketch.configure(text=T("(no preview)"), image="")

    def _live_image(self):
        """One label, drawn by the real renderer, as a picture. None if the
        preview library is not there (the sketch is shown instead)."""
        try:
            import pypdfium2 as pdfium
        except ImportError:
            return None
        tpl = self.template
        dw = float(tpl.get("design_width", 100) or 100)
        dh = float(tpl.get("design_height", 70) or 70)
        # a "sheet" that is exactly one label
        sheet = {"id": "_live", "page_width": dw, "page_height": dh,
                 "label_width": dw, "label_height": dh, "columns": 1, "rows": 1,
                 "margin_top": 0.0, "margin_bottom": 0.0, "margin_left": 0.0,
                 "margin_right": 0.0, "gap_x": 0.0, "gap_y": 0.0,
                 "corner_radius": 0.0, "cut_guide_width": 0.176}
        renderer = lg.SheetRenderer(sheet, tpl, ASSET_DIR)
        row = self._current_row()
        os.makedirs(OUT_DIR, exist_ok=True)
        tmp = os.path.join(OUT_DIR, "_live_preview.pdf")
        renderer.render([row], tmp)

        scale_px, _, _ = th._fit(dw, dh, self.SKETCH)
        doc = pdfium.PdfDocument(tmp)
        try:
            real = doc[0].render(scale=2 * scale_px / (72 / 25.4)).to_pil()
        finally:
            doc.close()

        # parts with nothing in them yet stay as the grey placeholder boxes
        placeholders = []
        for el in tpl.get("elements", []):
            src = el.get("source", "")
            if not src.startswith("column:") or el.get("choices"):
                continue
            value = row.get(src.split(":", 1)[1], "")
            kind = el.get("type")
            if kind in ("image", "vector"):
                if renderer._resolve(value) is None:
                    placeholders.append(el)
            elif kind in ("text", "text_block") and not str(value).strip():
                placeholders.append(el)
        return th.live_preview(tpl, real, placeholders, self._active, self.SKETCH)

    def _copies_changed(self, *_):
        raw = self.copies_var.get().strip()
        if not raw:
            self.copies_note.configure(
                text=T("leave blank for one full sheet ({n})").format(n=self.per_page),
                foreground="#777")
            return
        try:
            count = int(float(raw.replace(",", ".")))
        except ValueError:
            self.copies_note.configure(text=T("that is not a number"),
                                       foreground="#b3261e")
            return
        if count < 1:
            self.copies_note.configure(text=T("must be at least 1"),
                                       foreground="#b3261e")
            return
        pages = -(-count // self.per_page) if self.per_page else 0
        self.copies_note.configure(
            text=(T("{count} labels = 1 page") if pages == 1
                  else T("{count} labels = {pages} pages")).format(count=count, pages=pages),
            foreground="#555")

    def _browse(self, var, types):
        kind = "image" if types is IMAGE_TYPES else "artwork"
        start = remembered_dir(kind, ASSET_DIR if os.path.isdir(ASSET_DIR) else APP_DIR)
        path = filedialog.askopenfilename(parent=self, initialdir=start,
                                          filetypes=types)
        if not path:
            return
        remember_dir(kind, path)
        # Store a bare filename when the file already lives in assets/,
        # so jobs stay portable between machines.
        # normcase, because Windows treats C:\App\Assets and c:\app\assets
        # as the same folder and a plain comparison would not.
        here = os.path.normcase(os.path.dirname(os.path.abspath(path)))
        if here == os.path.normcase(os.path.abspath(ASSET_DIR)):
            var.set(os.path.basename(path))
        else:
            var.set(path)

    def _from_sheet(self, var):
        """Pick a barcode out of a whole client sheet PDF."""
        path = filedialog.askopenfilename(parent=self, filetypes=SHEET_TYPES,
                                          title=T("Open a barcode sheet"),
                                          initialdir=remembered_dir("sheet", APP_DIR))
        if not path:
            return
        remember_dir("sheet", path)
        dialog = BarcodeSheetDialog(self, path)
        self.wait_window(dialog)
        if dialog.result:
            var.set(dialog.result)

    def _preset_chosen(self, _event=None):
        for name, preset in COLOUR_PRESETS:
            if name == self.colour_var.get():
                self.colour = list(preset)
                self.cmyk_var.set(fmt_cmyk(preset))
                self.swatch.configure(background=cmyk_to_hex(preset))
                self._queue_preview()
                return

    def _cmyk_typed(self, _event=None):
        try:
            parts = [float(p) for p in self.cmyk_var.get().split(",")]
            if len(parts) != 4 or any(p < 0 or p > 100 for p in parts):
                return
        except ValueError:
            return
        self.colour = parts
        self.colour_var.set(colour_name(parts))
        self.swatch.configure(background=cmyk_to_hex(parts))
        self._queue_preview()

    def _ok(self):
        row = {k: v.get().strip() for k, v in self.vars.items()}
        row["custom_amount"] = self.copies_var.get().strip()
        if self.wants_colour:
            row["window_block_color"] = self.colour
        self.result = row
        self.destroy()



# ---------------------------------------------------------------------------
# picking a barcode out of a client sheet
# ---------------------------------------------------------------------------

class BarcodeSheetDialog(CentredDialog):
    """Browse a client barcode sheet and take one barcode out of it.

    Clients send whole sheets - a grid of the same barcode repeated, with a
    summary block where the article changes. This reads the sheet, lists what
    is on it, and crops the chosen barcode into its own file.
    """

    def __init__(self, parent, path):
        super().__init__(parent)
        self.title(T("Choose a barcode"))
        self.transient(parent)
        self.geometry("880x560")
        self.minsize(760, 480)
        self.result = None
        self.path = path
        self.entries = []
        self.preview_image = None

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0, minsize=300)
        body.rowconfigure(1, weight=1)

        ttk.Label(body, text=os.path.basename(path),
                  font=("TkDefaultFont", 10, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        columns = ("page", "article", "description", "quantity")
        self.tree = ttk.Treeview(body, columns=columns, show="headings",
                                 selectmode="browse")
        for key, label, width in (("page", "Page", 60),
                                  ("article", "Article", 90),
                                  ("description", "Description", 280),
                                  ("quantity", "Qty", 55)):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, minwidth=45,
                             stretch=(key == "description"), anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        scroll.grid(row=1, column=0, sticky="nse")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_preview())
        self.tree.bind("<Double-1>", lambda e: self._ok())

        right = ttk.LabelFrame(body, text=T(" This barcode "), padding=10)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        self.preview_label = ttk.Label(right, anchor="center", foreground="#777",
                                       text=T("Select a page to see its barcode."))
        self.preview_label.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        self.detail = ttk.Label(right, justify="left", foreground="#555")
        self.detail.grid(row=1, column=0, sticky="w")
        self.decoded = ttk.Label(right, justify="left", foreground="#777",
                                 wraplength=280)
        self.decoded.grid(row=2, column=0, sticky="w", pady=(8, 0))

        self.note = ttk.Label(body, text=T(""), foreground="#8a6d00", wraplength=820,
                              justify="left")
        self.note.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text=T("Select area by hand..."),
                   command=self.manual_crop).grid(row=0, column=0, padx=(0, 16))
        ttk.Button(buttons, text=T("Cancel"), command=self.destroy).grid(row=0, column=1, padx=4)
        self.ok_button = ttk.Button(buttons, text=T("Use this barcode"), style="Accent.TButton",
                                    command=self._ok, state="disabled")
        self.ok_button.grid(row=0, column=2)

        self.bind("<Escape>", lambda e: self.destroy())
        self._centre_on(parent)
        self.after(50, self.load)
        self.grab_set()

    # -- reading the sheet --------------------------------------------------
    def load(self):
        self.note.configure(text=T("Reading the sheet..."), foreground="#555")
        self.update_idletasks()
        try:
            self.entries = bs.scan(self.path)
        except bs.SheetError as exc:
            messagebox.showerror(T("Not a barcode sheet"), str(exc), parent=self)
            self.destroy()
            return
        except Exception as exc:
            messagebox.showerror(T("Could not read that PDF"), str(exc), parent=self)
            self.destroy()
            return

        for i, entry in enumerate(self.entries):
            self.tree.insert("", "end", iid=str(i), values=(
                entry["page"], entry["article"] or "?",
                entry["description"] or "", entry["quantity"] or ""))

        articles = len({e["article"] for e in self.entries})
        messages = [T("{pages} pages, {articles} different article(s).").format(pages=len(self.entries), articles=articles)]
        try:
            missing = bs.unembedded_fonts(self.path)
        except Exception:
            missing = []
        if missing:
            messages.append(
                "Warning: this sheet refers to " + ", ".join(missing)
                + " without carrying the font. Those letters may come out "
                  "wrong at the printer. Ask the client to re-export it with "
                  "fonts embedded.")
        self.note.configure(text=T("  ").join(messages),
                            foreground="#8a6d00" if missing else "#555")

        if self.entries:
            self.tree.selection_set("0")
            self.tree.focus("0")

    # -- preview -------------------------------------------------------------
    def selected(self):
        sel = self.tree.selection()
        return self.entries[int(sel[0])] if sel else None

    def show_preview(self):
        entry = self.selected()
        if not entry:
            return
        self.ok_button.configure(state="normal")
        self.detail.configure(
            text=T("Article {article}\n{description}\nQuantity {quantity}   ·   {date}").format(**entry))
        self.decoded.configure(text=T("Reading the square code..."), foreground="#777")
        try:
            import pypdfium2 as pdfium
            from PIL import ImageTk
        except ImportError:
            self.preview_label.configure(text=T("Preview needs pypdfium2."))
            return
        try:
            os.makedirs(OUT_DIR, exist_ok=True)
            tmp = os.path.join(OUT_DIR, "_barcode_preview.pdf")
            bs.extract(self.path, entry["page"], tmp)
            doc = pdfium.PdfDocument(tmp)
            image = doc[0].render(scale=3.2).to_pil()
            doc.close()
            image.thumbnail((280, 190))
            self.preview_image = ImageTk.PhotoImage(image)
            self.preview_label.configure(image=self.preview_image, text=T(""))
            self._show_decoded(tmp)
        except Exception as exc:
            self.preview_label.configure(image="", text=f"Preview failed:\n{exc}")

    def _show_decoded(self, crop_path):
        """What the Data Matrix actually says - the destination in particular,
        since that is the one thing the printed text does not show."""
        info = bs.describe_payload(bs.decode_datamatrix(crop_path))
        if not info:
            self.decoded.configure(text=T("Square code: could not be read."), foreground="#777")
            return
        if "destination" not in info:
            self.decoded.configure(text=T("Square code: ") + info["raw"][:40], foreground="#777")
            return
        self.decoded.configure(
            text=T("Square code says:  article {article}  ·  qty {quantity}  ·  EAN {ean}  ·  destination {destination}").format(**info),
            foreground="#1a7f37")

    # -- taking it ------------------------------------------------------------
    def manual_crop(self):
        """Fall back to drawing the box by hand.

        Available at any time, not only when the automatic read fails - if a
        client changes their layout tomorrow, this still works.
        """
        entry = self.selected()
        start = entry["page"] if entry else 1
        dialog = ManualCropDialog(self, self.path, start)
        self.wait_window(dialog)
        if not dialog.result:
            return
        page, box = dialog.result
        match = next((e for e in self.entries if e["page"] == page), {})
        self.save_barcode(match, page, box=box, manual=True)

    def save_barcode(self, entry, page, box=None, manual=False):
        """Crop the barcode into assets and hand back the filename.

        Two barcodes can share an article number and still be different -
        same product, different destination in the Data Matrix. So the name
        carries the source document and page too, and identical bytes are
        recognised and reused rather than saved twice.
        """
        os.makedirs(ASSET_DIR, exist_ok=True)
        name = bs.suggested_name(entry, self.path, page, manual=manual)
        out = os.path.join(ASSET_DIR, name)

        try:
            temporary = os.path.join(OUT_DIR, "_barcode_new.pdf")
            os.makedirs(OUT_DIR, exist_ok=True)
            bs.extract(self.path, page, temporary, box=box)
        except Exception as exc:
            log.exception("barcode extraction failed: %s page %s", self.path, page)
            messagebox.showerror(T("Could not take that barcode"), str(exc), parent=self)
            return
        log.info("barcode extracted: %s page %s%s", os.path.basename(self.path), page,
                 " (manual box)" if box else "")

        if os.path.exists(out) and bs.content_hash(out) == bs.content_hash(temporary):
            os.remove(temporary)            # already have this exact barcode
        else:
            # Same name, different artwork: keep both under separate names.
            if os.path.exists(out):
                stem, ext = os.path.splitext(name)
                fingerprint = bs.content_hash(temporary)[:6]
                name = f"{stem}_{fingerprint}{ext}"
                out = os.path.join(ASSET_DIR, name)
            os.replace(temporary, out)

        self.result = name
        self.destroy()

    def _ok(self):
        entry = self.selected()
        if entry:
            self.save_barcode(entry, entry["page"])



class ManualCropDialog(CentredDialog):
    """Draw a box round a barcode by hand.

    The automatic reader copes with the sheets we have seen, but a client can
    change their layout at any time. This is the way out of that: whatever the
    page looks like, you can always draw a rectangle round the artwork.

    A whole A4 of 65 tiny barcodes is unworkable at fit-to-window size, so the
    page zooms and scrolls. Zoom with the buttons or Ctrl+wheel; scroll with
    the wheel, Shift+wheel sideways, or drag with the right mouse button.

    A rough drag is enough. On release the box snaps onto the ink inside it
    and gains a 1 mm margin, so nothing can be clipped by a shaky hand.
    """

    VIEW_W, VIEW_H = 820, 640
    ZOOM_STEPS = [1.0, 1.5, 2.0, 3.0, 4.0, 6.0]
    MAX_PIXELS = 4200                   # longest side we will render

    def __init__(self, parent, path, page_number=1):
        super().__init__(parent)
        self.title(T("Select the barcode by hand"))
        self.transient(parent)
        self.result = None
        self.path = path
        self.page = page_number
        self.fit_scale = 1.0            # points -> pixels at fit-to-window
        self.zoom = 1.0                 # multiplier on top of fit_scale
        self.page_image = None
        self.page_size_pt = (595, 842)
        self.snapped = None             # (x0, top, x1, bottom) in PDF points
        self.drag_start = None
        self.rect_id = None
        self.pan_start = None

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)

        head = ttk.Frame(body)
        head.pack(fill="x", pady=(0, 8))
        ttk.Label(head, text=T("Page")).grid(row=0, column=0)
        self.page_var = tk.StringVar(value=str(page_number))
        spin = ttk.Spinbox(head, from_=1, to=9999, width=6,
                           textvariable=self.page_var, command=self.load_page)
        spin.grid(row=0, column=1, padx=(6, 18))
        spin.bind("<Return>", lambda e: self.load_page())

        ttk.Label(head, text=T("Zoom")).grid(row=0, column=2)
        ttk.Button(head, text=T("\u2212"), width=3,
                   command=lambda: self.zoom_by(-1)).grid(row=0, column=3, padx=(6, 2))
        self.zoom_label = ttk.Label(head, text=T("Fit"), width=6, anchor="center")
        self.zoom_label.grid(row=0, column=4)
        ttk.Button(head, text=T("+"), width=3,
                   command=lambda: self.zoom_by(+1)).grid(row=0, column=5, padx=(2, 6))
        ttk.Button(head, text=T("Fit"), width=4,
                   command=lambda: self.set_zoom(1.0)).grid(row=0, column=6, padx=(0, 18))
        ttk.Label(head, text=T("Ctrl+wheel zooms. Drag a box round one barcode; it tightens onto the artwork by itself."),
                  foreground="#555").grid(row=0, column=7, sticky="w")

        frame = ttk.Frame(body)
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(frame, background="#dddddd", highlightthickness=1,
                                highlightbackground="#999999", cursor="crosshair",
                                width=self.VIEW_W, height=self.VIEW_H)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vbar = ttk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        hbar = ttk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="we")
        self.canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<ButtonPress-3>", self.on_pan_start)
        self.canvas.bind("<B3-Motion>", self.on_pan)
        self.canvas.bind("<Control-MouseWheel>", self.on_zoom_wheel)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<Shift-MouseWheel>", self.on_shift_wheel)
        for num, direction in ((4, -1), (5, 1)):        # Linux wheel events
            self.canvas.bind(f"<Button-{num}>",
                             lambda e, d=direction: self._scroll(e, d, False))
            self.canvas.bind(f"<Shift-Button-{num}>",
                             lambda e, d=direction: self._scroll(e, d, True))
            self.canvas.bind(f"<Control-Button-{num}>",
                             lambda e, d=direction: self.zoom_by(-d, e))

        self.readout = ttk.Label(body, text=T("Nothing selected yet."), foreground="#555")
        self.readout.pack(anchor="w", pady=(8, 0))

        buttons = ttk.Frame(body)
        buttons.pack(anchor="e", pady=(10, 0))
        ttk.Button(buttons, text=T("Cancel"), command=self.destroy).grid(row=0, column=0, padx=4)
        self.ok_button = ttk.Button(buttons, text=T("Use this area"), style="Accent.TButton",
                                    command=self._ok, state="disabled")
        self.ok_button.grid(row=0, column=1)

        self.bind("<Escape>", lambda e: self.destroy())
        self.after(50, self.load_page)
        self._centre_on(parent)
        self.grab_set()

    # -- the page ------------------------------------------------------------
    @property
    def scale(self):
        return self.fit_scale * self.zoom

    def load_page(self):
        try:
            import pypdfium2 as pdfium
        except ImportError:
            messagebox.showerror(T("Missing library"),
                                 T("Manual selection needs pypdfium2 and pillow."),
                                 parent=self)
            self.destroy()
            return
        try:
            page_number = max(1, int(float(self.page_var.get())))
        except ValueError:
            return
        try:
            doc = pdfium.PdfDocument(self.path)
            page_number = min(page_number, len(doc))
            self.page = page_number
            self.page_var.set(str(page_number))
            self.page_size_pt = doc[page_number - 1].get_size()
            doc.close()
        except Exception as exc:
            messagebox.showerror(T("Could not open that page"), str(exc), parent=self)
            return

        pt_w, pt_h = self.page_size_pt
        self.fit_scale = min(self.VIEW_W / pt_w, self.VIEW_H / pt_h)
        self.snapped, self.rect_id = None, None
        self.ok_button.configure(state="disabled")
        self.readout.configure(text=T("Nothing selected yet."), foreground="#555")
        self.set_zoom(1.0)

    def render(self):
        """Draw the page at the current zoom and put the selection back."""
        import pypdfium2 as pdfium
        from PIL import ImageTk
        scale = self.scale
        pt_w, pt_h = self.page_size_pt
        longest = max(pt_w, pt_h) * scale
        if longest > self.MAX_PIXELS:         # keep memory sane on big pages
            scale = self.MAX_PIXELS / max(pt_w, pt_h)
            self.zoom = scale / self.fit_scale
        try:
            doc = pdfium.PdfDocument(self.path)
            image = doc[self.page - 1].render(scale=scale).to_pil()
            doc.close()
        except Exception as exc:
            messagebox.showerror(T("Could not draw that page"), str(exc), parent=self)
            return
        self.page_image = ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.page_image)
        self.canvas.configure(scrollregion=(0, 0, image.width, image.height))
        self.rect_id = None
        if self.snapped:
            self._draw_snapped()
        self.zoom_label.configure(
            text=T("Fit") if abs(self.zoom - 1.0) < 0.01 else f"{self.zoom:g}\u00d7")

    # -- zoom and scroll -----------------------------------------------------
    def set_zoom(self, zoom, anchor=None):
        """Change zoom, keeping the same spot of the page under `anchor`
        (a canvas point) or under the centre of the view if none given."""
        old = self.scale
        if anchor is None:
            anchor = (self.canvas.canvasx(self.VIEW_W / 2),
                      self.canvas.canvasy(self.VIEW_H / 2))
            view_offset = (self.VIEW_W / 2, self.VIEW_H / 2)
        else:
            view_offset = (anchor[0] - self.canvas.canvasx(0),
                           anchor[1] - self.canvas.canvasy(0))
        page_pt = (anchor[0] / old, anchor[1] / old)      # what is under the anchor

        self.zoom = max(self.ZOOM_STEPS[0], min(zoom, self.ZOOM_STEPS[-1]))
        self.render()

        new = self.scale
        pt_w, pt_h = self.page_size_pt
        total_w, total_h = pt_w * new, pt_h * new
        target_x = page_pt[0] * new - view_offset[0]
        target_y = page_pt[1] * new - view_offset[1]
        if total_w > self.VIEW_W:
            self.canvas.xview_moveto(max(0.0, min(target_x / total_w, 1.0)))
        if total_h > self.VIEW_H:
            self.canvas.yview_moveto(max(0.0, min(target_y / total_h, 1.0)))

    def zoom_by(self, direction, event=None):
        steps = self.ZOOM_STEPS
        nearest = min(range(len(steps)), key=lambda i: abs(steps[i] - self.zoom))
        index = max(0, min(nearest + direction, len(steps) - 1))
        anchor = None
        if event is not None:
            anchor = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        self.set_zoom(steps[index], anchor)

    def on_zoom_wheel(self, event):
        self.zoom_by(1 if event.delta > 0 else -1, event)

    def on_wheel(self, event):
        self._scroll(event, -1 if event.delta > 0 else 1, False)

    def on_shift_wheel(self, event):
        self._scroll(event, -1 if event.delta > 0 else 1, True)

    def _scroll(self, event, direction, sideways):
        if sideways:
            self.canvas.xview_scroll(direction * 3, "units")
        else:
            self.canvas.yview_scroll(direction * 3, "units")

    def on_pan_start(self, event):
        self.canvas.scan_mark(event.x, event.y)

    def on_pan(self, event):
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    # -- dragging -------------------------------------------------------------
    def on_press(self, event):
        self.drag_start = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            *self.drag_start, *self.drag_start, outline="#006837", width=2)

    def on_drag(self, event):
        if not self.drag_start or not self.rect_id:
            return
        self.canvas.coords(self.rect_id, *self.drag_start,
                           self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))

    def on_release(self, event):
        if not self.drag_start:
            return
        x0, y0 = self.drag_start
        x1, y1 = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        self.drag_start = None
        if abs(x1 - x0) < 6 or abs(y1 - y0) < 6:
            return

        scale = self.scale
        rect = (min(x0, x1) / scale, min(y0, y1) / scale,
                max(x0, x1) / scale, max(y0, y1) / scale)
        try:
            snapped = bs.ink_in_rect(self.path, self.page, rect)
        except Exception as exc:
            self.readout.configure(text=f"Could not read that area: {exc}",
                                   foreground="#b3261e")
            return
        if snapped is None:
            self.readout.configure(
                text=T("Nothing in that box. Try again round the artwork."),
                foreground="#b3261e")
            self.ok_button.configure(state="disabled")
            return

        self.snapped = snapped
        self._draw_snapped()
        mm = 25.4 / 72.0
        self.readout.configure(
            text=T("Selected {w:.1f} x {h:.1f} mm  (snapped to the artwork, with a 1 mm margin)").format(
                w=(snapped[2] - snapped[0]) * mm, h=(snapped[3] - snapped[1]) * mm),
            foreground="#1a7f37")
        self.ok_button.configure(state="normal")

    def _draw_snapped(self):
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        scale = self.scale
        sx0, sy0, sx1, sy1 = [v * scale for v in self.snapped]
        self.rect_id = self.canvas.create_rectangle(
            sx0, sy0, sx1, sy1, outline="#8cc63f", width=2)

    def _ok(self):
        if self.snapped:
            self.result = (self.page, self.snapped)
        self.destroy()


# ---------------------------------------------------------------------------
# choosing a paper layout or a label design by picture
# ---------------------------------------------------------------------------

class PickerDialog(CentredDialog):
    """A grid of thumbnails with names underneath. Click one, press Choose.

    Names alone are not enough to tell layouts apart once there are more
    than a handful. A picture of the page with its cells, or of the label
    with its parts sketched in, is.
    """

    COLUMNS = 4
    THUMB = 140

    def __init__(self, parent, title, items, current=None, unusable=None,
                 editable=False):
        """
        items     list of (name, dict) - what to show
        current   name of the one selected now, if any
        unusable  {name: reason} for entries that cannot be chosen right now
        editable  offer Edit and Delete for the selected card (paper layouts)
        """
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.result = None
        self.unusable = unusable or {}
        # Usable ones first, in their own order, then the rest. Nobody should
        # have to scroll past greyed-out cards hunting for a live one.
        self.items = ([(n, d) for n, d in items if n not in self.unusable]
                      + [(n, d) for n, d in items if n in self.unusable])
        self.selected = current if current in dict(items) else None
        self.editable = editable
        self.cards = {}
        self.photos = []                # keeps the PhotoImages alive
        self.only_usable = tk.BooleanVar(
            value=getattr(parent, "picker_only_usable", True))

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(body, highlightthickness=0,
                                width=self.COLUMNS * (self.THUMB + 56) + 20,
                                height=560)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        self.grid_frame = ttk.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.grid_frame.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)

        self._build_cards()

        self.note = ttk.Label(body, text=T(""), foreground="#b3261e")
        self.note.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=2, sticky="we", pady=(10, 0))
        buttons.columnconfigure(1, weight=1)
        if self.unusable:
            ttk.Checkbutton(
                buttons, text=T("Show compatible labels only"),
                variable=self.only_usable,
                command=self._filter_changed).grid(row=0, column=0, sticky="w")
        if self.editable:
            tools = ttk.Frame(buttons)
            tools.grid(row=0, column=0, sticky="w")
            ttk.Button(tools, text=T("New..."),
                       command=self._new).grid(row=0, column=0)
            self.edit_button = ttk.Button(tools, text=T("Edit..."),
                                          command=self._edit)
            self.edit_button.grid(row=0, column=1, padx=(6, 0))
            self.delete_button = ttk.Button(tools, text=T("Delete..."),
                                            command=self._delete)
            self.delete_button.grid(row=0, column=2, padx=(6, 0))
        ttk.Button(buttons, text=T("Cancel"), command=self.close).grid(row=0, column=2, padx=4)
        self.choose_button = ttk.Button(buttons, text=T("Choose"), style="Accent.TButton", command=self._ok)
        self.choose_button.grid(row=0, column=3)

        self._highlight()
        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Return>", lambda e: self._ok())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._centre_on(parent)
        self.grab_set()

    def _filter_changed(self):
        # remembered for the rest of the session, so unticking it once is enough
        self.master.picker_only_usable = self.only_usable.get()
        if self.selected in self.unusable and self.only_usable.get():
            self.selected = None
        self._build_cards()
        self._highlight()
        self.canvas.yview_moveto(0)

    def _build_cards(self):
        for card in self.cards.values():
            card.destroy()
        self.cards, self.photos = {}, []
        shown = [(n, d) for n, d in self.items
                 if not (self.only_usable.get() and n in self.unusable)]
        for index, (name, data) in enumerate(shown):
            try:
                image = (th.sheet_thumbnail(data, self.THUMB) if "columns" in data
                         else th.template_thumbnail(data, self.THUMB))
            except Exception:
                image = None
            reason = self.unusable.get(name)
            if image is not None and reason:
                image = th.greyed(image)

            card = tk.Frame(self.grid_frame, padx=10, pady=8, background="white",
                            highlightthickness=2, highlightbackground="white")
            card.grid(row=index // self.COLUMNS, column=index % self.COLUMNS,
                      padx=6, pady=6, sticky="n")

            if image is not None:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(image, master=self)
                self.photos.append(photo)
                picture = tk.Label(card, image=photo, background="white")
            else:
                picture = tk.Label(card, text=T("?"), width=18, height=9, background="white")
            picture.pack()

            caption = tk.Label(card, text=name, wraplength=self.THUMB + 10,
                               justify="center", background="white",
                               font=("TkDefaultFont", 9, "bold"))
            caption.pack(pady=(6, 0))

            detail = self._detail(data)
            if reason:
                detail = reason
            tk.Label(card, text=detail, wraplength=self.THUMB + 10, justify="center",
                     background="white", font=("TkDefaultFont", 8),
                     foreground="#b3261e" if reason else "#666666").pack()

            for widget in (card, picture, caption):
                widget.bind("<Button-1>", lambda e, n=name: self._pick(n))
                widget.bind("<Double-Button-1>", lambda e, n=name: self._pick(n, accept=True))
            self.cards[name] = card

    @staticmethod
    def _detail(data):
        if "columns" in data:
            cells = int(data["columns"]) * int(data["rows"])
            return (T("1 cell  {w:g} x {h:g} mm") if cells == 1 else T("{cells} cells  {w:g} x {h:g} mm")).format(
                cells=cells, w=data['label_width'], h=data['label_height'])
        return f"{data.get('design_width', 0):g} x {data.get('design_height', 0):g} mm"

    # -- behaviour -------------------------------------------------------------
    def _pick(self, name, accept=False):
        self.selected = name
        self._highlight()
        if accept:
            self._ok()

    def _highlight(self):
        for name, card in self.cards.items():
            chosen = name == self.selected
            card.configure(highlightbackground="#006837" if chosen else "white")
        if self.selected and self.selected not in self.cards:
            self.selected = None
        blocked = self.selected in self.unusable
        self.choose_button.configure(
            state="disabled" if (blocked or not self.selected) else "normal")
        if self.editable:
            state = "normal" if self.selected else "disabled"
            self.edit_button.configure(state=state)
            self.delete_button.configure(state=state)
        self.note.configure(
            text=self.unusable.get(self.selected, "") if blocked else "")

    # -- editing paper layouts in place ---------------------------------------
    def _reload(self, keep=None):
        """Ask the app for the current list again and redraw."""
        self.items = list(self.master.sheets.items())
        self.selected = keep if keep in dict(self.items) else None
        self._build_cards()
        self._highlight()

    def _new(self):
        dialog = SheetDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            self.master.after_sheet_created(dialog.result)
            self._reload(keep=dialog.result["display_name"])

    def _edit(self):
        if not self.selected:
            return
        data = dict(self.items).get(self.selected)
        dialog = SheetDialog(self, data)
        self.wait_window(dialog)
        if dialog.deleted:
            self.master.after_sheet_deleted(self.selected)
            self._reload()
        elif dialog.result:
            self.master.after_sheet_edited(self.selected, dialog.result)
            self._reload(keep=dialog.result["display_name"])

    def _delete(self):
        if not self.selected:
            return
        name = self.selected
        data = dict(self.items).get(name)
        if not messagebox.askyesno(
                T("Delete this paper layout?"),
                T('"{name}" will be removed from the list.\n\nSaved jobs that used it will warn when opened, and will need another paper chosen. This cannot be undone.').format(name=name),
                icon="warning", parent=self):
            return
        path = os.path.join(SHEET_DIR, data["id"] + ".json")
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError as exc:
            messagebox.showerror(T("Could not delete"), str(exc), parent=self)
            return
        self.master.after_sheet_deleted(name)
        self._reload()

    def _wheel(self, event):
        if event.num == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-1, "units")
        else:
            self.canvas.yview_scroll(1, "units")

    def _ok(self):
        if self.selected and self.selected not in self.unusable:
            self.result = self.selected
            self.close()

    def close(self):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")
        self.destroy()


# ---------------------------------------------------------------------------
# the paper layout editor
# ---------------------------------------------------------------------------

class SheetDialog(CentredDialog):
    """Add a new paper layout, or change one that already exists."""

    def __init__(self, parent, sheet=None):
        super().__init__(parent)
        self.title("Edit paper layout" if sheet else "New paper layout")
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.deleted = False
        self.existing = sheet
        sheet = sheet or {}

        self.margin_entries = {}

        body = ttk.Frame(self, padding=16)
        body.grid(row=0, column=0)

        # ---- name ---------------------------------------------------------
        name_row = ttk.Frame(body)
        name_row.grid(row=0, column=0, sticky="we", pady=(0, 12))
        ttk.Label(name_row, text=T("Name this layout")).grid(row=0, column=0, sticky="w")
        self.name_var = tk.StringVar(value=sheet.get("display_name", ""))
        ttk.Entry(name_row, textvariable=self.name_var, width=42).grid(
            row=0, column=1, padx=(10, 0))
        ttk.Label(name_row, text='e.g. "A4 24-up small label"',
                  foreground="#777").grid(row=1, column=1, sticky="w", padx=(10, 0))

        # ---- paper ---------------------------------------------------------
        paper = ttk.LabelFrame(body, text=T(" The paper "), padding=12)
        paper.grid(row=1, column=0, sticky="we", pady=(0, 10))

        ttk.Label(paper, text=T("Page size")).grid(row=0, column=0, sticky="w",
                                                padx=6, pady=4)
        self.preset_var = tk.StringVar(value=PAGE_PRESETS[0][0])
        preset = ttk.Combobox(paper, textvariable=self.preset_var, width=24,
                              state="readonly", values=[p[0] for p in PAGE_PRESETS])
        preset.grid(row=0, column=1, columnspan=3, sticky="w", padx=6, pady=4)
        preset.bind("<<ComboboxSelected>>", self._preset_chosen)

        self.page_w = self._num(paper, "Width (mm)", 1, 0, sheet.get("page_width", 210))
        self.page_h = self._num(paper, "Height (mm)", 1, 2, sheet.get("page_height", 297))

        # ---- grid ----------------------------------------------------------
        grid = ttk.LabelFrame(body, text=T(" The stickers "), padding=12)
        grid.grid(row=2, column=0, sticky="we", pady=(0, 10))

        self.cols = self._num(grid, "Columns (across)", 0, 0, sheet.get("columns", 2))
        self.rows_n = self._num(grid, "Rows (down)", 0, 2, sheet.get("rows", 4))
        self.lab_w = self._num(grid, "Sticker width (mm)", 1, 0,
                               sheet.get("label_width", 105))
        self.lab_h = self._num(grid, "Sticker height (mm)", 1, 2,
                               sheet.get("label_height", 74.25))

        ttk.Button(grid, text=T("Work out sticker size for me"),
                   command=self._derive_label_size).grid(
            row=2, column=0, columnspan=4, sticky="w", padx=6, pady=(8, 0))

        # ---- margins --------------------------------------------------------
        margins = ttk.LabelFrame(
            body, text=T(" Margins - the unused border around the stickers "), padding=12)
        margins.grid(row=3, column=0, sticky="we", pady=(0, 10))

        self.link_var = tk.BooleanVar(value=self._margins_were_linked(sheet))
        ttk.Checkbutton(margins, text=T("Same on all four sides"),
                        variable=self.link_var, command=self._link_toggled).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=6, pady=(0, 6))

        self.m_top = self._num(margins, "Top (mm)", 1, 0,
                               sheet.get("margin_top", 0), "top")
        self.m_bottom = self._num(margins, "Bottom (mm)", 1, 2,
                                  sheet.get("margin_bottom", 0), "bottom")
        self.m_left = self._num(margins, "Left (mm)", 2, 0,
                                sheet.get("margin_left", 0), "left")
        self.m_right = self._num(margins, "Right (mm)", 2, 2,
                                 sheet.get("margin_right", 0), "right")

        # ---- rarely needed ---------------------------------------------------
        extra = ttk.LabelFrame(body, text=T(" Rarely needed "), padding=12)
        extra.grid(row=4, column=0, sticky="we", pady=(0, 10))

        ttk.Label(extra,
                  text=T("Most die-cut sheets have no gaps and square corners.\nLeave these at 0 unless yours is different."),
                  foreground="#777", justify="left").grid(
            row=0, column=0, columnspan=4, sticky="w", padx=6, pady=(0, 6))

        self.gap_x = self._num(extra, "Gap across (mm)", 1, 0, sheet.get("gap_x", 0))
        self.gap_y = self._num(extra, "Gap down (mm)", 1, 2, sheet.get("gap_y", 0))
        self.radius = self._num(extra, "Corner radius (mm)", 2, 0,
                                sheet.get("corner_radius", 0))

        # ---- live check -------------------------------------------------------
        self.check_label = tk.Label(body, text=T(""), justify="left", anchor="w")
        self.check_label.grid(row=5, column=0, sticky="we", pady=(0, 10))

        buttons = ttk.Frame(body)
        buttons.grid(row=6, column=0, sticky="we")
        buttons.columnconfigure(1, weight=1)
        if self.existing:
            # Only a saved layout can be deleted. Label designs cannot be
            # deleted from the app at all - that is deliberate.
            ttk.Button(buttons, text=T("Delete this layout..."),
                       command=self._delete).grid(row=0, column=0, sticky="w")
        ttk.Button(buttons, text=T("Cancel"), command=self.destroy).grid(row=0, column=2, padx=4)
        self.save_button = ttk.Button(buttons, text=T("Save layout"), style="Accent.TButton", command=self._save)
        self.save_button.grid(row=0, column=3)

        self.m_top.trace_add("write", lambda *a: self._mirror_margins())
        for var in (self.page_w, self.page_h, self.cols, self.rows_n,
                    self.lab_w, self.lab_h, self.m_top, self.m_bottom,
                    self.m_left, self.m_right, self.gap_x, self.gap_y):
            var.trace_add("write", lambda *a: self._validate())
        self.name_var.trace_add("write", lambda *a: self._validate())

        self._match_preset_to_size()
        self._link_toggled()
        self._validate()
        self.bind("<Escape>", lambda e: self.destroy())
        self._centre_on(parent)
        self.grab_set()

    # -- small builders ------------------------------------------------------
    @staticmethod
    def _margins_were_linked(sheet):
        """Was the tickbox on when this layout was saved?

        Older files predate the flag, so fall back to whether the four
        margins happen to be equal. A brand new layout starts ticked, since
        all four are zero.
        """
        saved = sheet.get("margins_linked")
        if saved is not None:
            return bool(saved)
        values = [round(float(sheet.get(key, 0) or 0), 4) for key in
                  ("margin_top", "margin_bottom", "margin_left", "margin_right")]
        return len(set(values)) == 1

    def _num(self, parent, label, row, col, value, margin_key=None):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w",
                                           padx=6, pady=4)
        var = tk.StringVar(value=trim(value))
        entry = ttk.Entry(parent, textvariable=var, width=12)
        entry.grid(row=row, column=col + 1, sticky="w", padx=(0, 18), pady=4)
        if margin_key:
            self.margin_entries[margin_key] = entry
        return var

    # -- behaviour -------------------------------------------------------------
    def _preset_chosen(self, _event=None):
        for name, w, h in PAGE_PRESETS:
            if name == self.preset_var.get() and w:
                self.page_w.set(trim(w))
                self.page_h.set(trim(h))
                return

    def _match_preset_to_size(self):
        w, h = as_float(self.page_w.get()), as_float(self.page_h.get())
        for name, pw, ph in PAGE_PRESETS:
            if pw and abs(pw - w) < 0.1 and abs(ph - h) < 0.1:
                self.preset_var.set(name)
                return
        self.preset_var.set("Custom")

    def _link_toggled(self):
        state = "disabled" if self.link_var.get() else "normal"
        for key in ("bottom", "left", "right"):
            self.margin_entries[key].configure(state=state)
        if self.link_var.get():
            self._mirror_margins()

    def _mirror_margins(self):
        if not self.link_var.get():
            return
        value = self.m_top.get()
        for var in (self.m_bottom, self.m_left, self.m_right):
            if var.get() != value:
                var.set(value)

    def _derive_label_size(self):
        """Fill in the sticker size from the page, the counts and the margins."""
        cols = max(int(as_float(self.cols.get(), 1)), 1)
        rows = max(int(as_float(self.rows_n.get(), 1)), 1)
        w = (as_float(self.page_w.get()) - as_float(self.m_left.get())
             - as_float(self.m_right.get())
             - (cols - 1) * as_float(self.gap_x.get())) / cols
        h = (as_float(self.page_h.get()) - as_float(self.m_top.get())
             - as_float(self.m_bottom.get())
             - (rows - 1) * as_float(self.gap_y.get())) / rows
        if w <= 0 or h <= 0:
            messagebox.showwarning(
                T("Cannot work that out"),
                "Those margins and gaps leave no room for any stickers.\n"
                "Check the numbers above.", parent=self)
            return
        self.lab_w.set(f"{round(w, 3):g}")
        self.lab_h.set(f"{round(h, 3):g}")

    def _validate(self):
        cols = int(as_float(self.cols.get(), 0))
        rows = int(as_float(self.rows_n.get(), 0))
        across = (as_float(self.m_left.get()) + cols * as_float(self.lab_w.get())
                  + max(cols - 1, 0) * as_float(self.gap_x.get())
                  + as_float(self.m_right.get()))
        down = (as_float(self.m_top.get()) + rows * as_float(self.lab_h.get())
                + max(rows - 1, 0) * as_float(self.gap_y.get())
                + as_float(self.m_bottom.get()))
        page_w, page_h = as_float(self.page_w.get()), as_float(self.page_h.get())

        lines, ok = [], True
        if cols < 1 or rows < 1:
            lines.append(T("Columns and rows must both be at least 1."))
            ok = False
        else:
            lines.append(T("{n} stickers per page.").format(n=cols * rows))

        for axis, total, page, unit in ((T("Across"), across, page_w, T("column")),
                                        (T("Down"), down, page_h, T("row"))):
            diff = page - total
            if abs(diff) < 0.05:
                lines.append(T("{axis}: fits exactly ({total:g} mm).").format(axis=axis, total=total))
            elif diff > 0:
                lines.append(T("{axis}: {diff:.2f} mm of paper left over ({total:g} of {page:g} mm used).").format(
                    axis=axis, diff=diff, total=total, page=page))
                if diff > 1.0:
                    ok = False
            else:
                lines.append(T("{axis}: overruns the page by {diff:.2f} mm - the last {unit} will be cut off.").format(
                    axis=axis, diff=abs(diff), unit=unit))
                ok = False

        if not self.name_var.get().strip():
            lines.append(T("Give the layout a name before saving."))
            ok = False

        self.check_label.configure(text=T("\n").join(lines),
                                   foreground="#1a7f37" if ok else "#b3261e")
        self.save_button.configure(state="normal" if ok else "disabled")
        return ok

    def _delete(self):
        name = self.existing["display_name"]
        if not messagebox.askyesno(
                T("Delete this paper layout?"),
                T('"{name}" will be removed from the list.\n\nSaved jobs that used it will warn when opened, and will need another paper chosen. This cannot be undone.').format(name=name),
                icon="warning", parent=self):
            return
        path = os.path.join(SHEET_DIR, self.existing["id"] + ".json")
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError as exc:
            messagebox.showerror(T("Could not delete"), str(exc), parent=self)
            return
        self.deleted = True
        self.result = None
        self.destroy()

    def _save(self):
        if not self._validate():
            return
        name = self.name_var.get().strip()
        sheet = {
            "id": self.existing["id"] if self.existing else slugify(name),
            "display_name": name,
            "page_width": as_float(self.page_w.get()),
            "page_height": as_float(self.page_h.get()),
            "label_width": as_float(self.lab_w.get()),
            "label_height": as_float(self.lab_h.get()),
            "columns": int(as_float(self.cols.get(), 1)),
            "rows": int(as_float(self.rows_n.get(), 1)),
            "margin_top": as_float(self.m_top.get()),
            "margin_bottom": as_float(self.m_bottom.get()),
            "margin_left": as_float(self.m_left.get()),
            "margin_right": as_float(self.m_right.get()),
            "gap_x": as_float(self.gap_x.get()),
            "gap_y": as_float(self.gap_y.get()),
            "corner_radius": as_float(self.radius.get()),
            "margins_linked": bool(self.link_var.get()),
            "cut_guide_width": 0.176,
        }

        os.makedirs(SHEET_DIR, exist_ok=True)
        path = os.path.join(SHEET_DIR, sheet["id"] + ".json")
        if os.path.exists(path) and not self.existing:
            if not messagebox.askyesno(
                    T("Already exists"),
                    T('A layout called "{name}" is already saved.\n\nReplace it?').format(name=name),
                    parent=self):
                return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(sheet, f, indent=2, ensure_ascii=False)
        except Exception as exc:
            messagebox.showerror(T("Could not save"), str(exc), parent=self)
            return

        self.result = sheet
        self.destroy()


# ---------------------------------------------------------------------------
# main window
# ---------------------------------------------------------------------------
#
# One window, three screens:
#
#   Home        two big choices - make stickers, or design a template
#   Stickers    four steps along the top: Paper > Design > Stickers > PDF.
#               Paper and design are picked from pictures with one click
#               each, and the app moves on by itself.
#   Templates   the template editor (editor.EditorPane)
#
# The sticker maker and the editor share everything: a design saved in the
# editor is in the sticker maker's list straight away.

STEP_PAPER, STEP_DESIGN, STEP_STICKERS, STEP_PDF = 0, 1, 2, 3


class App(tk.Tk):

    def __init__(self, show_splash=True, start="home"):
        super().__init__()
        self.title(T("A Grafikuskímélő"))
        self.geometry("1400x880")
        self._set_icon()
        self.minsize(1180, 720)
        applog.install_crash_hooks(self)
        ui.apply_theme(self)

        # Hide the half-built window behind the splash, so nobody watches the
        # controls appear one at a time.
        screen = None
        if show_splash:
            self.withdraw()
            splashmod.close_frozen_splash()
            try:
                screen = splashmod.Splash(
                    self, resource("branding", "splash.png"), steps=4)
            except Exception:
                screen = None

        def stage(message):
            if screen:
                screen.step(message)

        self.rows = []
        self.broken = []
        self.sheets = {}
        self.templates = {}
        self.template_paths = {}
        self.swatches = {}          # keeps the PhotoImage references alive
        self.mode_var = None
        self.fitting = []
        self.across_var = None
        self.down_var = None
        self.autofill_var = None
        self.cut_var = None
        self.preview_image = None
        self.last_pdf = None
        self._undo, self._redo, self._undoing = [], [], False
        self._autosave_job = None
        self._saved_key = None            # the list as last saved as a job / made into a PDF / opened
        self._autosaved_key = None        # the list as last autosaved
        self._new_autosave_name()
        self.screen = None
        self.step = STEP_PAPER
        self.sheet_confirmed = False
        self.design_confirmed = False
        self.picker_only_usable = True
        self._thumbs = {}
        self._toast = None
        self._toast_job = None
        self.result_banner = None
        self.sheet_var = tk.StringVar()
        self.template_var = tk.StringVar()
        self._current_sheet_name = ""

        stage("Loading fonts...")
        try:
            lg.register_fonts(FONTS)
        except Exception as exc:
            # Not just a missing file - a damaged or unreadable .ttf raises
            # something else entirely, and used to kill the app on startup.
            messagebox.showerror(
                T("Could not load the fonts"),
                f"{exc}\n\nThe app will run, but text will not be drawn "
                f"correctly. Check the files in the fonts folder.")

        stage("Reading paper layouts and templates...")
        self._load_definitions()
        first = next(iter(self.sheets), "")
        self.sheet_var.set(first)
        self._current_sheet_name = first

        stage("Building the window...")
        self._build()
        self._restore_last_choice()
        self._refresh_templates()

        stage("Almost there...")
        if self.broken:
            self.after(400, self.report_broken)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        for seq in ("<Control-z>", "<Control-Z>"):
            self.bind_all(seq, self._key_undo)
        for seq in ("<Control-y>", "<Control-Y>"):
            self.bind_all(seq, lambda e: self._key_undo(e, redo=True))
        self.show(start)
        if screen:
            screen.finish()
        if show_splash:
            self.deiconify()
            self.lift()

    def _set_icon(self):
        for name in (("icon.ico",), ("branding", "icon.ico")):
            path = resource(*name)
            if os.path.exists(path):
                try:
                    self.iconbitmap(path)
                    return
                except tk.TclError:
                    pass            # Linux tk cannot read .ico; harmless
        png = resource("branding", "icon.png")
        if os.path.exists(png):
            try:
                self._icon_image = tk.PhotoImage(file=png)
                self.iconphoto(True, self._icon_image)
            except tk.TclError:
                pass

    # -- definitions ----------------------------------------------------------
    def _load_definitions(self):
        """Read the paper layouts and label designs off disk.

        One bad file used to take the whole app down at startup with a
        traceback that did not say which file. Now the rest still load and
        the broken one is named.
        """
        self.sheets.clear()
        self.templates.clear()
        self.template_paths.clear()
        self._thumbs.clear()
        self.broken = []

        for path in sorted(glob.glob(os.path.join(SHEET_DIR, "*.json"))):
            try:
                data = lg.load_json(path)
                self.sheets[data["display_name"]] = data
            except Exception as exc:
                self.broken.append(f"{os.path.basename(path)}: {exc}")

        for path in sorted(glob.glob(os.path.join(TEMPLATE_DIR, "*.json"))):
            try:
                data = lg.load_json(path)
            except Exception as exc:
                self.broken.append(f"{os.path.basename(path)}: {exc}")
                continue
            faults = lg.check_template(data)
            if faults:
                self.broken.append(os.path.basename(path) + ": "
                                   + "; ".join(faults[:4]))
                continue
            self.templates[data["display_name"]] = data
            self.template_paths[data["display_name"]] = path

    def report_broken(self):
        if not self.broken:
            return
        for line in self.broken:
            log.warning("definition file skipped: %s", line)
        listing = "\n".join("  •  " + b for b in self.broken[:8])
        messagebox.showwarning(
            T("Some definition files could not be used"),
            f"{listing}\n\nEverything else loaded normally. Fix these files "
            f"and restart to get them back.")

    def current_sheet(self):
        return self.sheets.get(self.sheet_var.get())

    def current_template(self):
        name = (self.template_var.get() or "").replace(TOO_BIG, "").strip()
        return self.templates.get(name)

    def data_fields(self):
        """Which columns this template needs, worked out from the template
        itself so adding a template never means editing this file."""
        template = self.current_template()
        return lg.template_fields(template) if template else []

    @staticmethod
    def field_kind(kind):
        return kind[0] if isinstance(kind, tuple) else kind

    def _thumb(self, kind, name, data, size):
        key = (kind, name, id(data), size)
        if key not in self._thumbs:
            try:
                self._thumbs[key] = (th.sheet_thumbnail(data, size) if kind == "sheet"
                                     else th.template_thumbnail(data, size))
            except Exception:
                self._thumbs[key] = None
        return self._thumbs[key]

    def _restore_last_choice(self):
        """Start where the last session left off, so a regular user lands
        straight on the stickers step."""
        sheet = next((n for n, s in self.sheets.items()
                      if s["id"] == SETTINGS.get("last_sheet")), None)
        template = next((n for n, t in self.templates.items()
                         if t["id"] == SETTINGS.get("last_template")), None)
        if sheet:
            self.sheet_var.set(sheet)
            self._current_sheet_name = sheet
            self.sheet_confirmed = True
            if template and lg.fits(self.templates[template], self.sheets[sheet]):
                self.template_var.set(template)
                self.design_confirmed = True

    def _remember_choice(self):
        sheet, template = self.current_sheet(), self.current_template()
        if sheet:
            SETTINGS["last_sheet"] = sheet["id"]
        if template and self.design_confirmed:
            SETTINGS["last_template"] = template["id"]
        save_settings(SETTINGS)

    # -- the frame of the window ------------------------------------------------
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = tk.Frame(self, background=ui.SURFACE, padx=20, pady=10,
                          highlightthickness=1, highlightbackground=ui.BORDER)
        header.grid(row=0, column=0, sticky="we")
        header.columnconfigure(1, weight=1)

        brand = tk.Frame(header, background=ui.SURFACE, cursor="hand2")
        brand.grid(row=0, column=0, sticky="w")
        tk.Label(brand, image=ui.icon("logo", 30, ui.ACCENT_DARK), background=ui.SURFACE).pack(side="left")
        tk.Label(brand, text="  " + T("A Grafikuskímélő"), background=ui.SURFACE, foreground=ui.TEXT,
                 font=ui.font(13, "semibold")).pack(side="left")
        ui.bind_tree(brand, "<Button-1>", lambda e: self.show("home"))

        self.nav = ui.Segmented(header, [("home", T("Home"), "home"),
                                         ("stickers", T("Make stickers"), "stickers"),
                                         ("templates", T("Templates"), "design")], self.show)
        self.nav.grid(row=0, column=1)

        # Settings gear, top right, out of everyone's way. The language
        # choice lives inside it, next to the other preferences.
        self.lang_var = tk.StringVar(value=strings.language())
        self.lang_switch = None          # set while the Settings window is open
        gear = tk.Label(header, image=ui.icon("gear", 22, ui.MUTED), background=ui.SURFACE,
                        cursor="hand2", padx=8, pady=6)
        gear.grid(row=0, column=2, sticky="e")
        gear.bind("<Button-1>", lambda e: self.open_settings())
        gear.bind("<Enter>", lambda e: gear.configure(image=ui.icon("gear", 22, ui.ACCENT)))
        gear.bind("<Leave>", lambda e: gear.configure(image=ui.icon("gear", 22, ui.MUTED)))
        ui.Tooltip(gear, T("Settings"))
        # keep the navigation centred: the brand and the switch balance it
        header.columnconfigure(0, minsize=260)
        header.columnconfigure(2, minsize=260)

        self.container = tk.Frame(self, background=ui.BG)
        self.container.grid(row=1, column=0, sticky="nsew")
        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(0, weight=1)

        self.home_screen = self._build_home(self.container)
        self.sticker_screen = self._build_stickers(self.container)
        import editor
        self.editor = editor.EditorPane(self.container, app=self)
        for frame in (self.home_screen, self.sticker_screen, self.editor):
            frame.grid(row=0, column=0, sticky="nsew")

    def show(self, name):
        if name == "templates" and self.screen != "templates":
            self.editor.activate()
            if self.editor.design is None:
                self.editor.show_start()
        elif self.screen == "templates" and name != "templates":
            self.editor.deactivate()
        frame = {"home": self.home_screen, "stickers": self.sticker_screen,
                 "templates": self.editor}[name]
        frame.tkraise()
        self.nav.select(name)
        entering = self.screen != name
        self.screen = name
        if name == "stickers" and entering:
            self.go_step(self._entry_step())

    def _entry_step(self):
        if self.rows and self.current_template():
            return STEP_STICKERS
        if self.sheet_confirmed and self.design_confirmed and self.current_template():
            return STEP_STICKERS
        if self.sheet_confirmed and self.current_sheet():
            return STEP_DESIGN
        return STEP_PAPER

    def quit_app(self):
        if not self.editor.can_leave():
            return
        if self._autosave_job is not None:                 # don't lose the last second of work
            try:
                self.after_cancel(self._autosave_job)
            except tk.TclError:
                pass
            self._autosave_now()
        if SETTINGS.get("confirm_quit", True) and self._has_unsaved_work():
            dialog = QuitDialog(self, len(self.rows))
            self.wait_window(dialog)
            if dialog.choice is None:
                return
            if dialog.choice == "save" and not self.save_job():
                return
            if dialog.dont_ask:
                SETTINGS["confirm_quit"] = False
                save_settings(SETTINGS)
        self.destroy()

    def toast(self, text, kind="success"):
        """A short message at the bottom of the window that goes by itself."""
        self._hide_toast()
        self._toast = ui.Banner(self, kind, text, wrap=520, on_close=self._hide_toast)
        self._toast.place(relx=0.5, rely=1.0, y=-18, anchor="s")
        self._toast.lift()
        self._toast_job = self.after(5000, self._hide_toast)

    def _hide_toast(self):
        if self._toast is not None:
            self._toast.destroy()
            self._toast = None
        if self._toast_job:
            try:
                self.after_cancel(self._toast_job)
            except tk.TclError:
                pass
        self._toast_job = None

    # -- home ---------------------------------------------------------------------
    def _build_home(self, parent):
        home = tk.Frame(parent, background=ui.BG)
        centre = tk.Frame(home, background=ui.BG)
        centre.place(relx=0.5, rely=0.46, anchor="center")

        ttk.Label(centre, text=T("What would you like to do?"), style="Title.TLabel").pack()
        ttk.Label(centre, text=T("Pick one. The tabs at the top switch between them at any time."),
                  style="Muted.TLabel").pack(pady=(4, 26))

        tiles = tk.Frame(centre, background=ui.BG)
        tiles.pack()
        ui.Tile(tiles, "stickers", T("Make sticker sheets"),
                T("Choose the paper and a design, add your stickers, get a print-ready PDF."),
                command=lambda: self.show("stickers"), width=270).grid(row=0, column=0, padx=12, sticky="ns")
        ui.Tile(tiles, "design", T("Design a template"),
                T("Draw the layout of a label: text, pictures, barcodes."),
                command=lambda: self.show("templates"), width=270).grid(row=0, column=1, padx=12, sticky="ns")

        quick = tk.Frame(centre, background=ui.BG)
        quick.pack(pady=(22, 0))
        ui.icon_button(quick, "folder", None, self.load_job, style="Ghost.TButton",
                       text=T("Open a saved job"), colour=ui.ACCENT_DARK).pack(side="left", padx=6)

        # how sticker making goes, in pictures
        flow = tk.Frame(centre, background=ui.BG)
        flow.pack(pady=(34, 0))
        steps = [("sheet", T("Paper")), ("design", T("Design")),
                 ("stickers", T("Stickers")), ("pdf", T("PDF"))]
        for index, (picto, word) in enumerate(steps):
            cell = tk.Frame(flow, background=ui.BG)
            cell.grid(row=0, column=index * 2)
            tk.Label(cell, image=ui.icon(picto, 26, ui.MUTED), background=ui.BG).pack()
            tk.Label(cell, text=word, background=ui.BG, foreground=ui.MUTED,
                     font=ui.font(9)).pack()
            if index < len(steps) - 1:
                tk.Label(flow, image=ui.icon("right", 16, ui.FAINT), background=ui.BG).grid(
                    row=0, column=index * 2 + 1, padx=14, sticky="n", pady=(5, 0))
        return home

    # -- stickers: the four steps ---------------------------------------------------
    def _build_stickers(self, parent):
        screen = tk.Frame(parent, background=ui.BG)
        screen.columnconfigure(0, weight=1)
        screen.rowconfigure(1, weight=1)

        bar = tk.Frame(screen, background=ui.BG, padx=20, pady=14)
        bar.grid(row=0, column=0, sticky="we")
        bar.columnconfigure(20, weight=1)
        self.step_widgets = []
        titles = [T("Paper"), T("Design"), T("Stickers"), T("PDF")]
        for index, title in enumerate(titles):
            self.step_widgets.append(self._step_widget(bar, index, title))
            self.step_widgets[-1]["frame"].grid(row=0, column=index * 2, sticky="w")
            if index < len(titles) - 1:
                tk.Frame(bar, background=ui.BORDER_STRONG, height=2, width=24).grid(
                    row=0, column=index * 2 + 1, padx=8)

        jobs = tk.Frame(bar, background=ui.BG)
        jobs.grid(row=0, column=21, sticky="e")
        ui.icon_button(jobs, "folder", T("Open a saved job or package"), self.load_job,
                       style="Ghost.TButton", text=T("Open job")).pack(side="left")
        ui.icon_button(jobs, "save", T("Save the paper, design and stickers to open again later"),
                       self.save_job, style="Ghost.TButton", text=T("Save job")).pack(side="left", padx=(4, 0))

        body = tk.Frame(screen, background=ui.BG)
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.paper_page = self._build_paper_page(body)
        self.design_page = self._build_design_page(body)
        self.data_page = self._build_data_page(body)
        for page in (self.paper_page, self.design_page, self.data_page):
            page.grid(row=0, column=0, sticky="nsew")
        return screen

    def _step_widget(self, parent, index, title):
        frame = tk.Frame(parent, background=ui.BG, cursor="hand2", padx=6, pady=4)
        circle = tk.Canvas(frame, width=34, height=34, background=ui.BG, highlightthickness=0)
        circle.grid(row=0, column=0, rowspan=2, padx=(0, 8))
        thumb = tk.Label(frame, background=ui.BG)
        thumb.grid(row=0, column=1, rowspan=2, padx=(0, 8))
        caption = tk.Label(frame, text=title.upper(), background=ui.BG, foreground=ui.MUTED,
                           font=ui.font(8, "semibold"))
        caption.grid(row=0, column=2, sticky="sw")
        value = tk.Label(frame, text="", background=ui.BG, foreground=ui.TEXT,
                         font=ui.font(11, "semibold"))
        value.grid(row=1, column=2, sticky="nw")
        ui.bind_tree(frame, "<Button-1>", lambda e, i=index: self._step_clicked(i))
        return {"frame": frame, "circle": circle, "thumb": thumb, "value": value,
                "caption": caption, "photo": None}

    def _step_clicked(self, index):
        if index == STEP_PDF:
            self.go_step(STEP_STICKERS)
            if self.rows:
                self.create_pdf()
            return
        self.go_step(index)

    def go_step(self, step):
        if step >= STEP_DESIGN and not self.current_sheet():
            step = STEP_PAPER
        if step >= STEP_STICKERS and not self.current_template():
            step = STEP_DESIGN
        step = min(step, STEP_STICKERS)
        self.step = step
        if step == STEP_PAPER:
            self._fill_paper_gallery()
            self.paper_page.tkraise()
        elif step == STEP_DESIGN:
            self._fill_design_gallery()
            self.design_page.tkraise()
        else:
            self.data_page.tkraise()
            self._show_empty_or_table()
            self.after_idle(self.update_preview)
        self._paint_stepper()

    def _paint_stepper(self):
        if not hasattr(self, "step_widgets"):
            return
        sheet, template = self.current_sheet(), self.current_template()
        done = [bool(sheet) and self.sheet_confirmed,
                bool(template) and self.design_confirmed,
                bool(self.rows),
                bool(self.last_pdf)]
        values = [sheet["display_name"] if sheet and self.sheet_confirmed else T("Choose the paper"),
                  template["display_name"] if template and self.design_confirmed else T("Choose a design"),
                  (T("{n} sticker(s)").format(n=len(self.rows)) if self.rows else T("Add stickers")),
                  (os.path.basename(self.last_pdf) if self.last_pdf
                   else T("Ready to make") if self.rows else T("Not yet"))]
        for index, w in enumerate(self.step_widgets):
            current = index == self.step
            c = w["circle"]
            c.delete("all")
            if done[index] and not current:
                c.create_oval(3, 3, 31, 31, fill=ui.ACCENT, outline=ui.ACCENT)
                c.create_image(17, 17, image=ui.icon("check", 16, "#ffffff"))
            elif current:
                c.create_oval(3, 3, 31, 31, fill=ui.ACCENT_SOFT, outline=ui.ACCENT, width=2)
                c.create_text(17, 17, text=str(index + 1), fill=ui.ACCENT_DARK, font=ui.font(11, "bold"))
            else:
                c.create_oval(3, 3, 31, 31, fill=ui.SURFACE, outline=ui.BORDER_STRONG, width=2)
                c.create_text(17, 17, text=str(index + 1), fill=ui.FAINT, font=ui.font(11, "bold"))
            text = values[index]
            if len(text) > 22:                      # long names would push the bar off screen
                text = text[:21].rstrip() + "…"
            w["value"].configure(text=text,
                                 foreground=ui.TEXT if (done[index] or current) else ui.FAINT)
            w["caption"].configure(foreground=ui.ACCENT_DARK if current else ui.MUTED)
            image = None
            if index == STEP_PAPER and sheet and self.sheet_confirmed:
                image = self._thumb("sheet", sheet["display_name"], sheet, 38)
            elif index == STEP_DESIGN and template and self.design_confirmed:
                image = self._thumb("template", template["display_name"], template, 38)
            if image is not None:
                w["photo"] = ImageTk.PhotoImage(ui.flatten(image, ui.BG), master=self)
                w["thumb"].configure(image=w["photo"])
                w["thumb"].grid()
            else:
                w["photo"] = None
                w["thumb"].configure(image="")
                w["thumb"].grid_remove()

    # -- step 1: paper ------------------------------------------------------------------
    def _page_head(self, page, title, subtitle):
        head = tk.Frame(page, background=ui.BG, padx=28, pady=6)
        head.grid(row=0, column=0, sticky="we")
        head.columnconfigure(0, weight=1)
        ttk.Label(head, text=title, style="H2.TLabel").grid(row=0, column=0, sticky="w")
        sub = ttk.Label(head, text=subtitle, style="Muted.TLabel")
        sub.grid(row=1, column=0, sticky="w", pady=(2, 4))
        return head, sub

    def _build_paper_page(self, parent):
        page = tk.Frame(parent, background=ui.BG)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        self._page_head(page, T("Which paper is in the printer?"),
                        T("Click the sheet that matches yours."))
        self.paper_gallery = ui.Gallery(page, self._paper_clicked)
        self.paper_gallery.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))
        return page

    def _fill_paper_gallery(self):
        items = []
        for name, sheet in self.sheets.items():
            cells = int(sheet["columns"]) * int(sheet["rows"])
            items.append({
                "key": name, "title": name,
                "detail": T("{cells} per sheet  ·  {w:g} x {h:g} mm").format(
                    cells=cells, w=sheet["label_width"], h=sheet["label_height"]),
                "image": self._thumb("sheet", name, sheet, 150),
                "actions": [("edit", T("Change or delete this paper layout"),
                             lambda n=name: self._edit_sheet_named(n))],
            })
        self.paper_gallery.set_items(
            items, selected=self.sheet_var.get() if self.sheet_confirmed else None,
            extra=("plus_circle", T("New paper layout"), T("Measure a sheet the app does not know yet"),
                   self.new_sheet))

    def _paper_clicked(self, name):
        if not self.change_sheet(name):
            self._fill_paper_gallery()
            return
        self.sheet_confirmed = True
        self._remember_choice()
        template = self.current_template()
        if self.design_confirmed and template and lg.fits(template, self.current_sheet()):
            self.go_step(STEP_STICKERS)
        else:
            self.go_step(STEP_DESIGN)

    def _edit_sheet_named(self, name):
        sheet = self.sheets.get(name)
        if not sheet:
            return
        dialog = SheetDialog(self, sheet)
        self.wait_window(dialog)
        if dialog.deleted:
            self.after_sheet_deleted(name)
        elif dialog.result:
            self.after_sheet_edited(name, dialog.result)
        self._fill_paper_gallery()

    # -- step 2: design ---------------------------------------------------------------
    def _build_design_page(self, parent):
        page = tk.Frame(parent, background=ui.BG)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        head, self.design_sub = self._page_head(page, T("Which label design?"), "")
        self.show_all_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(head, text=T("Show designs that do not fit too"), variable=self.show_all_var,
                        command=self._fill_design_gallery).grid(row=0, column=1, rowspan=2, sticky="e")
        self.design_gallery = ui.Gallery(page, self._design_clicked)
        self.design_gallery.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))
        return page

    def _fill_design_gallery(self):
        sheet = self.current_sheet()
        if not sheet:
            return
        self.design_sub.configure(text=T("Only the designs that fit {paper} are shown.").format(
            paper=sheet["display_name"]))
        good, bad = [], []
        for name, template in self.templates.items():
            w, h = lg.footprint(template)
            fits = lg.fits(template, sheet)
            if not fits and not self.show_all_var.get():
                continue
            item = {
                "key": name, "title": name, "image": self._thumb("template", name, template, 150),
                "detail": (T("{w:g} x {h:g} mm  ·  {n} per sheet").format(
                    w=w, h=h, n=lg.labels_per_page(sheet, template, self.autofill()))),
                "disabled_reason": None if fits else T("Too big for this paper ({w:g} x {h:g} mm)").format(w=w, h=h),
            }
            if template.get("editor") and fits:
                item["actions"] = [("edit", T("Change this design in the editor"),
                                    lambda n=name: self.edit_template(n))]
            (good if fits else bad).append(item)
        selected = self.template_var.get() if self.design_confirmed else None
        self.design_gallery.set_items(
            good + bad, selected=selected,
            extra=("plus_circle", T("Design a new one"),
                   T("Opens the editor at this paper's sticker size"), self.design_for_sheet))

    def _design_clicked(self, name):
        if name not in self.templates:
            return
        self.template_var.set(name)
        self.design_confirmed = True
        self._remember_choice()
        self.template_chosen()
        self.go_step(STEP_STICKERS)

    # -- step 3: stickers ---------------------------------------------------------------
    def _build_data_page(self, parent):
        page = tk.Frame(parent, background=ui.BG)
        page.columnconfigure(0, weight=1)
        page.columnconfigure(1, weight=0, minsize=390)
        page.rowconfigure(0, weight=1)

        # ---- the list -----------------------------------------------------------------
        left = tk.Frame(page, background=ui.SURFACE, highlightthickness=1,
                        highlightbackground=ui.BORDER)
        left.grid(row=0, column=0, sticky="nsew", padx=(20, 10), pady=(0, 20))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)

        head = tk.Frame(left, background=ui.SURFACE, padx=16, pady=12)
        head.grid(row=0, column=0, sticky="we")
        head.columnconfigure(1, weight=1)
        tk.Label(head, text=T("Stickers"), background=ui.SURFACE, font=ui.font(13, "semibold")).grid(
            row=0, column=0, sticky="w")
        self.count_label = tk.Label(head, text="", background=ui.SURFACE, foreground=ui.MUTED)
        self.count_label.grid(row=0, column=1, sticky="w", padx=(10, 0))
        tools = tk.Frame(head, background=ui.SURFACE)
        tools.grid(row=0, column=2, sticky="e")
        ui.icon_button(tools, "plus", T("Add a sticker"), self.add_row, text=T("Add"),
                       colour=ui.ACCENT_DARK).pack(side="left")
        ui.icon_button(tools, "import", T("Import a spreadsheet (replaces the list)"),
                       self.import_data, text=T("Import")).pack(side="left", padx=(2, 0))
        ui.icon_button(tools, "spreadsheet", T("Get a blank spreadsheet with this design's columns"),
                       self.export_spreadsheet).pack(side="left", padx=(2, 0))
        tk.Frame(tools, background=ui.BORDER, width=1).pack(side="left", fill="y", padx=8, pady=4)
        self.row_buttons = []
        for picto, tip, cmd in (("edit", T("Change the selected sticker  (double-click)"), self.edit_row),
                                ("copy", T("Duplicate the selected stickers"), self.duplicate_row),
                                ("trash", T("Remove the selected stickers  (Del)"), self.remove_row),
                                ("up", T("Move up - the list order is the page order"), lambda: self.move_rows(-1)),
                                ("down", T("Move down"), lambda: self.move_rows(+1))):
            b = ui.icon_button(tools, picto, tip, cmd)
            b.pack(side="left", padx=1)
            self.row_buttons.append(b)
        tk.Frame(tools, background=ui.BORDER, width=1).pack(side="left", fill="y", padx=8, pady=4)
        self.undo_button = ui.icon_button(tools, "undo", "", self.undo)
        self.undo_button.pack(side="left", padx=1)
        self.redo_button = ui.icon_button(tools, "redo", "", self.redo)
        self.redo_button.pack(side="left", padx=1)
        self._undo_tip = ui.Tooltip(self.undo_button, "")
        self._redo_tip = ui.Tooltip(self.redo_button, "")
        self._paint_undo()
        tk.Frame(left, background=ui.BORDER, height=1).grid(row=1, column=0, sticky="we")

        # the table
        self.table_frame = tk.Frame(left, background=ui.SURFACE)
        self.table_frame.grid(row=2, column=0, sticky="nsew")
        self.table_frame.rowconfigure(0, weight=1)
        self.table_frame.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(self.table_frame, show="tree headings", selectmode="extended")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=(4, 0))
        scroll = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>", lambda e: self.edit_row())
        self.tree.bind("<Return>", lambda e: self.edit_row())
        self.tree.bind("<Delete>", lambda e: self.remove_row())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.jump_to_selected())
        hint = tk.Label(self.table_frame, text=T("Each line is one full sheet of that sticker, unless you set Copies.  Double-click a line to change it."),
                        background=ui.SURFACE, foreground=ui.FAINT, font=ui.font(9), anchor="w")
        hint.grid(row=1, column=0, columnspan=2, sticky="we", padx=16, pady=8)

        # the first-time view: two big ways in
        self.empty_frame = tk.Frame(left, background=ui.SURFACE)
        self.empty_frame.grid(row=2, column=0, sticky="nsew")
        inner = tk.Frame(self.empty_frame, background=ui.SURFACE)
        inner.place(relx=0.5, rely=0.42, anchor="center")
        tk.Label(inner, text=T("How do you want to add the stickers?"), background=ui.SURFACE,
                 font=ui.font(14, "semibold")).pack(pady=(0, 18))
        ways = tk.Frame(inner, background=ui.SURFACE)
        ways.pack()
        ui.Tile(ways, "spreadsheet", T("Import a spreadsheet"),
                T("Every row becomes a sticker."), command=self.import_data,
                picto_size=40, width=200).grid(row=0, column=0, padx=8, sticky="ns")
        ui.Tile(ways, "type", T("Type them in"),
                T("One at a time, with a picture of where each part goes."), command=self.add_row,
                picto_size=40, width=200).grid(row=0, column=1, padx=8, sticky="ns")
        ui.icon_button(inner, "spreadsheet", None, self.export_spreadsheet, style="CardGhost.TButton",
                       text=T("No spreadsheet yet? Get a blank one for this design"),
                       colour=ui.ACCENT_DARK).pack(pady=(18, 0))

        # ---- preview and output --------------------------------------------------------
        right = tk.Frame(page, background=ui.BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 20), pady=(0, 20))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        card = ui.Card(right, padding=14)
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)
        top = tk.Frame(card, background=ui.SURFACE)
        top.grid(row=0, column=0, sticky="we", pady=(0, 8))
        top.columnconfigure(1, weight=1)
        tk.Label(top, image=ui.icon("eye", 18, ui.ACCENT), background=ui.SURFACE).grid(row=0, column=0)
        tk.Label(top, text="  " + T("Preview"), background=ui.SURFACE,
                 font=ui.font(11, "semibold")).grid(row=0, column=1, sticky="w")
        self.prev_button = ui.icon_button(top, "left", T("Previous page"), lambda: self.step_preview(-1), size=16)
        self.prev_button.grid(row=0, column=2)
        self.page_label = tk.Label(top, text="", background=ui.SURFACE, foreground=ui.MUTED,
                                   font=ui.font(9), width=12)
        self.page_label.grid(row=0, column=3)
        self.next_button = ui.icon_button(top, "right", T("Next page"), lambda: self.step_preview(+1), size=16)
        self.next_button.grid(row=0, column=4)
        self.preview_page = 0

        # the page fits itself to the room it gets, centred, whatever the
        # window size - it never pushes the buttons below it out of sight
        self.preview_label = ui.FitImage(card, background=ui.SUNKEN, margin=12,
                                         min_w=220, min_h=160,
                                         text=T("Add a sticker to preview the pages."))
        self.preview_label.grid(row=1, column=0, sticky="nsew")

        self.sheet_info = tk.Label(card, text="", background=ui.SURFACE, foreground=ui.MUTED,
                                   font=ui.font(9), wraplength=340, justify="left", anchor="w")
        self.sheet_info.grid(row=2, column=0, sticky="we", pady=(8, 0))
        self.status = tk.Label(card, text="", background=ui.SURFACE, foreground=ui.TEXT,
                               font=ui.font(12, "semibold"), anchor="w", justify="left")
        self.status.grid(row=3, column=0, sticky="we", pady=(4, 0))

        # print options: rarely needed, so folded away
        self.options_button = ui.icon_button(card, "sliders", T("Cut lines, placement and how part-used pages are filled"),
                                             self._toggle_advanced, text=T("Print options"),
                                             colour=ui.MUTED)
        self.options_button.grid(row=4, column=0, sticky="w", pady=(8, 0))
        self.advanced_open = tk.BooleanVar(value=False)
        self.advanced_frame = self._build_options(card)

        self.pdf_button = ttk.Button(card, text=" " + T("Create PDF"),
                                     image=ui.icon("pdf", 22, "#ffffff"), compound="left",
                                     style="Big.Accent.TButton", command=self.create_pdf)
        self.pdf_button.grid(row=6, column=0, sticky="we", pady=(12, 0))
        self.result_holder = tk.Frame(card, background=ui.SURFACE)
        self.result_holder.grid(row=7, column=0, sticky="we", pady=(10, 0))
        self.result_holder.columnconfigure(0, weight=1)
        return page

    def _build_options(self, parent):
        options = tk.Frame(parent, background=ui.SURFACE)
        options.columnconfigure(1, weight=1)

        def label(text, row):
            tk.Label(options, text=text, background=ui.SURFACE, foreground=ui.MUTED,
                     font=ui.font(9)).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 8))

        label(T("Cut lines"), 0)
        self.cut_var = tk.StringVar(value=CUT_NONE)
        cut = ttk.Combobox(options, textvariable=self.cut_var, width=24, state="readonly", values=CUT_LABELS)
        cut.grid(row=0, column=1, sticky="we", pady=3)
        cut.bind("<<ComboboxSelected>>", lambda e: self.options_changed())

        label(T("Place label in cell"), 1)
        place = tk.Frame(options, background=ui.SURFACE)
        place.grid(row=1, column=1, sticky="we", pady=3)
        self.across_var = tk.StringVar(value=T("Center"))
        across = ttk.Combobox(place, textvariable=self.across_var, width=8, state="readonly",
                              values=[n for n, _ in ACROSS_LABELS])
        across.pack(side="left")
        self.down_var = tk.StringVar(value=T("Center"))
        down = ttk.Combobox(place, textvariable=self.down_var, width=8, state="readonly",
                            values=[n for n, _ in DOWN_LABELS])
        down.pack(side="left", padx=(6, 0))
        for box in (across, down):
            box.bind("<<ComboboxSelected>>", lambda e: self.options_changed())

        self.autofill_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(options, text=T("Fit as many labels as possible per cell"),
                        variable=self.autofill_var, style="Card.TCheckbutton",
                        command=self.options_changed).grid(row=2, column=0, columnspan=2,
                                                           sticky="w", pady=3)
        label(T("Part-used pages"), 3)
        self.mode_var = tk.StringVar(value=MODE_LABELS[0])
        mode_box = ttk.Combobox(options, textvariable=self.mode_var, width=24,
                                state="readonly", values=MODE_LABELS)
        mode_box.grid(row=3, column=1, sticky="we", pady=3)
        mode_box.bind("<<ComboboxSelected>>", lambda e: self.options_changed())
        return options

    def _toggle_advanced(self, force=None):
        if force is not None:
            self.advanced_open.set(force)
        else:
            self.advanced_open.set(not self.advanced_open.get())
        if self.advanced_open.get():
            self.advanced_frame.grid(row=5, column=0, sticky="we", pady=(6, 0))
        else:
            self.advanced_frame.grid_forget()
        self._paint_options_button()

    def _options_changed_from_default(self):
        return (self.autofill() or self.cut_key() != "none"
                or self.placement() != ("center", "center") or self.mode_key() != "sectioned")

    def _paint_options_button(self):
        changed = self._options_changed_from_default()
        arrow = "  ▾" if self.advanced_open.get() else "  ▸"
        text = T("Print options") + ("  • " + T("changed") if changed else "") + arrow
        self.options_button.configure(text=" " + text,
                                      image=ui.icon("sliders", 18, ui.ACCENT if changed else ui.MUTED))

    def _show_empty_or_table(self):
        if self.rows:
            self.empty_frame.grid_remove()
            self.table_frame.grid()
        else:
            self.table_frame.grid_remove()
            self.empty_frame.grid()
        state = "normal" if self.rows else "disabled"
        for b in self.row_buttons:
            b.configure(state=state)
        self.pdf_button.configure(state="normal" if self.rows else "disabled")
        self.count_label.configure(text=T("{n} sticker(s)").format(n=len(self.rows)) if self.rows else "")

    # -- templates from the editor ---------------------------------------------------
    def templates_changed(self):
        """The editor saved a design: read the folder again, keep the choices."""
        sheet_name, template_name = self.sheet_var.get(), self.template_var.get()
        self._load_definitions()
        if sheet_name in self.sheets:
            self.sheet_var.set(sheet_name)
        if template_name not in self.templates:
            self.design_confirmed = False
        self._refresh_templates()
        if self.screen == "stickers":
            self.go_step(self.step)

    def use_template(self, template_id):
        """Jump from the editor to making stickers with a design."""
        name = next((n for n, t in self.templates.items() if t["id"] == template_id), None)
        if not name:
            return
        template = self.templates[name]
        sheet = self.current_sheet()
        if not sheet or not lg.fits(template, sheet):
            good, _ = lg.recommend_sheets(template, list(self.sheets.values()))
            if not good:
                self.show("stickers")
                self.go_step(STEP_PAPER)
                self.toast(T("No paper layout has stickers big enough for this design yet. Add one with New paper layout."), "warning")
                return
            self.sheet_var.set(good[0]["display_name"])
            self._current_sheet_name = good[0]["display_name"]
            self.sheet_confirmed = True
        self.template_var.set(name)
        self.design_confirmed = True
        self._refresh_templates()
        self.template_chosen()
        self._remember_choice()
        self.show("stickers")
        self.go_step(STEP_STICKERS)

    def design_for_sheet(self):
        sheet = self.current_sheet()
        self.show("templates")
        if sheet:
            self.editor.new_design(float(sheet["label_width"]), float(sheet["label_height"]))
        else:
            self.editor.new_design()

    def edit_template(self, name):
        path = self.template_paths.get(name)
        if not path:
            return
        self.show("templates")
        self.editor.open_design(path)

    # -- choosing ---------------------------------------------------------------------
    def _refresh_templates(self):
        """Keep the chosen design valid for the chosen paper.

        Compatibility is worked out from the sizes each time rather than kept
        in a list somewhere, so adding a paper layout or a label design makes
        the pairings correct immediately and nothing can fall out of step.
        """
        sheet = self.current_sheet()
        if not sheet:
            self.sheet_info.configure(text=T("No paper layouts found."))
            self._paint_stepper()
            return

        fitting = [n for n, t in self.templates.items() if lg.fits(t, sheet)]
        self.fitting = fitting

        chosen = (self.template_var.get() or "").replace(TOO_BIG, "").strip()
        if chosen not in fitting:
            self.template_var.set(fitting[0] if fitting else "")
            self.design_confirmed = False

        self._describe_sheet()
        self._rebuild_columns()
        self._paint_stepper()

    def _describe_sheet(self):
        sheet, template = self.current_sheet(), self.current_template()
        if not sheet:
            return
        cells = sheet["columns"] * sheet["rows"]
        parts = [(T("1 cell of {w:g} x {h:g} mm") if cells == 1
                  else T("{cells} cells of {w:g} x {h:g} mm")).format(
                     cells=cells, w=sheet['label_width'], h=sheet['label_height'])]

        if template and lg.fits(template, sheet):
            across, down = lg.cell_grid(template, sheet, self.autofill())
            width, height = lg.footprint(template)
            parts.append(T("label {w:g} x {h:g} mm").format(w=width, h=height))
            if across * down > 1:
                parts.append(T("{across} x {down} labels per cell").format(across=across, down=down))
            total = lg.labels_per_page(sheet, template, self.autofill())
            parts.append((T("1 label per page") if total == 1
                          else T("{total} labels per page")).format(total=total))
        elif template:
            parts.append(T("this label is too big for this paper"))
        else:
            parts.append(T("no label design fits this paper"))

        self.sheet_info.configure(text=T("   ·   ").join(parts))

    def template_chosen(self):
        """Warn, and suggest paper that would work, if the pair does not fit."""
        sheet = self.current_sheet()
        name = (self.template_var.get() or "").replace(TOO_BIG, "").strip()
        template = self.templates.get(name)
        if not sheet or not template:
            return
        if lg.fits(template, sheet):
            self._describe_sheet()
            self._rebuild_columns()
            self.options_changed()
            return

        good, (width, height) = lg.recommend_sheets(template,
                                                    list(self.sheets.values()))
        if good:
            suggestions = "\n".join(
                f"  •  {s['display_name']}  "
                f"({s['label_width']:g} x {s['label_height']:g} mm cells)"
                for s in good[:6])
            advice = f"These paper layouts have cells big enough:\n\n{suggestions}"
        else:
            advice = ("No saved paper layout has cells big enough. Make one "
                      "with New paper layout.")

        messagebox.showwarning(
            T("That label will not fit"),
            f"\"{name}\" is {width:g} x {height:g} mm, but "
            f"\"{sheet['display_name']}\" only has "
            f"{sheet['label_width']:g} x {sheet['label_height']:g} mm cells."
            f"\n\n{advice}")
        self._describe_sheet()
        self._rebuild_columns()

    def _rebuild_columns(self):
        if not self.current_template():
            self.tree.delete(*self.tree.get_children())
            self._show_empty_or_table()
            return
        fields = self.data_fields()
        columns = [k for k, _, _ in fields] + ["custom_amount"]
        if has_colour_block(self.current_template()):
            columns.append("window_block_color")
        self.tree.configure(columns=columns)
        self.tree.column("#0", width=34, minwidth=34, stretch=False, anchor="center")
        self.tree.heading("#0", text=T(""))
        # Something has to soak up the spare width or the table looks
        # unfinished. Normally that is the ident column; a template without
        # one hands the job to its last field.
        elastic = {k for k, _, _ in fields} & STRETCHY
        if not elastic and fields:
            elastic = {fields[-1][0]}
        for key, label, _ in fields:
            self.tree.heading(key, text=T(label).upper(), anchor="w")
            self.tree.column(key, width=COLUMN_WIDTHS.get(key, DEFAULT_WIDTH),
                             minwidth=50, stretch=(key in elastic), anchor="w")
        self.tree.heading("custom_amount", text=T("Copies").upper(), anchor="w")
        self.tree.column("custom_amount", width=COPIES_WIDTH, minwidth=50,
                         stretch=False, anchor="w")
        if has_colour_block(self.current_template()):
            self.tree.heading("window_block_color", text=T("Colour").upper(), anchor="w")
            self.tree.column("window_block_color", width=88, minwidth=70,
                             stretch=False, anchor="w")
        self.refresh_table()

    # -- table -----------------------------------------------------------------
    def refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        self.after_idle(self.update_preview)
        self.swatches.clear()
        fields = self.data_fields()
        coloured = has_colour_block(self.current_template())
        for i, row in enumerate(self.rows):
            colour = row.get("window_block_color", [0, 0, 100, 0])
            values = [str(row.get(k, "")).replace("\n", " / ") for k, _, _ in fields]
            values.append(self.copies_label(row))
            if coloured:
                values.append(colour_name(colour))
                swatch = make_swatch(cmyk_to_hex(colour), size=14)
                self.swatches[str(i)] = swatch  # must outlive this function
                self.tree.insert("", "end", iid=str(i), values=values, image=swatch)
            else:
                self.tree.insert("", "end", iid=str(i), values=values)

        self.update_totals()
        self._show_empty_or_table()
        self._paint_stepper()

    def update_totals(self):
        sheet = self.current_sheet()
        n = len(self.rows)
        if not sheet or not n:
            self.status.configure(text=T("No stickers yet."), foreground=ui.FAINT)
            return
        template = self.current_template()
        if not template:
            self.status.configure(text=T("No template chosen."), foreground=ui.FAINT)
            return
        pages = lg.plan_pages(sheet, template, self.rows, self.mode_key(),
                              self.autofill())
        labels = sum(len(p) for p in pages)
        self.status.configure(
            text=T("{pages} page(s)  ·  {labels} labels").format(pages=len(pages), labels=labels),
            foreground=ui.TEXT)

    def placement(self):
        if not self.across_var:
            return ("center", "center")
        across = dict(ACROSS_LABELS).get(self.across_var.get(), "center")
        down = dict(DOWN_LABELS).get(self.down_var.get(), "center")
        return (across, down)

    def autofill(self):
        return bool(self.autofill_var and self.autofill_var.get())

    def cut_key(self):
        return CUT_KEYS.get(self.cut_var.get() if self.cut_var else CUT_NONE, "none")

    def new_renderer(self):
        return lg.SheetRenderer(self.current_sheet(), self.current_template(),
                                ASSET_DIR, autofill=self.autofill(),
                                placement=self.placement())

    def options_changed(self):
        """Anything that changes how many labels land on a page.

        Autofill and placement change what "one full sheet" means, so the
        Copies column has to be redrawn along with the totals.
        """
        self._describe_sheet()
        self.refresh_table()
        self.update_preview()
        self._paint_options_button()

    def mode_key(self):
        if self.mode_var is None:
            return "sectioned"
        return ("continuous" if self.mode_var.get() == MODE_CONTINUOUS
                else "sectioned")

    def per_page(self):
        sheet, template = self.current_sheet(), self.current_template()
        if not sheet or not template:
            return 0
        return lg.labels_per_page(sheet, template, self.autofill())

    def copies_label(self, row):
        """What the Copies column shows: a number, or 'sheet' for the default."""
        raw = str(row.get("custom_amount", "")).strip()
        if not raw:
            return T("{n} (sheet)").format(n=self.per_page())
        return trim(as_float(raw, 0)) if raw.replace(".", "").isdigit() else raw

    def selected_indices(self):
        """Every selected row, in list order. Shift/Ctrl-click select more than one."""
        return sorted(int(i) for i in self.tree.selection())

    def selected_index(self):
        sel = self.selected_indices()
        return sel[0] if sel else None

    def reselect(self, indices):
        self.tree.selection_set([str(i) for i in indices if 0 <= i < len(self.rows)])

    def _rows_changed(self):
        self.last_pdf = None
        self._clear_result()
        self._queue_autosave()

    # -- undo / redo of the sticker list -------------------------------------------------
    UNDO_DEPTH = 50

    def _snapshot(self, whole_job=False):
        """The list as it is now. For a whole job (open a job replaces the
        paper and design too) the paper, design and print options come along."""
        snap = {"rows": copy.deepcopy(self.rows), "job": None}
        if whole_job:
            try:
                snap["job"] = copy.deepcopy(self.job_dict())
            except Exception:
                snap["job"] = None
        return snap

    def _remember(self, what, whole_job=False):
        """Call just before changing the list, so the change can be undone."""
        if self._undoing:
            return
        self._undo.append((what, self._snapshot(whole_job)))
        del self._undo[:-self.UNDO_DEPTH]
        self._redo.clear()
        self._paint_undo()

    def undo(self):
        self._step(self._undo, self._redo, T("Undone: {what}"))

    def redo(self):
        self._step(self._redo, self._undo, T("Redone: {what}"))

    def _step(self, source, target, message):
        if not source:
            return
        what, snap = source.pop()
        target.append((what, self._snapshot(whole_job=snap["job"] is not None)))
        del target[:-self.UNDO_DEPTH]
        self._undoing = True
        try:
            if snap["job"] is not None:
                self.open_job_data(snap["job"])
            else:
                self.rows = snap["rows"]
                self._rows_changed()
                self.refresh_table()
        finally:
            self._undoing = False
        self._paint_undo()
        self.toast(message.format(what=what))

    def _paint_undo(self):
        for button, tip, stack, nothing, doing in (
                (self.undo_button, self._undo_tip, self._undo, T("Nothing to undo"), T("Undo: {what}  (Ctrl+Z)")),
                (self.redo_button, self._redo_tip, self._redo, T("Nothing to redo"), T("Redo: {what}  (Ctrl+Y)"))):
            if stack:
                button.state(["!disabled"])
                tip.text = doing.format(what=stack[-1][0])
            else:
                button.state(["disabled"])
                tip.text = nothing

    def _key_undo(self, event, redo=False):
        """Ctrl+Z / Ctrl+Y for the list - but a text box keeps its own undo."""
        widget = event.widget
        try:
            if widget.winfo_toplevel() is not self or self.screen != "stickers":
                return None
        except tk.TclError:
            return None
        if isinstance(widget, (tk.Entry, tk.Text, ttk.Entry, ttk.Combobox, ttk.Spinbox)):
            return None
        (self.redo if redo else self.undo)()
        return "break"

    # -- keeping work safe ---------------------------------------------------------------
    def _state_key(self):
        return json.dumps(self.rows, sort_keys=True, default=str)

    def _mark_saved(self):
        """Saved as a job, made into a PDF, or just opened: nothing to lose."""
        self._saved_key = self._state_key()

    def _new_autosave_name(self):
        """Each piece of work gets its own autosave file: date + a random id."""
        self._autosave_name = "{}_{}.json".format(datetime.date.today().isoformat(),
                                                  uuid.uuid4().hex[:6])
        self._autosaved_key = None

    def _queue_autosave(self):
        if not SETTINGS.get("autosave", True) or not self.rows:
            return
        if self._autosave_job is not None:
            try:
                self.after_cancel(self._autosave_job)
            except tk.TclError:
                pass
        self._autosave_job = self.after(1500, self._autosave_now)

    def _autosave_now(self):
        self._autosave_job = None
        if not SETTINGS.get("autosave", True) or not self.rows:
            return
        try:
            data = self.job_dict()
        except Exception:
            return                        # no paper or design chosen yet: nothing to describe
        data["autosaved"] = datetime.datetime.now().isoformat(timespec="seconds")
        try:
            os.makedirs(AUTOSAVE_DIR, exist_ok=True)
            path = os.path.join(AUTOSAVE_DIR, self._autosave_name)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(path + ".tmp", path)
            self._autosaved_key = self._state_key()
            self._prune_autosaves()
        except OSError:
            log.exception("autosave failed")

    def _prune_autosaves(self, keep_days=30, keep_files=100):
        """Old autosaves would pile up for ever; drop the very old and the surplus."""
        try:
            files = [os.path.join(AUTOSAVE_DIR, n) for n in os.listdir(AUTOSAVE_DIR)
                     if n.endswith(".json") and n != self._autosave_name]
            files.sort(key=os.path.getmtime, reverse=True)
            cutoff = datetime.datetime.now().timestamp() - keep_days * 86400
            for i, path in enumerate(files):
                if i >= keep_files - 1 or os.path.getmtime(path) < cutoff:
                    os.remove(path)
        except OSError:
            pass

    def _has_unsaved_work(self):
        if not self.rows:
            return False
        key = self._state_key()
        if key == self._saved_key:
            return False
        return not (SETTINGS.get("autosave", True) and key == self._autosaved_key)

    def add_row(self):
        if not self.current_template():
            return
        dialog = RowDialog(self, self.data_fields(), per_page=self.per_page(),
                           colour=has_colour_block(self.current_template()),
                           template=self.current_template())
        self.wait_window(dialog)
        if dialog.result:
            self._remember(T("add a sticker"))
            self.rows.append(dialog.result)
            self._rows_changed()
            self.refresh_table()
            self.reselect([len(self.rows) - 1])

    def edit_row(self):
        i = self.selected_index()
        if i is None:
            return
        dialog = RowDialog(self, self.data_fields(), self.rows[i], T("Edit sticker"),
                           per_page=self.per_page(),
                           colour=has_colour_block(self.current_template()),
                           template=self.current_template())
        self.wait_window(dialog)
        if dialog.result:
            self._remember(T("change a sticker"))
            self.rows[i] = dialog.result
            self._rows_changed()
            self.refresh_table()
            self.tree.selection_set(str(i))

    def duplicate_row(self):
        """Copies of every selected sticker, placed straight after the last one."""
        chosen = self.selected_indices()
        if not chosen:
            return
        copies = [copy.deepcopy(self.rows[i]) for i in chosen]
        at = chosen[-1] + 1
        self._remember(T("duplicate stickers"))
        self.rows[at:at] = copies
        self._rows_changed()
        self.refresh_table()
        self.reselect(range(at, at + len(copies)))

    def remove_row(self):
        chosen = self.selected_indices()
        if not chosen:
            return
        if len(chosen) > 1 and not messagebox.askyesno(
                T("Remove stickers?"), T("Remove the {n} selected stickers?").format(n=len(chosen))):
            return
        self._remember(T("remove {n} sticker(s)").format(n=len(chosen)))
        for i in reversed(chosen):
            del self.rows[i]
        self._rows_changed()
        self.refresh_table()
        if self.rows:
            self.reselect([min(chosen[0], len(self.rows) - 1)])

    def move_rows(self, direction):
        """Shift the selection up or down one place, keeping it together."""
        chosen = self.selected_indices()
        if not chosen:
            return
        if direction < 0 and chosen[0] == 0:
            return
        if direction > 0 and chosen[-1] == len(self.rows) - 1:
            return
        self._remember(T("move stickers"))
        block = [self.rows[i] for i in chosen]
        rest = [r for i, r in enumerate(self.rows) if i not in set(chosen)]
        at = chosen[0] + direction
        rest[at:at] = block
        self.rows = rest
        self._rows_changed()
        self.refresh_table()
        self.reselect(range(at, at + len(block)))

    # -- changing paper --------------------------------------------------------------
    def change_sheet(self, wanted):
        """Switch paper, unless that would strand the stickers already listed.

        Returns True if the switch happened. If the current design does not
        fit the new paper, the template would have to change too, and the
        entries below are built for the design they were entered against.
        """
        previous = self._current_sheet_name
        if wanted == previous or wanted not in self.sheets:
            return wanted == previous

        template = self.current_template()
        if self.rows and template and not lg.fits(template, self.sheets[wanted]):
            n = len(self.rows)
            answer = ask_three(
                self, T("Change paper?"),
                T('"{design}" does not fit "{paper}", so the design will change too - and the {n} sticker(s) listed below were entered for that design.\n\nThey stay in the list, but their fields may no longer match. Save the job first if you might want to come back to it.').format(
                    design=template["display_name"], paper=wanted, n=n),
                [(T("Yes, change paper"), "yes"),
                 (T("Yes, and save the job first"), "save"),
                 (T("No, keep this paper"), "no")])
            if answer == "save":
                if not self.save_job():
                    return False            # cancelled the save: stay put
            elif answer != "yes":
                return False

        self._current_sheet_name = wanted
        self.sheet_var.set(wanted)
        self._refresh_templates()
        self.options_changed()
        return True

    # -- the paper and design pickers are now pages of the sticker screen ----------------
    def pick_sheet(self):
        self.show("stickers")
        self.go_step(STEP_PAPER)

    def pick_template(self):
        self.show("stickers")
        self.go_step(STEP_DESIGN)

    # -- paper layouts -----------------------------------------------------------
    def new_sheet(self):
        dialog = SheetDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            self._reload_after_sheet_change(dialog.result)
            self.sheet_confirmed = True
            self._remember_choice()
            self.go_step(STEP_DESIGN)

    def edit_sheet(self):
        sheet = self.current_sheet()
        if sheet:
            self._edit_sheet_named(sheet["display_name"])

    def after_sheet_edited(self, old_name, sheet):
        """A layout was changed. Keep the window in step with it."""
        current = self._current_sheet_name
        self._load_definitions()
        if current == old_name:
            # the one in use was edited (maybe renamed): follow it
            self._current_sheet_name = sheet["display_name"]
            self.sheet_var.set(sheet["display_name"])
            self._refresh_templates()
            self.options_changed()
        elif current not in self.sheets:
            self._reload_after_sheet_delete(current)

    def after_sheet_created(self, sheet):
        self._load_definitions()
        log.info("paper layout created: %s", sheet["id"])

    def after_sheet_deleted(self, gone):
        if gone == self._current_sheet_name:
            self._reload_after_sheet_delete(gone)
        else:
            self._load_definitions()
        self.toast(T('Deleted "{name}".').format(name=gone), "info")

    def _reload_after_sheet_delete(self, gone):
        self._load_definitions()
        self.sheet_confirmed = False
        if not self.sheets:
            self.sheet_var.set("")
            self._current_sheet_name = ""
            self.sheet_info.configure(text=T("No paper layouts left. Make one with New..."))
            self.fitting = []
            self.template_var.set("")
            self.tree.delete(*self.tree.get_children())
            self._paint_stepper()
            return
        # Fall back to the first remaining layout. The entries are left alone,
        # since the user has just been told what deleting means.
        first = next(iter(self.sheets))
        self.sheet_var.set(first)
        self._current_sheet_name = first
        self._refresh_templates()
        self.options_changed()

    def _reload_after_sheet_change(self, sheet):
        self._load_definitions()
        self.sheet_var.set(sheet["display_name"])
        self._current_sheet_name = sheet["display_name"]
        self._refresh_templates()
        if not self.fitting:
            self.toast(T('"{name}" is saved. There is no design for it yet - make one with "Design a new one".').format(
                name=sheet["display_name"]), "info")

    # -- settings ---------------------------------------------------------------------
    def open_settings(self):
        dialog = SettingsDialog(self)
        self.wait_window(dialog)

    # -- language ---------------------------------------------------------------------
    def _pick_language(self, code):
        if code == strings.language():
            return
        self.lang_var.set(code)
        self.change_language()

    def change_language(self):
        """Every label was drawn in the current language, so switching means
        starting again. Save the choice, ask, and relaunch."""
        wanted = self.lang_var.get()
        if wanted == strings.language():
            return
        name = LANGUAGE_NAMES.get(wanted, wanted.upper())
        if not messagebox.askyesno(
                T("Switch language?"),
                T("Switch to {language}?\n\nThe app will close and open again in that language.").format(language=name)):
            self.lang_var.set(strings.language())
            if self.lang_switch:
                self.lang_switch.select(strings.language())
            return
        if not self.editor.can_leave():
            return
        SETTINGS["language"] = wanted
        save_settings(SETTINGS)
        log.info("language set to %s, restarting", wanted)
        self.restart()

    def restart(self):
        """Start a fresh copy of the app and close this one."""
        try:
            if getattr(sys, "frozen", False):
                subprocess.Popen([sys.executable])
            else:
                subprocess.Popen([sys.executable, os.path.abspath(__file__)])
        except Exception:
            log.exception("restart failed")
            messagebox.showinfo(T("Language"),
                                T("The language will change the next time the app is started."))
            return
        self.destroy()

    # -- data in --------------------------------------------------------------
    def export_spreadsheet(self):
        """Write an empty spreadsheet with exactly this design's columns."""
        template = self.current_template()
        if not template:
            messagebox.showinfo(T("No template"), T("Pick a template first - the columns depend on it."))
            return
        suggested = re.sub(r"[^A-Za-z0-9]+", "_", template["id"]) + "_labels.xlsx"
        path = filedialog.asksaveasfilename(
            initialdir=remembered_dir("spreadsheet", APP_DIR), initialfile=suggested,
            defaultextension=".xlsx", filetypes=[("Excel spreadsheet", "*.xlsx")],
            title=T("Save a blank spreadsheet for this design"))
        if not path:
            return
        remember_dir("spreadsheet", path)
        try:
            columns = lg.write_spreadsheet_template(template, self.per_page(), path)
        except PermissionError:
            messagebox.showerror(T("Could not save"),
                                 T("That file is open in Excel. Close it and try again."))
            return
        except Exception as exc:
            messagebox.showerror(T("Could not write the spreadsheet"), str(exc))
            return
        if messagebox.askyesno(
                T("Spreadsheet ready"),
                T("Saved with these columns:\n\n   {columns}\n\nFill it in, then use Import spreadsheet. Hover any heading in Excel for what goes in it.\n\nOpen it now?").format(columns=', '.join(columns))):
            self._open_file(path)

    @staticmethod
    def _open_file(path):
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)                         # noqa
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            open_in_explorer(path)

    def import_data(self):
        if not self.current_template():
            self.go_step(STEP_DESIGN)
            return
        path = filedialog.askopenfilename(filetypes=DATA_TYPES,
                                          initialdir=remembered_dir("spreadsheet", APP_DIR))
        if not path:
            return
        remember_dir("spreadsheet", path)
        warnings = []
        try:
            imported = lg.load_xlsx(path, warnings)
        except Exception as exc:
            log.exception("spreadsheet import failed: %s", path)
            messagebox.showerror(T("Could not read that file"), str(exc))
            return
        log.info("imported %d row(s) from %s", len(imported), path)
        if not imported:
            messagebox.showwarning(T("Nothing to import"), T("That file has no data rows."))
            return
        if self.rows and not messagebox.askyesno(
                T("Replace current stickers?"),
                T("This will replace the {n} sticker(s) already listed.\n\nContinue?").format(n=len(self.rows))):
            return
        self._remember(T("import a spreadsheet"))
        self._new_autosave_name()
        self.rows = imported
        self._rows_changed()
        self.refresh_table()
        for warning in warnings:
            messagebox.showwarning(T("Something in the spreadsheet"), warning)
        missing = self.check_files()
        if missing:
            messagebox.showwarning(
                T("Some files were not found"),
                T("The spreadsheet worked, but these files are missing:\n\n") + "\n".join(missing[:12]))
        else:
            self.toast(T("{n} sticker(s) imported.").format(n=len(imported)))

    def check_files(self):
        """Plain-language list of anything that will not render."""
        if not self.current_template():
            return []
        renderer = self.new_renderer()
        problems = []
        seen_codes = {}          # payload -> first sticker number, for the duplicate check
        for n, row in enumerate(self.rows, start=1):
            for key, label, kind in self.data_fields():
                if self.field_kind(kind) in ("text", "choice"):
                    continue
                value = str(row.get(key, "")).strip()
                if not value:
                    problems.append(T("Sticker {n}: no {field} given").format(n=n, field=label.lower()))
                    continue
                path = renderer._resolve(value)
                if path is None:
                    problems.append(T("Sticker {n}: cannot find {file}").format(n=n, file=value))
                    continue
                # A crop made by an older version of the app has no padding
                # note in it, so the renderer would fit the padding into the
                # box and the barcode would print about 2 mm too narrow. The
                # file name gives it away; ask for it to be picked again.
                if (path.lower().endswith(".pdf")
                        and re.match(r"barcode_.*_p\d+", os.path.basename(path))
                        and lg.crop_padding_mm(path) == 0):
                    problems.append(T("Sticker {n}: {file} was cut out by an older version and will print slightly too small. Delete it from the assets folder and pick it again with From sheet.").format(n=n, file=value))
                    continue
                # Two stickers carrying the very same square code - same
                # article, same destination - is nearly always a mistake, and
                # invisible on the printed sheet. Say so.
                if path.lower().endswith(".pdf") and lg.crop_padding_mm(path) > 0:
                    payload = bs.decode_datamatrix(path)
                    if payload:
                        info = bs.describe_payload(payload)
                        if payload in seen_codes and seen_codes[payload] != n:
                            problems.append(T("Sticker {n}: same square code as sticker {other} (article {article}, destination {destination}). Meant to be? Different stickers usually carry different codes.").format(
                                n=n, other=seen_codes[payload], article=info.get('article', '?'),
                                destination=info.get('destination', '?')))
                        seen_codes.setdefault(payload, n)
                # A barcode cut from a client sheet must print at full size
                # or it will not scan. If this design's box for it is too
                # narrow, say so before the sheets are printed.
                if path.lower().endswith(".pdf") and lg.crop_padding_mm(path) > 0:
                    box = next((e for e in self.current_template()["elements"]
                                if e.get("source") == f"column:{key}"), None)
                    if box and float(box.get("w", 0)) < lg.BARCODE_MIN_WIDTH_MM:
                        problems.append(T("Sticker {n}: this design's {field} box is only {w:g} mm wide - a scannable barcode needs {min:g} mm. Use a picture here, or another design.").format(
                            n=n, field=label.lower(), w=box['w'], min=lg.BARCODE_MIN_WIDTH_MM))
        return problems

    # -- jobs -------------------------------------------------------------------
    def job_dict(self):
        return {
            "sheet": self.current_sheet()["id"],
            "template": self.current_template()["id"],
            "cut_lines": self.cut_var.get(),
            "placement": list(self.placement()),
            "autofill": self.autofill(),
            "page_mode": self.mode_key(),
            "rows": self.rows,
        }

    def job_files(self):
        """Every image and barcode file the current stickers refer to."""
        renderer = self.new_renderer()
        found = []
        for row in self.rows:
            for key, _, kind in self.data_fields():
                if self.field_kind(kind) in ("text", "choice"):
                    continue
                path = renderer._resolve(str(row.get(key, "")).strip())
                if path and path not in found:
                    found.append(path)
        return found

    def save_job(self):
        """Save the job on its own, or packaged with every file it uses.

        Returns True if something was written.
        """
        if not self.rows:
            messagebox.showinfo(T("Nothing to save"), T("Add at least one sticker first."))
            return False
        answer = ask_three(
            self, T("Save job"),
            T("Save the job on its own, or package it with all its images and barcodes into one file you can hand to someone else?\n\nA job on its own only works where those files already are. A package works anywhere."),
            [(T("Save job"), "job"), (T("Package with files"), "package"), (T("Cancel"), None)])
        if answer == "job":
            return self._write_job()
        if answer == "package":
            return self._write_package()
        return False

    def _write_job(self):
        os.makedirs(JOB_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=remembered_dir("job", JOB_DIR), defaultextension=".json",
            filetypes=[("Saved jobs", "*.json")])
        if not path:
            return False
        remember_dir("job", path)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.job_dict(), f, indent=2, ensure_ascii=False)
        self._mark_saved()
        log.info("job saved: %s (%d stickers)", path, len(self.rows))
        self.toast(T("Saved  {name}").format(name=os.path.basename(path)))
        return True

    def _write_package(self):
        """A zip: job.json plus every referenced file, rewritten to bare names
        so it unpacks cleanly into any copy of the app's assets folder."""
        os.makedirs(JOB_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=remembered_dir("job", JOB_DIR), defaultextension=".zip",
            filetypes=[("Job package", "*.zip")], title=T("Package this job"))
        if not path:
            return False
        remember_dir("job", path)

        files = self.job_files()
        job = self.job_dict()
        # inside the package every file is referred to by bare name
        keys = [k for k, _, kind in self.data_fields()
                if self.field_kind(kind) not in ("text", "choice")]
        job["rows"] = [dict(r, **{k: os.path.basename(str(r.get(k, "")))
                                  for k in keys if r.get(k)}) for r in self.rows]
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("job.json", json.dumps(job, indent=2, ensure_ascii=False))
                for f in files:
                    z.write(f, "assets/" + os.path.basename(f))
        except Exception as exc:
            log.exception("package failed: %s", path)
            messagebox.showerror(T("Could not package the job"), str(exc))
            return False
        log.info("job packaged: %s (%d stickers, %d files)", path, len(self.rows), len(files))
        self.toast(T("Packaged  {name}  with {n} file(s)").format(name=os.path.basename(path), n=len(files)))
        return True

    def load_job(self):
        os.makedirs(JOB_DIR, exist_ok=True)
        path = filedialog.askopenfilename(
            initialdir=remembered_dir("job", JOB_DIR),
            filetypes=[("Jobs and packages", "*.json *.zip"), ("Saved jobs", "*.json"),
                       ("Job packages", "*.zip")])
        if not path:
            return
        remember_dir("job", path)
        try:
            if path.lower().endswith(".zip"):
                job = self._unpack_job(path)
            else:
                with open(path, encoding="utf-8") as f:
                    job = json.load(f)
        except Exception as exc:
            log.exception("job open failed: %s", path)
            messagebox.showerror(T("Could not open that job"), str(exc))
            return
        log.info("job opened: %s", path)
        self.open_job_data(job, os.path.basename(path))

    def open_job_data(self, job, name=""):
        # A job names its paper and template by id. If either has been
        # renamed or deleted since, say so - silently leaving whatever was
        # already selected would print the job at the wrong size.
        if not self._undoing:
            if self.rows:
                self._remember(T("open a job"), whole_job=True)
            self._new_autosave_name()
        missing = []

        wanted_sheet = job.get("sheet")
        found = next((n for n, s in self.sheets.items()
                      if s["id"] == wanted_sheet), None)
        if found:
            self.sheet_var.set(found)
            self._current_sheet_name = found
            self.sheet_confirmed = True
        else:
            missing.append(T('paper layout "{name}"').format(name=wanted_sheet))
        self._refresh_templates()

        wanted_template = job.get("template")
        found = next((n for n, t in self.templates.items()
                      if t["id"] == wanted_template), None)
        if found:
            self.template_var.set(found)
            self.design_confirmed = True
            self.template_chosen()
        else:
            missing.append(T('template "{name}"').format(name=wanted_template))

        if missing:
            messagebox.showwarning(
                T("Part of this job is missing"),
                T("This job was saved with {what}, which is no longer here.\n\nThe stickers have been loaded, but check the paper and template at the top before making a PDF - what is selected now is not what the job was saved with.").format(what=T(" and ").join(missing)))

        self.cut_var.set(job.get("cut_lines", CUT_NONE)
                         if job.get("cut_lines") in CUT_LABELS else CUT_NONE)
        across, down = (job.get("placement") or ["center", "center"])[:2]
        self.across_var.set(dict((v, n) for n, v in ACROSS_LABELS).get(across, T("Center")))
        self.down_var.set(dict((v, n) for n, v in DOWN_LABELS).get(down, T("Center")))
        self.autofill_var.set(bool(job.get("autofill", False)))
        self.mode_var.set(MODE_CONTINUOUS if job.get("page_mode") == "continuous"
                          else MODE_SECTIONED)
        # a job that leans on a print option shows them, so the setting is
        # visible rather than silently in force
        self._toggle_advanced(force=self._options_changed_from_default())
        self.rows = job.get("rows", [])
        self._rows_changed()
        if not self._undoing:
            self._mark_saved()            # a job just opened is, by definition, saved
        self._remember_choice()
        self._rebuild_columns()
        self.show("stickers")
        self.go_step(STEP_STICKERS)
        if name:
            self.toast(T("Opened  {name}").format(name=name))

    def _unpack_job(self, path):
        """Read job.json out of a package and drop its files into assets.

        A file that is already there with the same contents is left alone; one
        with the same name but different contents is kept under a new name so
        neither job loses its picture.
        """
        os.makedirs(ASSET_DIR, exist_ok=True)
        renamed = {}
        with zipfile.ZipFile(path) as z:
            job = json.loads(z.read("job.json").decode("utf-8"))
            for member in z.namelist():
                if not member.startswith("assets/") or member.endswith("/"):
                    continue
                name = os.path.basename(member)
                data = z.read(member)
                target = os.path.join(ASSET_DIR, name)
                if os.path.exists(target):
                    with open(target, "rb") as f:
                        if f.read() == data:
                            continue                     # same file already here
                    stem, ext = os.path.splitext(name)
                    import hashlib
                    tag = hashlib.sha1(data).hexdigest()[:6]
                    name = f"{stem}_{tag}{ext}"
                    renamed[os.path.basename(member)] = name
                    target = os.path.join(ASSET_DIR, name)
                with open(target, "wb") as f:
                    f.write(data)
        if renamed:
            for row in job.get("rows", []):
                for key, value in list(row.items()):
                    if isinstance(value, str) and value in renamed:
                        row[key] = renamed[value]
            log.info("package: %d file(s) renamed to avoid clashes", len(renamed))
        return job

    # -- preview ------------------------------------------------------------------
    def planned_pages(self):
        sheet, template = self.current_sheet(), self.current_template()
        if not sheet or not template or not self.rows:
            return []
        return lg.plan_pages(sheet, template, self.rows, self.mode_key(), self.autofill())

    def jump_to_selected(self):
        """Clicking a sticker shows the first page it lands on."""
        i = self.selected_index()
        if i is not None:
            wanted = self.rows[i]
            for number, page in enumerate(self.planned_pages()):
                if any(row is wanted for row in page):
                    self.preview_page = number
                    break
        self.update_preview()

    def step_preview(self, direction):
        self.preview_page += direction
        self.update_preview()

    def update_preview(self):
        pages = self.planned_pages()
        if not pages:
            self.preview_label.set_text(T("Add a sticker to preview the pages."))
            self.page_label.configure(text="")
            self.prev_button.configure(state="disabled")
            self.next_button.configure(state="disabled")
            return
        self.preview_page = max(0, min(self.preview_page, len(pages) - 1))
        self.page_label.configure(text=T("Page {n} of {total}").format(n=self.preview_page + 1, total=len(pages)))
        self.prev_button.configure(state="normal" if self.preview_page > 0 else "disabled")
        self.next_button.configure(
            state="normal" if self.preview_page < len(pages) - 1 else "disabled")

        try:
            import pypdfium2 as pdfium
        except ImportError:
            self.preview_label.set_text(T("Preview needs pypdfium2 and pillow."))
            return
        try:
            os.makedirs(OUT_DIR, exist_ok=True)
            tmp = os.path.join(OUT_DIR, "_preview.pdf")
            # Draw just this one page, exactly as it will come out of Create
            # PDF - same mode, same cut lines, same part-filled last page.
            self.new_renderer().render(self.rows, tmp, cut_lines=self.cut_key(),
                                       mode=self.mode_key(),
                                       pages=[pages[self.preview_page]])
            doc = pdfium.PdfDocument(tmp)
            image = doc[0].render(scale=1.6).to_pil()
            doc.close()

            # a hairline round the page, so white paper stands off the well
            self.preview_label.set_image(image, frame=ui.BORDER_STRONG)
        except Exception as exc:
            self.preview_label.set_text(f"Preview failed:\n{exc}")

    # -- output --------------------------------------------------------------------
    def _clear_result(self):
        if self.result_banner is not None:
            self.result_banner.destroy()
            self.result_banner = None

    def create_pdf(self):
        if not self.rows:
            messagebox.showinfo(T("Nothing to make"), T("Add at least one sticker first."))
            return
        if not self.current_template():
            messagebox.showinfo(T("No template"), T("Pick a template before making the PDF."))
            return

        problems = self.check_files()
        if problems:
            listing = "\n".join(problems[:12])
            if len(problems) > 12:
                listing += T("\n...and {n} more").format(n=len(problems) - 12)
            if not messagebox.askyesno(
                    T("Some things are missing"),
                    T("{listing}\n\nMake the PDF anyway, leaving those blank?").format(listing=listing)):
                return

        sheet = self.current_sheet()
        pages = lg.plan_pages(sheet, self.current_template(), self.rows,
                              self.mode_key(), self.autofill())
        labels = sum(len(p) for p in pages)

        if len(pages) > BIG_JOB_PAGES:
            if not messagebox.askyesno(
                    T("That is a big job"),
                    T("This will make {pages} pages and {labels} labels.\n\nThat is a lot of paper. Carry on?").format(pages=len(pages), labels=labels),
                    icon="warning"):
                return

        os.makedirs(OUT_DIR, exist_ok=True)
        import datetime
        suggested = "%s_%s.pdf" % (slugify(self.current_template()["display_name"]),
                                   datetime.date.today().isoformat())
        path = filedialog.asksaveasfilename(
            initialdir=remembered_dir("pdf", OUT_DIR), defaultextension=".pdf",
            initialfile=suggested, filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        remember_dir("pdf", path)
        self.write_pdf(path, pages, labels)

    def write_pdf(self, path, pages=None, labels=None):
        sheet = self.current_sheet()
        if pages is None:
            pages = self.planned_pages()
            labels = sum(len(p) for p in pages)
        try:
            renderer = self.new_renderer()
            renderer.render(self.rows, path, cut_lines=self.cut_key(),
                            mode=self.mode_key())
        except PermissionError:
            log.warning("PDF not written, file locked: %s", path)
            messagebox.showerror(
                T("Could not save"),
                T("That PDF is open in another program. Close it and try again."))
            return False
        except Exception:
            log.exception("PDF generation failed: %s", path)
            messagebox.showerror(T("Something went wrong"), traceback.format_exc())
            return False
        log.info("PDF written: %s  %d page(s), %d labels, sheet=%s template=%s mode=%s",
                 path, len(pages), labels, sheet["id"], self.current_template()["id"],
                 self.mode_key())

        self.last_pdf = path
        self._mark_saved()
        self._paint_stepper()
        self._clear_result()
        self.result_banner = ui.Banner(
            self.result_holder, "success",
            T("PDF ready: {pages} page(s), {labels} labels.").format(pages=len(pages), labels=labels),
            actions=[(T("Open PDF"), "pdf", lambda: self._open_file(path)),
                     (T("Show in folder"), "folder", lambda: open_in_explorer(path))],
            wrap=300, on_close=self._clear_result)
        self.result_banner.grid(row=0, column=0, sticky="we")
        return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    for folder in ("sheets", "templates", "assets", "fonts"):
        seed_from_bundle(folder)
    for folder in ("jobs", "out"):
        os.makedirs(os.path.join(APP_DIR, folder), exist_ok=True)
    # START EDITOR.bat passes --editor: the same app, opened on its
    # Templates screen.
    start = "templates" if "--editor" in argv else "home"
    App(start=start).mainloop()


if __name__ == "__main__":
    main()
