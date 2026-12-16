# OpenMicroSwarm Framework: Observer
# Liegt nur auf dem Observer-micro:bit am PC (per USB aufgespielt, wird nicht
# per Funk verteilt). Ist die Datei da, startet main.py den Observer statt
# eines Schwarm-Knotens. Er hört alles mit, gibt es per USB an den PC und
# schickt Befehle in den Schwarm.

from sw_core import *
from microbit import display, uart, Image
import struct
import utime

RETRY_MS = 300
MAX_TRIES = 6  # Wiederholungen pro Befehl
STATS_MS = 5000

IMG_OBSERVER = Image("00000:09990:90909:09990:00000")

def _hex(b):
	return "".join("%02x" % x for x in b)

class Gateway:
	def __init__(self, fw_ver):
		uart.init(baudrate=115200)
		self.id = device_id()
		self.fw_ver = fw_ver
		self.link = Link(self.id, promiscuous=True, relay=False)
		self.pending = {}
		self.buf = b""
		self.next_stats = utime.ticks_add(utime.ticks_ms(), STATS_MS)
		self.blink_until = 0
		display.show(IMG_OBSERVER)
		self._hello()

	def _hello(self):
		print("G,%08X,%d,bereit" % (self.id, self.fw_ver))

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
			st = text(p.payload[BEACON_LEN:]).replace("\n", " ")
			print("B,%08X,%d,%08X,%d,%d,%d,%d,%d,%s" % (p.src, p.rssi, ld, fl, n, fw, app, now, st))
		elif t == T_MSG or t == T_MSGR:
			print("M,%08X,%08X,%d,%d,%s" % (p.src, p.dst, p.rssi, now, _hex(p.payload[:16])))
		elif t == T_LOG:
			print("L,%08X,%s" % (p.src, text(p.payload).replace("\n", " ")))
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
		txt = parts[1]
		name = txt.split()[0]
		seq, pkt = self.link.send(T_CMD, txt.encode(), dst=dst, ttl=DEFAULT_TTL)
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


def start(fw_ver):
	g = Gateway(fw_ver)
	while True:
		g.step()
		utime.sleep_ms(1)
