#!/usr/bin/env python3
"""
Erzeugt den Ordner microbit/kompakt/: alle Framework-Dateien und die App ohne
Kommentare und mit kurzen Namen. Genau diese Dateien kommen auf die micro:bits.

Warum: Der micro:bit V2 hat nur knapp 20 KB Speicher für Dateien. Framework und
App müssen zusammen hineinpassen, sonst meldet der Editor beim Speichern
"There is no storage space left". Lesen und ändern tut man die Dateien in
microbit/, nicht die in microbit/kompakt/.

    pip install python-minifier
    python tools/kompakt.py kanon               # App aus microbit/apps/kanon.py
    python tools/kompakt.py ode_an_die_freude
    python tools/kompakt.py gluehwuermchen
    python tools/kompakt.py                     # ohne Angabe: kanon

Die Apps liegen in microbit/apps/. Die gewählte landet auf dem Gerät immer
als app.py. Nach jeder Änderung an einer Datei in microbit/ neu ausführen.

Achtung beim Wechseln: Der Schwarm übernimmt nur eine App mit HÖHERER
VERSION als die, die gerade läuft. Also VERSION der neuen App passend erhöhen.
"""
import io
import os
import shutil
import sys
import tokenize

try:
    import python_minifier
except ImportError:
    sys.exit("Bitte zuerst installieren:  pip install python-minifier")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "microbit")
OUT = os.path.join(ROOT, "kompakt")

APPS = os.path.join(ROOT, "apps")
DEFAULT_APP = "kanon"

# Framework-Dateien (gleiche Liste wie FILES in sw_core.py, ohne app.py)
FRAMEWORK = ("sw_core.py", "sw_node.py", "sw_ota.py", "sw_gw.py", "main.py")

# Dateispeicher des micro:bit V2 (laut Firmware micropython-microbit-v2):
# 24 KB, davon eine 4-KB-Seite Reserve = 160 Blöcke zu 128 Byte. Jeder Block
# hat 126 Byte Nutzdaten, jede Datei belegt ganze Blöcke, im ersten Block
# stehen außerdem Name und Länge.
FS_CHUNKS = 160
CHUNK_DATA = 126


def chunks(name, size):
    """So viele Blöcke belegt eine Datei auf dem micro:bit."""
    need = size + 2 + len(name)
    return max(1, -(-need // CHUNK_DATA))


KEEP = {"FW_VERSION"}  # liest man selbst


def _short(prefixes, used):
    abc = "abcdefghijklmnopqrstuvwxyz"
    for n in (1, 2, 3):
        for p in prefixes:
            stack = [""]
            for _ in range(n):
                stack = [x + c for x in stack for c in abc]
            for x in stack:
                if p + x not in used:
                    yield p + x


def short_names(sources):
    """Kurze Namen, in ALLEN Framework-Dateien gleich (die Dateien benutzen
    sie gegenseitig):
    - GROSS geschriebene Konstanten, die auf Modulebene festgelegt werden
    - private Namen wie _render oder self._seen (beginnen mit einem _)
    Öffentliche Namen (swarm.send, App-Funktionen ...) bleiben."""
    consts, private, used = set(), set(), set()
    for src in sources:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
        for i, t in enumerate(toks):
            if t.type != tokenize.NAME:
                continue
            s = t.string
            used.add(s)
            if (t.start[1] == 0 and s.isupper() and s not in KEEP
                    and i + 1 < len(toks) and toks[i + 1].string == "="):
                consts.add(s)
            elif s.startswith("_") and not s.startswith("__") and len(s) > 3:
                private.add(s)
    cmap = dict(zip(sorted(consts), _short("KQ", used)))
    pmap = dict(zip(sorted(private), _short(["_"], used)))
    return cmap, pmap


def rename(src, maps):
    """Namen ersetzen. Konstanten nie hinter einem Punkt (Image.SAD bleibt),
    private Namen überall (auch self._seen)."""
    cmap, pmap = maps
    out = []
    prev = None
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        if t.type == tokenize.NAME:
            if t.string in pmap:
                t = t._replace(string=pmap[t.string])
            elif t.string in cmap and not (prev and prev.string == "."):
                t = t._replace(string=cmap[t.string])
        out.append(t)
        if t.type not in (tokenize.NL, tokenize.COMMENT):
            prev = t
    return tokenize.untokenize(out)


def minify(src):
    # Andere globale Namen bleiben (die Dateien benutzen sie gegenseitig),
    # "self" bleibt (sonst meldet die Code-Prüfung im Editor Fehler).
    out = python_minifier.minify(src, rename_globals=False, rename_locals=True,
                                 preserve_locals=["self"], hoist_literals=False,
                                 remove_literal_statements=True)
    return out + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    total = 0
    used = 0
    sources = {n: open(os.path.join(ROOT, n), encoding="utf-8").read() for n in FRAMEWORK}
    mapping = short_names(sources.values())
    for name in FRAMEWORK:
        src = sources[name]
        out = minify(rename(src, mapping))
        if name == "main.py":
            out = "# OpenMicroSwarm, kompakt. Erzeugt mit tools/kompakt.py\n" + out
        compile(out, name, "exec")  # Sicherheitscheck: noch gültiges Python?
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        size = len(out.encode())
        total += size
        used += chunks(name, size)
        print("%-11s %6d -> %5d Byte" % (name, len(src.encode()), size))
    # Die App wird auch verkleinert (Kommentare raus). Lesen und ändern tut
    # man die Datei in microbit/apps/. VERSION muss vorne stehen bleiben.
    choice = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_APP
    app_path = choice if os.path.isfile(choice) else os.path.join(APPS, choice.replace(".py", "") + ".py")
    if not os.path.isfile(app_path):
        sys.exit("App '%s' nicht gefunden. Vorhanden: %s" % (
            choice, ", ".join(sorted(f[:-3] for f in os.listdir(APPS) if f.endswith(".py")))))
    src = open(app_path, encoding="utf-8").read()
    app = minify(src)
    if not app.startswith("VERSION"):
        sys.exit("app.py: VERSION = ... muss die erste Anweisung sein")
    compile(app, "app.py", "exec")
    with open(os.path.join(OUT, "app.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(app)
    asize = len(app.encode())
    print("%-11s %6d -> %5d Byte  (aus %s)" % ("app.py", len(src.encode()), asize, os.path.basename(app_path)))
    free = FS_CHUNKS - used - chunks("app.py", asize)
    print("Framework: %d Byte (%d Blöcke), App: %d Blöcke, frei: %d von %d Blöcken"
          % (total, used, chunks("app.py", asize), free, FS_CHUNKS))
    if free < 0:
        sys.exit("ZU GROSS: passt nicht auf den micro:bit (%d Blöcke zu viel)" % -free)
    print("Platz für die App insgesamt: ca. %d Byte (verkleinert)"
          % ((FS_CHUNKS - used) * CHUNK_DATA - 8))


if __name__ == "__main__":
    main()
