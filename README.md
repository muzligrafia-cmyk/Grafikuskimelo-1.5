# labelgen — proof of concept

## What goes on GitHub

`.gitignore` keeps everything that is not the software out of the
repository, so `git add .` is safe.

**The software (uploaded):**

| | |
|---|---|
| Program | `app.py` (the window), `ui.py` (look and pictograms), `editor.py` + `editor_model.py` (Templates tab), `labelgen.py` (PDF engine), `barcodesheet.py`, `thumbnails.py`, `splash.py`, `strings.py`, `applog.py` |
| Helpers | `check_setup.py`, `make_strings.py`, `make_icons.py`, `make_sample_data.py`, `rebuild_trees.py`, `run_demo.py` |
| Starting and building | `START*.bat/.command`, `CHECK SETUP.*`, `BUILD.bat`, `app.spec`, `requirements.txt` |
| Content | `sheets/`, `templates/`, `assets/`, `fonts/`, `branding/`, `lang/`, `sample_data.xlsx`, `jobs/.gitkeep` |
| Guides | `README.md`, `GUIDE.md`, `EDITOR_GUIDE.md`, `READ THIS FIRST.md` |

**Temporary or per-computer (not uploaded):** `out/` (PDFs and previews),
saved jobs in `jobs/`, `settings.json`, `log.txt`, `.installed`, `build/` and
`dist/` (made by BUILD.bat - zip `dist/` to hand the app out instead),
`__pycache__/`, and the Craft Anything records (`craft.json`, `feed.json`,
`usage.json`, `agent-session.jsonl`, `build-activity.log`, `inbox/`,
`checks/`, `capture/`, `reference/`, `attachments/`, `pinned/`,
`investigation.cany/`).

`fonts/` holds the Acumin Pro fonts, which are licensed. If the repository
is public, check the licence allows that, or leave the folder out and add
the fonts by hand on each computer.

Spreadsheet in, print-ready PDF out. One page per unique sticker, each page
filled with identical copies.

## The pieces

| File | What it is |
|---|---|
| `sheets/A4_8as_matrica.json` | Sheet geometry. How the labels sit on the A4. One file per paper type. |
| `templates/boutique_window.json` | Label design. What sits inside one sticker, and where. One file per template. |
| `sample_data.xlsx` | The data. One row per unique sticker. |
| `assets/` | Images and barcode files referenced by the data. |
| `labelgen.py` | The engine. Reads the three above, writes the PDF. |
| `run_demo.py` | Example of driving the engine. |
| `make_sample_data.py` | Rebuilds `sample_data.xlsx`. |

Later, the desktop app is a window on top of `labelgen.py`. The engine does
not change.

## Running it

```
pip install reportlab openpyxl svglib pillow
python make_sample_data.py
python run_demo.py
```

Output lands in `out/sticker_sheets.pdf`.

## Which labels fit which paper

A template declares `design_width` and `design_height` - the size of the
label itself - plus an optional `clearance` added on all four sides. A
template can go on any sheet whose cells are at least that big.

This is worked out from the numbers every time the dropdowns are built, not
stored anywhere, so adding a paper layout or a label design makes the
pairings correct immediately and no cached list can fall out of step. The
comparison allows 0.01 mm for floating-point rounding, so a design drawn to
fill its cell exactly still fits.

`labels_per_page()` is cells x labels-per-cell, so autofill changes what
"one full sheet" means for the Copies column and the page counts.

## Coordinates

Inside a label, `(0,0)` is the top-left corner and `y` grows downward, the
way a designer reads a page. Every measurement is in millimetres. Text
positions are **baselines**, not box tops.

The conversion to PDF's bottom-up coordinate system happens in exactly one
function (`SheetRenderer._to_rl`). Nothing else in the codebase needs to
know about it.

## Fonts

Acumin Pro ExtraCondensed, in `fonts/`. Bold for the display text, Regular
for the ident lines. Verified against the production sheet: the 48pt line
lands within 0.01mm of the original.

Both are static TTFs with full Hungarian accent coverage (ÁÉÍÓÖŐÚÜŰ), so
there is no variable-font problem to solve.

## Overflow

Per element, set in the template JSON:

- `"overflow": "shrink"` with a `min_size` — reduces point size until it fits
- `"split": "first_space"` on a `text_block` — breaks the ident onto two lines

## Colour

All colour is CMYK, given as four percentages: `[C, M, Y, K]`.
`[0, 0, 100, 0]` is pure yellow. These go into the PDF untouched, so what
the printer receives is exactly what was specified.

## Barcodes

Both `.svg` and `.jpg`/`.png` work. SVG is better — it stays vector, scales
without limit, and the artwork is drawn as outlines so there is no font
dependency. Raster is accepted as a fallback and is fitted into the same box.

Whichever format is used, the file must contain the **complete** barcode
block, including the Data Matrix square. See the notes on the SVG export
setting.

## The application

`python app.py` opens the window. See GUIDE.md for the user-facing
instructions.

Requirements: `pip install reportlab openpyxl svglib pillow pypdfium2`
(tkinter ships with Python on Windows).

The UI reads `sheets/` and `templates/` at startup and works out which
columns to ask for from the template itself. Adding a new template means
dropping a JSON file in `templates/` — no change to `app.py`.

## Building the Windows app

Double-click `BUILD.bat`, or run `pyinstaller app.spec --noconfirm`. The
result is `dist/Grafikuskimelo/` - a folder holding the .exe and everything
it needs. Zip that folder to hand it out; make Desktop shortcuts to the .exe
inside it rather than moving the .exe on its own.

A folder build, not a single .exe: one-file builds unpack themselves to a
temporary directory on every launch, which is slow and is the shape
antivirus software objects to.

On first run the app copies `sheets`, `templates`, `assets` and `fonts` out
of the bundle to sit beside the .exe, so they can be edited. `jobs` and
`out` are created there too. A packaged bundle is read-only, so nothing the
app writes can live inside it.

The splash stays up for at least two seconds so it is actually readable -
loading itself takes about a fiftieth of that. Change `MIN_SECONDS` at the
top of `splash.py` to adjust, or set it to 0 to have the splash disappear as
soon as loading finishes.

Branding is in `branding/`: `icon.svg` is the master, `icon.ico` is built
from it at seven sizes, and `splash.png` is the loading screen. Rebuild the
.ico after changing the SVG.

## Translating the interface

Every word the app shows passes through `T()` in `strings.py`. The English
list is `lang/en.txt`, one string per line. To add a language, make
`lang/hu.txt` (or any code) with the same number of lines in the same order
- line 37 of hu.txt is the Hungarian for line 37 of en.txt. Empty lines fall
back to English, so a partial file still runs.

After code changes, `python make_strings.py` refreshes en.txt: existing lines
never move, new strings are appended, and it prints which line numbers are
new - those are the only ones a translator needs to add. Strings with line
breaks are written with a literal `\n`.

A toggle appears top-right when more than one language file exists.
Switching saves the choice and relaunches the app.

## Log

`log.txt` next to the app records starts, imports, PDFs made, barcodes
extracted, and every error with its traceback. Rotates at 512 KB. When
someone says "it didn't work", ask for this file.

## Job packages

Save job offers "Package with files": a zip of `job.json` plus every image
and barcode it uses, referenced by bare name. Open job accepts either; a
package drops its files into `assets` on the way in, keeping any existing
file that is identical and renaming one that clashes with different content.

## The template editor

`editor.py` (START EDITOR.bat / .command) - a second window that draws a
label design by splitting boxes and saves it into `templates/`. Model in
`editor_model.py`; the tree is kept under `"editor"` in each template so it
can be reopened, and the elements and rules are regenerated from it on
every save. `rebuild_trees.py` is how the hand-made templates got their
trees. The build makes a second .exe, GrafikuskimeloEditor, in the same
folder. User guide: EDITOR_GUIDE.md. Toolbar icons are SVGs in branding/icons,
rendered to PNG by make_icons.py (cairosvg, build-time only).
