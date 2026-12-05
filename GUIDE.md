# Sticker Sheet Builder — how to use it

## Opening it

Double-click **START.bat** (or the app). One window opens, with three tabs
along the top:

- **Home** — two big buttons: *Make sticker sheets* and *Design a template*.
- **Make stickers** — four steps along the top: **Paper → Design → Stickers → PDF**.
  Click a picture of your paper, then a picture of the design; the app moves
  on by itself. Add your stickers (import a spreadsheet or type them in) and
  press the green **Create PDF**. A tick on a step means it is done; click
  any step to go back to it.
- **Templates** — the template editor (see EDITOR_GUIDE.md). Saving a design
  makes it available for stickers straight away, and **Make stickers with it**
  takes you there.

The app remembers the paper and design you used last, so next time it opens
straight on the Stickers step.

The rest of this guide describes each part in detail. Where it mentions a
picker window, the same pictures are now pages of the Make stickers tab;
the small pencil on a paper card edits or deletes that layout, and the
pencil on a design card opens it in the editor. Placement, autofill,
part-used pages and cut lines are under **Print options**, below the preview.

## 1. Paper and template

Two dropdowns.

**Paper layout** is the physical sheet — how many stickers fit on the A4.
The grey line underneath tells you what you picked, so you can check it
against the paper in your hand before going further.

Clicking a paper or design opens a window of pictures - each paper
layout drawn with its cells, each label design sketched with its parts -
with the name and size underneath. Click one, press Choose, or double-click
it. Use this when the names alone don't tell you which is which.

For designs, **Show compatible labels only** at the bottom is ticked to
start with, so you only see what fits the chosen paper. Untick it to see
the rest greyed out with the reason - handy for working out why a design
is not on offer. Either way the ones that fit come first.

**Template** is the design. Only designs that fit the chosen paper's cells
are offered, so a label drawn for one sheet can be used on a bigger one
without anybody editing a file, and nothing that would not fit is in the
list at all. If you are looking for a design that has vanished, **Pick...**
shows every design including the greyed-out ones with the reason.

**Changing paper** once stickers are listed: if the current design fits the
new paper too, it just changes. If it does not, the design would have to
change as well, and the stickers were entered for the old one - so the app
asks. *No* keeps the paper you had. *Yes* switches and leaves the stickers
in the list. *Yes, and save the job first* does exactly that, so you can
come back to it.

The grey line underneath tells you the cell size, the label size and how
many labels a page will hold.

**Print cutting guides between stickers** draws thin hairlines along every
edge that two stickers share. Tick it when you're printing on a solid sheet
and cutting it up yourself — the lines are your blade guide. Leave it off
for pre-cut sheets, where they'd just be printed clutter. There are never
lines around the outside of the page; nothing gets cut there.

**New...**, **Edit...** and **Delete...** at the bottom of the paper picker
are for managing paper layouts. See the section at the bottom.

## 2. Stickers

One line in the list is one sticker design. Each line becomes **a full page
of that sticker**, so a line on an 8-up sheet gives you 8 identical labels.

Two ways to fill the list.

**Import spreadsheet** if someone sent you the data. Pick the file, done.
If any images or barcodes are missing, you get told which ones and on which
line — nothing is silently skipped.

**Add** if you are typing it in yourself. A window opens with a box for
each field and a sketch of the design beside them. Click into any field and
its area lights up green on the sketch, so you always know which part of
the label you are filling in. **Browse** buttons for the picture
and the barcode mean you never type a file path.

### Barcodes from a client sheet

Next to the barcode box there are two buttons. **Browse** is for when you
already have that one barcode as its own file. **From sheet** is for the
whole-sheet PDFs clients send - the ones with the same barcode repeated
down the page and a summary block where the article changes.

Pick the PDF and a window opens listing every page: page number, article
number, description and quantity. Click a page and you see that exact
barcode on the right. Press **Use this barcode** and it is cut out of the
sheet and saved into your assets folder, named after the article.

You do not need a designer to pull barcodes out for you, and nothing is
lost on the way: the barcode stays sharp at any size and the little square
data code comes across intact.

If the sheet is missing a font it needs, the window says so at the bottom.
That one is worth passing back to the client before printing.

**Barcodes must print at full size** - 34.572 mm wide - or scanners will not
read them. The designs with a dedicated barcode area (Window label, InStore,
the MB Separate Elements family) give it the whole cell with a 2 mm margin,
so a client barcode comes out about 44.7 mm wide - 30% over the minimum, and
the square code stays sharp because it is a clean 1-bit symbol that only gets
bigger, never blurred. All the Single Image designs are big enough too. The
two "24-up Universal text + image" designs are not: their picture box is
15 mm wide. Put a barcode in one of those and the app warns you before the
PDF is made.

**The picker reads the square code.** Under the preview it shows what the
Data Matrix actually says - article, quantity, EAN and the destination code.
The destination is the one thing not printed in words on the label, and it
is what tells two same-article barcodes apart. Before a PDF is made the app
also warns if two stickers carry exactly the same code.

**Two barcodes with the same article number** are fine. The same product
going to different destinations carries different data in the square code
even though the article number matches. Each one is saved under its own
name, including which document and page it came from, so nothing overwrites
anything and you are never asked to choose between them.

### If the automatic reader does not understand a sheet

Press **Select area by hand** in the same window. You get the page as a
picture. A whole sheet of tiny barcodes is unreadable at fit-to-window, so
zoom in first: the **+** and **−** buttons, or **Ctrl + mouse wheel** over
the spot you want, up to 6x. The plain wheel scrolls, Shift + wheel scrolls
sideways, and dragging with the right mouse button pans. **Fit** brings the
whole page back.

Then drag a rough box round one barcode and let go. The box tightens onto
the artwork itself and adds a 1 mm margin, and the size in millimetres is
shown so you can check it. Zooming in or out afterwards keeps the box.
This works whatever the layout is, so a client changing their format does
not stop you working.

Once a line exists you can **Edit** it (or just double-click it),
**Duplicate** it if the next sticker is nearly the same, or **Remove** it.
Shift-click or Ctrl-click to select several lines, and Duplicate or Remove
act on all of them. The **▲ ▼** buttons move the selection up or down -
the order in the list is the order of the pages.

### The in-house templates

Besides the Window label there are five more of our standard designs:

- **Window label (no barcode)** - the Window label with the whole right
  side given to the image.
- **InStore label** - type block, MB INS + store name, FRAME: + frame
  number, ident, image and barcode. The frame number shrinks to fit, so
  CLOCHE fits where a 2 would.
- **MB Separate Elements** - project name, type block, product name, ident,
  image and barcode.
- **Window supplementary elements** and **Separate elements small** - the
  24-up versions, on the "A4 24-up (70 x 37.125)" paper.

Several of these have a **Type style** dropdown: *Black background* puts
white text on a black block, *White background* the other way round. In a
spreadsheet, put either of those phrases in the `type_style` column; left
blank, it defaults to the black block.

Long text shrinks to fit its box on every template. On Separate elements
small the product name may also wrap onto a second line before shrinking.

### Single Image templates

The templates named **SI** hold one picture and nothing else. The image is
centred and scaled up as far as it will go without being cropped or
stretched, so it meets either the sides or the top and bottom, whichever
runs out first, and any leftover space stays white.

They take any artwork: a picture, an SVG, or a barcode lifted straight out
of a client's sheet PDF with **From sheet...** - the same button as on the
Window label. So a client barcode can go on a plain adhesive sheet as-is,
without anyone cropping it out by hand first. A screenshot or an export of
a label somebody made earlier works just the same. Drop it in and print,
with no design work in between.

Because there is no coloured block on these, the Colour column and the
colour picker disappear while one is selected. That is expected.

The two **Universal** ones are a little smaller than the cells on any 10-up
or 24-up sheet we buy. That means one template covers all of them: pick
"24-up" and it fits, whichever of those sheets is in the printer. The label
sits centred in the cell, so on a slightly larger cell you get a hairline of
unprinted label round the edge. That is the trade for not having to know
which stock you are on.

Leave **Fit as many labels as possible per cell** off when you are printing
on a pre-cut sheet. It is only for filling a plain uncut sheet.

### Copies

Leave **Copies** blank and you get one full sheet of that sticker, which is
what the app has always done. Put a number in and you get exactly that many,
running onto as many pages as it takes. The box tells you the page count as
you type.

The **Part-used pages** dropdown at the bottom decides what happens to the
leftovers when a number doesn't fill a whole sheet:

- **One sticker type per page** leaves the rest of that page blank. A cut-up
  sheet only ever holds one product, which is the safer default.
- **Fill every slot, no waste** carries on with the next sticker in the same
  page. Fewer sheets, but a sheet can hold two products.

Anything over 50 pages stops and asks first, showing the real total.

### The colour block

In the Add/Edit window, **Block colour** sets the coloured square behind
the window number. Pick a name from the dropdown for the usual ones. If you
need something specific, type the four CMYK numbers in the box beside it.
The little square on the right shows roughly what you'll get.

## Preview

Click any line and the right-hand panel shows that page as it will print.
It updates whenever you change something. Use it — it's much quicker than
printing and squinting.

## 3. Output

**Create PDF** asks where to save, then makes the file. It tells you how
many pages and how many labels, and offers to show you the file.

If anything is missing it says so first and asks whether to carry on
regardless.

**Save job** asks whether to save the job on its own or **package it with
its files**. A job on its own only works where its images and barcodes
already are; a package is one zip file that works on any copy of the app -
send that to a colleague. **Open job** takes either.

**Save job** stores everything — the paper, the template, all your lines,
all the colours — as a small file. **Open job** brings it all back later.
That's the one to use when a batch needs reprinting with one thing changed:
open the job, change the one thing, create the PDF again. No starting over.

## When something goes wrong

There is a `log.txt` next to the app. It records what the app did and every
error in full. Send it along with the description of what happened.


**"That PDF is open in another program"** — you have the file open in a PDF
reader. Close it and press Create PDF again.

**"Cannot find [some file]"** — the image or barcode has been moved,
renamed, or was never there. Edit that line and browse to it again.

**A sticker looks wrong in the preview** — check the line in the list. The
preview is honest; if it looks wrong there, it will print wrong.

## Adding a new paper layout

Click the paper picture, then press **New...** at the bottom of the window. Fill in the page size, how
many stickers go across and down, and how big each one is.

If you know the margins but not the sticker size, press **Work out sticker
size for me** and it does the arithmetic.

Underneath, a running check tells you whether the numbers add up: how many
stickers per page, and whether they fit the paper across and down. Green
means it works. Red means something is wrong and says what — usually that
the stickers overrun the page or leave a suspicious gap. **Save layout**
stays greyed out until it's green, so a broken layout can't be saved.

**Margins** are the unused border. Tick *Same on all four sides* and you
only have to type one number.

**Rarely needed** holds gaps and corner radius. Almost every die-cut sheet
has neither. Leave them at 0 unless yours is genuinely different.

A new layout is saved permanently and appears in the dropdown from then on.
To change or remove one, click the paper picture and use **Edit...** or
**Delete...** at the bottom of that window; they act on whichever card is
selected. Deleting asks first. Saved jobs that used it will say so when opened. Label
designs cannot be deleted from the app; that is on purpose.
It still needs a template designed for it before you can print anything on
it.

## Language

Top-right corner: **English | Magyar**, the one in use pressed in and green.
Press the other and the app asks, then closes and reopens in that language.

## It remembers where you were

Every Browse window opens in the folder you last used for that kind of
file - images, barcode sheets, spreadsheets, jobs and the finished PDF each
remember their own place, and they remember it between sessions. If a
folder has gone (a network drive that is off, say) it quietly falls back to
the app's own folder. This is kept in `settings.json` next to the app;
delete that file to reset it.

## The two folders worth knowing about

**assets** — put pictures and barcode files here. Anything in this folder
can be moved between computers along with the job file and will still work.

**out** — where finished PDFs go by default.

## Undo, autosave and quitting

- **Undo / Redo** (the two arrows above the sticker list, or Ctrl+Z / Ctrl+Y)
  step back through the last 50 changes to the list: add, change, duplicate,
  remove, move, import a spreadsheet, open a job. Hover a button to see
  exactly what it will undo.
- **Autosave** is on by default. While you work, the list is copied into
  `jobs/autosaves/` as `date_randomid.json`; open one with **Open job** like
  any saved job. Copies older than 30 days are tidied away. Turn it off in
  Settings (the gear, top right).
- **Quitting** with stickers that were never saved as a job or made into a
  PDF asks first (unless autosave already holds them). "Don't ask me again"
  can be switched back on in Settings.
