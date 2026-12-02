# Läuft IN MicroPython 1.18 (im Docker-Container), nicht am PC.
# Lädt Framework + App wie auf dem micro:bit, lässt einen Knoten 4 s laufen,
# schaltet dann in den Observer-Modus und misst jeweils den Speicher.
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

# 4 s Betrieb mit einem Nachbarn: Beacons, App-Nachrichten, Code-Anfragen
import radio
t0 = utime.ticks_ms()
i = 0
while utime.ticks_diff(utime.ticks_ms(), t0) < 4000:
	i += 1
	if i % 200 == 0:
		hdr = struct.pack(">BBBBIIH", 0xA7, 4, 1, 0, 0x11, 0xFFFFFFFF, i & 0xFFFF)
		radio.inbox.append((hdr + struct.pack(">IBBHH", 0x11, 0, 1, 1, 1) + b"x", -50, 0))
		hdr = struct.pack(">BBBBIIH", 0xA7, 4, 2, 0, 0x11, 0xFFFFFFFF, (i + 1) & 0xFFFF)
		radio.inbox.append((hdr + b"F", -50, 0))
		fi = (i // 200) % 6
		hdr = struct.pack(">BBBBIIH", 0xA7, 4, 5, 0, 0x11, n.id, (i + 2) & 0xFFFF)
		radio.inbox.append((hdr + struct.pack(">BHH", fi, 1 if fi < 5 else n.vers[1], 3), -50, 0))
	try:
		n.step()
	except MemoryError:
		fail("MemoryError im Betrieb")
	if i % 500 == 0:
		used()
	utime.sleep_ms(1)
if n.app_err:
	fail("App-Fehler im Betrieb: %s" % n.app_err)
print("nach 4 s Betrieb:       %6d Byte belegt" % used())

n.shutdown()
n = None
gc.collect()
try:
	import sw_gw
	g = sw_gw.Gateway(1)
except MemoryError:
	fail("MemoryError beim Wechsel in den Observer-Modus")
print("als Observer:           %6d Byte belegt" % used())
print("Heap: %d Byte, am knappsten noch frei: %d Byte" % (total, low[0]))
print("ERGEBNIS: BESTANDEN")
