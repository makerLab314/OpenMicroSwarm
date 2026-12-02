# Ersatz für das micro:bit-Modul "radio" (nur für tools/speichertest)
_buf = None
inbox = []
sent = [0]
def config(**k):
    global _buf
    # wie die Firmware: Puffer für queue x (length + Kopf)
    _buf = bytearray(k.get("queue", 3) * (k.get("length", 32) + 8))
def on(): pass
def send_bytes(b): sent[0] += 1
def receive_full():
    return inbox.pop(0) if inbox else None
