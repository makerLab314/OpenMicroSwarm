# OpenMicroSwarm - Framework (Schicht 1)
#
# Alle micro:bits bekommen dieselben Dateien, auch der Observer am PC:
#   main.py      startet alles (diese Datei)
#   sw_core.py   Funk, Protokoll, Weiterleiten (Mesh)
#   sw_node.py   Nachbarn, Anführerwahl, Befehle, Schnittstelle für die App
#   sw_ota.py    Code per Funk verteilen (Framework UND App)
#   sw_gw.py     Observer-Modus, sobald sich pc/observer.py per USB meldet
#   app.py       die eigentliche Anwendung (Schicht 2)
#
# Aufs Gerät kommen die Dateien aus microbit/kompakt/ (ohne Kommentare,
# sonst ist der Speicher zu knapp). Nach Änderungen: python tools/kompakt.py
#
# Bei jeder Änderung am Framework (irgendeine dieser Dateien außer app.py)
# hier um 1 erhöhen, dann verteilt es sich per Funk:
FW_VERSION = 3

import gc
gc.collect()
import sw_node

if __name__ == "__main__":
	sw_node.start(FW_VERSION)
