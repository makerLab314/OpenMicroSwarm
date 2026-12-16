# OpenMicroSwarm Framework, Teil 4/4: das Fahrwerk
# Zwei 360-Grad-Servos (Differentialantrieb), Kompass, Ultraschall und
# Sicherheit. Liegt bewusst im Framework: Eine App kann damit fahren, aber
# die Sicherheit nicht aushebeln. Hochheben, Kippen, Not-Aus ("stopp"),
# App-Absturz, "silence" und Updates halten die Räder immer an.
#
# Die App erreicht alles über swarm.car (Tempo -100..100, Kurs in Grad,
# 0-359, rechts herum steigend):
#   car.drive(l, r, ms=0)       Räder direkt (positiv = vorwärts)
#   car.go(tempo, kurs=None, ms=0)  fahren; mit Kurs hält der Kompass die
#                               Richtung, mit tempo 0 dreht es sich dorthin
#   car.turn(grad), car.turn_to(kurs)  drehen, bis die Richtung stimmt
#   car.stop(), car.busy()      anhalten / läuft noch eine Drehung oder Fahrt mit ms?
#   car.heading()               Kurs oder None (Kompass nicht kalibriert)
#   car.distance()              Ultraschall in cm oder None
#   car.bumped()                True, wenn seit dem letzten Aufruf ein Stoß kam
#   car.upset                   True, solange gekippt oder hochgehoben
# Befehle vom PC: stopp, weiter, fahr L R [ms], dreh G, kurs K, kal null.
# Kalibriert wird mit der App apps/kalibrieren.py (einmal pro Auto), sie
# benutzt car.k, car.save(), car.mag() und car.raw().

from sw_core import tadd, tdiff
from microbit import pin1, pin2, pin8, pin16, accelerometer, compass
import math
import machine
import utime

# Anschlüsse
PIN_L = pin1  # linkes Rad
PIN_R = pin2  # rechtes Rad
PIN_TRIG = pin8  # Ultraschall HC-SR04: Trigger
PIN_ECHO = pin16  # Echo: beim blauen HC-SR04 nur über Spannungsteiler (5 V!)

# Servos (Pulslänge in Mikrosekunden)
PERIOD_US = 20000
MID_US = 1500  # Stillstand, pro Servo mit "kal trim" feinjustieren
SPAN_US = 300  # Abweichung bei Tempo 100
DEAD_US = 30  # Totbereich der Servos überspringen

TICK_MS = 20  # so oft wird gemessen und geregelt

# Kompass-Regelung
KP = 2  # Tempo pro Grad Abweichung
TURN_MAX = 45
TURN_MIN = 12  # langsamer dreht das Auto nicht (sonst bleibt es stehen)
TOL = 4  # so genau dreht turn_to (Grad)
STUCK_MS = 3000  # Drehung kommt nicht voran: aufgeben ("festgefahren")

# Sicherheit (Beschleunigung in mg)
COS_TILT = 0.8  # mehr als ca. 37 Grad gekippt
SHOCK_MG = 450  # Betrag weicht so weit von 1 g ab: Anheben, Fallen
BUMP_MG = 700  # Sprung zwischen zwei Messungen: Stoß
CALM_MG = 60  # so ruhig ist ein Auto, das steht (in der Hand zittert es)
CALM_MS = 1500  # so lange ruhig und gerade: darf wieder fahren

US_TIMEOUT = 12000  # µs, ca. 2 m

# Kalibrierung pro Gerät in kal.txt (wird NICHT per Funk verteilt):
#  0 1   Trim links/rechts (µs)       2 3   Räder vertauscht / umgedreht
#  4-6   Lage im Stand (Schwerkraft)  7 8   Mitte des Magnetfelds
#  9 10  Radius des Magnetfelds       11    Drehsinn (0 = nicht kalibriert)
#  12    Kurs-Nullpunkt
KAL_FILE = "kal.txt"
KAL0 = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0]


def _ad(a, b):  # Winkel a - b, -180..180
	return (a - b + 540) % 360 - 180


def _lim(v, m):
	return max(-m, min(m, v))


def _dot(a, b):
	return sum(a[i] * b[i] for i in range(3))


class Car:
	def __init__(self, node):
		self.node = node
		self.halt = False  # Not-Aus vom PC
		self.upset = False
		self.k = list(KAL0)
		try:
			f = open(KAL_FILE)
			v = [int(x) for x in f.read().split()]
			f.close()
			self.k = v + KAL0[len(v):]
		except Exception:
			pass
		self._bump = False
		self._calm = None
		self._prev = None
		self._mode = 0  # 0 steht, 1 Räder, 2 fahren, 3 drehen
		self._val = (0, 0)
		self._kurs = None
		self._end = None
		self._out = 0
		self._hd = None
		self._dist = None
		self._want = None
		self._miss = 0
		self._tick = 0
		self._n = 0
		self._axes()
		self._wheels(None)

	# ---------- Schnittstelle für die App ----------

	def drive(self, l, r, ms=0):
		self._set(1, (l, r), None, ms)

	def go(self, tempo, kurs=None, ms=0):
		self._set(2, tempo, kurs, ms)

	def turn_to(self, kurs):
		self._set(3, 0, kurs % 360, 0)
		self._prog = (utime.ticks_ms(), self._hd)

	def turn(self, grad):
		if self._hd is not None:
			self.turn_to(self._hd + grad)

	def stop(self):
		self._mode = 0

	# sofort aus (Framework: vor silence und reset)
	def off(self):
		self._mode = 0
		self._wheels(None)

	def busy(self):
		return self._mode == 3 or bool(self._mode and self._end is not None)

	def heading(self):
		return self._hd

	def distance(self):
		self._want = utime.ticks_ms()  # misst nur, solange jemand fragt
		return self._dist

	def bumped(self):
		b = self._bump
		self._bump = False
		return b

	def _set(self, mode, val, kurs, ms):
		self._mode = mode
		self._val = val
		self._kurs = kurs
		self._end = tadd(utime.ticks_ms(), ms) if ms else None

	# ---------- Befehle vom PC ----------

	# True, wenn der Befehl dem Fahrwerk gehört
	def command(self, w):
		c = w[0]
		a = [int(x) for x in w[1:] if x.lstrip("-").isdigit()] + [0, 0, 0]
		if c == "kal" and w[1:] == ["null"]:
			# Alle Autos gleich ausrichten, dann "* kal null": Kurs 0 für alle
			if self._hd is not None:
				self.k[12] = (self.k[12] + self._hd) % 360
				self.save()
		elif c == "stopp":
			self.halt = True  # Räder aus; nach "weiter" macht die App weiter
		elif c == "weiter":
			self.halt = False
		elif c == "fahr":
			self.drive(a[0], a[1], a[2] or 1000)
		elif c == "dreh":
			self.turn(a[0])
		elif c == "kurs":
			self.turn_to(a[0])
		else:
			return False
		return True

	# kal.txt schreiben (und im Dashboard zeigen)
	def save(self):
		self._axes()
		s = " ".join(str(int(x)) for x in self.k)
		f = open(KAL_FILE, "w")
		f.write(s)
		f.close()
		self._out = 0
		self.node.log("kal " + s, True)

	# ---------- läuft ständig (vom Framework aufgerufen) ----------

	def update(self, now):
		if tdiff(now, self._tick) < TICK_MS:
			return
		self._tick = now
		k = self.k
		self._hd = int(k[11] * self.raw() - k[12]) % 360 if k[11] else None
		if k[4] or k[5] or k[6]:  # Lage bekannt: Sicherheit an
			self._sense(now)
		self._n += 1
		if self._want is not None and tdiff(now, self._want) < 500 and self._n % (50 if self._miss > 5 else 5) == 0:
			self._sonar()
		m = self._mode
		if m and self._end is not None and tdiff(now, self._end) >= 0:
			m = self._mode = 0
		lr = self._val if m == 1 else (0, 0)
		if m > 1:
			t = self._val
			c = 0
			h = self._hd
			if self._kurs is not None and h is not None:
				e = _ad(self._kurs, h)
				if abs(e) > (TOL if m == 3 else 2):
					c = _lim(e * KP, TURN_MAX)
					if not t and abs(c) < TURN_MIN:
						c = TURN_MIN if c > 0 else -TURN_MIN
				elif m == 3:
					m = self._mode = 0  # angekommen
				if m == 3:
					# kommt die Drehung voran? Sonst festgefahren: aufgeben
					t0, h0 = self._prog
					if h0 is None or abs(_ad(h, h0)) > 5:
						self._prog = (now, h)
					elif tdiff(now, t0) > STUCK_MS and not self.upset:
						self.node.log("festgefahren")
						m = self._mode = 0
			elif m == 3:
				m = self._mode = 0  # ohne Kompass keine Drehung
			if m:
				lr = (t + c, t - c)
		hold = self.halt or self.upset or self.node.ota.dl
		self._wheels(None if hold or lr == (0, 0) else lr)

	# Räder ansteuern. None = Signal aus, dann steht ein Servo sicher still
	def _wheels(self, lr):
		k = self.k
		if lr is not None:
			l, r = lr
			if k[2]:
				l, r = r, l
			if k[3]:
				l, r = -r, -l
			lr = (self._duty(l, k[0]), self._duty(-r, k[1]))
		if lr == self._out:
			return
		for i, p in enumerate((PIN_L, PIN_R)):
			if lr is None:
				p.write_digital(0)
			else:
				p.write_analog(lr[i])
				if not self._out:
					p.set_analog_period_microseconds(PERIOD_US)
		self._out = lr

	def _duty(self, v, trim):
		v = _lim(v, 100)
		d = 0 if v == 0 else DEAD_US + abs(v) * (SPAN_US - DEAD_US) // 100
		return (MID_US + trim + (d if v > 0 else -d)) * 1023 // PERIOD_US

	# ---------- Sicherheit ----------

	def _sense(self, now):
		a = accelerometer.get_values()
		g = self.k[4:7]
		n = math.sqrt(_dot(a, a)) or 1
		cos = _dot(a, g) / n / (math.sqrt(_dot(g, g)) or 1)
		p = self._prev or a
		jerk = max(abs(a[i] - p[i]) for i in range(3))
		self._prev = a
		if jerk > BUMP_MG:
			self._bump = True
		if cos < COS_TILT or abs(n - 1000) > SHOCK_MG:
			if not self.upset:
				self.upset = True
				self.node.log("gekippt")
			self._calm = None
		elif self.upset:
			if jerk > CALM_MG or self._calm is None:
				self._calm = now
			elif tdiff(now, self._calm) > CALM_MS:
				self.upset = False
				self._bump = False

	# ---------- Kompass ----------

	# Zwei waagerechte Richtungen im Koordinatensystem des micro:bit,
	# passend dazu, wie er im Auto eingebaut ist (aus der Lage im Stand)
	def _axes(self):
		g = self.k[4:7]
		n = math.sqrt(_dot(g, g))
		g = [x / n for x in g] if n > 100 else [0, 0, -1]
		i = min(range(3), key=lambda j: abs(g[j]))
		e1 = [(j == i) - g[i] * g[j] for j in range(3)]
		n = math.sqrt(_dot(e1, e1))
		e1 = [x / n for x in e1]
		self._e = (e1, [g[1] * e1[2] - g[2] * e1[1], g[2] * e1[0] - g[0] * e1[2], g[0] * e1[1] - g[1] * e1[0]])

	# Magnetfeld in der Waagerechten (ohne Kalibrierung)
	def mag(self):
		m = (compass.get_x(), compass.get_y(), compass.get_z())
		return _dot(m, self._e[0]), _dot(m, self._e[1])

	# Richtung des Magnetfelds mit Kalibrierung, in Grad
	def raw(self):
		x, y = self.mag()
		k = self.k
		return math.degrees(math.atan2((y - k[8]) / k[10], (x - k[7]) / k[9]))

	# ---------- Ultraschall ----------

	def _sonar(self):
		PIN_TRIG.write_digital(1)
		utime.sleep_us(10)
		PIN_TRIG.write_digital(0)
		PIN_ECHO.read_digital()
		t = machine.time_pulse_us(PIN_ECHO, 1, US_TIMEOUT)
		self._dist = t // 58 if t > 0 else None
		self._miss = 0 if t > 0 else self._miss + 1
