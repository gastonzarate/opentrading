# X7 en paper (simulado sobre mainnet, sin órdenes)

Regla congelada de `research/round5_xs` (PREREG 48ba7d7, `run_round5.py` X7 k5 R1, PR #28). Sin cambios de parámetros.
`test_x7_paper.py` comprueba que los pesos son idénticos a `run_round5.weights` en 65 días del histórico.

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
