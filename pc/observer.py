#!/usr/bin/env python3
"""
Schwarm-Observer am PC.

Liest die Ausgabe des Observer-micro:bits über USB, zeigt ein Live-Dashboard
und schickt Kommandos in den Schwarm. Jede Zeile wird zusätzlich als CSV
mitgeschrieben (Ordner logs/).

    pip install pyserial
    python observer.py              # Port wird automatisch gesucht
    python observer.py --port COM5  # oder fest vorgeben
    python observer.py --raw        # nur Rohdaten ausgeben, kein Dashboard

Kommandos im Dashboard (Kurz-ID = letzte 4 Hex-Stellen, * = alle):
    resync [id|*]          Phasen durcheinanderwürfeln
    sound an|aus           alle piepen im Takt (Debug)
    period <ms>            Blinkperiode für alle setzen (verbreitet sich per Gossip)
    silence <id|leader> <s> Ausfall simulieren
    identify <id> [s]      Gerät finden (alle Lichter blinken)
    ping <id|*>            Erreichbarkeit prüfen
    reset <id|*>           Neustart
    quit
"""
import argparse
import collections
import csv
import datetime
import os
import sys
import threading
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    sys.exit("Bitte zuerst installieren:  pip install pyserial")

MICROBIT_VID = 0x0D28
ALIVE_S = 4.0
SYNC_OK_MS = 60
DASH_ROWS = 26  # wird per --max-nodes angepasst
CMD_NAMES = {1: "resync", 2: "period", 3: "silence", 4: "identify", 5: "ping", 6: "reset", 7: "sound"}
F_LEADER, F_ALONE, F_WARMUP, F_UPDATE = 1, 2, 4, 8


def find_port():
    for p in serial.tools.list_ports.comports():
        if p.vid == MICROBIT_VID:
            return p.device
    return None


class Swarm:
    def __init__(self):
        self.lock = threading.Lock()
        self.nodes = {}                       # id -> dict
        self.events = collections.deque(maxlen=7)
        self.stats = None
        self.gateway = None

    def event(self, text):
        self.events.append("%s  %s" % (time.strftime("%H:%M:%S"), text))

    def node(self, nid):
        n = self.nodes.get(nid)
        if n is None:
            n = self.nodes[nid] = {"rssi": 0, "leader": None, "ver": 0, "period": 0,
                                   "nbrs": 0, "flags": 0, "seen": 0.0, "flash_t": None, "code": 0}
            self.event("neuer Knoten %s" % nid[-4:])
        return n

    def feed(self, line):
        f = line.split(",")
        k = f[0]
        now = time.monotonic()
        with self.lock:
            try:
                if k == "B" and len(f) >= 10:
                    n = self.node(f[1])
                    n.update(rssi=int(f[2]), leader=f[3], ver=int(f[4]), period=int(f[5]),
                             nbrs=int(f[7]), flags=int(f[8]), seen=now)
                    if len(f) >= 11:
                        if n["code"] and int(f[10]) != n["code"]:
                            self.event("%s hat jetzt Code v%s" % (f[1][-4:], f[10]))
                        n["code"] = int(f[10])
                elif k == "F" and len(f) >= 4:
                    n = self.node(f[1])
                    n.update(rssi=int(f[2]), flash_t=int(f[3]), seen=now)
                elif k == "A":
                    self.event("ACK von %s für %s (RSSI %s)" % (f[1][-4:], CMD_NAMES.get(int(f[3]), f[3]), f[5]))
                elif k == "X":
                    self.event("KEINE Antwort von %s auf %s" % (f[1][-4:], CMD_NAMES.get(int(f[3]), f[3])))
                elif k == "OK":
                    self.event("gesendet: %s an %s" % (f[2], "alle" if f[3] == "FFFFFFFF" else f[3][-4:]))
                elif k == "ERR":
                    self.event("Fehler: " + ",".join(f[1:]))
                elif k == "S":
                    self.stats = f[1:]
                elif k == "G":
                    self.gateway = f[1]
                    self.event("Observer %s bereit" % f[1][-4:])
            except (ValueError, IndexError):
                pass

    # ---------------------------------------------------------------- Auswertung
    def alive(self):
        now = time.monotonic()
        return {i: n for i, n in self.nodes.items() if now - n["seen"] < ALIVE_S}

    def leader_status(self, alive):
        """Gibt (erwarteter Anführer, Anzahl einverstanden, Anzahl stimmberechtigt) zurück."""
        if not alive:
            return None, 0, 0
        expected = min(alive, key=lambda i: int(i, 16))
        voters = [n for n in alive.values() if not n["flags"] & F_WARMUP and n["leader"]]
        agree = sum(1 for n in voters if n["leader"] == expected)
        return expected, agree, len(voters)

    def sync_spread(self, alive):
        """Kreisförmige Spreizung der letzten Blink-Zeitpunkte in ms."""
        periods = [n["period"] for n in alive.values() if n["period"]]
        times = [n["flash_t"] for n in alive.values() if n["flash_t"] is not None]
        if len(times) < 2 or not periods:
            return None, None
        p = collections.Counter(periods).most_common(1)[0][0]
        ref = max(times)
        offs = sorted((ref - t) % p for t in times)
        gaps = [b - a for a, b in zip(offs, offs[1:])] + [p - offs[-1] + offs[0]]
        return p - max(gaps), p

    # ---------------------------------------------------------------- Anzeige
    def render(self):
        with self.lock:
            alive = self.alive()
            exp, agree, voters = self.leader_status(alive)
            spread, period = self.sync_spread(alive)
            out = []
            out.append("\033[1mmicro:bit Schwarm - Observer\033[0m   %s" % time.strftime("%H:%M:%S"))
            out.append("")
            if spread is None:
                sync = "-"
            else:
                mark = "\033[32mSYNCHRON\033[0m" if spread <= SYNC_OK_MS else "\033[33msynchronisiert...\033[0m"
                sync = "%s  (Spreizung %d ms bei %d ms Periode)" % (mark, spread, period)
            out.append("Knoten aktiv: %d   Blinken: %s" % (len(alive), sync))
            if exp:
                ok = agree == voters and voters > 0
                col = "\033[32m" if ok else "\033[33m"
                out.append("Anführer: %s%s\033[0m   Einigkeit %d/%d" % (col, exp[-4:], agree, voters))
            else:
                out.append("Anführer: -")
            out.append("")
            out.append("%-6s %-6s %-9s %-8s %-8s %-10s %-6s %-8s" %
                       ("ID", "RSSI", "Rolle", "glaubt", "Nachb.", "Periode", "Code", "zuletzt"))
            now = time.monotonic()
            for nid in sorted(self.nodes, key=lambda i: int(i, 16)):
                n = self.nodes[nid]
                age = now - n["seen"]
                if nid not in alive:
                    role = "\033[31mweg\033[0m     "
                elif n["flags"] & F_UPDATE:
                    role = "\033[36mUpdate\033[0m   "
                elif n["flags"] & F_WARMUP:
                    role = "Start    "
                elif n["flags"] & F_LEADER:
                    role = "\033[33mANFÜHRER\033[0m "
                elif n["flags"] & F_ALONE:
                    role = "allein   "
                else:
                    role = "Mitglied "
                out.append("%-6s %-6s %s %-8s %-8s %-10s %-6s %5.1fs" % (
                    nid[-4:], n["rssi"], role, (n["leader"] or "-")[-4:], n["nbrs"],
                    "%d/v%d" % (n["period"], n["ver"]), "v%d" % n["code"], age))
            out.append("")
            if self.stats:
                out.append("Observer-Funk: tx %s  rx %s  doppelt %s  defekt %s  fremd %s  offen %s" % tuple(self.stats[:6]))
            out.append("Ereignisse:")
            out.extend("  " + e for e in self.events)
        out = out[:DASH_ROWS]
        out += [""] * (DASH_ROWS - len(out))
        sys.stdout.write("\0337\033[H" + "".join(l + "\033[K\n" for l in out) + "\0338")
        sys.stdout.flush()

    def resolve(self, token):
        """Kurz-ID / 'leader' / '*' -> volle Hex-ID für den Observer."""
        token = token.upper()
        if token == "*":
            return "*"
        with self.lock:
            if token == "LEADER":
                exp, _, _ = self.leader_status(self.alive())
                return exp
            hits = [i for i in self.nodes if i.endswith(token)]
        return hits[0] if len(hits) == 1 else None


def reader(ser, swarm, logw, raw, stop):
    while not stop.is_set():
        try:
            line = ser.readline().decode("utf-8", "replace").strip()
        except serial.SerialException as e:
            swarm.event("Serielle Verbindung verloren: %s" % e)
            stop.set()
            return
        if not line:
            continue
        logw.writerow([datetime.datetime.now().isoformat(timespec="milliseconds"), line])
        if raw:
            print(line)
        swarm.feed(line)


def main():
    ap = argparse.ArgumentParser(description="micro:bit Schwarm-Observer")
    ap.add_argument("--port")
    ap.add_argument("--raw", action="store_true", help="nur Rohdaten ausgeben")
    ap.add_argument("--logdir", default="logs")
    ap.add_argument("--max-nodes", type=int, default=12, help="Zeilen für die Knotentabelle")
    args = ap.parse_args()
    global DASH_ROWS
    DASH_ROWS = max(26, args.max_nodes + 16)

    port = args.port or find_port()
    if not port:
        sys.exit("Kein micro:bit gefunden. Ist der Observer per USB angeschlossen? (--port angeben)")
    ser = serial.Serial(port, 115200, timeout=0.5)
    os.makedirs(args.logdir, exist_ok=True)
    logpath = os.path.join(args.logdir, "schwarm_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
    logf = open(logpath, "w", newline="", encoding="utf-8")
    logw = csv.writer(logf)
    logw.writerow(["pc_zeit", "zeile"])

    swarm = Swarm()
    stop = threading.Event()
    threading.Thread(target=reader, args=(ser, swarm, logw, args.raw, stop), daemon=True).start()

    if args.raw:
        try:
            while not stop.is_set():
                time.sleep(0.2)
        except KeyboardInterrupt:
            pass
        logf.close()
        return

    if os.name == "nt":
        os.system("")  # ANSI-Farben unter Windows aktivieren
    sys.stdout.write("\033[2J\033[%d;1H" % (DASH_ROWS + 2))

    def painter():
        while not stop.is_set():
            swarm.render()
            time.sleep(0.5)
    threading.Thread(target=painter, daemon=True).start()

    try:
        while not stop.is_set():
            sys.stdout.write("\033[%d;1H\033[J> " % (DASH_ROWS + 2))
            sys.stdout.flush()
            line = input().strip()
            if not line:
                continue
            parts = line.split()
            name = parts[0].lower()
            if name in ("quit", "exit", "q"):
                break
            if name == "help":
                swarm.event("resync [id|*] | period <ms> | sound an|aus | silence <id|leader> <s> | identify <id> [s] | ping <id|*> | reset <id|*>")
                continue
            if name == "sound":
                if len(parts) < 2 or parts[1] not in ("0", "1", "an", "aus"):
                    swarm.event("Aufruf: sound an | sound aus")
                    continue
                cmd = "sound * %d" % (1 if parts[1] in ("1", "an") else 0)
            elif name == "period":
                if len(parts) < 2 or not parts[1].isdigit():
                    swarm.event("Aufruf: period <ms>")
                    continue
                cmd = "period * %s" % parts[1]
            else:
                target = swarm.resolve(parts[1]) if len(parts) > 1 else "*"
                if target is None:
                    swarm.event("ID '%s' unbekannt oder nicht eindeutig" % parts[1])
                    continue
                arg = parts[2] if len(parts) > 2 else {"identify": "3", "silence": "10"}.get(name, "")
                cmd = ("%s %s %s" % (name, target, arg)).strip()
            ser.write((cmd + "\n").encode())
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        logf.close()
        sys.stdout.write("\033[%d;1H\nLog gespeichert: %s\n" % (DASH_ROWS + 3, logpath))


if __name__ == "__main__":
    main()
