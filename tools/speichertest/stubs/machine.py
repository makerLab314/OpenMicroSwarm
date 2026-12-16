# Ersatz für das micro:bit-Modul "machine" (nur für tools/speichertest)
def unique_id(): return b"\x12\x34\x56\x78\x9a\xbc\xde\xf0"
def reset(): raise SystemExit
def time_pulse_us(pin, level, timeout=1000000): return 1160  # 20 cm
