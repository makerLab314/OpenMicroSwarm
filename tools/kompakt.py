#!/usr/bin/env python3
"""
Erzeugt microbit/main_kompakt.py aus microbit/main.py: gleicher Code, aber ohne
Kommentare und Leerzeilen. Nützlich, falls der Editor "zu groß" meldet.

    python tools/kompakt.py

Nach jeder Änderung an main.py neu erzeugen. Alle Geräte sollten dieselbe
Variante bekommen (beide haben dieselbe FW_VERSION, aber anderen Inhalt).
"""
import io
import os
import tokenize

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "microbit")
SRC = os.path.join(ROOT, "main.py")
DST = os.path.join(ROOT, "main_kompakt.py")

HEADER = (
    "# OpenMicroSwarm Framework - kompakte Variante von main.py (ohne Kommentare).\n"
    "# Erzeugt mit tools/kompakt.py. Auf dem micro:bit als main.py speichern.\n"
    "# Bei jeder Änderung FW_VERSION um 1 erhöhen.\n"
)


def strip(src):
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    code = tokenize.untokenize(toks)
    lines = [l.rstrip() for l in code.splitlines()]
    return "\n".join(l for l in lines if l.strip()) + "\n"


def main():
    src = open(SRC, encoding="utf-8").read()
    out = HEADER + strip(src)
    compile(out, DST, "exec")  # Sicherheitscheck: noch gültiges Python?
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("%s: %d -> %d Byte" % (os.path.basename(DST), len(src.encode()), len(out.encode())))


if __name__ == "__main__":
    main()
