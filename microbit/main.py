# OpenMicroSwarm - Framework (Schicht 1)
#
# Diese Datei ist auf ALLEN micro:bits gleich, auch auf dem Observer am PC.
# Sie regelt alles, was jede Schwarm-Anwendung braucht:
#   - Funk und Weiterleiten über mehrere Sprünge (Mesh)
#   - Nachbarn erkennen und Anführer wählen
#   - Code per Funk verteilen (diese Datei UND die App)
#   - Observer-Modus: Ein micro:bit wird zum Observer, sobald
#     pc/observer.py sich per USB meldet. Keine Rolle einstellen!
#
# Die eigentliche Anwendung steht in app.py (Schicht 2).
# Wie eine App aussieht, steht in app.py und in der README.
#
# AUFS GERÄT KOMMT kompakt/main.py (diese Datei ist mit Kommentaren zu groß
# für den Speicher). Nach Änderungen: python tools/kompakt.py
#
# Bei jeder Änderung an DIESER Datei um 1 erhöhen, dann verteilt sie sich per Funk:
FW_VERSION = 1

from microbit import display, pin_logo, uart, Image
import gc
import radio
import struct
import random
import machine
import utime

# Funk: auf allen Geräten gleich lassen.
# Anderes Team im Raum? Dann einen anderen CHANNEL nehmen (0-83).
CHANNEL = 42
GROUP = 17
POWER = 6
PKT_LEN = 128
QUEUE = 24

# Erkennungszeichen, damit fremde Funkpakete ignoriert werden
MAGIC = 0xA7
VERSION = 3  # Protokoll-Version
BROADCAST = 0xFFFFFFFF

# Kopf jeder Nachricht: magic, version, typ, ttl, von, an, nummer
HDR = ">BBBBIIH"
HDR_LEN = 14
MSG_MAX = PKT_LEN - HDR_LEN  # 114 Byte Nutzdaten

# Nachrichtenarten
T_BEACON = 1  # "Ich lebe" + Versionen + App-Status, ca. jede Sekunde
T_MSG = 2  # App-Nachricht an direkte Nachbarn
T_CMD = 3  # Befehl vom Observer (Text)
T_ACK = 4  # "Befehl angekommen"
T_REQ = 5  # "Schick mir Stück Nr. X von Datei Y"
T_DATA = 6  # ein Stück Code
T_MSGR = 7  # App-Nachricht, wird durchs Netz weitergereicht
T_LOG = 8  # Text an den Observer (swarm.log), wird weitergereicht

# Was in den Nachrichten drinsteht
BEACON_FMT = ">IBBHH"  # Anführer, Merker, Nachbarn, FW-Version, App-Version
BEACON_LEN = 10
STATUS_MAX = 24  # danach: Status-Text der App
REQ_FMT = ">BHH"  # Datei, Version, Stück-Nr.
REQ_LEN = 5
DATA_FMT = ">BHHHHI"  # Datei, Version, Nr., Anzahl, Länge, Prüfsumme
DATA_HDR = 13
ACK_FMT = ">Hb"  # bestätigte Nummer, Signalstärke beim Knoten
ACK_LEN = 3

# Merker im Beacon
F_LEADER = 1
F_ALONE = 2
F_WARMUP = 4
F_UPDATE = 8
F_APPERR = 16

# Diese Nachrichten reichen die Knoten weiter (max. 3 Mal)
RELAY_TYPES = (T_CMD, T_ACK, T_MSGR, T_LOG)
DEFAULT_TTL = 3
DEDUP_MS = 15000
DEDUP_MAX = 96
RELAY_JITTER_MS = (5, 40)

# Dateien, die per Funk verteilt werden: Nr. 0 = Framework, Nr. 1 = App
FILES = ("main.py", "app.py")
FW = 0
APP = 1

# Eigene ID aus der Seriennummer, jedes Gerät hat eine andere
def device_id():
	u = bytes(machine.unique_id()) + b"\x00" * 8
	a, b = struct.unpack(">II", u[:8])
	nid = (a ^ b) & 0xFFFFFFFF
	if nid == 0 or nid == BROADCAST:
		nid = 1
	return nid

# Kurzform der ID zum Anzeigen
def short(nid):
	return "%04X" % (nid & 0xFFFF)

# Bytes -> Text, ohne bei kaputten Zeichen abzustürzen
def _text(b):
	try:
		return b.decode()
	except Exception:
		return ""

# Kurzformen fürs Rechnen mit Zeit
def _add(t, d):
	return utime.ticks_add(t, d)

def _diff(a, b):
	return utime.ticks_diff(a, b)

# Prüfsumme (Adler-32), um kaputte Updates zu erkennen
def adler(a, b, data):
	for x in data:
		a = (a + x) % 65521
		b = (b + a) % 65521
	return a, b

# App-Modul laden (eigene Funktion, damit die Simulation sie ersetzen kann)
def load_app_module():
	gc.collect()
	return __import__("app")

# Eine empfangene Nachricht
class Packet:
	def __init__(self, typ, ttl, src, dst, seq, payload, rssi, dup):
		self.typ = typ
		self.ttl = ttl
		self.src = src
		self.dst = dst
		self.seq = seq
		self.payload = payload
		self.rssi = rssi
		self.dup = dup

# ==================== FUNK ====================

# Alles rund ums Senden und Empfangen
class Link:
	def __init__(self, nid, promiscuous=False, relay=True):
		radio.config(channel=CHANNEL, group=GROUP, power=POWER,
					length=PKT_LEN, queue=QUEUE)
		radio.on()
		self.id = nid
		self.promiscuous = promiscuous
		self.relay = relay

		self._seq = random.getrandbits(16)
		self._seen = {}
		self._outbox = []

		self.n_tx = 0
		self.n_rx = 0
		self.n_dup = 0
		self.n_bad = 0
		self.n_foreign = 0
		self.n_relay = 0

	# Nachricht zusammenbauen
	def build(self, typ, payload=b"", dst=BROADCAST, ttl=0):
		self._seq = (self._seq + 1) & 0xFFFF
		seq = self._seq
		pkt = struct.pack(HDR, MAGIC, VERSION, typ, ttl, self.id, dst, seq) + payload
		if len(pkt) > PKT_LEN:
			raise ValueError("Nachricht zu lang (max %d Byte)" % MSG_MAX)
		return seq, pkt

	def send(self, typ, payload=b"", dst=BROADCAST, ttl=0, delay_ms=0):
		seq, pkt = self.build(typ, payload, dst, ttl)
		self.transmit(pkt, delay_ms)
		return seq, pkt

	# Sofort senden oder für gleich vormerken
	def transmit(self, pkt, delay_ms=0):
		if delay_ms > 0:
			self._outbox.append((utime.ticks_add(utime.ticks_ms(), delay_ms), pkt))
		else:
			radio.send_bytes(pkt)
			self.n_tx += 1

	# Nächste Nachricht holen (Vorgemerktes vorher rausschicken)
	def poll(self):
		now = utime.ticks_ms()
		if self._outbox:
			keep = []
			for due, pkt in self._outbox:
				if utime.ticks_diff(now, due) >= 0:
					radio.send_bytes(pkt)
					self.n_tx += 1
				else:
					keep.append((due, pkt))
			self._outbox = keep
		while True:
			try:
				m = radio.receive_full()
			except Exception:
				self.n_bad += 1
				continue
			if m is None:
				return None
			p = self._parse(m[0], m[1], now)
			if p is not None:
				return p

	# Alles Empfangene wegwerfen
	def drain(self):
		while radio.receive_full() is not None:
			pass

	# Nachricht prüfen, Doppelte aussortieren, evtl. weiterreichen
	def _parse(self, msg, rssi, now):
		if len(msg) < HDR_LEN:
			self.n_bad += 1
			return None
		magic, ver, typ, ttl, src, dst, seq = struct.unpack(HDR, msg[:HDR_LEN])
		if magic != MAGIC or ver != VERSION:
			self.n_foreign += 1
			return None
		if src == self.id:
			return None
		self.n_rx += 1

		dup = False
		if typ in RELAY_TYPES:
			key = (src, seq)
			dup = key in self._seen
			if dup:
				self.n_dup += 1
			else:
				self._remember(src, seq, now)
		if not dup:
			if (self.relay and ttl > 0 and typ in RELAY_TYPES
					and dst != self.id):
				b = bytearray(msg)
				b[3] = ttl - 1
				self.transmit(bytes(b), random.randint(*RELAY_JITTER_MS))
				self.n_relay += 1
		if not (dst == BROADCAST or dst == self.id or self.promiscuous):
			return None

		if dup and not (typ == T_CMD and dst == self.id):
			return None
		return Packet(typ, ttl, src, dst, seq, msg[HDR_LEN:], rssi, dup)

	# Merken, was schon da war (Altes fliegt raus)
	def _remember(self, src, seq, now):
		self._seen[(src, seq)] = now
		if len(self._seen) > DEDUP_MAX:
			for k in list(self._seen):
				if utime.ticks_diff(now, self._seen[k]) > DEDUP_MS:
					del self._seen[k]
			if len(self._seen) > DEDUP_MAX:
				items = sorted(self._seen.items(), key=lambda kv: utime.ticks_diff(now, kv[1]))
				self._seen = dict(items[:DEDUP_MAX * 3 // 4])

# ==================== SCHWARM-KNOTEN ====================

# Nachbarn
BEACON_MS = 1000
BEACON_JITTER = 200
NEIGHBOR_TIMEOUT = 3500  # so lange still = gilt als weg
NEIGHBOR_FORGET = 10000
WARMUP_MS = 2500  # Startphase, Anführer steht noch nicht fest

# Code-Update
CHUNK = 100  # Byte pro Funkpaket
UPD_RETRY_MS = 80
UPD_TRIES = 8
UPD_ROUNDS = 12  # so oft Lieferant wechseln, dann aufgeben
UPD_PAUSE_MS = 30000

LOG_GAP_MS = 250  # swarm.log höchstens 4x pro Sekunde

IMG_LEADER = Image("00000:90909:99999:99999:00000")
IMG_SILENT = Image.ASLEEP
IMG_IDENT = Image.TARGET
IMG_BLANK = Image("00000:00000:00000:00000:00000")
IMG_APPERR = Image.SAD

# Ein laufender Download (Framework oder App)
class Download:
	def __init__(self, fi, ver, src, now):
		self.fi = fi  # welche Datei (0 = main.py, 1 = app.py)
		self.ver = ver
		self.src = src  # wen wir fragen
		self.n = 0  # Anzahl Stücke (kommt mit dem ersten Stück)
		self.total = 0
		self.csum = 0
		self.chunks = []
		self.a = 1
		self.b = 0
		self.last = _add(now, -UPD_RETRY_MS)
		self.tries = 0
		self.rounds = 0

# Ein Schwarm-Mitglied. Dieses Objekt bekommt die App als "swarm".
class Node:
	def __init__(self):
		now = utime.ticks_ms()
		self.id = device_id()
		self.link = Link(self.id)
		self.vers = [FW_VERSION, self._app_version()]
		self.sizes = [self._scan(FW), self._scan(APP)]  # (Länge, Prüfsumme)
		self.serve_ok = [True, False]  # nur funktionierenden Code weitergeben
		self._f = None
		self._fi = None
		self._fidx = 0
		self.upd = None
		self.upd_block = None
		self.silent_until = None
		self.ident_until = None
		self.hold_until = None
		self._hold_img = None
		self._want = None
		self._shown = None
		self._logo_down = None
		self._ubuf = b""
		self._last_ack = (None, 0)
		self._last_log = _add(now, -LOG_GAP_MS)
		self.app = None
		self.app_err = None
		self._mod = None
		self._start(now)
		self._load_app()

	# (Neu-)Start: Nachbarn vergessen
	def _start(self, now):
		self.boot = now
		self.nbrs = {}
		self.leader = self.id
		self.alive = 0
		self.next_beacon = _add(now, random.randrange(BEACON_MS))

	# Läuft ständig: hören, melden, App laufen lassen, anzeigen.
	# Gibt True zurück, wenn dieser micro:bit zum Observer werden soll.
	def step(self):
		now = utime.ticks_ms()
		self._logo(now)

		# Ausfall gespielt? Dann tot stellen
		if self.silent_until is not None:
			if _diff(now, self.silent_until) < 0:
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
		self._upd_step(now)
		if _diff(now, self.next_beacon) >= 0:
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
		return _diff(utime.ticks_ms(), self.boot) >= WARMUP_MS

	# IDs aller lebenden Nachbarn
	def neighbors(self):
		now = utime.ticks_ms()
		return [nid for nid, e in self.nbrs.items() if _diff(now, e[0]) <= NEIGHBOR_TIMEOUT]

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
	def log(self, text, force=False):
		now = utime.ticks_ms()
		print("LOG", text)
		if not force and _diff(now, self._last_log) < LOG_GAP_MS:
			return
		self._last_log = now
		self.link.send(T_LOG, str(text).encode()[:MSG_MAX], ttl=DEFAULT_TTL)

	# Bild/Text aufs Display. Mit ms > 0: so lange festhalten.
	def show(self, img, ms=0):
		if ms > 0:
			self.hold_until = _add(utime.ticks_ms(), ms)
			self._hold_img = img
			self._shown = None
		else:
			self._want = img

	# Text durchlaufen lassen (App-Bilder warten so lange)
	def scroll(self, txt):
		now = utime.ticks_ms()
		display.scroll(txt, delay=70, wait=False)
		self.hold_until = _add(now, len(txt) * 6 * 70 + 300)
		self._hold_img = None
		self._shown = None

	# ---------- App laden und aufrufen ----------

	# VERSION aus app.py lesen, ohne sie auszuführen
	def _app_version(self):
		try:
			f = open(FILES[APP], "rb")
		except OSError:
			return 0
		head = f.read(400)
		f.close()
		for line in head.split(b"\n"):
			if line.startswith(b"VERSION"):
				try:
					return int(line.split(b"=")[1].split(b"#")[0].strip())
				except Exception:
					return 0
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
		msg = "%s %s" % (type(e).__name__, e)
		self.app_err = msg
		try:
			import sys
			sys.print_exception(e)
		except Exception:
			print("App-Fehler:", msg)
		self.log("App-Fehler: " + msg, force=True)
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
		if self.upd:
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
		self.next_beacon = _add(now, BEACON_MS + random.randint(-BEACON_JITTER, BEACON_JITTER))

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

	# Kann dieser Nachbar Datei fi in Version ver liefern?
	def _can_serve(self, e, fi, ver, now):
		if e[2 + fi] != ver or _diff(now, e[0]) > NEIGHBOR_TIMEOUT:
			return False
		return fi == FW or not e[4] & F_APPERR

	# Anführer = kleinste ID, die noch lebt
	def _update_leader(self, now):
		best = self.id
		alive = 0
		for nid in list(self.nbrs):
			age = _diff(now, self.nbrs[nid][0])
			if age > NEIGHBOR_FORGET:
				del self.nbrs[nid]
			elif age <= NEIGHBOR_TIMEOUT:
				alive += 1
				if nid < best:
					best = nid
		self.alive = alive
		self.leader = best

	# Was tun mit einer Nachricht?
	def _handle(self, p, now):
		t = p.typ
		if t == T_BEACON and len(p.payload) >= BEACON_LEN:
			_ld, fl, _n, fw, app = struct.unpack(BEACON_FMT, p.payload[:BEACON_LEN])
			self._seen(p.src, now, p.rssi, fw, app, fl)
			self._call("on_status", p.src, _text(p.payload[BEACON_LEN:]))
			self._check_versions(p.src, fw, app, fl, now)
		elif t == T_MSG or t == T_MSGR:
			if t == T_MSG:
				self._seen(p.src, now, p.rssi)
			self._call("on_message", p.src, p.payload)
		elif t == T_CMD:
			self._on_cmd(p, now)
		elif t == T_REQ and p.dst == self.id and len(p.payload) >= REQ_LEN:
			self._serve(p)
		elif t == T_DATA and self.upd and len(p.payload) > DATA_HDR:
			self._upd_data(p, now)

	# ---------- Befehle vom Observer ----------

	# Befehl bestätigen
	def _ack(self, p):
		rssi = max(-128, min(127, p.rssi))
		self.link.send(T_ACK, struct.pack(ACK_FMT, p.seq, rssi), dst=p.src, ttl=DEFAULT_TTL)
		self._last_ack = (p.seq, utime.ticks_ms())

	# Befehl ausführen. Befehle sind Text, z. B. "silence 10".
	# Was das Framework nicht kennt, bekommt die App (on_command).
	def _on_cmd(self, p, now):
		words = _text(p.payload).split()
		if not words:
			return
		directed = p.dst == self.id
		# Doppelt? Nur nochmal bestätigen, nicht nochmal ausführen
		if p.dup:
			seq, t = self._last_ack
			if directed and not (seq == p.seq and _diff(now, t) < 250):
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
			self.silent_until = _add(now, max(1, min(600, arg or 10)) * 1000)
		elif cmd == "identify":
			self.ident_until = _add(now, max(1, min(60, arg or 3)) * 1000)
		elif cmd == "ping":
			pass
		elif cmd == "reset":
			self._call("stop")
			utime.sleep_ms(100)
			machine.reset()
		else:
			self._call("on_command", words)

	# ---------- Code-Update per Funk ----------

	# Datei einmal durchlesen: Länge + Prüfsumme
	def _scan(self, fi):
		try:
			f = open(FILES[fi], "rb")
		except OSError:
			return 0, 0
		n, a, b = 0, 1, 0
		while True:
			d = f.read(CHUNK)
			if not d:
				break
			n += len(d)
			a, b = adler(a, b, d)
		f.close()
		return n, (b << 16) | a

	# Stück Nr. i aus Datei fi lesen (ohne seek, der Reihe nach)
	def _chunk(self, fi, i):
		if self._f is None or self._fi != fi or i < self._fidx:
			self._close()
			self._f = open(FILES[fi], "rb")
			self._fi = fi
			self._fidx = 0
		while self._fidx < i:
			self._f.read(CHUNK)
			self._fidx += 1
		self._fidx += 1
		return self._f.read(CHUNK)

	def _close(self):
		if self._f:
			self._f.close()
		self._f = None

	# Nachbar hat neuere Versionen? Erst das Framework holen, dann die App.
	# Eine App, die beim Nachbarn abstürzt, wird nicht geholt.
	def _check_versions(self, src, fw, app, flags, now):
		if self.upd or self.upd_block is not None:
			return
		if fw > self.vers[FW]:
			self._upd_begin(FW, fw, src, now)
		elif app > self.vers[APP] and not flags & F_APPERR:
			self._upd_begin(APP, app, src, now)

	# Nachbar fragt nach einem Stück meines Codes
	def _serve(self, p):
		fi, ver, i = struct.unpack(REQ_FMT, p.payload[:REQ_LEN])
		if fi > APP or not self.serve_ok[fi] or ver != self.vers[fi]:
			return
		size, csum = self.sizes[fi]
		n = (size + CHUNK - 1) // CHUNK
		if not size or i >= n:
			return
		head = struct.pack(DATA_FMT, fi, ver, i, n, size, csum)
		self.link.send(T_DATA, head + self._chunk(fi, i))

	def _upd_begin(self, fi, ver, src, now):
		gc.collect()
		self.upd = Download(fi, ver, src, now)

	# Nächstes Stück anfragen, bei Funkstille nochmal / anderen Nachbarn fragen
	def _upd_step(self, now):
		d = self.upd
		if self.upd_block is not None and _diff(now, self.upd_block) >= 0:
			self.upd_block = None
		if not d or _diff(now, d.last) < UPD_RETRY_MS:
			return
		if d.tries >= UPD_TRIES:
			# Lieferant antwortet nicht: anderen Nachbarn mit dem Code nehmen.
			# Bisherige Stücke bleiben erhalten.
			d.rounds += 1
			if d.rounds > UPD_ROUNDS:
				self._upd_fail(now)
				return
			others = [i for i, e in self.nbrs.items() if self._can_serve(e, d.fi, d.ver, now)]
			if others:
				d.src = random.choice(others)
			d.tries = 0
		self.link.send(T_REQ, struct.pack(REQ_FMT, d.fi, d.ver, len(d.chunks)), dst=d.src)
		d.last = now
		d.tries += 1

	# Ein Stück ist angekommen (auch mitgehörte Antworten an andere zählen)
	def _upd_data(self, p, now):
		d = self.upd
		fi, ver, i, n, total, csum = struct.unpack(DATA_FMT, p.payload[:DATA_HDR])
		if fi != d.fi or ver != d.ver or i != len(d.chunks):
			return
		if i == 0:
			d.n, d.total, d.csum = n, total, csum
		elif n != d.n or csum != d.csum:
			return
		data = p.payload[DATA_HDR:]
		try:
			d.chunks.append(data)
		except MemoryError:
			self._upd_fail(now)
			return
		d.a, d.b = adler(d.a, d.b, data)
		d.last = _add(now, -UPD_RETRY_MS)
		d.tries = 0
		d.rounds = 0
		if len(d.chunks) == d.n:
			self._upd_finish(now)

	# Alles da: prüfen, speichern, neu starten
	def _upd_finish(self, now):
		d = self.upd
		size = sum(len(c) for c in d.chunks)
		if size != d.total or ((d.b << 16) | d.a) != d.csum:
			self._upd_fail(now)
			return
		self._close()
		self._call("stop")
		f = open(FILES[d.fi], "wb")
		for c in d.chunks:
			f.write(c)
		f.close()
		display.show(Image.YES)
		utime.sleep_ms(300)
		machine.reset()

	def _upd_fail(self, now):
		self.upd = None
		gc.collect()
		self.upd_block = _add(now, UPD_PAUSE_MS)  # Pause, dann neuer Versuch
		self.show(Image.SAD, 1000)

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
			if _diff(now, self._logo_down) >= 1000:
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
			if _diff(now, e[0]) <= NEIGHBOR_TIMEOUT:
				out.append("%s:%d" % (short(nid), e[1]))
		return " ".join(out) or "keine"

	# Display: Framework-Anzeigen haben Vorrang, sonst zeigt die App ihr Bild
	def _render(self, now):
		if self.silent_until is not None:
			img = IMG_SILENT
		elif self.ident_until is not None and _diff(now, self.ident_until) < 0:
			img = IMG_IDENT if (now // 125) % 2 else IMG_BLANK
		else:
			self.ident_until = None
			if self.hold_until is not None:
				if _diff(now, self.hold_until) < 0:
					if self._hold_img is None:
						return  # Text läuft gerade durch
					img = self._hold_img
					self._put(img)
					return
				self.hold_until = None
				self._hold_img = None
			if self.upd and self.upd.n:
				img = len(self.upd.chunks) * 25 // self.upd.n  # Fortschritt 0-25
			elif self.app is not None:
				img = self._want
			elif self.app_err:
				img = IMG_APPERR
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

# ==================== OBSERVER ====================

# Hört alles mit und gibt es per USB an den PC.
# Jeder micro:bit wird zum Observer, sobald pc/observer.py "@gw" schickt.
RETRY_MS = 300
MAX_TRIES = 6  # Wiederholungen pro Befehl
STATS_MS = 5000

IMG_OBSERVER = Image("00000:09990:90909:09990:00000")

def _hex(b):
	return "".join("%02x" % x for x in b)

class Gateway:
	def __init__(self):
		uart.init(baudrate=115200)
		self.id = device_id()
		self.link = Link(self.id, promiscuous=True, relay=False)
		self.pending = {}
		self.buf = b""
		self.next_stats = utime.ticks_add(utime.ticks_ms(), STATS_MS)
		self.blink_until = 0
		display.show(IMG_OBSERVER)
		self._hello()

	def _hello(self):
		print("G,%08X,%d,bereit" % (self.id, FW_VERSION))

	def step(self):
		while True:
			p = self.link.poll()
			if p is None:
				break
			self._on_packet(p)
		self._read_pc()
		self._retries()
		now = utime.ticks_ms()
		if utime.ticks_diff(now, self.next_stats) >= 0:
			l = self.link
			print("S,%d,%d,%d,%d,%d,%d" % (l.n_tx, l.n_rx, l.n_dup, l.n_bad,
										l.n_foreign, len(self.pending)))
			self.next_stats = utime.ticks_add(now, STATS_MS)
		display.set_pixel(4, 4, 9 if utime.ticks_diff(now, self.blink_until) < 0 else 0)
		return False

	# Funk -> PC
	def _on_packet(self, p):
		now = utime.ticks_ms()
		self.blink_until = utime.ticks_add(now, 40)
		t = p.typ
		if t == T_BEACON and len(p.payload) >= BEACON_LEN:
			ld, fl, n, fw, app = struct.unpack(BEACON_FMT, p.payload[:BEACON_LEN])
			st = _text(p.payload[BEACON_LEN:]).replace("\n", " ")
			print("B,%08X,%d,%08X,%d,%d,%d,%d,%d,%s" % (p.src, p.rssi, ld, fl, n, fw, app, now, st))
		elif t == T_MSG or t == T_MSGR:
			print("M,%08X,%08X,%d,%d,%s" % (p.src, p.dst, p.rssi, now, _hex(p.payload[:16])))
		elif t == T_LOG:
			print("L,%08X,%s" % (p.src, _text(p.payload).replace("\n", " ")))
		elif t == T_ACK and len(p.payload) >= ACK_LEN and p.dst == self.id:
			seq, nr = struct.unpack(ACK_FMT, p.payload[:ACK_LEN])
			e = self.pending.pop(seq, None)
			if e is not None:
				print("A,%08X,%d,%s,%d,%d,%d" % (p.src, seq, e[4], nr, p.rssi, now))

	# Befehle vom PC einlesen
	def _read_pc(self):
		if not uart.any():
			return
		data = uart.read()
		if not data:
			return
		self.buf += data
		if len(self.buf) > 256:
			self.buf = self.buf[-256:]
		while b"\n" in self.buf:
			line, self.buf = self.buf.split(b"\n", 1)
			try:
				self._command(line.decode().strip())
			except Exception as e:
				print("ERR,%s" % e)

	# Zeile vom PC: "<ziel> <befehl ...>", ziel = Hex-ID oder * (alle)
	def _command(self, line):
		if not line:
			return
		if line == "@gw":
			self._hello()
			return
		parts = line.split(None, 1)
		if len(parts) < 2:
			print("ERR,Aufruf: <ziel|*> <befehl>")
			return
		dst = BROADCAST if parts[0] == "*" else int(parts[0], 16)
		text = parts[1]
		name = text.split()[0]
		seq, pkt = self.link.send(T_CMD, text.encode(), dst=dst, ttl=DEFAULT_TTL)
		if dst != BROADCAST:
			self.pending[seq] = [pkt, 1, utime.ticks_add(utime.ticks_ms(), RETRY_MS), dst, name]
		else:
			self.link.transmit(pkt, 60)  # Broadcast zur Sicherheit doppelt
		print("OK,%d,%s,%08X" % (seq, name, dst))

	# Keine Antwort? Nochmal senden, bis zu 6 Mal
	def _retries(self):
		if not self.pending:
			return
		now = utime.ticks_ms()
		for seq in list(self.pending):
			e = self.pending[seq]
			if utime.ticks_diff(now, e[2]) < 0:
				continue
			if e[1] >= MAX_TRIES:
				print("X,%08X,%d,%s" % (e[3], seq, e[4]))
				del self.pending[seq]
			else:
				self.link.transmit(e[0])
				e[1] += 1
				e[2] = utime.ticks_add(now, RETRY_MS)

# ==================== START ====================
def start():
	dev = Node()
	while True:
		if dev.step():
			# pc/observer.py hat sich gemeldet: ab jetzt Observer
			dev.shutdown()
			dev = None
			gc.collect()
			dev = Gateway()
		utime.sleep_ms(1)

if __name__ == "__main__":
	start()
