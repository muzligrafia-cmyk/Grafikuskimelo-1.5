# The template editor — how to use it

The editor is the **Templates** tab of the app (START EDITOR.bat /
.command open the app straight on that tab). It saves straight into the
`templates` folder, and the sticker maker picks a saved design up at once -
after saving, **Make stickers with it** takes you there.

The tab opens on pictures of every design: click one to change it, or
**New blank design** to start. **All designs** goes back to the pictures.
**Save** puts a new design in the templates folder under its own name, with
no file window; **Save a copy** asks only for a new name.

## The idea

A label is a box. You cut it into pieces, across or down. Each piece is a
box too, so you can cut it again. Every piece that is not cut further is a
*cell*, and a cell holds one thing: a text field, a picture, a barcode,
fixed words, or nothing.

That is the whole model. It is not a spreadsheet: cutting one column's cells
does nothing to the column next door.

## Starting

The editor opens empty. **New...** asks for a name and a size. The size list has every paper the
label maker knows (each paper's cell), the A sizes, and the two universal
sizes; or type your own. "Start with" cuts the label into a grid of columns
and rows straight away, if you want one.

## Cutting and arranging

Click a cell to select it. To select several - for Delete or Merge - hold
Shift (or Ctrl) while clicking the others.

The toolbar icons, left to right: split in 2 across, 3 across, 2 down,
3 down; delete; duplicate; merge. Rest the pointer on any icon to see what
it does.

- **Split** cuts every selected cell.
- **Delete** removes the selected cells; their neighbours grow to fill.
- **Duplicate** copies each selected cell right after itself.
- **Merge** joins the selected cells into one, as long as together they
  make a rectangle - across columns and rows too. The top-left one keeps
  its settings.
- **Drag a dotted line** to move it. Only the two cells either side change,
  and anything inside them scales to fit.
- **Size** on the right takes a number in mm, or a share of the parent with
  `%` (say `50%`). The editor works out which cut the size belongs to.
- **Undo / Redo**, or Ctrl+Z / Ctrl+Y.

## What a cell holds

**Holds** is a row of icons: empty, text (one line), text (several lines),
fixed words, picture, picture-or-barcode, barcode. Click one; the chosen
one is framed green, and only the settings that apply to it are shown.

**Field name** is what the PM sees in the label maker, and it becomes the
spreadsheet column. Hungarian is fine here.

**Fixed words** is for text that is always the same ("MB INS").

**Font**: Bold or Regular. Text size is automatic — it fills the cell — and
shrinks to fit. Bold text prints in capitals.

**Align** is a 3 x 3 grid: click where in the cell the text should sit.
The green square is the current choice. Centre is the default and almost
always right.

**Background**: none; *Black or white (PM chooses)* gives the PM a dropdown
and the text turns white on black; *Colour the PM picks* is the yellow
window block.

**Break after first word** is the ident behaviour: everything before the
first space on line 1, the rest on line 2.

**Lines (at most)** is for several-line text: how many lines before the
block shrinks.

**Size** shows width and height. The chain between them, when green, keeps
them in proportion: change one and the other follows.

**Advanced settings** hides padding (space inside the cell, 1 mm unless you say
otherwise), a cap on the text size, and the default padding for the whole
label. Not for everyday use.

## Lines between cells

Press the **pencil**, choose a weight (0.25, 0.5 or 1 pt) and a colour, and click a
dotted line to draw it. Click a drawn line with the same pen to rub it out.
The outside edge of the label never has a line — that is the cut.

## The preview

**Preview** is the label maker's own engine drawing your design
with the field names as sample text. What you see there is what prints.

## Saving

**Save** writes into the label maker's templates folder. If a barcode cell
is narrower than 34.572 mm, or a field has no name, it says so first. The
label maker lists the design next time it starts.

## Opening the existing designs

Every design in the folder can be opened here. The ones made by hand carry
a layout that reproduces them closely; the three 24-up designs sit at the
cell edges where the originals had a small margin, so if you save one of
those from here, its blocks move to the edge. The originals are not touched
until you save.
