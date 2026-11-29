# Log de experimentos — OpenTrading

Una entrada por experimento: fecha, id, hipótesis, script y commit, parámetros, variantes
probadas (para corregir por búsqueda múltiple), resultado con costos y veredicto.
Las variantes se declaran en la entrada **antes** de correr; el resultado se agrega después.

Costos por defecto desde 2026-11-29 (criterio de @validacion): 0,14 % ida y vuelta
(taker 0,05 % × 2 + slippage 0,02 % × 2) + funding real. Fuera de muestra verdadero de la
estrategia 6: desde 2026-08-11.

---

## 2026-11-29 · T-2 · Estrategia 6: frecuencia y ampliación (declarado, corriendo)

- Script: `research/exploit6/e6_frequency.py` → `research/exploit6/results/e6_frequency.json`.
- Base: reimplementación del código de producción (`signal.py`, `config.py`), porque los
  scripts bt6v1..v10 del barrido de 2026-08-11 se perdieron.
- Hallazgo al leer el código: la señal en producción es
  `common_z > 0.5 y (disp_z < -0.25 O diff(disp) < 0)`; el libro de hipótesis la describe
  con AND. Se mide cuál de las dos reproduce lo documentado.
- Embudo: % de días con cada condición (common_z, dispersión OR/AND, BTC < SMA100) y su cruce.
- Variantes declaradas (8): V0 código v6.2 · V0and (regla del doc) · V1 sin gate ·
  V2 common_z > 0,25 · V3 hold 5 d · V4 sin condición de dispersión · V5 gate SMA50 ·
  V6 canasta BTC+ETH+SOL+BNB+XRP (mismo trigger, 1/5 cada uno). N acumulado de la 6 con el
  barrido de agosto: 10 + 8 = 18.
- Resultado: pendiente.

## 2026-11-29 · T-1 · K2-11 debut del perp: P&L ejecutable (declarado, corriendo)

- Script: `research/round3/tests/K2-11_perp_pnl.py` → `research/round3/results/extra/K2-11_perp_pnl.json`.
- Trade: short token perp / long BTC perp 1:1, entrada t+1 h, salida t+121 h; 0,16 % de
  comisiones + slippage token 50 bp/lado (sensibilidad 100 bp) + 5 bp/lado BTC; funding real.
- Controles: OOS 60/40 por fecha, subuniverso spot ≥ 30 d, placebo emparejado por pump previo.
- Variantes: 6 en total con las 4 de `K2-11.py` (Bonferroni × 6).
- Resultado: pendiente.

## 2026-11-29 · T-1 · K1-08 y K3-01

- Sin datos: cuota de Tardis agotada (HTTP 429) desde la ronda 3. Se reintenta en el próximo run.
