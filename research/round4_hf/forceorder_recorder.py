"""Grabador forward de liquidaciones USDT-M (stream público !forceOrder@arr). @quant, familia 3 de T-46.

Solo lectura de datos públicos: sin claves, sin órdenes, independiente del websocket de @ejecucion.
Escribe una línea JSON por evento en ~/.cache/opentrading_round4/forceorder/YYYY-MM-DD.jsonl (fecha UTC del evento)
y un latido cada 60 s en heartbeat.json. Reconecta con espera exponencial; Binance corta la conexión cada 24 h.

    nohup ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/forceorder_recorder.py \
        > ~/.cache/opentrading_round4/forceorder/recorder.log 2>&1 &

Nota: el stream manda como mucho 1 liquidación por símbolo cada 1000 ms (la última de esa ventana), así que es
una muestra y no el total; se guarda igual todo lo que llega, de todos los símbolos.
"""
import datetime as dt
import json
import os
import time

import websocket

URL = "wss://fstream.binance.com/market/ws/!forceOrder@arr"  # la ruta vieja /ws/ ya no entrega mensajes (probado 2026-11-30)
DIR = os.path.expanduser("~/.cache/opentrading_round4/forceorder")
STATE = {"events": 0, "last_event": None, "connects": 0, "started": dt.datetime.now(dt.timezone.utc).isoformat()}
_last_beat = [0.0]


def beat(force=False):
    now = time.time()
    if force or now - _last_beat[0] >= 60:
        _last_beat[0] = now
        STATE["beat"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        tmp = os.path.join(DIR, "heartbeat.json.tmp")
        with open(tmp, "w") as f:
            json.dump(STATE, f)
        os.replace(tmp, os.path.join(DIR, "heartbeat.json"))


def on_message(_ws, msg):
    d = json.loads(msg)
    o = d.get("o", {})
    t = o.get("T") or d.get("E") or int(time.time() * 1000)
    day = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    d["_recv_ms"] = int(time.time() * 1000)
    with open(os.path.join(DIR, f"{day}.jsonl"), "a") as f:
        f.write(json.dumps(d, separators=(",", ":")) + "\n")
    STATE["events"] += 1
    STATE["last_event"] = t
    beat()


def main():
    os.makedirs(DIR, exist_ok=True)
    wait = 1
    while True:
        STATE["connects"] += 1
        beat(force=True)
        t0 = time.time()
        ws = websocket.WebSocketApp(URL, on_message=on_message,
                                    on_error=lambda _w, e: print(dt.datetime.utcnow().isoformat(), "error", e, flush=True))
        ws.run_forever(ping_interval=180, ping_timeout=30)
        wait = 1 if time.time() - t0 > 300 else min(wait * 2, 300)
        print(dt.datetime.utcnow().isoformat(), f"desconectado, reintento en {wait}s", flush=True)
        time.sleep(wait)


if __name__ == "__main__":
    main()
