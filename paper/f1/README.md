# F1 TSMOM · simulación (solo observación) · T-34

Regla congelada de `memory/datos/f1-tsmom-ficha-paper.md` (= `run_round8.f1(D, a=0.5)`, 1bea298; sombra `f1_shadow.py`, fac89cd). No pasa §5.1 (DSR 0,23): es registro, no validación.

- Velas 4h UTC cerradas, 6 pares. score = media de sign(r_6, r_18, r_42, r_84); want ±1 con |score| ≥ 0,5. w = min(2, 0,02/σ30d), fijo durante el trade, sobre capital/6. Salida si cambia want o a las 84 velas; tras salir, 1 vela plana.
- Órdenes simuladas (sin claves): post-only al mejor precio propio, 5 min; llena solo lo que operó **estrictamente a través** del límite en aggTrades de mainnet (conservador, sin cola); el resto taker caminando depth 100. Maker 0,02 %, taker 0,05 %. Funding real. Capital de referencia 10.000 USDT, sin componer.
- Riesgo (solo sim): alerta si un día pierde ≤ −5 %; kill-switch si equity ≤ −40 % del capital (maxDD IS −29,6 %) o `touch var/KILL`: cierra todo taker y queda apagada.
- Arranque: `--init <json de f1_shadow --day>` adopta `open_positions_now` (lado, w, velas en posición) y las abre fuera de horario.

Salida: `var/f1.log` (SEÑAL, ORDEN, FILL, FUNDING, DIA, HUECO), `var/events.jsonl`, `var/state.json`, `var/daily/AAAA-MM-DD.json` (objetivo vs ejecutado, ops, PnL, comisiones, funding por par, llenado maker real vs 91 %, costo/lado real vs 0,0375 %, retorno de la sombra y desvío).

```
python3 -m unittest test_f1_paper
F1_NET=1 F1_SHADOW_JSON=/tmp/shadow.json python3 -m unittest test_f1_paper   # equivalencia de señal contra la sombra
cp com.opentrading.f1paper.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.opentrading.f1paper.plist
tail -f var/f1.log
```
