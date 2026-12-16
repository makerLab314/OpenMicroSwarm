#!/usr/bin/env python3
"""
Schwarm-Observer am PC.

Liest die Ausgabe des Observer-micro:bits über USB, zeigt ein Live-Dashboard
und schickt Kommandos in den Schwarm. Jede Zeile wird zusätzlich als CSV
mitgeschrieben (Ordner logs/).

Auf dem Observer-micro:bit liegen main.py, sw_core.py und sw_gw.py (Ordner
microbit/kompakt/observer/). Dieses Programm meldet sich per USB ("@gw").

    pip install pyserial
    python observer.py              # Port wird automatisch gesucht
    python observer.py --port COM5  # oder fest vorgeben
    python observer.py --raw        # nur Rohdaten ausgeben, kein Dashboard

Kommandos im Dashboard (Kurz-ID = letzte 4 Hex-Stellen, * = alle):
  Framework (gibt es immer):
    silence <id|leader> <s> Ausfall simulieren
    identify <id> [s]      Gerät finden (Display blinkt)
    ping <id|*>            Erreichbarkeit prüfen
    reset <id|*>           Neustart
  Autos (Framework, an alle oder mit @<id> an eines):
    stopp / weiter         NOT-AUS für alle / wieder freigeben
    kal null               alle gleich ausgerichtet: Kurs 0 für alle
    fahr <l> <r> [ms]      Probefahrt, z. B. "@3EF2 fahr 50 50 2000"
    dreh <grad>, kurs <k>  drehen (rechts herum positiv) / auf Kurs drehen
  App (alles andere geht an die App, on_command):
    <befehl ...>           an alle, z. B. "tempo 40", "kal kompass", "period 1500"
    @<id> <befehl ...>     nur an einen Knoten, mit Bestätigung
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
HELLO_S = 3.0          # so oft "@gw" schicken, solange der Observer stumm ist
DASH_ROWS = 26         # wird per --max-nodes angepasst
FW_CMDS = ("silence", "identify", "ping", "reset")
F_LEADER, F_ALONE, F_WARMUP, F_UPDATE, F_APPERR, F_HALT, F_KIPP = 1, 2, 4, 8, 16, 32, 64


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
        self.last_line = 0.0

    def event(self, text):
        self.events.append("%s  %s" % (time.strftime("%H:%M:%S"), text))

    def node(self, nid):
        n = self.nodes.get(nid)
        if n is None:
            n = self.nodes[nid] = {"rssi": 0, "leader": None, "fw": 0, "app": 0, "status": "",
                                   "nbrs": 0, "flags": 0, "seen": 0.0, "msgs": 0}
            self.event("neuer Knoten %s" % nid[-4:])
        return n

    def feed(self, line):
        k = line.split(",", 1)[0]
        # Status- und Log-Text dürfen Kommas enthalten: nur bis dorthin trennen
        f = line.split(",", {"B": 9, "L": 2}.get(k, -1))
        now = time.monotonic()
        with self.lock:
            self.last_line = now
            try:
                if k == "B" and len(f) >= 9:
                    # B,id,rssi,anführer,merker,nachbarn,fw,app,zeit,status
                    n = self.node(f[1])
                    fw, app = int(f[6]), int(f[7])
                    if n["fw"] and fw != n["fw"]:
                        self.event("%s hat jetzt Framework v%d" % (f[1][-4:], fw))
                    if n["app"] and app != n["app"]:
                        self.event("%s hat jetzt App v%d" % (f[1][-4:], app))
                    n.update(rssi=int(f[2]), leader=f[3], flags=int(f[4]), nbrs=int(f[5]),
                             fw=fw, app=app, status=f[9] if len(f) > 9 else "", seen=now)
                elif k == "M" and len(f) >= 3:
                    n = self.nodes.get(f[1])
                    if n is not None:
                        n["msgs"] += 1
                elif k == "L" and len(f) >= 3:
                    self.event("%s: %s" % (f[1][-4:], f[2]))
                elif k == "A":
                    self.event("ACK von %s für %s (RSSI %s)" % (f[1][-4:], f[3], f[5]))
                elif k == "X":
                    self.event("KEINE Antwort von %s auf %s" % (f[1][-4:], f[3]))
                elif k == "OK":
                    self.event("gesendet: %s an %s" % (f[2], "alle" if f[3] == "FFFFFFFF" else f[3][-4:]))
                elif k == "ERR":
                    self.event("Fehler: " + ",".join(f[1:]))
                elif k == "S":
                    self.stats = f[1:]
                elif k == "G":
                    self.gateway = f[1]
                    self.event("Observer %s bereit (Framework v%s)" % (f[1][-4:], f[2]))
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
        # Geräte mit abgestürzter App können nicht Anführer sein
        ok = [i for i, n in alive.items() if not n["flags"] & F_APPERR] or list(alive)
        expected = min(ok, key=lambda i: int(i, 16))
        voters = [n for n in alive.values() if not n["flags"] & F_WARMUP and n["leader"]]
        agree = sum(1 for n in voters if n["leader"] == expected)
        return expected, agree, len(voters)

    def versions(self, alive):
        """Höchste Framework- und App-Version im Schwarm (dahin geht das Update)."""
        fw = max((n["fw"] for n in alive.values()), default=0)
        app = max((n["app"] for n in alive.values()), default=0)
        return fw, app

    # ---------------------------------------------------------------- Anzeige
    def render(self):
        with self.lock:
            alive = self.alive()
            exp, agree, voters = self.leader_status(alive)
            fw, app = self.versions(alive)
            out = []
            out.append("\033[1mmicro:bit Schwarm - Observer\033[0m   %s" % time.strftime("%H:%M:%S"))
            out.append("")
            same = all(n["fw"] == fw and n["app"] == app for n in alive.values())
            out.append("Knoten aktiv: %d   Framework v%d, App v%d  %s" % (
                len(alive), fw, app,
                "\033[32m(alle gleich)\033[0m" if same else "\033[36m(Update läuft...)\033[0m"))
            if exp:
                ok = agree == voters and voters > 0
                col = "\033[32m" if ok else "\033[33m"
                out.append("Anführer: %s%s\033[0m   Einigkeit %d/%d" % (col, exp[-4:], agree, voters))
            else:
                out.append("Anführer: -")
            out.append("")
            out.append("%-6s %-6s %-9s %-7s %-6s %-4s %-4s %-6s %-24s %s" %
                       ("ID", "RSSI", "Rolle", "glaubt", "Nachb", "FW", "App", "Msg", "App-Status", "zuletzt"))
            now = time.monotonic()
            for nid in sorted(self.nodes, key=lambda i: int(i, 16)):
                n = self.nodes[nid]
                age = now - n["seen"]
                if nid not in alive:
                    role = "\033[31mweg\033[0m      "
                elif n["flags"] & F_HALT:
                    role = "\033[41mNOT-AUS\033[0m  "
                elif n["flags"] & F_KIPP:
                    role = "\033[35mgekippt\033[0m  "
                elif n["flags"] & F_UPDATE:
                    role = "\033[36mUpdate\033[0m   "
                elif n["flags"] & F_APPERR:
                    role = "\033[31mApp-Fehl\033[0m "
                elif n["flags"] & F_WARMUP:
                    role = "Start    "
                elif n["flags"] & F_LEADER:
                    role = "\033[33mANFÜHRER\033[0m "
                elif n["flags"] & F_ALONE:
                    role = "allein   "
                else:
                    role = "Mitglied "
                out.append("%-6s %-6s %s %-7s %-6s %-4s %-4s %-6s %-24s %5.1fs" % (
                    nid[-4:], n["rssi"], role, (n["leader"] or "-")[-4:], n["nbrs"],
                    "v%d" % n["fw"], "v%d" % n["app"], n["msgs"], n["status"][:24], age))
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


def hello(ser, swarm, stop):
    """Beim micro:bit melden, damit er in den Observer-Modus wechselt.
    Wiederholen, solange er stumm ist (z. B. nach einem Neustart)."""
    while not stop.is_set():
        with swarm.lock:
            quiet = swarm.gateway is None or time.monotonic() - swarm.last_line > 2 * HELLO_S
            if quiet:
                swarm.gateway = None
        if quiet:
            try:
                ser.write(b"@gw\n")
            except serial.SerialException:
                pass
        time.sleep(HELLO_S)


def command(swarm, line):
    """Eingabe im Dashboard -> Zeile für den Observer-micro:bit ("<ziel> <befehl>")."""
    parts = line.split()
    name = parts[0].lower()
    if name in FW_CMDS:
        # Framework-Befehl: "<befehl> <id|leader|*> [arg]"
        target = swarm.resolve(parts[1]) if len(parts) > 1 else "*"
        if target is None:
            swarm.event("ID '%s' unbekannt oder nicht eindeutig" % parts[1])
            return None
        arg = parts[2] if len(parts) > 2 else {"identify": "3", "silence": "10"}.get(name, "")
        return ("%s %s %s" % (target, name, arg)).strip()
    if name.startswith("@"):
        # App-Befehl an einen Knoten: "@<id> <befehl ...>"
        target = swarm.resolve(name[1:])
        if target is None or target == "*" or len(parts) < 2:
            swarm.event("Aufruf: @<id> <befehl ...> (ID eindeutig?)")
            return None
        return "%s %s" % (target, " ".join(parts[1:]))
    # App-Befehl an alle
    return "* " + " ".join(parts)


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
    threading.Thread(target=hello, args=(ser, swarm, stop), daemon=True).start()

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
            name = line.split()[0].lower()
            if name in ("quit", "exit", "q"):
                break
            if name == "help":
                swarm.event("silence <id|leader> <s> | identify <id> [s] | ping <id|*> | reset <id|*> | <app-befehl> | @<id> <app-befehl>")
                continue
            cmd = command(swarm, line)
            if cmd:
                ser.write((cmd + "\n").encode())
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        logf.close()
        sys.stdout.write("\033[%d;1H\nLog gespeichert: %s\n" % (DASH_ROWS + 3, logpath))


if __name__ == "__main__":
    main()
