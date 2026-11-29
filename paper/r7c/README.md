# R7c · simulación (solo observación) · T-27

Short 3 alts del top-15 con funding 14 d ≥ 5 % anual + long BTC por la suma. Ficha congelada: memoria `r7c-ficha-paper` (T-25).
Setup y operación: memoria `r7c-paper-setup`. Simulado sobre libro y funding reales de mainnet, sin órdenes ni claves.

```
python3 -m unittest test_r7c_paper                                                   # unitarios
~/.cache/opentrading_round4/venv/bin/python -m unittest test_r7c_paper.Equivalence  # vs run_round7 (~90 s)
python3 r7c_paper.py --initial      # solo la primera vez
cp com.opentrading.r7cpaper.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.opentrading.r7cpaper.plist
tail -f var/r7c.log ; touch var/KILL  # apagar
```
