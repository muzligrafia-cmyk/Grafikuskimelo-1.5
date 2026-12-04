"""
editor_model.py  --  what a design is to the editor, and how it becomes a template.

The editor thinks in boxes split into boxes. A design is a tree: the label
is a box; a box is either a cell (holds one thing) or a split (holds boxes
side by side, or one above another, each with a share of the space). That
is not a spreadsheet: splitting one column's cells does nothing to the
column next door.

The label maker thinks in absolute millimetres. compile() walks the tree,
works out where every cell lands, and writes the elements and rules the
label maker reads. The tree itself is saved alongside them under "editor",
so the editor can open the file again and carry on.
"""

import copy
import json
import os
import re

PT_MM = 25.4 / 72.0
CAP = 0.668                      # Acumin's cap height, as a share of the em

K = [0, 0, 0, 100]
W = [0, 0, 0, 0]
YELLOW = [0, 0, 100, 0]
STYLES = ["Black background", "White background"]

CELL_TYPES = ["empty", "text", "multiline", "static", "image", "artwork", "barcode"]
FONTS = {"bold": "acumin_display", "regular": "acumin_text"}
BARCODE_MIN_WIDTH = 34.572

DEFAULTS = {
    "padding": 1.0,              # mm inside every cell, unless a cell says otherwise
    "size_cap": None,            # pt; None means let the cell decide
    "clearance": 0.0,
}

PEN_WIDTHS = {"0.25 pt": 0.25, "0.5 pt": 0.5, "1 pt": 1.0}


# ---------------------------------------------------------------------------
# building blocks
# ---------------------------------------------------------------------------

def new_cell():
    return {
        "kind": "cell",
        "type": "empty",
        "name": "",                # what the PM sees
        "text": "",                # for static
        "font": "bold",
        "halign": "center",
        "valign": "center",
        "style": "none",           # none | switch | colour
        "switch_default": STYLES[0],
        "style_key": None,         # column name for the switch; None = made from the field name
        "lines": 2,                # multiline only
        "padding": None,           # None = template default; a number; or [top, right, bottom, left]
        "size_cap": None,
    }


def new_split(direction, count):
    """A box cut into `count` equal pieces, across ("h") or down ("v")."""
    return {
        "kind": "split",
        "dir": direction,
        "sizes": [1.0 / count] * count,
        "children": [new_cell() for _ in range(count)],
        # one border per gap between children: None = not drawn
        "borders": [None] * (count - 1),
    }


def new_design(width, height, name=""):
    return {
        "name": name,
        "id": slug(name) if name else "",
        "width": float(width),
        "height": float(height),
        "padding": DEFAULTS["padding"],
        "size_cap": DEFAULTS["size_cap"],
        "clearance": DEFAULTS["clearance"],
        "root": new_cell(),
    }


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "_", strip_accents(name).lower()).strip("_")
    return s or "field"


def strip_accents(text):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


# ---------------------------------------------------------------------------
# walking the tree
# ---------------------------------------------------------------------------

def layout(design):
    """Every node with its box in mm: yields (path, node, (x, y, w, h))."""
    def walk(node, path, x, y, w, h):
        yield path, node, (x, y, w, h)
        if node["kind"] != "split":
            return
        along = w if node["dir"] == "h" else h
        offset = 0.0
        for i, (child, share) in enumerate(zip(node["children"], node["sizes"])):
            size = along * share
            if node["dir"] == "h":
                yield from walk(child, path + (i,), x + offset, y, size, h)
            else:
                yield from walk(child, path + (i,), x, y + offset, w, size)
            offset += size
    yield from walk(design["root"], (), 0.0, 0.0, design["width"], design["height"])


def node_at(design, path):
    node = design["root"]
    for i in path:
        node = node["children"][i]
    return node


def parent_of(design, path):
    return (node_at(design, path[:-1]), path[-1]) if path else (None, None)


def cells(design):
    return [(p, n, box) for p, n, box in layout(design) if n["kind"] == "cell"]


def boundaries(design):
    """Every gap between two siblings: (path_of_split, index, x0, y0, x1, y1)
    as a line in mm, plus the split's direction."""
    out = []
    for path, node, (x, y, w, h) in layout(design):
        if node["kind"] != "split":
            continue
        along = w if node["dir"] == "h" else h
        offset = 0.0
        for i in range(len(node["children"]) - 1):
            offset += along * node["sizes"][i]
            if node["dir"] == "h":
                out.append((path, i, x + offset, y, x + offset, y + h, "h"))
            else:
                out.append((path, i, x, y + offset, x + w, y + offset, "v"))
    return out


# ---------------------------------------------------------------------------
# editing
# ---------------------------------------------------------------------------

def split_node(design, path, direction, count):
    """Turn a cell into a split, or add pieces to a split of the same direction."""
    node = node_at(design, path)
    if node["kind"] == "split" and node["dir"] == direction:
        return
    new = new_split(direction, count)
    if node["kind"] == "cell":
        # the cell's settings carry into its first piece
        new["children"][0] = copy.deepcopy(node)
    else:
        new["children"][0] = copy.deepcopy(node)
    _replace(design, path, new)


def _replace(design, path, new):
    if not path:
        design["root"] = new
    else:
        parent, index = parent_of(design, path)
        parent["children"][index] = new


def delete_nodes(design, paths):
    """Remove pieces from their splits, giving their space to the siblings.
    A split left with one piece collapses into that piece."""
    for path in sorted(paths, key=lambda p: (len(p), p), reverse=True):
        if not path:
            continue
        parent, index = parent_of(design, path)
        if len(parent["children"]) <= 1:
            continue
        gone = parent["sizes"].pop(index)
        parent["children"].pop(index)
        if index < len(parent["borders"]):
            parent["borders"].pop(index)
        elif parent["borders"]:
            parent["borders"].pop()
        total = sum(parent["sizes"]) or 1.0
        parent["sizes"] = [s / total for s in parent["sizes"]]
        if len(parent["children"]) == 1:
            _replace(design, path[:-1], parent["children"][0])


def duplicate_nodes(design, paths):
    """Copy each piece in place, right after itself, sharing the space."""
    for path in sorted(paths, key=lambda p: (len(p), p), reverse=True):
        if not path:
            continue
        parent, index = parent_of(design, path)
        twin = copy.deepcopy(parent["children"][index])
        if twin["kind"] == "cell":
            twin["name"] = ""            # a copy needs its own field name
        share = parent["sizes"][index] / 2.0
        parent["sizes"][index] = share
        parent["sizes"].insert(index + 1, share)
        parent["children"].insert(index + 1, twin)
        parent["borders"].insert(index, None)


def merge_nodes(design, paths):
    """Join neighbouring pieces of one cut into a single cell.

    The pieces must sit side by side in the same split - cells in different
    columns belong to different cuts and cannot be joined without rebuilding
    the tree. The first piece keeps its settings; the others' space is added
    to it. Returns the merged cell's path, or None with a reason.
    """
    paths = sorted(set(paths))
    if len(paths) < 2:
        return None, "select at least two cells"
    parents = {p[:-1] for p in paths}
    if len(parents) != 1 or not paths[0]:
        return None, "different cuts"
    indices = [p[-1] for p in paths]
    if indices != list(range(indices[0], indices[-1] + 1)):
        return None, "not next to each other"
    parent, _ = parent_of(design, paths[0])
    first, last = indices[0], indices[-1]
    keeper = parent["children"][first]
    if keeper["kind"] != "cell":
        # a cut with pieces inside: keep its first cell's settings
        inner = [n for _, n, _ in _walk_node(keeper) if n["kind"] == "cell"]
        keeper = copy.deepcopy(inner[0]) if inner else new_cell()
    merged = copy.deepcopy(keeper)
    share = sum(parent["sizes"][first:last + 1])
    parent["children"][first:last + 1] = [merged]
    parent["sizes"][first:last + 1] = [share]
    parent["borders"][first:last] = []
    if len(parent["children"]) == 1:
        _replace(design, paths[0][:-1], merged)
        return paths[0][:-1], None
    return paths[0], None


def _walk_node(node, path=()):
    yield path, node, None
    if node["kind"] == "split":
        for i, c in enumerate(node["children"]):
            yield from _walk_node(c, path + (i,))


def set_share(design, path, share):
    """Give one piece a share (0..1) of its parent, siblings scaling to fit."""
    parent, index = parent_of(design, path)
    if parent is None:
        return
    share = max(0.02, min(share, 0.98))
    others = [s for i, s in enumerate(parent["sizes"]) if i != index]
    rest = sum(others) or 1.0
    scale = (1.0 - share) / rest
    parent["sizes"] = [share if i == index else s * scale
                       for i, s in enumerate(parent["sizes"])]


def set_size_mm(design, path, mm):
    """Same as set_share, but in millimetres of the parent's length."""
    parent, index = parent_of(design, path)
    if parent is None:
        return
    for p, node, (x, y, w, h) in layout(design):
        if p == path[:-1]:
            along = w if node["dir"] == "h" else h
            set_share(design, path, mm / along if along else 0.5)
            return


def move_boundary(design, split_path, index, new_offset_share):
    """Drag the gap between child index and index+1 to a new position, given
    as a share of the parent (0..1). Only those two pieces change."""
    node = node_at(design, split_path)
    before = sum(node["sizes"][:index])
    pair = node["sizes"][index] + node["sizes"][index + 1]
    left = max(0.02, min(new_offset_share - before, pair - 0.02))
    node["sizes"][index] = left
    node["sizes"][index + 1] = pair - left


def set_border(design, split_path, index, border):
    """border is None (off) or {"width": pt, "color": [c,m,y,k]}."""
    node = node_at(design, split_path)
    node["borders"][index] = border


# ---------------------------------------------------------------------------
# compiling to a label-maker template
# ---------------------------------------------------------------------------

def pad_sides(design, cell):
    """(top, right, bottom, left) padding in mm for a cell.

    A cell's own padding is None (use the label's default), one number (all
    four sides), or four values [top, right, bottom, left] where any may be
    None to mean "the default" for that side.
    """
    default = float(design["padding"])
    own = cell.get("padding")
    if own is None:
        return (default,) * 4
    if isinstance(own, (int, float)):
        return (float(own),) * 4
    return tuple(default if v is None else float(v) for v in own)


def auto_size(cell, box, design, lines=1):
    """Point size that fills the cell's height, capped if asked."""
    x, y, w, h = box
    pt, pr, pb, pl = pad_sides(design, cell)
    inner_h = max(h - pt - pb, 1.0)
    # fit `lines` lines of caps plus the gaps between them
    per_line = inner_h / (lines + 0.35 * (lines - 1))
    cap_mm = per_line * 0.72
    size = cap_mm / (CAP * PT_MM)
    cap = cell.get("size_cap") or design.get("size_cap")
    if cap:
        size = min(size, float(cap))
    return round(max(size, 6.0), 2)


def field_key(cell, used):
    base = slug(cell.get("name") or cell["type"])
    key, n = base, 2
    while key in used:
        key = f"{base}_{n}"; n += 1
    used.add(key)
    return key


def compile(design):
    """The template dict the label maker reads, with the tree tucked inside."""
    used = set()
    elements, rules = [], []
    warnings = []

    for path, cell, (x, y, w, h) in cells(design):
        kind = cell["type"]
        if kind == "empty" and cell["style"] == "none":
            continue
        pt, pr, pb, pl = pad_sides(design, cell)
        inner = (x + pl, y + pt, max(w - pl - pr, 0.5), max(h - pt - pb, 0.5))
        name = cell.get("name") or ""
        key = field_key(cell, used) if kind in ("text", "multiline", "image", "artwork", "barcode") else None
        label = name or (key.replace("_", " ").capitalize() if key else "")

        # background, if the cell has one
        style_key = None
        if cell["style"] == "switch":
            if cell.get("style_key"):
                style_key = cell["style_key"]; used.add(style_key)
            else:
                style_key = field_key({"name": (name or kind) + " style", "type": "text"}, used)
            choices = STYLES if cell["switch_default"] == STYLES[0] else STYLES[::-1]
            elements.append({"name": f"{key or slug(name) or 'block'}_block", "type": "rect",
                             "source": f"column:{style_key}", "label": (name or "Block") + " style",
                             "choices": choices, "fills": {STYLES[0]: K, STYLES[1]: W},
                             "x": x, "y": y, "w": w, "h": h})
        elif cell["style"] == "colour":
            elements.append({"name": f"{key or 'block'}_color_block", "type": "rect",
                             "source": "user_color", "default_color": YELLOW,
                             "x": x, "y": y, "w": w, "h": h})

        if kind in ("text", "multiline", "static"):
            lines = int(cell.get("lines", 2)) if kind == "multiline" else 1
            size = auto_size(cell, (x, y, w, h), design, lines)
            el = {"name": key or f"static_{len(elements)}", "type": "text_block",
                  "source": f"column:{key}" if key else f"fixed:{cell.get('text', '')}",
                  "font": FONTS[cell["font"]], "size": size, "align": cell["halign"],
                  "anchor_x": {"left": inner[0], "center": inner[0] + inner[2] / 2,
                               "right": inner[0] + inner[2]}[cell["halign"]],
                  "leading": round(size * PT_MM * 1.15, 2),
                  "valign": cell["valign"], "box_y": inner[1], "box_h": inner[3],
                  "max_width": round(inner[2], 2), "wrap": True, "max_lines": lines,
                  "min_size": 6.0, "color": K}
            if key:
                el["label"] = label
            if kind == "text" and cell.get("first_word_break"):   # old templates only; the editor no longer offers it
                el["wrap"] = False; el["split"] = "first_space"; el["overflow"] = "shrink"
                el["max_lines"] = 2
            if kind != "multiline":
                el["transform"] = "upper" if cell["font"] == "bold" else el.get("transform", None)
                if el["transform"] is None:
                    el.pop("transform")
            if style_key:
                el.pop("color")
                el["color_by"] = style_key
                el["colors"] = {STYLES[0]: W, STYLES[1]: K}
            elements.append(el)

        elif kind in ("image", "artwork", "barcode"):
            el = {"name": key, "type": "image" if kind == "image" else "vector",
                  "source": f"column:{key}", "label": label,
                  "x": inner[0], "y": inner[1], "w": inner[2], "h": inner[3],
                  "fit": "contain", "align": "center"}
            elements.append(el)
            if kind == "barcode" and inner[2] < BARCODE_MIN_WIDTH:
                warnings.append(f'"{label}": barcode area is {inner[2]:.1f} mm wide; '
                                f"scanners need {BARCODE_MIN_WIDTH} mm.")

    # borders the pen has drawn, as rules
    widths = set()
    for split_path, index, x0, y0, x1, y1, _ in boundaries(design):
        border = node_at(design, split_path)["borders"][index]
        if not border:
            continue
        rules.append({"name": f"border_{len(rules)}", "x1": round(x0, 3), "y1": round(y0, 3),
                      "x2": round(x1, 3), "y2": round(y1, 3),
                      "width": round(border["width"] * PT_MM, 3),
                      "color": border.get("color", K)})
        widths.add(border["width"])

    template = {
        "id": design["id"] or slug(design["name"]),
        "display_name": design["name"],
        "design_width": design["width"],
        "design_height": design["height"],
        "clearance": design.get("clearance", 0.0),
        "_comment": "Made in the template editor. The layout is kept under \"editor\"; "
                    "the elements and rules are generated from it on every save.",
        "rule_width": round((min(widths) if widths else 0.5) * PT_MM, 3),
        "rule_color": K,
        "rules": rules,
        "elements": elements,
        "editor": copy.deepcopy(design),
    }
    return template, warnings


# ---------------------------------------------------------------------------
# files
# ---------------------------------------------------------------------------

def load_design(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "editor" not in data:
        raise ValueError("This template was not made in the editor and has no layout to open.")
    return data["editor"]


def save_design(design, path):
    template, warnings = compile(design)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(template, f, indent=2, ensure_ascii=False)
    return warnings


def presets(sheet_dir):
    """Label sizes to start from: every paper's cell, plus the A sizes."""
    out = []
    if os.path.isdir(sheet_dir):
        for name in sorted(os.listdir(sheet_dir)):
            if not name.endswith(".json"):
                continue
            try:
                s = json.load(open(os.path.join(sheet_dir, name), encoding="utf-8"))
                out.append((f"{s['display_name']}  ({s['label_width']:g} x {s['label_height']:g})",
                            float(s["label_width"]), float(s["label_height"])))
            except Exception:
                continue
    out += [("A4  (210 x 297)", 210.0, 297.0), ("A5  (148 x 210)", 148.0, 210.0),
            ("A6  (105 x 148)", 105.0, 148.0), ("24-up universal  (64.5 x 33.8)", 64.5, 33.8),
            ("10-up universal  (105 x 56)", 105.0, 56.0)]
    return out


# ---------------------------------------------------------------------------
# merging by rectangles
# ---------------------------------------------------------------------------
#
# The tree is a convenience for editing; the truth is a set of rectangles.
# Cells that together make one rectangle can always be joined, whatever cut
# they came from - the tree just has to be rebuilt afterwards. That is done
# with guillotine cuts: find a straight line across the region that no cell
# straddles, cut there, and repeat inside each part.

EPS = 0.01


def _rect_list(design):
    rects = [(x, y, w, h, copy.deepcopy(c)) for _, c, (x, y, w, h) in cells(design)]
    lines = []
    for sp, i, x0, y0, x1, y1, _ in boundaries(design):
        spec = node_at(design, sp)["borders"][i]
        if spec:
            lines.append((x0, y0, x1, y1, spec))
    return rects, lines


def _guillotine(rects, x, y, w, h):
    """A split tree over rects, which must exactly tile (x, y, w, h)."""
    if len(rects) == 1:
        return rects[0][4]
    for direction in ("h", "v"):
        limit = x + w if direction == "h" else y + h
        edges = sorted({round(r[0] + r[2], 3) if direction == "h" else round(r[1] + r[3], 3)
                        for r in rects})
        cuts = []
        for e in edges:
            if e >= limit - EPS:
                continue
            straddled = any((r[0] + EPS < e < r[0] + r[2] - EPS) if direction == "h"
                            else (r[1] + EPS < e < r[1] + r[3] - EPS) for r in rects)
            if not straddled:
                cuts.append(e)
        if not cuts:
            continue
        start = x if direction == "h" else y
        stops = [start] + cuts + [limit]
        children, sizes = [], []
        for s, e in zip(stops, stops[1:]):
            band = [r for r in rects if (s - EPS <= (r[0] if direction == "h" else r[1]) < e - EPS)]
            sub = _guillotine(band, s if direction == "h" else x, y if direction == "h" else s,
                              e - s if direction == "h" else w, h if direction == "h" else e - s)
            if sub is None:
                return None
            children.append(sub)
            sizes.append((e - s) / (w if direction == "h" else h))
        return {"kind": "split", "dir": direction, "children": children,
                "sizes": sizes, "borders": [None] * (len(children) - 1)}
    return None


def _restore_borders(design, lines):
    """Put drawn lines back wherever a boundary still runs along them."""
    for sp, i, x0, y0, x1, y1, d in boundaries(design):
        for lx0, ly0, lx1, ly1, spec in lines:
            if d == "h":
                same = abs(x0 - lx0) < EPS and abs(lx0 - lx1) < EPS
                overlap = min(y1, ly1) - max(y0, ly0) > EPS
            else:
                same = abs(y0 - ly0) < EPS and abs(ly0 - ly1) < EPS
                overlap = min(x1, lx1) - max(x0, lx0) > EPS
            if same and overlap:
                node_at(design, sp)["borders"][i] = copy.deepcopy(spec)
                break


def merge_rects(design, paths):
    """Join any cells whose rectangles together make one rectangle, across
    cuts if need be. The top-left cell keeps its settings.
    Returns (path of the merged cell, None) or (None, reason)."""
    wanted = set(paths)
    chosen = [(p, c, r) for p, c, r in cells(design) if p in wanted]
    if len(chosen) < 2:
        return None, "select at least two cells"
    bx = min(r[0] for _, _, r in chosen); by = min(r[1] for _, _, r in chosen)
    bw = max(r[0] + r[2] for _, _, r in chosen) - bx
    bh = max(r[1] + r[3] for _, _, r in chosen) - by
    if abs(sum(r[2] * r[3] for _, _, r in chosen) - bw * bh) > 0.05:
        return None, "not a rectangle"
    rects, lines = _rect_list(design)
    gone = {(round(r[0], 3), round(r[1], 3)) for _, _, r in chosen}
    keep = [r for r in rects if (round(r[0], 3), round(r[1], 3)) not in gone]
    first = min(chosen, key=lambda c: (c[2][1], c[2][0]))[1]
    keep.append((bx, by, bw, bh, copy.deepcopy(first)))
    tree = _guillotine(keep, 0.0, 0.0, float(design["width"]), float(design["height"]))
    if tree is None:
        return None, "cannot rebuild"
    design["root"] = tree
    _restore_borders(design, lines)
    for p, c, (x, y, w, h) in cells(design):
        if abs(x - bx) < EPS and abs(y - by) < EPS:
            return p, None
    return (), None
