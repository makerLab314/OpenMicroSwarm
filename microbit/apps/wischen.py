# OpenMicroSwarm - App: Wischen (den Raum gemeinsam abfahren)
VERSION = 1  # muss oben stehen bleiben (tools/kompakt.py zählt sie hoch)
#
# Jedes Auto fährt geradeaus, bis es anstößt, mit dem Ultraschall ein
# Hindernis sieht oder seine Zeit um ist. Dann setzt es zurück und sucht
# sich eine neue Richtung: eine, in die gerade möglichst wenige Nachbarn
# fahren. Ohne Karte und ohne Chef verteilt sich der Schwarm so im Raum.
#   tempo 40       losfahren (0 = anhalten), verbreitet sich per Gossip
# Taste B: alle los / alle halt. Vorher einmal kalibrieren (apps/kalibrieren.py).
# Ultraschall ist optional: Ohne Sensor reagiert das Auto nur auf Stöße.

from microbit import button_b, Image
import random
import utime

TEMPO_B = 40
NEAR_CM = 15  # näher: umdrehen
BACK_MS = 700
RUN_MIN = 3000  # so lange fährt ein Auto höchstens geradeaus (zufällig)
RUN_MAX = 9000
FRESH_MS = 3000


def _ad(a, b):  # Winkel a - b, -180..180
	return (a - b + 540) % 360 - 180


class App:
	def __init__(self, swarm):
		self.swarm = swarm
		self.car = swarm.car
		self.dirs = {}  # Nachbar -> (Kurs, Zeit)
		self.tempo = 0
		self.cfg = 0
		self.kurs = None
		self._state = 0  # 0 steht, 1 fährt, 2 setzt zurück, 3 dreht
		self._end = 0

	def loop(self, now):
		car = self.car
		if button_b.was_pressed():
			self._adopt(self.cfg + 1, 0 if self.tempo else TEMPO_B)
		h = car.heading()
		self.swarm.show("?" if h is None else (Image.ALL_ARROWS[(h + 22) // 45 % 8] if self.tempo else "-"))
		st = self._state
		if not self.tempo or h is None:
			if st:
				car.stop()
				self._state = 0
			return
		if st == 0:
			self.kurs = h
			self._go(now)
		elif st == 1:
			d = car.distance()
			if car.bumped() or (d is not None and d < NEAR_CM) or utime.ticks_diff(now, self._end) > 0:
				car.drive(-self.tempo, -self.tempo, BACK_MS)
				self._state = 2
		elif not car.busy():
			if st == 2:
				self.kurs = self._choose(now, h)
				car.turn_to(self.kurs)
				self._state = 3
			else:
				self._go(now)

	def _go(self, now):
		self.car.bumped()  # alten Stoß vergessen
		self.car.go(self.tempo, self.kurs)
		self._end = utime.ticks_add(now, random.randint(RUN_MIN, RUN_MAX))
		self._state = 1

	# Neue Richtung, weg vom Hindernis (90-270 Grad gedreht) und möglichst
	# weit weg von den Richtungen der Nachbarn
	def _choose(self, now, h):
		others = [d for d, t in self.dirs.values() if utime.ticks_diff(now, t) < FRESH_MS]
		best, score = h + 180, -1
		for i in range(5):
			k = (h + 90 + 45 * i) % 360
			s = min([abs(_ad(k, o)) for o in others] + [180]) + random.randint(0, 20)
			if s > score:
				best, score = k, s
		return best % 360

	def status(self):
		return "%s,%d,%d" % (self.kurs, self.tempo, self.cfg)

	def on_status(self, src, text):
		try:
			k, t, c = text.split(",")
			if k != "None":
				self.dirs[src] = (int(k), utime.ticks_ms())
			self._adopt(int(c), int(t))
		except ValueError:
			pass

	def on_command(self, w):
		if w[0] == "tempo" and len(w) > 1:
			self._adopt(self.cfg + 1, int(w[1]))

	def stop(self):
		self.car.stop()

	def _adopt(self, cfg, tempo):
		if cfg > self.cfg:
			self.cfg = cfg
			self.tempo = max(0, min(100, tempo))
