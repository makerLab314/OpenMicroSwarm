# OpenMicroSwarm Framework, Teil 1/4: Funk und Protokoll
# (Konstanten, Hilfsfunktionen, Senden/Empfangen/Weiterleiten)
#
# Das Framework ist auf mehrere kleine Dateien verteilt, weil der micro:bit
# jede Datei beim Start komplett im Arbeitsspeicher übersetzen muss.
# Eine große Datei passt nicht in die 64 KB.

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
QUEUE = 16

# Erkennungszeichen, damit fremde Funkpakete ignoriert werden
MAGIC = 0xA7
VERSION = 5  # Protokoll-Version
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
F_HALT = 32  # Not-Aus ("stopp")
F_KIPP = 64  # Auto gekippt oder hochgehoben

# Diese Nachrichten reichen die Knoten weiter (max. 3 Mal)
RELAY_TYPES = (T_CMD, T_ACK, T_MSGR, T_LOG)
DEFAULT_TTL = 3
DEDUP_MS = 15000
DEDUP_MAX = 64
RELAY_JITTER_MS = (5, 40)

# Dateien, die per Funk verteilt werden. Die ersten gehören zum Framework
# (alle mit FW_VERSION), main.py zuletzt: Bricht ein Update ab, startet der
# Knoten mit der alten Version und holt sich alles nochmal.
# sw_gw.py gehört nicht dazu: Es liegt nur auf dem Observer (per USB).
FILES = ("sw_core.py", "sw_node.py", "sw_ota.py", "sw_fahr.py", "main.py", "app.py")
N_FW = 5  # Anzahl Framework-Dateien
FW = 0  # Art: Framework
APP = 1  # Art: App

# Datei Nr. fi gehört zum Framework (FW) oder zur App (APP)?
def kind(fi):
	return FW if fi < N_FW else APP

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
def text(b):
	try:
		return b.decode()
	except Exception:
		return ""

# Kurzformen fürs Rechnen mit Zeit
def tadd(t, d):
	return utime.ticks_add(t, d)

def tdiff(a, b):
	return utime.ticks_diff(a, b)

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
			raise ValueError("zu lang")  # max. MSG_MAX Byte Nutzdaten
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
