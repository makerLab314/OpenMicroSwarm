VERSION = 3

# Schwarm-Kanon - eine Demo-App für OpenMicroSwarm (Schicht 2)
#
# "Bruder Jakob" als Kanon mit bis zu 4 Stimmen. Der Anführer ist der
# Dirigent: Er verteilt die Geräte auf die Stimmen und gibt jede Achtelnote
# den Takt vor. Jede Stimme setzt 2 Takte nach der vorigen ein.
# Mehr Geräte als Stimmen: dann spielen mehrere dieselbe Stimme.
#
# Display: Tonhöhe als Balken, sonst die eigene Stimme (1-4).
# Grün = ich spiele gerade einen Ton, Gelb = Dirigent.
#
# Befehle im PC-Dashboard: "tempo 250" (ms pro Achtel), "stop", "start"
#
# Bei jeder Änderung VERSION oben um 1 erhöhen.

from microbit import pin1, pin2, Image
import music
import struct
import utime

# Töne in Hz (eine Oktave, Stimmen werden verschoben)
G3, C, D, E, F, G, A = 392, 523, 587, 659, 698, 784, 880

# Bruder Jakob: (Ton, Länge in Achteln), 8 Takte zu je 8 Achteln
MELODY = ((C, 2), (D, 2), (E, 2), (C, 2), (C, 2), (D, 2), (E, 2), (C, 2),
		  (E, 2), (F, 2), (G, 4), (E, 2), (F, 2), (G, 4),
		  (G, 1), (A, 1), (G, 1), (F, 1), (E, 2), (C, 2),
		  (G, 1), (A, 1), (G, 1), (F, 1), (E, 2), (C, 2),
		  (C, 2), (G3, 2), (C, 4), (C, 2), (G3, 2), (C, 4))
BARS = 64  # Achtel pro Durchgang der Melodie
REPEAT = 2  # jede Stimme spielt die Melodie so oft
OFFSET = 16  # Einsatz der nächsten Stimme: 2 Takte später
VOICES = 4
PAUSE = 12  # Achtel Pause am Ende
OCTAVE = (1, 2, 1, 2)  # Stimme 2 und 4 eine Oktave höher (x2)

# Wo in der Melodie beginnt welcher Ton? {Achtel: (Ton, Länge)}
STARTS = {}
_t = 0
for _n in MELODY:
	STARTS[_t] = _n
	_t += _n[1]


class App:
	def __init__(self, swarm):
		self.s = swarm
		now = utime.ticks_ms()
		self.tempo = 220  # ms pro Achtel
		self.running = True
		self.beat = 0  # nur der Dirigent zählt
		self.next = utime.ticks_add(now, 1500)
		self.voice = 0
		self.play_until = now
		self.level = 0
		self.played = 0
		self._pins = None

	def loop(self, now):
		s = self.s
		if s.is_leader() and s.ready() and self.running and utime.ticks_diff(now, self.next) >= 0:
			self._conduct(now)
		self._render(now)

	# ---------- Dirigent ----------

	def _conduct(self, now):
		s = self.s
		b = self.beat
		if b == 0:
			# Neuer Durchgang: Geräte auf die Stimmen verteilen (nach ID)
			order = sorted([s.id] + s.neighbors())[:27]
			s.send(b"S" + struct.pack(">%dI" % len(order), *order), relay=True)
			self._assign(order)
		s.send(b"B" + struct.pack(">H", b), relay=True)
		self._beat(b, now)
		self.next = utime.ticks_add(now, self.tempo)
		self.beat = b + 1
		if self.beat >= BARS * REPEAT + OFFSET * (VOICES - 1) + PAUSE:
			self.beat = 0

	# ---------- alle ----------

	def on_message(self, src, data):
		if data[:1] == b"S":
			n = (len(data) - 1) // 4
			self._assign(struct.unpack(">%dI" % n, data[1:1 + 4 * n]))
		elif data[:1] == b"B" and len(data) >= 3:
			self._beat(struct.unpack(">H", data[1:3])[0], utime.ticks_ms())

	# Meine Stimme = mein Platz in der Liste, reihum auf die Stimmen verteilt
	def _assign(self, order):
		if self.s.id in order:
			self.voice = order.index(self.s.id) % min(VOICES, len(order))

	# Takt b: Beginnt in meiner Stimme gerade ein Ton?
	def _beat(self, b, now):
		rel = b - OFFSET * self.voice
		if rel < 0 or rel >= BARS * REPEAT:
			return
		note = STARTS.get(rel % BARS)
		if note is None:
			return
		tone, length = note
		ms = length * self.tempo
		music.pitch(tone * OCTAVE[self.voice], max(20, ms - 30), pin=None, wait=False)
		self.play_until = utime.ticks_add(now, ms - 30)
		self.level = (G3, C, D, E, F, G, A).index(tone) * 5 // 7 + 1  # 1-5
		self.played += 1

	def status(self):
		return "Stimme %d %d" % (self.voice + 1, self.played)

	def on_command(self, words):
		w = words[0]
		if w == "tempo" and len(words) > 1:
			self.tempo = max(80, min(1000, int(words[1])))
		elif w == "stop":
			self.running = False
		elif w == "start":
			self.running = True

	def stop(self):
		pin1.write_digital(0)
		pin2.write_digital(0)

	# Display: Balken so hoch wie der Ton, sonst die Nummer der Stimme
	def _render(self, now):
		s = self.s
		playing = utime.ticks_diff(now, self.play_until) < 0
		if playing:
			s.show(BAR[self.level])
		else:
			s.show(str(self.voice + 1))
		p = (1 if s.is_leader() and s.ready() else 0, 1 if playing else 0)
		if p != self._pins:
			pin1.write_digital(p[0])
			pin2.write_digital(p[1])
			self._pins = p


# Balken-Bilder 0-5 (von unten gefüllt)
BAR = [Image(":".join("99999" if 5 - r <= h else "00000" for r in range(5))) for h in range(6)]
