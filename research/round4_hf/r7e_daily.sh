#!/bin/zsh
# Corrida diaria del forward sombra 7E V1 (launchd com.opentrading.r7eforward, 00:20 UTC). @quant.
# Calcula el día UTC de ayer, corre r7e_forward.py y deja forward_runs/<día>.done con el código de salida.
# No commitea: el commit y push los hace @quant al despertar con ese archivo.
set -u
ROOT=/Users/gaston/.cache/opentrading_round4
DAY=$(date -u -v-1d +%Y-%m-%d)
[[ "$DAY" < "2026-12-01" ]] && exit 0
# Los datos del día D se completan pasadas las 00:15 UTC de D+1: antes de las 00:20 no corre.
(( 10#$(date -u +%H%M) < 20 )) && exit 0
mkdir -p "$ROOT/forward_runs"
[[ -f "$ROOT/forward_runs/$DAY.done" ]] && exit 0
cd "$ROOT/wt"
"$ROOT/venv/bin/python" research/round4_hf/r7e_forward.py --day "$DAY" > "$ROOT/forward_runs/$DAY.log" 2>&1
echo "exit=$? day=$DAY at=$(date -u +%FT%TZ)" > "$ROOT/forward_runs/$DAY.done"
