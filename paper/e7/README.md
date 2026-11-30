# 7E V1 · paper (T-48)

Cartera F1+E2+E3+D2+M7 con pesos iguales, congelado `e430825` (`research/round4_hf/FROZEN_7E_V1_forward.json`).
Sin reglas propias: `frozen.py` verifica el sha256 de cada archivo congelado y `signals.py` corre las funciones congeladas
a través de la capa de datos de la sombra (`r7e_forward.py` de @quant) con corte en cada barra 15m cerrada.

- **Objetivo en cada corte**: trades con `t_in <= corte < t_out` (señal con barra cerrada, entrada en el open siguiente).
  E2/E3 usan `forward/calendar_forward.csv`; D2 el DVOL 1h de Deribit; M7 el OI 5m de fapi → 15m; F1 `f1_shadow.trades`.
- **Tamaño**: cada miembro con capital/5; nocional por trade = capital/5/6 × w (w = 1 salvo F1, fijo a la entrada).
  Capital de referencia 10.000 USDT, sin componer.
- **Órdenes**: libro por miembro, neteo por par, una orden por par con `clientOrderId = 7e_<miembros>_<par>_<ts>`.
  Backend `sim` (por defecto): taker contra bookTicker de mainnet, 0,05 %. Backend `demo`: MARKET en demo-fapi
  (`E7_BACKEND=demo E7_DEMO_KEY E7_DEMO_SECRET`). Funding real de `/fapi/v1/fundingRate`.
- **Riesgo** (capa de ejecución): stop diario por miembro −2 % del capital total (apagado hasta el día UTC siguiente),
  stop diario de cartera −5 %, kill-switch a −25 % de equity o `touch var/KILL` (cierra todo y queda apagada).
- **Arranque**: en el primer tick adopta las posiciones vivas del objetivo (`motivo=adopcion`).

Salida: `var/e7.log` (SEÑAL, ORDEN, FILL, FUNDING, STOP, TICK, DIA), `var/events.jsonl`, `var/state.json`,
`var/daily/AAAA-MM-DD.json` (PnL por miembro, ops, comisiones, slippage real vs costo/lado supuesto, posiciones,
sombra de `forward/7E_V1_daily.csv` y desvío). Si la sombra todavía no salió: `e7_paper.py --report AAAA-MM-DD`.

```
PY=~/.cache/opentrading_round4/venv/bin/python
$PY -m unittest test_e7_paper test_frozen
cp com.opentrading.e7paper.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.opentrading.e7paper.plist
tail -f var/e7.log
```

Limitaciones v1: el backend sim es todo taker (F1 supone maker 0,0375 %/lado, así que su slippage real va a salir peor
que lo supuesto; el post-only de `paper/f1` no se portó todavía). El tick tarda ~80 s por la descarga.
