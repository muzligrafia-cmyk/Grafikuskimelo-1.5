"""
rebuild_trees.py  --  give the hand-made templates an editable layout.

The original templates were measured from Illustrator files and written by
hand. This adds an "editor" tree to each so the editor can open them. The
original elements and rules are left exactly as they are: the label maker
keeps printing the measured design until someone saves from the editor, at
which point the tree becomes the source and the coordinates are regenerated
from it. The trees reproduce the measured splits to the hundredth of a mm;
text positions come from the editor's rules instead of the designer's eye,
so an edited copy can differ from the original by a fraction of a millimetre.

    python rebuild_trees.py
"""

import json
import os

import editor_model as em

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "templates")
K = em.K
RULE_1PT = {"width": 1.0, "color": K}
RULE_05 = {"width": 0.5, "color": K}


def cell(d, path, **kw):
    node = em.node_at(d, path)
    node.update(kw)
    return node


def split_at(d, path, direction, positions):
    """Split so the boundaries land at the given mm offsets from the box start."""
    for p, node, (x, y, w, h) in em.layout(d):
        if p == path:
            along = w if direction == "h" else h
            break
    edges = [0.0] + list(positions) + [along]
    em.split_node(d, path, direction, len(edges) - 1)
    node = em.node_at(d, path)
    node["sizes"] = [(edges[i + 1] - edges[i]) / along for i in range(len(edges) - 1)]
    return node


def border(d, path, index, rule=RULE_1PT):
    em.set_border(d, path, index, dict(rule))


# ---------------------------------------------------------------------------
# the 8-up family (105 x 74.25): left column 55, right column 50
# ---------------------------------------------------------------------------

def window_family(name, ident=True, barcode=True):
    d = em.new_design(105.0, 74.25, name)
    split_at(d, (), "h", [55.0]); border(d, (), 0)
    split_at(d, (0,), "v", [18.96, 45.36]); border(d, (0,), 0)
    split_at(d, (0, 1), "h", [27.5]); border(d, (0, 1), 0)
    cell(d, (0, 0), type="text", name="Product type", font="bold", size_cap=48.0)
    cell(d, (0, 1, 0), type="text", name="Window", font="bold", style="colour", size_cap=72.0)
    cell(d, (0, 1, 1), type="text", name="Size", font="bold", size_cap=72.0)
    cell(d, (0, 2), type="text", name="Ident", font="regular", halign="left", valign="bottom",
         first_word_break=True, size_cap=10.0, padding=3.4)
    if barcode:
        split_at(d, (1,), "v", [45.37]); border(d, (1,), 0)
        cell(d, (1, 0), type="image", name="Image", padding=3.5)
        cell(d, (1, 1), type="barcode", name="Barcode", padding=2.0)
    else:
        cell(d, (1,), type="image", name="Image", padding=3.5)
    return d


def instore():
    d = em.new_design(105.0, 74.25, "InStore label")
    split_at(d, (), "h", [55.0]); border(d, (), 0)
    split_at(d, (0,), "v", [20.74, 31.50, 60.0]); border(d, (0,), 0); border(d, (0,), 1)
    cell(d, (0, 0), type="text", name="Product type", font="bold", style="switch", padding=1.2,
         style_key="type_style", size_cap=48.0)
    split_at(d, (0, 1), "h", [19.68]); border(d, (0, 1), 0)
    cell(d, (0, 1, 0), type="static", text="MB INS", font="bold", halign="left", padding=1.5)
    cell(d, (0, 1, 1), type="text", name="Instore name", font="bold", size_cap=20.0)
    split_at(d, (0, 2), "h", [20.8])
    cell(d, (0, 2, 0), type="static", text="FRAME:", font="bold", halign="left", valign="top", padding=1.5)
    cell(d, (0, 2, 1), type="text", name="Frame", font="bold", valign="top", padding=1.5, size_cap=72.0)
    cell(d, (0, 3), type="text", name="Ident", font="regular", halign="left", valign="bottom",
         first_word_break=True, size_cap=10.0, padding=3.4)
    split_at(d, (1,), "v", [45.37]); border(d, (1,), 0)
    cell(d, (1, 0), type="image", name="Image", padding=3.5)
    cell(d, (1, 1), type="barcode", name="Barcode", padding=2.0)
    return d


def separate(name, rows3=True, barcode=True):
    d = em.new_design(105.0, 74.25, name)
    split_at(d, (), "h", [55.0]); border(d, (), 0)
    split_at(d, (0,), "v", [17.60, 37.96, 63.9]); border(d, (0,), 0); border(d, (0,), 1)
    cell(d, (0, 0), type="text", name="Project name", font="bold", size_cap=24.0)
    cell(d, (0, 1), type="text", name="Product type", font="bold", style="switch", style_key="type_style", size_cap=48.0)
    if rows3:
        cell(d, (0, 2), type="text", name="Product name", font="bold", size_cap=48.0)
    cell(d, (0, 3), type="text", name="Ident", font="regular", halign="left", valign="bottom",
         first_word_break=True, size_cap=10.0, padding=3.4)
    if barcode:
        split_at(d, (1,), "v", [45.37]); border(d, (1,), 0)
        cell(d, (1, 0), type="image", name="Image", padding=3.5)
        cell(d, (1, 1), type="barcode", name="Barcode", padding=2.0)
    else:
        cell(d, (1,), type="image", name="Image", padding=3.5)
    return d


# ---------------------------------------------------------------------------
# the 24-up family (70 x 37.125)
# ---------------------------------------------------------------------------

def supplementary():
    d = em.new_design(70.0, 37.125, "Window supplementary elements (24-up)")
    d["padding"] = 0.5
    split_at(d, (), "v", [18.56]); border(d, (), 0)
    split_at(d, (0,), "h", [24.17, 45.83]); border(d, (0,), 0); border(d, (0,), 1)
    cell(d, (0, 0), type="text", name="Window", font="bold", style="colour", size_cap=36.0)
    cell(d, (0, 1), type="text", name="Size", font="bold", size_cap=36.0)
    cell(d, (0, 2), type="text", name="Type", font="bold", style="switch", style_key="type_style", size_cap=36.0)
    cell(d, (1,), type="text", name="Product name", font="regular", size_cap=20.0)
    return d


def small():
    d = em.new_design(70.0, 37.125, "Separate elements small (24-up)")
    d["padding"] = 0.5
    split_at(d, (), "h", [41.56]); border(d, (), 0, RULE_1PT)
    split_at(d, (0,), "v", [18.56]); border(d, (0,), 0)
    split_at(d, (0, 0), "h", [22.05]); border(d, (0, 0), 0)
    cell(d, (0, 0, 0), type="text", name="Type", font="bold", style="switch", style_key="type_style", size_cap=36.0)
    cell(d, (0, 0, 1), type="text", name="Code", font="bold", size_cap=36.0)
    cell(d, (0, 1), type="multiline", name="Product name", font="regular", lines=2, size_cap=20.0)
    cell(d, (1,), type="image", name="Image", padding=2.5)
    return d


def universal(name, two_rows):
    d = em.new_design(64.5, 33.8, name)
    d["padding"] = 2.0
    split_at(d, (), "h", [45.15]); border(d, (), 0, RULE_05)
    if two_rows:
        split_at(d, (0,), "v", [11.93])
        cell(d, (0, 0), type="text", name="Type", font="bold", style="switch", style_key="type_style", size_cap=24.0)
        cell(d, (0, 1), type="multiline", name="Text", font="regular", lines=3)
    else:
        cell(d, (0,), type="multiline", name="Text", font="regular", lines=4, padding=2.5)
    cell(d, (1,), type="artwork", name="Image")
    return d


def single_image(name, w, h):
    d = em.new_design(w, h, name)
    d["padding"] = 0.0
    cell(d, (), type="artwork", name="Image")
    return d


REBUILDS = {
    "boutique_window": lambda: window_family("Window label (type / window / size / ident)"),
    "window_nobarcode": lambda: window_family("Window label (no barcode)", barcode=False),
    "instore": instore,
    "separate_elements": lambda: separate("MB Separate Elements"),
    "separate_elements_2rows": lambda: separate("MB Separate Elements 2 rows", rows3=False),
    "separate_elements_nobarcode": lambda: separate("MB Separate Elements (no barcode)", barcode=False),
    "window_supplementary": supplementary,
    "separate_elements_small": small,
    "universal_24up_text_image": lambda: universal("24-up Universal text + image (64.5 x 33.8)", False),
    "universal_24up_type_text_image": lambda: universal("24-up Universal type + text + image (64.5 x 33.8)", True),
    "si_a4_portrait": lambda: single_image("A4 SI Portrait (210 x 297)", 210, 297),
    "si_a4_landscape": lambda: single_image("A4 SI Landscape (297 x 210)", 297, 210),
    "si_a5_portrait": lambda: single_image("A5 SI Portrait (148 x 210)", 148, 210),
    "si_a5_landscape": lambda: single_image("A5 SI Landscape (210 x 148.5)", 210, 148.5),
    "si_a6_portrait": lambda: single_image("A6 SI Portrait (105 x 148.5)", 105, 148.5),
    "si_a6_landscape": lambda: single_image("A6 SI Landscape (148.5 x 105)", 148.5, 105),
    "si_10up": lambda: single_image("10-up SI Universal (105 x 56)", 105, 56),
    "si_24up": lambda: single_image("24-up SI Universal (64.5 x 33.8)", 64.5, 33.8),
}


def main():
    done = 0
    for slug, build in REBUILDS.items():
        path = os.path.join(TEMPLATES, slug + ".json")
        if not os.path.exists(path):
            print("  missing:", slug)
            continue
        template = json.load(open(path, encoding="utf-8"))
        design = build()
        design["id"] = template["id"]
        design["name"] = template["display_name"]
        template["editor"] = design
        json.dump(template, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        done += 1
    print(f"{done} templates given an editable layout")


if __name__ == "__main__":
    main()
