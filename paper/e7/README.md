# 7E V1 · paper (T-48)

Cartera F1+E2+E3+D2+M7 con pesos iguales, congelado `e430825` (`research/round4_hf/FROZEN_7E_V1_forward.json`).
Sin reglas propias: `frozen.py` verifica el sha256 de cada archivo congelado y `signals.py` corre las funciones congeladas
a través de la capa de datos de la sombra (`r7e_forward.py` de @quant) con corte en cada barra 15m cerrada.

- **Objetivo en cada corte**: trades con `t_in <= corte < t_out` (señal con barra cerrada, entrada en el open siguiente).
  E2/E3 usan `forward/calendar_forward.csv`; D2 el DVOL 1h de Deribit; M7 el OI 5m de fapi → 15m; F1 `f1_shadow.trades`.
- **Tamaño**: cada miembro con capital/5; nocional por trade = capital/5/6 × w (w = 1 salvo F1, fijo a la entrada).
  Capital de referencia 10.000 USDT, sin componer.
- **Órdenes**: libro por miembro, neteo por par, una orden por par con `clientOrderId = 7e_<miembros>_<par>_<ts>`.
  Backend `sim` (por defecto): las órdenes que son solo de F1 (entrada/salida) van post-only al mejor precio propio
  apenas cierra la vela; a los 5 min se llena maker lo que operó en aggTrades de mainnet estrictamente a través del
  límite (`maker_fill_qty`, mismo modelo que `paper/f1`) y el resto taker caminando el libro (depth 100); maker 0,02 %,
  taker 0,05 %. Mientras hay una post-only abierta no se decide un corte nuevo. El resto de los miembros, las órdenes
  mixtas (F1 neteado con otro miembro en el mismo par) y las salidas por riesgo: taker contra bookTicker, 0,05 %. Backend `demo`
  (`E7_BACKEND=demo E7_DEMO_KEY E7_DEMO_SECRET`): las mismas órdenes solo-F1 van como LIMIT `timeInForce=GTX` al
  bid/ask del libro de demo-fapi con el cid `7e_`; a los 5 min se consulta por `origClientOrderId`, si no se llenó
  entera se cancela (si el cancel da -2011 se vuelve a consultar) y el resto va MARKET con cid `<cid>_m`. Si Binance la
  rechaza por cruzar (-5022) o la expira al entrar, va MARKET en el acto. Lo demás, MARKET. Funding real de
  `/fapi/v1/fundingRate`.
- **Riesgo** (capa de ejecución): stop diario por miembro −2 % del capital total (apagado hasta el día UTC siguiente),
  stop diario de cartera −5 %, kill-switch a −25 % de equity o `touch var/KILL` (cierra todo y queda apagada).
- **Arranque**: en el primer tick adopta las posiciones vivas del objetivo (`motivo=adopcion`).

Salida: `var/e7.log` (SEÑAL, ORDEN, FILL, FUNDING, STOP, TICK, DIA), `var/events.jsonl`, `var/state.json`,
`var/daily/AAAA-MM-DD.json` (PnL por miembro, ops, comisiones, slippage real vs costo/lado supuesto, posiciones,
sombra de `forward/7E_V1_daily.csv` y desvío). Si la sombra todavía no salió: `e7_paper.py --report AAAA-MM-DD`.

```
PY=~/.cache/opentrading_round4/venv/bin/python
$PY -m unittest discover -p 'test_*.py'
cp com.opentrading.e7paper.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.opentrading.e7paper.plist
tail -f var/e7.log
```

Limitaciones: en `demo` las comisiones se calculan con 0,02 %/0,05 % sobre el llenado real, no se leen de
`userTrades`. Las órdenes mixtas con F1 van taker (conservador para F1). El reporte diario trae `maker_fill_real` (F1,
ponderado por nocional) contra `maker_fill_assumed` 0,91 y `fee_bp_real`. El tick tarda ~80 s por la descarga.
