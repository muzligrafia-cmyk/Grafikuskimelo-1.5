"""Builds the sample input workbook that the generator reads."""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.comments import Comment

HEADERS = [
    "product_type",
    "window",
    "size",
    "ident",
    "image",
    "barcode",
    "window_block_color",
    "custom_amount",
]

NOTES = {
    "product_type": "Large text at the top. FLAGSHIP / BOUTIQUE / LIFESTYLE.",
    "window": "Text inside the coloured square. W1 to W9.",
    "size": "Size letter to the right of the square. S / M / L / L1.",
    "ident": "Ident number. Text before the first space goes on line 1, the rest on line 2.",
    "image": "Image file name. Looked up in the assets folder, or paste a full path.",
    "barcode": "Barcode file name (.svg preferred, .png accepted).",
    "window_block_color": "Fill of the square, as C,M,Y,K percentages. Leave blank for the template default (yellow).",
    "custom_amount": "How many labels to print. Leave blank for one full sheet. A bigger number runs onto more pages automatically.",
}

ROWS = [
    ["BOUTIQUE",  "W1", "L",  "MB139603 DECO_26.27_HH_BTQ_PARTY_SET_L",
     "placeholder.png", "barcode_sample.svg", "0,0,100,0", ""],
    ["FLAGSHIP",  "W3", "M",  "MB140221 DECO_26.27_HH_FLG_WINTER_SET_M",
     "placeholder.png", "barcode_sample.svg", "0,100,100,0", 20],
    ["LIFESTYLE", "W11", "L1", "MB140880 DECO_26.27_HH_LFS_SPRING_COLLECTION_SET_L1",
     "placeholder.png", "barcode_sample.svg", "100,0,0,0", 3],
    # Same label but with a JPG barcode instead of an SVG, and accented text,
    # to prove both paths work.
    ["ÜZLETHÁZ",  "W7", "S",  "MB141004 DECO_26.27_HH_BTQ_ŐSZI_SET_S",
     "placeholder.png", "sample_barcode_image.jpg", "0,0,100,0", ""],
]

wb = Workbook()
ws = wb.active
ws.title = "Labels"

header_font = Font(name="Arial", bold=True, color="FFFFFF")
header_fill = PatternFill("solid", fgColor="404040")

for col, name in enumerate(HEADERS, start=1):
    cell = ws.cell(row=1, column=col, value=name)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal="left")
    cell.comment = Comment(NOTES[name], "labelgen")

for r, values in enumerate(ROWS, start=2):
    for c, value in enumerate(values, start=1):
        cell = ws.cell(row=r, column=c, value=value)
        cell.font = Font(name="Arial")

widths = [14, 8, 7, 46, 20, 22, 20, 15]
for i, w in enumerate(widths, start=1):
    ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w

ws.freeze_panes = "A2"

legend_row = len(ROWS) + 4
ws.cell(row=legend_row, column=1,
        value="How to use this file").font = Font(name="Arial", bold=True)
for i, line in enumerate([
    "One row per unique sticker. Each row becomes one page of identical stickers.",
    "Column names in row 1 must not be renamed - the template refers to them by name.",
    "Hover any header cell for a note on what belongs in that column.",
    "Leave custom_amount blank for one full sheet; put a number in to print exactly that many.",
    "The rows above are examples showing the expected format. Delete them before real use.",
], start=1):
    ws.cell(row=legend_row + i, column=1, value=line).font = Font(name="Arial")

wb.save("sample_data.xlsx")
print("written: sample_data.xlsx")
