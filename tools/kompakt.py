#!/usr/bin/env python3
"""
Erzeugt den Ordner microbit/kompakt/: alle Framework-Dateien und die App ohne
Kommentare und mit kurzen Namen. Genau diese Dateien kommen auf die micro:bits:
    microbit/kompakt/           auf jedes Auto (Schwarm-Knoten)
    microbit/kompakt/observer/  auf den einen Observer-micro:bit am PC

Warum: Der micro:bit V2 hat nur knapp 20 KB Speicher für Dateien. Framework und
App müssen zusammen hineinpassen, sonst meldet der Editor beim Speichern
"There is no storage space left". Lesen und ändern tut man die Dateien in
microbit/, nicht die in microbit/kompakt/.

    pip install python-minifier
    python tools/kompakt.py konsens             # App aus microbit/apps/konsens.py
    python tools/kompakt.py wischen
    python tools/kompakt.py                     # ohne Angabe: kalibrieren

Die Apps liegen in microbit/apps/. Die gewählte landet auf dem Gerät immer
als app.py. Nach jeder Änderung an einer Datei in microbit/ neu ausführen.

Der Schwarm übernimmt nur eine App mit HÖHERER VERSION als die, die gerade
läuft. Das Skript zählt die Version deshalb selbst hoch, wenn die App neu
oder geändert ist (verglichen mit der zuletzt erzeugten kompakt/app.py).
"""
import ast
import io
import os
import re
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
DEFAULT_APP = "kalibrieren"

# Framework-Dateien der Autos (gleiche Liste wie FILES in sw_core.py, ohne app.py)
FRAMEWORK = ("sw_core.py", "sw_node.py", "sw_ota.py", "sw_fahr.py", "main.py")
# Der Observer am PC braucht nur diese
OBSERVER = ("main.py", "sw_core.py", "sw_gw.py")
ALL = FRAMEWORK + ("sw_gw.py",)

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


def short_names(sources, keep=KEEP):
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
            if (t.start[1] == 0 and s.isupper() and s not in keep
                    and i + 1 < len(toks) and toks[i + 1].string == "="):
                consts.add(s)
            elif s.startswith("_") and not s.startswith("__") and len(s) > 3:
                private.add(s)
    cmap = dict(zip(sorted(consts), _short("KQ", used)))
    pmap = dict(zip(sorted(private), _short(["_"], used)))
    return cmap, pmap


def inline_numbers(sources, keep=KEEP):
    """Konstanten mit einer Zahl als Wert (z. B. BEACON_MS = 1000) direkt
    einsetzen und die Zeile weglassen. Spart Platz, der lesbare Quelltext
    behält die Namen. Nur Namen, die genau einmal festgelegt werden."""
    defs, count = {}, {}
    for src in sources.values():
        for line in src.splitlines():
            m = re.match(r"([A-Za-z_]\w*)\s*=(?!=)\s*(.*)$", line)
            if not m:
                continue
            name = m.group(1)
            count[name] = count.get(name, 0) + 1
            # Zahl, oder ein anderer Name (z. B. PIN_L = pin1)
            v = re.match(r"(-?[0-9][0-9.eE]*|[a-z_][a-z0-9_]*)\s*(#.*)?$", m.group(2))
            if name.isupper() and name not in keep and v:
                defs[name] = "(%s)" % v.group(1) if v.group(1).startswith("-") else v.group(1)
    defs = {n: v for n, v in defs.items() if count[n] == 1}
    out = {}
    for fname, src in sources.items():
        res, prev, skip = [], None, False
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
        for i, t in enumerate(toks):
            if (t.type == tokenize.NAME and t.start[1] == 0 and t.string in defs
                    and i + 1 < len(toks) and toks[i + 1].string == "="):
                skip = True  # Zeile mit der Festlegung weglassen
            if skip:
                if t.type in (tokenize.NEWLINE, tokenize.NL):
                    skip = False
                continue
            if (t.type == tokenize.NAME and t.string in defs
                    and not (prev and prev.string in (".", "import"))):
                t = t._replace(string=defs[t.string])
            res.append((t.type, t.string))
            if t.type not in (tokenize.NL, tokenize.COMMENT):
                prev = t
        out[fname] = tokenize.untokenize(res)
    return out


def explicit_imports(src, core):
    """"from sw_core import *" durch die wirklich benutzten Namen ersetzen.
    Mit einem Stern-Import kürzt der Minifier keine lokalen Namen."""
    if "from sw_core import *" not in src:
        return src
    top = set()
    for node in ast.parse(core).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            top.add(node.name)
        elif isinstance(node, ast.Assign):
            top.update(t.id for t in node.targets if isinstance(t, ast.Name))
    used = {n.id for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Name)} & top
    return src.replace("from sw_core import *", "from sw_core import " + ", ".join(sorted(used)))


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


def compact_app(src):
    """App verkleinern, wie beim Framework: Zahlen-Konstanten einsetzen,
    private Namen kürzen, Kommentare raus."""
    keep = KEEP | {"VERSION"}
    app = inline_numbers({"app": src}, keep)["app"]
    return minify(rename(app, short_names([app], keep)))


def main():
    os.makedirs(os.path.join(OUT, "observer"), exist_ok=True)
    total = 0
    used = 0
    sources = {n: open(os.path.join(ROOT, n), encoding="utf-8").read() for n in ALL}
    sources = inline_numbers(sources)
    mapping = short_names(sources.values())
    small = {}
    for name in ALL:
        src = sources[name]
        out = rename(src, mapping)
        out = minify(explicit_imports(out, rename(sources["sw_core.py"], mapping)))
        compile(out, name, "exec")  # Sicherheitscheck: noch gültiges Python?
        small[name] = out
        print("%-11s %6d -> %5d Byte" % (name, len(src.encode()), len(out.encode())))
    for name in FRAMEWORK:
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(small[name])
        size = len(small[name].encode())
        total += size
        used += chunks(name, size)
    obs = 0
    for name in OBSERVER:
        with open(os.path.join(OUT, "observer", name), "w", encoding="utf-8", newline="\n") as f:
            f.write(small[name])
        obs += chunks(name, len(small[name].encode()))
    print("Observer: %d von %d Blöcken" % (obs, FS_CHUNKS))
    # alte Datei aus der Zeit, als jedes Gerät Observer werden konnte
    if os.path.exists(os.path.join(OUT, "sw_gw.py")):
        os.remove(os.path.join(OUT, "sw_gw.py"))
    # Die App wird auch verkleinert (Kommentare raus). Lesen und ändern tut
    # man die Datei in microbit/apps/. VERSION muss vorne stehen bleiben.
    choice = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_APP
    app_path = choice if os.path.isfile(choice) else os.path.join(APPS, choice.replace(".py", "") + ".py")
    if not os.path.isfile(app_path):
        sys.exit("App '%s' nicht gefunden. Vorhanden: %s" % (
            choice, ", ".join(sorted(f[:-3] for f in os.listdir(APPS) if f.endswith(".py")))))
    src = open(app_path, encoding="utf-8").read()
    app = compact_app(src)
    if not app.startswith("VERSION"):
        sys.exit("app.py: VERSION = ... muss die erste Anweisung sein")
    # Der Schwarm übernimmt nur eine HÖHERE Version. Ist die App neu oder
    # anders als die zuletzt erzeugte, zählt die Version hier automatisch hoch.
    old_path = os.path.join(OUT, "app.py")
    if os.path.exists(old_path):
        old = open(old_path, encoding="utf-8").read()
        ov = int(re.match(r"VERSION=(\d+)", old).group(1))
        nv = int(re.match(r"VERSION=(\d+)", app).group(1))
        body = app.split("\n", 1)[1]
        if body == old.split("\n", 1)[1]:
            app = "VERSION=%d\n%s" % (ov, body)  # unverändert: Version bleibt
        elif nv <= ov:
            app = "VERSION=%d\n%s" % (ov + 1, body)
            print("VERSION automatisch auf %d erhöht (zuletzt erzeugt: %d)" % (ov + 1, ov))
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
