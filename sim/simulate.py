#!/usr/bin/env python3
"""
Simulation ohne Hardware: führt den ECHTEN micro:bit-Code (Framework-Module
sw_*.py + main.py und die App app.py) mit nachgebauter Hardware aus.
Alle Schwarm-Geräte bekommen dieselben Dateien, der Observer seine eigenen.
Die Autos (Servos, Kompass, Fahren) prüft sim/autos.py.

    python sim/simulate.py --nodes 6 --loss 0.1
    SCHWARM_ORDNER=kompakt python sim/simulate.py   # die Dateien aus microbit/kompakt testen

Geprüft wird: Synchronisation, Einigkeit über den Anführer, Neuwahl bei Ausfall,
Resync, Gossip der Periode, Ton, ACKs, App-Update vom Anführer aus, eine
abstürzende App (Schwarm läuft weiter, Reparatur per Funk) und ein
Framework-Update.
"""
import argparse
import importlib.util
import io
import os
import random
import re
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
        self.beeps = 0
        self.pwm = {}       # Pin -> Tastgrad (write_analog) oder None
        self.phys = None    # Fahrphysik (sim/autos.py), sonst steht das Gerät flach


def cur():
    return World.ctx


# Dateisystem pro Gerät
class _File:
    def __init__(self, ctx, name, mode):
        self.ctx, self.name, self.w, self.text = ctx, name, "w" in mode, "b" not in mode
        if self.w:
            self.buf = bytearray()
        else:
            if name not in ctx.fs:
                raise OSError(2)
            self.data, self.pos = ctx.fs[name], 0
    def read(self, n=-1):
        d = self.data[self.pos:] if n < 0 else self.data[self.pos:self.pos + n]
        self.pos += len(d)
        return d.decode() if self.text else d
    def write(self, b):
        self.buf += b.encode() if isinstance(b, str) else b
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
utime.sleep_us = lambda us: None

# machine
machine = types.ModuleType("machine")
machine.unique_id = lambda: cur().uid
def _reset():
    raise SystemExit("reset")
machine.reset = _reset
def _pulse(pin, level, timeout):
    p = cur().phys
    return p.echo_us(timeout) if p else -2
machine.time_pulse_us = _pulse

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
for n in ("ASLEEP", "TARGET", "MUSIC_QUAVER", "NO", "YES", "SAD", "SURPRISED"):
    setattr(Image, n, Image(n))
Image.ALL_ARROWS = [Image("ARROW_" + d) for d in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")]
microbit.Image = Image
class _Pin:
    def __init__(self, name):
        self.name = name
    def write_digital(self, v):
        c = cur()
        if self.name == "green" and v and not c.pins.get("green"):
            c.green_on.append(World.t)
        c.pins[self.name] = v
        c.pwm[self.name] = None
    def write_analog(self, v):
        cur().pwm[self.name] = v
    def set_analog_period_microseconds(self, us):
        assert us == 20000
    def read_digital(self):
        return 0
microbit.pin0, microbit.pin1, microbit.pin2 = _Pin("red"), _Pin("yellow"), _Pin("green")
microbit.pin8, microbit.pin16 = _Pin("trig"), _Pin("echo")
# Lage und Magnetfeld: ohne Fahrphysik liegt das Gerät still und flach
class _Acc:
    def get_values(self):
        p = cur().phys
        return p.acc() if p else (0, 0, -1000)
class _Compass:
    def _m(self):
        p = cur().phys
        return p.mag() if p else (20000, 0, -40000)
    def get_x(self):
        return self._m()[0]
    def get_y(self):
        return self._m()[1]
    def get_z(self):
        return self._m()[2]
microbit.accelerometer = _Acc()
microbit.compass = _Compass()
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
    cur().beeps += 1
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


DIR = os.path.join(ROOT, os.environ.get("SCHWARM_ORDNER", ""))
sys.path.insert(0, DIR)
import sw_core, sw_node, sw_ota, sw_fahr   # noqa: E402  (die Framework-Module)
sys.path.insert(0, os.path.join(DIR, "observer") if os.path.isdir(os.path.join(DIR, "observer")) else DIR)
import sw_gw   # noqa: E402
fw = sw_node
for _m in (sw_node, sw_ota, sw_fahr):
    _m.open = fake_open
# Alle Dateien, die ein Gerät bekommt (wie beim Aufspielen per USB).
# Reihenfolge wie FILES in sw_core.py (dort im Kompakt-Ordner umbenannt)
FILE_NAMES = ("sw_core.py", "sw_node.py", "sw_ota.py", "sw_fahr.py", "main.py", "app.py")
FILES = {n: open(os.path.join(DIR, n), "rb").read() for n in FILE_NAMES[:-1]}
SRC = FILES["main.py"]
# Die Prüfungen bauen auf der Glühwürmchen-App auf (Blinken, period, sound)
APP_SRC = FILES["app.py"] = open(os.path.join(ROOT, "apps", "gluehwuermchen.py"), "rb").read()

# Jedes Gerät bekommt seine EIGENE Kopie der App aus seinem Dateisystem
_compiled = {}
def sim_load_app():
    src = cur().fs["app.py"]
    code = _compiled.get(src)
    if code is None:
        code = _compiled[src] = compile(src, "app.py", "exec")
    mod = types.ModuleType("app")
    exec(code, mod.__dict__)
    return mod
fw.load_app_module = sim_load_app


def fw_ver_of(data):
    return int(re.search(rb"FW_VERSION ?= ?(\d+)", data).group(1))


def app_with(version, extra=b""):
    """Neue App-Version erzeugen (wie: app.py ändern + VERSION erhöhen)."""
    src = re.sub(rb"(?m)^VERSION ?= ?\d+", b"VERSION = %d" % version, APP_SRC)
    return src + b"\n" + extra + b"\n# App v%d\n" % version


def boot(c):
    """Gerät (neu) starten. Die FW-Version kommt aus der Datei im Gerät,
    weil die Simulation main.py nur einmal lädt."""
    World.ctx = c
    return fw.Node(fw_ver_of(c.fs["main.py"]))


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

    # Alle Schwarm-Geräte bekommen DIESELBEN Dateien
    nodes, ctxs = [], []
    for i in range(a.nodes):
        c = Ctx(struct.pack(">II", random.getrandbits(32), random.getrandbits(32)))
        c.fs.update(FILES)
        World.ctxs.append(c)
        nodes.append(boot(c))
        ctxs.append(c)
    # Der Observer hat sw_gw.py, deshalb startet main.py dort den Observer
    gctx = Ctx(b"\x00\x00\x00\x00\xAA\xBB\xCC\xDD")
    World.ctxs.append(gctx)
    World.ctx = gctx
    with redirect_stdout(gctx.out):
        gw = [sw_gw.Gateway(fw_ver_of(FILES["main.py"]))]
    gctx.uart_in = b"@gw\n"   # pc/observer.py meldet sich

    devices = [[c, i] for i, c in enumerate(ctxs)] + [[gctx, -1]]
    reboots = [0]
    ids = [n.id for n in nodes]
    results = {}
    checks = []

    def check(name, ok):
        checks.append((name, bool(ok)))
        if not a.quiet:
            print("   %-55s %s" % (name, "ok" if ok else "FEHLER"))

    def run_until(t_end):
        while World.t < t_end:
            World.t += 1
            random.shuffle(devices)
            for c, i in devices:
                World.ctx = c
                with redirect_stdout(gctx.out if c is gctx else io.StringIO()):
                    if i < 0:
                        gw[0].step()
                        continue
                    try:
                        nodes[i].step()
                    except SystemExit:
                        nodes[i] = boot(c)   # Neustart nach Update
                        reboots[0] += 1

    def pc(line):
        gctx.uart_in += line.encode() + b"\n"

    def report(label):
        alive = [n for n in nodes if n.silent_until is None]
        leaders = {n.leader for n in alive}
        # Geräte mit abgestürzter App können nicht Anführer sein
        exp = min([n.id for n in alive if not n.app_err] or [n.id for n in alive])
        per = [n.app.period for n in alive if n.app]
        sp = spread([c for c, n in zip(ctxs, nodes) if n.silent_until is None and n.app],
                    max(set(per), key=per.count) if per else 1200, World.t - 3000, World.t)
        ok_leader = leaders == {exp}
        results[label] = (sp, ok_leader)
        if not a.quiet:
            print("t=%6.1fs %-36s Spreizung=%-6s Anführer=%s %s" % (
                World.t / 1000, label, sp, ",".join(fw.short(l) for l in leaders),
                "OK" if ok_leader else "UNEINIG"))
        return sp, ok_leader

    def synced(label):
        sp, ok = report(label)
        return sp is not None and sp <= 60 and ok

    def spread_until(pred, limit_ms):
        t0 = World.t
        while World.t < t0 + limit_ms:
            run_until(World.t + 1000)
            if pred():
                return (World.t - t0) / 1000
        return None

    if not a.quiet:
        print("Knoten:", ", ".join(fw.short(i) for i in sorted(ids)), "| Verlust %.0f%%" % (a.loss * 100))
    for s in (5, 15):
        run_until(s * 1000)
        report("nach %ds" % s)
    run_until(30000)
    out = gctx.out.getvalue().splitlines()
    check("Observer meldet sich beim PC", any(l.startswith("G,") for l in out))
    check("nach 30 s synchron + Anführer einig", synced("nach 30s"))

    # Anführer für 12 s ausfallen lassen
    lid = min(ids)
    pc("%08X silence 12" % lid)
    run_until(37000)
    check("Neuwahl während Anführer %s ausfällt" % fw.short(lid), report("Anführer ausgefallen")[1])
    run_until(50000)
    check("Anführer zurück", report("Anführer zurück")[1])

    # Resync aller + neue Periode per Gossip (App-Befehle)
    pc("* resync")
    run_until(51000)
    report("direkt nach resync")
    pc("* period 800")
    run_until(80000)
    check("30 s nach resync + period 800 synchron", synced("30 s nach resync + period 800"))
    check("Periode 800 überall", {n.app.period for n in nodes} == {800})

    pc("* sound an")
    run_until(81000)
    check("Ton an auf allen", all(c.beeps > 0 for c in ctxs))

    # Ping an einen Knoten -> ACK erwartet
    pc("%08X ping" % ids[0])
    run_until(84000)
    out = gctx.out.getvalue().splitlines()
    check("ACK auf ping", any(l.startswith("A,%08X" % ids[0]) for l in out))

    # --- App-Update: neue app.py "per USB" auf den ANFÜHRER, Schwarm verteilt sie
    lead = min(range(len(nodes)), key=lambda i: nodes[i].id)
    app2 = app_with(2)
    ctxs[lead].fs["app.py"] = app2
    nodes[lead] = boot(ctxs[lead])
    t = spread_until(lambda: all(n.vers[1] == 2 and n.app for n in nodes), 120000)
    check("App v2 vom Anführer an alle verteilt (%s s)" % t, t is not None
          and all(c.fs["app.py"] == app2 for c in ctxs))
    run_until(World.t + 30000)
    check("30 s nach App-Update synchron", synced("30 s nach App-Update"))

    # --- Kaputte App v3 auf den ANFÜHRER (wie beim Test auf echter Hardware):
    # der Schwarm läuft weiter, nichts wird verteilt, ein anderer wird Anführer
    bad = lead
    app3 = app_with(3, b"App.loop = lambda self, now: 1 // 0")
    ctxs[bad].fs["app.py"] = app3
    nodes[bad] = boot(ctxs[bad])
    run_until(World.t + 15000)
    out = gctx.out.getvalue().splitlines()
    check("kaputte App: Knoten meldet Fehler im Dashboard",
          any(l.startswith("L,%08X,App-Fehler" % nodes[bad].id) for l in out))
    check("kaputte App wird NICHT verteilt",
          all(n.vers[1] == 2 for i, n in enumerate(nodes) if i != bad))
    check("Anführer trotzdem einig", report("mit kaputter App")[1])
    check("Gerät mit kaputter App ist nicht mehr Anführer",
          all(n.leader != nodes[bad].id for n in nodes))

    # --- Reparierte App v4 auf einen anderen Knoten: heilt auch den kaputten per Funk
    other = next(i for i in range(len(nodes)) if i != bad)
    app4 = app_with(4)
    ctxs[other].fs["app.py"] = app4
    nodes[other] = boot(ctxs[other])
    t = spread_until(lambda: all(n.vers[1] == 4 and n.app for n in nodes), 120000)
    check("reparierte App v4 überall, auch auf dem kaputten (%s s)" % t, t is not None)

    # --- Framework-Update: neue main.py auf einen beliebigen Knoten
    fw_old = fw_ver_of(SRC)
    new_src = re.sub(rb"FW_VERSION ?= ?\d+", b"FW_VERSION = %d" % (fw_old + 1), SRC, count=1) + b"\n# neue Version\n"
    ctxs[bad].fs["main.py"] = new_src
    nodes[bad] = boot(ctxs[bad])
    t = spread_until(lambda: all(n.vers[0] == fw_old + 1 for n in nodes), 180000)
    check("Framework v%d an alle verteilt (%s s)" % (fw_old + 1, t),
          t is not None and all(c.fs["main.py"] == new_src for c in ctxs)
          and all(c.fs[n] == FILES[n] for c in ctxs for n in FILE_NAMES[:4])
          and all(c.fs["app.py"] == app4 for c in ctxs))
    run_until(World.t + 30000)
    check("30 s nach Framework-Update synchron", synced("30 s nach Framework-Update"))

    out = gctx.out.getvalue().splitlines()
    if not a.quiet:
        print("Neustarts durch Updates: %d | ACKs: %d | Timeouts: %d" % (
            reboots[0], sum(l.startswith("A,") for l in out), sum(l.startswith("X,") for l in out)))
        print("Observer-Ausgabe (Auszug):")
        for l in [l for l in out if l[0] not in "BM"][:14]:
            print("   ", l)
    ok = all(c[1] for c in checks)
    print("ERGEBNIS:", "BESTANDEN" if ok else "FEHLGESCHLAGEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
