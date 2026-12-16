# OpenMicroSwarm - App: Glühwürmchen-Tanz
VERSION = 1  # muss oben stehen bleiben (tools/kompakt.py zählt sie hoch)
#
# Wie apps/gluehwuermchen.py, nur blinken die Autos nicht, sie wackeln.
# Jedes Auto hat eine innere Uhr. Läuft sie ab, wackelt es kurz und schickt
# "F". Wer ein "F" hört, stellt seine Uhr ein Stück vor. Nach einer Weile
# wackeln alle im selben Takt, ohne dass einer den Takt vorgibt.
#   period 1500    Takt in ms (verbreitet sich per Gossip)
#   resync         alle Uhren durcheinanderwürfeln
# Taste A: eigene Uhr verstellen. Braucht keinen Kompass.

from microbit import button_a, Image
import random
import utime

PERIOD = 2000
MIN_PERIOD = 800
EPSILON = 0.15  # wie stark Nachbarn mich mitziehen
REFRACTORY = 0.2  # kurz nach dem eigenen Wackeln: Nachbarn ignorieren
MOVE_MS = 250
MOVE_SPEED = 50

IMG_FLASH = Image("99999:99999:99999:99999:99999")


class App:
	def __init__(self, swarm):
		self.swarm = swarm
		self.period = PERIOD
		self.cfg = 0
		self.side = 1
		self._scramble(utime.ticks_ms())

	def loop(self, now):
		if button_a.was_pressed():
			self._scramble(now)
		if utime.ticks_diff(now, self.last) >= self.period:
			self._fire(now)
		flash = utime.ticks_diff(now, self.last) < MOVE_MS
		self.swarm.show(IMG_FLASH if flash else str(min(9, self.swarm.alive)))

	def on_message(self, src, data):
		if data == b"F":
			now = utime.ticks_ms()
			phase = utime.ticks_diff(now, self.last)
			if phase >= REFRACTORY * self.period:
				phase += phase * EPSILON
				if phase >= self.period:
					self._fire(now)
				else:
					self.last = utime.ticks_add(now, -int(phase))

	def status(self):
		return "%d/%d" % (self.period, self.cfg)

	def on_status(self, src, text):
		try:
			p, c = text.split("/")
			self._adopt(int(c), int(p))
		except ValueError:
			pass

	def on_command(self, w):
		if w[0] == "resync":
			self._scramble(utime.ticks_ms())
		elif w[0] == "period" and len(w) > 1:
			self._adopt(self.cfg + 1, int(w[1]))

	def stop(self):
		self.swarm.car.stop()

	def _scramble(self, now):
		self.last = utime.ticks_add(now, -random.randrange(self.period))

	# Takt: kurz wackeln, abwechselnd links und rechts herum
	def _fire(self, now):
		self.last = now
		self.swarm.send(b"F")
		self.side = -self.side
		s = MOVE_SPEED * self.side
		self.swarm.car.drive(s, -s, MOVE_MS)

	def _adopt(self, cfg, period):
		if cfg > self.cfg and period >= MIN_PERIOD:
			self.cfg = cfg
			self.period = period
