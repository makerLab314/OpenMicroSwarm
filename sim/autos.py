#!/usr/bin/env python3
"""
Simulation der Autos ohne Hardware: führt das ECHTE Framework (mit
sw_fahr.py) und die echten Apps aus und baut dazu die Fahrphysik nach:
zwei 360-Grad-Servos mit ungenauem Stillstand, Kompass mit Störfeld durch
Servos und Akku, micro:bit in zufälliger Lage eingebaut, Beschleunigung,
Ultraschall und eine Arena mit Wänden.

    python sim/autos.py
    python sim/autos.py --autos 6 --loss 0.2
    SCHWARM_ORDNER=kompakt python sim/autos.py   # die Dateien aus microbit/kompakt

Geprüft wird: Kalibrieren aller Autos auf einmal, Kurs 0 für alle, genaue
Drehungen, App-Wechsel per Funk, Kompass-Konsens (mit und ohne Fahren, mit
Rauschen), Not-Aus, Hochheben, Wischen (Abprallen an Wänden, Abdeckung)
und der Glühwürmchen-Tanz.
"""
import argparse
import io
import math
import os
import random
import re
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simulate as S  # noqa: E402  (nachgebaute Hardware + Framework)

APPS = os.path.join(S.ROOT, "apps")
ARENA = (300, 200)  # cm
CELL = 25  # Raster für die Abdeckung beim Wischen

# Alle 24 Arten, den micro:bit achsenparallel einzubauen (Drehmatrizen)
MOUNTS = []
for perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
    for sx in (1, -1):
        for sy in (1, -1):
            for sz in (1, -1):
                m = [[0] * 3 for _ in range(3)]
                for i, (p, sg) in enumerate(zip(perm, (sx, sy, sz))):
                    m[i][p] = sg
                det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                       - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                       + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
                if det == 1:
                    MOUNTS.append(m)


def mat(m, v):
    return [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]


class Phys:
    """Ein Auto in der Arena. Kurs (yaw) rechts herum, 0 = Norden (+y)."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.yaw = random.uniform(0, 360)
        self.x = random.uniform(40, ARENA[0] - 40)
        self.y = random.uniform(40, ARENA[1] - 40)
        self.mount = random.choice(MOUNTS)
        self.hard = [random.uniform(-15000, 15000) for _ in range(3)]
        self.trim = (random.uniform(-20, 20), random.uniform(-20, 20))
        self.gain = (random.uniform(0.85, 1.15), random.uniform(0.85, 1.15))
        self.lifted = False
        self.spike = 0
        self.blocked = False
        self.hits = 0
        self.cells = set()

    def _wheel(self, name, i):
        d = self.ctx.pwm.get(name)
        if d is None:
            return 0.0
        us = d * 20000 / 1023 - 1500 - self.trim[i]
        if abs(us) < 20:  # Totbereich
            return 0.0
        return max(-1.0, min(1.0, us / 350)) * self.gain[i]

    def wheels(self):
        return self._wheel("yellow", 0), -self._wheel("green", 1)  # rechts gespiegelt

    def step(self, ms):
        if self.spike:
            self.spike -= 1
        l, r = self.wheels()
        if self.lifted or (l == 0 and r == 0):
            return
        self.yaw = (self.yaw + (l - r) * 110 * ms / 1000) % 360
        v = (l + r) / 2 * 20 * ms / 1000  # cm
        a = math.radians(self.yaw)
        nx, ny = self.x + v * math.sin(a), self.y + v * math.cos(a)
        if 8 <= nx <= ARENA[0] - 8 and 8 <= ny <= ARENA[1] - 8:
            self.x, self.y = nx, ny
            self.blocked = False
            self.cells.add((int(nx // CELL), int(ny // CELL)))
        elif not self.blocked:
            self.blocked = True  # gegen die Wand: kurzer Stoß
            self.hits += 1
            self.spike = 25

    def acc(self):
        if self.lifted:
            v = [0, -866, -500]  # schräg in der Hand
        else:
            v = [0, 0, -1000]
        if self.spike:
            v[0] += 1200
        v = mat(self.mount, v)
        return tuple(int(x + random.uniform(-8, 8)) for x in v)

    def mag(self):
        a = math.radians(self.yaw)
        m = [20000 * math.cos(a), 20000 * math.sin(a), -40000]
        m = mat(self.mount, m)
        return tuple(int(m[i] + self.hard[i] + random.uniform(-150, 150)) for i in range(3))

    def echo_us(self, timeout):
        a = math.radians(self.yaw)
        dx, dy = math.sin(a), math.cos(a)
        ds = []
        if dx > 1e-6:
            ds.append((ARENA[0] - self.x) / dx)
        if dx < -1e-6:
            ds.append(-self.x / dx)
        if dy > 1e-6:
            ds.append((ARENA[1] - self.y) / dy)
        if dy < -1e-6:
            ds.append(-self.y / dy)
        d = max(0, min(ds) - 6)
        t = int(d * 58)
        return t if t < timeout and random.random() > 0.05 else -1


def app_src(name, version):
    src = open(os.path.join(APPS, name + ".py"), encoding="utf-8").read()
    if os.environ.get("SCHWARM_ORDNER"):
        # die Apps genauso verkleinern wie für den micro:bit
        sys.path.insert(0, os.path.join(S.ROOT, "..", "tools"))
        import kompakt
        src = kompakt.compact_app(src)
    return re.sub(r"(?m)^VERSION ?= ?\d+", "VERSION = %d" % version, src).encode()


def spread(angles):
    """kleinster Winkelbereich, der alle Kurse enthält"""
    a = sorted(x % 360 for x in angles)
    gaps = [b - c for c, b in zip(a, a[1:])] + [360 - a[-1] + a[0]]
    return 360 - max(gaps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--autos", type=int, default=4)
    ap.add_argument("--loss", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    random.seed(a.seed)
    S.World.loss = a.loss

    files = dict(S.FILES)
    files["app.py"] = app_src("kalibrieren", 1)
    ctxs, nodes, phys = [], [], []
    for i in range(a.autos):
        c = S.Ctx(bytes(random.getrandbits(8) for _ in range(8)))
        c.fs.update(files)
        c.phys = Phys(c)
        S.World.ctxs.append(c)
        ctxs.append(c)
        phys.append(c.phys)
        nodes.append(S.boot(c))
    gctx = S.Ctx(b"\x00\x00\x00\x00\xAA\xBB\xCC\xDD")
    S.World.ctxs.append(gctx)
    S.World.ctx = gctx
    with redirect_stdout(gctx.out):
        gw = S.sw_gw.Gateway(S.fw_ver_of(files["main.py"]))
    ids = [n.id for n in nodes]
    checks = []

    def check(name, ok, info=""):
        checks.append(bool(ok))
        if not a.quiet:
            print("   %-58s %s %s" % (name, "ok" if ok else "FEHLER", info))

    def run(ms):
        end = S.World.t + ms
        while S.World.t < end:
            S.World.t += 1
            for p in phys:
                p.step(1)
            order = list(range(len(nodes))) + [-1]
            random.shuffle(order)
            for i in order:
                if i < 0:
                    S.World.ctx = gctx
                    with redirect_stdout(gctx.out):
                        gw.step()
                    continue
                S.World.ctx = ctxs[i]
                with redirect_stdout(io.StringIO()):
                    try:
                        nodes[i].step()
                    except SystemExit:
                        nodes[i] = S.boot(ctxs[i])

    def pc(line):
        gctx.uart_in += line.encode() + b"\n"

    def moving(i):
        return any(v != 0 for v in phys[i].wheels())

    def heads():
        return [n.car.heading() for n in nodes]

    def new_app(name, version):
        src = app_src(name, version)
        ctxs[0].fs["app.py"] = src
        S.World.ctx = ctxs[0]
        nodes[0] = S.boot(ctxs[0])
        t0 = S.World.t
        while S.World.t < t0 + 120000:
            run(1000)
            if all(n.vers[1] == version and n.app for n in nodes):
                return (S.World.t - t0) / 1000
        return None

    if not a.quiet:
        print("Autos:", ", ".join(S.fw.short(i) for i in ids), "| Verlust %.0f%%" % (a.loss * 100))

    run(3000)
    check("ohne Kalibrierung: kein Kurs, Räder aus", all(h is None for h in heads())
          and not any(moving(i) for i in range(len(nodes))))

    # --- Kalibrieren: alle auf einmal
    pc("* kal kompass")
    run(1500)
    check("kal kompass: alle drehen sich", all(moving(i) for i in range(len(nodes))))
    run(10000)
    check("kal kompass: alle kalibriert, Räder wieder aus",
          all(n.car.k[11] in (1, -1) for n in nodes) and not any(moving(i) for i in range(len(nodes))),
          [int(n.car.k[11]) for n in nodes])
    check("kal.txt gespeichert", all("kal.txt" in c.fs for c in ctxs))

    # --- Alle gleich hinstellen (wie von Hand), dann Kurs 0 für alle
    for p in phys:
        p.yaw = 30.0
    run(500)
    pc("* kal null")
    run(1000)
    h = heads()
    check("kal null: alle zeigen Kurs 0", all(x is not None and min(x, 360 - x) <= 4 for x in h), h)

    # --- Drehen
    for i in range(len(nodes)):
        pc("%08X dreh 90" % ids[i])
    run(4000)
    err = [round((p.yaw - 120 + 540) % 360 - 180, 1) for p in phys]
    check("dreh 90: genau auf +-6 Grad", all(abs(e) <= 6 for e in err), err)
    pc("* kurs 270")
    run(5000)
    err = [round((p.yaw - 300 + 540) % 360 - 180, 1) for p in phys]
    check("kurs 270 (an alle): genau auf +-6 Grad", all(abs(e) <= 6 for e in err), err)

    # --- App-Wechsel per Funk: Konsens
    t = new_app("konsens", 2)
    check("App konsens per Funk an alle (%s s)" % t, t is not None)
    for p in phys:
        p.yaw = random.uniform(0, 360)
    sp0 = spread([p.yaw for p in phys])
    run(20000)
    sp = spread([p.yaw for p in phys])
    check("Konsens: einig auf eine Richtung (vorher %d Grad)" % sp0, sp <= 15, "Spreizung %.0f" % sp)

    for p in phys:  # Platz zum Fahren
        p.x, p.y = ARENA[0] / 2 + random.uniform(-30, 30), ARENA[1] / 2 + random.uniform(-30, 30)
    start = [(p.x, p.y) for p in phys]
    pc("* tempo 40")
    run(5000)
    moved = [math.hypot(p.x - s[0], p.y - s[1]) for p, s in zip(phys, start)]
    sp = spread([p.yaw for p in phys])
    check("tempo 40: alle fahren in dieselbe Richtung", min(moved) > 20 and sp <= 20,
          "Strecke >= %.0f cm, Spreizung %.0f" % (min(moved), sp))

    # --- Not-Aus
    mark = len(gctx.out.getvalue())
    pc("* stopp")
    run(400)
    check("stopp: alle Räder aus", not any(moving(i) for i in range(len(nodes))))
    run(3500)
    out = gctx.out.getvalue()[mark:].splitlines()
    halted = {l.split(",")[1] for l in out if l.startswith("B,") and int(l.split(",")[4]) & 32}
    check("stopp: Dashboard sieht Not-Aus bei allen", len(halted) == len(nodes))
    pc("* weiter")
    run(1000)
    check("weiter: alle fahren wieder", all(moving(i) for i in range(len(nodes))))
    pc("%08X silence 3" % ids[2])
    run(300)
    check("silence: Räder dieses Autos sofort aus", not moving(2) and moving(0))
    run(4000)
    check("nach silence: fährt wieder mit", moving(2))

    # --- Hochheben
    phys[1].lifted = True
    phys[1].spike = 25
    run(200)
    check("hochgehoben: Räder sofort aus", not moving(1) and nodes[1].car.upset)
    run(2000)
    check("in der Hand: bleibt aus", not moving(1))
    phys[1].lifted = False
    run(2500)
    check("wieder hingestellt: fährt nach ca. 1,5 s weiter", moving(1) and not nodes[1].car.upset)

    pc("* tempo 0")
    run(1500)
    check("tempo 0: alle halten", not any(abs(sum(phys[i].wheels())) > 0.05 for i in range(len(nodes))))

    # --- Rauschen: der Schwarm zerfällt
    pc("* rauschen 360")
    sps = []
    for _ in range(10):
        run(2000)
        sps.append(spread([p.yaw for p in phys]))
    check("rauschen 360: keine Einigung mehr", max(sps) > 60, "max. Spreizung %.0f" % max(sps))
    pc("* rauschen 0")
    run(15000)
    sp = spread([p.yaw for p in phys])
    check("rauschen 0: wieder einig", sp <= 15, "Spreizung %.0f" % sp)

    # --- Wischen
    t = new_app("wischen", 3)
    check("App wischen per Funk an alle (%s s)" % t, t is not None)
    for p in phys:
        p.cells = set()
        p.hits = 0
    pc("* tempo 60")
    turns = [0] * len(nodes)
    last = [None] * len(nodes)
    for _ in range(180):
        run(1000)
        for i, n in enumerate(nodes):
            k = n.app.kurs if n.app else None
            if k != last[i]:
                turns[i] += 1
                last[i] = k
    cells = set().union(*(p.cells for p in phys))
    total = (ARENA[0] // CELL) * (ARENA[1] // CELL)
    check("wischen: alle drehen an Wänden ab und fahren weiter", min(turns) >= 4,
          "Richtungswechsel %s, Wandkontakte %s" % (turns, [p.hits for p in phys]))
    check("wischen: nach 3 min mind. 50 % der Fläche", len(cells) >= 0.5 * total,
          "%d von %d Feldern" % (len(cells), total))
    pc("* tempo 0")
    run(2000)

    # --- Tanz
    t = new_app("tanz", 4)
    check("App tanz per Funk an alle (%s s)" % t, t is not None)
    run(40000)
    last = [n.app.last for n in nodes]
    per = nodes[0].app.period
    offs = sorted((max(last) - x) % per for x in last)
    gaps = [b - c for c, b in zip(offs, offs[1:])] + [per - offs[-1] + offs[0]]
    check("Tanz: alle wackeln im selben Takt", per - max(gaps) <= 80, "Spreizung %d ms" % (per - max(gaps)))

    ok = all(checks)
    print("ERGEBNIS:", "BESTANDEN" if ok else "FEHLGESCHLAGEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
