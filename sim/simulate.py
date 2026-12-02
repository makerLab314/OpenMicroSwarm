#!/usr/bin/env python3
"""
Simulation ohne Hardware: führt den ECHTEN micro:bit-Code (microbit/main.py, beide Rollen) mit nachgebauter Hardware aus. Gut zum Ausprobieren von Parametern.

    python sim/simulate.py --nodes 6 --loss 0.1
    SCHWARM_DATEI=main_kompakt.py python sim/simulate.py   # kompakte Variante testen
"""
import argparse
import importlib.util
import io
import os
import random
import struct
import sys
import types
from contextlib import redirect_stdout

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "microbit")

# ------------------------------------------------------------------ Welt
class World:
    t = 0
    ctx = None
    ctxs = []
    loss = 0.0
    jitter = 1


class Ctx:
    def __init__(self, uid):
        self.uid = uid
        self.inbox = []
        self.pins = {}
        self.green_on = []     # Zeitpunkte, an denen Grün angeht
        self.shown = None
        self.uart_in = b""
        self.out = io.StringIO()
        self.fs = {}


def cur():
    return World.ctx


# Dateisystem pro Gerät
class _File:
    def __init__(self, ctx, name, mode):
        self.ctx, self.name, self.w = ctx, name, "w" in mode
        if self.w:
            self.buf = bytearray()
        else:
            if name not in ctx.fs:
                raise OSError(2)
            self.data, self.pos = ctx.fs[name], 0
    def read(self, n=-1):
        d = self.data[self.pos:] if n < 0 else self.data[self.pos:self.pos + n]
        self.pos += len(d)
        return d
    def write(self, b):
        self.buf += b
        return len(b)
    def close(self):
        if self.w:
            self.ctx.fs[self.name] = bytes(self.buf)
def fake_open(name, mode="r"):
    return _File(cur(), name, mode)


# utime
utime = types.ModuleType("utime")
utime.ticks_ms = lambda: World.t
utime.ticks_add = lambda a, b: a + b
utime.ticks_diff = lambda a, b: a - b
utime.sleep_ms = lambda ms: None

# machine
machine = types.ModuleType("machine")
machine.unique_id = lambda: cur().uid
def _reset():
    raise SystemExit("reset")
machine.reset = _reset

# radio
radio = types.ModuleType("radio")
radio.config = lambda **kw: None
radio.on = lambda: None
def _send_bytes(b):
    for c in World.ctxs:
        if c is not cur() and random.random() >= World.loss:
            c.inbox.append((World.t + random.randint(1, World.jitter), bytes(b), random.randint(-80, -40)))
radio.send_bytes = _send_bytes
def _receive_full():
    box = cur().inbox
    for i, (due, b, rssi) in enumerate(box):
        if due <= World.t:
            box.pop(i)
            return (b, rssi, due * 1000)
    return None
radio.receive_full = _receive_full

# microbit
microbit = types.ModuleType("microbit")
class Image:
    def __init__(self, s=""):
        self.s = s
for n in ("ASLEEP", "TARGET", "MUSIC_QUAVER", "NO", "YES", "SAD"):
    setattr(Image, n, Image(n))
microbit.Image = Image
class _Pin:
    def __init__(self, name):
        self.name = name
    def write_digital(self, v):
        c = cur()
        if self.name == "green" and v and not c.pins.get("green"):
            c.green_on.append(World.t)
        c.pins[self.name] = v
microbit.pin0, microbit.pin1, microbit.pin2 = _Pin("red"), _Pin("yellow"), _Pin("green")
class _Display:
    def show(self, x):
        cur().shown = x
    def scroll(self, *a, **k):
        pass
    def set_pixel(self, *a):
        pass
microbit.display = _Display()
class _Btn:
    def was_pressed(self):
        return False
    def is_pressed(self):
        return False
class _Logo:
    def is_touched(self):
        return False
microbit.pin_logo = _Logo()
music = types.ModuleType("music")
def _pitch(f, d, pin=None, wait=True):
    cur().beeps = getattr(cur(), "beeps", 0) + 1
music.pitch = _pitch
microbit.button_a = microbit.button_b = _Btn()
class _Uart:
    def init(self, **kw):
        pass
    def any(self):
        return len(cur().uart_in) > 0
    def read(self):
        d, cur().uart_in = cur().uart_in, b""
        return d
microbit.uart = _Uart()

gc = types.ModuleType("gc")
gc.collect = lambda: None
for m in (utime, machine, radio, microbit, music, gc):
    sys.modules[m.__name__] = m


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SRC_PATH = os.path.join(ROOT, os.environ.get("SCHWARM_DATEI", "main.py"))
swarm = knoten = observer = load("schwarm_main", SRC_PATH)
knoten.open = fake_open
SRC = open(SRC_PATH, "rb").read()


def code_ver_of(data):
    import re
    return int(re.search(rb"CODE_VERSION = (\d+)", data).group(1))


def boot_node(c):
    """Knoten (neu) starten: Code-Version kommt aus der Datei im Gerät."""
    World.ctx = c
    n = knoten.Node()
    n.code_ver = code_ver_of(c.fs["main.py"])
    return n


# ------------------------------------------------------------------ Lauf
def spread(ctxs, period, t_from, t_to):
    """Spreizung der Grün-Einschaltzeiten im Fenster, kreisförmig über die Periode."""
    last = [max([t for t in c.green_on if t_from <= t <= t_to], default=None) for c in ctxs]
    last = [t for t in last if t is not None]
    if len(last) < 2:
        return None
    ref = max(last)
    offs = sorted((ref - t) % period for t in last)
    gaps = [b - a for a, b in zip(offs, offs[1:])] + [period - offs[-1] + offs[0]]
    return period - max(gaps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", type=int, default=6)
    ap.add_argument("--loss", type=float, default=0.1)
    ap.add_argument("--jitter", type=int, default=1, help="max. Funk-Latenz in ms")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    random.seed(a.seed)
    World.loss = a.loss
    World.jitter = max(1, a.jitter)

    nodes, ctxs = [], []
    for i in range(a.nodes):
        c = Ctx(struct.pack(">II", random.getrandbits(32), random.getrandbits(32)))
        c.fs["main.py"] = SRC
        World.ctxs.append(c)
        nodes.append(boot_node(c))
        ctxs.append(c)
    gctx = Ctx(b"\x00\x00\x00\x00\xAA\xBB\xCC\xDD")
    World.ctxs.append(gctx)
    World.ctx = gctx
    with redirect_stdout(gctx.out):
        gw = observer.Gateway()

    devices = [[c, i] for i, c in enumerate(ctxs)] + [[gctx, -1]]
    reboots = [0]
    ids = [n.id for n in nodes]
    results = {}

    def run_until(t_end):
        while World.t < t_end:
            World.t += 1
            random.shuffle(devices)
            for c, i in devices:
                World.ctx = c
                with redirect_stdout(gctx.out if c is gctx else io.StringIO()):
                    try:
                        (gw if i < 0 else nodes[i]).step()
                    except SystemExit:
                        nodes[i] = boot_node(c)   # Neustart nach Update
                        reboots[0] += 1

    def report(label):
        alive = [n for n in nodes if n.silent_until is None]
        leaders = {n.leader for n in alive}
        exp = min(n.id for n in alive)
        sp = spread([c for c, n in zip(ctxs, nodes) if n.silent_until is None],
                    nodes[0].period, World.t - 3000, World.t)
        ok_leader = leaders == {exp}
        results[label] = (sp, ok_leader)
        if not a.quiet:
            print("t=%6.1fs %-34s Spreizung=%-6s Anführer=%s %s" % (
                World.t / 1000, label, sp, ",".join(swarm.short(l) for l in leaders),
                "OK" if ok_leader else "UNEINIG"))

    if not a.quiet:
        print("Knoten:", ", ".join(swarm.short(i) for i in sorted(ids)), "| Verlust %.0f%%" % (a.loss * 100))
    for s in (5, 15, 30):
        run_until(s * 1000)
        report("nach %ds" % s)

    # Anführer für 12 s ausfallen lassen
    lid = min(ids)
    World.ctx = gctx
    gctx.uart_in += b"silence %08X 12\n" % lid
    run_until(37000)
    report("Anführer %s ausgefallen" % swarm.short(lid))
    run_until(50000)
    report("Anführer zurück")

    # Resync aller + neue Periode per Gossip
    gctx.uart_in += b"resync *\n"
    run_until(51000)
    report("direkt nach resync")
    gctx.uart_in += b"period * 800\n"
    run_until(80000)
    report("30 s nach resync + period 800")
    periods = {n.period for n in nodes}

    # Ton per Funk einschalten
    gctx.uart_in += b"sound * 1\n"
    run_until(81000)
    beeping = sum(1 for c in ctxs if getattr(c, "beeps", 0) > 0)

    # Ping an einen Knoten -> ACK erwartet
    gctx.uart_in += b"ping %08X\n" % ids[0]
    run_until(84000)
    # Code-Update per Funk: ein Knoten bekommt "per USB" Version 3
    seed = max(range(len(nodes)), key=lambda i: nodes[i].id)  # absichtlich NICHT der Anführer
    new_src = SRC.replace(b"CODE_VERSION = 2", b"CODE_VERSION = 3") + b"\n# neue Version\n"
    ctxs[seed].fs["main.py"] = new_src
    nodes[seed] = boot_node(ctxs[seed])
    t_ota = World.t
    done_at = None
    while World.t < t_ota + 120000:
        run_until(World.t + 1000)
        if all(n.code_ver == 3 for n in nodes):
            done_at = World.t - t_ota
            break
    files_ok = all(c.fs["main.py"] == new_src for c in ctxs)
    run_until(World.t + 30000)
    report("30 s nach Code-Update")
    ota_ok = done_at is not None and files_ok and results["30 s nach Code-Update"][0] <= 60

    out = gctx.out.getvalue().splitlines()
    acks = [l for l in out if l.startswith("A,")]
    timeouts = [l for l in out if l.startswith("X,")]

    if not a.quiet:
        print("Piepen:", beeping, "von", len(ctxs), "| Perioden:", periods, "| ACKs:", len(acks), "| Timeouts:", len(timeouts))
        print("Code-Update: alle auf v3 nach %s s, Dateien identisch: %s, Neustarts: %d" % (
            None if done_at is None else done_at / 1000, files_ok, reboots[0]))
        print("Observer-Ausgabe (Auszug):")
        for l in [l for l in out if not l[0] in "BF"][:12]:
            print("   ", l)
    ok = (results["nach 30s"][0] is not None and results["nach 30s"][0] <= 60
          and results["nach 30s"][1]
          and results["Anführer %s ausgefallen" % swarm.short(lid)][1]
          and results["Anführer zurück"][1]
          and results["30 s nach resync + period 800"][0] <= 60
          and periods == {800} and acks and beeping == len(ctxs) and ota_ok)
    print("ERGEBNIS:", "BESTANDEN" if ok else "FEHLGESCHLAGEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
