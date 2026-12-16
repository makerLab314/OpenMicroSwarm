#!/usr/bin/env python3
"""
Prüft ein Foto von oben (z. B. von der Raspberry-Pi-Kamera an der Decke):
Welche Marker werden erkannt, wie groß sind sie im Bild, wohin zeigen sie?
Liegen die vier Eck-Marker 40-43 im Bild, rechnet es die Autos in
Zentimeter auf dem Boden um.

    pip install opencv-python
    rpicam-still -o foto.jpg --width 1920 --height 1080     # auf dem Pi
    python tools/marker/pruefen.py foto.jpg
    python tools/marker/pruefen.py foto.jpg --arena 300x200 --bild markiert.jpg

--arena: Abstand der Mittelpunkte der Eck-Marker in cm (Breite x Höhe).
Kurs: 0 = Richtung der Ecken 40/41 ("oben"), rechts herum steigend.
"""
import argparse
import math
import sys

try:
    import cv2
    import numpy as np
except ImportError:
    sys.exit("Bitte zuerst installieren:  pip install opencv-python")

CORNERS = (40, 41, 42, 43)
MIN_PX = 5  # Pixel pro Feld: darunter wird es unzuverlässig
GOOD_PX = 8


def detect(img):
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),
                                  cv2.aruco.DetectorParameters())
    corners, ids, _ = det.detectMarkers(img)
    found = {}
    for c, i in zip(corners, [] if ids is None else ids.flatten()):
        found[int(i)] = c.reshape(4, 2)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("foto")
    ap.add_argument("--arena", default="300x200", help="Breite x Höhe in cm (Mitte zu Mitte der Eck-Marker)")
    ap.add_argument("--bild", help="Foto mit eingezeichneten Markern speichern")
    a = ap.parse_args()
    img = cv2.imread(a.foto)
    if img is None:
        sys.exit("Kann %s nicht lesen" % a.foto)
    h, w = img.shape[:2]
    found = detect(img)
    print("Bild %d x %d, %d Marker erkannt" % (w, h, len(found)))
    H = None
    if all(i in found for i in CORNERS):
        aw, ah = (float(x) for x in a.arena.lower().split("x"))
        src = np.float32([found[i].mean(axis=0) for i in CORNERS])
        dst = np.float32([[0, ah], [aw, ah], [aw, 0], [0, 0]])
        H = cv2.getPerspectiveTransform(src, dst)
        print("Eck-Marker gefunden: Positionen in cm (Arena %g x %g)" % (aw, ah))
    worst = None
    for i in sorted(found):
        c = found[i]
        side = np.mean([np.linalg.norm(c[k] - c[(k + 1) % 4]) for k in range(4)])
        px = side / 6
        worst = px if worst is None else min(worst, px)
        center = c.mean(axis=0)
        front = (c[0] + c[1]) / 2
        d = front - center
        kurs = math.degrees(math.atan2(d[0], -d[1])) % 360
        line = "  Marker %2d: Mitte (%4d, %4d) px, %4.1f px pro Feld%s, Kurs im Bild %3d" % (
            i, center[0], center[1], px, "" if px >= GOOD_PX else (" (knapp)" if px >= MIN_PX else " (ZU KLEIN)"), kurs)
        if H is not None and i not in CORNERS:
            p = cv2.perspectiveTransform(np.float32([[center, front]]), H)[0]
            dd = p[1] - p[0]
            line += "  ->  x=%5.1f cm  y=%5.1f cm  Kurs %3d" % (p[0][0], p[0][1],
                                                              math.degrees(math.atan2(dd[0], dd[1])) % 360)
        print(line)
        if a.bild:
            cv2.polylines(img, [c.astype(int)], True, (0, 255, 0), 3)
            cv2.arrowedLine(img, tuple(center.astype(int)), tuple((center + 2 * d).astype(int)), (0, 0, 255), 3)
            cv2.putText(img, str(i), tuple(center.astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 0, 0), 3)
    if a.bild:
        cv2.imwrite(a.bild, img)
        print("gespeichert:", a.bild)
    if not found:
        print("Nichts erkannt. Licht, Schärfe und Höhe prüfen, Marker matt drucken.")
    elif worst < MIN_PX:
        print("Mindestens ein Marker ist zu klein im Bild: tiefer hängen, größer drucken oder höher auflösen.")
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
