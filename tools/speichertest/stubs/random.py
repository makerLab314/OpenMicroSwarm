# Ersatz für das micro:bit-Modul "random" (nur für tools/speichertest)
from urandom import getrandbits, seed
def randrange(a, b=None):
    if b is None:
        a, b = 0, a
    return a + getrandbits(16) % (b - a)
def randint(a, b):
    return randrange(a, b + 1)
def choice(s):
    return s[randrange(len(s))]
def random():
    return getrandbits(24) / 16777216
