#!/usr/bin/env python3
"""
Erzeugt microbit/kompakt/main.py aus microbit/main.py: gleicher Code, aber
ohne Kommentare und mit kurzen Namen (ca. halb so groß).

Warum: Der micro:bit hat nur ca. 30 KB Speicher für Dateien. Framework und
App müssen zusammen hineinpassen, sonst meldet der Editor beim Speichern
"There is no storage space left". Aufs Gerät kommt deshalb die kompakte
Variante, lesen und ändern tut man microbit/main.py.

    pip install python-minifier
    python tools/kompakt.py

Nach jeder Änderung an main.py neu erzeugen.
"""
import os
import sys

try:
    import python_minifier
except ImportError:
    sys.exit("Bitte zuerst installieren:  pip install python-minifier")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "microbit")
SRC = os.path.join(ROOT, "main.py")
APP = os.path.join(ROOT, "app.py")
DST = os.path.join(ROOT, "kompakt", "main.py")

# Speicher für Dateien auf dem micro:bit (gerundet, mit etwas Reserve)
FS_BYTES = 27 * 1024

HEADER = "# OpenMicroSwarm Framework, kompakt. Erzeugt mit tools/kompakt.py aus main.py\n"

# Diese Namen bleiben lesbar (FW_VERSION liest man selbst, der Rest wird
# von der Simulation benutzt)
KEEP = ["FW_VERSION", "Node", "Gateway", "short", "load_app_module", "start", "open"]


def main():
    src = open(SRC, encoding="utf-8").read()
    out = python_minifier.minify(src, rename_globals=True, preserve_globals=KEEP,
                                 remove_literal_statements=True)
    out = HEADER + out + "\n"
    compile(out, DST, "exec")  # Sicherheitscheck: noch gültiges Python?
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    size = len(out.encode())
    app = os.path.getsize(APP)
    print("kompakt/main.py: %d -> %d Byte" % (len(src.encode()), size))
    print("zusammen mit app.py: %d Byte, Platz für die App noch ca. %d Byte"
          % (size + app, FS_BYTES - size - app))


if __name__ == "__main__":
    main()
