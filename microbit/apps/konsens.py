# OpenMicroSwarm - App: Kompass-Konsens (Vicsek-Modell)
VERSION = 1  # muss oben stehen bleiben (tools/kompakt.py zählt sie hoch)
#
# Alle Autos einigen sich ohne Chef auf eine gemeinsame Richtung. Jedes Auto
# schickt seinen Kurs mit dem Status im Beacon und dreht sich immer wieder
# zum Mittelwert aus seinem eigenen Kurs und denen seiner Nachbarn.
#   tempo 40       alle fahren los und halten dabei die gemeinsame Richtung
#   tempo 0        alle bleiben stehen und richten sich nur aus
#   rauschen 90    jede Entscheidung wird um bis zu +-45 Grad gestört. Ab einem
#                  gewissen Rauschen findet der Schwarm nicht mehr zusammen.
# Die Einstellungen verbreiten sich per Gossip, auch zu Autos, die den Befehl
# verpasst haben.
# Taste A: dieses Auto dreht sich weg (Störung), Taste B: alle los / alle halt.
# Anzeige: Pfeil = eigener Kurs. Vorher einmal kalibrieren (apps/kalibrieren.py)
# und alle Autos gleich ausrichten, dann "* kal null".

from microbit import button_a, button_b, Image
import math
import random
import utime

FRESH_MS = 3000  # so alt dürfen Kurse der Nachbarn sein
STEP_MS = 300  # so oft neu entscheiden
TEMPO_B = 40  # Tempo für Taste B
DISTURB_MS = 2500  # so lange macht ein gestörtes Auto nicht mit


class App:
	def __init__(self, swarm):
		self.swarm = swarm
		self.car = swarm.car
		self.dirs = {}  # Nachbar -> (Kurs, Zeit)
		self.tempo = 0
		self.noise = 0
		self.cfg = 0  # Version der Einstellung (Gossip)
		self._wait = 0

	def loop(self, now):
		car = self.car
		if button_a.was_pressed():
			car.turn(random.randint(90, 270))
			self._wait = utime.ticks_add(now, DISTURB_MS)
		if button_b.was_pressed():
			self._adopt(self.cfg + 1, 0 if self.tempo else TEMPO_B, self.noise)
		h = car.heading()
		if h is None:
			self.swarm.show("?")
			return
		self.swarm.show(Image.ALL_ARROWS[(h + 22) // 45 % 8])
		if utime.ticks_diff(now, self._wait) < 0:
			return
		self._wait = utime.ticks_add(now, STEP_MS)
		# Mittelwert von Richtungen: als Pfeile addieren
		x = math.cos(math.radians(h))
		y = math.sin(math.radians(h))
		for nid in list(self.dirs):
			d, t = self.dirs[nid]
			if utime.ticks_diff(now, t) > FRESH_MS:
				del self.dirs[nid]
			else:
				x += math.cos(math.radians(d))
				y += math.sin(math.radians(d))
		goal = math.degrees(math.atan2(y, x)) + random.uniform(-0.5, 0.5) * self.noise
		car.go(self.tempo, int(goal) % 360)

	def status(self):
		return "%s,%d,%d,%d" % (self.car.heading(), self.tempo, self.noise, self.cfg)

	def on_status(self, src, text):
		try:
			h, t, n, c = text.split(",")
			if h != "None":
				self.dirs[src] = (int(h), utime.ticks_ms())
			self._adopt(int(c), int(t), int(n))
		except ValueError:
			pass

	def on_command(self, w):
		if len(w) > 1 and w[0] in ("tempo", "rauschen"):
			v = int(w[1])
			if w[0] == "tempo":
				self._adopt(self.cfg + 1, v, self.noise)
			else:
				self._adopt(self.cfg + 1, self.tempo, v)

	def stop(self):
		self.car.stop()

	# Neuere Einstellung übernehmen
	def _adopt(self, cfg, tempo, noise):
		if cfg > self.cfg:
			self.cfg = cfg
			self.tempo = max(-100, min(100, tempo))
			self.noise = max(0, min(360, noise))
