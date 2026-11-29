# Cópia do power_windows_sel.tcl do Jean; só muda o caminho do checkpoint (passado como argumento).
# Uso: vivado -mode batch -source power_windows_sel.tcl -tclargs <pasta do run> <n_enc> <janelas com _> <saifdir> <saida.csv>
lassign $argv rundir nenc wins saifdir outcsv
open_checkpoint $rundir/routed.dcp
create_clock -period 10.0 -name clk [get_ports clk]
set wl [split $wins _]
set fo [open $outcsv w]
puts $fo "enc,win,vccint_dyn_A,vccint_total_A,vccbram_dyn_A"
set tmp $saifdir/../_tmp_power.xml
set t0 [clock milliseconds]
set cnt 0
for {set i 0} {$i < $nenc} {incr i} {
  foreach k $wl {
    reset_switching_activity -all
    read_saif -quiet -strip_path tb_timing/dut $saifdir/e${i}_w${k}.saif
    report_power -quiet -format xml -file $tmp
    set fh [open $tmp r]; set x [read $fh]; close $fh
    set tot NA; set dyn NA; set bdyn NA   ;# guarda: se o XML mudar de formato, sai NA em vez do valor anterior
    regexp {contents="Vccint".*?contents="[0-9.]+".*?contents="([0-9.]+)".*?contents="([0-9.]+)"} $x -> tot dyn
    regexp {contents="Vccbram".*?contents="[0-9.]+".*?contents="[0-9.]+".*?contents="([0-9.]+)"} $x -> bdyn
    puts $fo "$i,$k,$dyn,$tot,$bdyn"
    file delete $saifdir/e${i}_w${k}.saif
    incr cnt
    if {$cnt % 200 == 0} { flush $fo }
  }
}
close $fo
puts "POWER_DONE $cnt janelas em [expr {([clock milliseconds]-$t0)/1000.0}] s"
