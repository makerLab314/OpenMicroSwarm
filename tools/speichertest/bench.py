# Läuft IN MicroPython 1.18 (im Docker-Container oder lokal), nicht am PC.
# Aufruf: micropython bench.py auto      Auto: Framework + App laden, 4 s fahren
#         micropython bench.py observer  Observer: main.py mit sw_gw.py
# Misst jeweils den Speicher.
import sys
sys.path.insert(0, ".")
import gc
import struct
import utime

gc.collect()
total = gc.mem_free()
low = [total]


def used():
	gc.collect()
	free = gc.mem_free()
	low[0] = min(low[0], free)
	return total - free


def fail(msg):
	print("FEHLER:", msg)
	print("ERGEBNIS: FEHLGESCHLAGEN")
	sys.exit(1)


def auto():
	try:
		import sw_node
	except MemoryError:
		fail("MemoryError beim Laden des Frameworks")
	print("Framework geladen:      %6d Byte belegt" % used())
	try:
		n = sw_node.Node(1)
	except MemoryError:
		fail("MemoryError beim Start des Knotens")
	if n.app_err:
		fail("App startet nicht: %s" % n.app_err)
	print("Knoten + App gestartet: %6d Byte belegt" % used())

	# 4 s Betrieb mit einem Nachbarn: Beacons, App-Nachrichten, Code-Anfragen,
	# Fahrbefehle und Kalibrierung
	import radio
	t0 = utime.ticks_ms()
	i = 0
	cmds = [b"fahr 50 50 500", b"kal kompass", b"dreh 90", b"tempo 40", b"kal null", b"period 1500"]
	while utime.ticks_diff(utime.ticks_ms(), t0) < 4000:
		i += 1
		if i % 200 == 0:
			hdr = struct.pack(">BBBBIIH", 0xA7, 5, 1, 0, 0x11, 0xFFFFFFFF, i & 0xFFFF)
			radio.inbox.append((hdr + struct.pack(">IBBHH", 0x11, 0, 1, 1, 1) + b"90,40,0,1", -50, 0))
			hdr = struct.pack(">BBBBIIH", 0xA7, 5, 2, 0, 0x11, 0xFFFFFFFF, (i + 1) & 0xFFFF)
			radio.inbox.append((hdr + b"F", -50, 0))
			fi = (i // 200) % 6
			hdr = struct.pack(">BBBBIIH", 0xA7, 5, 5, 0, 0x11, n.id, (i + 2) & 0xFFFF)
			radio.inbox.append((hdr + struct.pack(">BHH", fi, 1 if fi < 5 else n.vers[1], 3), -50, 0))
			c = cmds[(i // 200) % len(cmds)]
			hdr = struct.pack(">BBBBIIH", 0xA7, 5, 3, 0, 0x22, 0xFFFFFFFF, (i + 3) & 0xFFFF)
			radio.inbox.append((hdr + c, -50, 0))
		try:
			n.step()
			n.car.distance()
		except MemoryError:
			fail("MemoryError im Betrieb")
		if i % 500 == 0:
			used()
		utime.sleep_ms(1)
	if n.app_err:
		fail("App-Fehler im Betrieb: %s" % n.app_err)
	print("nach 4 s Betrieb:       %6d Byte belegt" % used())


def observer():
	try:
		import sw_gw
		sw_gw.Gateway(1)
	except MemoryError:
		fail("MemoryError beim Start des Observers")
	print("als Observer:           %6d Byte belegt" % used())


if sys.argv[-1] == "observer":
	observer()
else:
	auto()
print("Heap: %d Byte, am knappsten noch frei: %d Byte" % (total, low[0]))
print("ERGEBNIS: BESTANDEN")
