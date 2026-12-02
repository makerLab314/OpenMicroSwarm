# OpenMicroSwarm Framework, Teil 3/4: Code per Funk verteilen
# Hört ein Knoten eine höhere Version, holt er sich die Dateien Stück für
# Stück, prüft sie, speichert sie und startet neu. Er gibt sie dann selbst
# an andere weiter.

from sw_core import *
from microbit import display, Image
import gc
import struct
import random
import machine
import utime

CHUNK = 100  # Byte pro Funkpaket
RETRY_MS = 80
TRIES = 8
ROUNDS = 12  # so oft Lieferant wechseln, dann aufgeben
PAUSE_MS = 30000
TIMEOUT_MS = 3500  # Lieferant gilt als weg (wie NEIGHBOR_TIMEOUT)

# Prüfsumme (Adler-32), um kaputte Updates zu erkennen
def adler(a, b, data):
	for x in data:
		a = (a + x) % 65521
		b = (b + a) % 65521
	return a, b

# Ein laufender Download einer Datei
class Download:
	def __init__(self, fi, ver, src, now):
		self.fi = fi  # Datei-Nr. in FILES
		self.ver = ver
		self.src = src  # wen wir fragen
		self.n = 0  # Anzahl Stücke (kommt mit dem ersten Stück)
		self.total = 0
		self.csum = 0
		self.chunks = []
		self.a = 1
		self.b = 0
		self.last = tadd(now, -RETRY_MS)
		self.tries = 0
		self.rounds = 0

class Updater:
	def __init__(self, node):
		self.node = node
		self.dl = None  # laufender Download
		self.block = None  # nach Fehler: Pause bis
		self._sizes = {}  # Datei-Nr. -> (Länge, Prüfsumme), erst bei Bedarf
		self._f = None
		self._fi = None
		self._fidx = 0

	# Nachbar hat neuere Versionen? Erst das Framework holen, dann die App.
	# Eine App, die beim Nachbarn abstürzt, wird nicht geholt.
	def check(self, src, fw, app, flags, now):
		if self.dl or self.block is not None:
			return
		v = self.node.vers
		if fw > v[FW]:
			self.dl = Download(0, fw, src, now)
		elif app > v[APP] and not flags & F_APPERR:
			self.dl = Download(N_FW, app, src, now)

	# Kann dieser Nachbar Datei fi in Version ver liefern?
	def _can_serve(self, e, fi, ver, now):
		k = kind(fi)
		if e[2 + k] != ver or tdiff(now, e[0]) > TIMEOUT_MS:
			return False
		return k == FW or not e[4] & F_APPERR

	# ---------- Liefern ----------

	# Datei einmal durchlesen: Länge + Prüfsumme
	def _size(self, fi):
		s = self._sizes.get(fi)
		if s is None:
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
			s = self._sizes[fi] = (n, (b << 16) | a)
		return s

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

	# Nachbar fragt nach einem Stück meines Codes
	def serve(self, p):
		fi, ver, i = struct.unpack(REQ_FMT, p.payload[:REQ_LEN])
		if fi >= len(FILES):
			return
		k = kind(fi)
		if not self.node.serve_ok[k] or ver != self.node.vers[k]:
			return
		size, csum = self._size(fi)
		n = (size + CHUNK - 1) // CHUNK
		if not size or i >= n:
			return
		head = struct.pack(DATA_FMT, fi, ver, i, n, size, csum)
		self.node.link.send(T_DATA, head + self._chunk(fi, i))

	# ---------- Holen ----------

	# Nächstes Stück anfragen, bei Funkstille nochmal / anderen Nachbarn fragen
	def step(self, now):
		d = self.dl
		if self.block is not None and tdiff(now, self.block) >= 0:
			self.block = None
		if not d or tdiff(now, d.last) < RETRY_MS:
			return
		if d.tries >= TRIES:
			# Lieferant antwortet nicht: anderen Nachbarn mit dem Code nehmen.
			# Bisherige Stücke bleiben erhalten.
			d.rounds += 1
			if d.rounds > ROUNDS:
				self._fail(now)
				return
			others = [i for i, e in self.node.nbrs.items() if self._can_serve(e, d.fi, d.ver, now)]
			if others:
				d.src = random.choice(others)
			d.tries = 0
		self.node.link.send(T_REQ, struct.pack(REQ_FMT, d.fi, d.ver, len(d.chunks)), dst=d.src)
		d.last = now
		d.tries += 1

	# Ein Stück ist angekommen (auch mitgehörte Antworten an andere zählen)
	def data(self, p, now):
		d = self.dl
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
			self._fail(now)
			return
		d.a, d.b = adler(d.a, d.b, data)
		d.last = tadd(now, -RETRY_MS)
		d.tries = 0
		d.rounds = 0
		if len(d.chunks) == d.n:
			self._finish(now)

	# Datei komplett: prüfen, speichern. Nach der letzten: neu starten.
	def _finish(self, now):
		d = self.dl
		size = sum(len(c) for c in d.chunks)
		if size != d.total or ((d.b << 16) | d.a) != d.csum:
			self._fail(now)
			return
		self._close()
		k = kind(d.fi)
		# Ab jetzt sind meine Dateien halb neu, halb alt: nichts mehr davon liefern
		self.node.serve_ok[k] = False
		self._sizes.pop(d.fi, None)
		if d.fi == N_FW - 1 or k == APP:
			self.node._call("stop")
		f = open(FILES[d.fi], "wb")
		for c in d.chunks:
			f.write(c)
		f.close()
		if k == FW and d.fi < N_FW - 1:
			# nächste Framework-Datei vom selben Lieferanten
			self.dl = Download(d.fi + 1, d.ver, d.src, now)
			gc.collect()
			return
		display.show(Image.YES)
		utime.sleep_ms(300)
		machine.reset()

	def _fail(self, now):
		self.dl = None
		gc.collect()
		self.block = tadd(now, PAUSE_MS)  # Pause, dann neuer Versuch
		self.node.show(Image.SAD, 1000)
