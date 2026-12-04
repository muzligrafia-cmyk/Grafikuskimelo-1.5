"""
labelgen.py  --  sticker sheet generator (proof of concept)

Reads:  a sheet definition (JSON), a label template (JSON), and a list of
        data rows (from .xlsx or entered by hand)
Writes: a print-ready PDF, one page per data row, each page filled with
        identical copies of that row's label.

Everything is measured in millimetres. Inside one label, the origin (0,0)
is the TOP-LEFT corner and y grows downward -- the way a designer thinks.
ReportLab works bottom-up, so the conversion happens in one place only
(see _to_rl) and nowhere else in the file.
"""

import json
import os

from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import CMYKColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import STATE_DEFAULTS
from svglib.svglib import svg2rlg
from pdfrw import PdfReader as _RwReader
from pdfrw.buildxobj import pagexobj
from pdfrw.toreportlab import makerl
from PIL import Image


# --------------------------------------------------------------------------
# fonts
# --------------------------------------------------------------------------

def register_fonts(font_map):
    """font_map: {'acumin_display': '/path/to/file.ttf', ...}"""
    for logical_name, path in font_map.items():
        if not os.path.exists(path):
            raise FileNotFoundError(f"Font file missing for '{logical_name}': {path}")
        pdfmetrics.registerFont(TTFont(logical_name, path))


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def choice_of(el, row, key_name="source"):
    """Which of an element's named options the row picked.

    Blocks that switch between black-on-white and white-on-black carry a
    "choices" list; the row holds one of those names in a column. Matching
    is case-insensitive and falls back to the first choice, so a spreadsheet
    typo gives the default look rather than nothing.
    """
    choices = el.get("choices") or []
    if not choices:
        return None
    column = el.get("color_by") if key_name == "color_by" else \
        el.get("source", "").split(":", 1)[-1]
    wanted = str(row.get(column, "")).strip().lower()
    for choice in choices:
        if choice.lower() == wanted:
            return choice
    return choices[0]


def wrap_words(text, font, size, max_width_mm):
    """Break text into lines no wider than max_width_mm, on spaces.

    A line break typed by hand (Enter in the sticker window, or Alt+Enter in
    a spreadsheet cell) always starts a new line; the wrapping happens
    inside each typed line.
    """
    lines = []
    paragraphs = str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for paragraph in paragraphs:
        current = ""
        broke = False
        for word in paragraph.split():
            trial = (current + " " + word).strip()
            if pdfmetrics.stringWidth(trial, font, size) / mm <= max_width_mm or not current:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)          # an empty typed line stays an empty line
    while lines and not lines[-1]:
        lines.pop()                    # but nothing hangs at the end
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def fit_wrapped(text, font, size, max_width_mm, max_lines, min_size):
    """Shrink until the text wraps into no more than max_lines."""
    while True:
        lines = wrap_words(text, font, size, max_width_mm)
        too_wide = any(pdfmetrics.stringWidth(l, font, size) / mm > max_width_mm
                       for l in lines)
        if (len(lines) <= max_lines and not too_wide) or size <= min_size:
            return lines[:max_lines], size
        size -= 0.25


def cmyk(spec):
    """[0,0,100,0] (percentages) -> a ReportLab CMYK colour."""
    c, m, y, k = spec
    return CMYKColor(c / 100.0, m / 100.0, y / 100.0, k / 100.0)


# The one colour a PM may choose per sticker lives under this row key.
PM_COLOUR_KEY = "window_block_color"

# Scanners need the barcode at its full printed size. This is the width of
# the block our clients send; a template box narrower than this cannot hold
# a barcode that scans, and the app says so.
BARCODE_MIN_WIDTH_MM = 34.572


def crop_padding_mm(path):
    """How much empty margin a cropped barcode PDF carries on each side.

    Our own crops say so in their metadata. Anything else is taken at face
    value - its page edge is its content edge.
    """
    try:
        info = _RwReader(path).Info
        keywords = str(info.Keywords) if info and info.Keywords else ""
    except Exception:
        return 0.0
    if "grafikuskimelo-barcode" in keywords and "pad_mm=" in keywords:
        try:
            return float(keywords.split("pad_mm=", 1)[1].strip("()' "))
        except ValueError:
            return 0.0
    return 0.0


def cap_height_mm(font, size):
    """How tall the capitals are at this size, in mm, from the font itself."""
    try:
        cap = pdfmetrics.getFont(font).face.capHeight or 668
    except Exception:
        cap = 668
    return size * (cap / 1000.0) * 25.4 / 72.0


def baseline_for(el, size):
    """Where the text sits.

    Most text has a fixed baseline_y. Text that must keep its top edge
    still while it shrinks - the frame number, lined up with FRAME: - gives
    top_y instead, and the baseline drops out of the size.
    """
    if "top_y" in el:
        return float(el["top_y"]) + cap_height_mm(el["font"], size)
    return float(el["baseline_y"])


def fit_size(text, font, start_size, max_width_mm, min_size):
    """Shrink the point size until the string fits max_width_mm."""
    size = start_size
    while size > min_size:
        width_mm = pdfmetrics.stringWidth(text, font, size) / mm
        if width_mm <= max_width_mm:
            break
        size -= 0.25
    return size


def split_ident(text):
    """'MB139603 DECO_26.27_HH' -> ['MB139603', 'DECO_26.27_HH']"""
    text = str(text).strip()
    if "\n" in text:
        return [p.strip() for p in text.split("\n", 1)]
    if " " in text:
        head, tail = text.split(" ", 1)
        return [head.strip(), tail.strip()]
    return [text]


# Millimetre comparisons come out of floating point arithmetic, so a design
# drawn to exactly fill its cell must not fail by 0.0000001 mm.
FIT_TOLERANCE = 0.01

ALIGNMENTS = ("left", "center", "right")
VERTICALS = ("top", "center", "bottom")

# Thin line drawn round a label so it can be cut out by hand.
CUT_WIDTH_PT = 0.3
CUT_WIDTH_MM = CUT_WIDTH_PT * 25.4 / 72.0


# What each kind of element cannot be drawn without. Anything else has a
# sensible default, so only genuine gaps are reported.
REQUIRED_KEYS = {
    "rect": ("x", "y", "w", "h"),
    "image": ("x", "y", "w", "h"),
    "vector": ("x", "y", "w", "h"),
    "text": ("font", "size", "anchor_x"),
    "text_block": ("font", "size", "anchor_x", "leading"),
}


def check_template(template):
    """Faults in a hand-written template, in plain words.

    Templates are edited by hand, so a typo is a matter of when rather than
    if. Catching it at load time names the file and the field; letting it
    through means a KeyError halfway down page forty.
    """
    problems = []
    for key in ("id", "display_name", "design_width", "design_height"):
        if key not in template:
            problems.append(f"missing \"{key}\"")
    for key in ("design_width", "design_height"):
        try:
            if float(template.get(key, 0)) <= 0:
                problems.append(f"\"{key}\" must be bigger than zero")
        except (TypeError, ValueError):
            problems.append(f"\"{key}\" is not a number")

    elements = template.get("elements")
    if not isinstance(elements, list):
        problems.append("missing \"elements\" list")
        return problems

    for index, element in enumerate(elements):
        name = element.get("name", f"element {index + 1}")
        kind = element.get("type")
        if kind not in REQUIRED_KEYS:
            problems.append(f"{name}: unknown type \"{kind}\"")
            continue
        for key in REQUIRED_KEYS[kind]:
            if key not in element:
                problems.append(f"{name}: missing \"{key}\"")
        if kind == "text" and "baseline_y" not in element and "top_y" not in element:
            problems.append(f"{name}: needs \"baseline_y\" or \"top_y\"")
        if kind == "text_block" and "baseline_y" not in element and "box_y" not in element:
            problems.append(f"{name}: needs \"baseline_y\" or a box (box_y/box_h)")
    return problems


def footprint(template):
    """How much room one label needs, including any clearance it asks for."""
    clear = float(template.get("clearance", 0) or 0)
    return (float(template.get("design_width", 0)) + 2 * clear,
            float(template.get("design_height", 0)) + 2 * clear)


def fits(template, sheet):
    """Can this label go on this paper at all?"""
    width, height = footprint(template)
    if width <= 0 or height <= 0:
        return False        # a template with no declared size fits nothing
    return (width <= sheet["label_width"] + FIT_TOLERANCE
            and height <= sheet["label_height"] + FIT_TOLERANCE)


def cell_grid(template, sheet, autofill=False):
    """How many labels go in one cell, across and down.

    Without autofill that is always one, sat wherever the placement says.
    With it, as many as the cell will take.
    """
    width, height = footprint(template)
    if width <= 0 or height <= 0 or not fits(template, sheet):
        return (0, 0)
    if not autofill:
        return (1, 1)
    across = int((sheet["label_width"] + FIT_TOLERANCE) // width)
    down = int((sheet["label_height"] + FIT_TOLERANCE) // height)
    return (max(across, 1), max(down, 1))


def labels_per_page(sheet, template, autofill=False):
    across, down = cell_grid(template, sheet, autofill)
    return sheet["columns"] * sheet["rows"] * across * down


def align_offset(where, available, used):
    """Where a block of width `used` sits inside `available`."""
    slack = max(available - used, 0.0)
    if where in ("right", "bottom"):
        return slack
    if where in ("left", "top"):
        return 0.0
    return slack / 2.0


def recommend_sheets(template, sheets):
    """Which paper layouts could carry this label, smallest cell first."""
    width, height = footprint(template)
    good = [s for s in sheets if fits(template, s)]
    good.sort(key=lambda s: s["label_width"] * s["label_height"])
    return good, (width, height)


def template_fields(template):
    """The columns a template reads, in the order they appear on the label.

    Returns (key, label, kind) triples. kind is "text", "image", "artwork",
    or ("choice", [options]) for a block that switches between named looks.
    """
    fields, seen = [], set()
    for el in template.get("elements", []):
        src = el.get("source", "")
        if not src.startswith("column:"):
            continue
        key = src.split(":", 1)[1]
        if key in seen:
            continue
        seen.add(key)
        if el.get("choices"):
            kind = ("choice", list(el["choices"]))
        else:
            kind = {"image": "image", "vector": "artwork"}.get(el.get("type"), "text")
        label = el.get("label") or key.replace("_", " ").capitalize()
        fields.append((key, label, kind))
    return fields


def has_user_colour(template):
    return any(el.get("type") == "rect" and el.get("source") == "user_color"
               for el in template.get("elements", []))


def write_spreadsheet_template(template, per_page, path):
    """An .xlsx with exactly the columns this design reads, ready to fill.

    Column names are the one thing a PM cannot guess, so this is the honest
    answer to "how do I make a spreadsheet for this": the app writes one.
    Every header carries a note saying what goes underneath, switch columns
    get a real dropdown, and one example row shows the shape.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.comments import Comment
    from openpyxl.worksheet.datavalidation import DataValidation

    fields = list(template_fields(template))
    columns = []
    for key, label, kind in fields:
        if isinstance(kind, tuple):
            options = kind[1]
            columns.append((key, "One of: " + " / ".join(options)
                            + f". Left blank it uses {options[0]}.", options[0], options))
        elif kind == "image":
            columns.append((key, "Picture file name. Put the file in the assets folder "
                            "next to the app, or give the full path.", "example.png", None))
        elif kind == "artwork":
            columns.append((key, "Artwork file name: a picture, an SVG, or a barcode PDF "
                            "taken from a client sheet. Put it in the assets folder or "
                            "give the full path.", "example.svg", None))
        else:
            hint = "Text. Long values shrink to fit."
            if key == "ident":
                hint = ("Ident number. Everything before the first space goes on line 1, "
                        "the rest on line 2.")
            columns.append((key, hint, "EXAMPLE", None))
    columns.append(("custom_amount",
                    f"How many labels to print. Leave blank for one full sheet "
                    f"({per_page}). A bigger number runs onto more pages.", "", None))
    if has_user_colour(template):
        columns.append(("window_block_color",
                        "Colour of the coloured block as C,M,Y,K percentages, e.g. "
                        "0,0,100,0 for yellow. Leave blank for the default.", "", None))

    wb = Workbook()
    ws = wb.active
    ws.title = "Labels"
    head_font = Font(name="Arial", bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="404040")
    body_font = Font(name="Arial")
    example_font = Font(name="Arial", italic=True, color="888888")

    for col, (key, hint, example, options) in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=col, value=key)
        cell.font, cell.fill = head_font, head_fill
        cell.alignment = Alignment(horizontal="left")
        cell.comment = Comment(hint, "Grafikuskimelo")
        ws.cell(row=2, column=col, value=example).font = example_font
        letter = cell.column_letter
        ws.column_dimensions[letter].width = max(14, min(len(hint) // 3, 40))
        if options:
            check = DataValidation(type="list", allow_blank=True,
                                   formula1='"' + ",".join(options) + '"')
            check.error = "Pick one of the options in the list."
            check.errorTitle = "Not one of the choices"
            ws.add_data_validation(check)
            check.add(f"{letter}2:{letter}1000")
        if key == "custom_amount":
            check = DataValidation(type="whole", operator="greaterThanOrEqual",
                                   formula1="1", allow_blank=True)
            check.error = "A whole number of labels, or leave it blank."
            check.errorTitle = "Not a count"
            ws.add_data_validation(check)
            check.add(f"{letter}2:{letter}1000")

    ws.freeze_panes = "A2"

    notes = [
        f"Spreadsheet for the \"{template.get('display_name', '')}\" design.",
        "One row per sticker. Each row becomes a page (or more, with a custom amount).",
        "Row 2 is an example showing the shape - replace it or delete it.",
        "Hover a column heading to see what belongs in it. Do not rename the headings.",
        "Leave any row blank to mark the end; anything below a blank row is ignored.",
    ]
    start = 5
    ws.cell(row=start, column=1, value="How to use this file").font = Font(name="Arial", bold=True)
    for i, line in enumerate(notes, start=1):
        ws.cell(row=start + i, column=1, value=line).font = body_font

    wb.save(path)
    return [c[0] for c in columns]


def labels_wanted(row, per_page):
    """How many copies of this sticker to print.

    Blank, missing or nonsense means one full sheet, which is what the app
    did before custom amounts existed and what most jobs still want.
    """
    raw = str(row.get("custom_amount", "")).strip()
    if not raw:
        return per_page
    try:
        count = int(float(raw.replace(",", ".")))
    except ValueError:
        return per_page
    return max(count, 1)


def plan_pages(sheet, template, rows, mode="sectioned", autofill=False):
    """Work out what goes on each page, without drawing anything.

    "sectioned" keeps one sticker type per page. A part-used page is left
    part-empty, so a cut-up sheet only ever holds one product.

    "continuous" pours every label into the next free slot, so no paper is
    wasted, at the cost of sheets that hold two products.

    Returns a list of pages, each a list of rows, one entry per label.
    """
    per_page = labels_per_page(sheet, template, autofill)
    if per_page <= 0:
        return []
    pages = []

    if mode == "continuous":
        stream = []
        for row in rows:
            stream.extend([row] * labels_wanted(row, per_page))
        for start in range(0, len(stream), per_page):
            pages.append(stream[start:start + per_page])
    else:
        for row in rows:
            remaining = labels_wanted(row, per_page)
            while remaining > 0:
                take = min(remaining, per_page)
                pages.append([row] * take)
                remaining -= take

    return pages


def contain_box(nat_w, nat_h, box_w, box_h):
    """Largest w/h with the same aspect ratio that fits inside the box."""
    if nat_w <= 0 or nat_h <= 0:
        return box_w, box_h
    scale = min(box_w / nat_w, box_h / nat_h)
    return nat_w * scale, nat_h * scale


# --------------------------------------------------------------------------
# the renderer
# --------------------------------------------------------------------------

class SheetRenderer:

    def __init__(self, sheet, template, asset_dir=".",
                 autofill=False, placement=("center", "center")):
        self.sheet = sheet
        self.tpl = template
        self.asset_dir = asset_dir
        self.autofill = autofill
        self.placement = placement
        self._pdf_forms = {}        # one embed per file, however often it is used

    # -- coordinate conversion: label-local mm (y down) -> page pt (y up) ---
    def _to_rl(self, lx, ly, origin_x, origin_y):
        """lx, ly are mm inside the label. origin_* is the label's top-left
        corner in mm from the page's top-left. Returns points, y-up."""
        page_x = origin_x + lx
        page_y = self.sheet["page_height"] - (origin_y + ly)
        return page_x * mm, page_y * mm

    def label_origins(self):
        """Top-left of every label on the page, in mm from the page corner.

        A label is no longer the same thing as a cell. One cell may hold a
        single label sitting wherever the placement puts it, or a block of
        them if autofill is on, so this walks labels rather than cells.
        """
        s = self.sheet
        width, height = footprint(self.tpl)
        across, down = cell_grid(self.tpl, s, self.autofill)
        if not across or not down:
            return

        clear = float(self.tpl.get("clearance", 0) or 0)
        horizontal, vertical = self.placement
        block_w, block_h = across * width, down * height
        inset_x = align_offset(horizontal, s["label_width"], block_w)
        inset_y = align_offset(vertical, s["label_height"], block_h)

        for r in range(s["rows"]):
            for c in range(s["columns"]):
                cell_x = s["margin_left"] + c * (s["label_width"] + s["gap_x"])
                cell_y = s["margin_top"] + r * (s["label_height"] + s["gap_y"])
                for j in range(down):
                    for i in range(across):
                        yield (cell_x + inset_x + i * width + clear,
                               cell_y + inset_y + j * height + clear)

    def label_rects(self):
        """Every label on the page as (x0, y0, x1, y1) in mm."""
        w = float(self.tpl.get("design_width", self.sheet["label_width"]))
        h = float(self.tpl.get("design_height", self.sheet["label_height"]))
        return [(x, y, x + w, y + h) for x, y in self.label_origins()]

    # -- individual element painters ---------------------------------------
    def _draw_rules(self, cv, ox, oy):
        tpl = self.tpl
        if not tpl.get("rules"):
            return
        cv.setLineCap(0)
        for rule in tpl["rules"]:
            # a rule may carry its own width and colour (the editor's pen);
            # otherwise the template's defaults apply
            cv.setStrokeColor(cmyk(rule.get("color") or tpl.get("rule_color", [0, 0, 0, 100])))
            cv.setLineWidth(float(rule.get("width") or tpl.get("rule_width", 0.353)) * mm)
            x1, y1 = self._to_rl(rule["x1"], rule["y1"], ox, oy)
            x2, y2 = self._to_rl(rule["x2"], rule["y2"], ox, oy)
            cv.line(x1, y1, x2, y2)

    def _cut_line_segments(self, mode):
        """Where to draw cut lines, worked out from the labels themselves.

        "shared"  only the edges where two labels meet. On a tight grid that
                  is the whole lattice with nothing round the outside, which
                  is what a guillotine wants.
        "all"     every edge of every label, outside included. Needed when
                  labels sit apart on an oversized sheet, or when the waste
                  border has to be trimmed off too.
        """
        if mode not in ("shared", "all"):
            return []

        # Each edge is keyed by its rounded coordinates, so an edge two
        # labels have in common turns up twice and can be told apart from
        # one that only belongs to a single label.
        counts, order = {}, []
        for x0, y0, x1, y1 in self.label_rects():
            for edge in (("v", x0, y0, y1), ("v", x1, y0, y1),
                         ("h", y0, x0, x1), ("h", y1, x0, x1)):
                key = (edge[0], round(edge[1], 3), round(edge[2], 3),
                       round(edge[3], 3))
                if key not in counts:
                    counts[key] = 0
                    order.append(key)
                counts[key] += 1

        if mode == "all":
            return order
        return [key for key in order if counts[key] > 1]

    def _draw_cut_lines(self, cv, mode):
        """Drawn once per page, in page coordinates rather than per label."""
        segments = self._cut_line_segments(mode)
        if not segments:
            return

        cv.setStrokeColor(cmyk(self.tpl.get("rule_color", [0, 0, 0, 100])))
        cv.setLineWidth(CUT_WIDTH_MM * mm)
        cv.setLineCap(0)

        height = self.sheet["page_height"]
        for kind, fixed, low, high in segments:
            if kind == "v":
                cv.line(fixed * mm, (height - low) * mm,
                        fixed * mm, (height - high) * mm)
            else:
                cv.line(low * mm, (height - fixed) * mm,
                        high * mm, (height - fixed) * mm)

    def _draw_rect(self, cv, el, row, ox, oy):
        if el.get("fills"):
            picked = choice_of(el, row)
            colour = el["fills"].get(picked) or [0, 0, 0, 0]
        else:
            # The colour the PM picks is one thing per sticker, stored as
            # "window_block_color" whatever the block is called - the label
            # maker's colour picker, spreadsheets and jobs all use that key.
            # A block-specific key is still honoured for older files.
            colour = (row.get(el.get("name", "") + "_color")
                      or (row.get(PM_COLOUR_KEY) if el.get("source") == "user_color" else None)
                      or el.get("default_color") or [0, 0, 0, 0])
        cv.setFillColor(cmyk(colour))
        x, y = self._to_rl(el["x"], el["y"] + el["h"], ox, oy)
        cv.rect(x, y, el["w"] * mm, el["h"] * mm, stroke=0, fill=1)

    def _text_colour(self, el, row):
        """Text on a switchable block turns white when the block goes black."""
        if el.get("colors") and el.get("color_by"):
            choices = list(el["colors"].keys())
            wanted = str(row.get(el["color_by"], "")).strip().lower()
            for choice in choices:
                if choice.lower() == wanted:
                    return el["colors"][choice]
            return el["colors"][choices[0]]
        return el.get("color", [0, 0, 0, 100])

    def _draw_text(self, cv, el, row, ox, oy):
        text = self._value(el, row)
        if not text:
            return
        if el.get("transform") == "upper":
            text = text.upper()

        size = el["size"]
        if el.get("overflow") == "shrink" and el.get("max_width"):
            size = fit_size(text, el["font"], size,
                            el["max_width"], el.get("min_size", 4))

        cv.setFont(el["font"], size)
        cv.setFillColor(cmyk(self._text_colour(el, row)))
        x, y = self._to_rl(el["anchor_x"], baseline_for(el, size), ox, oy)
        if el.get("align") == "center":
            cv.drawCentredString(x, y, text)
        elif el.get("align") == "right":
            cv.drawRightString(x, y, text)
        else:
            cv.drawString(x, y, text)

    def _draw_text_block(self, cv, el, row, ox, oy):
        raw = self._value(el, row)
        if not raw:
            return
        if el.get("transform") == "upper":
            raw = str(raw).upper()

        common_size = None
        if el.get("wrap"):
            # Word-wrap into up to max_lines, shrinking the whole block until
            # it fits. One size for all lines, or it looks like a ransom note.
            lines, common_size = fit_wrapped(
                raw, el["font"], el["size"], el.get("max_width", 50),
                int(el.get("max_lines", 2)), el.get("min_size", 4))
        elif el.get("split") == "first_space":
            lines = split_ident(raw)
        else:
            lines = [raw]

        cv.setFillColor(cmyk(self._text_colour(el, row)))

        # Line spacing follows the size, so a block that has shrunk to fit
        # does not end up with gaps wider than its own letters.
        leading = float(el["leading"])
        if common_size:
            leading *= common_size / float(el["size"])

        # A block can sit at a fixed first baseline, or float centred in a
        # box - one line or four, the block as a whole stays in the middle.
        first_baseline = float(el.get("baseline_y", 0))
        if el.get("valign") in ("center", "top", "bottom") and "box_y" in el and "box_h" in el:
            block_size = common_size or el["size"]
            cap = cap_height_mm(el["font"], block_size)
            block_h = cap + (len(lines) - 1) * leading
            box_y, box_h = float(el["box_y"]), float(el["box_h"])
            if el["valign"] == "top":
                first_baseline = box_y + cap
            elif el["valign"] == "bottom":
                # leave room under the last line for descenders
                first_baseline = box_y + box_h - block_h + cap - block_size * 0.25 * 25.4 / 72
            else:
                first_baseline = box_y + (box_h - block_h) / 2.0 + cap

        for i, line in enumerate(lines):
            size = common_size or el["size"]
            if common_size is None and el.get("overflow") == "shrink" \
                    and el.get("max_width"):
                size = fit_size(line, el["font"], size,
                                el["max_width"], el.get("min_size", 4))
            cv.setFont(el["font"], size)
            baseline = first_baseline + i * leading
            x, y = self._to_rl(el["anchor_x"], baseline, ox, oy)
            if el.get("align") == "center":
                cv.drawCentredString(x, y, line)
            else:
                cv.drawString(x, y, line)

    def _draw_image(self, cv, el, row, ox, oy):
        path = self._resolve(self._value(el, row))
        if not path:
            return
        with Image.open(path) as im:
            nat_w, nat_h = im.size
        w, h = contain_box(nat_w, nat_h, el["w"], el["h"])
        off_x = el["x"] + (el["w"] - w) / 2.0
        off_y = el["y"] + (el["h"] - h) / 2.0
        x, y = self._to_rl(off_x, off_y + h, ox, oy)
        cv.drawImage(path, x, y, w * mm, h * mm,
                     mask="auto", preserveAspectRatio=True)

    def _place_pdf(self, cv, el, path, ox, oy):
        """Drop a one-page PDF into the label, keeping it as vector artwork.

        Barcodes cropped out of a client sheet arrive this way. Placing the
        page rather than redrawing it means the linework stays vector and the
        embedded Data Matrix image comes through untouched.
        """
        form = self._pdf_forms.get(path)
        if form is None:
            form = pagexobj(_RwReader(path).pages[0])
            self._pdf_forms[path] = form
        bx0, by0, bx1, by1 = [float(v) for v in form.BBox]
        nat_w, nat_h = (bx1 - bx0) / mm, (by1 - by0) / mm

        # A crop we made carries 1 mm of empty margin all round. The box is
        # for the barcode, not the margin: fit the content and let the empty
        # edge spill over - there is nothing drawn in it, so nothing shows.
        pad = crop_padding_mm(path)
        content_w = max(nat_w - 2 * pad, 0.01)
        content_h = max(nat_h - 2 * pad, 0.01)
        w, h = contain_box(content_w, content_h, el["w"], el["h"])
        scale = w / content_w

        off_x = el["x"] + (el["w"] - w) / 2.0 - pad * scale
        off_y = el["y"] + (el["h"] - h) / 2.0 - pad * scale
        x, y = self._to_rl(off_x, off_y + nat_h * scale, ox, oy)

        cv.saveState()
        cv.translate(x, y)
        cv.scale(scale, scale)
        # A cropped page keeps its original coordinates, so shift the artwork
        # back to the origin before drawing it.
        cv.translate(-bx0, -by0)
        cv.doForm(makerl(cv, form))
        cv.restoreState()

    def _draw_vector(self, cv, el, row, ox, oy):
        path = self._resolve(self._value(el, row))
        if not path:
            return
        if path.lower().endswith(".pdf"):
            self._place_pdf(cv, el, path, ox, oy)
        elif path.lower().endswith(".svg"):
            drawing = svg2rlg(path)
            if drawing is None:
                return
            nat_w = drawing.width / mm
            nat_h = drawing.height / mm
            w, h = contain_box(nat_w, nat_h, el["w"], el["h"])
            scale = (w * mm) / drawing.width
            drawing.scale(scale, scale)
            drawing.width, drawing.height = w * mm, h * mm
            off_x = el["x"] + (el["w"] - w) / 2.0
            off_y = el["y"] + (el["h"] - h) / 2.0
            x, y = self._to_rl(off_x, off_y + h, ox, oy)
            # ReportLab's vector renderer initialises its graphics state with
            # Times-Roman, which then gets declared in the page resources even
            # though no glyph uses it. Point that default at an embedded font
            # for the duration of the draw so the PDF stays fully embedded.
            previous = STATE_DEFAULTS.get("fontName")
            STATE_DEFAULTS["fontName"] = self._default_font()
            try:
                renderPDF.draw(drawing, cv, x, y)
            finally:
                STATE_DEFAULTS["fontName"] = previous
        else:
            self._draw_image(cv, el, row, ox, oy)

    # -- data plumbing ------------------------------------------------------
    def _value(self, el, row):
        src = el.get("source", "")
        if src.startswith("column:"):
            return row.get(src.split(":", 1)[1], "")
        if src.startswith("fixed:"):
            return src.split(":", 1)[1]
        return ""

    def _resolve(self, filename):
        if not filename:
            return None
        filename = str(filename).strip()
        if os.path.isabs(filename) and os.path.exists(filename):
            return filename
        candidate = os.path.join(self.asset_dir, filename)
        return candidate if os.path.exists(candidate) else None

    # -- public -------------------------------------------------------------
    def _default_font(self):
        """Keep ReportLab's built-in Helvetica out of the PDF's resources by
        making an embedded font the canvas default instead. Print RIPs are
        happier when every declared font is actually embedded."""
        for el in self.tpl["elements"]:
            if "font" in el:
                return el["font"]
        return "Helvetica"

    def render(self, rows, out_path, cut_lines="none", mode="sectioned", pages=None):
        """Write the PDF. Pass pages= to draw only some of what plan_pages()
        returns - the preview uses that to draw one page at a time."""
        cv = canvas.Canvas(
            out_path,
            pagesize=(self.sheet["page_width"] * mm,
                      self.sheet["page_height"] * mm),
            initialFontName=self._default_font(),
        )
        painters = {
            "rect": self._draw_rect,
            "text": self._draw_text,
            "text_block": self._draw_text_block,
            "image": self._draw_image,
            "vector": self._draw_vector,
        }

        if pages is None:
            pages = plan_pages(self.sheet, self.tpl, rows, mode, self.autofill)
        for page in pages:
            # A page can be part full, so walk the labels and stop, rather
            # than walking the slots.
            for row, (ox, oy) in zip(page, self.label_origins()):
                for el in self.tpl["elements"]:
                    painter = painters.get(el["type"])
                    if painter:
                        painter(cv, el, row, ox, oy)
                self._draw_rules(cv, ox, oy)
            self._draw_cut_lines(cv, cut_lines)
            cv.showPage()

        cv.save()
        return out_path


# --------------------------------------------------------------------------
# data loading
# --------------------------------------------------------------------------

def load_xlsx(path, warnings=None):
    """First row is the header. Returns a list of dicts.

    Pass a list as warnings to be told about cells that could not be read
    but were not fatal - the rows still come back, just without that value.
    """
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    it = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(it)]
    rows, bad_colours = [], []
    for index, values in enumerate(it, start=2):
        # A completely empty row marks the end of the data. Anything below it
        # (notes, legends, scratch calculations) is ignored.
        if all(v is None or str(v).strip() == "" for v in values):
            break
        row = {h: ("" if v is None else v) for h, v in zip(headers, values)}
        colour = str(row.get("window_block_color", "")).strip()
        if colour:
            try:
                parts = [float(n) for n in colour.split(",")]
            except ValueError:
                parts = []
            if len(parts) == 4 and all(0 <= p <= 100 for p in parts):
                row["window_block_color"] = parts
            else:
                # One unreadable colour cell used to abort the whole import.
                # Drop it back to the template default and carry on, so a
                # typo in row 3 does not cost you the other 200 rows.
                row.pop("window_block_color", None)
                bad_colours.append(str(index))
        else:
            row.pop("window_block_color", None)
        rows.append(row)

    if bad_colours and warnings is not None:
        warnings.append(
            "Could not read the colour on spreadsheet row "
            + ", ".join(bad_colours[:10])
            + ". Those stickers will use the template's own colour.")
    return rows


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
