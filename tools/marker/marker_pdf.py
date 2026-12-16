#!/usr/bin/env python3
"""
Erzeugt marker/marker.pdf: ArUco-Marker (Wörterbuch DICT_4X4_50) zum
Ausdrucken und Aufkleben, für die Kamera an der Decke (Raspberry Pi).

    pip install opencv-python reportlab
    python tools/marker/marker_pdf.py

Seite 1: Anleitung und Maßstab-Kontrolle
danach: Auto-Marker 1-10 (90 mm, zwei pro Seite) und Eck-Marker 40-43
(150 mm, einer pro Seite) für die Ecken der Arena.
Wichtig beim Drucken: "Tatsächliche Größe" / 100 %, NICHT "An Seite anpassen".
"""
import os
import sys

try:
    import cv2
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
except ImportError:
    sys.exit("Bitte zuerst installieren:  pip install opencv-python reportlab")

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "marker", "marker.pdf")

DICT = cv2.aruco.DICT_4X4_50
CARS = range(1, 11)  # Auto N trägt Marker N
CAR_MM = 90  # Kantenlänge des schwarzen Quadrats
CORNERS = (40, 41, 42, 43)  # Ecken der Arena: links oben, rechts oben, rechts unten, links unten
CORNER_MM = 150
QUIET = 1 / 6  # weißer Rand rund um den Marker, relativ zur Kantenlänge (1 Feld)
GRAY = 0.55


def bits(i):
    """6 x 6 Felder (mit schwarzem Rand), 1 = schwarz"""
    img = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(DICT), i, 6)
    return [[1 if img[r][c] < 128 else 0 for c in range(6)] for r in range(6)]


def marker(c, i, x, y, size):
    """Marker i mit Kantenlänge size (pt), linke untere Ecke (x, y)"""
    m = size / 6
    # erst alles schwarz, dann die weißen Felder (zusammenhängend pro Zeile),
    # damit zwischen schwarzen Feldern keine hellen Haarlinien entstehen
    c.setFillColorRGB(0, 0, 0)
    c.rect(x, y, size, size, stroke=0, fill=1)
    c.setFillColorRGB(1, 1, 1)
    for r, row in enumerate(bits(i)):
        col = 0
        while col < 6:
            if row[col]:
                col += 1
                continue
            end = col
            while end < 6 and not row[end]:
                end += 1
            c.rect(x + col * m, y + (5 - r) * m, (end - col) * m, m, stroke=0, fill=1)
            col = end


def card(c, i, cx, top, size, title, arrow="VORNE"):
    """Karte: oben Beschriftung mit Pfeil (vorne), weißer Rand, Marker, weißer Rand.
    Gestrichelt = Schnittlinie. Gibt die Unterkante zurück."""
    q = size * QUIET
    label = 14 * mm
    w = size + 2 * q
    h = label + size + 2 * q
    x0 = cx - w / 2
    y0 = top - h
    c.setDash(3, 3)
    c.setStrokeColorRGB(GRAY, GRAY, GRAY)
    c.setLineWidth(0.5)
    c.rect(x0, y0, w, h, stroke=1, fill=0)
    c.setDash()
    marker(c, i, x0 + q, y0 + q, size)
    # Pfeil + Text im Beschriftungsstreifen, mit Abstand zum Marker
    c.setFillColorRGB(0, 0, 0)
    ay = top - label / 2
    p = c.beginPath()
    p.moveTo(cx, ay + 4 * mm)
    p.lineTo(cx - 3.5 * mm, ay - 2 * mm)
    p.lineTo(cx + 3.5 * mm, ay - 2 * mm)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(cx - 6 * mm, ay - 1.5 * mm, arrow)
    c.setFont("Helvetica", 10)
    c.drawString(cx + 6 * mm, ay - 1.5 * mm, "%s  (ArUco 4x4 #%d, %d mm)" % (title, i, round(size / mm)))
    return y0


def info(c):
    W, H = A4
    y = H - 25 * mm
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, y, "OpenMicroSwarm: Marker für die Kamera an der Decke")
    lines = [
        "",
        "Drucken: 100 % / \"Tatsächliche Größe\", NICHT \"An Seite anpassen\". Unten den Maßstab nachmessen.",
        "Matt drucken (Laser oder Tintenstrahl auf Normalpapier). Glänzende Folie spiegelt die Deckenlampen.",
        "",
        "Aufkleben:",
        "- Auto N bekommt Marker N. Pfeil VORNE zeigt in Fahrtrichtung.",
        "- Mitte des Markers über die Mitte zwischen den Rädern (Drehpunkt), flach und waagerecht.",
        "- Den weißen Rand rund um das schwarze Quadrat nicht abschneiden oder bekleben.",
        "- Der Streifen mit VORNE darf dranbleiben oder weg, nach dem Aufkleben braucht man ihn nicht mehr.",
        "- Eck-Marker 40-43 in die Ecken der Arena (40 links oben, dann im Uhrzeigersinn), Pfeil OBEN zeigt",
        "  zur Seite mit 40 und 41. Abstand der Marker-Mitten messen (für pruefen.py --arena).",
        "  Damit rechnet der Raspberry Pi Pixel in Zentimeter auf dem Boden um.",
        "",
        "Wie groß muss ein Marker sein? Die Kamera braucht pro Feld (1/6 der Kantenlänge) mind. 5 Pixel,",
        "besser 8. Pixel pro Feld bei 1920 Pixel Bildbreite:",
    ]
    c.setFont("Helvetica", 10)
    for l in lines:
        y -= 5.2 * mm
        c.drawString(20 * mm, y, l)
    # Tabelle
    import math
    rows = [("Kamera Modul 3 (66 Grad)", 66), ("Kamera Modul 3 Wide (102 Grad)", 102), ("Kamera v2 (62 Grad)", 62)]
    y -= 8 * mm
    c.setFont("Helvetica-Bold", 9)
    cols = [20, 78, 103, 128, 153]
    for x, t in zip(cols, ["Kamera / Höhe", "2,0 m", "2,5 m", "3,0 m", "Bildbreite am Boden (2,5 m)"]):
        c.drawString(x * mm, y, t)
    c.setFont("Helvetica", 9)
    for name, fov in rows:
        y -= 5 * mm
        c.drawString(cols[0] * mm, y, name)
        for x, h in zip(cols[1:4], (2.0, 2.5, 3.0)):
            mmpx = 2 * h * 1000 * math.tan(math.radians(fov / 2)) / 1920
            px = CAR_MM / 6 / mmpx
            c.setFillColorRGB(0, 0.5, 0) if px >= 8 else (c.setFillColorRGB(0.7, 0.45, 0) if px >= 5 else c.setFillColorRGB(0.8, 0, 0))
            c.drawString(x * mm, y, "%.1f px" % px)
            c.setFillColorRGB(0, 0, 0)
        c.drawString(cols[4] * mm, y, "%.1f m" % (2 * 2.5 * math.tan(math.radians(fov / 2))))
    y -= 6 * mm
    c.drawString(20 * mm, y, "für die %d-mm-Marker der Autos. Grün = sicher, orange = geht meist, rot = zu klein." % CAR_MM)
    y -= 5 * mm
    c.drawString(20 * mm, y, "Empfehlung: normales Modul 3 (nicht Wide) in 2-3 m Höhe. Bei Wide höchstens 2 m.")
    y -= 5 * mm
    c.drawString(20 * mm, y, "Prüfen mit einem Foto von oben:  python tools/marker/pruefen.py foto.jpg")
    # Maßstab
    y -= 18 * mm
    c.setLineWidth(1)
    c.line(20 * mm, y, 120 * mm, y)
    for k in range(11):
        t = 3 * mm if k % 5 == 0 else 1.5 * mm
        c.line((20 + 10 * k) * mm, y, (20 + 10 * k) * mm, y + t)
    c.drawString(20 * mm, y - 5 * mm, "0")
    c.drawString(117 * mm, y - 5 * mm, "10 cm")
    c.drawString(20 * mm, y - 11 * mm, "Diese Linie muss genau 10 cm lang sein, sonst stimmt die Druckgröße nicht.")
    c.showPage()


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    c = canvas.Canvas(OUT, pagesize=A4)
    c.setTitle("OpenMicroSwarm Marker")
    W, H = A4
    info(c)
    cars = list(CARS)
    for k in range(0, len(cars), 2):
        top = H - 12 * mm
        for i in cars[k:k + 2]:
            top = card(c, i, W / 2, top, CAR_MM * mm, "Auto %d" % i) - 8 * mm
        c.showPage()
    names = ("Ecke links oben", "Ecke rechts oben", "Ecke rechts unten", "Ecke links unten")
    for i, n in zip(CORNERS, names):
        card(c, i, W / 2, H - 20 * mm, CORNER_MM * mm, n, "OBEN")
        c.showPage()
    c.save()
    print("geschrieben:", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
