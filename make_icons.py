"""
make_icons.py  --  turn the editor's SVG icons into the PNGs it loads.

Run once after changing anything in branding/icons/*.svg. Needs cairosvg,
which the app itself does not: the PNGs ship, the SVGs are the source.
Also draws the small type and link icons the editor uses, with PIL.
"""
import os
import cairosvg
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(HERE, "branding", "icons")
SIZE = 26

TOOLBAR = ("2_ACROSS", "3_ACROSS", "2_DOWN", "3_DOWN", "DELETE", "DUPLICATE", "MERGE",
           "BORDER_PEN", "UNDO", "REDO")
# the cell-type and chain icons: SVG name -> PNG name the editor loads
TYPES = {"EMPTY": "type_empty", "TEXT_SINGLELINE": "type_text", "TEXT_MULTILINE": "type_multiline",
         "TEXT_FIXEDWORDS": "type_static", "IMAGE": "type_image",
         "IMAGE__OR_BARCODE": "type_artwork", "BARCODE": "type_barcode"}

for name in TOOLBAR:
    cairosvg.svg2png(url=os.path.join(ICONS, name + ".svg"),
                     write_to=os.path.join(ICONS, name + ".png"),
                     output_width=SIZE, output_height=SIZE)
for svg, png in TYPES.items():
    cairosvg.svg2png(url=os.path.join(ICONS, svg + ".svg"),
                     write_to=os.path.join(ICONS, png + ".png"),
                     output_width=30, output_height=30)


def chain_from_svg():
    """link_on is the chain as drawn; link_off is the same chain greyed with a
    stroke through it, so the two states read at a glance."""
    cairosvg.svg2png(url=os.path.join(ICONS, "CHAIN.svg"),
                     write_to=os.path.join(ICONS, "link_on.png"), output_width=30, output_height=30)
    im = Image.open(os.path.join(ICONS, "link_on.png")).convert("RGBA")
    grey = Image.new("RGBA", im.size, (0, 0, 0, 0))
    px = im.load(); gp = grey.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            gp[x, y] = (150, 150, 150, a)
    d = ImageDraw.Draw(grey)
    d.line([5, 25, 25, 5], fill=(180, 40, 40, 255), width=3)
    grey.save(os.path.join(ICONS, "link_off.png"))


chain_from_svg()
raise SystemExit("icons written to " + ICONS)


def font(size):
    p = os.path.join(HERE, "fonts", "acumin-pro-extra-condensed-bold.ttf")
    return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.load_default()


S = 30


def blank():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def save(im, name):
    im.save(os.path.join(ICONS, name + ".png"))


def picture(d, x0, y0, x1, y1):
    d.rectangle([x0, y0, x1, y1], outline=(0, 0, 0), width=2)
    d.polygon([(x0 + 3, y1 - 3), (x0 + (x1 - x0) * 0.4, y0 + (y1 - y0) * 0.45),
               (x0 + (x1 - x0) * 0.6, y1 - 8), (x0 + (x1 - x0) * 0.75, y0 + (y1 - y0) * 0.6),
               (x1 - 3, y1 - 3)], fill=(0, 0, 0))
    d.ellipse([x1 - 9, y0 + 4, x1 - 5, y0 + 8], fill=(0, 0, 0))


def bars(d, x0, y0, x1, y1):
    x, i = x0 + 1, 0
    while x < x1 - 1:
        w = 1 if i % 3 else 2
        if i % 2 == 0:
            d.rectangle([x, y0, x + w, y1], fill=(0, 0, 0))
        x += w + 1
        i += 1


im, d = blank(); d.rectangle([3, 3, S - 4, S - 4], outline=(150, 150, 150), width=2); save(im, "type_empty")
im, d = blank(); d.rectangle([3, 3, S - 4, S - 4], outline=(0, 0, 0), width=2)
d.text((S / 2, S / 2), "T", fill=(0, 0, 0), font=font(22), anchor="mm"); save(im, "type_text")
im, d = blank(); d.rectangle([3, 3, S - 4, S - 4], outline=(0, 0, 0), width=2)
for y in (10, 15, 20):
    d.line([8, y, S - 9, y], fill=(0, 0, 0), width=2)
save(im, "type_multiline")
im, d = blank(); d.rectangle([3, 3, S - 4, S - 4], outline=(0, 0, 0), width=2)
d.text((S / 2, S / 2 + 1), "\u201c \u201d", fill=(0, 0, 0), font=font(20), anchor="mm"); save(im, "type_static")
im, d = blank(); picture(d, 3, 3, S - 4, S - 4); save(im, "type_image")
im, d = blank(); picture(d, 3, 3, S - 4, 16); bars(d, 4, 19, S - 5, S - 4); save(im, "type_artwork")
im, d = blank(); d.rectangle([3, 3, S - 4, S - 4], outline=(0, 0, 0), width=2); bars(d, 6, 8, S - 7, S - 9); save(im, "type_barcode")


def chain(linked):
    im, d = blank()
    col = (0, 104, 55) if linked else (150, 150, 150)
    d.rounded_rectangle([4, 10, 16, 20], radius=5, outline=col, width=3)
    d.rounded_rectangle([14, 10, 26, 20], radius=5, outline=col, width=3)
    if not linked:
        d.line([6, 24, 24, 6], fill=(180, 40, 40), width=3)
    return im


save(chain(True), "link_on")
save(chain(False), "link_off")
print("icons written to", ICONS)
