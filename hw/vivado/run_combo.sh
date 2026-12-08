#!/bin/bash
# Uma combinação (setor A x setor B), no fluxo da rodada noturna do Jean (run_overnight.sh), no Vivado 2026.2:
#   1) implementação + netlist temporizado + SDF (impl_combo.tcl)
#   2) simulação temporizada no xsim, N cifragens, SAIF nas janelas escolhidas (run_windows.tcl do Jean)
#   3) conferência dos estados contra o modelo Python
#   4) potência por janela (power_windows_sel.tcl do Jean) -> power.csv
#   5) cópia dos resultados (N = 5000) para dados/vivado_2026_2/<combo>/
# Retomável: etapas prontas são puladas. Uso: bash run_combo.sh <combo> [N] [janelas] [inicio]
# inicio (opcional, padrão 0): rodada longa em pedaços. Usa os textos de pts_100000.hex (mesmo gerador do Jean,
# semente 2026; os 5.000 primeiros são os de pts_5000.hex) a partir da linha inicio+1, e grava em
# sim_<combo>_<N>_o<inicio>. Cada cifragem começa com rst=1 no testbench, então os pedaços não dependem uns dos
# outros. Cada pedaço de N textos dá N-1 traços; o pedaço seguinte começa em inicio+N-1.
set -u
COMBO="$1"; N="${2:-5000}"; WINS="${3:-1,11}"; INI="${4:-0}"
HW="$(cd "$(dirname "$0")/.." && pwd)"
CODIGO="$(cd "$HW/.." && pwd)"
PY="$CODIGO/../.venv/Scripts/python"
VB="D:/Xilinx/2026.2/Vivado/bin"
GLBL='D:\Xilinx\2026.2\Vivado\data\verilog\src\glbl.v'
ROOT="D:/sma_pf_vivado"
RUN="$ROOT/runs/$COMBO"; SIM="$ROOT/sim_${COMBO}_$N"
ROT="N=$N"
if [[ "$INI" != "0" ]]; then SIM="${SIM}_o${INI}"; ROT="N=$N+$INI"; fi
LOGDIR="$ROOT/logs"; mkdir -p "$LOGDIR"
STATUS="$LOGDIR/status.txt"
log(){ echo "[$(date '+%d/%m %H:%M:%S')] $COMBO $ROT: $*" | tee -a "$LOGDIR/run.log"; }
W(){ cygpath -m "$1"; }
xil(){ local tool="$1"; shift; cmd //c "$(cygpath -w "$VB/$tool.bat") $*"; }
vivado_batch(){ local tcl="$1"; shift; cmd //c "$(cygpath -w "$VB/vivado.bat") -mode batch -nojournal -nolog -source $(cygpath -w "$tcl") -tclargs $*"; }

# 1) implementação
if [[ -s "$RUN/aes_timesim.v" && -s "$RUN/aes_timesim.sdf" && -s "$RUN/routed.dcp" ]]; then log "impl: já existe"
else
  log "impl..."; mkdir -p "$RUN"
  vivado_batch "$HW/vivado/impl_combo.tcl" "$COMBO" "$(W "$HW")" "$(W "$RUN")" > "$LOGDIR/${COMBO}_impl.log" 2>&1
  if [[ ! -s "$RUN/aes_timesim.v" ]]; then log "FALHA impl"; echo "$COMBO N=$N FALHA_IMPL" >> "$STATUS"; exit 1; fi
  log "impl ok"
fi
[[ "$N" == "0" ]] && exit 0   # só implementação

# 2) simulação temporizada
mkdir -p "$SIM/saif"; cd "$SIM"
if [[ "$INI" == "0" && "$N" -le 5000 ]]; then head -n "$N" "$HW/vivado/pts_5000.hex" > pts.hex
else tail -n +$((INI+1)) "$ROOT/pts_100000.hex" | head -n "$N" > pts.hex; fi
if [[ $(wc -l < pts.hex) -ne "$N" ]]; then log "FALHA: pts.hex com $(wc -l < pts.hex) linhas, esperado $N"; echo "$COMBO $ROT FALHA_PTS" >> "$STATUS"; exit 1; fi
sed "s/parameter NENC = 20/parameter NENC = $N/" "$HW/vivado/tb_timing.v" > tb_timing.v
if [[ -s power.csv && $(wc -l < power.csv) -gt $((N-1)) ]] && ! grep -q NA power.csv; then log "power.csv completo, pulando"
else
 if [[ -s states_timing.txt ]] && grep -q WINDOWS_DONE xsim.log 2>/dev/null; then
  log "xsim já feito (WINDOWS_DONE no xsim.log; rodado à mão com xsim_pedaco.tcl), indo para a conferência e a potência"
 else
  log "xsim..."
  if [[ "${XSIM_VIVADO:-0}" != "1" ]]; then
   xil xvlog --incr --relax "$(cygpath -w "$RUN/aes_timesim.v")" tb_timing.v "$GLBL" > xvlog.log 2>&1
   xil xelab -debug typical -L simprims_ver -L unisims_ver tb_timing glbl -s tbsim > xelab.log 2>&1
  fi
  cat > run_windows.tcl <<TCL
set objs [get_objects -r /tb_timing/dut/*]
set wins [split "$WINS" ,]
run 205 ns
for {set i 0} {\$i < [expr {$N-1}]} {incr i} {
  for {set k 0} {\$k < 12} {incr k} {
    if {[lsearch -exact \$wins \$k] >= 0} {
      open_saif saif/e\${i}_w\${k}.saif
      log_saif \$objs
      run 10 ns
      close_saif
    } else {
      run 10 ns
    }
  }
}
puts "WINDOWS_DONE"
quit
TCL
  # o xsim às vezes não consegue iniciar o executável recém-compilado ("child exe not found", provavelmente o
  # antivírus); repetir com o mesmo executável nem sempre basta, então elabora de novo com outro nome de snapshot
  # XSIM_VIVADO=1: o xsim é lançado pelo Vivado (batch), com MAXTENT tentativas (padrão 20); o lançamento direto
  # pelo bash foi bloqueado pelo Smart App Control em todos os pedaços 2 a 4 da rodada de a2b1 e a0b1.
  if [[ "${XSIM_VIVADO:-0}" == "1" ]]; then
   log "xsim pelo Vivado (batch), até ${MAXTENT:-20} tentativas contra o bloqueio do Windows"
   vivado_batch "$HW/vivado/xsim_pedaco_batch.tcl" "$(W "$SIM")" "$COMBO" "${MAXTENT:-20}" > "$LOGDIR/${COMBO}_${N}_o${INI}_xsim_vivado.log" 2>&1
  else
  snap=tbsim
  for tent in 1 2 3 4; do
    xil xsim $snap -tclbatch run_windows.tcl > xsim.log 2>&1
    grep -q "Failed to launch child process" xsim.log || break
    snap="tbsim_r$tent"
    log "xsim não iniciou (tentativa $tent); elaborando de novo como $snap em 30 s"; sleep 30
    xil xelab -debug typical -L simprims_ver -L unisims_ver tb_timing glbl -s $snap > "xelab_$snap.log" 2>&1
  done
  fi
  if ! grep -q WINDOWS_DONE xsim.log; then log "FALHA xsim"; echo "$COMBO $ROT FALHA_XSIM" >> "$STATUS"; exit 1; fi
 fi
  # 3) conferência dos estados
  "$PY" "$HW/conferir_estados.py" states_timing.txt pts.hex > estados.txt 2>&1
  log "estados: $(tail -n 1 estados.txt)"
  # 4) potência por janela
  log "potência..."
  vivado_batch "$HW/vivado/power_windows_sel.tcl" "$(W "$RUN")" $((N-1)) "${WINS//,/_}" "$(W "$SIM/saif")" "$(W "$SIM/power.csv")" > "$LOGDIR/${COMBO}_${N}_power.log" 2>&1
  if ! grep -q POWER_DONE "$LOGDIR/${COMBO}_${N}_power.log"; then log "FALHA potência"; echo "$COMBO $ROT FALHA_POTENCIA" >> "$STATUS"; exit 1; fi
  log "$(grep POWER_DONE "$LOGDIR/${COMBO}_${N}_power.log")"
  rm -rf "$SIM/saif" "$SIM/xsim.dir" "$SIM"/*.wdb
fi

# 5) cópia para o repositório (só a rodada completa)
if [[ "$N" == "5000" && "$INI" == "0" ]]; then
  DEST="$CODIGO/dados/vivado_2026_2/$COMBO"; mkdir -p "$DEST"
  cp "$SIM/power.csv" "$SIM/pts.hex" "$SIM/estados.txt" "$DEST/"
  cp "$RUN/utilization.rpt" "$RUN/timing.rpt" "$RUN/power_vectorless.rpt" "$DEST/"
fi
echo "$COMBO $ROT OK" >> "$STATUS"; log "concluída"
