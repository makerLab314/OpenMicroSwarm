# MicroPython 1.18 (dieselbe Version wie auf dem micro:bit V2) als
# 32-Bit-Programm, damit Objekte im Speicher so groß sind wie auf dem
# micro:bit. Wird von tools/speichertest/run.py automatisch gebaut.
FROM debian:bookworm-slim
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends git ca-certificates build-essential gcc-multilib python3 pkg-config >/dev/null \
 && rm -rf /var/lib/apt/lists/*
RUN git clone -q --depth 1 --branch v1.18 https://github.com/micropython/micropython.git /mp
RUN make -s -C /mp/mpy-cross -j4 >/dev/null 2>&1 \
 && make -C /mp/ports/unix -j4 MICROPY_FORCE_32BIT=1 MICROPY_PY_FFI=0 MICROPY_PY_BTREE=0 \
    MICROPY_PY_USSL=0 MICROPY_PY_THREAD=0 MICROPY_PY_SOCKET=0 MICROPY_PY_AXTLS=0 > /build.log 2>&1 \
 || (tail -30 /build.log; false)
RUN cp /mp/ports/unix/micropython /usr/local/bin/micropython \
 && micropython -c "print('ok')"
