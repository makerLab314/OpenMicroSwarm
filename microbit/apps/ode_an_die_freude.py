VERSION = 2

# Schwarm-Orchester - eine Demo-App für OpenMicroSwarm (Schicht 2)
#
# Der Anführer ist der Dirigent. Er geht die Melodie im Takt durch und
# bestimmt für jede Note, welcher micro:bit sie spielt: reihum, nach ID
# sortiert. So wandert die Melodie durch den ganzen Schwarm.
# Wer spielt: Ton, Notenname im Display, grüne LED. Gelb = Dirigent.
# Fällt ein Gerät aus oder kommt eins dazu, wird einfach neu verteilt.
# Ein micro:bit allein spielt die ganze Melodie selbst.
#
# Befehle im PC-Dashboard: "tempo 300" (ms pro Viertel), "stop", "start"
#
# Bei jeder Änderung VERSION oben um 1 erhöhen.

from microbit import pin1, pin2, Image
import music
import struct
import utime

PAUSE_MS = 2500  # Pause zwischen zwei Durchgängen

# Töne (Hz) und ihre Namen fürs Display
C, D, E, F, G = 262, 294, 330, 349, 392
NAMES = {C: "C", D: "D", E: "E", F: "F", G: "G"}

# Ode an die Freude (Beethoven): (Ton, Länge in Achteln)
SONG = ((E, 2), (E, 2), (F, 2), (G, 2), (G, 2), (F, 2), (E, 2), (D, 2),
		(C, 2), (C, 2), (D, 2), (E, 2), (E, 3), (D, 1), (D, 4),
		(E, 2), (E, 2), (F, 2), (G, 2), (G, 2), (F, 2), (E, 2), (D, 2),
		(C, 2), (C, 2), (D, 2), (E, 2), (D, 3), (C, 1), (C, 4))

IMG_REST = Image("00000:00000:00300:00000:00000")


class App:
	def __init__(self, swarm):
		self.s = swarm
		now = utime.ticks_ms()
		self.tempo = 180  # ms pro Achtel
		self.running = True
		self.i = 0  # nächste Note (nur der Dirigent zählt)
		self.next = utime.ticks_add(now, 1000)
		self.play_until = now
		self.name = ""
		self.played = 0
		self._pins = None

	def loop(self, now):
		s = self.s
		# Nur der Dirigent gibt den Takt an
		if s.is_leader() and s.ready() and self.running and utime.ticks_diff(now, self.next) >= 0:
			self._conduct(now)
		self._render(now)

	# Dirigent: wer spielt die nächste Note?
	def _conduct(self, now):
		s = self.s
		order = sorted([s.id] + s.neighbors())
		player = order[self.i % len(order)]
		s.send(b"N" + struct.pack(">HI", self.i, player), relay=True)
		if player == s.id:
			self._play(self.i, now)
		self.next = utime.ticks_add(now, SONG[self.i][1] * self.tempo)
		self.i += 1
		if self.i >= len(SONG):
			self.i = 0
			self.next = utime.ticks_add(self.next, PAUSE_MS)

	# Nachricht vom Dirigenten: Bin ich dran?
	def on_message(self, src, data):
		if data[:1] == b"N" and len(data) >= 7:
			i, player = struct.unpack(">HI", data[1:7])
			if player == self.s.id and i < len(SONG):
				self._play(i, utime.ticks_ms())

	def _play(self, i, now):
		tone, length = SONG[i]
		ms = length * self.tempo
		music.pitch(tone, max(20, ms - 40), pin=None, wait=False)
		self.play_until = utime.ticks_add(now, ms - 20)
		self.name = NAMES[tone]
		self.played += 1

	# Im Dashboard: Dirigent oder Spieler, und wie viele Töne schon gespielt
	def status(self):
		return "%s %d" % ("Dirigent" if self.s.is_leader() else "Spieler", self.played)

	def on_command(self, words):
		w = words[0]
		if w == "tempo" and len(words) > 1:
			self.tempo = max(60, min(1000, int(words[1]) // 2))
		elif w == "stop":
			self.running = False
		elif w == "start":
			self.running = True

	def stop(self):
		pin1.write_digital(0)
		pin2.write_digital(0)

	# Grün = ich spiele gerade, Gelb = ich bin Dirigent
	def _render(self, now):
		s = self.s
		playing = utime.ticks_diff(now, self.play_until) < 0
		s.show(self.name if playing else IMG_REST)
		p = (1 if s.is_leader() and s.ready() else 0, 1 if playing else 0)
		if p != self._pins:
			pin1.write_digital(p[0])
			pin2.write_digital(p[1])
			self._pins = p
