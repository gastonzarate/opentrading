# Re-corrida final de la ronda 3 (R)

- **Rama:** integrada `a12df95` (harness final `69ff2e3` más `cut_to_data_end` en los paneles propios). Los 96 JSON re-corridos quedaron con `git_commit=a12df95`, sin `-dirty`.
- **Corte de datos:** `OT_DATA_END=2026-10-28T00:00Z`.
- **Sin BigQuery:** `GOOGLE_APPLICATION_CREDENTIALS` apuntó a un archivo inexistente. Todo salió de la caché y no se facturó nada (el ledger no cambia).
- **Script:** `review/final_rerun.py` (`snapshot` / `run` / `compare`). La tabla completa de las 97 está en `review/final_rerun_drift.csv`.
- **Cobertura:** 96 de 97 JSON oficiales, con 0 fallas y 0 timeouts. K2-11 quedó fuera por decisión del TL: entra con la entrega de T5 y la re-corrida independiente de R. Faltan K2-02 (T3, en curso) y K3-01/K1-08 (Tardis, segundo pase).
- **Veredictos después de la pasada:** 84 REFUTADA, 7 DÉBIL-REAL, 2 RESEARCH-ONLY, 3 DATA-GATED y 1 EDGE (K2-11, sin re-correr y pendiente). **Ningún veredicto cambió.**

## Marcadas por la regla de deriva (revisión individual)

| ID | Tester | p antes → después | Motivo de la marca | Resolución de R |
|---|---|---|---|---|
| K2-04 | T1 | 0.845 → 0.151 | \|Δp\|=0.69 | **❌ se mantiene.** El cambio sale de los datos posteriores al corte. La serie \|desvío\| Coinbase–Binance de 5 min llegaba hasta las 22:40Z de hoy, y ese último día inflaba el desvío del placebo (sd 0.0036 → 0.00048). Lo confirmé corriendo sin corte: vuelve a 0.845. El valor con corte es el reproducible. n=17 y sigue sin significancia: "❌ por falta de potencia (n=17)". |
| K2-06 | T5 | 0.562 → 0.585 | \|Δp\|=0.023 | ❌ se mantiene. Efecto del corte sobre el placebo. phase_ok pasa de None a True. |
| K4-07 | T4 | 0.590 → 0.612 | \|Δp\|=0.022 | ❌ se mantiene. Efecto del corte. |
| K1-19 | T1 | 0.572 → 0.580 | signo OOS | ❌ se mantiene. OOS −0.00015 → +0.00007: los dos son ≈0. |
| K3-24 | T1 | 0.0055 → 0.0040 | obligatoria; signo OOS | **🟡 se mantiene.** OOS −0.0012 → +0.00005, ≈0 en las dos pasadas (ya figuraba "decae OOS"). Sharpe 0.498 → 0.501. |
| K2-25 | T1 | 0.0010 → 0.0015 | obligatoria | 🟡 se mantiene (timing feature). Sharpe neto −3.75, sin cambio. |
| K2-09 | T2 | 0.0040 → 0.0040 | obligatoria | ❌ se mantiene, con el override de redundancia HAR. Etiqueta: "cobertura parcial (7 exchanges sin Binance ni Bybit)". |
| K1-21 | T1 | 0.071 → 0.061 | data_end vacío | ❌ se mantiene (p > 0.05, redundante con el nivel de funding). El corte se aplica: el rango termina el 2026-10-27, antes 2026-10-27 16:00. |

`data_end` vacío además en K2-01, K2-05, K2-07, K2-08, K2-12, K2-13, K2-17, K2-20, K2-23, K3-19, K4-24, K4-25 (y en las DATA-GATED K2-14, K2-15, K4-11). **El corte sí se aplica**, porque pasan por `t5.panel_event`, `_t3.pooled_event` o `t1lib`, que ahora llaman a `cut_to_data_end`. En todas, el último evento es anterior al corte. Lo que falta es solo el registro: `verdict.write_result` toma `data_end` del resultado de battery, y esos paneles no lo devuelven. **Arreglo propuesto, de una línea en verdict:** si el resultado no trae `data_end`, usar `harness.data_end()`. Después, re-correr esas 15, que tardan menos de 2 min en total.

Sin marca: NO-EVALUABLE sin override 0 (K4-04 y K4-14 llevan override), `n_events_no_placebo` > 0 en 0 primarias, cruces de 0.05 0, cambios de phase_ok 0 (salvo K2-06, de None a True) y cambios de auto-veredicto 0. Único cambio de n: K4-10, 1262 → 1261 (un evento posterior al corte; p 0.136 → 0.145).

## P&L refrescados (harness final, ventana = período con señal)

| ID | Veredicto | Sharpe antes → después | coverage |
|---|---|---|---|
| K4-17 | 🟡 | 0.446 → **0.596** | 0.56 |
| K3-13 | 🟡 | 0.732 → 0.739 | 0.98 |
| K3-24 | 🟡 | 0.498 → 0.501 | 0.99 |
| K2-25 | 🟡 | −3.749 → −3.748 | 1.00 |
| K3-07 | ❌ | 0.205 → 0.219 | 0.88 |
| K3-12 | ❌ | 0.509 → 0.515 | 0.98 |
| K4-10 | ❌ | −0.93 → −1.53 | 0.38 |

**Ojo con los Sharpe de `t5.panel_event`** (K2-01 3.41, K2-08 4.10, K2-05, K2-06, K2-11). Se calculan como media/desvío por trade × √(trades/año), sobre CAR logarítmico, sin funding y sin netear trades solapados. No son comparables con los de battery. En SUMMARY:
- **K2-08:** usar los números conciliados (Sharpe por tiempo 1.46, con funding y slippage).
- **K2-01:** marcar el Sharpe como "por trade (t5.panel), no comparable".

## Chequeos adicionales

- **Conteos del CMS de Binance** (TL 8af6c22e). Artículos en caché = total del catálogo hoy: cat. 48 2290/2290, 49 4471/4471, 93 3211/3211 y 161 446/446. Antes del corte quedan 2288, 4467, 3209 y 446. Los n de las hipótesis basadas en el CMS no cambian: K2-01 120, K2-03 33 y K2-08 61. K2-11 (150) se revisa con la entrega de T5, que tiene que corregir el descarte silencioso de `binance_perp_debuts.first()`.
- **K1-15/K1-25 (hl_wallets):** pasan por `battery.continuous`, así que el corte se aplica. **Pero no son reproducibles entre días:** `leaderboard()` cachea con clave = fecha UTC actual, y las fills nuevas se piden "150 días hacia atrás desde ahora". Una corrida después de las 00:00 UTC arma otro panel de wallets. En esta pasada corrieron primero (22:32Z, mismo día que las originales) y dan idéntico. **Propuesta:** fijar la fecha del snapshot del leaderboard (constante 2026-10-28 o variable de entorno). Si no, queda como limitación declarada.
- **K2-09 (panel propio de T2):** usa `battery.continuous`, así que el corte se aplica. La SQL depende de la lista de dawsbot bajada en vivo: si el repo cambia, la clave de caché cambia y el wrapper frena por cupo (QuotaError). No factura. Limitación declarada.

## Re-corrida complementaria (H 33358eb: data_end en verdict + snapshot_date en hl_wallets)

- **Base:** 33358eb, encima de da060a6 (que contiene 69ff2e3). Suite 65/65. `OT_DATA_END=2026-10-28T00:00Z`, sin BigQuery. JSON con git_commit=e395500 (merge en la rama de R).
- **Re-corridas (19), con 0 fallas:** las 13 sin data_end con datos (K1-21, K2-01, K2-05, K2-07, K2-08, K2-12, K2-13, K2-17, K2-20, K2-23, K3-19, K4-24, K4-25), las 3 ⛔ (K2-14, K2-15, K4-11), K1-15, K1-25 y K2-02.
- **Comparación profunda contra la pasada 569c61d,** ignorando generated_at, git_commit, data_end y harness_version:
  - Las 13 con datos y las 3 ⛔ dan **0 diferencias**. Las 13 registran ahora `data_end=2026-10-28`. Las ⛔ siguen con `data_end=None`: no tienen datos y no pasan por write_result con resultado; no afecta nada.
  - **K1-15 y K1-25:** p 0.755122 y 0.161919, idénticas. Solo cambia `data_sources[0]`: snapshot_date 2026-10-28, fetched_at 2026-10-28T16:34:33Z y la nota "snapshot único del leaderboard: sesgo de supervivencia". El snapshot se bajó 16.5 h después del corte de datos: limitación para SUMMARY.
  - **K2-02 (T3, primera vez con 69ff2e3 y corte):** p 0.681432, idéntica a la entrega de T3, con 0 diferencias. ❌.
- **Ningún veredicto cambia.** Re-corrida final cerrada para las 98 oficiales presentes. Fuera quedan K2-11 (T5) y K3-01/K1-08 (Tardis).
