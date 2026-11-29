"""
applog.py  --  a quiet record of what the app did, for when it goes wrong.

Writes log.txt next to the app. Every start, every PDF made, every import,
every error - with the traceback - goes in. When a PM says "it didn't work",
this is what to ask for. Kept small by trimming the top when it grows.
"""

import os
import sys
import time
import logging
import traceback
from logging.handlers import RotatingFileHandler

LOG_NAME = "log.txt"
MAX_BYTES = 512 * 1024
BACKUPS = 2

log = logging.getLogger("grafikuskimelo")


def setup(app_dir):
    """Start logging to <app_dir>/log.txt. Safe to call more than once."""
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    path = os.path.join(app_dir, LOG_NAME)
    try:
        handler = RotatingFileHandler(path, maxBytes=MAX_BYTES,
                                      backupCount=BACKUPS, encoding="utf-8")
    except OSError:
        handler = logging.NullHandler()      # read-only folder: no log, no crash
    handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s",
                                           "%Y-%m-%d %H:%M:%S"))
    log.addHandler(handler)
    log.info("=" * 60)
    log.info("start  python %s on %s", sys.version.split()[0], sys.platform)
    return log


def install_crash_hooks(tk_root=None):
    """Make sure an error nobody caught still ends up in the log."""
    def excepthook(kind, value, tb):
        log.error("uncaught: %s", "".join(traceback.format_exception(kind, value, tb)).rstrip())
        sys.__excepthook__(kind, value, tb)
    sys.excepthook = excepthook

    if tk_root is not None:
        def report(kind, value, tb):
            log.error("in a button or event: %s",
                      "".join(traceback.format_exception(kind, value, tb)).rstrip())
        tk_root.report_callback_exception = report


def timed(label):
    """Decorator: log how long something took, and any exception it raised."""
    def wrap(fn):
        def inner(*args, **kwargs):
            started = time.monotonic()
            try:
                result = fn(*args, **kwargs)
            except Exception:
                log.exception("%s failed", label)
                raise
            log.info("%s  (%.2fs)", label, time.monotonic() - started)
            return result
        return inner
    return wrap
