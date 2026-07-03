#!/usr/bin/env python3
"""Repair CocoQML-instrumented QML (run by coco-qml.py instrument).

cocoqmlscanner 7.5.1 appends its injected closing brace behind an existing
line comment ("{;...;return x // Pending}"), commenting the brace out; this
moves such braces back into the code. All instrumented files are then
syntax-swept with qmlimportscanner (the parser CMake runs at generate time);
remaining rejects are listed and exit non-zero -- add those to
coco-qml-blacklist.txt and re-instrument. Backups (*.qmlbak) stay valid.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path


def find_code_comment(line):
    """Index of a top-level // comment in line, or -1 (string-literal aware)."""
    quote = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c == "/" and i + 1 < len(line) and line[i + 1] == "/":
            return i
        i += 1
    return -1


def brace_balance(code):
    """Brace balance of code with string literals ignored."""
    quote = None
    balance = 0
    i = 0
    while i < len(code):
        c = code[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c == "{":
            balance += 1
        elif c == "}":
            balance -= 1
        i += 1
    return balance


def fix_commented_braces(text):
    """Move closing braces that the scanner appended behind a // comment."""
    lines = text.split("\n")
    changed = False
    for n, line in enumerate(lines):
        if "QmlJsCoverage.Tracker." not in line:
            continue
        comment = find_code_comment(line)
        if comment < 0:
            continue
        code, tail = line[:comment], line[comment:]
        stripped = tail.rstrip()
        braces = len(stripped) - len(stripped.rstrip("}"))
        missing = brace_balance(code)
        if braces > 0 and missing > 0:
            moved = min(braces, missing)
            lines[n] = code.rstrip() + " " + "}" * moved + " " + stripped[: len(stripped) - moved]
            changed = True
    return "\n".join(lines), changed


def sweep(scanner, files):
    """Return files qmlimportscanner still rejects."""
    bad = set()
    for i in range(0, len(files), 40):
        chunk = files[i:i + 40]
        proc = subprocess.run(
            [str(scanner), "-qmlFiles"] + [str(f) for f in chunk],
            capture_output=True, text=True)
        for line in (proc.stdout + proc.stderr).splitlines():
            match = re.match(r"(.+\.(?:qml|js)):\d+", line)
            if match:
                bad.add(match.group(1))
    return sorted(bad)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qmlimportscanner", required=True,
                        help="qmlimportscanner executable used for the syntax sweep")
    parser.add_argument("roots", nargs="+", help="instrumented directories")
    args = parser.parse_args()
    roots = [Path(p).resolve() for p in args.roots]

    instrumented = []
    for root in roots:
        for pattern in ("*.qml", "*.js"):
            for path in root.rglob(pattern):
                text = path.read_text()
                if "QmlJsCoverage.Tracker." not in text:
                    continue
                instrumented.append(path)
                text, changed = fix_commented_braces(text)
                if changed:
                    path.write_text(text)

    qml_files = [p for p in instrumented if p.suffix == ".qml"]
    bad = sweep(args.qmlimportscanner, qml_files)
    print("fixup: %d instrumented files, %d still failing qmlimportscanner"
          % (len(instrumented), len(bad)))
    for f in bad:
        print("  FAIL " + f)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
