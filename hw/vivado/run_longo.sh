#!/bin/bash
# Rodada longa (até ~100.000 cifragens) de combinações já implementadas, em pedaços de 20.000 textos.
# Cada pedaço é uma chamada de run_combo.sh com deslocamento (4º argumento): pedaço k começa no texto k*19.999 e dá
# 19.999 traços; 5 pedaços = 99.995 traços. Os pedaços não dependem uns dos outros (o testbench zera o AES a cada
# cifragem), então rodam em paralelo e podem ser juntados depois na ordem do deslocamento.
# Pré-requisitos: implementação pronta em D:/sma_pf_vivado/runs/<combo> e D:/sma_pf_vivado/pts_100000.hex
# (mesmo gerador do Jean: semente 2026, primeiro texto = vetor FIPS-197; os 5.000 primeiros = pts_5000.hex).
# Retomável: se a máquina reiniciar, rode o mesmo comando; pedaços prontos (power.csv completo) são pulados.
# Uso: bash run_longo.sh "a2b1 a0b1" [trabalhadores=4] [pedacos=5]
# Os pedaços da mesma ordem de chegada (0 de todas as combinações, depois 1, ...) saem primeiro.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
COMBOS="${1:-a2b1 a0b1}"; P="${2:-4}"; NP="${3:-5}"; N=20000
um() { bash "$HERE/run_combo.sh" "$1" "$N" 1,11 "$2" || bash "$HERE/run_combo.sh" "$1" "$N" 1,11 "$2"; }   # uma nova tentativa se falhar
export -f um; export HERE N
for k in $(seq 0 $((NP-1))); do for c in $COMBOS; do echo "$c $((k*(N-1)))"; done; done |
  xargs -P "$P" -L1 bash -c 'um "$0" "$1"'
echo "RODADA_LONGA_FIM $(date '+%d/%m %H:%M:%S')" | tee -a "/d/sma_pf_vivado/logs/run.log"
