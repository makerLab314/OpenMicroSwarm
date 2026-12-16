#!/usr/bin/env python3
"""
Speichertest: Passt Framework + App in den Arbeitsspeicher des micro:bit V2?

Führt die Dateien aus microbit/kompakt/ in MicroPython 1.18 aus (dieselbe
Version wie auf dem micro:bit), als 32-Bit-Programm mit 64 KB Heap, in einem
Docker-Container. Ersatz-Module für microbit, radio usw. liegen in stubs/.

    python tools/kompakt.py konsens        # erst die Dateien erzeugen
    python tools/speichertest/run.py       # dann testen

Braucht Docker. Beim ersten Mal wird MicroPython gebaut (ein paar Minuten).
Ohne Docker geht es mit einem selbst gebauten MicroPython 1.18 (32 Bit):
    python tools/speichertest/run.py --micropython /pfad/zu/micropython
Ergebnis "BESTANDEN" heißt: kein MemoryError beim Laden, im Betrieb (Auto
mit App, Fahrbefehlen, Kalibrierung) und als Observer. Das ist eine gute
Näherung, aber kein Ersatz für einen Test auf echter Hardware.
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
    ap.add_argument("--micropython", help="eigenes MicroPython 1.18 (32 Bit) statt Docker")
    a = ap.parse_args()

    files = glob.glob(os.path.join(a.ordner, "*.py"))
    names = {os.path.basename(f) for f in files}
    missing = {"main.py", "sw_core.py", "sw_node.py", "sw_ota.py", "sw_fahr.py", "app.py"} - names
    obs = glob.glob(os.path.join(a.ordner, "observer", "*.py"))
    if missing or not obs:
        sys.exit("In %s fehlen: %s (erst python tools/kompakt.py ausführen)"
                 % (a.ordner, ", ".join(sorted(missing)) or "observer/"))

    if a.micropython:
        ok = True
        for what, fs in (("auto", files), ("observer", obs)):
            with tempfile.TemporaryDirectory() as tmp:
                for f in glob.glob(os.path.join(HERE, "stubs", "*.py")) + fs:
                    shutil.copy(f, tmp)
                shutil.copy(os.path.join(HERE, "bench.py"), tmp)
                print("Teste %s (%s) mit %s Heap:" % (what, os.path.relpath(a.ordner, ROOT), a.heap), flush=True)
                r = subprocess.run([os.path.abspath(a.micropython), "-X", "heapsize=" + a.heap,
                                    "bench.py", what], cwd=tmp)
                ok = ok and r.returncode == 0
        sys.exit(0 if ok else 1)

    if shutil.which("docker") is None:
        sys.exit("Docker nicht gefunden. Bitte Docker installieren und starten.")
    if docker("info", capture_output=True).returncode != 0:
        sys.exit("Docker läuft nicht. Bitte Docker Desktop starten.")
    if a.neu_bauen or docker("image", "inspect", IMAGE, capture_output=True).returncode != 0:
        print("Baue MicroPython 1.18 (32 Bit) im Docker-Image %s ..." % IMAGE, flush=True)
        if docker("build", "-t", IMAGE, HERE).returncode != 0:
            sys.exit("Docker-Build fehlgeschlagen.")

    ok = True
    for what, fs in (("auto", files), ("observer", obs)):
        with tempfile.TemporaryDirectory() as tmp:
            for f in glob.glob(os.path.join(HERE, "stubs", "*.py")) + fs:
                shutil.copy(f, tmp)
            shutil.copy(os.path.join(HERE, "bench.py"), tmp)
            # Dateien im Container nach /test kopieren: Ein 32-Bit-Programm kann
            # auf eingebundenen Windows-Ordnern keine Dateien öffnen.
            cmd = ("mkdir -p /test && cp /w/*.py /test && cd /test && micropython -X heapsize=%s bench.py %s"
                   % (a.heap, what))
            print("Teste %s (%s) mit %s Heap:" % (what, os.path.relpath(a.ordner, ROOT), a.heap), flush=True)
            r = docker("run", "--rm", "-v", "%s:/w:ro" % tmp, IMAGE, "sh", "-c", cmd)
            ok = ok and r.returncode == 0
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
