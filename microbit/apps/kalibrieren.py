# OpenMicroSwarm - App: Autos kalibrieren
VERSION = 1  # muss oben stehen bleiben (tools/kompakt.py zählt sie hoch)
#
# Einmal pro Auto (und wenn am Auto etwas umgebaut wurde). Die Werte landen
# in kal.txt auf dem Gerät und bleiben, auch wenn danach eine andere App
# läuft. Befehle im Dashboard, an ein Auto ("@3EF2 kal kompass") oder an
# alle ("* kal kompass"):
#   kal kompass     Auto steht gerade auf dem Boden: Lage merken, dann ca.
#                   8 s auf der Stelle drehen und dabei den Kompass vermessen
#   kal trim L R    Stillstand der Servos feinjustieren (µs), z. B. kal trim 4 -6
#   kal tausch      linkes und rechtes Rad sind vertauscht
#   kal rueck       Auto fährt rückwärts statt vorwärts
#   kal null        alle Autos gleich ausrichten, dann "* kal null": Kurs 0
#   fahr 50 50 2000, dreh 90, kurs 0    Probefahrten (Framework)
# Am Auto: Taste A = kal kompass, Taste B = 2 s geradeaus mit Kurs halten.
# Anzeige: Pfeil = Kurs, "?" = Kompass noch nicht kalibriert.

from microbit import button_a, button_b, accelerometer, Image
import utime

SPIN_MS = 8000  # so lange drehen (mindestens eine ganze Umdrehung)
SPIN_SPEED = 45


class App:
	def __init__(self, swarm):
		self.swarm = swarm
		self.car = swarm.car
		self._spin = None

	def loop(self, now):
		car = self.car
		if button_a.was_pressed():
			self._start(now)
		if button_b.was_pressed():
			car.go(40, car.heading(), 2000)
		if self._spin:
			self._step(now)
		h = car.heading()
		self.swarm.show("?" if h is None else Image.ALL_ARROWS[(h + 22) // 45 % 8])

	def status(self):
		return "%s" % self.car.heading()

	def on_command(self, w):
		if w[0] != "kal" or len(w) < 2:
			return
		k = self.car.k
		s = w[1]
		a = [int(x) for x in w[2:]]
		if s == "trim" and len(a) > 1:
			k[0], k[1] = a[0], a[1]
		elif s == "tausch":
			k[2] = 1 - k[2]
		elif s == "rueck":
			k[3] = 1 - k[3]
		elif s == "kompass":
			self._start(utime.ticks_ms())
			return
		else:
			self.swarm.log("kal kompass|trim L R|tausch|rueck|null", True)
			return
		self.car.save()

	def stop(self):
		self._spin = None
		self.car.stop()

	# Lage im Stand merken, dann drehen
	def _start(self, now):
		car = self.car
		k = car.k
		car.k = k[:4] + list(accelerometer.get_values()) + k[7:]
		car.k[11] = 0
		car.save()
		car.drive(SPIN_SPEED, -SPIN_SPEED)
		self._spin = [now, 1e9, -1e9, 1e9, -1e9, None, 0]

	# Beim Drehen beschreibt das Magnetfeld einen Kreis. Seine Mitte ist die
	# Störung durch Servos und Akku, die wird später abgezogen.
	def _step(self, now):
		car = self.car
		k = car.k
		s = self._spin
		x, y = car.mag()
		t = utime.ticks_diff(now, s[0])
		if car.upset or car.halt:
			self.stop()
			self.swarm.log("kal abgebrochen", True)
		elif t < SPIN_MS:
			self._spin = [s[0], min(s[1], x), max(s[2], x), min(s[3], y), max(s[4], y), None, 0]
		elif s[5] is None:
			rx = (s[2] - s[1]) / 2
			ry = (s[4] - s[3]) / 2
			if min(rx, ry) < 2 or max(rx, ry) > 3 * min(rx, ry):
				self.stop()
				self.swarm.log("kal: zu wenig gedreht oder Magnet in der Nähe", True)
				return
			car.k = k[:7] + [(s[1] + s[2]) / 2, (s[3] + s[4]) / 2, rx, ry] + k[11:]
			s[5] = car.raw()
			s[6] = t
		elif t > s[6] + 400:
			# Drehsinn: Beim Rechtsdrehen soll der Kurs steigen
			d = (car.raw() - s[5] + 540) % 360 - 180
			k[11] = 1 if d > 0 else -1
			k[12] = 0
			self.stop()
			car.save()
