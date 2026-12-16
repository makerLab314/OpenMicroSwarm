# Die Autos: Anschluss, Aufspielen, Kalibrieren, Sicherheit

Jedes Auto ist ein micro:bit V2 mit zwei 360-Grad-Servos (Differentialantrieb) und einer Kugelrolle, optional mit einem Ultraschallsensor. Das Fahren steckt im Framework (`microbit/sw_fahr.py`). Jede App kann darüber fahren, aber die Sicherheit nicht abschalten.

## Anschluss

| Was | micro:bit | Hinweis |
|---|---|---|
| Servo links (in Fahrtrichtung) | **P1** | Signal (meist gelb/orange/weiß) |
| Servo rechts | **P2** | |
| Servos + / − | **eigener Akku 4,8–6 V** (z. B. 4× AA) oder Servo-Board | **nicht** aus dem 3-V-Pin des micro:bit. GND von Akku und micro:bit verbinden. |
| Ultraschall HC-SR04 (blau) Trig | **P8** | |
| Ultraschall Echo | **P16 über Spannungsteiler** | Der blaue HC-SR04 gibt am Echo **5 V** aus. 1 kΩ von Echo nach P16, 2 kΩ von P16 nach GND. Oder die 3,3-V-Version HC-SR04P nehmen, dann direkt. |
| Ultraschall VCC / GND | 5 V / GND | |

Für P8 und P16 braucht man ein Breakout- oder Servo-Board, das die Pins der Steckleiste herausführt. Wer andere Pins nutzt, ändert oben in `microbit/sw_fahr.py` die Zeilen `PIN_L`, `PIN_R`, `PIN_TRIG` und `PIN_ECHO`, erhöht `FW_VERSION` und erzeugt `kompakt/` neu.

Den micro:bit möglichst ein paar Zentimeter weg von den Servos einbauen und keine Stahlschrauben direkt daneben, denn der Kompass misst jedes Magnetfeld. Feste Störungen rechnet die Kalibrierung heraus. Die Einbaulage ist egal (flach, hochkant, gedreht), das Auto merkt sie sich beim Kalibrieren.

Ohne Ultraschallsensor läuft alles genauso. `car.distance()` liefert dann `None`, und die App Wischen reagiert nur auf Stöße.

## Aufspielen: der Plan

Protokoll 5 versteht sich nicht mit dem alten Stand. **Einmal müssen alle Geräte per USB neu bespielt werden**, danach geht alles per Funk.

**1. Observer (der eine micro:bit am PC)**
python.microbit.org → **Open…** → die drei Dateien aus `microbit/kompakt/observer/` (`main.py`, `sw_core.py`, `sw_gw.py`) → **Save** → `observer.hex` aufs Laufwerk MICROBIT ziehen. Auf dem Display erscheint ein Auge. Liegt `sw_gw.py` auf einem Gerät, ist es der Observer. Darum gehört diese Datei **nie** auf ein Auto.

**2. Autos**
python.microbit.org → **Open…** → die sechs Dateien aus `microbit/kompakt/` (`main.py`, `sw_core.py`, `sw_node.py`, `sw_ota.py`, `sw_fahr.py`, `app.py`) → **Save** → `auto.hex` auf jedes Auto ziehen. Die `app.py` im Repo ist die Kalibrier-App. Das Display zeigt `?`, weil der Kompass noch nicht kalibriert ist.

**3. PC:** `pip install pyserial`, dann `python pc/observer.py`.

**4. Kalibrieren** (siehe unten), einmal pro Auto.

**5. Eine andere App verteilen**, z. B. den Konsens:

```bash
python tools/kompakt.py konsens
```

Das Skript zählt die `VERSION` selbst hoch, wenn die App neu oder geändert ist. Danach kommt `app.py` auf **ein** Gerät, der Schwarm verteilt sie (Fortschrittsbalken im Display). Dafür gibt es zwei Wege:

- **Mit microfs, auf ein Auto:** `cd microbit/kompakt`, dann `ufs put app.py`, dann Reset. Die Kalibrierung (`kal.txt`) bleibt erhalten.
- **Mit einem Verteiler-micro:bit:** ein micro:bit ohne Auto, per Editor mit allen sechs Dateien aus `microbit/kompakt/` bespielt (wie Schritt 2). Er macht im Schwarm mit und gibt die App weiter. Das ist am einfachsten für den Kurs.

> **Achtung:** Eine `.hex`-Datei (Editor, Drag & Drop, „Send to micro:bit“) ersetzt **alle** Dateien auf dem Gerät, auch `kal.txt`. Ein Auto, das so neu bespielt wurde, muss neu kalibriert werden. Apps deshalb per Funk oder mit `ufs put app.py` verteilen.
>
> Wurde ein Auto früher mit `ufs` bespielt, mit `ufs ls` prüfen, dass kein altes `sw_gw.py` mehr drauf ist (`ufs rm sw_gw.py`), sonst startet es als Observer.

**Framework ändern** (irgendeine `sw_*.py` oder `main.py`): In `main.py` `FW_VERSION` erhöhen, `python tools/kompakt.py` ausführen und auf ein Gerät spielen. Das Framework verteilt sich per Funk, `kal.txt` bleibt. Den Observer bespielt man per USB, er wird nicht per Funk aktualisiert. Framework-Änderungen erst auf einem Gerät ausprobieren, denn einen Fehler im Framework behebt nur USB.

## Kalibrieren

Die Kalibrier-App (`microbit/apps/kalibrieren.py`) läuft nach dem ersten Aufspielen. Alle Befehle tippt man im Dashboard, mit `@<id>` an ein Auto, sonst an alle.

1. **Richtung prüfen**, pro Auto:
   - `@3EF2 fahr 40 40 1000` muss **vorwärts** fahren, sonst `@3EF2 kal rueck`.
   - `@3EF2 fahr 40 -40 1000` muss sich **rechts herum** drehen (im Uhrzeigersinn, von oben gesehen), sonst `@3EF2 kal tausch`.
2. **Kompass:** Alle Autos auf den Boden, mit mindestens 50 cm Abstand und weg von Heizkörpern, Stahltischbeinen und Lautsprechern. Dann `kal kompass`. Alle drehen sich ca. 8 s auf der Stelle und vermessen dabei das Magnetfeld. Danach zeigen sie einen Pfeil statt `?`. Am Auto geht das auch mit **Taste A**.
3. **Kurs 0 für alle:** Alle Autos in dieselbe Richtung stellen, z. B. an einer Tischkante oder einer Fliesenfuge entlang, dann `kal null`. Jetzt zeigen alle den Pfeil nach oben. `kal null` geht mit jeder App, also auch zu Beginn jeder Stunde.
4. **Testen:** `kurs 90`, `kurs 0`, `dreh 180`. Alle sollten in dieselbe Richtung schauen. **Taste B** fährt 2 s geradeaus mit Kurs halten.
5. Optional `kal trim L R`: verschiebt den Stillstand der Servos in µs, falls ein Rad bei kleinem Tempo gar nicht oder viel schneller läuft. Meist unnötig, weil das Auto beim Fahren mit Kurs ohnehin nachregelt.

Jede Änderung wird in `kal.txt` gespeichert und als `kal …` im Dashboard angezeigt. Die Werte sind: Trim L/R, tausch, rueck, Lage (3), Mitte des Magnetfelds (2), Radius (2), Drehsinn, Nullpunkt.

**Wie genau?** In der Simulation stehen die Autos nach `dreh 90` auf ±6° genau. Auf echter Hardware hängt es vom Magnetfeld im Raum ab: In der Nähe von Stahl (Tischbeine, Heizung, Bewehrung im Boden) verbiegt sich das Erdfeld, dann stimmen die Kurse verschiedener Autos um 10–20° nicht überein. Wirklich genau (±2°, ±1 cm) wird es erst mit der Kamera an der Decke, siehe unten.

## Fahren in einer App (`swarm.car`)

| Aufruf | Bedeutung |
|---|---|
| `car.drive(l, r, ms=0)` | Räder direkt, −100…100, positiv = vorwärts. Mit `ms` nur so lange |
| `car.go(tempo, kurs=None, ms=0)` | fahren, mit `kurs` hält der Kompass die Richtung. `tempo` 0 + `kurs` = auf der Stelle dorthin drehen |
| `car.turn(grad)` / `car.turn_to(kurs)` | drehen (rechts herum positiv), stoppt automatisch am Ziel |
| `car.stop()` / `car.busy()` | anhalten / läuft noch eine Drehung oder eine Fahrt mit `ms`? |
| `car.heading()` | Kurs 0–359, `None` = nicht kalibriert |
| `car.distance()` | Ultraschall in cm, `None` = nichts gemessen oder kein Sensor |
| `car.bumped()` | `True`, wenn seit dem letzten Aufruf ein Stoß kam |
| `car.upset` | `True`, solange gekippt oder hochgehoben |

Alle Aufrufe kehren sofort zurück, das Framework regelt im Hintergrund alle 20 ms nach. Die App darf also nicht warten (`sleep`), sondern fragt in `loop` z. B. `car.busy()` ab.

**Befehle des Fahrwerks** (gehen immer, egal welche App läuft):

| Befehl | Wirkung |
|---|---|
| `stopp` / `weiter` | **Not-Aus** für alle (Display ✗, Dashboard `NOT-AUS`) / wieder freigeben |
| `kal null` | aktuelle Richtung = Kurs 0 |
| `fahr L R [ms]` | Räder direkt, Standard 1 s |
| `dreh G` / `kurs K` | drehen / auf Kurs drehen |

## Sicherheit und Redundanz

| Was passiert | Woran das Auto es merkt | Reaktion |
|---|---|---|
| gekippt, umgefallen | Schwerkraft weicht mehr als ca. 37° von der Lage im Stand ab | Räder sofort aus, Display überrascht, Dashboard `gekippt` |
| hochgehoben, fallen gelassen | Betrag der Beschleunigung weicht mehr als 0,45 g von 1 g ab | Räder aus |
| wieder hingestellt | 1,5 s lang gerade **und** ruhig (in der Hand zittert es immer etwas) | fährt weiter |
| angestoßen | Sprung von mehr als 0,7 g zwischen zwei Messungen (20 ms) | `car.bumped()` meldet es der App (z. B. Wischen dreht um) |
| jemand verdreht das Auto | Kompass | Kurs-Regelung dreht zurück |
| Drehung kommt nicht voran (festgefahren) | Kurs ändert sich 3 s lang nicht | Drehung abbrechen, Dashboard `festgefahren` |
| Not-Aus, `silence`, App-Absturz, Update läuft | Framework | Räder aus. Ohne Signal stehen die Servos sicher (kein Kriechen) |

Die Schwellen stehen oben in `microbit/sw_fahr.py` (`COS_TILT`, `SHOCK_MG`, `BUMP_MG`, `CALM_MG`, `CALM_MS`). Sie sind geschätzt und müssen an den echten Autos nachgestellt werden.

Ein Modell zu trainieren lohnt sich dafür kaum, die Regeln sind einfach und erklärbar. Gut fürs Verständnis (auch im Kurs): mit `swarm.log` Beschleunigungswerte beim Fahren, Anstoßen und Hochheben ins Dashboard schreiben (landen in `logs/*.csv`) und die Schwellen daraus ablesen.

**Bekannte Grenze:** Wer ein Auto ganz ruhig und gerade in die Luft hält, ohne zu kippen, dem läuft es nach 1,5 s wieder an. In der Hand zittert es normalerweise genug, dass das nicht passiert.

## Prüfen ohne Hardware

```bash
python sim/autos.py
```

```bash
SCHWARM_ORDNER=kompakt python sim/autos.py
```

`sim/autos.py` führt das echte Framework und die echten Apps aus und baut die Physik nach: zwei 360-Grad-Servos mit ungenauem Stillstand und unterschiedlicher Geschwindigkeit, einen Kompass mit Störfeld, einen in zufälliger Lage eingebauten micro:bit, Beschleunigung, Ultraschall und eine Arena mit Wänden. Mit `SCHWARM_ORDNER=kompakt` werden die verkleinerten Dateien geprüft.

Geprüft werden: Kalibrieren aller Autos auf einmal, `kal null`, Drehgenauigkeit, App-Wechsel per Funk, Konsens mit und ohne Fahren, Rauschen, Not-Aus, `silence`, Hochheben, Wischen und Tanz. Getestet mit 3 bis 6 Autos und bis 25 % Paketverlust.

```bash
python tools/speichertest/run.py
```

Der Speichertest prüft Arbeitsspeicher und Dateigröße mit MicroPython 1.18 und 64 KB Heap. Alle Apps passen, es bleiben ca. 28 KB frei.

## Noch auf echter Hardware zu prüfen

Die Simulation ersetzt keinen Test am Auto. Diese Punkte konnte ich nicht prüfen:

1. **Servos:** Fahren sie mit `write_analog` und 20-ms-Periode? Wo liegen Totbereich (`DEAD_US` = 30 µs) und volles Tempo (`SPAN_US` = 300 µs)?
2. **Kompass:** Liest `compass.get_x()` Werte, ohne das Kalibrier-Spiel des micro:bit („TILT TO FILL SCREEN“) zu starten? Das sollte so sein, weil das Framework nie `compass.heading()` aufruft.
3. **Störung durch die Servos beim Fahren:** Wie genau wird `dreh 90` wirklich?
4. **Schwellen:** Löst die Vibration der Servos schon `bumped()` aus? Erkennt das Auto das Hochheben zuverlässig?
5. **Ultraschall:** `machine.time_pulse_us` mit dem Spannungsteiler. Eine Messung blockiert bis zu 12 ms. Das Framework misst nur, solange eine App `distance()` abfragt.

## Kamera an der Decke (später, optional)

Alles oben funktioniert ohne Kamera. Was sich ohne Kamera stattdessen machen lässt (Sumo im Kasten, gemeinsames Schieben, Formationen nach Zeit), steht in [kursplan.md](kursplan.md#variante-ganz-ohne-kamera).


`marker/marker.pdf` enthält Marker zum Ausdrucken: Autos 1–10 (90 mm) und Eck-Marker 40–43 (150 mm). Seite 1 erklärt, wie man sie aufklebt, und rechnet aus, wie groß sie im Kamerabild sind. Empfehlung: Raspberry-Pi-Kamera Modul 3 (normales Objektiv, nicht Wide) in 2–3 m Höhe, bei 1920 Pixel Bildbreite.

```bash
python tools/marker/pruefen.py foto.jpg --arena 300x200 --bild markiert.jpg
```

Das prüft ein Foto von oben: welche Marker erkannt werden, wie viele Pixel ein Feld hat, und mit den vier Eck-Markern die Positionen in cm und den Kurs. Damit lässt sich vor dem Bau testen, ob Höhe und Druckgröße passen.

Nächster Schritt dafür: Der Pi schickt die Positionen über den Observer in den Schwarm. Jedes Auto bekommt nur seine eigene Position (und eventuell die der Nachbarn), damit die Entscheidungen weiter auf den Autos fallen.
