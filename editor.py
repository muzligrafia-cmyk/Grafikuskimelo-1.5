"""
editor.py  --  the template editor: draw a label design by splitting boxes.

Lives inside the main window as the "Templates" screen (EditorPane), and
shares the engine, fonts and thumbnails with the sticker maker. Saves
straight into the templates folder, and the sticker maker picks a saved
design up at once - no restart.

    python editor.py        opens the app on the Templates screen
"""

import os
import sys
import json
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, simpledialog

import labelgen as lg
import editor_model as em
import thumbnails as th
import strings
from strings import T
import applog
from applog import log
import ui

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR


def resource(*parts):
    beside = os.path.join(APP_DIR, *parts)
    return beside if os.path.exists(beside) else os.path.join(BUNDLE_DIR, *parts)


applog.setup(APP_DIR)
TEMPLATE_DIR = os.path.join(APP_DIR, "templates")
SHEET_DIR = os.path.join(APP_DIR, "sheets")
ASSET_DIR = os.path.join(APP_DIR, "assets")
OUT_DIR = os.path.join(APP_DIR, "out")
if strings.LANG_DIR is None:
    try:
        with open(os.path.join(APP_DIR, "settings.json"), encoding="utf-8") as _f:
            _settings = json.load(_f)
    except Exception:
        _settings = {}
    strings.setup(resource("lang"), _settings.get("language", "en"))

FONT_FILES = {
    "acumin_display": resource("fonts", "acumin-pro-extra-condensed-bold.ttf"),
    "acumin_text": resource("fonts", "Acumin-Pro-ExtraCond-Reg.ttf"),
}

TYPE_LABELS = [("empty", T("Empty")), ("text", T("Text (one line)")),
               ("multiline", T("Text (several lines)")), ("static", T("Fixed words")),
               ("image", T("Picture")), ("artwork", T("Picture or barcode")),
               ("barcode", T("Barcode"))]
# One word under each pictogram, so nobody has to hover to find out.
TYPE_SHORT = {"empty": T("Empty"), "text": T("Text"), "multiline": T("Lines"),
              "static": T("Fixed"), "image": T("Picture"), "artwork": T("Pic/code"),
              "barcode": T("Barcode")}
STYLE_LABELS = [("none", T("None")), ("switch", T("Black or white (PM chooses)")),
                ("colour", T("Colour the PM picks"))]
STYLE_CHIPS = [("none", T("None"), "#ffffff"), ("switch", T("Black / white"), "#222222"),
               ("colour", T("PM colour"), "#ffe94d")]
H_LABELS = [("left", T("Left")), ("center", T("Centre")), ("right", T("Right"))]
V_LABELS = [("top", T("Top")), ("center", T("Centre")), ("bottom", T("Bottom"))]

CELL_FILL = {"empty": "#ffffff", "text": "#fff8dc", "multiline": "#fff2c9", "static": "#f0f1ef",
             "image": "#e3eefa", "artwork": "#dcebf3", "barcode": "#e6f3dc"}


def cmyk_hex(c):
    c, m, y, k = [float(v) / 100 for v in c]
    return "#%02x%02x%02x" % (round(255 * (1 - c) * (1 - k)), round(255 * (1 - m) * (1 - k)),
                              round(255 * (1 - y) * (1 - k)))


def hex_cmyk(h):
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    k = 1 - max(r, g, b)
    if k >= 0.999:
        return [0, 0, 0, 100]
    return [round(100 * (1 - r - k) / (1 - k)), round(100 * (1 - g - k) / (1 - k)),
            round(100 * (1 - b - k) / (1 - k)), round(100 * k)]


Tooltip = ui.Tooltip


def label_for(pairs, key):
    return dict(pairs).get(key, key)


def key_for(pairs, label):
    for k, l in pairs:
        if l == label:
            return k
    return pairs[0][0]


# ---------------------------------------------------------------------------
# new-design dialog
# ---------------------------------------------------------------------------

class NewDialog(tk.Toplevel):
    """Name, size and a starting grid - everything a new label needs."""

    def __init__(self, parent, width=None, height=None, name=""):
        super().__init__(parent)
        self.title(T("New design"))
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.configure(background=ui.BG)
        self.result = None
        body = ttk.Frame(self, padding=22)
        body.pack()

        head = ttk.Frame(body)
        head.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 14))
        ttk.Label(head, image=ui.icon("design", 28, ui.ACCENT)).grid(row=0, column=0, padx=(0, 10))
        ttk.Label(head, text=T("New design"), style="H2.TLabel").grid(row=0, column=1, sticky="w")

        ttk.Label(body, text=T("Name")).grid(row=1, column=0, sticky="w", pady=5)
        self.name = tk.StringVar(value=name)
        name_entry = ttk.Entry(body, textvariable=self.name, width=40)
        name_entry.grid(row=1, column=1, columnspan=3, sticky="we", pady=5)

        ttk.Label(body, text=T("Size")).grid(row=2, column=0, sticky="w", pady=5)
        self.presets = em.presets(SHEET_DIR) + [(T("Custom"), None, None)]
        self.preset = tk.StringVar(value=self.presets[0][0])
        box = ttk.Combobox(body, textvariable=self.preset, state="readonly", width=38,
                           values=[p[0] for p in self.presets])
        box.grid(row=2, column=1, columnspan=3, sticky="we", pady=5)
        box.bind("<<ComboboxSelected>>", self._preset_chosen)

        ttk.Label(body, text=T("Width (mm)")).grid(row=3, column=0, sticky="w", pady=5)
        self.w = tk.StringVar()
        ttk.Entry(body, textvariable=self.w, width=9).grid(row=3, column=1, sticky="w")
        ttk.Label(body, text=T("Height (mm)")).grid(row=3, column=2, sticky="e", padx=(12, 6))
        self.h = tk.StringVar()
        ttk.Entry(body, textvariable=self.h, width=9).grid(row=3, column=3, sticky="w")

        ttk.Label(body, text=T("Start with")).grid(row=4, column=0, sticky="w", pady=(12, 5))
        grid = ttk.Frame(body)
        grid.grid(row=4, column=1, columnspan=3, sticky="w", pady=(12, 5))
        self.cols = tk.StringVar(value="1")
        self.rows = tk.StringVar(value="1")
        ttk.Spinbox(grid, from_=1, to=12, width=4, textvariable=self.cols).grid(row=0, column=0)
        ttk.Label(grid, text=T("columns x")).grid(row=0, column=1, padx=6)
        ttk.Spinbox(grid, from_=1, to=12, width=4, textvariable=self.rows).grid(row=0, column=2)
        ttk.Label(grid, text=T("rows")).grid(row=0, column=3, padx=6)

        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=4, sticky="e", pady=(20, 0))
        ttk.Button(buttons, text=T("Cancel"), command=self.destroy).grid(row=0, column=0, padx=6)
        ttk.Button(buttons, text=T("Create"), style="Accent.TButton",
                   command=self._ok).grid(row=0, column=1)
        if width and height:
            match = next((p[0] for p in self.presets
                          if p[1] and abs(p[1] - width) < 0.01 and abs(p[2] - height) < 0.01), None)
            self.preset.set(match or T("Custom"))
            self.w.set(f"{width:g}")
            self.h.set(f"{height:g}")
        else:
            self._preset_chosen()
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        ui.centre_on(self, parent.winfo_toplevel())
        name_entry.focus_set()
        self.grab_set()

    def _preset_chosen(self, *_):
        for label, w, h in self.presets:
            if label == self.preset.get() and w:
                self.w.set(f"{w:g}")
                self.h.set(f"{h:g}")

    def _ok(self):
        try:
            w = float(self.w.get().replace(",", "."))
            h = float(self.h.get().replace(",", "."))
            c = max(1, int(self.cols.get()))
            r = max(1, int(self.rows.get()))
        except ValueError:
            messagebox.showwarning(T("Check the numbers"),
                                   T("Width, height, columns and rows must be numbers."), parent=self)
            return
        if not self.name.get().strip():
            messagebox.showwarning(T("Name it"), T("Give the design a name first."), parent=self)
            return
        self.result = (self.name.get().strip(), w, h, c, r)
        self.destroy()


class Chips(tk.Frame):
    """A row of small choices, the chosen one framed green."""

    def __init__(self, parent, options, command, background=ui.SURFACE):
        super().__init__(parent, background=background)
        self.command = command
        self.chips = {}
        for index, (key, label, swatch) in enumerate(options):
            chip = tk.Frame(self, background=ui.SURFACE, highlightthickness=2,
                            highlightbackground=ui.BORDER, cursor="hand2", padx=6, pady=4)
            chip.grid(row=0, column=index, padx=(0, 6))
            if swatch:
                tk.Label(chip, background=swatch, width=2, height=1, relief="flat",
                         highlightthickness=1, highlightbackground=ui.BORDER_STRONG).pack(
                    side="left", padx=(0, 6))
            tk.Label(chip, text=label, background=ui.SURFACE, font=ui.font(9)).pack(side="left")
            ui.bind_tree(chip, "<Button-1>", lambda e, k=key: self.command(k))
            self.chips[key] = chip

    def select(self, key):
        for k, chip in self.chips.items():
            chip.configure(highlightbackground=ui.ACCENT if k == key else ui.BORDER)


# ---------------------------------------------------------------------------
# the editor
# ---------------------------------------------------------------------------

class EditorPane(tk.Frame):
    GRAB = 6            # px within which a border can be grabbed

    def __init__(self, parent, app=None):
        super().__init__(parent, background=ui.BG)
        self.app = app
        self.design = None
        self.path = None
        self.selected = []
        self.undo_stack, self.redo_stack = [], []
        self.pen_on = tk.BooleanVar(value=False)
        self.pen_width = tk.StringVar(value="0.5 pt")
        self.pen_color = em.K
        self.dragging = None
        self.preview_photo = None
        self.dirty = False
        self._preview_job = None
        self._bound = []
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.start = tk.Frame(self, background=ui.BG)
        self.start.grid(row=0, column=0, sticky="nsew")
        self.work = tk.Frame(self, background=ui.BG)
        self.work.grid(row=0, column=0, sticky="nsew")
        self._pending = {}
        self._syncing = False
        self._typing_in = None
        self._build_start()
        self._build()
        # Every box saves itself a moment after you stop typing - no Enter
        # needed. (Enter and clicking away still save at once.)
        for var, what, delay in ((self.name_var, "name", 350), (self.static_var, "static", 350),
                                 (self.lines_var, "lines", 350),
                                 (self.cap_var, "cap", 600), (self.gpad_var, "gpad", 600),
                                 (self.w_var, "w", 900), (self.h2_var, "h", 900)):
            var.trace_add("write", lambda *a, w=what, d=delay: self._live(w, d))
        for side, var in self.pad_vars.items():
            var.trace_add("write", lambda *a, s=side: self._live("pad_" + s, 600))
        self.design_name.trace_add("write", lambda *a: None if self._syncing else self._design_name_changed())
        self.show_start()

    # -- keyboard, only while this screen is showing -----------------------------
    def activate(self):
        top = self.winfo_toplevel()
        for seq, fn in (("<Control-z>", lambda e: self._key(self.undo)),
                        ("<Control-y>", lambda e: self._key(self.redo)),
                        ("<Control-s>", lambda e: self._key(self.save)),
                        ("<Delete>", lambda e: self._key(self.delete_selected, typing=False))):
            self._bound.append((seq, top.bind(seq, fn, add="+")))

    def deactivate(self):
        top = self.winfo_toplevel()
        for seq, fid in self._bound:
            try:
                top.unbind(seq, fid)
            except tk.TclError:
                pass
        self._bound = []

    def _key(self, fn, typing=True):
        if self.design is None:
            return
        focus = self.focus_get()
        if not typing and isinstance(focus, (tk.Entry, ttk.Entry, ttk.Spinbox, ttk.Combobox)):
            return                      # Delete inside a text box edits the text
        fn()

    def _parent(self):
        return self.winfo_toplevel()

    # -- saving what is typed, as it is typed ------------------------------------
    def _live(self, what, delay):
        if self._syncing or self.design is None:
            return
        self._typing_in = list(self.selected)      # the box these keystrokes belong to
        job = self._pending.pop(what, None)
        if job:
            self.after_cancel(job)
        self._pending[what] = self.after(delay, lambda: self._run_live(what))

    def _run_live(self, what):
        self._pending.pop(what, None)
        if self.design is None:
            return
        if what in ("w", "h"):
            self._size_typed(what)
        elif what == "gpad":
            self._global_pad()
        elif what.startswith("pad_"):
            self._pad_edited(what[4:])
        else:
            self._changed(what)

    def flush_pending(self):
        """Apply anything still waiting to be saved, before the selection
        changes or the design is saved, so it lands on the right box."""
        for what in list(self._pending):
            job = self._pending.pop(what, None)
            if job:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
            if self.design is not None:
                self._run_live(what)
        self._typing_in = None

    def _sync(self, var, value):
        """Show a value in a box - unless the box is being typed in, so the
        cursor and any trailing space stay where the person left them."""
        focus = self.focus_get()
        try:
            if (self._typing_in == self.selected and focus is not None
                    and str(focus.cget("textvariable")) == str(var)):
                return
        except (tk.TclError, AttributeError):
            pass
        if var.get() != value:
            var.set(value)

    # -- the start screen: what to work on ---------------------------------------
    def _build_start(self):
        s = self.start
        s.columnconfigure(0, weight=1)
        s.rowconfigure(1, weight=1)
        head = tk.Frame(s, background=ui.BG, padx=28, pady=20)
        head.grid(row=0, column=0, sticky="we")
        ttk.Label(head, text=T("Label templates"), style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(head, text=T("Start a new design, or click one to change it."),
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.start_gallery = ui.Gallery(s, self._open_from_gallery)
        self.start_gallery.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))

    def refresh_start(self):
        items = []
        names = sorted(os.listdir(TEMPLATE_DIR)) if os.path.isdir(TEMPLATE_DIR) else []
        for name in names:
            if not name.endswith(".json"):
                continue
            full = os.path.join(TEMPLATE_DIR, name)
            try:
                data = lg.load_json(full)
            except Exception:
                continue
            try:
                image = th.template_thumbnail(data, 150)
            except Exception:
                image = None
            editable = "editor" in data
            items.append({
                "key": full, "title": data.get("display_name", name), "image": image,
                "detail": f"{data.get('design_width', 0):g} x {data.get('design_height', 0):g} mm",
                "disabled_reason": None if editable else T("Hand-made - can't be opened here"),
            })
        items.sort(key=lambda i: (bool(i["disabled_reason"]), i["title"].lower()))
        self.start_gallery.set_items(
            items, extra=("plus_circle", T("New blank design"),
                          T("Pick a size and start cutting"), self.new_design),
            extra_first=True)

    def show_start(self):
        self.refresh_start()
        self.start.tkraise()

    def _open_from_gallery(self, path):
        self.open_design(path)

    # -- the workbench -------------------------------------------------------------
    def _build(self):
        w = self.work
        w.columnconfigure(0, weight=1)
        w.rowconfigure(1, weight=1)

        bar = tk.Frame(w, background=ui.SURFACE, padx=12, pady=8,
                       highlightthickness=1, highlightbackground=ui.BORDER)
        bar.grid(row=0, column=0, sticky="we", padx=16, pady=(14, 10))

        ui.icon_button(bar, "arrow_left", T("Back to all designs"), self.close_design,
                       text=T("All designs")).pack(side="left")
        self._sep(bar)
        groups = [
            [("split_h2", T("Split in 2 across"), lambda: self.split_selected("h", 2)),
             ("split_h3", T("Split in 3 across"), lambda: self.split_selected("h", 3)),
             ("split_v2", T("Split in 2 down"), lambda: self.split_selected("v", 2)),
             ("split_v3", T("Split in 3 down"), lambda: self.split_selected("v", 3))],
            [("trash", T("Delete the selected cells") + "  (Del)", self.delete_selected),
             ("copy", T("Duplicate the selected cells"), self.duplicate_selected),
             ("merge", T("Merge the selected cells into one"), self.merge_selected)],
            [("undo", T("Undo") + "  (Ctrl+Z)", self.undo),
             ("redo", T("Redo") + "  (Ctrl+Y)", self.redo)],
        ]
        for group in groups:
            for name, tip, cmd in group:
                ui.icon_button(bar, name, tip, cmd, size=20).pack(side="left", padx=1)
            self._sep(bar)

        # the pen: a toggle with the pencil on it, then weight and colour
        self.pen_button = ttk.Checkbutton(bar, variable=self.pen_on, style="Toolbutton",
                                          image=ui.icon("pen", 20), command=self._pen_toggled)
        self.pen_button.pack(side="left")
        Tooltip(self.pen_button, T("Pen: with this on, click a dotted line to draw it. Click it again to rub it out."))
        ttk.Combobox(bar, textvariable=self.pen_width, width=7, state="readonly",
                     values=list(em.PEN_WIDTHS)).pack(side="left", padx=(6, 4))
        self.pen_swatch = tk.Label(bar, width=2, background="#000000", relief="flat",
                                   highlightthickness=1, highlightbackground=ui.BORDER_STRONG,
                                   cursor="hand2")
        self.pen_swatch.pack(side="left", ipady=2)
        Tooltip(self.pen_swatch, T("Line colour"))
        self.pen_swatch.bind("<Button-1>", lambda e: self.pick_pen_color())

        ttk.Button(bar, text=" " + T("Save"), image=ui.icon("check", 18, "#ffffff"),
                   compound="left", style="Accent.TButton", command=self.save).pack(side="right")
        ui.icon_button(bar, "copy", T("Save under another name"), self.save_as,
                       text=T("Save a copy")).pack(side="right", padx=(0, 6))

        main = tk.Frame(w, background=ui.BG)
        main.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=0, minsize=390)
        main.rowconfigure(0, weight=1)

        left = tk.Frame(main, background=ui.SUNKEN, highlightthickness=1,
                        highlightbackground=ui.BORDER)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        title_row = tk.Frame(left, background=ui.SUNKEN, padx=14, pady=10)
        title_row.grid(row=0, column=0, sticky="we")
        title_row.columnconfigure(1, weight=1)
        tk.Label(title_row, image=ui.icon("edit", 16, ui.MUTED), background=ui.SUNKEN).grid(
            row=0, column=0, padx=(0, 6))
        self.design_name = tk.StringVar()
        name_entry = tk.Entry(title_row, textvariable=self.design_name, relief="flat",
                              background=ui.SUNKEN, foreground=ui.TEXT,
                              font=ui.font(14, "semibold"), highlightthickness=0,
                              insertbackground=ui.TEXT)
        name_entry.grid(row=0, column=1, sticky="we")
        name_entry.bind("<FocusOut>", lambda ev: self._design_name_changed())
        name_entry.bind("<Return>", lambda ev: (self._design_name_changed(), self.canvas.focus_set()))
        Tooltip(name_entry, T("The design's name - click to change it"))
        self.size_label = tk.Label(title_row, text="", background=ui.SUNKEN, foreground=ui.MUTED,
                                   font=ui.font(10))
        self.size_label.grid(row=0, column=2, sticky="e")

        self.canvas = tk.Canvas(left, background=ui.SUNKEN, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Motion>", self.on_move)
        self.canvas.bind("<Double-Button-1>", lambda e: self.name_entry.focus_set())

        self.status_holder = tk.Frame(left, background=ui.SUNKEN, padx=12, pady=0)
        self.status_holder.grid(row=2, column=0, sticky="we", pady=(0, 10))
        self.status_holder.columnconfigure(0, weight=1)
        self.status_widget = None

        right = tk.Frame(main, background=ui.BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self._build_properties(right)

    @staticmethod
    def _sep(bar):
        tk.Frame(bar, background=ui.BORDER, width=1).pack(side="left", fill="y", padx=8, pady=4)

    def _build_properties(self, right):
        cell = ui.Card(right, padding=16)
        cell.grid(row=0, column=0, sticky="we")
        cell.columnconfigure(1, weight=1)
        self.cell_card = cell
        self.rows = {}                      # name -> (label widget, field widget) for show/hide

        # what to do when nothing is selected: a short picture-led hint
        self.hint = tk.Frame(cell, background=ui.SURFACE)
        self.hint.grid(row=0, column=0, columnspan=2, sticky="we")
        tk.Label(self.hint, text=T("Click a box on the label"), background=ui.SURFACE,
                 font=ui.font(12, "semibold"), foreground=ui.TEXT).pack(anchor="w")
        tk.Label(self.hint, text=T("Then choose what it holds."), background=ui.SURFACE,
                 foreground=ui.MUTED).pack(anchor="w", pady=(0, 10))
        for picto, line in (("split_h2", T("Cut a box into parts")),
                            ("merge", T("Shift+click several boxes to merge or delete them")),
                            ("arrow_right", T("Drag a dotted line to resize")),
                            ("pen", T("Pen: click a dotted line to print it"))):
            row = tk.Frame(self.hint, background=ui.SURFACE)
            row.pack(anchor="w", pady=3)
            tk.Label(row, image=ui.icon(picto, 18, ui.ACCENT), background=ui.SURFACE).pack(side="left")
            tk.Label(row, text="  " + line, background=ui.SURFACE, foreground=ui.MUTED).pack(side="left")

        self.props = tk.Frame(cell, background=ui.SURFACE)
        self.props.grid(row=1, column=0, columnspan=2, sticky="we")
        self.props.columnconfigure(1, weight=1)
        p = self.props

        ttk.Label(p, text=T("This box holds"), style="CardH3.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        types = tk.Frame(p, background=ui.SURFACE)
        types.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        self.type_buttons = {}
        for i, (key, text) in enumerate(TYPE_LABELS):
            b = tk.Frame(types, background=ui.SURFACE, highlightthickness=2,
                         highlightbackground=ui.BORDER, cursor="hand2", padx=4, pady=4)
            b.grid(row=0, column=i, padx=(0, 4))
            pic = tk.Label(b, image=ui.icon(key, 22, ui.MUTED), background=ui.SURFACE)
            pic.pack()
            cap = tk.Label(b, text=TYPE_SHORT[key], background=ui.SURFACE, foreground=ui.MUTED,
                           font=ui.font(8))
            cap.pack()
            b.pic, b.cap = pic, cap
            ui.bind_tree(b, "<Button-1>", lambda ev, k=key: self._set_type(k))
            Tooltip(b, text)
            self.type_buttons[key] = b

        r = 2

        def field(name, label):
            nonlocal r
            lab = ttk.Label(p, text=label, style="CardMuted.TLabel")
            lab.grid(row=r, column=0, sticky="w", pady=4, padx=(0, 10))
            holder = tk.Frame(p, background=ui.SURFACE)
            holder.grid(row=r, column=1, sticky="we", pady=4)
            self.rows[name] = (lab, holder, r)
            r += 1
            return holder

        h = field("name", T("Field name"))
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(h, textvariable=self.name_var)
        self.name_entry.pack(fill="x")
        for ev in ("<FocusOut>", "<Return>"):
            self.name_entry.bind(ev, lambda e: self._changed("name"))

        h = field("static", T("Fixed words"))
        self.static_var = tk.StringVar()
        self.static_entry = ttk.Entry(h, textvariable=self.static_var)
        self.static_entry.pack(fill="x")
        for ev in ("<FocusOut>", "<Return>"):
            self.static_entry.bind(ev, lambda e: self._changed("static"))

        h = field("font", T("Font"))
        self.font_var = tk.StringVar(value="bold")
        self.font_chips = Chips(h, [("bold", T("Bold"), None), ("regular", T("Regular"), None)],
                                self._font_chosen)
        self.font_chips.pack(anchor="w")

        # alignment: a 3 x 3 grid, the chosen spot green
        h = field("align", T("Align"))
        self.align_canvas = tk.Canvas(h, width=66, height=66, background=ui.SURFACE,
                                      highlightthickness=0, cursor="hand2")
        self.align_canvas.pack(side="left")
        self.align_canvas.bind("<Button-1>", self._align_clicked)
        self.align_text = ttk.Label(h, text="", style="CardMuted.TLabel")
        self.align_text.pack(side="left", padx=(10, 0))

        h = field("style", T("Background"))
        self.style_var = tk.StringVar()
        self.style_chips = Chips(h, STYLE_CHIPS, self._style_chosen)
        self.style_chips.pack(anchor="w")

        h = field("break", "")
        self.break_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(h, text=T("Break after first word"), variable=self.break_var,
                        style="Card.TCheckbutton",
                        command=lambda: self._changed("break")).pack(side="left")

        h = field("lines", T("Lines (at most)"))
        self.lines_var = tk.StringVar(value="2")
        ls = ttk.Spinbox(h, from_=1, to=6, width=4, textvariable=self.lines_var,
                         command=lambda: self._changed("lines"))
        ls.pack(side="left")
        ls.bind("<FocusOut>", lambda e: self._changed("lines"))

        # size: width and height, with a link that keeps the ratio
        h = field("size", T("Size"))
        self.w_var = tk.StringVar()
        self.h2_var = tk.StringVar()
        self.linked = tk.BooleanVar(value=False)
        ttk.Label(h, text=T("Width"), style="CardMuted.TLabel").grid(row=0, column=0, sticky="w")
        we = ttk.Entry(h, textvariable=self.w_var, width=8)
        we.grid(row=1, column=0, sticky="w")
        self.link_button = tk.Label(h, text="∞", background=ui.SURFACE, cursor="hand2",
                                    font=ui.font(15), foreground=ui.FAINT)
        self.link_button.grid(row=1, column=1, padx=8)
        self.link_button.bind("<Button-1>", lambda e: self._toggle_link())
        Tooltip(self.link_button, T("Keep the width and height in proportion"))
        ttk.Label(h, text=T("Height"), style="CardMuted.TLabel").grid(row=0, column=2, sticky="w")
        he = ttk.Entry(h, textvariable=self.h2_var, width=8)
        he.grid(row=1, column=2, sticky="w")
        ttk.Label(h, text=T("mm, or % of the parent"), style="CardMuted.TLabel").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))
        for ev in ("<Return>", "<FocusOut>"):
            we.bind(ev, lambda e: self._size_typed("w"))
            he.bind(ev, lambda e: self._size_typed("h"))

        # advanced: a real button that opens a real section
        self.adv_open = False
        self.adv_button = ttk.Button(p, text=T("Advanced settings") + "  ▸",
                                     style="CardGhost.TButton", command=self._toggle_adv)
        self.adv_button.grid(row=r, column=0, columnspan=2, sticky="w", pady=(8, 0))
        r += 1
        self.adv = tk.Frame(p, background=ui.SURFACE)
        self.adv_row = r
        self.cap_var = tk.StringVar()
        self.gpad_var = tk.StringVar()
        self.pad_vars = {s: tk.StringVar() for s in "trbl"}
        self.pad_linked = tk.BooleanVar(value=True)
        self._pad_source = "t"
        self._pad_cell = None

        # Padding: one box per side, laid out like the sides of the cell, with
        # a chain in the middle. Linked, typing in any box fills all four.
        ttk.Label(self.adv, text=T("Padding (mm)"), style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="nw", pady=(4, 2), padx=(0, 8))
        cross = tk.Frame(self.adv, background=ui.SURFACE)
        cross.grid(row=0, column=1, sticky="w", pady=2)
        tips = {"t": T("Top"), "r": T("Right"), "b": T("Bottom"), "l": T("Left")}
        spots = {"t": (0, 1), "l": (1, 0), "r": (1, 2), "b": (2, 1)}
        for side, (gr, gc) in spots.items():
            entry = ttk.Entry(cross, textvariable=self.pad_vars[side], width=6, justify="center")
            entry.grid(row=gr, column=gc, padx=2, pady=2)
            Tooltip(entry, tips[side])
            for ev in ("<Return>", "<FocusOut>"):
                entry.bind(ev, lambda e, s=side: self._pad_edited(s))
        self.pad_link_button = ttk.Button(cross, style="CardGhost.TButton",
                                          command=self._toggle_pad_link)
        self.pad_link_button.grid(row=1, column=1, padx=2, pady=2)
        self._paint_pad_link()

        for row, (text, var, handler) in enumerate((
                (T("Text no bigger than (pt)"), self.cap_var, lambda e: self._changed("cap")),
                (T("Default padding for the whole label"), self.gpad_var, lambda e: self._global_pad())), start=1):
            ttk.Label(self.adv, text=text, style="CardMuted.TLabel").grid(
                row=row, column=0, sticky="w", pady=2, padx=(0, 8))
            entry = ttk.Entry(self.adv, textvariable=var, width=8)
            entry.grid(row=row, column=1, sticky="w", pady=2)
            for ev in ("<Return>", "<FocusOut>"):
                entry.bind(ev, handler)

        prev = ui.Card(right, padding=14)
        prev.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        prev.rowconfigure(1, weight=1)
        prev.columnconfigure(0, weight=1)
        head = tk.Frame(prev, background=ui.SURFACE)
        head.grid(row=0, column=0, sticky="we", pady=(0, 6))
        tk.Label(head, image=ui.icon("eye", 18, ui.ACCENT), background=ui.SURFACE).pack(side="left")
        tk.Label(head, text="  " + T("As it will print"), background=ui.SURFACE,
                 font=ui.font(11, "semibold")).pack(side="left")
        # fits itself to the room it gets, centred, and never pushes the
        # panel out or gets cut off when the window is made smaller
        self.preview = ui.FitImage(prev, background=ui.SURFACE, margin=6, min_w=200, min_h=110)
        self.preview.grid(row=1, column=0, sticky="nsew")
        self._show_rows(set())

    # Which settings make sense for which kind of cell. Everything else is
    # hidden so the panel only ever asks about the thing selected.
    ROWS_FOR = {
        "empty": set(),
        "text": {"name", "font", "align", "style", "break", "size"},
        "multiline": {"name", "font", "align", "style", "lines", "size"},
        "static": {"static", "font", "align", "style", "size"},
        "image": {"name", "size"},
        "artwork": {"name", "size"},
        "barcode": {"name", "size"},
    }

    def _show_rows(self, names, selected=False):
        if selected:
            self.hint.grid_remove()
            self.props.grid()
        else:
            self.props.grid_remove()
            self.hint.grid()
        for name, (lab, holder, row) in self.rows.items():
            if name in names:
                lab.grid(row=row, column=0, sticky="w", pady=4)
                holder.grid(row=row, column=1, sticky="we", pady=4)
            else:
                lab.grid_remove()
                holder.grid_remove()
        if names:
            self.adv_button.grid()
            if self.adv_open:
                self.adv.grid(row=self.adv_row, column=0, columnspan=2, sticky="we", pady=(4, 0))
        else:
            self.adv_button.grid_remove()
            self.adv.grid_remove()

    def _paint_types(self, chosen):
        for key, b in self.type_buttons.items():
            on = key == chosen
            bg = ui.ACCENT_SOFT if on else ui.SURFACE
            b.configure(highlightbackground=ui.ACCENT if on else ui.BORDER, background=bg)
            b.pic.configure(image=ui.icon(key, 22, ui.ACCENT_DARK if on else ui.MUTED), background=bg)
            b.cap.configure(foreground=ui.ACCENT_DARK if on else ui.MUTED, background=bg)

    def _paint_align(self, halign, valign):
        c = self.align_canvas
        c.delete("all")
        cols = {"left": 0, "center": 1, "right": 2}
        rows = {"top": 0, "center": 1, "bottom": 2}
        c.create_rectangle(1, 1, 65, 65, outline=ui.BORDER_STRONG, fill=ui.SUNKEN)
        for r in range(3):
            for col in range(3):
                x, y = 6 + col * 20, 6 + r * 20
                chosen = cols.get(halign) == col and rows.get(valign) == r
                c.create_rectangle(x, y, x + 14, y + 14, fill=ui.ACCENT if chosen else ui.SURFACE,
                                   outline=ui.ACCENT if chosen else ui.BORDER_STRONG)
        self.align_text.configure(text="%s, %s" % (label_for(H_LABELS, halign), label_for(V_LABELS, valign)))

    def _align_clicked(self, event):
        self.flush_pending()
        cell = self.current_cell()
        if cell is None:
            return
        col = min(max((event.x - 6) // 20, 0), 2)
        row = min(max((event.y - 6) // 20, 0), 2)
        self.snapshot()
        cell["halign"] = ["left", "center", "right"][int(col)]
        cell["valign"] = ["top", "center", "bottom"][int(row)]
        self.refresh()

    def _set_type(self, key):
        self.flush_pending()
        cell = self.current_cell()
        if cell is None:
            return
        self.snapshot()
        cell["type"] = key
        self.refresh()
        if key in ("text", "multiline", "image", "artwork", "barcode") and not cell["name"]:
            self.name_entry.focus_set()         # the next thing it needs is a name
        elif key == "static":
            self.static_entry.focus_set()

    def _font_chosen(self, key):
        self.font_var.set(key)
        self._changed("font")

    def _style_chosen(self, key):
        self.style_var.set(label_for(STYLE_LABELS, key))
        self._changed("style")

    def _toggle_link(self):
        self.linked.set(not self.linked.get())
        self.link_button.configure(foreground=ui.ACCENT if self.linked.get() else ui.FAINT)

    def _paint_pad_link(self):
        on = self.pad_linked.get()
        image = ui.icon("link_on" if on else "link_off", 20, ui.ACCENT if on else ui.MUTED)
        self.pad_link_button.configure(image=image)
        self.pad_link_button.image = image
        try:
            self._pad_tip.text = (T("Linked - one value for all four sides") if on
                                  else T("Unlinked - each side on its own"))
        except AttributeError:
            self._pad_tip = Tooltip(self.pad_link_button, T("Linked - one value for all four sides")
                                    if on else T("Unlinked - each side on its own"))

    def _toggle_pad_link(self):
        self.pad_linked.set(not self.pad_linked.get())
        self._paint_pad_link()
        if self.pad_linked.get():
            self._pad_edited("t")                  # linking makes the top value the one for all

    def _pad_edited(self, side):
        self._pad_source = side
        self._changed("padding")

    def _toggle_adv(self):
        self.adv_open = not self.adv_open
        self.adv_button.configure(text=T("Advanced settings") + ("  ▾" if self.adv_open else "  ▸"))
        if self.adv_open:
            self.adv.grid(row=self.adv_row, column=0, columnspan=2, sticky="we", pady=(4, 0))
        else:
            self.adv.grid_remove()

    def _pen_toggled(self):
        self.say(T("Pen on: click a dotted line to draw it, click it again to rub it out.")
                 if self.pen_on.get() else "", "info")

    # -- status line under the canvas ----------------------------------------------
    def say(self, text, kind="error", actions=()):
        if self.status_widget is not None:
            self.status_widget.destroy()
            self.status_widget = None
            self.status_kind = None
        if text:
            self.status_widget = ui.Banner(self.status_holder, kind, text, actions=actions, wrap=620)
            self.status_widget.grid(row=0, column=0, sticky="we")
            self.status_kind = kind

    # -- undo ----------------------------------------------------------------------
    def snapshot(self):
        self.undo_stack.append(json.dumps(self.design["root"]))
        self.redo_stack.clear()
        del self.undo_stack[:-60]
        self.dirty = True

    def undo(self):
        self.flush_pending()
        if self.design and self.undo_stack:
            self.redo_stack.append(json.dumps(self.design["root"]))
            self.design["root"] = json.loads(self.undo_stack.pop())
            self.selected = []
            self.refresh()

    def redo(self):
        self.flush_pending()
        if self.design and self.redo_stack:
            self.undo_stack.append(json.dumps(self.design["root"]))
            self.design["root"] = json.loads(self.redo_stack.pop())
            self.selected = []
            self.refresh()

    def refresh(self):
        self.redraw()
        self.show_properties()
        self.check()
        self.schedule_preview()

    # -- files -----------------------------------------------------------------------
    def new_design(self, width=None, height=None):
        if self.design and self.dirty and not self._confirm_discard():
            return
        dialog = NewDialog(self, width, height)
        self.wait_window(dialog)
        if not dialog.result:
            return
        name, w, h, cols, rows = dialog.result
        self.design = em.new_design(w, h, name)
        if cols > 1:
            em.split_node(self.design, (), "h", cols)
            if rows > 1:
                for i in range(cols):
                    em.split_node(self.design, (i,), "v", rows)
        elif rows > 1:
            em.split_node(self.design, (), "v", rows)
        self.path = None
        self._loaded()
        # start with the first box picked, so the panel shows what to do next
        self.selected = [next(p for p, _, _ in em.cells(self.design))]
        self.dirty = True
        log.info("editor: new design %s (%g x %g)", name, w, h)

    def _loaded(self):
        self.selected = []
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.dirty = False
        self.design_name.set(self.design["name"])
        self.gpad_var.set(f"{self.design['padding']:g}")
        self.say("")
        self.work.tkraise()
        self.after_idle(self.refresh)

    def open_design(self, path):
        if self.design and self.dirty and not self._confirm_discard():
            return
        try:
            self.design = em.load_design(path)
        except ValueError as exc:
            messagebox.showwarning(T("Not editable here"), str(exc), parent=self._parent())
            return
        except Exception as exc:
            messagebox.showerror(T("Could not open"), str(exc), parent=self._parent())
            return
        self.path = path
        self._loaded()
        log.info("editor: opened %s", path)

    def close_design(self):
        self.flush_pending()
        if self.design and self.dirty and not self._confirm_discard():
            return
        self.design = None
        self.path = None
        self.selected = []
        self.dirty = False
        self.show_start()

    def save(self):
        self.flush_pending()
        if not self.design:
            return False
        self._design_name_changed()
        if self.path:
            return self._write(self.path)
        # A new design goes straight into the templates folder under its own
        # name - no file browser to get lost in.
        os.makedirs(TEMPLATE_DIR, exist_ok=True)
        self.design["id"] = self.design["id"] or em.slug(self.design["name"])
        path = os.path.join(TEMPLATE_DIR, self.design["id"] + ".json")
        if os.path.exists(path) and not messagebox.askyesno(
                T("Already exists"),
                T('A design called "{name}" is already saved.\n\nReplace it?').format(name=self.design["name"]),
                parent=self._parent()):
            return False
        return self._write(path)

    def save_as(self):
        self.flush_pending()
        if not self.design:
            return False
        self._design_name_changed()
        name = simpledialog.askstring(T("Save a copy"), T("Name for the copy:"),
                                      initialvalue=self.design["name"] + " 2", parent=self._parent())
        if not name or not name.strip():
            return False
        name = name.strip()
        slug = em.slug(name)
        path = os.path.join(TEMPLATE_DIR, slug + ".json")
        if os.path.exists(path) and not messagebox.askyesno(
                T("Already exists"),
                T('A design called "{name}" is already saved.\n\nReplace it?').format(name=name),
                parent=self._parent()):
            return False
        old = (self.design["name"], self.design["id"])
        self.design["name"], self.design["id"] = name, slug
        if not self._write(path):
            self.design["name"], self.design["id"] = old
            return False
        self.design_name.set(name)
        return True

    def _write(self, path):
        template, warnings = em.compile(self.design)
        faults = lg.check_template(template)
        if faults:
            messagebox.showerror(T("Could not save"), "\n".join(faults), parent=self._parent())
            return False
        if warnings and not messagebox.askyesno(
                T("Save anyway?"), "\n".join(warnings) + "\n\n" + T("Save it as it is?"),
                parent=self._parent()):
            return False
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(template, f, indent=2, ensure_ascii=False)
        except OSError as exc:
            messagebox.showerror(T("Could not save"), str(exc), parent=self._parent())
            return False
        self.path, self.dirty = path, False
        log.info("editor: saved %s", path)
        actions = []
        if self.app is not None:
            self.app.templates_changed()
            actions = [(T("Make stickers with it"), "arrow_right",
                        lambda tid=template["id"]: self.app.use_template(tid))]
        self.say(T("Saved. It is ready to use in the sticker maker."), "success", actions)
        return True

    def _confirm_discard(self):
        answer = messagebox.askyesnocancel(T("Unsaved changes"), T("Save this design first?"),
                                           parent=self._parent())
        if answer is None:
            return False
        return bool(self.save()) if answer else True

    def can_leave(self):
        self.flush_pending()
        """Called before the window closes."""
        if self.design and self.dirty:
            return self._confirm_discard()
        return True

    # -- canvas geometry ---------------------------------------------------------------
    def scale(self):
        if not self.design:
            return 1.0
        cw = max(self.canvas.winfo_width(), 100) - 60
        ch = max(self.canvas.winfo_height(), 100) - 60
        return min(cw / self.design["width"], ch / self.design["height"])

    def origin(self):
        s = self.scale()
        return ((max(self.canvas.winfo_width(), 100) - self.design["width"] * s) / 2,
                (max(self.canvas.winfo_height(), 100) - self.design["height"] * s) / 2)

    def to_px(self, x, y):
        s = self.scale()
        ox, oy = self.origin()
        return ox + x * s, oy + y * s

    def to_mm(self, px, py):
        s = self.scale()
        ox, oy = self.origin()
        return (px - ox) / s, (py - oy) / s

    def redraw(self):
        c = self.canvas
        c.delete("all")
        if not self.design:
            return
        ox, oy = self.origin()
        s = self.scale()
        x1, y1 = ox + self.design["width"] * s, oy + self.design["height"] * s
        c.create_rectangle(ox + 3, oy + 4, x1 + 3, y1 + 4, fill="#d9ded6", outline="")   # shadow
        c.create_rectangle(ox - 1, oy - 1, x1 + 1, y1 + 1, fill="white", outline="#8a948e")
        for path, cell, (x, y, w, h) in em.cells(self.design):
            cx0, cy0 = self.to_px(x, y)
            cx1, cy1 = self.to_px(x + w, y + h)
            fill = CELL_FILL.get(cell["type"], "white")
            if cell["style"] == "switch":
                fill = "#333333"
            elif cell["style"] == "colour":
                fill = "#ffe94d"
            c.create_rectangle(cx0, cy0, cx1, cy1, fill=fill, outline="#d5d9d3")
            text = cell["name"] or cell.get("text") or ""
            size = max(7, min(14, int((cx1 - cx0) / max(len(text), 1) * 1.5)))
            if text:
                c.create_text((cx0 + cx1) / 2, (cy0 + cy1) / 2, text=text,
                              fill="white" if cell["style"] == "switch" else "#333",
                              font=ui.font(size, "bold" if cell["font"] == "bold" else "normal"),
                              width=max(cx1 - cx0 - 6, 10))
            # the kind of box, as a small pictogram - or, for an empty box,
            # a faint plus in the middle saying "something can go here"
            if cell["type"] != "empty" and cx1 - cx0 > 26 and cy1 - cy0 > 26:
                colour = "#ffffff" if cell["style"] == "switch" else ui.MUTED
                c.create_image(cx0 + 5, cy0 + 5, image=ui.icon(cell["type"], 14, colour), anchor="nw")
            elif cell["type"] == "empty" and cx1 - cx0 > 30 and cy1 - cy0 > 30 and not text:
                c.create_image((cx0 + cx1) / 2, (cy0 + cy1) / 2, image=ui.icon("plus", 18, "#c9cec6"))
            if path in self.selected:
                c.create_rectangle(cx0 + 1, cy0 + 1, cx1 - 1, cy1 - 1, outline=ui.ACCENT, width=3)
        for sp, i, bx0, by0, bx1, by1, _ in em.boundaries(self.design):
            a, b = self.to_px(bx0, by0), self.to_px(bx1, by1)
            border = em.node_at(self.design, sp)["borders"][i]
            if border:
                c.create_line(*a, *b, fill=cmyk_hex(border.get("color", em.K)),
                              width=max(1, round(float(border["width"]) * 2.5)))
            else:
                c.create_line(*a, *b, fill="#a8b0aa", dash=(4, 3))
        self.size_label.configure(text=T("{w:g} x {h:g} mm").format(w=self.design["width"], h=self.design["height"]))

    def border_near(self, px, py):
        best = None
        for sp, i, x0, y0, x1, y1, d in em.boundaries(self.design):
            a, b = self.to_px(x0, y0), self.to_px(x1, y1)
            if d == "h":
                dist = abs(px - a[0])
                inside = min(a[1], b[1]) - 3 <= py <= max(a[1], b[1]) + 3
            else:
                dist = abs(py - a[1])
                inside = min(a[0], b[0]) - 3 <= px <= max(a[0], b[0]) + 3
            if inside and dist <= self.GRAB and (best is None or dist < best[0]):
                best = (dist, sp, i, d)
        return best

    def cell_at(self, px, py):
        mx, my = self.to_mm(px, py)
        for path, cell, (x, y, w, h) in em.cells(self.design):
            if x <= mx <= x + w and y <= my <= y + h:
                return path
        return None

    # -- mouse -------------------------------------------------------------------------
    def on_move(self, event):
        if not self.design:
            return
        hit = self.border_near(event.x, event.y)
        if not hit:
            self.canvas.configure(cursor="hand2" if self.cell_at(event.x, event.y) is not None else "")
        elif self.pen_on.get():
            self.canvas.configure(cursor="pencil")
        else:
            self.canvas.configure(cursor="sb_h_double_arrow" if hit[3] == "h" else "sb_v_double_arrow")

    def on_press(self, event):
        self.flush_pending()
        if not self.design:
            return
        self.canvas.focus_set()
        hit = self.border_near(event.x, event.y)
        if hit and self.pen_on.get():
            self.snapshot()
            _, sp, i, _ = hit
            spec = {"width": em.PEN_WIDTHS[self.pen_width.get()], "color": self.pen_color}
            current = em.node_at(self.design, sp)["borders"][i]
            em.set_border(self.design, sp, i, None if current == spec else spec)   # same pen again rubs out
            self.refresh()
            return
        if hit:
            self.snapshot()
            self.dragging = (hit[1], hit[2])
            return
        path = self.cell_at(event.x, event.y)
        if path is None:
            self.selected = []
            self.redraw()
            self.show_properties()
            return
        if event.state & 0x0001 or event.state & 0x0004:
            self.selected = ([p for p in self.selected if p != path] if path in self.selected
                             else self.selected + [path])
        else:
            self.selected = [path]
        self.redraw()
        self.show_properties()

    def on_drag(self, event):
        if not self.dragging:
            return
        sp, i = self.dragging
        node = em.node_at(self.design, sp)
        for p, n, (x, y, w, h) in em.layout(self.design):
            if p == sp:
                mx, my = self.to_mm(event.x, event.y)
                share = ((mx - x) / w) if node["dir"] == "h" else ((my - y) / h)
                em.move_boundary(self.design, sp, i, share)
                break
        self.redraw()

    def on_release(self, event):
        if self.dragging:
            self.dragging = None
            self.show_properties()
            self.check()
            self.schedule_preview()

    def pick_pen_color(self):
        chosen = colorchooser.askcolor(cmyk_hex(self.pen_color), parent=self._parent(),
                                       title=T("Line colour"))
        if chosen and chosen[1]:
            self.pen_color = hex_cmyk(chosen[1])
            self.pen_swatch.configure(background=chosen[1])

    # -- editing -----------------------------------------------------------------------
    def split_selected(self, direction, count):
        self.flush_pending()
        if not self.design:
            return
        if not self.selected:
            if len(list(em.cells(self.design))) == 1:
                self.selected = [()]                    # one box: that is the one
            else:
                self.say(T("Click a cell first."))
                return
        self.snapshot()
        for path in sorted(self.selected, key=len, reverse=True):
            em.split_node(self.design, path, direction, count)
        self.selected = [p + (0,) for p in self.selected]
        self.refresh()

    def delete_selected(self):
        self.flush_pending()
        if not self.design or not self.selected:
            return
        self.snapshot()
        em.delete_nodes(self.design, self.selected)
        self.selected = []
        self.refresh()

    def duplicate_selected(self):
        self.flush_pending()
        if not self.design or not self.selected:
            return
        self.snapshot()
        em.duplicate_nodes(self.design, self.selected)
        self.refresh()

    def merge_selected(self):
        self.flush_pending()
        """Neighbours in the same cut become one cell."""
        if not self.design:
            return
        if len(self.selected) < 2:
            self.say(T("Select two or more cells next to each other first."))
            return
        before = json.dumps(self.design["root"])
        path, why = em.merge_rects(self.design, self.selected)
        if why:
            reasons = {
                "not a rectangle": T("Those cells do not make a rectangle together, so they cannot be joined."),
                "cannot rebuild": T("That shape cannot be joined. Try joining fewer cells at a time."),
            }
            self.say(reasons.get(why, why))
            return
        self.undo_stack.append(before)
        self.redo_stack.clear()
        self.dirty = True
        self.selected = [path]
        self.refresh()

    def current_cell(self):
        if not self.design or len(self.selected) != 1:
            return None
        node = em.node_at(self.design, self.selected[0])
        return node if node["kind"] == "cell" else None

    def show_properties(self):
        self._syncing = True
        try:
            self._show_properties()
        finally:
            self._syncing = False

    def _show_properties(self):
        cell = self.current_cell()
        if cell is None:
            self._paint_types(None)
            self._show_rows(set(), selected=False)
            self._sync(self.w_var, "")
            self._sync(self.h2_var, "")
            return
        self._paint_types(cell["type"])
        self._show_rows(self.ROWS_FOR.get(cell["type"], set()), selected=True)
        self._sync(self.name_var, cell["name"])
        self._sync(self.static_var, cell.get("text", ""))
        self.font_var.set(cell["font"])
        self.font_chips.select(cell["font"])
        self._paint_align(cell["halign"], cell["valign"])
        self.style_var.set(label_for(STYLE_LABELS, cell["style"]))
        self.style_chips.select(cell["style"])
        self.break_var.set(bool(cell.get("first_word_break")))
        self._sync(self.lines_var, str(cell.get("lines", 2)))
        own = cell.get("padding")
        if own is None:
            texts = [""] * 4
        elif isinstance(own, (int, float)):
            texts = [f"{own:g}"] * 4
        else:
            texts = ["" if v is None else f"{v:g}" for v in own]
        for side, text in zip("trbl", texts):
            self._sync(self.pad_vars[side], text)
        if self._pad_cell != list(self.selected) or self._typing_in != self.selected:
            self.pad_linked.set(len(set(texts)) == 1)   # a fresh selection decides; typing never flips it
        self._pad_cell = list(self.selected)
        self._paint_pad_link()
        self._sync(self.cap_var, "" if cell.get("size_cap") is None else f"{cell['size_cap']:g}")
        for p, n, (x, y, w, h) in em.layout(self.design):
            if p == self.selected[0]:
                self._sync(self.w_var, f"{w:.2f}")
                self._sync(self.h2_var, f"{h:.2f}")

    def _changed(self, what):
        cell = self.current_cell()
        if cell is None:
            return
        before = json.dumps(cell, sort_keys=True)
        new = dict(cell)
        if what == "name":
            new["name"] = self.name_var.get().strip()
        elif what == "static":
            new["text"] = self.static_var.get()
        elif what == "font":
            new["font"] = self.font_var.get()
        elif what == "style":
            new["style"] = key_for(STYLE_LABELS, self.style_var.get())
        elif what == "break":
            new["first_word_break"] = self.break_var.get()
        elif what == "lines":
            try:
                new["lines"] = max(1, int(self.lines_var.get()))
            except ValueError:
                pass
        elif what == "padding":
            def read(var):
                raw = var.get().strip().replace(",", ".")
                return float(raw) if raw else None
            try:
                if self.pad_linked.get():
                    value = read(self.pad_vars[self._pad_source])
                    new["padding"] = value
                    self._syncing = True
                    try:
                        for var in self.pad_vars.values():
                            var.set("" if value is None else f"{value:g}")
                    finally:
                        self._syncing = False
                else:
                    sides = [read(self.pad_vars[s]) for s in "trbl"]
                    if all(v is None for v in sides):
                        new["padding"] = None
                    elif None not in sides and len(set(sides)) == 1:
                        new["padding"] = sides[0]
                    else:
                        new["padding"] = sides
            except ValueError:
                return
        elif what == "cap":
            raw = self.cap_var.get().strip().replace(",", ".")
            try:
                new["size_cap"] = float(raw) if raw else None
            except ValueError:
                return
        if json.dumps(new, sort_keys=True) == before:
            return                              # leaving a box untouched is not an edit
        self.snapshot()
        cell.update(new)
        self.refresh()

    def _size_typed(self, which):
        if not self.design or len(self.selected) != 1:
            return
        raw = (self.w_var.get() if which == "w" else self.h2_var.get()).strip().replace(",", ".")
        if not raw:
            return
        percent = raw.endswith("%")
        try:
            value = float(raw.rstrip("%").strip())
        except ValueError:
            return
        path = self.selected[0]
        x, y, w, h = next(r for p, n, r in em.layout(self.design) if p == path)
        current = w if which == "w" else h
        if abs((value if not percent else current) - current) < 0.005 and not percent:
            return                                   # nothing changed
        self.snapshot()
        self._apply_size(path, which, value, percent)
        if self.linked.get() and current > 0:
            # keep the proportion: the other side follows by the same factor
            new_w, new_h = next((r[2], r[3]) for p, n, r in em.layout(self.design) if p == path)
            factor = (new_w / w) if which == "w" else (new_h / h)
            other = ("h" if which == "w" else "w")
            self._apply_size(path, other, (h if which == "w" else w) * factor, False)
        self.refresh()

    def _apply_size(self, path, which, value, percent):
        """Width belongs to a side-by-side cut, height to a stack; if the
        cell's own cut runs the other way, the size lives one level up."""
        target = path
        while target:
            parent, _ = em.parent_of(self.design, target)
            if (parent["dir"] == "h") == (which == "w"):
                break
            target = target[:-1]
        if not target:
            self.say(T("That size is the whole label's, set in New."))
            return
        if percent:
            em.set_share(self.design, target, value / 100.0)
        else:
            em.set_size_mm(self.design, target, value)

    def _global_pad(self):
        if not self.design:
            return
        raw = self.gpad_var.get().strip().replace(",", ".")
        try:
            value = float(raw)
        except ValueError:
            return
        if value == self.design["padding"]:
            return
        self.snapshot()
        self.design["padding"] = value
        self.refresh()

    def _design_name_changed(self):
        if self.design:
            name = self.design_name.get().strip()
            if name and name != self.design["name"]:
                self.design["name"] = name
                self.dirty = True

    # -- checks and preview -------------------------------------------------------------
    status_kind = None

    def check(self):
        if not self.design:
            return
        _, warnings = em.compile(self.design)
        unnamed = [label_for(TYPE_LABELS, c["type"]) for _, c, _ in em.cells(self.design)
                   if c["type"] in ("text", "multiline", "image", "artwork", "barcode") and not c["name"]]
        if unnamed:
            warnings.append(T("{n} cell(s) still need a field name.").format(n=len(unnamed)))
        if warnings:
            self.say("\n".join(warnings[:4]), "warning")
        elif self.status_kind == "success" and not self.dirty:
            pass                                    # keep the "saved" message on screen
        elif self.status_kind != "info":
            self.say("")

    def schedule_preview(self):
        if not self.design:
            return
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(350, self.render_preview)

    def render_preview(self):
        self._preview_job = None
        if not self.design:
            return
        try:
            import pypdfium2 as pdfium
            from PIL import ImageTk
        except ImportError:
            self.preview.set_text(T("Preview needs pypdfium2."))
            return
        try:
            template, _ = em.compile(self.design)
            if lg.check_template(template):
                return
            row = {"window_block_color": em.YELLOW}
            for key, label, kind in lg.template_fields(template):
                k = kind[0] if isinstance(kind, tuple) else kind
                row[key] = (kind[1][0] if k == "choice" else
                            os.path.join(ASSET_DIR, "placeholder.png") if k == "image" else
                            os.path.join(ASSET_DIR, "barcode_sample.svg") if k == "artwork" else label)
            sheet = {"page_width": self.design["width"], "page_height": self.design["height"],
                     "label_width": self.design["width"], "label_height": self.design["height"],
                     "columns": 1, "rows": 1, "margin_top": 0, "margin_left": 0, "gap_x": 0, "gap_y": 0}
            os.makedirs(OUT_DIR, exist_ok=True)
            tmp = os.path.join(OUT_DIR, "_editor_preview.pdf")
            lg.SheetRenderer(sheet, template, ASSET_DIR).render([row], tmp)
            doc = pdfium.PdfDocument(tmp)
            image = doc[0].render(scale=2.4).to_pil()
            doc.close()
            self.preview.set_image(image)
        except Exception as exc:
            log.exception("editor preview failed")
            self.preview.set_text(T("Preview failed:") + f"\n{exc}")


def Editor():
    """The editor used to be a window of its own. It is now a screen of the
    main app; this opens the app on that screen."""
    import app
    return app.App(start="templates")


if __name__ == "__main__":
    import app
    app.main(["--editor"])
