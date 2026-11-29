# X7 en paper (simulado sobre mainnet, sin órdenes)

**Estado: X7 · descartada, en observación.** Cayó en T-12 (WF Sharpe 0,63 < 0,7 con deslistadas). El paper sigue con la ficha tal cual; cede su cupo si @validacion lo pide para una candidata nueva. Cada día registra `move_by_leg_pct`, `pnl_by_leg`, `max_leg_move` y, acumulados en `state.json`, `worst_day` y `max_leg_move` (peor día del backtest: −22,5 % por un short en un memecoin; alerta si una pata se mueve >20 % en contra).

Regla: ficha de T-12 (memoria `ficha-x7-carry-momentum`), parámetros de PREREG 48ba7d7 (X7 k5 R1). Sin cambios. Universo = todos los perps USDT-M TRADING; z sobre la sección del día; patas que siguen se re-dimensionan solo fuera de 8-12 %.
`test_x7_paper.py` comprueba que `mode="runner"` da pesos idénticos a `run_round5.weights` en 65 días del histórico.

- Rebalanceo diario 00:05 UTC (señal con la vela diaria cerrada de ayer, después del funding de 00:00).
- Fills simulados caminando el libro real de mainnet (taker) + comisión 0,05 %; funding real por pata. Capital ficticio 10.000 USDT.
- No usa claves ni la cuenta demo (la cuenta demo la usa el paper de exploit_6; compartirla mezclaría posiciones).
- Riesgo (paper): tamaño fijo 10 % del equity por pata; alerta si el día pierde más de 10,5 % (peor día WF);
  kill-switch si el drawdown pasa −35 % (maxDD backtest −29 %): cierra todo y queda apagada. Apagado manual: `touch var/KILL`.

```
python3 -m unittest test_x7_paper.py                                   # unitarios
~/.cache/opentrading_round4/venv/bin/python -m unittest test_x7_paper.py # + equivalencia con el backtest
cp com.opentrading.x7paper.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.opentrading.x7paper.plist
tail -f var/x7.log ; ls var/daily/                                     # log de señales/órdenes y registro por día
```
