# micro:bit-Schwarm: Grundlage (Glühwürmchen-Synchronisation + Anführerwahl)

Mehrere micro:bits bilden einen Schwarm ohne Chef. Sie synchronisieren ihr Blinken selbstständig, wählen einen Anführer und wählen automatisch einen neuen, wenn der alte ausfällt. Ein zusätzlicher Observer-micro:bit am PC hört alles mit und zeigt den Zustand live an. Er kann außerdem Störungen einspielen.

## Aufbau

```
microbit/
  main.py             EINE Datei für alle Geräte (Rolle oben per ROLE einstellen)
  main_kompakt.py     gleiche Funktion ohne Kommentare, falls der Editor "zu groß" meldet
pc/
  observer.py         Live-Dashboard + Kommandos + CSV-Log
sim/
  simulate.py         Simulation des echten Codes ohne Hardware
```

## Hardware

| | Empfehlung |
|---|---|
| Schwarm-Knoten | **6** (Minimum 3, später gern 10+) |
| Observer | **1** zusätzlicher micro:bit per USB am PC |
| Version | **micro:bit V2** (V1 hat für MicroPython zu wenig RAM) |
| Strom | Knoten mit Batteriepack (2× AAA), Observer über USB |

Warum 6: Ab etwa 5 Knoten sieht man Selbstorganisation wirklich. Bei 3 wirkt es zufällig. Mit 6 kann man außerdem den Anführer abschalten und es bleiben genug Knoten übrig. Mehr Knoten erhöhen die Funklast. Das ist erst in der nächsten Ausbaustufe interessant.

**Verbindung:** Die micro:bits brauchen untereinander **keine Kabel**, alles läuft über den eingebauten 2,4-GHz-Funk.

**Ampel an jedem Knoten:**

| Ampel | micro:bit-Pin |
|---|---|
| Rot | P0 |
| Gelb | P1 |
| Grün | P2 |
| GND / − | GND |

Steckbare Ampel-Boards (z. B. Kitronik STOP:bit) nutzen genau diese Belegung. Bei anderen Sets passt ihr in `microbit/main.py` die Zeilen `PIN_RED/PIN_YELLOW/PIN_GREEN` an. Einzelne LEDs brauchen einen Vorwiderstand (ca. 100–220 Ω). Bei fertigen Ampel-Modulen ist der schon verbaut.

## Aufspielen

Es gibt nur **eine Datei**: `microbit/main.py`. Oben steht `ROLE = "knoten"` bzw. `ROLE = "observer"`.

1. python.microbit.org in Chrome/Edge öffnen, **Open…** → `microbit/main.py`.
2. **Observer:** ganz oben `ROLE = "observer"` setzen → **Send to micro:bit** (oder **Save** → `observer.hex`).
3. **Knoten:** ganz oben `ROLE = "knoten"` → **Save** → `knoten.hex`. Diese Datei per Drag & Drop auf das Laufwerk **MICROBIT** jedes Knotens ziehen.
4. **PC:** `pip install pyserial`, dann `python pc/observer.py` (bei vielen Knoten `--max-nodes 30`). Vorher im Editor den micro:bit trennen, sonst ist der USB-Port belegt.

## Code-Update per Funk

Nur **einen** Knoten per USB mit neuem Code bespielen, den Rest erledigt der Schwarm:

1. In `main.py` die Zeile `CODE_VERSION = …` um 1 erhöhen (wichtig, sonst passiert nichts).
2. `ROLE = "knoten"` lassen und auf **einen beliebigen** Knoten aufspielen.
3. Die anderen sehen im Beacon die höhere Version, holen sich den Code Stück für Stück (100 Byte pro Paket), prüfen die Prüfsumme, speichern ihn und starten neu. Danach geben sie ihn selbst weiter.
4. Während des Updates zeigt das Display einen Fortschrittsbalken, am Ende einen Haken. Bei einem Fehler kommt ein trauriges Gesicht, nach 30 s versucht der Knoten es nochmal.

Gut zu wissen:
- Verteilt wird nur Code, der auf dem Lieferanten schon läuft. Ein Knoten, der wegen eines Fehlers nicht startet, gibt nichts weiter.
- Läuft auf einem Knoten fehlerhafter Code, hilft nur USB. Deshalb neue Versionen erst auf einem Gerät ausprobieren und dann `CODE_VERSION` erhöhen.
- Der Observer wird nicht per Funk aktualisiert. Er hängt ohnehin am PC.
- Protokoll-Version 2 ist nicht mit Version 1 kompatibel: Beim Umstieg müssen einmal alle Geräte per USB bespielt werden.

## Bedienung

**Am Knoten:**
- Ampel: **Grün** = Blink-Puls, **Gelb** = ich bin Anführer, **Rot** = ich sehe keine Nachbarn
- Display: volle Fläche = Puls, Krone = Anführer, Ziffer = Anzahl Nachbarn
- **Taste A** bringt die eigene Phase durcheinander. So seht ihr, wie der Knoten sich wieder einsynchronisiert.
- **Taste B kurz** zeigt Infos, z. B. `EFCC N6 L3EF2 P1200` = eigene ID, 6 Nachbarn, Anführer 3EF2, Takt 1200 ms.
- **Taste B lang** (1 s halten, dann loslassen) zeigt alle Nachbarn mit Signalstärke, z. B. `3EF2:-52`.
- **Logo berühren** schaltet den Ton an oder aus: Alle piepen im Takt, der Anführer höher.

**Im PC-Dashboard** (Kurz-ID = 4 Hex-Zeichen aus der Tabelle):

| Befehl | Wirkung |
|---|---|
| `resync` | alle Phasen durcheinanderwürfeln: Selbstorganisation live ansehen |
| `sound an` / `sound aus` | alle piepen im Takt |
| `period 800` | Blinkperiode ändern, verbreitet sich per Gossip |
| `silence leader 10` | Anführer fällt 10 s aus: Neuwahl beobachten |
| `identify 3EF2` | Gerät im Raum finden (alles blinkt) |
| `ping 3EF2` / `ping *` | Erreichbarkeit prüfen |
| `reset 3EF2` | Neustart |

Jeder Lauf wird in `logs/schwarm_<datum>.csv` mitgeschrieben, das ist praktisch für die Auswertung und Dokumentation.

## Wie es funktioniert

**Glühwürmchen-Sync (Pulse-Coupled Oscillators):** Jeder Knoten hat eine innere Uhr, die von 0 bis zur Periode läuft. Am Ende blinkt er und sendet einen `FLASH`. Hört ein Knoten einen Flash, springt seine Uhr um 15 % ihres aktuellen Stands nach vorn. Knoten, die kurz vor dem Blinken stehen, werden dadurch „mitgerissen“. Direkt nach dem eigenen Blink (die ersten 20 %) ignoriert der Knoten fremde Pulse, damit er sich nicht gegenseitig aufschaukelt.

**Anführerwahl (lease-basiert):** Jeder Knoten führt eine Nachbartabelle. Wer seit 3,5 s nichts mehr gesendet hat, gilt als tot. Anführer ist der lebende Knoten mit der kleinsten ID, und zwar auch aus Sicht jedes einzelnen Knotens. Dadurch sind keine Wahlnachrichten nötig, und es gibt nichts, das hängen bleiben kann. Fällt der Anführer aus, steht nach etwa 3,5 s der neue fest. Kommt er zurück, übernimmt er wieder.

**Gossip:** Jeder Beacon enthält die Konfiguration (Periode + Versionsnummer). Wer eine höhere Version hört, übernimmt sie. Auch ein Knoten, der das Kommando verpasst hat oder neu dazukommt, ist so nach spätestens einer Sekunde auf Stand.

## Protokoll SWRM v2

Binär, max. 128 Byte, Big Endian. Protokoll-Version 2.

**Header (14 Byte):**

| Feld | Typ | Bedeutung |
|---|---|---|
| magic | u8 | `0xA7`, fremde Pakete werden verworfen |
| version | u8 | `2`, inkompatible Versionen werden verworfen |
| typ | u8 | 1 BEACON, 2 FLASH, 3 CMD, 4 ACK |
| ttl | u8 | verbleibende Weiterleitungen |
| quelle | u32 | Geräte-ID des Absenders (aus Hardware-Seriennummer) |
| ziel | u32 | Geräte-ID oder `0xFFFFFFFF` = alle |
| seq | u16 | Sequenznummer (Start zufällig) |

**Nutzdaten:**

| Typ | Format | Inhalt | Weitergeleitet |
|---|---|---|---|
| BEACON | `>IHHHBBH` | Anführer, cfg_ver, Periode, Phase, Nachbarn, Flags (1 Anführer, 2 allein, 4 Startphase, 8 Update), Code-Version | nein |
| FLASH | – | – | nein (lokales Signal) |
| REQ | `>HH` | Code-Version, Stück-Nr. (an einen Nachbarn) | nein |
| DATA | `>HHHHI` + bis 100 Byte | Version, Nr., Anzahl Stücke, Länge, Adler-32, Daten | nein |
| CMD | `>BHH` | Kommando, Arg1, Arg2 | ja, TTL 3 |
| ACK | `>HBb` | bestätigte seq, Kommando, RSSI beim Knoten | ja, TTL 3 |

**Robustheitsmechanismen:**
- **Fremde Daten:** Funkkanal und Gruppe trennen eure Geräte von anderen. Magic-Byte und Version filtern alles, was nicht zum Protokoll gehört. Defekte Pakete verwirft schon die Hardware-Prüfsumme (CRC) des Funkchips.
- **Duplikate:** Jedes Paket ist über Quelle + seq eindeutig und wird 15 s lang gemerkt. Weitergeleitete Kopien werden so nur einmal verarbeitet.
- **Flooding ohne Endlosschleifen:** Kommandos und ACKs werden höchstens 3× weitergeleitet, jeweils mit 5–40 ms Zufallsverzögerung, damit sich die Kopien nicht gegenseitig stören.
- **Zuverlässige Kommandos:** Gezielte Kommandos werden bestätigt. Fehlt die Bestätigung, wiederholt der Observer bis zu 6× mit **gleicher** seq. Der Knoten führt das Kommando nur einmal aus, bestätigt aber erneut (idempotent). Broadcast-Kommandos gehen doppelt raus, zusätzlich verbreitet Gossip die Konfiguration.
- **Kollisionen:** Beacons kommen mit ±200 ms Zufall, die Startphasen sind zufällig.
- **Neustarts:** Die seq beginnt zufällig, damit alte Duplikat-Einträge neue Pakete nicht blockieren.
- **Ausfälle:** Alles basiert auf Zeitablauf (Leases). Es gibt keinen Zustand, der von einer einzelnen verlorenen Nachricht abhängt.
- **Erweiterbar:** Neue Nachrichtentypen ignorieren ältere Knoten einfach. Bei inkompatiblen Änderungen wird `VERSION` erhöht.

## Simulation (ohne Hardware)

```
python sim/simulate.py --nodes 8 --loss 0.2 --jitter 8
```

Die Simulation führt den echten micro:bit-Code mit nachgebauter Hardware aus und prüft automatisch: Synchronisation, Einigkeit über den Anführer, Neuwahl bei Ausfall, Rückkehr, Resync, Gossip der Periode und ACKs. Getestet ist das mit bis zu 12 Knoten, 30 % Paketverlust und 10 ms Funklatenz. Alle Läufe haben bestanden, die Knoten blinken bis auf wenige Millisekunden gleichzeitig.

## Stellschrauben (`microbit/main.py`)

| Parameter | Standard | Wirkung |
|---|---|---|
| `EPSILON` | 0.15 | größer = schneller synchron, aber nervöser |
| `REFRACTORY` | 0.2 | Totzeit nach eigenem Blink |
| `NEIGHBOR_TIMEOUT` | 3500 ms | wie schnell ein Ausfall erkannt wird |
| `BEACON_MS` | 1000 ms | Beacon-Takt (kürzer = schneller, aber mehr Funklast) |

Wenn mehrere Teams im selben Raum arbeiten, setzt jedes Team in `microbit/main.py` einen **eigenen `CHANNEL`** (0–83), auf allen Geräten des Teams identisch.

## Nächste Ausbaustufen

1. **Mehrheitsentscheid:** Die Knoten einigen sich auf eine Ampelfarbe (neuer Typ `VOTE`).
2. **Aufgabenverteilung durch den Anführer:** Er vergibt Rollen, zum Beispiel wer welche Farbe zeigt.
3. **Mehrsprung-Netz:** Knoten weit verteilen, die Sendeleistung (`POWER`) senken und die Weiterleitung beobachten.
4. **Bewegung:** Dieselbe Protokoll-Schicht auf Fahrzeugen, Positionsdaten über eine Kamera als Observer.
