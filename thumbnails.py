"""
thumbnails.py  --  small pictures of what a paper layout or a label design is.

Names like "A4 8-as matrica" and "si_a6_landscape" mean something to whoever
wrote them and nothing to anyone else. A picture does: a page with eight
cells drawn on it, or a label with a big block top-left and a barcode
bottom-right, is recognisable at a glance.

These are wireframes, not renders - the shape of the thing, drawn from the
JSON alone. That makes them instant, needs no fonts or sample data, and
means every template looks like itself rather than like whatever happened
to be in the sample spreadsheet.
"""

import os

from PIL import Image, ImageDraw

PAPER = (255, 255, 255)
PAPER_EDGE = (90, 90, 90)
CELL_FILL = (238, 244, 232)
CELL_EDGE = (110, 150, 80)
LABEL_EDGE = (60, 60, 60)
RULE = (40, 40, 40)
TEXT_BAR = (70, 70, 70)
IMAGE_FILL = (214, 214, 214)
IMAGE_EDGE = (150, 150, 150)
BARCODE_INK = (50, 50, 50)
BACKGROUND = (0, 0, 0, 0)


def cmyk_to_rgb(cmyk):
    try:
        c, m, y, k = [float(v) / 100.0 for v in cmyk]
    except (TypeError, ValueError):
        return (200, 200, 200)
    return (round(255 * (1 - c) * (1 - k)),
            round(255 * (1 - m) * (1 - k)),
            round(255 * (1 - y) * (1 - k)))


def _fit(width_mm, height_mm, box, margin=6):
    """Scale and offset so a width x height thing fills the box, centred."""
    avail_w, avail_h = box - 2 * margin, box - 2 * margin
    scale = min(avail_w / width_mm, avail_h / height_mm)
    w, h = width_mm * scale, height_mm * scale
    return scale, (box - w) / 2, (box - h) / 2


# ---------------------------------------------------------------------------
# paper layouts
# ---------------------------------------------------------------------------

def sheet_thumbnail(sheet, box=140):
    """The page with its cells drawn on it."""
    image = Image.new("RGBA", (box, box), BACKGROUND)
    draw = ImageDraw.Draw(image)

    pw, ph = float(sheet["page_width"]), float(sheet["page_height"])
    scale, ox, oy = _fit(pw, ph, box)

    def pt(x_mm, y_mm):
        return (ox + x_mm * scale, oy + y_mm * scale)

    draw.rectangle([pt(0, 0), pt(pw, ph)], fill=PAPER, outline=PAPER_EDGE)

    lw, lh = float(sheet["label_width"]), float(sheet["label_height"])
    gx, gy = float(sheet.get("gap_x", 0) or 0), float(sheet.get("gap_y", 0) or 0)
    mx, my = float(sheet.get("margin_left", 0) or 0), float(sheet.get("margin_top", 0) or 0)
    for r in range(int(sheet["rows"])):
        for c in range(int(sheet["columns"])):
            x = mx + c * (lw + gx)
            y = my + r * (lh + gy)
            draw.rectangle([pt(x, y), pt(x + lw, y + lh)],
                           fill=CELL_FILL, outline=CELL_EDGE)
    return image


# ---------------------------------------------------------------------------
# label designs
# ---------------------------------------------------------------------------

def _draw_element(draw, el, pt, scale):
    kind = el.get("type")
    if kind == "rect":
        if el.get("fills") and el.get("choices"):
            # a switchable block: sketch it in its default (first) look
            spec = el["fills"].get(el["choices"][0], [0, 0, 0, 0])
        else:
            spec = el.get("default_color") or [0, 0, 0, 0]
        colour = cmyk_to_rgb(spec)
        draw.rectangle([pt(el["x"], el["y"]),
                        pt(el["x"] + el["w"], el["y"] + el["h"])], fill=colour)
    elif kind == "image":
        x0, y0 = pt(el["x"], el["y"])
        x1, y1 = pt(el["x"] + el["w"], el["y"] + el["h"])
        draw.rectangle([x0, y0, x1, y1], fill=IMAGE_FILL, outline=IMAGE_EDGE)
        # a little mountain-and-sun, the universal "picture goes here"
        w, h = x1 - x0, y1 - y0
        if w > 14 and h > 14:
            draw.polygon([(x0 + w * 0.15, y1 - h * 0.2), (x0 + w * 0.4, y0 + h * 0.45),
                          (x0 + w * 0.55, y1 - h * 0.35), (x0 + w * 0.68, y0 + h * 0.55),
                          (x1 - w * 0.15, y1 - h * 0.2)], fill=IMAGE_EDGE)
            r = max(min(w, h) * 0.07, 1.5)
            cx, cy = x0 + w * 0.72, y0 + h * 0.28
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=IMAGE_EDGE)
    elif kind == "vector":
        x0, y0 = pt(el["x"], el["y"])
        x1, y1 = pt(el["x"] + el["w"], el["y"] + el["h"])
        w, h = x1 - x0, y1 - y0
        if w > 60 and h > 45:
            # Big enough to be the whole label: this takes a picture or a
            # barcode, so show a picture with a barcode strip under it.
            draw.rectangle([x0, y0, x1, y1], fill=IMAGE_FILL, outline=IMAGE_EDGE)
            top = y0 + h * 0.08
            bottom = y0 + h * 0.6
            draw.polygon([(x0 + w * 0.15, bottom), (x0 + w * 0.4, top + (bottom - top) * 0.3),
                          (x0 + w * 0.55, bottom - (bottom - top) * 0.25),
                          (x0 + w * 0.68, top + (bottom - top) * 0.45),
                          (x1 - w * 0.15, bottom)], fill=IMAGE_EDGE)
            r = max(min(w, h) * 0.05, 1.5)
            cx, cy = x0 + w * 0.72, top + (bottom - top) * 0.25
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=IMAGE_EDGE)
            x, y_top, bar_bottom = x0 + w * 0.2, y0 + h * 0.7, y1 - h * 0.1
            widths = [1, 2, 1, 1, 2, 1, 2, 2, 1, 1, 2, 1, 1, 2, 1, 2, 1, 1, 2, 1]
            i = 0
            while x < x1 - w * 0.2:
                bw = widths[i % len(widths)]
                if i % 2 == 0:
                    draw.rectangle([x, y_top, x + bw, bar_bottom], fill=BARCODE_INK)
                x += bw + 1
                i += 1
            return
        draw.rectangle([x0, y0, x1, y1], fill=PAPER, outline=IMAGE_EDGE)
        # barcode stripes across the top two thirds
        x, bar_bottom = x0 + 2, y0 + (y1 - y0) * 0.65
        widths = [1, 2, 1, 1, 2, 1, 2, 2, 1, 1, 2, 1, 1, 2, 1, 2, 1, 1, 2, 1]
        i = 0
        while x < x1 - 2:
            w = widths[i % len(widths)]
            if i % 2 == 0:
                draw.rectangle([x, y0 + 2, x + w, bar_bottom], fill=BARCODE_INK)
            x += w + 1
            i += 1
    elif kind in ("text", "text_block"):
        bar = TEXT_BAR
        if el.get("colors") and el.get("color_by"):
            # text on a switchable block: same default look as the block
            first = list(el["colors"].keys())[0]
            bar = cmyk_to_rgb(el["colors"][first])
        size_mm = float(el.get("size", 10)) * 0.3528
        baseline = float(el.get("baseline_y",
                                float(el.get("top_y", 0)) + size_mm * 0.668))
        anchor = float(el.get("anchor_x", 0))
        width_mm = float(el.get("max_width", size_mm * 4))
        lines = 2 if kind == "text_block" else 1
        leading = float(el.get("leading", size_mm * 1.2))
        align = el.get("align", "left")
        # a bar roughly the cap height, sitting on the baseline
        cap = size_mm * 0.7
        for n in range(lines):
            y1_mm = baseline + n * leading
            y0_mm = y1_mm - cap
            span = width_mm * (0.9 if n == 0 else 0.7)
            if align == "center":
                x0_mm, x1_mm = anchor - span / 2, anchor + span / 2
            elif align == "right":
                x0_mm, x1_mm = anchor - span, anchor
            else:
                x0_mm, x1_mm = anchor, anchor + span
            draw.rectangle([pt(x0_mm, y0_mm), pt(x1_mm, y1_mm)], fill=bar)


HIGHLIGHT = (140, 198, 63)
HIGHLIGHT_FILL = (140, 198, 63, 70)
BADGE = (0, 104, 55)


def element_bounds(el):
    """The area an element occupies, (x0, y0, x1, y1) in mm, or None.

    Boxes are their boxes. Text has no box in the template, so its footprint
    is worked out the same way the sketch draws it: from the anchor, the
    alignment, the size and the width it is allowed.
    """
    kind = el.get("type")
    if kind in ("rect", "image", "vector"):
        return (float(el["x"]), float(el["y"]),
                float(el["x"]) + float(el["w"]), float(el["y"]) + float(el["h"]))
    if kind in ("text", "text_block"):
        size_mm = float(el.get("size", 10)) * 0.3528
        cap = size_mm * 0.668
        if el.get("valign") == "center" and "box_y" in el:
            y0, y1 = float(el["box_y"]), float(el["box_y"]) + float(el["box_h"])
        else:
            baseline = float(el.get("baseline_y", float(el.get("top_y", 0)) + cap))
            lines = int(el.get("max_lines", 2 if kind == "text_block" else 1))
            leading = float(el.get("leading", size_mm * 1.2))
            y0, y1 = baseline - cap, baseline + (lines - 1) * leading + size_mm * 0.25
        width = float(el.get("max_width", size_mm * 4))
        anchor = float(el.get("anchor_x", 0))
        align = el.get("align", "left")
        if align == "center":
            x0, x1 = anchor - width / 2, anchor + width / 2
        elif align == "right":
            x0, x1 = anchor - width, anchor
        else:
            x0, x1 = anchor, anchor + width
        return (x0, y0, x1, y1)
    return None


def _badge_font(size):
    from PIL import ImageFont
    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("acumin-pro-extra-condensed-bold.ttf",):
        path = os.path.join(here, "fonts", name)
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _column_of(el):
    src = el.get("source", "")
    if src == "user_color":
        return "__colour__"          # the user-coloured block, as the form knows it
    return src.split(":", 1)[1] if src.startswith("column:") else None


def _tint(image, template, highlight, pt, fill=HIGHLIGHT_FILL):
    """Outline and tint the element(s) of one column, over everything."""
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for el in template.get("elements", []):
        if _column_of(el) != highlight:
            continue
        b = element_bounds(el)
        if not b:
            continue
        pad = 2
        x0, y0 = pt(b[0], b[1]); x1, y1 = pt(b[2], b[3])
        odraw.rectangle([x0 - pad, y0 - pad, x1 + pad, y1 + pad],
                        fill=fill, outline=HIGHLIGHT, width=3)
    return Image.alpha_composite(image, overlay)


def _dashed_box(draw, bounds, pt, dash=4, gap=3, colour=(120, 120, 120, 255)):
    """A one-pixel dashed rectangle round an area given in mm."""
    if not bounds:
        return
    x0, y0 = pt(bounds[0], bounds[1])
    x1, y1 = pt(bounds[2], bounds[3])
    for a, b, fixed, horizontal in ((x0, x1, y0, True), (x0, x1, y1, True),
                                    (y0, y1, x0, False), (y0, y1, x1, False)):
        pos = a
        while pos < b:
            end = min(pos + dash, b)
            draw.line([(pos, fixed), (end, fixed)] if horizontal else [(fixed, pos), (fixed, end)],
                      fill=colour, width=1)
            pos += dash + gap


def live_preview(template, real, placeholders, highlight=None, box=140):
    """The label as it will print, with the active field outlined.

    real          a PIL image of the label exactly as the renderer drew it
    placeholders  template elements with nothing in them yet (no picture, no
                  text); they are sketched in grey over the real thing, so
                  an empty barcode box is still a visible box
    highlight     a column key to outline, as in template_thumbnail
    """
    image = Image.new("RGBA", (box, box), BACKGROUND)
    dw = float(template.get("design_width", 100) or 100)
    dh = float(template.get("design_height", 70) or 70)
    scale, ox, oy = _fit(dw, dh, box)
    w, h = max(int(round(dw * scale)), 1), max(int(round(dh * scale)), 1)
    image.paste(real.convert("RGBA").resize((w, h), Image.LANCZOS),
                (int(round(ox)), int(round(oy))))
    draw = ImageDraw.Draw(image)

    def pt(x_mm, y_mm):
        return (ox + float(x_mm) * scale, oy + float(y_mm) * scale)

    for el in placeholders:
        try:
            if el.get("type") in ("text", "text_block"):
                # An empty text prints nothing, so it must not look like
                # something: a thin dashed outline of where it will go.
                _dashed_box(draw, element_bounds(el), pt)
            else:
                _draw_element(draw, el, pt, scale)      # empty picture/barcode: the grey box
        except (KeyError, TypeError, ValueError):
            continue
    draw.rectangle([pt(0, 0), pt(dw, dh)], outline=LABEL_EDGE)
    if highlight:
        image = _tint(image, template, highlight, pt, fill=(140, 198, 63, 18))   # barely a tint: the text must stay readable
    return image


def template_thumbnail(template, box=140, highlight=None, numbers=None):
    """The label with its parts sketched in.

    highlight  a column key; that element is outlined and tinted
    numbers    {column key: n}; each such element gets a numbered badge, so
               the picture and a form's fields can refer to each other
    """
    """The label with its parts sketched in."""
    image = Image.new("RGBA", (box, box), BACKGROUND)
    draw = ImageDraw.Draw(image)

    dw = float(template.get("design_width", 100) or 100)
    dh = float(template.get("design_height", 70) or 70)
    scale, ox, oy = _fit(dw, dh, box)

    def pt(x_mm, y_mm):
        return (ox + float(x_mm) * scale, oy + float(y_mm) * scale)

    draw.rectangle([pt(0, 0), pt(dw, dh)], fill=PAPER, outline=LABEL_EDGE)

    # rects go under everything, as on the real label
    ordered = sorted(template.get("elements", []),
                     key=lambda e: 0 if e.get("type") == "rect" else 1)
    for el in ordered:
        try:
            _draw_element(draw, el, pt, scale)
        except (KeyError, TypeError, ValueError):
            continue        # a sketch of a broken template is still a sketch

    for rule in template.get("rules", []):
        try:
            draw.line([pt(rule["x1"], rule["y1"]), pt(rule["x2"], rule["y2"])],
                      fill=RULE, width=1)
        except (KeyError, TypeError):
            continue

    def column_of(el):
        src = el.get("source", "")
        if src == "user_color":
            return "__colour__"          # the user-coloured block, as the form knows it
        return src.split(":", 1)[1] if src.startswith("column:") else None

    # tint and outline the element being edited
    if highlight:
        image = _tint(image, template, highlight, pt)
        draw = ImageDraw.Draw(image)

    # number badges, one per field
    if numbers:
        radius = max(int(box * 0.055), 7)
        font = _badge_font(int(radius * 1.6))
        placed = []
        for el in template.get("elements", []):
            key = column_of(el)
            if key not in numbers:
                continue
            b = element_bounds(el)
            if not b:
                continue
            cx, cy = pt(b[0], b[1])
            cx += radius; cy += radius
            # two fields sharing a corner (a switchable block and its text)
            # would stack; slide the later one along until it is clear
            while any(abs(cx - px) < 2 * radius and abs(cy - py) < 2 * radius
                      for px, py in placed):
                cx += 2 * radius + 2
            placed.append((cx, cy))
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                         fill=BADGE, outline=(255, 255, 255), width=1)
            label = str(numbers[key])
            tw = draw.textlength(label, font=font)
            draw.text((cx - tw / 2, cy - radius * 0.85), label, fill=(255, 255, 255), font=font)
    return image


def greyed(image):
    """A washed-out copy, for things that cannot be chosen right now."""
    faded = image.convert("LA").convert("RGBA")
    alpha = faded.split()[3].point(lambda a: int(a * 0.35))
    faded.putalpha(alpha)
    return faded
