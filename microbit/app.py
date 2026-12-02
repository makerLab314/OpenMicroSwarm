# OpenMicroSwarm - App (Schicht 2): Glühwürmchen-Synchronisation mit Ampel
#
# Diese Datei ist die eigentliche Anwendung. Das Framework (main.py) lädt sie
# und verteilt sie per Funk an alle anderen Knoten.
#
# Bei JEDER Änderung VERSION um 1 erhöhen, sonst wird nichts verteilt.
# Die Zeile muss so am Dateianfang stehen bleiben (das Framework liest sie):
VERSION = 1

# --------------------------------------------------------------------------
# So sieht eine App aus: eine Klasse App mit diesen Funktionen (alle optional
# außer __init__). "swarm" ist das Framework, es bietet:
#
#   swarm.id                 eigene ID (Zahl)
#   swarm.leader             ID des Anführers
#   swarm.is_leader()        bin ich Anführer?
#   swarm.ready()            Startphase vorbei (Anführer steht fest)?
#   swarm.alive              Anzahl lebender Nachbarn
#   swarm.neighbors()        Liste der IDs lebender Nachbarn
#   swarm.send(daten, to=..., relay=False)
#                            Nachricht (bytes/str, max. 114 Byte) an alle
#                            oder eine ID; relay=True: über mehrere Sprünge
#   swarm.log(text)          Text erscheint im PC-Dashboard
#   swarm.show(bild, ms=0)   Bild/Text aufs Display (statt display.show!)
#   swarm.scroll(text)       Lauftext (statt display.scroll!)
#   swarm.short(id)          Kurzform einer ID, z. B. "3EF2"
#   swarm.now()              Zeit in ms
#
# Tasten A und B gehören der App. Das Logo gehört dem Framework (Info).
# --------------------------------------------------------------------------

from microbit import pin0, pin1, pin2, button_a, button_b, Image
import music
import random
import utime

# Ampel: rot P0, gelb P1, grün P2
PIN_RED = pin0
PIN_YELLOW = pin1
PIN_GREEN = pin2

# Blinken
DEFAULT_PERIOD = 1200
MIN_PERIOD = 300
MAX_PERIOD = 10000
EPSILON = 0.15  # wie stark Nachbarn mich mitziehen
REFRACTORY = 0.2  # kurz nach dem eigenen Blinken: Nachbarn ignorieren
FLASH_MS = 150

IMG_FLASH = Image("99999:99999:99999:99999:99999")
IMG_LEADER = Image("00000:90909:99999:99999:00000")


class App:
	# Wird beim Start aufgerufen (und nach einem gespielten Ausfall)
	def __init__(self, swarm):
		self.swarm = swarm
		now = utime.ticks_ms()
		self.period = DEFAULT_PERIOD
		self.cfg_ver = 0
		self.last_flash = utime.ticks_add(now, -random.randrange(self.period))
		self.flash_until = now
		self.sound = False
		self._pins = None

	# Läuft ständig (ca. 1000x pro Sekunde)
	# Taste A: Takt stören, Taste B: Ton an/aus
	def loop(self, now):
		if button_a.was_pressed():
			self._scramble(now)
		if button_b.was_pressed():
			self.sound = not self.sound
			self.swarm.show(Image.MUSIC_QUAVER if self.sound else Image.NO, 600)
		if utime.ticks_diff(now, self.last_flash) >= self.period:
			self._fire(now)
		self._render(now)

	# Ein Nachbar hat mir eine Nachricht geschickt
	def on_message(self, src, data):
		if data == b"F":
			self._on_flash(utime.ticks_ms())

	# Kurzer Text, der jede Sekunde im Beacon mitgeht: "Periode/Version".
	# So erfahren alle (und das PC-Dashboard) die aktuelle Einstellung.
	def status(self):
		return "%d/%d" % (self.period, self.cfg_ver)

	# Status eines Nachbarn: neuere Einstellung übernehmen (Gossip)
	def on_status(self, src, text):
		try:
			p, v = text.split("/")
			self._adopt(int(v), int(p))
		except ValueError:
			pass

	# Befehl vom PC, z. B. "period 800", "resync", "sound an"
	def on_command(self, words):
		cmd = words[0]
		if cmd == "resync":
			self._scramble(utime.ticks_ms())
		elif cmd == "period" and len(words) > 1:
			self._adopt(self.cfg_ver + 1, int(words[1]))
		elif cmd == "sound" and len(words) > 1:
			self.sound = words[1] in ("an", "1", "on")

	# Wird vor Ausfall, Neustart oder Update aufgerufen: Ampel aus
	def stop(self):
		PIN_RED.write_digital(0)
		PIN_YELLOW.write_digital(0)
		PIN_GREEN.write_digital(0)

	# ---------- ab hier: Glühwürmchen-Logik ----------

	def _scramble(self, now):
		self.last_flash = utime.ticks_add(now, -random.randrange(self.period))

	# Ich blinke
	def _fire(self, now):
		self.last_flash = now
		self.flash_until = utime.ticks_add(now, FLASH_MS)
		self.swarm.send(b"F")
		# Ton im Takt (Anführer piept höher). pin=None = nur Lautsprecher
		if self.sound:
			music.pitch(1319 if self.swarm.is_leader() else 880, 50, pin=None, wait=False)

	# Nachbar blinkt: meine Uhr ein Stück vorstellen
	def _on_flash(self, now):
		phase = utime.ticks_diff(now, self.last_flash)
		if phase < REFRACTORY * self.period:
			return
		new_phase = phase + phase * EPSILON
		if new_phase >= self.period:
			self._fire(now)
		else:
			self.last_flash = utime.ticks_add(now, -int(new_phase))

	# Neuere Einstellung übernehmen
	def _adopt(self, ver, period):
		if not (MIN_PERIOD <= period <= MAX_PERIOD):
			return
		if ver > self.cfg_ver or (ver == self.cfg_ver and period > self.period):
			self.cfg_ver = ver
			self.period = period

	# Ampel: Grün = Puls, Gelb = Anführer, Rot = allein
	# Display: volle Fläche = Puls, Krone = Anführer, Ziffer = Nachbarn
	def _render(self, now):
		s = self.swarm
		ready = s.ready()
		flash = utime.ticks_diff(now, self.flash_until) < 0
		leader = s.is_leader() and ready
		pins = (1 if (s.alive == 0 and ready) else 0,
				1 if leader else 0,
				1 if flash else 0)
		if pins != self._pins:
			PIN_RED.write_digital(pins[0])
			PIN_YELLOW.write_digital(pins[1])
			PIN_GREEN.write_digital(pins[2])
			self._pins = pins
		if flash:
			s.show(IMG_FLASH)
		elif leader:
			s.show(IMG_LEADER)
		else:
			s.show(str(min(9, s.alive)))
