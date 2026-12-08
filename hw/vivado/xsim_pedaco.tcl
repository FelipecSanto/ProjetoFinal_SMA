# Roda SÓ a simulação temporizada (xsim) de um pedaço da rodada longa, de dentro do Vivado (Tcl Console da interface
# ou vivado -mode tcl). A conferência dos estados e a potência ficam com hw/vivado/run_combo.sh (ele pula o xsim
# quando o xsim.log já tem WINDOWS_DONE).
#
# No Tcl Console do Vivado:
#     set C a2b1          ;# ou a0b1
#     set OFF 39998       ;# 39998, 59997 ou 79996 (deslocamento do pedaço)
#     source <pasta do repositório>/hw/vivado/xsim_pedaco.tcl
#
# Usa a pasta D:/sma_pf_vivado/sim_${C}_20000_o${OFF}, que o run_combo.sh já preparou (pts.hex, tb_timing.v,
# run_windows.tcl, saif/). Para outra pasta, defina D antes (set D <pasta>); MAXTENT = tentativas (padrão 12).
# O console fica ocupado até o pedaço terminar (≈ 2,5 h); abra uma janela do Vivado por pedaço para rodar em paralelo.
# O Windows (Smart App Control) às vezes não deixa o xsim carregar o xsimk.exe recém-compilado; cada tentativa
# elabora um snapshot novo (tbsim_g<k>), que é o que muda a decisão do Windows.
set ROOT D:/sma_pf_vivado
set BIN D:/Xilinx/2026.2/Vivado/bin
set GLBL D:/Xilinx/2026.2/Vivado/data/verilog/src/glbl.v
if {![info exists MAXTENT]} { set MAXTENT 12 }
if {![info exists D]} {
  set D $ROOT/sim_${C}_20000_o${OFF}
} elseif {![info exists C]} {
  set C [lindex [split [file tail $D] _] 1]       ;# sim_<combo>_... -> <combo>
}
cd $D

proc agora {} { return [clock format [clock seconds] -format "%H:%M:%S"] }
# executa uma ferramenta do Vivado (.bat), manda tudo para um arquivo de log e devolve o código de saída
proc xil {tool log args} {
  global BIN
  set rc [catch {exec cmd /c [file nativename $BIN/$tool.bat] {*}$args >& $log} msg]
  return $rc
}
proc ler {arq} {
  if {![file exists $arq]} { return "" }
  set f [open $arq r]; set x [read $f]; close $f
  return $x
}

puts "[agora] $D: compilando"
xil xvlog xvlog.log --incr --relax $ROOT/runs/$C/aes_timesim.v tb_timing.v $GLBL
set ok 0
for {set k 0} {$k < $MAXTENT && !$ok} {incr k} {
  set snap tbsim_g$k
  puts "[agora] tentativa [expr {$k+1}]/$MAXTENT: elaborando $snap"
  xil xelab xelab_$snap.log -debug typical -L simprims_ver -L unisims_ver tb_timing glbl -s $snap
  puts "[agora] simulando $snap (escreve em xsim.log; os estados vão para states_timing.txt)"
  xil xsim xsim.log $snap -tclbatch run_windows.tcl
  set x [ler xsim.log]
  if {[string first WINDOWS_DONE $x] >= 0} {
    set ok 1
  } elseif {[string first "Failed to launch child process" $x] >= 0} {
    puts "[agora] bloqueado pelo Windows (child exe not found); nova tentativa em 30 s"
    after 30000
  } else {
    puts "[agora] xsim terminou sem WINDOWS_DONE; últimas linhas do xsim.log:"
    puts [string range $x end-1200 end]
    break
  }
}
if {$ok} { puts "[agora] XSIM_OK $D" } else { puts "[agora] XSIM_FALHOU $D" }
