# Kursplan: Schwarmprogrammierung mit den Autos

Ein Vorschlag als Grundlage zum Anpassen. Idee: Erst den Schwarm **erleben** und **stören**, dann verstehen, dann selbst Regeln schreiben. Die Teilnehmenden programmieren nur die **App**. Das Framework mit Funk, Verteilen per Funk und Sicherheit fasst man nicht an, so kann nichts Wichtiges kaputtgehen.

## Vorbereitung (Team, vor dem Kurs)

- [ ] Autos aufbauen, micro:bit einbauen (Einbaulage egal), Servos an P1/P2, Ultraschall an P8/P16 (siehe [autos.md](autos.md))
- [ ] Observer und alle Autos per USB bespielen (Plan in [autos.md](autos.md#aufspielen-der-plan))
- [ ] Jedes Auto kalibrieren: Richtung prüfen, `kal kompass`
- [ ] Einen **Verteiler-micro:bit** (ohne Auto) bereitlegen, damit man neue Apps nur per Editor auf ihn spielt
- [ ] Fahrfläche: glatter Boden, ca. 3 × 2 m, Rand aus Brettern oder Kisten (für Wischen)
- [ ] Optional: Marker aus `marker/marker.pdf` aufkleben (für später)
- [ ] Am Kurstag: alle Autos gleich ausrichten, `kal null`, `kurs 0` zum Testen

Ein Not-Aus geht immer: `stopp` im Dashboard (danach `weiter`), oder das Auto einfach hochheben.

## Einheit 1: Was ist ein Schwarm? (Tanz)

**App:** `tanz` · **Zeigt:** Synchronisation ohne Chef

1. Autos stehen durcheinander, jedes wackelt in seinem eigenen Takt.
2. Nach 20–30 s wackeln alle gleichzeitig. Frage: Wer gibt den Takt vor? (Niemand.)
3. Stören: **Taste A** an einem Auto bringt es aus dem Takt. Es findet zurück.
4. `resync`, `period 1200`: Die neue Einstellung erreicht per Gossip auch Autos, die den Befehl verpasst haben.
5. Ein Auto abschalten (`silence <id> 10`): Der Rest macht einfach weiter.

**Gespräch:** Glühwürmchen, Applaus im Theater, Herzzellen. Regel für jedes Auto: „Wenn ich ein F höre, stelle ich meine Uhr ein bisschen vor.“

## Einheit 2: Einigung ohne Chef (Konsens)

**App:** `konsens` · **Zeigt:** Lokale Regeln führen zu globaler Ordnung (Vicsek-Modell)

1. Autos zeigen in verschiedene Richtungen. Nach ein paar Sekunden zeigen alle gleich (Pfeil im Display).
2. **Taste A** dreht ein Auto weg: Die anderen ziehen es zurück, aber sie bewegen sich auch ein Stück zu ihm hin. Es ist ein Kompromiss, kein Befehl.
3. `tempo 40` oder **Taste B**: Alle fahren parallel los, wie ein Fischschwarm.
4. **Experiment Rauschen:** `rauschen 30`, `rauschen 90`, `rauschen 180`, `rauschen 360`. Ab welchem Rauschen zerfällt der Schwarm? Das ist ein Phasenübergang, wie beim Schmelzen.
5. Den Anführer ausfallen lassen (`silence 10` an seine ID, ID per Logo-Tippen ablesen): Beim Konsens ändert sich nichts, er braucht gar keinen Anführer.

**Gespräch:** Vogelschwärme, Fischschwärme. Was weiß ein einzelnes Auto? Nur die Richtungen seiner Nachbarn.

## Einheit 3: Sensoren und Sicherheit

**App:** `kalibrieren` (oder jede andere) · **Zeigt:** Wie ein Roboter seine Lage erkennt

1. Auto hochheben → Räder aus. Hinstellen → nach 1,5 s geht es weiter. Wie merkt es das?
2. Kurz eine Mess-App schreiben: `swarm.log(accelerometer.get_values())` alle 200 ms. Werte beim Stehen, Fahren, Anstoßen und Hochheben im Dashboard (und in `logs/*.csv`) vergleichen.
3. Gemeinsam Schwellen festlegen und mit denen in `sw_fahr.py` vergleichen.
4. Kompass: Warum muss man kalibrieren? (Magnete in den Servos, Stahl im Raum.) Ein Auto neben ein Stuhlbein stellen und `kurs 0` vergleichen.

## Einheit 4: Den Raum abfahren (Wischen)

**App:** `wischen` · **Zeigt:** Arbeitsteilung durch eine einfache Regel

1. Ein Auto allein: fährt, dreht an Wänden um. Wie lange braucht es für die ganze Fläche?
2. Drei Autos: Jedes wählt nach einem Hindernis die Richtung, in die gerade die wenigsten Nachbarn fahren. Wird es schneller als dreimal ein Auto allein?
3. Variante zum Selberbauen: die Regel „Nachbarn meiden“ abschalten (in `_choose` die Nachbarn weglassen) und vergleichen.
4. Mit Ultraschall und ohne (Sensor abstecken): Wie ändert sich das Verhalten?

Abdeckung sichtbar machen ohne Kamera: ein Foto mit Langzeitbelichtung von oben (Handy, Nachtmodus, ein LED-Licht oder der micro:bit-Bildschirm oben aufs Auto), oder Mehl/Konfetti auf dem Boden, das die Autos mit einem Stück Stoff wegwischen. Mit Kamera wird später eine Live-Karte daraus.

## Einheit 5: Eigene Schwarm-Regeln

Die Teilnehmenden ändern eine App oder schreiben eine neue (Vorlage: README, Abschnitt „Eine eigene App schreiben“, Fahren mit `swarm.car`). Ideen:

- **Folge dem Anführer:** Der Anführer fährt Zickzack, die anderen übernehmen seinen Kurs mit Verzögerung.
- **Welle:** Jedes Auto dreht sich um 90°, sobald sein Nachbar es getan hat.
- **Versammeln:** Zum Nachbarn mit dem stärksten Funksignal fahren (RSSI, ungenau, aber lustig).
- **Mehrheitsentscheid:** Jedes Auto stimmt für links oder rechts, alle fahren in die Mehrheitsrichtung.

Verteilen: `python tools/kompakt.py <app>` auf dem Kurs-PC, dann `app.py` auf den Verteiler-micro:bit. Stürzt eine App ab, bleiben die Autos stehen, zeigen ein trauriges Gesicht, und das Dashboard nennt den Fehler. Nach der Korrektur einfach neu verteilen.

## Variante: ganz ohne Kamera

Der ganze Kurs (Einheiten 1–5) braucht keine Kamera. Jedes Auto kennt nur seinen Kompass-Kurs, seine Lage (Beschleunigungssensor), den Abstand nach vorne (Ultraschall) und den Funk der Nachbarn. Das ist sogar didaktisch ehrlicher: Echte Schwärme haben auch keine Übersicht von oben.

Was die Kamera später zusätzlich könnte und wie man es ohne sie löst:

| Mit Kamera | Ohne Kamera |
|---|---|
| Position jedes Autos auf ±1 cm | Gibt es nicht. Autos arbeiten nur mit Kurs, Zeit („3 s geradeaus“) und Anstoßen. Für Aufgaben reicht das, wenn sie nicht von genauen Orten abhängen. |
| Genaue Drehwinkel (±2°) | Kompass (±5–10°, je nach Raum). Vor dem Kurs `kal null` an einer Stelle ohne Stahl in der Nähe; alle Autos gleich ausrichten. |
| Abdeckungskarte beim Wischen | Langzeitbelichtung oder Mehl/Konfetti (siehe Einheit 4) |
| Sumo-Schiedsrichter | **Sumo im Kasten:** niedrige Bande, Ultraschall findet den Gegner (näher als 30 cm → Vollgas), Kompass hält die Richtung. Verloren hat, wer 3 s lang festhängt oder hochgehoben/gekippt wird (`car.upset`); den Punkt zählt ein Mensch oder das Auto meldet `swarm.log("raus")`. Ein Ring mit Linie braucht einen Liniensensor (z. B. TCRT5000 an P0), das wäre eine kleine Erweiterung. |
| Kollektiver Transport (Kiste zum Ziel) | **Gemeinsam schieben:** Alle einigen sich per Konsens auf einen Kurs und fahren los. Wer per Ultraschall die Kiste vor sich hat (< 10 cm), drückt weiter; die anderen suchen sie. Das Ziel ist eine Wand in Richtung des Kurses. Ungenau, aber das Prinzip ist das gleiche. |
| Formationen (Kreis, Linie) | **Zeit-Formation:** Alle starten nebeneinander, jedes Auto fährt nach seiner Rangnummer unterschiedlich lange oder in einem anderen Kurs (z. B. Fächer: Kurs = 0 + 30° × Rang). Die Rangnummer ergibt sich aus der Reihenfolge der IDs der Nachbarn. Grobe Nähe zueinander zeigt das Funksignal (RSSI, nur ±1 m). |

Was es ohne Kamera nicht gibt: genaue Ziele anfahren, sich nach dem Wegschubsen am selben Ort wiederfinden, Autos voneinander unterscheiden, die man gerade sieht. Darauf ist kein Teil des Kurses angewiesen.

Die Marker aus `marker/marker.pdf` braucht man ohne Kamera nicht. Die Pfeile darauf („VORNE ▲“) helfen aber beim gleichen Ausrichten vor `kal null`.

## Später: Blockly

Die Blöcke sollten genau auf die App-Schnittstelle passen, dann bleibt die Sicherheit beim Framework:

| Block | Python |
|---|---|
| fahre mit Tempo … Richtung halten | `car.go(t, car.heading())` |
| drehe um … Grad | `car.turn(g)` |
| drehe auf Kurs … | `car.turn_to(k)` |
| wenn angestoßen | `if car.bumped():` |
| Abstand vorne (cm) | `car.distance()` |
| sende … an alle | `swarm.send(...)` |
| wenn Nachricht empfangen | `on_message` |
| Kurse/Status der Nachbarn | `status` / `on_status` |
| bin ich Anführer? | `swarm.is_leader()` |

Der Blockly-Editor erzeugt daraus `app.py`, `tools/kompakt.py` verkleinert sie (Größe wird geprüft) und der Verteiler bringt sie in den Schwarm. Weil die App nur ca. 2 KB groß sein darf (verkleinert), sollte der Editor die Größe anzeigen.

## Später: mit Kamera

- **Sumo** braucht, dass ein Auto den Gegner findet (Ultraschall oder Kamera) und merkt, wann es aus dem Ring ist (Kamera als Schiedsrichter oder ein Liniensensor). Eine sichere Variante ohne Kamera ist **Team-Sumo mit Kiste**: Zwei Teams schieben eine leichte Kiste und versuchen, sie aus dem Ring zu drücken. Das zeigt kollektiven Transport.
- **Kamera an der Decke** (Raspberry Pi): Marker liegen in `marker/marker.pdf`, das Prüfskript in `tools/marker/pruefen.py`. Damit werden Formationen (Kreis, Linie, Buchstaben), eine Abdeckungskarte und ein Sumo-Schiedsrichter möglich. Grundsatz: Die Kamera ersetzt nur die Sinne, entscheiden sollen weiter die Autos.
