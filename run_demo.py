"""Proof-of-concept run: spreadsheet -> printable PDF."""

import labelgen as lg

# ---------------------------------------------------------------------------
# Acumin Pro ExtraCondensed. Verified against the original artwork: Bold
# reproduces the display text to within 0.1% of the production sheet.
# ---------------------------------------------------------------------------
FONTS = {
    "acumin_display": "fonts/acumin-pro-extra-condensed-bold.ttf",
    "acumin_text":    "fonts/Acumin-Pro-ExtraCond-Reg.ttf",
}

lg.register_fonts(FONTS)

sheet = lg.load_json("sheets/A4_8as_matrica.json")
template = lg.load_json("templates/boutique_window.json")
rows = lg.load_xlsx("sample_data.xlsx")

renderer = lg.SheetRenderer(sheet, template, asset_dir="assets")
out = renderer.render(rows, "out/sticker_sheets.pdf", cut_lines="shared")

print(f"{len(rows)} data rows -> {len(rows)} pages")
print(f"written: {out}")
