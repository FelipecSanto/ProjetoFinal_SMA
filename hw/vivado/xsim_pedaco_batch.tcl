# Roda a simulação temporizada (xsim) de um pedaço pelo Vivado em modo batch, com o laço de tentativas do
# xsim_pedaco.tcl (cada tentativa elabora um snapshot novo, que é o que muda a decisão do Smart App Control).
# Usado pelo run_combo.sh quando XSIM_VIVADO=1:
#   vivado -mode batch -nojournal -nolog -source xsim_pedaco_batch.tcl -tclargs <pasta do pedaço> <combo> [tentativas]
set D [lindex $argv 0]
set C [lindex $argv 1]
if {[llength $argv] > 2} { set MAXTENT [lindex $argv 2] }
source [file join [file dirname [info script]] xsim_pedaco.tcl]
