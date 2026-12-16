# OpenMicroSwarm: Schwarm-Framework für micro:bits

Mehrere micro:bits bilden einen Schwarm ohne Chef. Das Projekt ist in **zwei Schichten** aufgeteilt:

| Schicht | Datei | Aufgabe |
|---|---|---|
| **1. Framework** | `microbit/main.py` + `microbit/sw_*.py` | Funk, Weiterleiten über mehrere Sprünge (Mesh), Nachbarn, Anführerwahl, Code per Funk verteilen, Observer-Modus |
| **2. App** | eine Datei aus `microbit/apps/` | die eigentliche Anwendung, z. B. ein Kanon über alle Geräte |

Alle Schwarm-Geräte haben denselben Code. Der Observer am PC bekommt nur drei Dateien (`kompakt/observer/`) und ist dadurch automatisch Observer.

**Autos:** Das Framework kann auch fahren (`sw_fahr.py`): zwei 360°-Servos, Kompass-Kurs, Not-Aus, Schutz bei Hochheben, Kippen und Anstoßen, optional ein Ultraschallsensor. Verkabelung, Kalibrieren und Aufspielen stehen in **[docs/autos.md](docs/autos.md)**, der Kursplan in **[docs/kursplan.md](docs/kursplan.md)**. Eine Kamera ist nicht nötig, Marker für eine spätere Deckenkamera liegen in `marker/marker.pdf`.

Die App lädt man auf **ein** Gerät, am besten auf den Anführer. Der Schwarm verteilt sie dann per Funk an alle anderen. Als Beispiel liegt eine App bei, die das Blinken synchronisiert wie Glühwürmchen.

## Aufbau

```
microbit/
  main.py             Framework (Schicht 1): startet alles, enthält FW_VERSION
  sw_core.py          Framework: Funk, Protokoll, Weiterleiten (Mesh)
  sw_node.py          Framework: Nachbarn, Anführerwahl, Befehle, Schnittstelle für die App
  sw_ota.py           Framework: Code per Funk verteilen
  sw_fahr.py          Framework: Fahren, Kompass, Sicherheit, Ultraschall
  sw_gw.py            nur Observer: Brücke zwischen Funk und USB
  apps/               Apps (Schicht 2), eine davon kommt als app.py aufs Gerät:
    kalibrieren.py        Autos einrichten (Standard)
    konsens.py            alle einigen sich auf eine Richtung (Vicsek)
    tanz.py               Glühwürmchen-Sync als Wackeltanz
    wischen.py            Fläche abfahren, Nachbarn ausweichen
    kanon.py              "Bruder Jakob" als vierstimmiger Kanon
    ode_an_die_freude.py  Melodie wandert Ton für Ton durch den Schwarm
    gluehwuermchen.py     Blinken synchronisieren + Ampel (nicht auf Autos, Pins!)
  kompakt/            verkleinert: DAS kommt auf die Schwarm-Geräte
    observer/         verkleinert: DAS kommt auf den Observer
pc/
  observer.py         Live-Dashboard + Kommandos + CSV-Log
sim/
  simulate.py         Simulation des echten Codes ohne Hardware
  autos.py            dasselbe mit Fahrphysik (Kompass, Servos, Wände, Ultraschall)
tools/
  kompakt.py          erzeugt den Ordner kompakt/
  speichertest/       prüft mit MicroPython 1.18, ob alles in 64 KB RAM passt
  marker/             Marker-PDF für die Deckenkamera erzeugen und prüfen
docs/
  autos.md            Autos: Verkabelung, Aufspielen, Kalibrieren, Befehle
  kursplan.md         Kursplan (mit und ohne Kamera)
marker/marker.pdf     Marker zum Ausdrucken (A4)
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

Die Ampel belegt P1/P2, dort hängen bei den Autos die Servos. `gluehwuermchen` daher nur auf Geräten ohne Auto benutzen, für Autos gibt es `tanz`.

Steckbare Ampel-Boards (z. B. Kitronik STOP:bit) nutzen genau diese Belegung. Bei anderen Sets passt ihr in `microbit/apps/gluehwuermchen.py` die Zeilen `PIN_RED/PIN_YELLOW/PIN_GREEN` an. Einzelne LEDs brauchen einen Vorwiderstand (ca. 100–220 Ω).

## Aufspielen (einmalig)

1. python.microbit.org in Chrome/Edge öffnen, **Open…** und **alle sechs Dateien** aus `microbit/kompakt/` auswählen (`main.py`, `sw_core.py`, `sw_node.py`, `sw_ota.py`, `sw_fahr.py`, `app.py`). Falls der Editor nur eine Datei auf einmal nimmt: nacheinander öffnen. Bei der Frage, ob eine Datei zum Projekt hinzugefügt werden soll: ja. Im Reiter **Project** müssen alle sechs stehen.
2. **Save** → `schwarm.hex`. Diese **eine** Datei per Drag & Drop auf das Laufwerk **MICROBIT** jedes Schwarm-Geräts ziehen. Für den **Observer** dasselbe mit den drei Dateien aus `microbit/kompakt/observer/` (`main.py`, `sw_core.py`, `sw_gw.py`) als eigenes Projekt.

Achtung bei Autos: Eine `.hex` löscht alle Dateien, auch die Kalibrierung `kal.txt`. Spätere Updates daher per Funk oder `ufs put` (siehe [docs/autos.md](docs/autos.md#aufspielen-der-plan)).
3. **PC:** `pip install pyserial`, dann `python pc/observer.py` (bei vielen Knoten `--max-nodes 30`). Vorher im Editor den micro:bit trennen, sonst ist der USB-Port belegt.

**Ohne Web-Editor (Kommandozeile):** Ist MicroPython schon auf dem micro:bit (z. B. nach einmal Bespielen mit dem Editor), kopiert `microfs` die Dateien direkt per USB. Vorher den Editor schließen, alte Dateien mit `ufs ls` / `ufs rm <name>` entfernen, dann in `microbit/kompakt/`:

```
pip install microfs
ufs put sw_core.py
ufs put sw_node.py
ufs put sw_ota.py
ufs put sw_fahr.py
ufs put app.py
ufs put main.py
```

`main.py` zuletzt, danach Reset drücken.

Der Observer erkennt sich an `sw_gw.py` und startet direkt im Observer-Modus. Er nimmt nicht am Schwarm teil und wird nicht per Funk aktualisiert. `pc/observer.py` meldet sich per USB mit `@gw` an.

## Neue App verteilen

Nur **ein** Gerät braucht die neue App, den Rest erledigt der Schwarm:

1. App in `microbit/apps/` ändern oder eine andere wählen. Oben `VERSION = …` muss **höher** sein als die App, die gerade im Schwarm läuft. Das erledigt `kompakt.py`: Hat sich die App gegenüber `kompakt/app.py` geändert, zählt es die Version automatisch hoch. Also nur `python tools/kompakt.py <name>`, z. B. `python tools/kompakt.py ode_an_die_freude`. Das legt die App verkleinert als `kompakt/app.py` ab.
2. Den Anführer suchen: Er hat die gelbe Ampel bzw. die Krone im Display. Im Dashboard steht er unter `Anführer:`, mit `identify leader` blinkt sein Display.
3. Das Projekt (alle Dateien aus `microbit/kompakt/`) auf dieses Gerät spielen.
4. Die anderen sehen im Beacon die höhere App-Version, holen sich die Datei Stück für Stück (100 Byte pro Paket), prüfen die Prüfsumme, speichern sie und starten neu. Danach geben sie sie selbst weiter.

Während des Updates zeigt das Display einen Fortschrittsbalken, am Ende einen Haken. Bei einem Fehler kommt ein trauriges Gesicht, nach 30 s versucht der Knoten es nochmal. Im Dashboard sieht man in den Spalten `FW` und `App`, wer schon auf welchem Stand ist.

Gut zu wissen:
- Es klappt auch über jedes andere Gerät, die höchste `VERSION` setzt sich immer durch. Der Anführer ist nur der naheliegende Startpunkt.
- **Fehler in der App legen den Schwarm nicht lahm.** Stürzt die App ab, schaltet das Framework sie ab, zeigt ein trauriges Gesicht und meldet den Fehler im Dashboard (Zeile `App-Fehler: …`). Der Knoten bleibt im Schwarm, hört weiter zu und gibt die kaputte App **nicht** weiter.
- Deshalb braucht man nach einem Fehler kein USB an jedem Gerät: App reparieren, `VERSION` erhöhen, auf ein Gerät spielen. Die reparierte App erreicht auch die Geräte mit der abgestürzten Version.
- Das **Framework** verteilt sich genauso, alle fünf Dateien (`sw_core`, `sw_node`, `sw_ota`, `sw_fahr`, `main`). Dafür in `main.py` `FW_VERSION` erhöhen (auch wenn ihr nur eine `sw_*.py` geändert habt), `python tools/kompakt.py` ausführen und aufspielen. Erst kommt das Framework, danach die App. Ein Fehler im Framework lässt sich aber nur per USB beheben. Deshalb Framework-Änderungen erst auf einem Gerät ausprobieren.
- Protokoll-Version 5 ist nicht mit älteren Versionen kompatibel: Beim Umstieg müssen einmal alle Geräte per USB bespielt werden.

## Eine eigene App schreiben

Eine App ist eine Datei in `microbit/apps/` mit einer Klasse `App`. Alle Funktionen außer `__init__` sind optional:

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

Bei Autos kommt `swarm.car` dazu: `go(tempo, kurs)`, `turn(grad)`, `turn_to(kurs)`, `drive(l, r, ms)`, `stop()`, `heading()`, `distance()`, `bumped()`, `upset`, `halt`. Details in [docs/autos.md](docs/autos.md).

Platz für die App: ca. 2,4 KB nach dem Verkleinern, die Auto-Apps brauchen 1,6–1,7 KB davon (siehe [Speicherplatz](#speicherplatz)).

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
| `stopp` / `weiter` | Not-Aus für alle Autos, danach weiter (Framework) |
| `fahr 50 50 1000`, `dreh 90`, `kurs 0` | Autos direkt steuern (Framework) |
| `kal null` | aktuelle Richtung wird Kurs 0 (Framework) |

Alles, was das Framework nicht kennt, geht als Text an `on_command` der App. Jeder Lauf wird in `logs/schwarm_<datum>.csv` mitgeschrieben.

## Wie es funktioniert

**Anführerwahl (lease-basiert, Framework):** Jeder Knoten führt eine Nachbartabelle. Wer seit 3,5 s nichts mehr gesendet hat, gilt als tot. Anführer ist der lebende Knoten mit der kleinsten ID, und zwar aus Sicht jedes einzelnen Knotens. Dadurch sind keine Wahlnachrichten nötig, und es gibt nichts, das hängen bleiben kann. Fällt der Anführer aus, steht nach etwa 3,5 s der neue fest. Kommt er zurück, übernimmt er wieder. Geräte, deren App abgestürzt ist, können nicht Anführer sein (Merker 16 im Beacon). Sonst würde z. B. ein Dirigent mit kaputter App den ganzen Schwarm stumm schalten.

**Code-Verteilung (Framework):** Jeder Beacon enthält die Framework- und die App-Version. Wer eine höhere hört, holt sich die Datei vom Absender. Antwortet der nicht, fragt er einen anderen Nachbarn mit derselben Version. Mitgehörte Stücke für andere zählen auch. Wer eine App hat, die abstürzt, setzt im Beacon einen Merker. Von dem holt sich niemand die App.

**Glühwürmchen-Sync (Pulse-Coupled Oscillators, App):** Jeder Knoten hat eine innere Uhr, die von 0 bis zur Periode läuft. Am Ende blinkt er und schickt die App-Nachricht `F`. Hört ein Knoten ein `F`, springt seine Uhr um 15 % ihres aktuellen Stands nach vorn. Knoten, die kurz vor dem Blinken stehen, werden dadurch „mitgerissen“. Direkt nach dem eigenen Blink (die ersten 20 %) ignoriert der Knoten fremde Pulse.

**Gossip (App):** Der Status-Text der App (`1200/3` = Periode/Version) geht mit jedem Beacon raus. Wer eine höhere Version hört, übernimmt sie. Auch ein Knoten, der das Kommando verpasst hat oder neu dazukommt, ist so nach spätestens einer Sekunde auf Stand.

## Protokoll SWRM v5

Binär, max. 128 Byte, Big Endian. Protokoll-Version 5.

**Header (14 Byte):**

| Feld | Typ | Bedeutung |
|---|---|---|
| magic | u8 | `0xA7`, fremde Pakete werden verworfen |
| version | u8 | `5`, inkompatible Versionen werden verworfen |
| typ | u8 | siehe unten |
| ttl | u8 | verbleibende Weiterleitungen |
| quelle | u32 | Geräte-ID des Absenders (aus Hardware-Seriennummer) |
| ziel | u32 | Geräte-ID oder `0xFFFFFFFF` = alle |
| seq | u16 | Sequenznummer (Start zufällig) |

**Nutzdaten:**

| Typ | Format | Inhalt | Weitergeleitet |
|---|---|---|---|
| 1 BEACON | `>IBBHH` + Text | Anführer, Merker (1 Anführer, 2 allein, 4 Startphase, 8 Update, 16 App-Fehler, 32 Not-Aus, 64 gekippt/hochgehoben), Nachbarn, FW-Version, App-Version, App-Status (max. 24 Byte) | nein |
| 2 MSG | beliebig | App-Nachricht (`swarm.send`) | nein |
| 3 CMD | Text | Befehl vom Observer, z. B. `silence 10` | ja, TTL 3 |
| 4 ACK | `>Hb` | bestätigte seq, RSSI beim Knoten | ja, TTL 3 |
| 5 REQ | `>BHH` | Datei (0–4 Framework in der Reihenfolge sw_core, sw_node, sw_ota, sw_fahr, main; 5 app.py), Version, Stück-Nr. (an einen Nachbarn) | nein |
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

Mit `SCHWARM_ORDNER=kompakt` testet sie die verkleinerten Dateien. Die Simulation führt das echte Framework und die echte App mit nachgebauter Hardware aus. Alle Geräte bekommen dieselben Dateien, auch der Observer. Geprüft wird automatisch: Observer per Handshake, Synchronisation, Einigkeit über den Anführer, Neuwahl bei Ausfall, Rückkehr, Resync, Gossip der Periode, Ton, ACKs, App-Update vom Anführer aus, eine abstürzende App (Schwarm läuft weiter, App wird nicht verteilt), Reparatur per Funk und ein Framework-Update. Getestet mit 3 bis 12 Knoten, bis 30 % Paketverlust und 10 ms Funklatenz.

```
python sim/autos.py
```

simuliert Autos mit Fahrphysik (verdrehter Einbau, Magnetfeld der Servos, ungleiche Räder, Wände, Ultraschall) und prüft Kompass-Kalibrierung, `dreh`/`kurs`, Konsens, Rauschen, Not-Aus, Hochheben, Wischen und Tanz. Siehe [docs/autos.md](docs/autos.md#prüfen-ohne-hardware).

## Stellschrauben

| Parameter | Datei | Standard | Wirkung |
|---|---|---|---|
| `NEIGHBOR_TIMEOUT` | sw_node.py | 3500 ms | wie schnell ein Ausfall erkannt wird |
| `BEACON_MS` | sw_node.py | 1000 ms | Beacon-Takt (kürzer = schneller, aber mehr Funklast) |
| `CHANNEL` | sw_core.py | 42 | eigener Kanal pro Team (0–83), auf allen Geräten gleich |
| `EPSILON` | apps/gluehwuermchen.py | 0.15 | größer = schneller synchron, aber nervöser |
| `REFRACTORY` | apps/gluehwuermchen.py | 0.2 | Totzeit nach eigenem Blink |

## Speicherplatz

Der micro:bit V2 hat zwei Engpässe:

| Speicher | Größe | Was passiert, wenn es nicht reicht |
|---|---|---|
| Dateien (Flash) | knapp 20 KB (160 Blöcke à 126 Byte) | Der Editor meldet beim Speichern **"There is no storage space left"** |
| Arbeitsspeicher (RAM) für Python | 64 KB | Der micro:bit zeigt ein trauriges Gesicht, über Serial kommt `MemoryError` |

**Arbeitsspeicher:** Der micro:bit übersetzt jede `.py`-Datei beim Start selbst und braucht dabei kurzzeitig ein Vielfaches ihrer Größe. Deshalb ist das Framework auf mehrere kleine Dateien verteilt, die nacheinander übersetzt werden. Der Observer-Teil (`sw_gw.py`) wird nur geladen, wenn ein Gerät wirklich Observer wird. Gemessen mit MicroPython 1.18 und 64 KB Heap: Im Betrieb bleiben je nach App ca. 27–29 KB frei, beim Observer ca. 46 KB. Als eine einzige Datei bräuchte das Framework über 80 KB und startet nicht.

**Dateien:** Laut Firmware hat der V2 24 KB Flash für Dateien, davon 4 KB Reserve. Jede Datei belegt ganze Blöcke. Aufs Gerät kommen deshalb die Dateien aus `kompakt/`: derselbe Code ohne Kommentare und mit kurzen Namen. Das Framework belegt 141 der 160 Blöcke, Konstanten werden dafür beim Verkleinern eingesetzt und interne Namen gekürzt. Für eine App bleiben ca. 2,4 KB (nach dem Verkleinern, also deutlich mehr Quelltext mit Kommentaren).

Nach jeder Änderung an einer Datei in `microbit/` den Ordner `kompakt/` neu erzeugen:

```
pip install python-minifier
python tools/kompakt.py
```

Das Skript rechnet die Blöcke genau nach und bricht ab, wenn es nicht passt.

**Arbeitsspeicher vor dem Flashen prüfen** (braucht Docker, beim ersten Mal wird MicroPython 1.18 gebaut, ca. 2 Minuten):

```
python tools/speichertest/run.py
```

Ohne Docker geht es mit einem selbst gebauten 32-Bit-MicroPython 1.18: `python tools/speichertest/run.py --micropython /pfad/zu/micropython`.

Der Test führt die Dateien aus `kompakt/` in derselben MicroPython-Version wie auf dem micro:bit aus, als 32-Bit-Programm mit 64 KB Heap: Framework laden, Knoten mit App 4 s betreiben, in den Observer-Modus wechseln. Bei einem `MemoryError` schlägt er fehl. Er ist eine gute Näherung, ersetzt aber keinen Test auf echter Hardware. Stand jetzt bestehen alle sieben Apps, Auto- und Observer-Modus. Kommentare in der App zählen nicht, die werden beim Verkleinern entfernt. Alle Geräte sollten die Dateien aus `kompakt/` haben, sonst passen die Prüfsummen beim Verteilen nicht zusammen.

## Nächste Ausbaustufen

1. **Auf echter Hardware prüfen:** Servo-Pulse, Kompass, Schwellen für Kippen und Anstoßen (Checkliste in [docs/autos.md](docs/autos.md)).
2. **Blockly:** Blöcke direkt auf `swarm` und `swarm.car` abbilden, siehe [docs/kursplan.md](docs/kursplan.md#später-blockly).
3. **App vom PC verteilen:** `observer.py` schickt die App per USB an den Observer, der sie in den Schwarm einspeist. Dann muss man gar kein Gerät mehr per USB bespielen.
4. **Deckenkamera (optional):** Raspberry Pi erkennt die Marker und schickt Positionen per Funk. Damit gehen Formationen, Sumo-Schiedsrichter und kollektiver Transport zum Ziel.
