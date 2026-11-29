# Implementa uma combinação de módulos (setor A x setor B) do AES iterativo do Jean.
# Mesmo fluxo do impl_variant.tcl do Jean (XC7Z020, fora de contexto, clock de 10 ns, place/route Default,
# sem phys_opt); só os fontes e a opção de síntese mudam com o combo.
# Uso: vivado -mode batch -source impl_combo.tcl -tclargs <combo: a0b0..a2b2> <pasta hw> <pasta de saída>
#   setor A (S-box): a0 = tabela (BRAM quando possível), a1 = tabela com -max_bram 0 (LUT), a2 = corpo composto
#   setor B (registrador + AddRoundKey): b0 = do Jean, b1 = registrador antes da AddRoundKey, b2 = ping-pong
lassign $argv combo hw out
set a [string range $combo 0 1]
set b [string range $combo 2 3]
file mkdir $out
if {$a eq "a2"} {
  read_vhdl -vhdl2008 $hw/vhdl/aes_pkg_a2.vhd
} else {
  read_vhdl -vhdl2008 $hw/vhdl/aes_sbox_pkg.vhd
  read_vhdl -vhdl2008 $hw/vhdl/aes_pkg.vhd
}
switch $b {
  b0 { read_vhdl -vhdl2008 $hw/vhdl/aes_iter.vhd }
  b1 { read_vhdl -vhdl2008 $hw/vhdl/aes_iter_b1.vhd }
  b2 { read_vhdl -vhdl2008 $hw/vhdl/aes_iter_b2.vhd }
  default { error "combo inválido: $combo" }
}
if {$a eq "a1"} {
  synth_design -top aes_iter -part xc7z020clg400-1 -mode out_of_context -max_bram 0
} else {
  synth_design -top aes_iter -part xc7z020clg400-1 -mode out_of_context
}
create_clock -period 10.0 -name clk [get_ports clk]
opt_design
place_design -directive Default
route_design -directive Default
report_utilization -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_power -file $out/power_vectorless.rpt
write_checkpoint -force $out/routed.dcp
write_sdf -mode timesim -force $out/aes_timesim.sdf
write_verilog -mode timesim -sdf_anno true -sdf_file $out/aes_timesim.sdf -force $out/aes_timesim.v
puts "IMPL_DONE $combo"
