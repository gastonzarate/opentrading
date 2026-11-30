# Forward sombra 7E V1 (T-46, vara en CRITERIO v2.5 §10, T-47)

- Reglas congeladas: `../FROZEN_7E_V1_forward.json`, commit e43082560f88. Inicio 2026-12-01 00:00 UTC. Solo registro, sin órdenes.
- `calendar_forward.csv`: FOMC (14:00 ET) y CPI (08:30 ET) fijados el 2026-11-30 desde fed.gov y bls.gov, antes del inicio.
  E3 entra 8 h antes del CPI, por eso el calendario tiene que existir antes del evento. Una fecha que cambie la fuente oficial
  se agrega como fila nueva con su causa, no se edita.
- `7E_V1_daily.csv` y `7E_V1_trades.csv`: solo agregar, una fila por día UTC, push < 24 h. Una corrección es una fila nueva con nota `correccion`.
- `raw/YYYY-MM-DD/`: crudos de OI 15 m (M7) y DVOL (D2) del día, con `SHA256SUMS`.
