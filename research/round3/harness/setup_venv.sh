#!/usr/bin/env bash
# Crea (o actualiza) el venv compartido de la ronda 3 fuera del repo. Idempotente.
#   bash research/round3/harness/setup_venv.sh
set -euo pipefail
ROOT="${OT_RESEARCH_CACHE:-$HOME/.cache/opentrading-research}"
VENV="$ROOT/venv"
mkdir -p "$ROOT/data"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$(dirname "$0")/requirements.txt"
"$VENV/bin/python" -c "import pandas, numpy, scipy, statsmodels, pyarrow, requests, filelock; print('venv OK', pandas.__version__)"
