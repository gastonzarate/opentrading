# Harness de backtest — ronda 3

Paquete común para backtestear las 100 hipótesis de `docs/research/round3/` con la
batería de `BACKTEST-PROTOCOL.md`. Un test de hipótesis es un script
`research/round3/tests/<ID>.py` que baja datos cacheados, arma la señal con su retraso
de publicación, corre la batería y escribe el veredicto.

## Entorno

```bash
# una vez por máquina (idempotente; ya está creado en esta)
bash research/round3/harness/setup_venv.sh
# usar
source ~/.cache/opentrading-research/venv/bin/activate      # python 3.14, pandas 3.1, numpy 2.5, scipy, statsmodels, pyarrow
python research/round3/tests/K3-07.py                         # desde la raíz del worktree
pytest research/round3                                        # tests del harness (~2 s, offline)
```

- Datos: `~/.cache/opentrading-research/data/<fuente>/...` (parquet + `.meta.json` con URL y fecha).
  Compartidos entre worktrees, **fuera del repo**. Lock de archivo por clave: si dos testers piden
  lo mismo, baja uno y el otro espera. Meses cerrados se guardan para siempre; el mes en curso
  tiene TTL de 1 h; un 404 queda en caché negativo 3 días.
- Resultados: `research/round3/results/<ID>.json` + línea en `results/<bloque>.md`. **Sí** se commitean.
- Secretos: solo por variable de entorno (p. ej. `FRED_API_KEY`); nunca en el repo, logs ni Hub.

## La regla de causalidad (leer antes de escribir un test)

Toda serie se indexa por **el instante en que su valor se conoce** (`available_at`, UTC):

| dato | índice que devuelve el loader |
|---|---|
| velas Binance/Bybit | fin de la vela (`open_time + intervalo`) |
| funding | `fundingTime` (liquidación) |
| COT (CFTC) | `report_date` (martes) + columna `available_at` = publicación (vie 15:30 ET, feriados y cierres de gobierno incluidos) |
| FRED `series()` | fecha de **observación** → aplicar `fred.available_at(idx, lag, hora_ET)` |
| FOMC | `announce_at` (14:00 ET); fecha conocida ~1 año antes |

La batería decide en cada barra `t` con `asof(señal, t)` = último valor con `available_at <= t`
y mide `log(P(t+h)/P(t))`. Si estampás bien `available_at`, el look-ahead no puede entrar.
`lookahead_probe` (en el resultado) avisa si la señal huele a fuga (IC implausible o que
colapsa al retrasarla una observación). `stats.assert_causal_stamps(obs, avail, "3D")` sirve
para afirmar el retraso mínimo.

## Escribir un test en < 50 líneas

```python
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-99", "Funding alto -> retorno forward negativo (ejemplo)"
px = binance.klines("BTCUSDT", "1d", "um")["close"]          # índice = fin de vela
fr = binance.funding_rate("BTCUSDT")                           # índice = fundingTime
sig = fr.rolling(21).mean()                                    # conocido en cada fundingTime
z = (sig - sig.rolling(270).mean()) / sig.rolling(270).std()   # z causal (solo pasado)

common = dict(close=px, horizons=["1D", "3D", "7D"], expected_sign=-1, funding=fr, n_perm=2000)
rule = lambda s: np.where(s > 1, -1, np.where(s < -1, 1, 0))  # extremo -> contrarian
variants = [
    {"name": "z21-270", "description": "z de media 21 fundings, ventana 270", "primary": True,
     "result": battery.continuous(z, primary="7D", rule=rule, hold="7D", **common)},
    {"name": "nivel", "description": "media 21 sin normalizar",
     "result": battery.continuous(sig, primary="7D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance USDT-M klines 1d", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/BTCUSDT/1d/",
     "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
    {"name": "Binance fundingRate", "url": "https://fapi.binance.com/fapi/v1/fundingRate", "range": "2019-09.."}],
    notes="Ejemplo del README.")
print(doc["verdict"], doc["verdict_reasons"])
```

Para un **evento con fecha** (CAR vs placebo emparejado por régimen y hora del día):

```python
res = battery.event(px_1h, events, "-24h", "0h", expected_sign=1, funding=fr)   # ventana relativa al evento
```

Ver `tests/K3-07.py` (señal semanal publicada con retraso, `decision="on_update"`) y
`tests/K3-12.py` (event-study FOMC) como ejemplos completos.

## Qué calcula la batería

`battery.continuous(signal, close, horizons, expected_sign=±1, ...)` por horizonte:

- `ic_overlap` + `hac_t_overlap` (Newey-West): solo como referencia; **manda el no solapado**.
- `ic_nonoverlap`, `p_perm`: muestra greedy no solapada (una obs por horizonte) y permutación
  por bloques (bloque ≈ n^(1/3), ≥1000 réplicas) — conservadora con señales persistentes.
- `phase` (mean/min/max/n/n_total): el IC no solapado en todas las fases de arranque (hasta 200).
  `phase_ok` exige que la media de fases tenga el signo del IC de la fase 0 y ≥ 0.5× su módulo
  (ceros/NaN con más de una fase → False; una sola fase → True). Si falla con p<0.05, el
  auto-veredicto es REFUTADA ("IC dependiente de fase"). Solo aplica a `continuous`.
- `oos`: IC en el primer 60 % vs último 40 % (+ p de permutación OOS); `walk_forward`: 5 tramos.
- `partial`: IC parcial controlando por vol realizada (`vol_window` barras); `controls={...}`
  agrega controles extra (p. ej. funding) en `partial_all_controls`.
- `fwd_mean_by_quintile`: retorno forward medio por quintil de señal.
- `pnl` (si pasás `rule`): tamaño fijo, 0.08 % RT, funding si pasás `funding`, Sharpe, maxDD,
  retorno anual, n trades, win rate y `by_regime` BULL/BEAR (close diario vs SMA200).
  `hold="7D"` cierra cada posición a los 7 días; `None` la mantiene hasta la próxima decisión.
  Las métricas se calculan solo sobre el tramo con señal (`pnl.period`: primera decisión → última
  decisión + hold; en eventos, primera a última ventana), así una señal que arranca años después del
  precio no diluye Sharpe ni retorno anual. Dentro de la ventana los días sin posición cuentan como 0
  (no se recorta a la exposición). JSON: `pnl.window_start`, `pnl.window_end`, `pnl.coverage`.

`decision="each_bar"` (default) para señales que se actualizan cada barra;
`decision="on_update"` para datos esporádicos (semanales/mensuales): se evalúa en la primera
barra posterior a cada publicación, así las observaciones no se repiten.
Con datos esporádicos: (a) el greedy no solapado descarta las decisiones que caen a menos de
un horizonte de la anterior (semanas con feriado o atrasos). Cuando la separación mediana de
decisiones es ≥ el horizonte, el resultado marca `sparse_decisions=True` y `n_effective = n_overlap`
(va al JSON como `n.observations_effective`); la p del veredicto sigue siendo la no solapada.
(b) Si no pasás `hold` ni `max_age`, el P&L cierra las posiciones cuando el dato es más viejo que
`max(1.5 × mediana(diffs), 1.1 × p95(diffs), 1 barra)`, con diffs = intervalos entre `available_at`
de la señal (días hábiles → 3.3D, COT → 11D, mensual → 46.5D, funding 8 h sobre velas 1d → 1D).
Así se cortan los huecos anómalos (cierres de gobierno) y no los regulares (fines de semana). El valor
queda en `pnl.stale_guard.max_age` (también `pnl.max_age_default`) y en `notes`. Con `hold` o `max_age` explícitos no se aplica.

`battery.event(close, events, start_off, end_off, expected_sign=±1, match=("regime","hour"))`
(las anclas repetidas se cuentan una vez: mismo instante, o misma vela de inicio y fin de ventana en la
grilla de precios, conservando la más temprana; `n_raw`, `n_dup_instant`, `n_dup_bar`, `n_unique` y nota
en el veredicto):
CAR por evento, placebo de fechas aleatorias (mismo n, mismo régimen y hora; ventanas que no
tocan eventos), p bilateral, test de signo, CAR normalizada por vol, OOS 60/40 con placebo del
mismo sub-período, media por año y P&L de la regla "posición durante la ventana".

## Corte de datos reproducible (`OT_DATA_END`)

```bash
OT_DATA_END=2026-10-28T00:00Z python research/round3/tests/K3-07.py
```

`battery.continuous` y `battery.event` recortan precio, señal, controles, funding y eventos a
`ts <= OT_DATA_END` antes de calcular; el JSON registra `data_end`. Sin la variable no cambia nada.
Paneles propios que no pasan por battery: `harness.cut_to_data_end(serie)` / `harness.data_end()`.
Si el resultado no trae `data_end`, `verdict.write_result` registra el de `OT_DATA_END`.
Fuentes sin histórico (p. ej. `hl_wallets.leaderboard`, snapshot en vivo): la fecha del snapshot es
explícita (`snapshot_date`; si no, la fecha de `OT_DATA_END`; si no, hoy). Un snapshot pasado que no
está en caché da error en vez de bajarse el de hoy. Registrarlo con `hl_wallets.snapshot_source()`.

## Veredicto

`verdict.write_result(ID, título, variants=[...], data_sources=[...], notes=...)`:

- Exactamente **una** variante `primary=True`, elegida antes de ver resultados. Todas las
  variantes probadas van en la lista (comparaciones múltiples: el auto-veredicto aplica
  Bonferroni por `n_variants` para EDGE).
- Auto-veredicto sobre la primaria: **EDGE** (p_adj<0.05, signo del mecanismo, OOS mismo signo
  con |OOS| ≥ 0.3·|IS|, sobrevive vol, P&L neto > 0) · **DÉBIL-REAL** (p<0.05 con el signo,
  falla algo de lo anterior) · **REFUTADA** (el resto, incluido "significativo con signo
  invertido" y "solo en solapado"). `override=` + `override_reason=` si el tester discrepa.
- Si la métrica primaria no se puede calcular (placebo vacío, muestra insuficiente), el motivo empieza
  con `NO-EVALUABLE:` y la línea del .md lleva `⚠ NO-EVALUABLE`: no es una refutación y requiere
  revisión individual (u override con motivo).
- `research_only=True` para señales sub-minuto (queda 🔬 y conserva el veredicto estadístico).
- Sin datos: `verdict.write_data_gated(ID, título, attempts=[{"source", "url", "result", "price"}])`
  con **cada** fuente intentada.
- `data_sources` exige URL. El JSON guarda commit del harness, script, rango y todas las métricas.
- Conflictos en `results/K*.md` al mergear: resolver los JSON y regenerar con
  `cd research/round3 && python -m harness.verdict rebuild`.

## Loaders disponibles (`harness.data`)

| módulo | funciones |
|---|---|
| `binance` | `klines(sym, interval, market="spot"\|"um"\|"cm", start, end)`, `funding_rate(sym, market)`, `um_metrics(sym, start, end)` (OI + long/short ratios 5 min, un zip por día, desde ~2021-12), `vision_monthly(path, names)` (cualquier zip de data.binance.vision) |
| `bybit` | `kline(sym, interval, category)`, `funding(sym, category)`, `open_interest(sym, category, interval_time)` |
| `fred` | `series(id)`, `available_at(idx, lag, hora_ET)`, `first_release(id)` (ALFRED, requiere `FRED_API_KEY`) |
| `cftc` | `tff(code, combined=False)`, `cot(code, dataset)`, `release_time(report_date)`; códigos 133741 BTC CME, 133742 Micro BTC, 146021 ETH CME |
| `calendars` | `fomc_meetings(first_year)` (scheduled / unscheduled / notation_vote / cancelled, `announce_at` UTC) |
| `bigquery` | `query(sql, tester=, hid=, max_gb=)`, `dry_run_gb(sql)`, `ledger()`, `used_gb(tester)` |

### BigQuery

```bash
export GOOGLE_APPLICATION_CREDENTIALS=/Users/gaston/Documents/Code/opentrading/sleekreply-433021-014477b97f6d.json  # solo la RUTA
```

`bigquery.query(sql, tester="T4", hid="K4-03", max_gb=20)` hace el dry-run, rechaza
(`QuotaError`) si la estimación supera `max_gb`, el cupo restante del tester (T4/T5 400 GB,
el resto 50 GB) o el total de 1 TB, ejecuta con `maximum_bytes_billed`, anota la fila en
`~/.cache/opentrading-research/bq-ledger.csv` (`date,tester,id,gb,dry_run_gb,cache_hit,job_id,note`)
y cachea el resultado en parquet por hash del SQL. No abras, leas ni copies el archivo de
credenciales; el módulo tampoco lo hace. Filtrar siempre por la columna de partición
(`block_timestamp`, `timestamp`) para que el dry-run dé poco.

Fuente nueva: escribir una función `fetch()` que devuelva un DataFrame indexado por
`available_at` y envolverla en `cache.cached_frame("<fuente>", "<clave>", fetch, ttl=..., meta={"url": ...})`.
HTTP con reintentos y throttle por host: `harness.http.get / get_json`.
