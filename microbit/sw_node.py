# OpenMicroSwarm Framework, Teil 2/4: der Schwarm-Knoten
# Nachbarn, Anführerwahl, Befehle, Anzeige und die Schnittstelle für die App.

from sw_core import *
from microbit import display, pin_logo, uart, Image
import gc
import struct
import random
import machine
import utime
import sw_ota

# Nachbarn
BEACON_MS = 1000
BEACON_JITTER = 200
NEIGHBOR_TIMEOUT = 3500  # so lange still = gilt als weg
NEIGHBOR_FORGET = 10000
WARMUP_MS = 2500  # Startphase, Anführer steht noch nicht fest

LOG_GAP_MS = 250  # swarm.log höchstens 4x pro Sekunde

IMG_LEADER = Image("00000:90909:99999:99999:00000")
IMG_BLANK = Image("00000:00000:00000:00000:00000")

# App-Modul laden (eigene Funktion, damit die Simulation sie ersetzen kann)
def load_app_module():
	gc.collect()
	return __import__("app")

# Ein Schwarm-Mitglied. Dieses Objekt bekommt die App als "swarm".
class Node:
	def __init__(self, fw_ver):
		now = utime.ticks_ms()
		self.id = device_id()
		self.link = Link(self.id)
		self.vers = [fw_ver, self._app_version()]
		self.serve_ok = [True, False]  # nur funktionierenden Code weitergeben
		self.silent_until = None
		self.ident_until = None
		self.hold_until = None
		self._hold_img = None
		self._want = None
		self._shown = None
		self._logo_down = None
		self._ubuf = b""
		self._last_ack = (None, 0)
		self._last_log = tadd(now, -LOG_GAP_MS)
		self.app = None
		self.app_err = None
		self._mod = None
		self.ota = sw_ota.Updater(self)
		self._start(now)
		self._load_app()

	# (Neu-)Start: Nachbarn vergessen
	def _start(self, now):
		self.boot = now
		self.nbrs = {}
		self.leader = self.id
		self.alive = 0
		self.next_beacon = tadd(now, random.randrange(BEACON_MS))

	# Läuft ständig: hören, melden, App laufen lassen, anzeigen.
	# Gibt True zurück, wenn dieser micro:bit zum Observer werden soll.
	def step(self):
		now = utime.ticks_ms()
		self._logo(now)

		# Ausfall gespielt? Dann tot stellen
		if self.silent_until is not None:
			if tdiff(now, self.silent_until) < 0:
				self.link.drain()
				self._render(now)
				return self._check_pc()
			self.silent_until = None
			self._start(now)
			self._restart_app()

		while True:
			p = self.link.poll()
			if p is None:
				break
			self._handle(p, utime.ticks_ms())

		now = utime.ticks_ms()
		self.ota.step(now)
		if tdiff(now, self.next_beacon) >= 0:
			self._beacon(now)
		self._update_leader(now)
		self._call("loop", now)
		self._render(now)
		return self._check_pc()

	# Hat sich pc/observer.py per USB gemeldet?
	def _check_pc(self):
		if not uart.any():
			return False
		self._ubuf = (self._ubuf + (uart.read() or b""))[-16:]
		return b"@gw" in self._ubuf

	# Vor dem Wechsel in den Observer-Modus
	def shutdown(self):
		self._call("stop")
		self.app = None

	# ---------- Schnittstelle für die App (swarm.xyz) ----------

	# Bin ich gerade Anführer?
	def is_leader(self):
		return self.leader == self.id

	# Startphase vorbei? Vorher ist der Anführer noch nicht sicher.
	def ready(self):
		return tdiff(utime.ticks_ms(), self.boot) >= WARMUP_MS

	# IDs aller lebenden Nachbarn
	def neighbors(self):
		now = utime.ticks_ms()
		return [nid for nid, e in self.nbrs.items() if tdiff(now, e[0]) <= NEIGHBOR_TIMEOUT]

	def now(self):
		return utime.ticks_ms()

	def short(self, nid):
		return short(nid)

	# Nachricht an alle (to=BROADCAST) oder an eine ID schicken.
	# relay=True: wird über mehrere Sprünge weitergereicht.
	def send(self, data, to=BROADCAST, relay=False):
		if isinstance(data, str):
			data = data.encode()
		if relay:
			self.link.send(T_MSGR, data, dst=to, ttl=DEFAULT_TTL)
		else:
			self.link.send(T_MSG, data, dst=to)

	# Text an den Observer schicken (erscheint im PC-Dashboard)
	def log(self, txt, force=False):
		now = utime.ticks_ms()
		print("LOG", txt)
		if not force and tdiff(now, self._last_log) < LOG_GAP_MS:
			return
		self._last_log = now
		self.link.send(T_LOG, str(txt).encode()[:MSG_MAX], ttl=DEFAULT_TTL)

	# Bild/Text aufs Display. Mit ms > 0: so lange festhalten.
	def show(self, img, ms=0):
		if ms > 0:
			self.hold_until = tadd(utime.ticks_ms(), ms)
			self._hold_img = img
			self._shown = None
		else:
			self._want = img

	# Text durchlaufen lassen (App-Bilder warten so lange)
	def scroll(self, txt):
		now = utime.ticks_ms()
		display.scroll(txt, delay=70, wait=False)
		self.hold_until = tadd(now, len(txt) * 6 * 70 + 300)
		self._hold_img = None
		self._shown = None

	# ---------- App laden und aufrufen ----------

	# VERSION aus app.py lesen, ohne sie auszuführen
	def _app_version(self):
		try:
			f = open("app.py", "rb")
		except OSError:
			return 0
		head = f.read(400)
		f.close()
		for line in head.split(b"\n"):
			if line.startswith(b"VERSION"):
				num = b""
				for c in line.split(b"=")[1]:
					if 48 <= c <= 57:
						num += bytes((c,))
					elif num:
						break
				return int(num.decode()) if num else 0
		return 0

	def _load_app(self):
		if not self.vers[APP]:
			return
		try:
			self._mod = load_app_module()
		except Exception as e:
			self._app_fail(e)
			return
		self._restart_app()

	def _restart_app(self):
		if self._mod is None:
			return
		try:
			self.app = self._mod.App(self)
			self.app_err = None
			self.serve_ok[APP] = True
		except Exception as e:
			self._app_fail(e)

	# App-Funktion aufrufen. Fehler in der App legen nicht den Schwarm lahm.
	def _call(self, name, *args):
		if self.app is None:
			return None
		fn = getattr(self.app, name, None)
		if fn is None:
			return None
		try:
			return fn(*args)
		except Exception as e:
			self._app_fail(e)
			return None

	# App abstellen, Fehler melden. Der Knoten bleibt im Schwarm und
	# holt sich eine reparierte App, sobald es eine neuere VERSION gibt.
	def _app_fail(self, e):
		self.app = None
		self.serve_ok[APP] = False
		gc.collect()
		msg = "%s %s" % (type(e).__name__, e)
		self.app_err = msg
		try:
			import sys
			sys.print_exception(e)
		except Exception:
			print("App-Fehler:", msg)
		self.log("App-Fehler: " + msg, True)
		self.scroll("App " + type(e).__name__)

	# ---------- Nachbarn und Anführer ----------

	# "Ich lebe"-Nachricht senden
	def _beacon(self, now):
		flags = 0
		if self.leader == self.id:
			flags |= F_LEADER
		if self.alive == 0:
			flags |= F_ALONE
		if not self.ready():
			flags |= F_WARMUP
		if self.ota.dl:
			flags |= F_UPDATE
		if self.app_err:
			flags |= F_APPERR
		st = self._call("status")
		if st is None:
			st = b""
		elif not isinstance(st, bytes):
			st = str(st).encode()
		payload = struct.pack(BEACON_FMT, self.leader, flags, min(255, self.alive),
							self.vers[FW], self.vers[APP]) + st[:STATUS_MAX]
		self.link.send(T_BEACON, payload)
		self.next_beacon = tadd(now, BEACON_MS + random.randint(-BEACON_JITTER, BEACON_JITTER))

	# Nachbar hat sich gemeldet: [zuletzt, Signal, FW-Version, App-Version, Merker]
	def _seen(self, nid, now, rssi, fw=None, app=None, flags=0):
		e = self.nbrs.get(nid)
		if e is None:
			self.nbrs[nid] = [now, rssi, fw or 0, app or 0, flags]
		else:
			e[0] = now
			e[1] = rssi
			if fw is not None:
				e[2] = fw
				e[3] = app
				e[4] = flags

	# Anführer = kleinste ID, die noch lebt
	# Geräte mit abgestürzter App zählen nicht: Sie können nichts koordinieren.
	# (Haben alle einen App-Fehler, bleibt jeder sein eigener Anführer.)
	def _update_leader(self, now):
		best = None if self.app_err else self.id
		alive = 0
		for nid in list(self.nbrs):
			e = self.nbrs[nid]
			age = tdiff(now, e[0])
			if age > NEIGHBOR_FORGET:
				del self.nbrs[nid]
			elif age <= NEIGHBOR_TIMEOUT:
				alive += 1
				if not e[4] & F_APPERR and (best is None or nid < best):
					best = nid
		self.alive = alive
		self.leader = self.id if best is None else best

	# Was tun mit einer Nachricht?
	def _handle(self, p, now):
		t = p.typ
		if t == T_BEACON and len(p.payload) >= BEACON_LEN:
			_ld, fl, _n, fw, app = struct.unpack(BEACON_FMT, p.payload[:BEACON_LEN])
			self._seen(p.src, now, p.rssi, fw, app, fl)
			self._call("on_status", p.src, text(p.payload[BEACON_LEN:]))
			self.ota.check(p.src, fw, app, fl, now)
		elif t == T_MSG or t == T_MSGR:
			if t == T_MSG:
				self._seen(p.src, now, p.rssi)
			self._call("on_message", p.src, p.payload)
		elif t == T_CMD:
			self._on_cmd(p, now)
		elif t == T_REQ and p.dst == self.id and len(p.payload) >= REQ_LEN:
			self.ota.serve(p)
		elif t == T_DATA and self.ota.dl and len(p.payload) > DATA_HDR:
			self.ota.data(p, now)

	# ---------- Befehle vom Observer ----------

	# Befehl bestätigen
	def _ack(self, p):
		rssi = max(-128, min(127, p.rssi))
		self.link.send(T_ACK, struct.pack(ACK_FMT, p.seq, rssi), dst=p.src, ttl=DEFAULT_TTL)
		self._last_ack = (p.seq, utime.ticks_ms())

	# Befehl ausführen. Befehle sind Text, z. B. "silence 10".
	# Was das Framework nicht kennt, bekommt die App (on_command).
	def _on_cmd(self, p, now):
		words = text(p.payload).split()
		if not words:
			return
		directed = p.dst == self.id
		# Doppelt? Nur nochmal bestätigen, nicht nochmal ausführen
		if p.dup:
			seq, t = self._last_ack
			if directed and not (seq == p.seq and tdiff(now, t) < 250):
				self._ack(p)
			return
		if directed:
			self._ack(p)

		cmd = words[0]
		arg = 0
		if len(words) > 1 and words[1].isdigit():
			arg = int(words[1])
		if cmd == "silence":
			self._call("stop")
			self.silent_until = tadd(now, max(1, min(600, arg or 10)) * 1000)
		elif cmd == "identify":
			self.ident_until = tadd(now, max(1, min(60, arg or 3)) * 1000)
		elif cmd == "ping":
			pass
		elif cmd == "reset":
			self._call("stop")
			utime.sleep_ms(100)
			machine.reset()
		else:
			self._call("on_command", words)

	# ---------- Logo, Anzeige ----------

	# Logo kurz berühren: Info (ID, Nachbarn, Anführer, Versionen)
	# Logo 1 s halten: Liste der Nachbarn mit Signalstärke
	# Die Tasten A und B gehören ganz der App.
	def _logo(self, now):
		t = pin_logo.is_touched()
		if t:
			if self._logo_down is None:
				self._logo_down = now
		elif self._logo_down is not None:
			if tdiff(now, self._logo_down) >= 1000:
				txt = self._nbr_list(now)
			else:
				txt = "%s N%d L%s F%d A%d" % (short(self.id), self.alive, short(self.leader),
											self.vers[FW], self.vers[APP])
				if self.app_err:
					txt += " " + self.app_err
			self._logo_down = None
			self.scroll(txt)

	# Lebende Nachbarn als Text: "3EF2:-52 C7F3:-61"
	def _nbr_list(self, now):
		out = []
		for nid in sorted(self.nbrs):
			e = self.nbrs[nid]
			if tdiff(now, e[0]) <= NEIGHBOR_TIMEOUT:
				out.append("%s:%d" % (short(nid), e[1]))
		return " ".join(out) or "keine"

	# Display: Framework-Anzeigen haben Vorrang, sonst zeigt die App ihr Bild
	def _render(self, now):
		if self.silent_until is not None:
			img = Image.ASLEEP
		elif self.ident_until is not None and tdiff(now, self.ident_until) < 0:
			img = Image.TARGET if (now // 125) % 2 else IMG_BLANK
		else:
			self.ident_until = None
			if self.hold_until is not None:
				if tdiff(now, self.hold_until) < 0:
					if self._hold_img is not None:
						self._put(self._hold_img)
					return  # sonst läuft gerade Text durch
				self.hold_until = None
				self._hold_img = None
			dl = self.ota.dl
			if dl and dl.n:
				img = len(dl.chunks) * 25 // dl.n  # Fortschritt 0-25
			elif self.app is not None:
				img = self._want
			elif self.app_err:
				img = Image.SAD
			elif self.leader == self.id and self.ready():
				img = IMG_LEADER
			else:
				img = str(min(9, self.alive))
		self._put(img)

	def _put(self, img):
		if img is None:
			return
		if img is not self._shown and img != self._shown:
			if isinstance(img, int):
				display.show(Image(":".join("".join("9" if r * 5 + c < img else "0" for c in range(5)) for r in range(5))))
			else:
				display.show(img)
			self._shown = img

# ==================== START ====================
def start(fw_ver):
	dev = Node(fw_ver)
	while True:
		if dev.step():
			# pc/observer.py hat sich gemeldet: ab jetzt Observer.
			# Den Observer-Teil erst jetzt laden, das spart Speicher.
			dev.shutdown()
			dev = None
			gc.collect()
			import sw_gw
			dev = sw_gw.Gateway(fw_ver)
		utime.sleep_ms(1)
