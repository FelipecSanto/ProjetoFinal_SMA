#!/bin/bash
# Fase 1: as 9 combinações (setor A x setor B), 5.000 cifragens cada, 3 em paralelo.
# Uso (Git Bash): bash run_all.sh [paralelo]   — retomável (etapas prontas são puladas)
HERE="$(cd "$(dirname "$0")" && pwd)"
P="${1:-3}"
echo "[$(date '+%d/%m %H:%M:%S')] INICIO fase 1 (paralelo=$P)" >> D:/sma_pf_vivado/logs/run.log
grep -v '^#' "$HERE/combos.conf" | xargs -P "$P" -I{} bash "$HERE/run_combo.sh" {} 5000 1,11
echo "[$(date '+%d/%m %H:%M:%S')] FIM fase 1" >> D:/sma_pf_vivado/logs/run.log
cat D:/sma_pf_vivado/logs/status.txt
