# OpenMicroSwarm - Framework (Schicht 1)
#
# Schwarm-Geräte (Autos) bekommen:
#   main.py      startet alles (diese Datei)
#   sw_core.py   Funk, Protokoll, Weiterleiten (Mesh)
#   sw_node.py   Nachbarn, Anführerwahl, Befehle, Schnittstelle für die App
#   sw_ota.py    Code per Funk verteilen (Framework UND App)
#   sw_fahr.py   Fahrwerk: Servos, Kompass, Ultraschall, Sicherheit
#   app.py       die eigentliche Anwendung (Schicht 2)
# Der Observer am PC bekommt nur main.py, sw_core.py und sw_gw.py.
# Liegt sw_gw.py auf dem Gerät, startet es als Observer.
#
# Aufs Gerät kommen die Dateien aus microbit/kompakt/ (ohne Kommentare,
# sonst ist der Speicher zu knapp). Nach Änderungen: python tools/kompakt.py
#
# Bei jeder Änderung am Framework (irgendeine dieser Dateien außer app.py)
# hier um 1 erhöhen, dann verteilt es sich per Funk:
FW_VERSION = 4

import gc
gc.collect()
try:
	import sw_gw
except ImportError:
	sw_gw = None

if __name__ == "__main__":
	if sw_gw:
		sw_gw.start(FW_VERSION)
	else:
		import sw_node
		sw_node.start(FW_VERSION)
