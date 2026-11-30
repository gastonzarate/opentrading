# Forward sombra 7E V1 (T-46, vara en CRITERIO v2.5 §10, T-47)

- Reglas congeladas: `../FROZEN_7E_V1_forward.json`, commit e43082560f88. Inicio 2026-12-01 00:00 UTC. Solo registro, sin órdenes.
- `calendar_forward.csv`: FOMC (14:00 ET) y CPI (08:30 ET) fijados el 2026-11-30 desde fed.gov y bls.gov, antes del inicio.
  E3 entra 8 h antes del CPI, por eso el calendario tiene que existir antes del evento. Una fecha que cambie la fuente oficial
  se agrega como fila nueva con su causa, no se edita.
- `7E_V1_daily.csv` y `7E_V1_trades.csv`: solo agregar, una fila por día UTC, push < 24 h. Una corrección es una fila nueva con nota `correccion`.
- `raw/YYYY-MM-DD/`: crudos de OI 15 m (M7) y DVOL (D2) del día, con `SHA256SUMS`.
- Corrida diaria (D+1 después de 00:15 UTC; push < 24 h):
  ```
  ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7e_forward.py --day YYYY-MM-DD
  ```
  `r7e_forward.py` verifica el sha256 de cada archivo congelado y aborta si cambió. Solo es capa de datos: importa las reglas
  sin cambios. Las posiciones abiertas al cierre de D se valúan al open de D+1 00:00 (barras de relleno planas), así la
  fila de D no cambia cuando el trade cierre; costo y funding de salida caen el día de salida, igual que el backtest.
  OI 5 m sale de fapi `openInterestHist` (data.binance.vision publica con ~1 día de atraso). No reescribe un día ya cargado
  salvo `--correccion` (fila nueva).
- `dryrun/`: prueba sobre 2026-11-29 (fuera del forward). F1 −1,12 % del capital del miembro con MTM de 4 trades abiertos;
  `f1_shadow.py --day 2026-11-29` da −0,66 % contando solo los cerrados, la diferencia es ese MTM.
