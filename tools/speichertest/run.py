#!/usr/bin/env python3
"""
Speichertest: Passt Framework + App in den Arbeitsspeicher des micro:bit V2?

Führt die Dateien aus microbit/kompakt/ in MicroPython 1.18 aus (dieselbe
Version wie auf dem micro:bit), als 32-Bit-Programm mit 64 KB Heap, in einem
Docker-Container. Ersatz-Module für microbit, radio usw. liegen in stubs/.

    python tools/kompakt.py kanon          # erst die Dateien erzeugen
    python tools/speichertest/run.py       # dann testen

Braucht Docker. Beim ersten Mal wird MicroPython gebaut (ein paar Minuten).
Ergebnis "BESTANDEN" heißt: kein MemoryError beim Laden, im Betrieb und
im Observer-Modus. Das ist eine gute Näherung, aber kein Ersatz für einen
Test auf echter Hardware.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
IMAGE = "openmicroswarm-micropython118"


def docker(*args, **kw):
    return subprocess.run(["docker"] + list(args), **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--ordner", default=os.path.join(ROOT, "microbit", "kompakt"),
                    help="Ordner mit main.py, sw_*.py und app.py")
    ap.add_argument("--heap", default="64k", help="Heap-Größe (micro:bit V2: 64k)")
    ap.add_argument("--neu-bauen", action="store_true", help="Docker-Image neu bauen")
    a = ap.parse_args()

    if shutil.which("docker") is None:
        sys.exit("Docker nicht gefunden. Bitte Docker installieren und starten.")
    if docker("info", capture_output=True).returncode != 0:
        sys.exit("Docker läuft nicht. Bitte Docker Desktop starten.")
    if a.neu_bauen or docker("image", "inspect", IMAGE, capture_output=True).returncode != 0:
        print("Baue MicroPython 1.18 (32 Bit) im Docker-Image %s ..." % IMAGE, flush=True)
        if docker("build", "-t", IMAGE, HERE).returncode != 0:
            sys.exit("Docker-Build fehlgeschlagen.")

    files = glob.glob(os.path.join(a.ordner, "*.py"))
    names = {os.path.basename(f) for f in files}
    missing = {"main.py", "sw_core.py", "sw_node.py", "sw_ota.py", "sw_gw.py", "app.py"} - names
    if missing:
        sys.exit("In %s fehlen: %s (erst python tools/kompakt.py ausführen)"
                 % (a.ordner, ", ".join(sorted(missing))))

    with tempfile.TemporaryDirectory() as tmp:
        for f in glob.glob(os.path.join(HERE, "stubs", "*.py")) + files:
            shutil.copy(f, tmp)
        shutil.copy(os.path.join(HERE, "bench.py"), tmp)
        # Dateien im Container nach /test kopieren: Ein 32-Bit-Programm kann
        # auf eingebundenen Windows-Ordnern keine Dateien öffnen.
        cmd = "mkdir -p /test && cp /w/*.py /test && cd /test && micropython -X heapsize=%s bench.py" % a.heap
        print("Teste %s mit %s Heap:" % (os.path.relpath(a.ordner, ROOT), a.heap), flush=True)
        r = docker("run", "--rm", "-v", "%s:/w:ro" % tmp, IMAGE, "sh", "-c", cmd)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
