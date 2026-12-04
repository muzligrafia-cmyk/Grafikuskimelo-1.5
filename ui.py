"""
ui.py  --  the look of the app: colours, type, pictograms and a few widgets.

Everything visual that both halves share lives here, so the sticker maker
and the template editor look like one program. Nothing in this file knows
about stickers or templates.

Pictograms are drawn with Pillow at four times their size and scaled down,
so they come out smooth at any size and in any colour, with no image files
to ship or lose.
"""

import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

# ---------------------------------------------------------------------------
# palette - taken from the brand's two greens
# ---------------------------------------------------------------------------

BG = "#f4f6f3"            # window background
SURFACE = "#ffffff"       # cards and panels
SUNKEN = "#eef1ec"        # wells: canvases, empty areas
BORDER = "#dfe4dc"
BORDER_STRONG = "#c5ccc1"
TEXT = "#1c2420"
MUTED = "#69736d"
FAINT = "#9aa39d"
ACCENT = "#11823b"        # between the brand's #8cc63f and #006837
ACCENT_DARK = "#006837"
ACCENT_LIGHT = "#8cc63f"
ACCENT_SOFT = "#e6f3dc"
ACCENT_HOVER = "#0d6e31"
DANGER = "#c62828"
DANGER_SOFT = "#fdecea"
WARN = "#a15c00"
WARN_SOFT = "#fff4e0"
INFO_SOFT = "#e8f1fb"

FAMILY = "TkDefaultFont"
FAMILY_BOLD = None


def _pick_family(root):
    global FAMILY, FAMILY_BOLD
    available = set(tkfont.families(root))
    for name in ("Segoe UI Variable Text", "Segoe UI", "SF Pro Text",
                 "Helvetica Neue", "Inter", "Cantarell", "DejaVu Sans"):
        if name in available:
            FAMILY = name
            break
    for name in ("Segoe UI Semibold", "Segoe UI Variable Display Semib"):
        if name in available:
            FAMILY_BOLD = name
            break


def font(size=10, weight="normal"):
    if weight == "semibold":
        if FAMILY_BOLD:
            return (FAMILY_BOLD, size)
        weight = "bold"
    return (FAMILY, size, weight)


# ---------------------------------------------------------------------------
# theme
# ---------------------------------------------------------------------------

def apply_theme(root):
    """Restyle every ttk widget in the app, old dialogs included."""
    _pick_family(root)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    base = font(10)
    # No "*Font" in the option database: it would override every ttk style's
    # font, headings included. The named Tk fonts below cover plain widgets.
    root.option_add("*Toplevel.background", BG)
    root.option_add("*Frame.background", BG)
    root.option_add("*Label.background", BG)
    root.option_add("*Canvas.background", BG)
    root.option_add("*TCombobox*Listbox.font", base)
    root.option_add("*TCombobox*Listbox.background", SURFACE)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_SOFT)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)
    root.configure(background=BG)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(name).configure(family=FAMILY, size=10)
        except tk.TclError:
            pass

    style.configure(".", background=BG, foreground=TEXT, font=base,
                    bordercolor=BORDER, lightcolor=BG, darkcolor=BG,
                    troughcolor=SUNKEN, focuscolor=ACCENT, selectbackground=ACCENT_SOFT,
                    selectforeground=TEXT, insertcolor=TEXT)
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("Sunken.TFrame", background=SUNKEN)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Card.TLabel", background=SURFACE)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure("Title.TLabel", font=font(20, "semibold"))
    style.configure("H2.TLabel", font=font(14, "semibold"))
    style.configure("CardH2.TLabel", font=font(13, "semibold"), background=SURFACE)
    style.configure("CardH3.TLabel", font=font(11, "semibold"), background=SURFACE)

    # labelled frames, used by the older dialogs: a quiet card
    style.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid",
                    borderwidth=1, lightcolor=BORDER, darkcolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED,
                    font=font(10, "semibold"))

    # buttons: a light neutral one, a green one for the main action, a flat one
    style.configure("TButton", background=SURFACE, foreground=TEXT, bordercolor=BORDER_STRONG,
                    lightcolor=SURFACE, darkcolor=SURFACE, focusthickness=0,
                    padding=(12, 6), relief="flat", borderwidth=1)
    style.map("TButton",
              background=[("disabled", BG), ("pressed", SUNKEN), ("active", "#f1f5ee")],
              foreground=[("disabled", FAINT)],
              bordercolor=[("active", ACCENT), ("focus", ACCENT)],
              lightcolor=[("active", "#f1f5ee")], darkcolor=[("active", "#f1f5ee")])
    style.configure("Accent.TButton", background=ACCENT, foreground="white",
                    bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                    font=font(10, "semibold"), padding=(16, 8))
    style.map("Accent.TButton",
              background=[("disabled", "#b9cdb9"), ("pressed", ACCENT_DARK), ("active", ACCENT_HOVER)],
              foreground=[("disabled", "#f4f6f3")],
              bordercolor=[("disabled", "#b9cdb9"), ("active", ACCENT_HOVER)],
              lightcolor=[("active", ACCENT_HOVER)], darkcolor=[("active", ACCENT_HOVER)])
    style.configure("Big.Accent.TButton", font=font(12, "semibold"), padding=(20, 12))
    style.configure("Ghost.TButton", background=BG, bordercolor=BG, lightcolor=BG,
                    darkcolor=BG, padding=(10, 6))
    style.map("Ghost.TButton", background=[("active", SUNKEN), ("pressed", BORDER)],
              bordercolor=[("active", SUNKEN)], lightcolor=[("active", SUNKEN)],
              darkcolor=[("active", SUNKEN)], foreground=[("disabled", FAINT)])
    style.configure("CardGhost.TButton", background=SURFACE, bordercolor=SURFACE,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=(8, 6))
    style.map("CardGhost.TButton", background=[("active", SUNKEN), ("pressed", BORDER)],
              bordercolor=[("active", SUNKEN)], lightcolor=[("active", SUNKEN)],
              darkcolor=[("active", SUNKEN)], foreground=[("disabled", FAINT)])
    style.configure("Danger.TButton", foreground=DANGER)
    style.configure("Toolbutton", background=SURFACE, padding=(6, 4), relief="flat",
                    bordercolor=SURFACE)
    style.map("Toolbutton", background=[("selected", ACCENT_SOFT), ("active", SUNKEN)],
              bordercolor=[("selected", ACCENT)])

    # inputs
    style.configure("TEntry", fieldbackground=SURFACE, bordercolor=BORDER_STRONG,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=(8, 5), insertcolor=TEXT)
    style.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              fieldbackground=[("disabled", BG), ("readonly", BG)])
    style.configure("TSpinbox", fieldbackground=SURFACE, bordercolor=BORDER_STRONG,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=(6, 4), arrowsize=12,
                    background=SURFACE)
    style.map("TSpinbox", bordercolor=[("focus", ACCENT)])
    style.configure("TCombobox", fieldbackground=SURFACE, background=SURFACE,
                    bordercolor=BORDER_STRONG, lightcolor=SURFACE, darkcolor=SURFACE,
                    padding=(8, 5), arrowsize=13, arrowcolor=MUTED)
    style.map("TCombobox", fieldbackground=[("readonly", SURFACE), ("disabled", BG)],
              bordercolor=[("focus", ACCENT), ("active", ACCENT)],
              selectbackground=[("readonly", SURFACE)], selectforeground=[("readonly", TEXT)])
    for kind in ("TCheckbutton", "TRadiobutton"):
        style.configure(kind, background=BG, indicatorbackground=SURFACE,
                        indicatorforeground=ACCENT, upperbordercolor=BORDER_STRONG,
                        lowerbordercolor=BORDER_STRONG, padding=(2, 3))
        style.map(kind, background=[("active", BG)],
                  indicatorbackground=[("selected", ACCENT), ("active", ACCENT_SOFT)],
                  indicatorforeground=[("selected", "white")])
        style.configure("Card." + kind, background=SURFACE)
        style.map("Card." + kind, background=[("active", SURFACE)])

    # the sticker list
    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE,
                    foreground=TEXT, bordercolor=BORDER, lightcolor=SURFACE,
                    darkcolor=SURFACE, rowheight=32, font=base, borderwidth=0)
    style.map("Treeview", background=[("selected", ACCENT_SOFT)],
              foreground=[("selected", TEXT)])
    style.configure("Treeview.Heading", background=SURFACE, foreground=MUTED,
                    font=font(9, "semibold"), relief="flat", borderwidth=0,
                    bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE, padding=(8, 8))
    style.map("Treeview.Heading", background=[("active", SUNKEN)])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    style.configure("TScrollbar", background=BORDER, troughcolor=BG, bordercolor=BG,
                    lightcolor=BORDER, darkcolor=BORDER, arrowcolor=MUTED, gripcount=0,
                    arrowsize=11)
    style.map("TScrollbar", background=[("active", BORDER_STRONG)])
    style.configure("TSeparator", background=BORDER)
    style.configure("TNotebook", background=BG, bordercolor=BORDER)
    style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=SUNKEN,
                    bordercolor=SUNKEN, lightcolor=ACCENT, darkcolor=ACCENT)
    return style


# ---------------------------------------------------------------------------
# pictograms
# ---------------------------------------------------------------------------

SS = 4                     # supersampling factor
_cache = {}


class _Pen:
    """Draws on a 24 x 24 grid, scaled to the requested size."""

    def __init__(self, draw, size, colour, weight=1.8):
        self.d = draw
        self.k = size * SS / 24.0
        self.c = colour
        self.w = max(1, round(weight * self.k))

    def p(self, x, y):
        return (x * self.k, y * self.k)

    def line(self, *pts, w=None, colour=None):
        width = self.w if w is None else max(1, round(w * self.k))
        c = colour or self.c
        xy = [self.p(*pt) for pt in pts]
        self.d.line(xy, fill=c, width=width, joint="curve")
        r = width / 2.0
        for x, y in xy:                         # round caps
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=c)

    def rect(self, x0, y0, x1, y1, r=2, fill=None, w=None, colour=None, outline=True):
        width = self.w if w is None else max(1, round(w * self.k))
        self.d.rounded_rectangle([self.p(x0, y0), self.p(x1, y1)], radius=r * self.k,
                                 fill=fill, outline=(colour or self.c) if outline else None,
                                 width=width if outline else 0)

    def circle(self, cx, cy, r, fill=None, outline=True, w=None):
        width = self.w if w is None else max(1, round(w * self.k))
        self.d.ellipse([self.p(cx - r, cy - r), self.p(cx + r, cy + r)], fill=fill,
                       outline=self.c if outline else None, width=width if outline else 0)

    def poly(self, pts, fill=None, outline=False):
        self.d.polygon([self.p(*pt) for pt in pts], fill=fill or self.c,
                       outline=self.c if outline else None)

    def arc(self, x0, y0, x1, y1, start, end, w=None):
        width = self.w if w is None else max(1, round(w * self.k))
        self.d.arc([self.p(x0, y0), self.p(x1, y1)], start, end, fill=self.c, width=width)


def _soft(colour, amount=0.2):
    """The colour washed out towards white, as a solid tint."""
    colour = colour.lstrip("#")
    r, g, b = (int(colour[i:i + 2], 16) for i in (0, 2, 4))
    mix = lambda v: round(255 - (255 - v) * amount)
    return (mix(r), mix(g), mix(b), 255)


def _outline_icon(name, size, colour):
    """The chain pictograms: Mate's own outlines (see linkicons.py), even-odd."""
    import linkicons
    from PIL import ImageChops, ImageColor
    shapes = linkicons.LINKED if name == "link_on" else linkicons.UNLINKED
    side = size * SS
    mask = Image.new("1", (side, side), 0)
    for flat in shapes:
        one = Image.new("1", (side, side), 0)
        ImageDraw.Draw(one).polygon([(flat[i] * side, flat[i + 1] * side)
                                     for i in range(0, len(flat), 2)], fill=1)
        mask = ImageChops.logical_xor(mask, one)
    big = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    big.paste(Image.new("RGBA", (side, side), ImageColor.getrgb(colour) + (255,)),
              (0, 0), mask.convert("L"))
    return big.resize((size, size), Image.LANCZOS)


def _draw(name, p, colour):
    soft = _soft(colour)
    if name == "gear":
        import math
        p.circle(12, 12, 3.4)
        p.circle(12, 12, 7.0)
        for i in range(8):
            a = i * math.pi / 4
            p.line((12 + 7.0 * math.cos(a), 12 + 7.0 * math.sin(a)),
                   (12 + 10.2 * math.cos(a), 12 + 10.2 * math.sin(a)), w=3.2)
        return
    if name == "home":
        p.line((3, 11), (12, 3.5), (21, 11))
        p.line((5.5, 9.5), (5.5, 20.5), (18.5, 20.5), (18.5, 9.5))
        p.line((10, 20.5), (10, 14.5), (14, 14.5), (14, 20.5))
    elif name == "sheet":                       # a paper layout
        p.rect(4.5, 2, 19.5, 22, r=1.5, fill=SURFACE)
        for row in range(3):
            for col in range(2):
                x = 7 + col * 5.5
                y = 4.8 + row * 5.6
                p.rect(x, y, x + 4.5, y + 4.4, r=1, fill=soft, w=1.2)
    elif name == "design":                      # a label cut into parts
        p.rect(2.5, 4.5, 21.5, 19.5, r=2, fill=soft)
        p.line((10.5, 4.5), (10.5, 19.5), w=1.5)
        p.line((10.5, 12), (21.5, 12), w=1.5)
        p.line((5, 9), (8, 9), w=1.5)
        p.line((13.5, 8.3), (18.5, 8.3), w=1.5)
        p.line((13.5, 15.7), (16.5, 15.7), w=1.5)
    elif name == "stickers":
        p.rect(6.5, 2.5, 21.5, 17.5, r=2.5, fill=soft)
        p.rect(2.5, 6.5, 17.5, 21.5, r=2.5, fill=SURFACE)
        p.line((6, 12), (14, 12), w=1.5)
        p.line((6, 16), (11.5, 16), w=1.5)
    elif name == "pdf":
        p.line((14, 2.5), (5.5, 2.5), (5.5, 21.5), (18.5, 21.5), (18.5, 7), (14, 2.5))
        p.line((14, 2.5), (14, 7), (18.5, 7))
        p.line((12, 10), (12, 17.5))
        p.line((8.8, 14.5), (12, 17.7), (15.2, 14.5))
    elif name == "printer":
        p.line((7, 9), (7, 3), (17, 3), (17, 9))
        p.rect(3, 9, 21, 17, r=2)
        p.rect(7, 14, 17, 21, r=0.6, fill=SURFACE)
        p.circle(17.5, 12, 0.6, fill=colour, outline=False)
    elif name == "spreadsheet":
        p.rect(3, 3.5, 21, 8.5, r=2, fill=soft, outline=False)
        p.rect(3, 3.5, 21, 20.5, r=2)
        p.line((3, 8.5), (21, 8.5), w=1.3)
        p.line((3, 14.5), (21, 14.5), w=1.3)
        p.line((9, 3.5), (9, 20.5), w=1.3)
    elif name == "import":
        p.rect(3, 9, 15, 21, r=2)
        p.line((7, 13), (11, 13), w=1.3)
        p.line((7, 16.5), (11, 16.5), w=1.3)
        p.line((13, 11), (21, 3))
        p.line((15, 3), (21, 3), (21, 9))
    elif name == "type":
        p.line((3, 6), (13, 6))
        p.line((3, 11), (11, 11))
        p.line((3, 16), (8, 16))
        p.line((12, 20.5), (12.5, 17), (19.5, 10), (22, 12.5), (15, 19.5), (12, 20.5))
    elif name == "plus":
        p.line((12, 4.5), (12, 19.5))
        p.line((4.5, 12), (19.5, 12))
    elif name == "plus_circle":
        p.circle(12, 12, 9.5, fill=soft)
        p.line((12, 7.5), (12, 16.5))
        p.line((7.5, 12), (16.5, 12))
    elif name == "edit":
        p.line((4, 20), (4.8, 15.5), (15.5, 4.8), (19.2, 8.5), (8.5, 19.2), (4, 20))
        p.line((13, 7.3), (16.7, 11))
    elif name == "copy":
        p.rect(8.5, 8.5, 20.5, 20.5, r=2.2)
        p.line((15.5, 8.5), (15.5, 5.5), (15.5, 3.5))
        p.line((15.5, 3.5), (5.5, 3.5))
        p.line((3.5, 5.5), (3.5, 15.5))
        p.arc(3.5, 3.5, 7.5, 7.5, 180, 270)
        p.line((3.5, 15.5), (5.5, 15.5))
    elif name == "trash":
        p.line((4, 6.5), (20, 6.5))
        p.line((9.5, 6.5), (9.5, 3.5), (14.5, 3.5), (14.5, 6.5))
        p.line((6, 6.5), (7.2, 20.5), (16.8, 20.5), (18, 6.5))
        p.line((10.2, 10.5), (10.2, 16.5), w=1.4)
        p.line((13.8, 10.5), (13.8, 16.5), w=1.4)
    elif name == "up":
        p.line((5.5, 15), (12, 8.5), (18.5, 15))
    elif name == "down":
        p.line((5.5, 9), (12, 15.5), (18.5, 9))
    elif name == "left":
        p.line((15, 5.5), (8.5, 12), (15, 18.5))
    elif name == "right":
        p.line((9, 5.5), (15.5, 12), (9, 18.5))
    elif name == "arrow_right":
        p.line((4, 12), (20, 12))
        p.line((14, 6), (20, 12), (14, 18))
    elif name == "arrow_left":
        p.line((20, 12), (4, 12))
        p.line((10, 6), (4, 12), (10, 18))
    elif name == "check":
        p.line((4.5, 12.5), (9.5, 17.5), (19.5, 6.5), w=2.4)
    elif name == "check_circle":
        p.circle(12, 12, 10, fill=colour, outline=False)
        p.line((7.2, 12.3), (10.6, 15.6), (16.8, 8.8), w=2.2, colour="#ffffff")
    elif name == "close":
        p.line((6, 6), (18, 18))
        p.line((18, 6), (6, 18))
    elif name == "folder":
        p.line((3, 19), (3, 5), (9, 5), (11, 7.5), (19, 7.5), (19, 10))
        p.line((3, 19), (6, 11), (21.5, 11), (18.5, 19), (3, 19))
    elif name == "save":
        p.line((12, 3), (12, 14.5))
        p.line((7.5, 10), (12, 14.5), (16.5, 10))
        p.line((4, 15), (4, 20.5), (20, 20.5), (20, 15))
    elif name == "package":
        p.line((12, 2.5), (21, 7), (21, 17), (12, 21.5), (3, 17), (3, 7), (12, 2.5))
        p.line((3, 7), (12, 11.5), (21, 7))
        p.line((12, 11.5), (12, 21.5))
        p.line((7.5, 4.8), (16.5, 9.3), w=1.3)
    elif name == "barcode":
        x = 3.0
        for wbar in (1.6, 0.8, 0.8, 2.2, 0.8, 1.6, 0.8, 2.2, 0.8, 1.6):
            p.d.rectangle([p.p(x, 4.5), p.p(x + wbar, 19.5)], fill=colour)
            x += wbar + 1.0
    elif name == "image":
        p.rect(3, 4.5, 21, 19.5, r=2)
        p.line((5.5, 17), (10, 11.5), (13.5, 15), (15.5, 13), (18.5, 17))
        p.circle(16, 8.5, 1.4, fill=colour, outline=False)
    elif name == "artwork":
        p.rect(3, 3, 21, 21, r=2)
        p.line((5.5, 12), (9, 7.5), (11.5, 10), (13, 8.5), (15, 11))
        x = 5.5
        for wbar in (1.2, 0.6, 1.6, 0.6, 1.2, 0.6, 1.6, 0.6, 1.2):
            p.d.rectangle([p.p(x, 14.5), p.p(x + wbar, 18.5)], fill=colour)
            x += wbar + 0.8
    elif name == "text":
        p.line((5, 6), (19, 6))
        p.line((12, 6), (12, 19))
    elif name == "multiline":
        for y in (6, 10, 14):
            p.line((4, y), (20, y))
        p.line((4, 18), (13, 18))
    elif name == "static":                       # fixed words: text with a pin
        p.line((3.5, 7), (13.5, 7))
        p.line((8.5, 7), (8.5, 18))
        p.rect(14, 12, 21, 19, r=1, fill=soft, w=1.4)
        p.arc(15.3, 8.2, 19.7, 13.8, 180, 360, w=1.4)
    elif name == "empty":
        for (a, b) in (((4, 4), (8, 4)), ((11, 4), (13, 4)), ((16, 4), (20, 4)),
                       ((4, 20), (8, 20)), ((11, 20), (13, 20)), ((16, 20), (20, 20)),
                       ((4, 4), (4, 8)), ((4, 11), (4, 13)), ((4, 16), (4, 20)),
                       ((20, 4), (20, 8)), ((20, 11), (20, 13)), ((20, 16), (20, 20))):
            p.line(a, b, w=1.5)
    elif name in ("split_h2", "split_h3", "split_v2", "split_v3"):
        p.rect(3, 4, 21, 20, r=1.5)
        n = int(name[-1])
        for i in range(1, n):
            if name[6] == "h":
                x = 3 + 18 * i / n
                p.line((x, 4), (x, 20), w=1.4)
            else:
                y = 4 + 16 * i / n
                p.line((3, y), (21, y), w=1.4)
    elif name == "merge":
        p.rect(3, 6, 21, 18, r=1.5)
        p.line((8, 12), (11, 12), w=1.4)
        p.line((9.5, 10), (11.5, 12), (9.5, 14), w=1.4)
        p.line((16, 12), (13, 12), w=1.4)
        p.line((14.5, 10), (12.5, 12), (14.5, 14), w=1.4)
    elif name == "undo":
        p.line((8, 5), (4, 9), (8, 13))
        p.line((4, 9), (14, 9))
        p.arc(8, 9, 20, 19, 270, 90)
        p.line((14, 19), (8, 19))
    elif name == "redo":
        p.line((16, 5), (20, 9), (16, 13))
        p.line((20, 9), (10, 9))
        p.arc(4, 9, 16, 19, 90, 270)
        p.line((10, 19), (16, 19))
    elif name == "pen":
        p.line((4, 20), (4.8, 15.5), (15.5, 4.8), (19.2, 8.5), (8.5, 19.2), (4, 20))
        p.line((2.5, 22.5), (21.5, 22.5), w=1.6)
    elif name == "eye":
        p.arc(2, 5, 22, 25, 200, 340)
        p.arc(2, -1, 22, 19, 20, 160)
        p.circle(12, 12, 3)
    elif name == "sliders":
        for y, x in ((6, 15), (12, 8), (18, 13)):
            p.line((3.5, y), (20.5, y), w=1.5)
            p.circle(x, y, 2.2, fill=SURFACE)
    elif name == "warning":
        p.line((12, 3.5), (21.5, 20), (2.5, 20), (12, 3.5))
        p.line((12, 9.5), (12, 14))
        p.circle(12, 17, 0.5, fill=colour)
    elif name == "info":
        p.circle(12, 12, 9.5)
        p.line((12, 11), (12, 16.5))
        p.circle(12, 7.8, 0.5, fill=colour)
    elif name == "grid":
        for x, y in ((3, 3), (13, 3), (3, 13), (13, 13)):
            p.rect(x, y, x + 8, y + 8, r=1.5)
    elif name == "globe":
        p.circle(12, 12, 9.5)
        p.line((2.5, 12), (21.5, 12), w=1.3)
        p.arc(7, 2.5, 17, 21.5, 0, 360, w=1.3)
    elif name == "logo":                        # three peeling stickers, as on the splash
        for i, x in enumerate((1.5, 9, 16.5)):
            p.rect(x, 8, x + 6.5, 14.5, r=1.2, fill=ACCENT_LIGHT if i != 1 else colour,
                   w=0.9, colour=TEXT)
    else:
        p.circle(12, 12, 8)


def pictogram_image(name, size=20, colour=TEXT):
    """The pictogram as a Pillow image (RGBA, transparent background)."""
    if name in ("link_on", "link_off"):
        return _outline_icon(name, size, colour)
    big = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    _draw(name, _Pen(draw, size, colour), colour)
    return big.resize((size, size), Image.LANCZOS)


def icon(name, size=20, colour=TEXT):
    """The pictogram as a PhotoImage, cached."""
    key = (name, size, colour)
    if key not in _cache:
        _cache[key] = ImageTk.PhotoImage(pictogram_image(name, size, colour))
    return _cache[key]


def flatten(image, background=SURFACE):
    """An RGBA thumbnail on a solid background, ready for a PhotoImage."""
    flat = Image.new("RGB", image.size, background)
    if image.mode == "RGBA":
        flat.paste(image, mask=image.split()[3])
    else:
        flat.paste(image)
    return flat


# ---------------------------------------------------------------------------
# small widgets
# ---------------------------------------------------------------------------

def bind_tree(widget, sequence, handler):
    """Bind on a widget and everything inside it."""
    widget.bind(sequence, handler, add="+")
    for child in widget.winfo_children():
        bind_tree(child, sequence, handler)


def hover(widget, on_change, delay=20):
    """Call on_change(True/False) when the pointer goes into or out of a
    widget, counting everything inside it as inside.

    Moving between a widget and its children fires Leave and Enter pairs;
    reacting to each of them repainted the edge twice per move, which is
    what made the green outline flicker. Here every such event only asks
    for one look a moment later, and the callback runs only when the answer
    has actually changed.
    """
    state = {"inside": False, "job": None}

    def check():
        state["job"] = None
        try:
            px, py = widget.winfo_pointerxy()
            x, y = widget.winfo_rootx(), widget.winfo_rooty()
            inside = (x <= px < x + widget.winfo_width()
                      and y <= py < y + widget.winfo_height())
        except tk.TclError:
            return                          # the widget has gone
        if inside != state["inside"]:
            state["inside"] = inside
            on_change(inside)

    def schedule(_event=None):
        if state["job"] is None:
            try:
                state["job"] = widget.after(delay, check)
            except tk.TclError:
                pass

    bind_tree(widget, "<Enter>", schedule)
    bind_tree(widget, "<Leave>", schedule)
    return state


def set_edge(widget, colour):
    """Change a frame's highlight colour only if it differs - every
    configure() call makes Tk redraw the frame."""
    try:
        if widget.cget("highlightbackground") != colour:
            widget.configure(highlightbackground=colour)
    except tk.TclError:
        pass


class Tooltip:
    """A small dark label that appears when the pointer rests on a widget."""

    def __init__(self, widget, text, delay=350):
        self.widget, self.text, self.tip, self.job, self.delay = widget, text, None, None, delay
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self.job = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self.job:
            try:
                self.widget.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None

    def _show(self):
        if self.tip or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 4
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except tk.TclError:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text, background=TEXT, foreground="white",
                 padx=8, pady=4, font=font(9), wraplength=320, justify="left").pack()

    def _hide(self, _event=None):
        self._cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


def icon_button(parent, name, tip, command, style="CardGhost.TButton", size=18,
                text=None, colour=TEXT):
    """A flat button with a pictogram (and optionally words); tip on hover."""
    kw = {"image": icon(name, size, colour), "command": command, "style": style}
    if text:
        kw.update(text=" " + text, compound="left")
    button = ttk.Button(parent, **kw)
    if tip:
        Tooltip(button, tip)
    return button


class Card(tk.Frame):
    """A white panel with a hairline edge."""

    def __init__(self, parent, padding=16, **kw):
        super().__init__(parent, background=SURFACE, highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=BORDER,
                         padx=padding, pady=padding, **kw)


class Tile(tk.Frame):
    """A big clickable card: pictogram, title, one short line.

    Lights up green under the pointer, so it is obviously something to press.
    """

    def __init__(self, parent, picto, title, subtitle="", command=None,
                 picto_size=56, width=None, compact=False):
        super().__init__(parent, background=SURFACE, highlightthickness=2,
                         highlightbackground=BORDER, cursor="hand2",
                         padx=18 if compact else 28, pady=14 if compact else 26)
        self.command = command
        self.bubble = tk.Label(self, image=icon(picto, picto_size, ACCENT),
                               background=ACCENT_SOFT, padx=14 if not compact else 10,
                               pady=14 if not compact else 10)
        title_label = tk.Label(self, text=title, background=SURFACE, foreground=TEXT,
                               font=font(15 if not compact else 12, "semibold"),
                               justify="left" if compact else "center")
        sub = tk.Label(self, text=subtitle, background=SURFACE, foreground=MUTED,
                       font=font(10), wraplength=width or 260,
                       justify="left" if compact else "center")
        if compact:
            self.bubble.grid(row=0, column=0, rowspan=2, padx=(0, 14))
            title_label.grid(row=0, column=1, sticky="sw")
            sub.grid(row=1, column=1, sticky="nw")
        else:
            self.bubble.pack(pady=(0, 16))
            title_label.pack()
            sub.pack(pady=(6, 0))
        self._parts = [self, title_label, sub]
        hover(self, lambda inside: set_edge(self, ACCENT if inside else BORDER))
        bind_tree(self, "<Button-1>", self._click)

    def _click(self, _event=None):
        if self.command:
            self.command()


class Segmented(tk.Frame):
    """A row of pill buttons, one of which is on. Used for the main navigation
    and the language switch."""

    def __init__(self, parent, items, command, background=SURFACE, small=False):
        """items: list of (key, label, pictogram-or-None)."""
        super().__init__(parent, background=SUNKEN, padx=3, pady=3)
        self.command = command
        self.buttons = {}
        self.current = None
        self._small = small
        for index, (key, label, picto) in enumerate(items):
            b = tk.Label(self, text=(" " + label) if picto else label,
                         image=icon(picto, 16, MUTED) if picto else "",
                         compound="left", padx=12 if small else 16, pady=4 if small else 6,
                         background=SUNKEN, foreground=MUTED, cursor="hand2",
                         font=font(9 if small else 10, "semibold"))
            b.grid(row=0, column=index, padx=(0 if index == 0 else 2, 0))
            b.bind("<Button-1>", lambda e, k=key: self.command(k))
            b._picto = picto
            self.buttons[key] = b

    def select(self, key):
        self.current = key
        for k, b in self.buttons.items():
            on = k == key
            b.configure(background=SURFACE if on else SUNKEN,
                        foreground=ACCENT_DARK if on else MUTED,
                        image=icon(b._picto, 16, ACCENT if on else MUTED) if b._picto else "")


class Banner(tk.Frame):
    """A coloured strip with a pictogram and a sentence, and optional buttons."""

    KINDS = {
        "success": (ACCENT_SOFT, ACCENT_DARK, "check_circle"),
        "warning": (WARN_SOFT, WARN, "warning"),
        "error": (DANGER_SOFT, DANGER, "warning"),
        "info": (INFO_SOFT, "#1d4f8a", "info"),
    }

    def __init__(self, parent, kind="info", text="", actions=(), wrap=300, on_close=None):
        bg, fg, picto = self.KINDS.get(kind, self.KINDS["info"])
        super().__init__(parent, background=bg, padx=12, pady=10)
        tk.Label(self, image=icon(picto, 20, fg), background=bg).grid(
            row=0, column=0, sticky="n", padx=(0, 10))
        tk.Label(self, text=text, background=bg, foreground=fg, font=font(10, "semibold"),
                 justify="left", wraplength=wrap, anchor="w").grid(row=0, column=1, sticky="w")
        self.columnconfigure(1, weight=1)
        if on_close:
            close = tk.Label(self, image=icon("close", 14, fg), background=bg, cursor="hand2")
            close.grid(row=0, column=2, sticky="ne", padx=(8, 0))
            close.bind("<Button-1>", lambda e: on_close())
        if actions:
            row = tk.Frame(self, background=bg)
            row.grid(row=1, column=1, sticky="w", pady=(8, 0))
            for index, (label, picto, cmd) in enumerate(actions):
                b = tk.Label(row, text=" " + label, image=icon(picto, 16, fg), compound="left",
                             background=SURFACE, foreground=fg, padx=10, pady=4,
                             cursor="hand2", font=font(9, "semibold"),
                             highlightthickness=1, highlightbackground=fg)
                b.grid(row=0, column=index, padx=(0, 6))
                b.bind("<Button-1>", lambda e, c=cmd: c())


class ScrollFrame(tk.Frame):
    """A frame that scrolls vertically with the mouse wheel when the pointer
    is over it."""

    def __init__(self, parent, background=BG, **kw):
        super().__init__(parent, background=background, **kw)
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, background=background)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self._bar_set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.bar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self._win, width=e.width))
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)

    def _bar_set(self, first, last):
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.bar.grid_remove()
        else:
            self.bar.grid()
        self.bar.set(first, last)

    def _bind_wheel(self, _event=None):
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

    def _unbind_wheel(self, _event=None):
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")

    def _wheel(self, event):
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-2, "units")
        else:
            self.canvas.yview_scroll(2, "units")

    def to_top(self):
        self.canvas.yview_moveto(0)


class Gallery(ScrollFrame):
    """Cards with a picture, a name and a detail line, flowing into as many
    columns as fit. One click picks a card.

    items: list of dicts with
        key, title, detail, image (PIL), disabled_reason (or None),
        actions: list of (pictogram, tooltip, callback) shown on the card
    """

    CARD_W = 196

    def __init__(self, parent, on_pick, thumb=150):
        super().__init__(parent)
        self.on_pick = on_pick
        self.thumb = thumb
        self.cards = []
        self.photos = []
        self.selected = None
        self.extra = None
        self._columns = 0
        self.canvas.bind("<Configure>", self._resized, add="+")

    def set_items(self, items, selected=None, extra=None, extra_first=False):
        """extra: (pictogram, title, detail, callback) for an 'add' card, at the
        end of the list or, with extra_first, at its start."""
        for card in self.cards:
            card.destroy()
        self.cards, self.photos = [], []
        self.selected = selected
        if extra and extra_first:
            self.cards.append(self._add_card(*extra))
        for item in items:
            self.cards.append(self._card(item))
        if extra and not extra_first:
            self.cards.append(self._add_card(*extra))
        self._columns = 0
        self._layout()
        self.to_top()

    def _card(self, item):
        disabled = bool(item.get("disabled_reason"))
        chosen = item["key"] == self.selected
        # No width= on the card itself: a frame with a set width re-requests
        # that width and a zero height whenever it is configured, so changing
        # its edge colour on hover squashed the card to a line and hid what
        # was inside. The well below sets the width instead.
        card = tk.Frame(self.inner, background=SURFACE, highlightthickness=2,
                        highlightbackground=ACCENT if chosen else BORDER,
                        cursor="arrow" if disabled else "hand2", padx=10, pady=10)
        card.key = item["key"]
        card.disabled = disabled
        well = tk.Frame(card, background=SUNKEN, width=self.CARD_W - 24, height=self.thumb + 12)
        well.pack(fill="x")
        well.pack_propagate(False)
        image = item.get("image")
        if image is not None:
            photo = ImageTk.PhotoImage(flatten(image, SUNKEN))
            self.photos.append(photo)
            tk.Label(well, image=photo, background=SUNKEN).pack(expand=True)
        if chosen:
            badge = tk.Label(well, image=icon("check_circle", 22, ACCENT), background=SUNKEN)
            badge.place(relx=1.0, x=-6, y=6, anchor="ne")
        tk.Label(card, text=item["title"], background=SURFACE,
                 foreground=FAINT if disabled else TEXT, font=font(10, "semibold"),
                 wraplength=self.CARD_W - 24, justify="left", anchor="w").pack(
            fill="x", pady=(10, 0))
        tk.Label(card, text=item.get("disabled_reason") or item.get("detail", ""),
                 background=SURFACE, foreground=DANGER if disabled else MUTED,
                 font=font(9), wraplength=self.CARD_W - 24, justify="left",
                 anchor="w").pack(fill="x")
        if not disabled:
            bind_tree(card, "<Button-1>", lambda e, k=item["key"]: self.on_pick(k))
            hover(card, lambda inside, c=card: set_edge(
                c, ACCENT if inside or c.key == self.selected else BORDER))
        # small corner buttons (edit...) sit on top and must not pick the card
        actions = item.get("actions") or []
        if actions:
            bar = tk.Frame(well, background=SUNKEN)
            bar.place(x=6, y=6, anchor="nw")
            for picto, tip, cb in actions:
                b = tk.Label(bar, image=icon(picto, 16, MUTED), background=SURFACE,
                             cursor="hand2", padx=4, pady=4, highlightthickness=1,
                             highlightbackground=BORDER)
                b.pack(side="left", padx=(0, 4))
                b.bind("<Button-1>", lambda e, c=cb: (c(), "break")[1])
                Tooltip(b, tip)
        return card

    def _add_card(self, picto, title, detail, callback):
        card = tk.Frame(self.inner, background=BG, highlightthickness=2,
                        highlightbackground=BORDER_STRONG, cursor="hand2", padx=10, pady=10)
        card.key = None
        card.disabled = False
        well = tk.Frame(card, background=BG, width=self.CARD_W - 24, height=self.thumb + 12)
        well.pack(fill="x")
        well.pack_propagate(False)
        tk.Label(well, image=icon(picto, 44, ACCENT), background=BG).pack(expand=True)
        tk.Label(card, text=title, background=BG, foreground=ACCENT_DARK,
                 font=font(10, "semibold"), wraplength=self.CARD_W - 24, justify="left",
                 anchor="w").pack(fill="x", pady=(10, 0))
        tk.Label(card, text=detail, background=BG, foreground=MUTED, font=font(9),
                 wraplength=self.CARD_W - 24, justify="left", anchor="w").pack(fill="x")
        bind_tree(card, "<Button-1>", lambda e: callback())
        hover(card, lambda inside: set_edge(card, ACCENT if inside else BORDER_STRONG))
        return card

    def _resized(self, event):
        columns = max(1, (event.width - 8) // (self.CARD_W + 16))
        if columns != self._columns:
            self._columns = columns
            self._layout()

    def _layout(self):
        columns = self._columns or max(1, (self.canvas.winfo_width() - 8) // (self.CARD_W + 16))
        for index, card in enumerate(self.cards):
            card.grid(row=index // columns, column=index % columns, padx=8, pady=8, sticky="nw")


class FitImage(tk.Frame):
    """A picture that always fits inside its box and sits in the middle.

    The box takes whatever room the window gives it (it never asks for the
    picture's own size, so a big picture can't push the layout out or get
    cut off), and the picture is scaled down again from the full-size
    original whenever the box changes size.
    """

    def __init__(self, parent, background=SURFACE, margin=12, min_w=160, min_h=120,
                 text="", foreground=MUTED):
        super().__init__(parent, background=background, width=min_w, height=min_h)
        self.pack_propagate(False)
        self.grid_propagate(False)
        self.margin = margin
        self.source = None
        self.photo = None
        self._job = None
        self._last = None
        self.label = tk.Label(self, background=background, foreground=foreground,
                              text=text, justify="center", font=font(10))
        self.label.place(relx=0.5, rely=0.5, anchor="center")
        self.bind("<Configure>", self._resized)

    def set_image(self, image, frame=None):
        """image: a Pillow image, kept at full size. frame: an edge colour."""
        self.source = image
        self.frame_colour = frame
        self._last = None
        self._render()

    def set_text(self, text):
        self.source = None
        self.photo = None
        self._last = None
        self.label.configure(image="", text=text,
                             wraplength=max(self.winfo_width() - 2 * self.margin, 120))

    def _resized(self, _event=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self._render)

    def _render(self):
        self._job = None
        if self.source is None:
            self.label.configure(wraplength=max(self.winfo_width() - 2 * self.margin, 120))
            return
        w = max(self.winfo_width() - 2 * self.margin, 20)
        h = max(self.winfo_height() - 2 * self.margin, 20)
        if self._last == (w, h):
            return
        self._last = (w, h)
        image = self.source.copy()
        image.thumbnail((w, h), Image.LANCZOS)
        if getattr(self, "frame_colour", None):
            edged = Image.new("RGB", (image.width + 2, image.height + 2), self.frame_colour)
            edged.paste(image.convert("RGB"), (1, 1))
            image = edged
        self.photo = ImageTk.PhotoImage(image, master=self)
        self.label.configure(image=self.photo, text="")


def centre_on(window, parent, third=5):
    window.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - window.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - window.winfo_height()) // third
    window.geometry(f"+{max(x, 0)}+{max(y, 0)}")


IS_MAC = sys.platform == "darwin"
