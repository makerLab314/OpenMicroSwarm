# OpenMicroSwarm: Schwarm-Framework für micro:bits

Mehrere micro:bits bilden einen Schwarm ohne Chef. Das Projekt ist in **zwei Schichten** aufgeteilt:

| Schicht | Datei | Aufgabe |
|---|---|---|
| **1. Framework** | `microbit/main.py` | Funk, Weiterleiten über mehrere Sprünge (Mesh), Nachbarn, Anführerwahl, Code per Funk verteilen, Observer-Modus |
| **2. App** | `microbit/app.py` | die eigentliche Anwendung, z. B. Glühwürmchen-Blinken mit Ampel |

**Alle Geräte haben denselben Code**, auch der Observer am PC. Es gibt keine Rolle mehr einzustellen.

Die App lädt man auf **ein** Gerät, am besten auf den Anführer. Der Schwarm verteilt sie dann per Funk an alle anderen. Als Beispiel liegt eine App bei, die das Blinken synchronisiert wie Glühwürmchen.

## Aufbau

```
microbit/
  main.py             Framework (Schicht 1) zum Lesen und Ändern
  kompakt/main.py     dasselbe Framework, verkleinert: DAS kommt aufs Gerät
  app.py              App (Schicht 2), Beispiel: Glühwürmchen + Ampel
pc/
  observer.py         Live-Dashboard + Kommandos + CSV-Log
sim/
  simulate.py         Simulation des echten Codes ohne Hardware
tools/
  kompakt.py          erzeugt kompakt/main.py aus main.py
```

## Hardware

| | Empfehlung |
|---|---|
| Schwarm-Knoten | **6** (Minimum 3, später gern 10+) |
| Observer | **1** zusätzlicher micro:bit per USB am PC |
| Version | **micro:bit V2** (V1 hat für MicroPython zu wenig RAM) |
| Strom | Knoten mit Batteriepack (2× AAA), Observer über USB |

Warum 6: Ab etwa 5 Knoten sieht man Selbstorganisation wirklich. Bei 3 wirkt es zufällig. Mit 6 kann man außerdem den Anführer abschalten und es bleiben genug Knoten übrig.

**Verbindung:** Die micro:bits brauchen untereinander **keine Kabel**, alles läuft über den eingebauten 2,4-GHz-Funk.

**Ampel an jedem Knoten** (für die Beispiel-App):

| Ampel | micro:bit-Pin |
|---|---|
| Rot | P0 |
| Gelb | P1 |
| Grün | P2 |
| GND / − | GND |

Steckbare Ampel-Boards (z. B. Kitronik STOP:bit) nutzen genau diese Belegung. Bei anderen Sets passt ihr in `microbit/app.py` die Zeilen `PIN_RED/PIN_YELLOW/PIN_GREEN` an. Einzelne LEDs brauchen einen Vorwiderstand (ca. 100–220 Ω).

## Aufspielen (einmalig)

1. python.microbit.org in Chrome/Edge öffnen, **Open…** → `microbit/kompakt/main.py` (die verkleinerte Variante, siehe [Speicherplatz](#speicherplatz)).
2. Nochmal **Open…** → `microbit/app.py`. Der Editor fragt, ob die Datei zum Projekt hinzugefügt werden soll: ja. Im Reiter **Project** stehen jetzt beide Dateien.
3. **Save** → `schwarm.hex`. Diese **eine** Datei per Drag & Drop auf das Laufwerk **MICROBIT** jedes Geräts ziehen, auch auf den Observer.
4. **PC:** `pip install pyserial`, dann `python pc/observer.py` (bei vielen Knoten `--max-nodes 30`). Vorher im Editor den micro:bit trennen, sonst ist der USB-Port belegt.

Der Observer ist zunächst ein ganz normaler Knoten. Sobald `pc/observer.py` sich per USB meldet (es schickt `@gw`), wechselt er in den Observer-Modus und zeigt ein Auge auf dem Display.

## Neue App verteilen

Nur **ein** Gerät braucht die neue App, den Rest erledigt der Schwarm:

1. `app.py` ändern und oben `VERSION = …` um 1 erhöhen (wichtig, sonst passiert nichts).
2. Den Anführer suchen: Er hat die gelbe Ampel bzw. die Krone im Display. Im Dashboard steht er unter `Anführer:`, mit `identify leader` blinkt sein Display.
3. Das Projekt (main.py + app.py) auf dieses Gerät spielen.
4. Die anderen sehen im Beacon die höhere App-Version, holen sich die Datei Stück für Stück (100 Byte pro Paket), prüfen die Prüfsumme, speichern sie und starten neu. Danach geben sie sie selbst weiter.

Während des Updates zeigt das Display einen Fortschrittsbalken, am Ende einen Haken. Bei einem Fehler kommt ein trauriges Gesicht, nach 30 s versucht der Knoten es nochmal. Im Dashboard sieht man in den Spalten `FW` und `App`, wer schon auf welchem Stand ist.

Gut zu wissen:
- Es klappt auch über jedes andere Gerät, die höchste `VERSION` setzt sich immer durch. Der Anführer ist nur der naheliegende Startpunkt.
- **Fehler in der App legen den Schwarm nicht lahm.** Stürzt die App ab, schaltet das Framework sie ab, zeigt ein trauriges Gesicht und meldet den Fehler im Dashboard (Zeile `App-Fehler: …`). Der Knoten bleibt im Schwarm, hört weiter zu und gibt die kaputte App **nicht** weiter.
- Deshalb braucht man nach einem Fehler kein USB an jedem Gerät: App reparieren, `VERSION` erhöhen, auf ein Gerät spielen. Die reparierte App erreicht auch die Geräte mit der abgestürzten Version.
- Das **Framework** verteilt sich genauso. Dafür in `main.py` `FW_VERSION` erhöhen, `python tools/kompakt.py` ausführen und `kompakt/main.py` aufspielen. Erst kommt das Framework, danach die App. Ein Fehler im Framework lässt sich aber nur per USB beheben. Deshalb Framework-Änderungen erst auf einem Gerät ausprobieren.
- Protokoll-Version 3 ist nicht mit älteren Versionen kompatibel: Beim Umstieg müssen einmal alle Geräte per USB bespielt werden.

## Eine eigene App schreiben

Eine App ist eine Klasse `App` in `app.py`. Alle Funktionen außer `__init__` sind optional:

```python
VERSION = 1   # bei jeder Änderung erhöhen, muss am Dateianfang stehen

from microbit import button_a, Image

class App:
    def __init__(self, swarm):          # Start (auch nach einem gespielten Ausfall)
        self.swarm = swarm
        self.zahl = 0

    def loop(self, now):                # läuft ständig
        if button_a.was_pressed():
            self.swarm.send("hallo")    # an alle Nachbarn
        self.swarm.show(Image.HAPPY if self.swarm.is_leader() else str(self.zahl))

    def on_message(self, src, data):    # Nachricht von einem anderen Knoten
        if data == b"hallo":
            self.zahl += 1

    def status(self):                   # kurzer Text, geht jede Sekunde an alle + ins Dashboard
        return str(self.zahl)

    def on_status(self, src, text):     # Status-Text eines Nachbarn
        pass

    def on_command(self, words):        # Befehl vom PC, z. B. ["zahl", "5"]
        if words[0] == "zahl":
            self.zahl = int(words[1])

    def stop(self):                     # vor Ausfall, Neustart oder Update
        pass
```

Was das Framework der App bietet (`self.swarm`):

| Aufruf | Bedeutung |
|---|---|
| `swarm.id`, `swarm.leader` | eigene ID, ID des Anführers |
| `swarm.is_leader()` | bin ich Anführer? |
| `swarm.ready()` | Startphase (2,5 s) vorbei, Anführer steht fest |
| `swarm.alive`, `swarm.neighbors()` | Anzahl bzw. IDs der lebenden Nachbarn |
| `swarm.send(daten, to=id, relay=False)` | Nachricht (bytes oder Text, max. 114 Byte) an alle oder eine ID. `relay=True` reicht sie über bis zu 3 Sprünge weiter |
| `swarm.log(text)` | Text erscheint im PC-Dashboard (höchstens 4× pro Sekunde) |
| `swarm.show(bild, ms=0)` | Bild oder Text anzeigen. **Statt** `display.show`, damit Update-Balken und Infos nicht überschrieben werden |
| `swarm.scroll(text)` | Lauftext, statt `display.scroll` |
| `swarm.short(id)`, `swarm.now()` | Kurz-ID wie `3EF2`, Zeit in ms |

Platz für die App: ca. 9 KB (siehe [Speicherplatz](#speicherplatz)).

Regeln: Tasten A und B gehören der App, das Logo gehört dem Framework. Die App darf nicht blockieren (kein `sleep` länger als ein paar ms, kein `wait=True`), sonst hört der Knoten nicht mehr zu. Pins, Sound und Sensoren darf die App direkt benutzen.

## Bedienung

**Am Knoten (Framework, immer):**
- **Logo kurz berühren** zeigt Infos, z. B. `EFCC N6 L3EF2 F1 A2` = eigene ID, 6 Nachbarn, Anführer 3EF2, Framework v1, App v2. Nach einem App-Absturz steht der Fehler dahinter.
- **Logo 1 s halten** zeigt alle Nachbarn mit Signalstärke, z. B. `3EF2:-52`.
- Display: Fortschrittsbalken = Update läuft, trauriges Gesicht = App abgestürzt, Zielscheibe = `identify`, schlafendes Gesicht = `silence`.

**Glühwürmchen-App:**
- Ampel: **Grün** = Blink-Puls, **Gelb** = ich bin Anführer, **Rot** = ich sehe keine Nachbarn
- Display: volle Fläche = Puls, Krone = Anführer, Ziffer = Anzahl Nachbarn
- **Taste A** bringt die eigene Phase durcheinander. So seht ihr, wie der Knoten sich wieder einsynchronisiert.
- **Taste B** schaltet den Ton an oder aus: Alle piepen im Takt, der Anführer höher.

**Im PC-Dashboard** (Kurz-ID = 4 Hex-Zeichen aus der Tabelle):

| Befehl | Wirkung |
|---|---|
| `silence leader 10` | Anführer fällt 10 s aus: Neuwahl beobachten (Framework) |
| `identify 3EF2` | Gerät im Raum finden (Framework) |
| `ping 3EF2` / `ping *` | Erreichbarkeit prüfen (Framework) |
| `reset 3EF2` | Neustart (Framework) |
| `resync` | alle Phasen durcheinanderwürfeln (App) |
| `period 800` | Blinkperiode ändern, verbreitet sich per Gossip (App) |
| `sound an` / `sound aus` | alle piepen im Takt (App) |
| `@3EF2 sound an` | App-Befehl nur an einen Knoten, mit Bestätigung |

Alles, was das Framework nicht kennt, geht als Text an `on_command` der App. Jeder Lauf wird in `logs/schwarm_<datum>.csv` mitgeschrieben.

## Wie es funktioniert

**Anführerwahl (lease-basiert, Framework):** Jeder Knoten führt eine Nachbartabelle. Wer seit 3,5 s nichts mehr gesendet hat, gilt als tot. Anführer ist der lebende Knoten mit der kleinsten ID, und zwar aus Sicht jedes einzelnen Knotens. Dadurch sind keine Wahlnachrichten nötig, und es gibt nichts, das hängen bleiben kann. Fällt der Anführer aus, steht nach etwa 3,5 s der neue fest. Kommt er zurück, übernimmt er wieder.

**Code-Verteilung (Framework):** Jeder Beacon enthält die Framework- und die App-Version. Wer eine höhere hört, holt sich die Datei vom Absender. Antwortet der nicht, fragt er einen anderen Nachbarn mit derselben Version. Mitgehörte Stücke für andere zählen auch. Wer eine App hat, die abstürzt, setzt im Beacon einen Merker. Von dem holt sich niemand die App.

**Glühwürmchen-Sync (Pulse-Coupled Oscillators, App):** Jeder Knoten hat eine innere Uhr, die von 0 bis zur Periode läuft. Am Ende blinkt er und schickt die App-Nachricht `F`. Hört ein Knoten ein `F`, springt seine Uhr um 15 % ihres aktuellen Stands nach vorn. Knoten, die kurz vor dem Blinken stehen, werden dadurch „mitgerissen“. Direkt nach dem eigenen Blink (die ersten 20 %) ignoriert der Knoten fremde Pulse.

**Gossip (App):** Der Status-Text der App (`1200/3` = Periode/Version) geht mit jedem Beacon raus. Wer eine höhere Version hört, übernimmt sie. Auch ein Knoten, der das Kommando verpasst hat oder neu dazukommt, ist so nach spätestens einer Sekunde auf Stand.

## Protokoll SWRM v3

Binär, max. 128 Byte, Big Endian. Protokoll-Version 3.

**Header (14 Byte):**

| Feld | Typ | Bedeutung |
|---|---|---|
| magic | u8 | `0xA7`, fremde Pakete werden verworfen |
| version | u8 | `3`, inkompatible Versionen werden verworfen |
| typ | u8 | siehe unten |
| ttl | u8 | verbleibende Weiterleitungen |
| quelle | u32 | Geräte-ID des Absenders (aus Hardware-Seriennummer) |
| ziel | u32 | Geräte-ID oder `0xFFFFFFFF` = alle |
| seq | u16 | Sequenznummer (Start zufällig) |

**Nutzdaten:**

| Typ | Format | Inhalt | Weitergeleitet |
|---|---|---|---|
| 1 BEACON | `>IBBHH` + Text | Anführer, Merker (1 Anführer, 2 allein, 4 Startphase, 8 Update, 16 App-Fehler), Nachbarn, FW-Version, App-Version, App-Status (max. 24 Byte) | nein |
| 2 MSG | beliebig | App-Nachricht (`swarm.send`) | nein |
| 3 CMD | Text | Befehl vom Observer, z. B. `silence 10` | ja, TTL 3 |
| 4 ACK | `>Hb` | bestätigte seq, RSSI beim Knoten | ja, TTL 3 |
| 5 REQ | `>BHH` | Datei (0 main.py, 1 app.py), Version, Stück-Nr. (an einen Nachbarn) | nein |
| 6 DATA | `>BHHHHI` + bis 100 Byte | Datei, Version, Nr., Anzahl Stücke, Länge, Adler-32, Daten | nein |
| 7 MSGR | beliebig | App-Nachricht mit `relay=True` | ja, TTL 3 |
| 8 LOG | Text | `swarm.log` und App-Fehler an den Observer | ja, TTL 3 |

**USB (Observer ↔ PC):** Der PC schickt `@gw` (Observer-Modus an) und Zeilen `<ziel|*> <befehl …>`. Der Observer schreibt CSV-Zeilen: `G` bereit, `B` Beacon, `M` App-Nachricht, `L` Log, `A` Bestätigung, `X` keine Antwort, `OK` gesendet, `S` Statistik, `ERR` Fehler.

**Robustheitsmechanismen:**
- **Fremde Daten:** Funkkanal und Gruppe trennen eure Geräte von anderen. Magic-Byte und Version filtern alles, was nicht zum Protokoll gehört. Defekte Pakete verwirft schon die Hardware-Prüfsumme (CRC) des Funkchips.
- **Duplikate:** Jedes weitergeleitete Paket ist über Quelle + seq eindeutig und wird 15 s lang gemerkt. Kopien werden so nur einmal verarbeitet.
- **Flooding ohne Endlosschleifen:** Höchstens 3× weitergeleitet, jeweils mit 5–40 ms Zufallsverzögerung.
- **Zuverlässige Kommandos:** Gezielte Kommandos werden bestätigt. Fehlt die Bestätigung, wiederholt der Observer bis zu 6× mit **gleicher** seq. Der Knoten führt das Kommando nur einmal aus, bestätigt aber erneut. Broadcast-Kommandos gehen doppelt raus.
- **Kollisionen:** Beacons kommen mit ±200 ms Zufall.
- **Ausfälle:** Alles basiert auf Zeitablauf (Leases). Es gibt keinen Zustand, der von einer einzelnen verlorenen Nachricht abhängt.
- **App-Fehler:** werden abgefangen, gemeldet und nicht weiterverteilt.

## Simulation (ohne Hardware)

```
python sim/simulate.py --nodes 8 --loss 0.2 --jitter 8
```

Mit `SCHWARM_DATEI=kompakt/main.py` testet sie die verkleinerte Variante. Die Simulation führt das echte Framework und die echte App mit nachgebauter Hardware aus. Alle Geräte bekommen dieselben Dateien, auch der Observer. Geprüft wird automatisch: Observer per Handshake, Synchronisation, Einigkeit über den Anführer, Neuwahl bei Ausfall, Rückkehr, Resync, Gossip der Periode, Ton, ACKs, App-Update vom Anführer aus, eine abstürzende App (Schwarm läuft weiter, App wird nicht verteilt), Reparatur per Funk und ein Framework-Update. Getestet mit 3 bis 12 Knoten, bis 30 % Paketverlust und 10 ms Funklatenz.

## Stellschrauben

| Parameter | Datei | Standard | Wirkung |
|---|---|---|---|
| `NEIGHBOR_TIMEOUT` | main.py | 3500 ms | wie schnell ein Ausfall erkannt wird |
| `BEACON_MS` | main.py | 1000 ms | Beacon-Takt (kürzer = schneller, aber mehr Funklast) |
| `CHANNEL` | main.py | 42 | eigener Kanal pro Team (0–83), auf allen Geräten gleich |
| `EPSILON` | app.py | 0.15 | größer = schneller synchron, aber nervöser |
| `REFRACTORY` | app.py | 0.2 | Totzeit nach eigenem Blink |

## Speicherplatz

Der micro:bit hat nur ca. 30 KB Speicher für Dateien. Framework und App müssen zusammen hineinpassen, sonst meldet der Editor beim Speichern **"There is no storage space left"**. Das lesbare `main.py` ist mit allen Kommentaren zu groß. Aufs Gerät kommt deshalb `kompakt/main.py`: derselbe Code ohne Kommentare und mit kurzen Namen (ca. 14 statt 26 KB). Für die App bleiben so ca. 9 KB.

Nach jeder Änderung an `main.py` die kompakte Variante neu erzeugen:

```
pip install python-minifier
python tools/kompakt.py
```

Das Skript zeigt auch an, wie viel Platz für die App noch bleibt. Wird die App zu groß, helfen kürzere Kommentare in `app.py`. Alle Geräte sollten die kompakte Variante haben, sonst passen die Prüfsummen beim Verteilen nicht zusammen.

## Nächste Ausbaustufen

1. **Mehrheitsentscheid:** Die Knoten einigen sich auf eine Ampelfarbe, als App mit `send` und `on_message`.
2. **Aufgabenverteilung durch den Anführer:** Er vergibt per `send(..., to=id)` Rollen, zum Beispiel wer welche Farbe zeigt.
3. **App vom PC verteilen:** `observer.py` schickt die App per USB an den Observer, der sie in den Schwarm einspeist. Dann muss man gar kein Gerät mehr per USB bespielen.
4. **Mehrsprung-Netz:** Knoten weit verteilen, die Sendeleistung (`POWER`) senken und `relay=True` beobachten.
