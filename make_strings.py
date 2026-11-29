"""
make_strings.py  --  keep lang/en.txt in step with the code.

Run it after the code changes:

    python make_strings.py

It finds every T("...") in the app and makes sure each string is in
lang/en.txt. Lines already there stay exactly where they are - so a
translation file lined up against them keeps working - and anything new is
added at the end. It then tells you which lines are new, which is all a
translator needs to look at.

A string containing a line break is written with a literal \\n so that one
string is always one line.
"""

import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANG = os.path.join(HERE, "lang")
SOURCES = ["app.py", "editor.py"]


def strings_in(path):
    """Every literal handed to T(), in order of first appearance."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "T" and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            found.append((node.lineno, node.args[0].value))
    found.sort()
    out = []
    for _, text in found:
        if text and text not in out:
            out.append(text)
    return out


def escape(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n")


def main():
    os.makedirs(LANG, exist_ok=True)
    en_path = os.path.join(LANG, "en.txt")
    existing = []
    if os.path.exists(en_path):
        with open(en_path, encoding="utf-8") as f:
            existing = [line.rstrip("\n") for line in f]

    fresh = []
    for source in SOURCES:
        for text in strings_in(os.path.join(HERE, source)):
            if text not in fresh:
                fresh.append(text)

    # Field names come from the templates, not the code: "Product type",
    # "Ident" and so on are made from column keys. Harvest them too, so they
    # can be translated like anything else.
    sys.path.insert(0, HERE)
    import labelgen as lg
    import glob
    for path in sorted(glob.glob(os.path.join(HERE, "templates", "*.json"))):
        try:
            for _, label, _ in lg.template_fields(lg.load_json(path)):
                if label not in fresh:
                    fresh.append(label)
        except Exception:
            continue

    known = set(existing)
    new = [escape(t) for t in fresh if escape(t) not in known]
    with open(en_path, "w", encoding="utf-8") as f:
        for line in existing + new:
            f.write(line + "\n")

    total = len(existing) + len(new)
    print(f"lang/en.txt: {total} lines, {len(new)} new")
    if new:
        print(f"new strings start at line {len(existing) + 1}:")
        for i, line in enumerate(new, start=len(existing) + 1):
            print(f"  {i:4d}  {line}")

    for name in sorted(os.listdir(LANG)):
        if name.endswith(".txt") and name != "en.txt":
            with open(os.path.join(LANG, name), encoding="utf-8") as f:
                have = sum(1 for _ in f)
            short = total - have
            print(f"lang/{name}: {have} lines" + (f", {short} still untranslated at the end" if short > 0 else ", complete"))


if __name__ == "__main__":
    main()
