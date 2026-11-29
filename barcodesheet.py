"""
barcodesheet.py  --  read a client barcode sheet and pull one barcode out of it.

The sheets our clients send are produced by Adobe LiveCycle Designer: an A4
page holding a grid of identical barcode blocks (usually 5 across, 13 down).
Where the article changes, the top-left cell of that page is replaced by a
summary block - article number, quantity, description, date - which acts as a
heading for everything after it.

This module does two things:

    scan(path)                 -> what is in the file, page by page
    extract(path, page, out)   -> one barcode, cropped to a single-page PDF

The extracted barcode is a crop of the original, not a redraw. Vector artwork
stays vector and the embedded Data Matrix image comes across untouched, so
nothing is lost on the way through.
"""

import os
import re

import pdfplumber
from pdfrw import PdfReader, PdfWriter, PdfArray, PdfDict


# A cell is only treated as part of the grid if its position repeats. These
# tolerances are in points and cover the rounding in the source files.
CLUSTER_TOLERANCE = 3.0
EDGE_MARGIN = 2.0
HEADING_MARGIN = 14.0

# Breathing room left around the artwork so nothing can be shaved off by a
# rounding error. Pulled in automatically if a neighbouring block is closer
# than this, which on any real sticker sheet it never is.
PAD_MM = 1.0
MM = 72.0 / 25.4

# Written into each cropped PDF so the renderer knows the crop is bigger
# than the barcode inside it, and can size the barcode rather than the crop.
CROP_TAG = "grafikuskimelo-barcode pad_mm={:.3f}"


class SheetError(Exception):
    """Raised when a PDF is not a barcode sheet we recognise."""


# ---------------------------------------------------------------------------
# reading
# ---------------------------------------------------------------------------

def _cluster(values, tolerance=CLUSTER_TOLERANCE):
    """Group nearly-equal coordinates and return one value per group."""
    out = []
    for v in sorted(values):
        if not out or v - out[-1][-1] > tolerance:
            out.append([v])
        else:
            out[-1].append(v)
    return [sum(g) / len(g) for g in out]


def _grid_of(page):
    """Work out the cell grid from the Data Matrix images on the page.

    Every barcode block starts with a Data Matrix at its top-left corner, so
    the images give us the grid directly - no guessing at page margins.
    """
    if not page.images:
        return None
    xs = _cluster([im["x0"] for im in page.images])
    ys = _cluster([im["top"] for im in page.images])
    if len(xs) < 2 or len(ys) < 2:
        return None
    return {
        "x": xs,
        "y": ys,
        "pitch_x": (xs[-1] - xs[0]) / (len(xs) - 1),
        "pitch_y": (ys[-1] - ys[0]) / (len(ys) - 1),
    }


def _cell_objects(page, left, top, pitch_x, pitch_y):
    """Everything drawn inside one cell, ignoring the neighbours."""
    right = left + pitch_x - EDGE_MARGIN
    bottom = top + pitch_y - EDGE_MARGIN
    found = []
    for obj in list(page.chars) + list(page.lines) + list(page.images) + list(page.rects):
        if (left - EDGE_MARGIN <= obj["x0"] < right
                and top - EDGE_MARGIN <= obj["top"] < bottom
                and obj["x1"] <= right):
            found.append(obj)
    return found


def _content_box(objects):
    """Tight bounding box, in pdfplumber's top-down coordinates."""
    if not objects:
        return None
    return (min(o["x0"] for o in objects), min(o["top"] for o in objects),
            max(o["x1"] for o in objects), max(o["bottom"] for o in objects))


def _pad_box(page, box, pad=PAD_MM * MM):
    """Grow a content box by pad on every side, without swallowing a neighbour.

    Each side expands independently and stops just short of whatever is next
    to it, so a tight grid keeps its separation while a normal one gets the
    full margin.
    """
    x0, top, x1, bottom = box
    others = []
    for obj in list(page.chars) + list(page.lines) + list(page.images) + list(page.rects):
        # Anything already inside the box is part of this barcode, not a
        # neighbour, so it cannot limit the padding.
        if (obj["x0"] >= x0 - 0.1 and obj["x1"] <= x1 + 0.1
                and obj["top"] >= top - 0.1 and obj["bottom"] <= bottom + 0.1):
            continue
        others.append(obj)

    gap = 0.1
    left = x0 - pad
    right = x1 + pad
    up = top - pad
    down = bottom + pad

    for obj in others:
        # Only things beside the box can limit sideways growth, and only
        # things above or below it can limit vertical growth.
        if obj["bottom"] > top and obj["top"] < bottom:
            if obj["x1"] <= x0:
                left = max(left, obj["x1"] + gap)
            if obj["x0"] >= x1:
                right = min(right, obj["x0"] - gap)
        if obj["x1"] > x0 and obj["x0"] < x1:
            if obj["bottom"] <= top:
                up = max(up, obj["bottom"] + gap)
            if obj["top"] >= bottom:
                down = min(down, obj["top"] - gap)

    return (min(left, x0), min(up, top), max(right, x1), max(down, bottom))


def ink_in_rect(path, page_number, rect):
    """Tighten a hand-drawn rectangle onto the artwork inside it.

    rect is (x0, top, x1, bottom) in PDF points, measured from the top-left
    of the page - the same way the preview is drawn. Returns the padded
    content box, or None when the rectangle is empty.
    """
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[page_number - 1]
        x0, top, x1, bottom = rect
        inside = [o for o in (list(page.chars) + list(page.lines)
                              + list(page.images) + list(page.rects))
                  if o["x0"] >= x0 and o["x1"] <= x1
                  and o["top"] >= top and o["bottom"] <= bottom]
        box = _content_box(inside)
        if box is None:
            return None
        return _pad_box(page, box)


def _read_heading(page, grid):
    """Pull the article details out of a summary cell, if the page has one.

    Returns a dict, or None when every grid slot holds a barcode.
    """
    if not grid:
        return None
    left, top = grid["x"][0], grid["y"][0]
    # A summary cell is a grid slot with no Data Matrix in it.
    has_image = any(abs(im["x0"] - left) < CLUSTER_TOLERANCE
                    and abs(im["top"] - top) < CLUSTER_TOLERANCE
                    for im in page.images)
    if has_image:
        return None

    # The heading text starts a little above and to the left of where the
    # Data Matrix would have been, so the window here is deliberately loose.
    words = [w for w in page.extract_words()
             if left - HEADING_MARGIN <= w["x0"] < left + grid["pitch_x"]
             and top - HEADING_MARGIN <= w["top"] < top + grid["pitch_y"]]
    text = " ".join(w["text"] for w in words)

    def grab(pattern):
        match = re.search(pattern, text)
        return match.group(1).strip() if match else ""

    # The description sits on its own line with no field label in front of it.
    # Some descriptions contain spaces ("DECO_24.25_HH_FLAG 3D_ROBIN"), so it
    # has to be read a whole line at a time rather than word by word.
    lines = {}
    for word in words:
        key = round(word["top"] / 4.0)
        lines.setdefault(key, []).append(word)

    description = ""
    for key in sorted(lines):
        row = sorted(lines[key], key=lambda w: w["x0"])
        line = " ".join(w["text"] for w in row).strip()
        if re.match(r"(Article|Quantity|OEM|Order|Date)\b", line):
            continue
        if len(line) > len(description):
            description = line

    return {
        "article": grab(r"Article:\s*(\S+)"),
        "quantity": grab(r"Quantity:\s*(\S+)"),
        "date": grab(r"Date:\s*(\S+)"),
        "description": description,
    }


def scan(path):
    """Describe a barcode sheet, page by page.

    Returns a list of dicts, one per page:
        page          1-based page number
        article       article number this page carries
        description   product description
        quantity      quantity printed on the blocks
        date          date on the sheet
        count         how many barcode blocks the page holds
        is_new        True when this page starts a new article
    """
    if not os.path.exists(path):
        raise SheetError(f"No such file: {path}")

    pages = []
    carried = {"article": "", "description": "", "quantity": "", "date": ""}

    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            grid = _grid_of(page)
            if grid is None:
                continue
            heading = _read_heading(page, grid)
            if heading and heading["article"]:
                carried = heading
            pages.append({
                "page": index,
                "count": len(page.images),
                "is_new": bool(heading and heading["article"]),
                **carried,
            })

    if not pages:
        raise SheetError(
            "This PDF does not look like a barcode sheet - no barcode blocks "
            "were found in it.")
    return pages


# ---------------------------------------------------------------------------
# extracting
# ---------------------------------------------------------------------------

def extract(path, page_number, out_path, cell=None, trim=True, box=None):
    """Crop one barcode block out of a sheet and save it as a 1-page PDF.

    page_number is 1-based. cell picks which block on that page; the default
    is the first real barcode, skipping the summary cell when there is one.
    Every block on a page is identical, so the default is nearly always right.

    Pass box to crop a rectangle chosen by hand instead of letting the grid
    detection find one. It is (x0, top, x1, bottom) in PDF points from the
    top-left of the page, and is used exactly as given.
    """
    if box is not None:
        with pdfplumber.open(path) as pdf:
            if not 1 <= page_number <= len(pdf.pages):
                raise SheetError(f"Page {page_number} is not in this file.")
            height = pdf.pages[page_number - 1].height
        return _write_crop(path, page_number, box, height, out_path, trim)

    with pdfplumber.open(path) as pdf:
        if not 1 <= page_number <= len(pdf.pages):
            raise SheetError(f"Page {page_number} is not in this file.")
        page = pdf.pages[page_number - 1]
        grid = _grid_of(page)
        if grid is None:
            raise SheetError(f"Page {page_number} has no barcodes on it.")

        slots = [(x, y) for y in grid["y"] for x in grid["x"]]
        # Keep only the slots that actually hold a Data Matrix.
        real = [(x, y) for x, y in slots
                if any(abs(im["x0"] - x) < CLUSTER_TOLERANCE
                       and abs(im["top"] - y) < CLUSTER_TOLERANCE
                       for im in page.images)]
        if not real:
            raise SheetError(f"Page {page_number} has no barcodes on it.")

        index = 0 if cell is None else max(0, min(cell, len(real) - 1))
        left, top = real[index]

        objects = _cell_objects(page, left, top, grid["pitch_x"], grid["pitch_y"])
        content = _content_box(objects)
        if content is None:
            raise SheetError(f"Could not read the barcode on page {page_number}.")
        content = _pad_box(page, content)
        height = page.height

    return _write_crop(path, page_number, content, height, out_path, trim)


def _write_crop(path, page_number, content, height, out_path, trim):
    x0, top0, x1, bottom0 = content
    # pdfplumber measures from the top of the page, PDF itself from the bottom.
    crop = PdfArray([x0, height - bottom0, x1, height - top0])

    source = PdfReader(path)
    target = source.pages[page_number - 1]
    target.MediaBox = crop
    target.CropBox = crop

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    writer = PdfWriter()
    writer.addpage(target)
    writer.trailer.Info = PdfDict(Keywords=CROP_TAG.format(PAD_MM))
    writer.write(out_path)

    if trim:
        # Cropping alone leaves the rest of the sheet in the file, drawn and
        # then clipped away. Strip it: verified to be pixel-identical output
        # at 600 dpi, at roughly a quarter of the size.
        try:
            trim_to_box(out_path, [float(v) for v in crop])
        except Exception:
            # A sheet we cannot trim still works, it is just heavier - and
            # because the trim is written to one side first, the untrimmed
            # crop is still sitting there intact.
            for leftover in (out_path + ".partial",):
                if os.path.exists(leftover):
                    try:
                        os.remove(leftover)
                    except OSError:
                        pass
    return out_path


def suggested_name(entry, source_path, page=None, manual=False):
    """A filename that says exactly which barcode this is.

    Naming on the article number alone was wrong: the same article can arrive
    on different pages or in different documents carrying different Data
    Matrix payloads, and two of those would have collided under one filename.
    Article plus source document plus page can't collide.
    """
    article = re.sub(r"[^A-Za-z0-9]", "", entry.get("article", "")) or "barcode"
    stem = re.sub(r"[^A-Za-z0-9]+", "",
                  os.path.splitext(os.path.basename(source_path))[0])[:24] or "sheet"
    page = page if page is not None else entry.get("page", 0)
    tail = "_crop" if manual else ""
    return f"barcode_{article}_{stem}_p{page}{tail}.pdf"


def content_hash(path):
    """Fingerprint of a file's bytes, for spotting a barcode we already have."""
    import hashlib
    with open(path, "rb") as handle:
        return hashlib.sha1(handle.read()).hexdigest()[:12]


# ---------------------------------------------------------------------------
# trimming
# ---------------------------------------------------------------------------
#
# Cropping a page only changes the visible window - the drawing instructions
# for all the other blocks on that sheet are still in the file, clipped away
# but re-executed every time the barcode is placed on a label. On a big job
# that is tens of thousands of wasted operations, which slows viewers down
# and gives print RIPs indigestion.
#
# The sheets have a very regular shape: each piece of artwork sits in its own
# "q ... cm ... Q" or "BT ... Tm ... ET" block, positioned absolutely. That
# makes it safe to walk the instructions and drop whole blocks that land
# outside the crop, keeping every state-setting instruction untouched.

TRIM_MARGIN = 3.0


def _block_positions(tokens):
    """Absolute positions touched by a buffered block."""
    spots = []
    for operands, operator in tokens:
        name = str(operator)
        if name in ("cm", "Tm") and len(operands) >= 6:
            spots.append((float(operands[4]), float(operands[5])))
    return spots


def trim_to_box(path, box, out_path=None):
    """Strip drawing instructions that fall outside box (x0, y0, x1, y1)."""
    import pikepdf
    from pikepdf import Operator, parse_content_stream, unparse_content_stream

    x0, y0, x1, y1 = [float(v) for v in box]
    x0 -= TRIM_MARGIN; y0 -= TRIM_MARGIN
    x1 += TRIM_MARGIN; y1 += TRIM_MARGIN

    def inside(spots):
        # An empty block has nothing to place, so it cannot be positioned
        # outside the crop either - keep it and let the clip decide.
        if not spots:
            return True
        return any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in spots)

    pdf = pikepdf.open(path, allow_overwriting_input=True)
    page = pdf.pages[0]

    kept, buffer, depth, in_text = [], [], 0, False
    for operands, operator in parse_content_stream(page):
        name = str(operator)

        if in_text:
            buffer.append((operands, operator))
            if name == "ET":
                if inside(_block_positions(buffer)):
                    kept.extend(buffer)
                buffer, in_text = [], False
            continue

        if depth:
            buffer.append((operands, operator))
            if name == "q":
                depth += 1
            elif name == "Q":
                depth -= 1
                if depth == 0:
                    if inside(_block_positions(buffer)):
                        kept.extend(buffer)
                    buffer = []
            continue

        if name == "q":
            buffer, depth = [(operands, operator)], 1
        elif name == "BT":
            buffer, in_text = [(operands, operator)], True
        else:
            kept.append((operands, operator))

    kept.extend(buffer)          # anything left unclosed goes back verbatim
    page.Contents = pdf.make_stream(unparse_content_stream(kept))
    with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
        pass
    pdf.docinfo["/Keywords"] = CROP_TAG.format(PAD_MM)

    # Written to one side and moved into place only once it is complete.
    # Trimming usually saves over the very file it just read, and a failure
    # part way through a direct save would leave a half-written barcode
    # behind with the original already gone.
    target = out_path or path
    scratch = target + ".partial"
    try:
        # deterministic_id makes the output depend only on its contents.
        # Without it every save gets a random document ID, and two
        # extractions of the same barcode would look like different files.
        pdf.save(scratch, deterministic_id=True)
    finally:
        pdf.close()

    os.replace(scratch, target)
    return target


# The 14 fonts every PDF reader and RIP is required to provide. A file that
# leaves these out is not missing anything.
STANDARD_FONTS = {
    "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
    "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique",
    "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
    "Symbol", "ZapfDingbats",
}


def unembedded_fonts(path):
    """Font names the file refers to but does not carry.

    The 14 standard PDF fonts are excluded: every reader and print RIP is
    required to have those, so leaving them out is not a fault. What is left
    is a genuine problem worth warning someone about before they send a job
    to a printer.
    """
    import pikepdf
    missing = set()
    with pikepdf.open(path) as pdf:
        for page in pdf.pages:
            fonts = page.get("/Resources", {}).get("/Font", {})
            for font in fonts.values():
                descriptor = font.get("/FontDescriptor")
                if descriptor is None and "/DescendantFonts" in font:
                    descriptor = font.DescendantFonts[0].get("/FontDescriptor")
                name = str(font.get("/BaseFont", "?")).lstrip("/")
                if name.split("+")[-1] in STANDARD_FONTS:
                    continue
                if descriptor is None or not any(
                        k in descriptor for k in
                        ("/FontFile", "/FontFile2", "/FontFile3")):
                    missing.add(name)
    return sorted(missing)


# ---------------------------------------------------------------------------
# reading the Data Matrix
# ---------------------------------------------------------------------------
#
# The square code carries more than the label shows: article, EAN, quantity
# and a destination code. Two labels with the same article number can differ
# only in there. Decoding it lets the picker say so, instead of asking the
# PM to trust a page number.

def decode_datamatrix(path):
    """The Data Matrix payload of a cropped barcode PDF, or None.

    Needs zxing-cpp. Without it, or if the code will not read, returns None
    and the app carries on - decoding is a convenience, never a gate.
    """
    try:
        import zxingcpp
        import pikepdf
        from PIL import Image
    except ImportError:
        return None
    try:
        with pikepdf.open(path) as pdf:
            page = pdf.pages[0]
            xobjects = page.Resources.get("/XObject", {})
            for name, xo in xobjects.items():
                if xo.get("/Subtype") != "/Image":
                    continue
                image = pikepdf.PdfImage(xo).as_pil_image().convert("L")
                # a few pixels per module helps the decoder find the grid
                big = image.resize((image.width * 4, image.height * 4), Image.NEAREST)
                for hit in zxingcpp.read_barcodes(big):
                    if hit.format.name == "DataMatrix" and hit.text:
                        return hit.text
    except Exception:
        return None
    return None


def describe_payload(text):
    """Pull the readable bits out of a client Data Matrix payload.

    Their payload is a fixed 72-character field. Read from the EAN outwards,
    since that is the one part with a recognisable shape:
        12-17   article number
        18-40   quantity, zero-padded on the left
        41-53   EAN-13
        59-63   destination code (10EDI, 10S00, ...)
    Anything that is not that shape is handed back as-is.
    """
    import re
    if not text:
        return {}
    text = text.strip()
    m = re.match(r"^0{12}(\d{6})(0*\d+?)(4\d{12})0{5}([A-Z0-9]{5})0+$", text) if len(text) == 72 else None
    if not m:
        return {"raw": text}
    return {"article": m.group(1),
            "quantity": str(int(m.group(2))),
            "ean": m.group(3),
            "destination": m.group(4),
            "raw": text}
