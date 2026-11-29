"""
splash.py  --  the window that shows while the app wakes up.

Two things put a delay between a double-click and a usable window: the
packaged app unpacking itself, and the app then loading fonts and reading
its sheet and template definitions. PyInstaller's own splash covers the
first. This covers the second, using the same artwork so the two run into
each other without a visible seam.
"""

import os
import time
import tkinter as tk

# Straight off the icon, so the bar belongs to the artwork above it.
GRADIENT_FROM = (140, 198, 63)      # #8cc63f
GRADIENT_TO = (0, 104, 55)          # #006837
TRACK = "#e4e4e4"

WIDTH = 600                          # on-screen width; the art is scaled to it
BAR_INSET = 56                       # padding either side of the bar
BAR_HEIGHT = 14
BAR_FROM_BOTTOM = 74                 # sits in the clear space under the text

# Loading is quick, especially when running from source, so without a floor
# the splash would appear and vanish in the same frame. The bar is animated
# into whatever time is left over, so the wait reads as deliberate rather
# than as the app hanging.
MIN_SECONDS = 2.0
FRAME_RATE = 60


def _blend(t):
    """A colour t of the way along the gradient, as a #rrggbb string."""
    return "#%02x%02x%02x" % tuple(
        round(a + (b - a) * t) for a, b in zip(GRADIENT_FROM, GRADIENT_TO))


class Splash(tk.Toplevel):
    """Borderless window with the artwork and a gradient progress bar."""

    def __init__(self, master, image_path, steps=1, minimum=MIN_SECONDS):
        super().__init__(master)
        self.overrideredirect(True)         # no title bar or border
        self.attributes("-topmost", True)
        self.configure(background="white")

        self.total = max(steps, 1)
        self.done = 0
        self.filled = 0.0            # where the bar actually is, 0 to 1
        self.segments = []
        self.minimum = minimum
        self.started = time.monotonic()

        self.photo = self._load(image_path)
        width = self.photo.width() if self.photo else WIDTH
        height = self.photo.height() if self.photo else 360

        self.canvas = tk.Canvas(self, width=width, height=height,
                                highlightthickness=1,
                                highlightbackground="#cccccc",
                                background="white")
        self.canvas.pack()
        if self.photo:
            self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

        self.bar_left = BAR_INSET
        self.bar_right = width - BAR_INSET
        self.bar_top = height - BAR_FROM_BOTTOM
        self.canvas.create_rectangle(
            self.bar_left, self.bar_top, self.bar_right,
            self.bar_top + BAR_HEIGHT, fill=TRACK, outline="")

        self.caption = self.canvas.create_text(
            width // 2, self.bar_top + BAR_HEIGHT + 18, text="",
            fill="#666666", font=("Segoe UI", 9))

        self._centre(width, height)
        self.update_idletasks()

    # -- setup ----------------------------------------------------------------
    def _load(self, path):
        if not os.path.exists(path):
            return None
        try:
            from PIL import Image, ImageTk
        except ImportError:
            return None
        try:
            image = Image.open(path).convert("RGB")
            scale = WIDTH / image.width
            image = image.resize((WIDTH, round(image.height * scale)),
                                 Image.LANCZOS)
            return ImageTk.PhotoImage(image, master=self)
        except Exception:
            return None

    def _centre(self, width, height):
        x = (self.winfo_screenwidth() - width) // 2
        y = (self.winfo_screenheight() - height) // 2
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")

    # -- progress ---------------------------------------------------------------
    def step(self, message=""):
        """Advance the bar one notch and say what is happening."""
        if message:
            self.canvas.itemconfigure(self.caption, text=message)
            self.update_idletasks()
        self.done = min(self.done + 1, self.total)
        # Stop short of the end: finish() covers the last stretch, and that
        # is what fills whatever is left of the minimum time.
        self._glide(0.9 * self.done / self.total, 0.18)

    def _glide(self, target, seconds):
        """Slide the bar to target over roughly seconds, keeping tk alive."""
        start = self.filled
        if target <= start:
            return
        frames = max(int(seconds * FRAME_RATE), 1)
        pause = seconds / frames
        for frame in range(1, frames + 1):
            self.filled = start + (target - start) * frame / frames
            self._draw(self.filled)
            self.update_idletasks()
            self.update()
            time.sleep(pause)

    def _draw(self, fraction):
        for item in self.segments:
            self.canvas.delete(item)
        self.segments = []

        span = self.bar_right - self.bar_left
        filled = round(span * max(0.0, min(fraction, 1.0)))
        if filled <= 0:
            return
        # Drawn as thin slices so the fill carries the gradient rather than
        # being one flat green.
        slice_width = 3
        for x in range(0, filled, slice_width):
            # The gradient belongs to the whole bar, not to the filled part,
            # so it does not shift about as the bar grows.
            colour = _blend(x / span if span else 0)
            self.segments.append(self.canvas.create_rectangle(
                self.bar_left + x, self.bar_top,
                self.bar_left + min(x + slice_width, filled),
                self.bar_top + BAR_HEIGHT, fill=colour, outline=""))

    def finish(self, message="Ready"):
        """Run the bar out, using up whatever is left of the minimum time."""
        remaining = self.minimum - (time.monotonic() - self.started)
        self._glide(1.0, max(remaining, 0.2))
        # Only now, with the bar actually full, does it make sense to say so.
        self.canvas.itemconfigure(self.caption, text=message)
        self.update_idletasks()
        time.sleep(0.12)             # let a full bar register before it goes
        self.destroy()


def close_frozen_splash():
    """Shut PyInstaller's static splash, if we were started from a build."""
    try:
        import pyi_splash            # only exists inside a packaged build
        pyi_splash.close()
    except Exception:
        pass
