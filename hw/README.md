# Hardware: setores, módulos e o fluxo no Vivado 2026.2

Tudo aqui é cópia ou derivação do VHDL e dos scripts do Jean (`SMA_PF\PI\simulacao\`). Os originais
dele não foram editados. Nada foi medido em placa: a corrente é a estimativa do Vivado a partir da
atividade da simulação temporizada.

## Setores

O AES do Jean (`vhdl/aes_iter.vhd`) é iterativo, com uma rodada por ciclo: carga (`state_r <= pt xor key`)
e 10 rodadas (`state_r <= MixColumns(ShiftRows(SubBytes(state_r))) xor k_r`), com a chave da rodada
calculada na hora (`rk_r`, 4 S-boxes). As 4 hipóteses de vazamento do Jean apontam para duas partes:

| Setor | Parte do AES | Hipóteses que respondem a ele | Por quê |
|---|---|---|---|
| A | as 20 S-boxes (16 do SubBytes e 4 da expansão de chave, a mesma tabela) | `sbox_load`, `sbox_last` | na base e na quick a chave sai pela saída da S-box (BRAM) |
| B | registrador de estado + AddRoundKey | `reg_load`, `reg_last` | quando a S-box vai para LUTs (nobram), a chave sai pela transição do registrador |

A expansão de chave e o MixColumns não viraram setores. Com a chave fixa, a expansão de chave faz a
mesma atividade em toda cifragem e não muda o CPA. Nenhuma hipótese aponta para o MixColumns.

## Módulos (2 ou 3 por setor, funcionalmente equivalentes, estruturalmente diferentes, sem mascaramento)

| Módulo | Arquivos | O que muda |
|---|---|---|
| A0 | `aes_sbox_pkg.vhd` + `aes_pkg.vhd` (do Jean) | tabela; o Vivado põe em BRAM |
| A1 | os mesmos, com `synth_design -max_bram 0` | tabela em LUTs (a "nobram" do Jean) |
| A2 | `aes_pkg_a2.vhd` (gerado por `gerar_sbox_composta.py`) | S-box calculada: inversão em GF((2⁴)²), lógica pura |
| B0 | `aes_iter.vhd` (do Jean) | registrador depois da AddRoundKey |
| B1 | `aes_iter_b1.vhd` | registrador antes da AddRoundKey (guarda s xor k; carrega pt) |
| B2 | `aes_iter_b2.vhd` | ping-pong: dois registradores que se alternam (s(r-2) -> s(r)) |

Todos mantêm uma rodada por ciclo, então o testbench, as janelas 1 e 11 e o CPA do Jean valem sem
mudança. Ficaram de fora, por mudarem o número de ciclos por cifragem (exigiriam outro testbench e
outras janelas): S-box com saída registrada e pré-carga ou zeramento do registrador entre rodadas.

**Achado: os setores não são independentes no FPGA.** O Vivado só põe a S-box em BRAM quando um
registrador alimenta direto o endereço dela. Com B1 (XOR antes da S-box) ou B2 (mux antes da S-box), as
S-boxes do SubBytes vão para LUTs e só as 4 da expansão de chave ficam em BRAM (1 tile). Então "A0" com
B1 ou B2 é, na prática, um híbrido. Os traços confirmam: a0b2 se parece com a1b0 (correlação 0,88 na
janela 1 e 0,85 na 11) e a0b1 com a1b1 (0,87 e 0,78). Ou seja, trocar B0 por B2 muda o vazamento
principalmente porque a S-box sai da BRAM; e, com B1 no lugar, A0 e A1 quase se confundem. As 9
combinações foram medidas, então o ambiente usa o traço real de cada uma e o acoplamento entra nas
avaliações. A matriz completa está em `resultados/catalogo_setores.md`.

**Custo de corrente da A2.** A S-box em corpo composto comuta muito mais: corrente média ≈ 159 mA na
janela 1 (a base tem ≈ 55 mA) e desvio 5 vezes maior. É esse ruído que esconde o sinal (vaza menos), e é
um custo de energia: a utilidade do Setor usa a corrente média relativa como custo de operação (3,3 vezes
a da base com A2; ≈ 1,3 com A1 ou B1).

**Área com reconfiguração parcial.** No DFX, a região reconfigurável (Pblock) de cada setor tem tamanho fixo e
precisa caber cada módulo do catálogo, ou seja, o maior; a lógica estática não pode ser posta dentro dela
(AMD UG909, "Create a Floorplan for the Reconfigurable Region": "Each RP is required to have a Pblock to define
the physical resources available for the RM", "The resource usage of the largest RM needs to be taken into
consideration when defining the Pblock", tamanho e fronteiras "must remain fixed", EXCLUDE_PLACEMENT
automático). Então o SMA reserva a área da A2 e da B1 de qualquer jeito, mais o controlador da ICAP e o
armazenamento dos bitstreams; a área por módulo da tabela abaixo não é um custo que mude com o módulo ativo.

**Vazamento das combinações (CPA do Jean, 30 ordens das 4.999 cifragens).** Cifragens até a chave
inteira, mediana: a0b0 750, a1b0 450, a0b2 600, a1b2 550, a2b0 2.875, a1b1 4.050 (28/30); a0b1 quebra só
em 7 de 30 ordens até 4.950; a2b1 e a2b2 não quebram em nenhuma. O catálogo por setor ficou A = {A0, A1,
A2} e B = {B0, B1}; a B2 ficou de fora (correlação 0,81 com a B1 na janela 1). Tabelas e matriz de
correlação em `resultados/catalogo_setores.md`.

## Fluxo

1. `bash hw/fase0/comportamental.sh 200` — simulação comportamental (xsim) das 6 combinações de RTL com o
   `tb_aes.vhd` do Jean: confere os estados de todos os ciclos contra o modelo Python e o vetor do
   FIPS-197 (apêndice C.1). Resultado: as 6 passaram (200 cifragens cada).
2. `bash hw/vivado/run_combo.sh <combo> 0` — só a implementação (XC7Z020, fora de contexto, 10 ns,
   place/route Default), com relatórios de área, tempo e potência sem vetores.
3. `bash hw/vivado/run_all.sh 3` — as 9 combinações, 3 em paralelo, cada uma com: simulação temporizada
   de 5.000 cifragens (mesma chave e mesmos textos do Jean, `pts_5000.hex`), conferência dos estados,
   potência por janela (`power_windows_sel.tcl` do Jean) e cópia para `dados/vivado_2026_2/<combo>/`.
   Retomável. Trabalho em `D:\sma_pf_vivado` (os SAIF temporários ocupam ≈ 2 GB por combinação).
4. `python -m sma_fpga.catalogo_setores` — catálogo por setor e tabelas (ver o README principal), ≈ 3 min.

Diferenças em relação ao fluxo do Jean: caminhos do Vivado 2026.2; o combo é parâmetro; o script de
potência grava `NA` se o XML do relatório mudar de formato (em vez de repetir o valor anterior); o xsim
é relançado se não iniciar.

Sobre o xsim: algumas vezes ele não conseguiu iniciar o executável recém-compilado ("Simulation engine
failed to start: Failed to launch child process (child exe not found)", com o `xsimk.exe` presente;
provavelmente o antivírus). Repetir com o mesmo executável nem sempre bastou (a a2b1 falhou 3 vezes
seguidas); elaborar de novo com outro nome de snapshot resolveu, e é o que o `run_combo.sh` faz agora.
Na Fase 0 e na a2b2 isso aconteceu uma vez cada; a a2b1 foi relançada à mão com o script corrigido e
rodou. As 9 combinações terminaram em 27/11/2026 (≈ 4,5 h, 3 em paralelo), todas com os estados iguais ao
modelo Python em todos os ciclos, o vetor do FIPS-197 C.1 certo e 9.998 janelas de potência sem NA.

## Implementação (Vivado 2026.2)

| Combinação | LUTs | FFs | F7 / F8 | BRAM (tiles) | WNS a 100 MHz (ns) |
|---|---|---|---|---|---|
| a0b0 (= base) | 748 | 278 | 32 / 16 | 4,5 | 1,926 |
| a1b0 (= nobram) | 1.251 | 422 | 320 / 160 | 0 | 3,288 |
| a2b0 | 1.593 | 262 | 0 / 0 | 0 | 0,280 |
| a0b1 | 1.244 | 270 | 124 / 8 | 1 | 3,163 |
| a0b2 | 1.589 | 399 | 44 / 8 | 1 | 2,316 |
| a1b1 | 1.315 | 294 | 172 / 32 | 0 | 3,220 |
| a1b2 | 1.713 | 423 | 88 / 32 | 0 | 2,268 |
| a2b1 | 1.594 | 262 | 0 / 0 | 0 | 0,313 |
| a2b2 | 2.035 | 391 | 0 / 0 | 0 | 0,136 |

- A área de a0b0 e a1b0 é idêntica à da base e da nobram no 2025.2.
- A2 não virou tabela (nenhum F7/F8): a S-box ficou em lógica.
- Todas fecham o tempo a 100 MHz; as com A2 têm pouca folga.

## Tempo das rodadas nesta máquina

Teste com 200 cifragens (a0b0): xsim ≈ 0,4 s por cifragem; potência ≈ 0,25 s por janela (2 janelas por
cifragem). Uma combinação de 5.000 cifragens leva de 75 a 100 min sozinha; as 9, 3 por vez, ≈ 4 a 4,5 h.
O `HANDOFF_VIVADO.md` dizia ≈ 40 min por variante, mas o log da rodada noturna do Jean mostra ≈ 65 min
(xsim 32 min + potência 32 a 49 min).
