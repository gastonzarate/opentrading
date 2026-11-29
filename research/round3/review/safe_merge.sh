#!/usr/bin/env bash
# Uso: review/safe_merge.sh <ref>  — mergea, regenera los .md de results si solo hay conflictos en .md,
# y se detiene (sin commitear) si hay conflictos en otros archivos.
set -u
ref="$1"
cd "$(git rev-parse --show-toplevel)"
git merge --no-edit "$ref" >/dev/null 2>&1
conf=$(git diff --name-only --diff-filter=U)
if [ -z "$conf" ]; then echo "merge limpio: $ref"; exit 0; fi
nonmd=$(echo "$conf" | grep -v '\.md$' || true)
if [ -n "$nonmd" ]; then echo "CONFLICTO NO-MD, resolver a mano:"; echo "$nonmd"; exit 1; fi
source ~/.cache/opentrading-research/venv/bin/activate
(cd research/round3 && python -m harness.verdict rebuild >/dev/null 2>&1)
git add -A research/round3
git commit -qm "merge $ref for review"
echo "merge con .md regenerados: $ref"
