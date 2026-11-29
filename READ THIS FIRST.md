# Read this first

## The short version

1. Unzip this folder somewhere sensible, like `C:\StickerBuilder`
2. Double-click **START.bat**

That's it. The first run takes a minute while it installs what it needs.
Every run after that is instant.

If a window opens, you're done — skip the rest of this file.

---

## If it didn't work

### "Python is not installed, or Windows cannot find it"

Go to **https://www.python.org/downloads/** and click the big yellow
download button.

When the installer opens, there's a tickbox at the bottom of the very first
screen: **"Add python.exe to PATH"**. Tick it. This is the step everyone
misses, and skipping it is what causes that error message.

Then click Install Now, wait, close it, and double-click START.bat again.

### Anything else

Double-click **CHECK SETUP.bat**. It goes through everything the app needs
and prints a list of what's wrong and how to fix each thing. It doesn't
change anything on your computer — it only looks.

Send me what it prints and I can tell you what's happening.

---

## Things that break it

**Unzipping wrongly.** Windows lets you open a zip and look inside without
actually extracting it. If you run START.bat from inside that preview
window, it will fail in confusing ways. Right-click the zip →
**Extract All** → pick a folder → then open that folder.

**Splitting the folder up.** The app looks for `sheets`, `templates`,
`fonts` and `assets` sitting right next to `app.py`. Move any of them and
it stops working. Keep the folder together and move the whole thing if you
need to.

**Putting it in OneDrive or Dropbox.** Not fatal, but these sometimes make
files "online only" and the app can't read them. Somewhere local is safer.

---

## What's in here

| | |
|---|---|
| **START.bat** | Double-click this to run the app |
| **CHECK SETUP.bat** | Double-click this if the app won't start |
| **GUIDE.md** | How to actually use the app once it's open |
| `app.py` | The window |
| `labelgen.py` | The part that draws the PDF |
| `sheets/` | Paper layouts — one file per sheet type |
| `templates/` | Label designs — one file per template |
| `fonts/` | The Acumin fonts |
| `assets/` | Images and barcode files |
| `out/` | Finished PDFs land here |
| `jobs/` | Saved jobs land here |
| `sample_data.xlsx` | Example spreadsheet showing the expected columns |

---

## Not on Windows?

Same idea, from a terminal in this folder:

```
pip install -r requirements.txt
python app.py
```

On Linux you may also need `sudo apt install python3-tk`.
