# Lokale Claude-Code-Session: micro:bits bespielen und einrichten

## 1. Vorbereiten (Terminal auf dem Mac)

```bash
cd ~/OpenMicroSwarm
```
```bash
git checkout main
```
```bash
git pull
```
```bash
claude
```

## 2. Diesen Text als erste Nachricht in die Session kopieren

---

Du hilfst mir, die micro:bits für unser Schwarm-Projekt OpenMicroSwarm in Betrieb zu nehmen. Antworte auf Deutsch.

**Lies zuerst:** `README.md`, `docs/autos.md` (vor allem „Aufspielen: der Plan“, „Kalibrieren“ und „Noch auf echter Hardware zu prüfen“) und `docs/kursplan.md`. Den Code in `microbit/` änderst du nur, wenn ich es sage. Nach jeder Code-Änderung: `python tools/kompakt.py`, `python sim/simulate.py` und `python sim/autos.py` müssen BESTANDEN melden.

**Hardware:** micro:bit V2. Autos: zwei 360°-Servos an P1/P2 (eigene 4,8–6 V Versorgung, GND gemeinsam), optional HC-SR04 (Trig P8, Echo P16 über 1k/2k-Spannungsteiler). Ein zusätzlicher micro:bit hängt als Observer per USB am Mac.

**Schritt 1: Bespielen.** Ein micro:bit erscheint am Mac als Laufwerk `/Volumes/MICROBIT`.
- Auto- bzw. Schwarm-Geräte: `cp hex/schwarm.hex /Volumes/MICROBIT/`
- Observer: `cp hex/observer.hex /Volumes/MICROBIT/`
- Warte, bis das Laufwerk wieder auftaucht (ca. 10 s). Danach frag mich, ob das Display normal aussieht. Ein trauriges Gesicht mit Lauftext bedeutet einen Python-Fehler: Lies ihn über die serielle Schnittstelle aus (`/dev/tty.usbmodem*`, 115200 Baud, z. B. mit `python -m serial.tools.miniterm`).
- Ich stecke die Geräte nacheinander an. Frag jeweils, ob es ein Auto oder der Observer ist.
- Wichtig: Eine `.hex` löscht auch die Kalibrierung `kal.txt`. Bereits kalibrierte Autos bekommen Updates nur per Funk oder mit `ufs put` (siehe docs/autos.md).
- Falls das Kopieren nicht geht: Mit Chrome auf python.microbit.org öffnen, die .hex über „Open…“ laden und über „Send to micro:bit“ (WebUSB) aufspielen. Das Gerät im Chrome-Dialog muss ich selbst auswählen.

**Schritt 2: Dashboard.**
- `pip install pyserial microfs python-minifier`
- `python pc/observer.py`, bei Bedarf mit `--port /dev/tty.usbmodemXXXX`. Es muss im Terminal laufen, nicht im Hintergrund, und nichts anderes darf den Port belegen (Editor-Tab in Chrome schließen).
- Prüfen: In der Tabelle tauchen die Autos auf, mit FW 4 und App 1 (App `kalibrieren`).

**Schritt 3: Jedes Auto kalibrieren** (gemeinsam mit mir, ich bediene die Autos):
1. `@ID fahr 50 50 1000`: Beide Räder müssen vorwärts drehen. Bei Bedarf `@ID kal rueck` (rückwärts), `@ID kal tausch` (links/rechts vertauscht) oder `@ID kal trim L R` (Drift im Stand).
2. Taste A am Auto: Es dreht 8 s für den Kompass. Ergebnis ist ein Pfeil, „?“ bedeutet wiederholen.
3. Taste B: 2 s geradeaus fahren und dabei den Kurs halten.
4. Am Ende alle gleich ausrichten, dann `kal null` und zum Test `kurs 0`, `dreh 90`.
- Not-Aus ist jederzeit `stopp`, danach `weiter`.
- Notiere die Ergebnisse (ID, Trim, Probleme) in `docs/kalibrierung.md`.

**Schritt 4: Was auf echter Hardware zu prüfen ist** (Liste in docs/autos.md): Servo-Mitte und Stillstand, Kompass im Raum, Schwellen für Kippen, Hochheben und Anstoßen (mit `swarm.log` Beschleunigungswerte loggen, siehe Kursplan Einheit 3), Ultraschall-Abstand. Schreib Befunde auf. Schwellen änderst du nur nach Rücksprache in `microbit/sw_fahr.py`. Danach `kompakt` und Simulationen laufen lassen, `FW_VERSION` in `microbit/main.py` erhöhen und per Funk verteilen.

**Schritt 5: Andere App verteilen** (z. B. konsens): `python tools/kompakt.py konsens`, dann `kompakt/app.py` mit `ufs put app.py` auf **ein** Gerät spielen. Der Schwarm verteilt sie dann selbst. Nicht `gluehwuermchen` auf die Autos spielen, weil die Ampel auf P1/P2 liegt.

**Wenn neue .hex-Dateien nötig sind** (nach Framework-Änderungen): MicroPython 2.1.2 von den GitHub-Releases von micropython-microbit-v2 laden. Mit dem npm-Paket `@microbit/microbit-fs` (`MicropythonFsHex`) die Dateien aus `microbit/kompakt/` bzw. `microbit/kompakt/observer/` hineinschreiben und nach `hex/` speichern.

**Git:** Arbeite auf einem eigenen Branch, committe mit klaren deutschen Nachrichten und frag vor jedem Push.

---
