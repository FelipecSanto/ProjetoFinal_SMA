#!/bin/bash
# Fase 0a: simulação comportamental (xsim 2026.2) de cada combinação de RTL, com o tb_aes.vhd do Jean.
# Confere os estados de todos os ciclos contra o modelo Python e o vetor do FIPS-197 (C.1).
# Uso (Git Bash, a partir de PF/codigo): bash hw/fase0/comportamental.sh [n_cifragens]
set -u
HW="$(cd "$(dirname "$0")/.." && pwd)"
CODIGO="$(cd "$HW/.." && pwd)"
PY="$CODIGO/../.venv/Scripts/python"
N="${1:-200}"
VB="D:/Xilinx/2026.2/Vivado/bin"
WORK="D:/sma_pf_vivado/fase0"
mkdir -p "$WORK"
xil(){ local tool="$1"; shift; cmd //c "$(cygpath -w "$VB/$tool.bat") $*"; }

for pkg in tabela a2; do
  for top in b0 b1 b2; do
    d="$WORK/comp_${pkg}_${top}"; rm -rf "$d"; mkdir -p "$d"; cd "$d"
    { echo "000102030405060708090a0b0c0d0e0f"; head -n "$N" "$HW/vivado/pts_5000.hex"; } > stim.txt
    head -n "$N" "$HW/vivado/pts_5000.hex" > pts.hex
    if [[ $pkg == tabela ]]; then src="$(cygpath -w "$HW/vhdl/aes_sbox_pkg.vhd") $(cygpath -w "$HW/vhdl/aes_pkg.vhd")"
    else src="$(cygpath -w "$HW/vhdl/aes_pkg_a2.vhd")"; fi
    case $top in b0) t=aes_iter.vhd;; b1) t=aes_iter_b1.vhd;; b2) t=aes_iter_b2.vhd;; esac
    xil xvhdl -2008 $src "$(cygpath -w "$HW/vhdl/$t")" "$(cygpath -w "$HW/vhdl/tb_aes.vhd")" > xvhdl.log 2>&1
    xil xelab tb_aes -s tb > xelab.log 2>&1
    xil xsim tb -R > xsim.log 2>&1
    if [[ -s states.txt ]]; then
      echo "${pkg}_${top}: $("$PY" "$HW/conferir_estados.py" states.txt pts.hex)"
    else
      echo "${pkg}_${top}: FALHA (sem states.txt; ver $d/*.log)"
    fi
  done
done
