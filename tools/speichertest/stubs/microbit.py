# Ersatz für das micro:bit-Modul "microbit" (nur für tools/speichertest)
class Image:
    def __init__(self, s="", *a):
        self.s = s
for _n in ("ASLEEP", "TARGET", "MUSIC_QUAVER", "NO", "YES", "SAD", "HAPPY"):
    setattr(Image, _n, Image(_n))
class _D:
    def show(self, x): pass
    def scroll(self, *a, **k): pass
    def set_pixel(self, *a): pass
display = _D()
class _P:
    def write_digital(self, v): pass
    def is_touched(self): return False
pin0 = _P(); pin1 = _P(); pin2 = _P(); pin_logo = _P()
class _B:
    def was_pressed(self): return False
    def is_pressed(self): return False
button_a = _B(); button_b = _B()
class _U:
    data = b""
    def init(self, **k): pass
    def any(self): return len(self.data)
    def read(self):
        d = self.data; self.data = b""; return d
uart = _U()
