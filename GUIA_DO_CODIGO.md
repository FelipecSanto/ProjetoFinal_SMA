# Guia do código

Este guia explica o repositório inteiro: o que é cada pasta e cada arquivo e como os conceitos do projeto (setores,
módulos, CPA, Trigger, Escolha, Setor, ICAP, níveis de avaliação, centrais de referência) aparecem no código. Cada
conceito tem link para o arquivo e a linha onde ele está implementado.

O [README.md](README.md) é o resumo: como instalar e rodar, as tabelas de resultados e as limitações. Este guia é o
mapa para quem vai ler, mudar ou citar o código.

Sumário:

1. [O projeto em uma página](#1-o-projeto-em-uma-página)
2. [Mapa do repositório](#2-mapa-do-repositório)
3. [Do hardware aos dados](#3-do-hardware-aos-dados)
4. [O ambiente simulado](#4-o-ambiente-simulado)
5. [O atacante e os dois níveis de avaliação](#5-o-atacante-e-os-dois-níveis-de-avaliação)
6. [Os agentes](#6-os-agentes)
7. [O SMA em MASPY e o motor em Python puro](#7-o-sma-em-maspy-e-o-motor-em-python-puro)
8. [Linhas de base e controladores centrais](#8-linhas-de-base-e-controladores-centrais)
9. [A avaliação: blocos, métricas e critérios](#9-a-avaliação-blocos-métricas-e-critérios)
10. [Arquivo por arquivo](#10-arquivo-por-arquivo)
11. [Os testes](#11-os-testes)
12. [Como reproduzir](#12-como-reproduzir)
13. [Limitações que aparecem no código](#13-limitações-que-aparecem-no-código)
14. [Glossário](#14-glossário)

---

## 1. O projeto em uma página

**O problema.** Um AES-128 em FPGA vaza informação pelo consumo de energia. Um atacante que registra o consumo de
muitas cifragens (os **traços**) e aplica a análise de potência por correlação (**CPA**) descobre a chave. A defesa
estudada é a **reconfiguração parcial dinâmica (DPR)**: o AES é dividido em **setores**, e cada setor pode ser
trocado, durante a execução, por outro **módulo** com a mesma função, mas com outra estrutura e outro consumo. A
troca é feita pela **ICAP**, a porta interna de configuração da FPGA, que faz uma troca por vez e leva tempo.

**O sistema multiagente (SMA).** Três tipos de agente decidem **quando**, **onde** e **para qual módulo** trocar:

| Agente | Tipo | Pergunta que responde | Onde está a decisão |
|---|---|---|---|
| Trigger | baseado em objetivos | **quando** trocar: prevê se o atacante vai alcançar o limite de traços | [`LogicaTrigger`](sma_fpga/logica.py#L166) e [`LogicaTriggerSombra`](sma_fpga/logica.py#L222) |
| Escolha | baseado em utilidade | **qual setor** trocar e **em que ordem**, já que a ICAP faz uma troca por vez | [`LogicaEscolha`](sma_fpga/logica.py#L283) |
| Setor (um por setor) | baseado em utilidade | **para qual módulo** o seu setor deve ir | [`LogicaSetor`](sma_fpga/logica.py#L90) |

**O ambiente.** Nada aqui roda em placa. O consumo de cada cifragem é a estimativa do Vivado, a partir da simulação
temporizada do circuito ([seção 3](#3-do-hardware-aos-dados)). O ambiente simulado ([seção 4](#4-o-ambiente-simulado))
junta esses traços, a ICAP, o orçamento de trocas e um **atacante** que fica dentro do ambiente e serve de **juiz**: é
ele que diz quando a chave foi descoberta ([seção 5](#5-o-atacante-e-os-dois-níveis-de-avaliação)). Os agentes nunca
leem o estado desse atacante.

**O fluxo completo:**

```
VHDL dos módulos (hw/vhdl) ──Vivado 2026.2──▶ power.csv de cada combinação (dados/vivado_2026_2)
        │                                              │
        │                                              ▼
        │                          catálogo por setor (catalogo_setores.py ▶ dados/catalogo_setores.csv)
        │                          calibração do juiz e da sombra (niveis.py --calibrar ▶ dados/calibracao_2026.json)
        │                                              │
        ▼                                              ▼
 conferência dos estados                 ambiente simulado + atacante (simulador.py, ambiente_cpa.py, ambiente_limite.py)
 (hw/conferir_estados.py)                              │
                                                       ▼
                         agentes (logica.py) rodando em MASPY (agentes_maspy.py) ou no motor puro (motor.py)
                                                       │
                                                       ▼
                 avaliação contra linhas de base e centrais (niveis.py ▶ resultados/niveis/2026/resumo.md)
```

**As perguntas de pesquisa e onde são respondidas:**

| QP | Pergunta | Bloco da avaliação |
|---|---|---|
| QP1 | Em que condições o SMA compensa, em relação a estratégias simples? | `n1`, `n2` e `troca` em [`niveis.py`](sma_fpga/niveis.py#L381) |
| QP2 | O catálogo precisa de módulos realmente diferentes? | `qp2` em [`niveis.py`](sma_fpga/niveis.py#L409) e o critério de diversidade em [`catalogo_setores.py`](sma_fpga/catalogo_setores.py#L146) |
| QP3 | SMA descentralizado × controlador central, com N = 2, 4 e 8 setores | `qp3` em [`niveis.py`](sma_fpga/niveis.py#L428) |

---

## 2. Mapa do repositório

```
.
├── README.md                 resumo: instalar, rodar, resultados, limitações
├── GUIA_DO_CODIGO.md         este guia
├── requirements.txt          versões fixadas (inclui maspy-ml==2026.11.12)
├── pytest.ini                pytest procura os testes em tests/
├── .gitignore, .gitattributes
├── sma_fpga/                 o pacote Python: ambiente, atacante, agentes, avaliação
│   └── externo/              modelo do AES em Python (código do Jean, sem alterações)
├── tests/                    97 testes (pytest)
├── ferramentas/              rodadas longas com CPA real (100 mil cifragens), custos e sensibilidade
├── hw/                       hardware: VHDL dos módulos, scripts do Vivado e da simulação
│   ├── vhdl/                 o AES iterativo e os módulos A2, B1, B2
│   ├── vivado/               scripts de implementação, simulação temporizada e potência
│   └── fase0/                simulação comportamental de conferência
├── dados/                    tudo o que o Vivado gerou e os catálogos e calibrações derivados
│   ├── vivado_2026_2/        as 9 combinações (a0b0 … a2b2), Vivado 2026.2
│   └── vivado_2025_2/        as variantes do circuito inteiro do Jean (base, explore, quick, nobram), Vivado 2025.2
└── resultados/               saídas das avaliações (tabelas .md, CSV de cada execução, gráficos)
    ├── niveis/2026/          a avaliação principal (níveis 1 e 2)
    ├── niveis/2025/          a mesma avaliação com os dados do circuito inteiro
    ├── experimentos/         o modelo antigo de contagem (histórico)
    └── premissa_invalidacao/ o teste da premissa de invalidação (histórico)
```

O código Python está em português, com os nomes do PEAS da proposta (`sinal`, `melhor_troca`, `trocarmodulo`,
`estado_atual`, `potencia`). Toda grandeza que não vem de dado medido está marcada no código como **SUPOSIÇÃO** ou
**PROJEÇÃO** (por exemplo, em [`Config`](sma_fpga/simulador.py#L23)).

---

## 3. Do hardware aos dados

### 3.1 O AES do Jean e os dois setores

O AES-128 de referência é o do Jean: [`hw/vhdl/aes_iter.vhd`](hw/vhdl/aes_iter.vhd). Ele é **iterativo**, com uma
rodada por ciclo: no ciclo 0, carrega `state_r <= pt xor key`; nos ciclos 1 a 10, calcula uma rodada por ciclo. A chave
de cada rodada é calculada na hora. As funções do AES (SubBytes, ShiftRows, MixColumns, expansão de chave) estão no
pacote [`hw/vhdl/aes_pkg.vhd`](hw/vhdl/aes_pkg.vhd), e a tabela da S-box em
[`hw/vhdl/aes_sbox_pkg.vhd`](hw/vhdl/aes_sbox_pkg.vhd).

As 4 hipóteses de vazamento do CPA do Jean apontam para duas partes do circuito. Essas partes viraram os dois
**setores reais**:

| Setor | Parte do AES | Hipóteses que respondem a ele |
|---|---|---|
| A | as S-boxes (16 do SubBytes e 4 da expansão de chave) | `sbox_load`, `sbox_last` |
| B | o registrador de estado + a AddRoundKey | `reg_load`, `reg_last` |

No código, essa associação está em [`hipoteses_por_papel`](sma_fpga/logica.py#L210). O Trigger sombra a usa para
saber de qual setor é cada hipótese.

### 3.2 Os módulos de cada setor

Cada módulo tem a mesma função que os outros do seu setor, com estrutura diferente e sem mascaramento:

| Módulo | Arquivo | O que muda |
|---|---|---|
| A0 | `aes_sbox_pkg.vhd` + `aes_pkg.vhd` | S-box em tabela; o Vivado a põe em BRAM |
| A1 | os mesmos, sintetizados com `-max_bram 0` | S-box em tabela, em LUTs (a "nobram" do Jean) |
| A2 | [`aes_pkg_a2.vhd`](hw/vhdl/aes_pkg_a2.vhd) | S-box **calculada**: inversão em GF((2⁴)²), lógica pura, sem tabela |
| B0 | [`aes_iter.vhd`](hw/vhdl/aes_iter.vhd) | registrador depois da AddRoundKey (o original do Jean) |
| B1 | [`aes_iter_b1.vhd`](hw/vhdl/aes_iter_b1.vhd) | registrador **antes** da AddRoundKey: guarda `s xor k` e a AddRoundKey vira lógica na entrada da S-box |
| B2 | [`aes_iter_b2.vhd`](hw/vhdl/aes_iter_b2.vhd) | dois registradores em **ping-pong**, que se alternam |

O pacote da A2 é gerado por [`hw/gerar_sbox_composta.py`](hw/gerar_sbox_composta.py). O script constrói a S-box em
corpo composto, confere as 256 entradas contra a S-box de referência e só então grava o VHDL. Todos os módulos mantêm
uma rodada por ciclo, então o testbench, as janelas de potência e o CPA do Jean valem sem mudança.

No Python, os nomes dos módulos e dos setores estão em [`CATALOGOS_SETORES`](sma_fpga/catalogo.py#L18), e a descrição
de cada um em [`DESCRICAO`](sma_fpga/catalogo_setores.py#L39).

**Combinação** é o AES inteiro com um módulo em cada setor. O nome junta os dois módulos: `a1b0` é A1 no setor A e B0
no setor B (função [`nome_config`](sma_fpga/tracos.py#L85)). As 9 combinações foram simuladas. Um módulo isolado é
medido como a combinação com o outro setor no módulo 0 (A2 = `a2b0`, B1 = `a0b1`), como mostra
[`SETORES`](sma_fpga/catalogo_setores.py#L38).

### 3.3 O fluxo no Vivado

Os scripts estão em [`hw/vivado/`](hw/vivado) e o passo a passo em [`hw/README.md`](hw/README.md):

1. [`hw/fase0/comportamental.sh`](hw/fase0/comportamental.sh): simulação comportamental (xsim) de cada RTL com o
   testbench do Jean ([`tb_aes.vhd`](hw/vhdl/tb_aes.vhd)). Confere os estados de todos os ciclos contra o modelo
   Python e o vetor do FIPS-197.
2. [`hw/vivado/impl_combo.tcl`](hw/vivado/impl_combo.tcl): implementa uma combinação (XC7Z020, fora de contexto,
   10 ns), com relatórios de área, tempo e potência.
3. [`hw/vivado/run_combo.sh`](hw/vivado/run_combo.sh): para uma combinação, faz a implementação, a simulação temporizada
   de 5.000 cifragens ([`tb_timing.v`](hw/vivado/tb_timing.v), textos em [`pts_5000.hex`](hw/vivado/pts_5000.hex)),
   a conferência dos estados, a potência por janela ([`power_windows_sel.tcl`](hw/vivado/power_windows_sel.tcl)) e a
   cópia para `dados/vivado_2026_2/<combinação>/`.
4. [`hw/vivado/run_all.sh`](hw/vivado/run_all.sh): roda as 9 combinações de [`combos.conf`](hw/vivado/combos.conf),
   3 em paralelo.
5. **Rodada longa (até 100.000 cifragens).** [`hw/vivado/run_longo.sh`](hw/vivado/run_longo.sh) chama o `run_combo.sh`
   em pedaços de 20.000 textos (o 4º argumento é o deslocamento do pedaço), e
   [`ferramentas/juntar_pedacos.py`](ferramentas/juntar_pedacos.py) junta os pedaços num banco de 99.995 traços por
   combinação. Os textos vêm de `pts_100000.hex`, gerado com o mesmo gerador do Jean (semente 2026), na pasta de
   trabalho. Se o Windows (Smart App Control) bloquear o executável do xsim,
   [`xsim_pedaco.tcl`](hw/vivado/xsim_pedaco.tcl) roda a simulação de um pedaço de dentro do Vivado, e
   [`xsim_pedaco_batch.tcl`](hw/vivado/xsim_pedaco_batch.tcl) faz o mesmo em modo batch (`XSIM_VIVADO=1` no
   `run_combo.sh`). Os traços longos de a0b0, a1b0, a0b1 e a1b1 estão em `dados/vivado_2026_2_longo/`, comprimidos;
   [`ferramentas/montar_banco_longo.py`](ferramentas/montar_banco_longo.py) os descomprime num banco, sem o Vivado.
   Os do a2b1 não estão no repositório.

[`hw/conferir_estados.py`](hw/conferir_estados.py) confere os estados gravados pelos testbenches contra o modelo
Python. Os arquivos terminados em `_jean` ([`run_overnight_jean.sh`](hw/vivado/run_overnight_jean.sh),
[`impl_variant_jean.tcl`](hw/vivado/impl_variant_jean.tcl),
[`power_windows_sel_jean.tcl`](hw/vivado/power_windows_sel_jean.tcl),
[`gen_sbox_vhdl_jean.py`](hw/gen_sbox_vhdl_jean.py)) são cópias dos scripts originais do Jean. Eles documentam como
foram gerados os dados de 2025 (`dados/vivado_2025_2`).

> Os scripts de `hw/` têm caminhos da máquina em que rodaram: o Vivado em `D:/Xilinx/2026.2`, a pasta de trabalho
> `D:/sma_pf_vivado` e o Python em `../.venv`. Os do Jean usam `C:/Users/<usuario>/...`. Ajuste esses caminhos antes
> de rodar. Uma combinação de 5.000 cifragens leva de 75 a 100 min.

### 3.4 Traços, janelas e hipóteses

Para cada combinação, `power.csv` tem uma linha por (cifragem, janela), com a corrente dinâmica estimada pelo Vivado.
Duas janelas importam:
- **janela 1**: a carga (`pt xor key`), usada pelas hipóteses `*_load`;
- **janela 11**: a última rodada, usada pelas hipóteses `*_last`.

[`ler_potencia`](sma_fpga/tracos.py#L29) lê essas duas janelas, e
[`JANELA_DA_HIPOTESE`](sma_fpga/tracos.py#L25) diz qual janela cada hipótese usa.

Todas as combinações usam os mesmos 4.999 textos claros e a mesma chave. Por isso, a cifragem *e* tem o mesmo texto
em todas as combinações, e o traço de *e* sob a combinação *c* é a linha *e* do `power.csv` de *c*. É isso que permite
ao ambiente montar um cenário com trocas usando só traços medidos. A classe
[`BancoTracos`](sma_fpga/tracos.py#L42) guarda esses traços e confere que os `pts.hex` são iguais.

As **4 hipóteses de vazamento** do Jean estão em [`hipoteses`](sma_fpga/catalogo_gerar.py#L57). Para cada byte da
chave e cada um dos 256 palpites, cada hipótese dá um valor previsto de comutação:
- `reg_load`: o registrador na carga;
- `sbox_load`: a saída da S-box na primeira rodada;
- `reg_last`: o registrador na última rodada;
- `sbox_last`: a S-box na última rodada.

[`BancoTracos.H`](sma_fpga/tracos.py#L71) pré-calcula todos esses valores (≈ 82 MB).
[`estatisticas_configs`](sma_fpga/tracos.py#L101) calcula, para cada combinação, o **rho**: a correlação do palpite
certo, por hipótese e por byte. Calcula também a média e o desvio da corrente.

### 3.5 Os catálogos e o limite de traços

O **limite de traços** de um módulo é quantas cifragens o atacante precisa para ter a chave. Há três fontes, escolhidas
por [`_limite`](sma_fpga/logica.py#L81):

| Fonte | O que é | Onde é calculada |
|---|---|---|
| `ttd90` | TTD90 do Jean: o menor N da grade com 90% de acerto da chave inteira | [`catalogo_gerar.analisar`](sma_fpga/catalogo_gerar.py#L109), [`catalogo_setores.ttd_por_hipotese`](sma_fpga/catalogo_setores.py#L49) |
| `n_est` | estimativa pela fórmula gaussiana do Jean a partir do rho | [`n_de_rho`](sma_fpga/catalogo_gerar.py#L80) |
| `q10` | quantil de 10% das cifragens até a chave no CPA real, em 30 ordens, com a configuração fixa | [`catalogo_setores.analisar_configs`](sma_fpga/catalogo_setores.py#L85) |

Os níveis 1 e 2 usam `q10`. No catálogo de 2026, os valores são: A0 e B0 = 600 (é a mesma combinação `a0b0`),
A1 = 300, A2 = 1.895, B1 = 1.645 e B2 = 400.

Cada módulo é uma instância de [`Modulo`](sma_fpga/catalogo.py#L22), lida por
[`carregar_catalogo`](sma_fpga/catalogo.py#L56) de dois CSVs:
- [`dados/catalogo.csv`](dados/catalogo.csv): circuito inteiro, 2025.2, gerado por
  [`catalogo_gerar.py`](sma_fpga/catalogo_gerar.py);
- [`dados/catalogo_setores.csv`](dados/catalogo_setores.csv): por setor, 2026.2, gerado por
  [`catalogo_setores.py`](sma_fpga/catalogo_setores.py).

**Critério de diversidade (QP2).** Na ordem 0, 1, 2, um módulo só entra no catálogo de uso se os traços dele tiverem
correlação ≤ 0,80 com cada módulo já aceito do setor, nas janelas 1 e 11 ([linha 146 de
`catalogo_setores.py`](sma_fpga/catalogo_setores.py#L146), limite em
[`LIMIAR_DIVERSIDADE`](sma_fpga/catalogo_setores.py#L37)). A B2 não passa: tem correlação 0,81 com a B1. Ela fica no
CSV com `fora_do_catalogo = 1`, e [`catalogos_setores`](sma_fpga/catalogo.py#L155) devolve o catálogo de uso
A = {A0, A1, A2} e B = {B0, B1}.

**Custo de operação = corrente, não área.** O campo `custo_oper_rel` do `Modulo` é a corrente média relativa à da base.
Com DFX, a região reconfigurável de cada setor tem o tamanho do maior módulo, qualquer que seja o ativo (UG909). Por
isso, a área não muda com a escolha do módulo e não entra na utilidade do Setor.

---

## 4. O ambiente simulado

### 4.1 O simulador básico

[`sma_fpga/simulador.py`](sma_fpga/simulador.py) é o "mundo": não toma nenhuma decisão. O tempo é discreto: um
**passo** são 50 cifragens (`cifragens_por_passo` em [`Config`](sma_fpga/simulador.py#L23)).

**[`Config`](sma_fpga/simulador.py#L23)** reúne os parâmetros do cenário: número de setores, catálogos, taxa de
cifragens (10.000/s, suposição), tempo de troca (38 ms, projeção), orçamento, tipo de ameaça, tipo de ataque (`contagem`,
`cpa` ou `limite`), tipo de atacante e semente.

**[`passos_reconfig`](sma_fpga/simulador.py#L48)** converte o tempo de troca em passos:
(t_verif + t_reconf) × taxa ÷ 50, arredondado para cima. Com 38 ms, dá 380 cifragens, ou seja, **8 passos = 400
cifragens**. Esse número é a **antecipação** dos Triggers ([seção 6.2](#62-agente-trigger-quando-trocar)).

**[`Simulador.avancar`](sma_fpga/simulador.py#L147)** executa um passo:
1. sorteia a ameaça ([`_passo_ameaca`](sma_fpga/simulador.py#L177)): contínua, ou intermitente por uma cadeia de Markov
   de dois estados (começa com p = 0,02 e para com p = 0,05 por passo);
2. faz as cifragens e atualiza o que o adversário acumulou;
3. avança a ICAP ([`_passo_icap`](sma_fpga/simulador.py#L188)). Durante a troca, **o setor continua rodando o módulo
   antigo**, e só em [`_concluir_troca`](sma_fpga/simulador.py#L201) o módulo novo entra;
4. devolve uma [`Percepcao`](sma_fpga/simulador.py#L85).

**[`Percepcao`](sma_fpga/simulador.py#L85)** é tudo o que o ambiente mostra aos agentes:
- o módulo ativo de cada setor;
- a potência do passo e o número de leituras (uma por cifragem);
- se a ICAP está livre;
- as amostras de potência, por cifragem, com os módulos em que elas foram feitas.

Os agentes nunca recebem mais do que isso.

**[`trocarmodulo`](sma_fpga/simulador.py#L215)** é a ação do PEAS. Primeiro verifica a etiqueta de autenticação do
módulo ([seção 4.4](#44-módulos-autenticados)). Recusa a troca se:
- a ICAP está ocupada;
- o módulo novo é o mesmo que já está ativo;
- falta orçamento.

Se aceita, debita o custo, registra uma [`Troca`](sma_fpga/simulador.py#L71) e ocupa a ICAP por
`passos_reconfig` passos.

**[`configurar_inicial`](sma_fpga/simulador.py#L245)** coloca módulos antes de começar, sem custo e sem ICAP. As
políticas fixas usam isso. Sem configuração inicial, todo setor começa no módulo 0 (A0 + B0).

**Métricas** ([`metricas`](sma_fpga/simulador.py#L253)): número de trocas, **trocas desnecessárias**, orçamento gasto,
latência entre o sinal e a troca, espera pela ICAP, fração do tempo com a ICAP ocupada, recusas por autenticação. Uma
troca é desnecessária quando, ao terminar, o progresso real do atacante ainda estava abaixo de 0,6 do limite, ou seja,
ela podia ter esperado.

### 4.2 O modelo antigo de contagem

Com `ataque="contagem"`, o simulador básico também é o atacante, de forma abstrata: os traços do adversário contra um
setor são as cifragens desde a última troca (`tracos_adv`), e a chave cai quando eles passam do limite do módulo.
Nesse modelo, o que acontece com os traços numa troca é decidido por
[`Aproveitamento`](sma_fpga/catalogo.py#L99):
- `premissa`: a troca invalida os traços, salvo entre módulos idênticos;
- `correlacao`: o atacante aproveita r² dos traços;
- `nenhum`: a troca não invalida nada.

Foi o primeiro modelo do projeto, e ele **supõe** a premissa da proposta. O teste dessa premissa com o CPA real
([`premissa_invalidacao.py`](sma_fpga/premissa_invalidacao.py)) mostrou que ela não vale para um atacante que
normaliza cada trecho. Por isso, a avaliação principal passou a usar o atacante real ([seção 5](#5-o-atacante-e-os-dois-níveis-de-avaliação)).
O modelo antigo continua no código: a demonstração com `--nivel 0` e o executor
[`experimentos.py`](sma_fpga/experimentos.py) o usam, e há testes para ele.

### 4.3 Réplicas: N maior que 2

Só existem 2 setores reais. Para N = 4 e 8 (QP3), os setores formam **núcleos** AES independentes: os setores 0 e 1
formam o núcleo 0, os setores 2 e 3 formam o núcleo 1, e assim por diante. Cada núcleo tem os mesmos módulos medidos e
um atacante que o mede separadamente. A ICAP continua sendo **uma só** para todos
([`Config.catalogos`](sma_fpga/simulador.py#L28), [`SimuladorLimite.config_do_nucleo`](sma_fpga/ambiente_limite.py#L157)).
A chave é comprometida quando algum núcleo é comprometido.

### 4.4 Módulos autenticados

[`sma_fpga/autenticacao.py`](sma_fpga/autenticacao.py) modela o termo "módulos autenticados" do PEAS. Cada módulo do
catálogo tem uma etiqueta HMAC-SHA256 sobre o nome e o bitstream parcial ([`_mac`](sma_fpga/autenticacao.py#L33)).
O nome entra no MAC para que um bitstream válido não possa ser carregado com o nome de outro módulo.
[`catalogo_assinado`](sma_fpga/autenticacao.py#L54) assina o catálogo fechado na montagem, e
[`verificar`](sma_fpga/autenticacao.py#L47) confere a etiqueta antes da ICAP
([`trocarmodulo`](sma_fpga/simulador.py#L225)). Os bitstreams são bytes simulados e a chave é de teste
([`CHAVE_TESTE`](sma_fpga/autenticacao.py#L21)). O tempo de verificar a etiqueta é `Config.t_verif_ms` (padrão 0) e
soma-se ao tempo da troca.

---

## 5. O atacante e os dois níveis de avaliação

### 5.1 O atacante real: CPA do Jean, ingênuo ou normalizador

[`AtacanteCPA`](sma_fpga/atacante.py#L33) é o atacante que fica no ambiente. Ele registra, a cada cifragem, a linha do
`power.csv` da combinação ativa ([`observar`](sma_fpga/atacante.py#L69)). Depois calcula a correlação de Pearson entre
cada hipótese, byte e palpite e a corrente ([`correlacoes`](sma_fpga/atacante.py#L100)). O palpite de cada byte é o
de maior correlação. A chave está comprometida no primeiro passo em que, numa das 4 hipóteses, os 16 palpites estão
certos ([`hipoteses_que_quebram`](sma_fpga/atacante.py#L119)). O cálculo usa somas acumuladas, então a correlação sai
exata sem guardar os traços.

Há duas versões. A diferença está em como cada uma trata um **trecho**, que é uma sequência de cifragens seguidas sob
a mesma combinação:
- **ingênuo**: junta todos os traços e centra pela média geral. É exatamente o CPA do Jean. Quando o módulo muda, o
  degrau no nível de consumo entre os trechos vira ruído e atrapalha o atacante.
- **normalizador**: subtrai a média de cada trecho antes de somar. O degrau desaparece, e os traços de antes da troca
  continuam úteis. Por isso, a troca atrapalha pouco esse atacante.

Com um trecho só, as duas versões são idênticas ao CPA do Jean (há teste).

### 5.2 Nível 1: o CPA real no ambiente

[`SimuladorCPA`](sma_fpga/ambiente_cpa.py#L24) é o **nível 1**, a verdade de referência:
- a cada passo, pega 50 cifragens de uma permutação sorteada pela semente das 4.999 medidas, **sem reaproveitar
  traços**;
- entrega essas cifragens ao `AtacanteCPA` quando a ameaça está ativa ([`avancar`](sma_fpga/ambiente_cpa.py#L76));
- como não reaproveita traços, o cenário dura no máximo 99 passos, ou 4.950 cifragens.

Os agentes recebem nas amostras as mesmas cifragens, com a corrente, porque o Trigger sombra precisa delas.

### 5.3 Nível 2: o modelo-limite

Para horizontes longos (100.000 cifragens), 30 sementes e N = 2, 4 e 8, não há traços medidos suficientes. O
[`SimuladorLimite`](sma_fpga/ambiente_limite.py#L130) troca o CPA pela aproximação gaussiana do CPA agregado (a
explicação completa está no docstring de [`ambiente_limite.py`](sma_fpga/ambiente_limite.py)):
- [`Acumulado`](sma_fpga/ambiente_limite.py#L51) guarda, para cada observador, as somas de cada trecho (n × rho × desvio
  e n × desvio²). Com elas, calcula o sinal acumulado **z** por hipótese ([`z`](sma_fpga/ambiente_limite.py#L94)). No
  ingênuo, a variância entre as médias dos trechos entra como ruído; no normalizador, não.
- O sinal de uma hipótese é o do **pior byte**, porque a chave inteira pede os 16
  ([`_sinal`](sma_fpga/ambiente_limite.py#L85)).
- A chave cai quando z mais um ruído passa de [`Z_ESTRELA`](sma_fpga/ambiente_limite.py#L48) ≈ 5,26. O ruído é um
  passeio aleatório que se renova a cada trecho, como o erro de estimação do próprio CPA
  ([`z_observado`](sma_fpga/ambiente_limite.py#L100)).
- O rho usado pelo juiz é o **rho_ef**, por hipótese e por byte, calibrado para reproduzir a mediana do CPA real
  ([seção 5.4](#54-a-calibração)).

O nível 2 é **validado** contra o nível 1 nos mesmos cenários curtos (bloco `validacao`, [seção 9](#9-a-avaliação-blocos-métricas-e-critérios)).

### 5.4 A calibração

[`calibracao.py`](sma_fpga/calibracao.py) lê `dados/calibracao_<2025|2026>.json`, gravado por
`python -m sma_fpga.niveis --calibrar`. O arquivo é calculado por [`niveis.calibrar`](sma_fpga/niveis.py#L208) e
[`niveis.calibrar_juiz`](sma_fpga/niveis.py#L101), e tem duas partes:

- **Previsor da sombra (kappa).** As cifragens até a chave são ≈ kappa × `n_de_rho(rho)`, em que rho é o rho médio do
  palpite certo. `kappa_q10`, do quantil de 10%, é o valor conservador que os Triggers usam
  ([`kappa_calibrado`](sma_fpga/calibracao.py#L52)).
- **Juiz.** Para cada combinação e hipótese, o rho_ef é o valor que faz o modelo do nível 2 ter a mesma mediana do CPA
  real. O tamanho do ruído reproduz o espalhamento medido ([`juiz`](sma_fpga/calibracao.py#L57),
  [`com_rho_ef`](sma_fpga/calibracao.py#L69)). Hipóteses que nunca quebram em 30 ordens recebem o maior vazamento
  compatível com 0 de 30. **Essa suposição é pessimista para o defensor** e pesa nos números da A2 + B1.

Os quantis contam as ordens que não quebraram ([`quantil_censurado`](sma_fpga/niveis.py#L58)). Se essas ordens fossem
descartadas, os valores sairiam mais baixos do que são.

### 5.5 Quem vê o atacante

Só o juiz (o próprio ambiente), as métricas e o **central informado** leem o estado do atacante
([`progresso_atacante`](sma_fpga/ambiente_limite.py#L166) e [`razao_real`](sma_fpga/ambiente_limite.py#L208)). Os
agentes do SMA e o central justo nunca leem.

---

## 6. Os agentes

Toda a decisão dos agentes está em [`sma_fpga/logica.py`](sma_fpga/logica.py), sem dependência do MASPY. As mesmas
classes rodam dentro dos agentes MASPY e no motor em Python puro ([seção 7](#7-o-sma-em-maspy-e-o-motor-em-python-puro)).
Os parâmetros ficam em [`ParametrosSMA`](sma_fpga/logica.py#L25), e todos são suposições:

| Parâmetro | Padrão | Significado |
|---|---|---|
| `w1`, `w2`, `w3` | 1 / 0,1 / 0,5 | pesos do ganho de segurança, do custo da troca e da corrente na utilidade do Setor |
| `limiar` | 0,6 | o Trigger sinaliza quando a urgência chega a 0,6 |
| `niveis` | 0,6 / 0,8 / 0,95 | níveis de urgência; o Trigger só reenvia quando o nível sobe |
| `r_frescor` | 0,5 | penalidade de um módulo usado há pouco |
| `antecipacao` | 0 (400 nos níveis 1 e 2) | cifragens que uma troca leva |
| `fonte_limite` | `ttd90` (`q10` nos níveis 1 e 2) | fonte do limite de traços |
| [`reserva_diversidade`](sma_fpga/logica.py#L37) | ligada | se nenhum módulo protege além da troca, o Setor ainda propõe um diverso ([seção 6.1](#61-agente-de-setor-para-qual-módulo)) |
| [`atraso_sinal`](sma_fpga/logica.py#L42) | 0 | passos até o sinal chegar à Escolha; só para medir a sensibilidade, e só no motor puro |

As mensagens são classes imutáveis:
- [`MelhorTroca`](sma_fpga/logica.py#L50): do Setor para a Escolha;
- [`Sinal`](sma_fpga/logica.py#L61): do Trigger para a Escolha;
- [`Decisao`](sma_fpga/logica.py#L74): da Escolha para o ambiente.

### 6.1 Agente de Setor: para qual módulo

[`LogicaSetor`](sma_fpga/logica.py#L90) é um agente baseado em utilidade. Ele percebe `modulo(atual, mod)` e mantém o
catálogo do seu setor. Sempre que o módulo ativo muda ([`perceber_modulo`](sma_fpga/logica.py#L145)), recalcula a
utilidade de cada outro módulo e envia `melhor_troca` com o de maior utilidade. As propostas ficam **sempre prontas**:
é a diferença em relação ao Contract Net clássico, em que as propostas só são feitas depois de um pedido.

A utilidade ([`utilidade`](sma_fpga/logica.py#L139)) é:

```
U(m) = w1 × ganho_seguranca(m) − w2 × custo_da_troca − w3 × corrente_relativa(m)
ganho_seguranca(m) = protecao_util(m) × diversidade(ativo, m) × frescor(m)
```

- **[`protecao_util`](sma_fpga/logica.py#L128)** = (limite(m) − a) ÷ (maior limite − a), com a = antecipação. O
  Trigger pede a próxima troca quando exposição + a chega ao limite. Então, depois de entrar, um módulo protege só
  limite − a cifragens. Se o limite de um módulo é ≤ a, ele **chega vencido**: o Setor nem o considera candidato
  ([linha 154](sma_fpga/logica.py#L154)). Com a troca de 400 cifragens, isso tira a A1, cujo limite é 300.
- **Reserva de diversidade** ([linha 155](sma_fpga/logica.py#L155)): se **nenhum** outro módulo protege além da troca,
  o Setor ainda propõe o de melhor utilidade entre os que têm traços diferentes dos do módulo ativo. Sem isso o SMA
  parava de trocar e virava um módulo fixo quando a troca era lenta; alternar ainda atrapalha o atacante que mistura os
  traços de configurações diferentes (o ingênuo). É a regra do SMA desde 06/12/2026;
  `reserva_diversidade=False` reproduz a regra anterior.
- **diversidade** = 1 − fator(ativo, m). Nos níveis 1 e 2, o fator é a crença
  [`DiversidadeHipoteses`](sma_fpga/catalogo.py#L128): o cosseno entre os vetores de rho por hipótese dos dois
  módulos, que vale 1 se eles vazam pelas mesmas hipóteses. No modelo antigo, o fator é o
  [`Aproveitamento`](sma_fpga/catalogo.py#L99) da premissa. A escolha entre os dois está em
  [`crenca_do_setor`](sma_fpga/motor.py#L41).
- **[`frescor`](sma_fpga/logica.py#L122)** = 1 − 0,5^idade, em que a idade é o número de trocas desde que o módulo
  saiu. Um módulo usado há pouco vale menos, porque o atacante pode ainda guardar traços dele.

### 6.2 Agente Trigger: quando trocar

O Trigger é um agente baseado em objetivos. O objetivo é que **nenhum setor chegue ao limite de traços**; na versão
MASPY, ele é uma crença explícita ([`AgenteTrigger`](sma_fpga/agentes_maspy.py#L231)). O Trigger percebe
`potencia(W)` e `estado(atual)`, **prevê** a situação do atacante e envia `sinal(setor, urgência)` à Escolha. Ele nunca
lê o atacante do ambiente. Há duas versões, com a mesma interface `perceber(...) -> [Sinal]`.

**Trigger por contagem** ([`LogicaTrigger`](sma_fpga/logica.py#L166)). Segue a premissa da proposta: no pior caso, a
exposição de um setor é o número de cifragens desde a última troca dele. O Trigger conta as leituras de potência (uma
por cifragem) e zera a contagem quando percebe que o módulo do setor mudou ([`perceber`](sma_fpga/logica.py#L187)). A
urgência ([linha 199](sma_fpga/logica.py#L199)) é:

```
urgência = (exposição + antecipação) ÷ limite do módulo ativo
```

A **antecipação** existe porque uma troca começada agora só termina daqui a 400 cifragens. O Trigger prevê a
situação no **fim** dessa troca. Ele envia um sinal quando a urgência cruza um nível (0,6, 0,8 ou 0,95), e só de novo
quando cruza um nível mais alto.

**Trigger "atacante sombra"** ([`LogicaTriggerSombra`](sma_fpga/logica.py#L222)). Roda, ele mesmo, o CPA do Jean
**com a chave conhecida** sobre as leituras de potência que percebeu. A suposição é que o chip mede o próprio consumo
com um sensor interno. A partir disso, ele prevê quanto falta para o atacante:
- **Nível 1:** [`SombraCPA`](sma_fpga/atacante.py#L131), dentro de [`PrevisorCPA`](sma_fpga/atacante.py#L156). Usa o
  CPA normalizador, e o progresso é (N + antecipação) ÷ (kappa × `n_de_rho`(rho do palpite certo))
  ([`progresso`](sma_fpga/atacante.py#L144)).
- **Nível 2:** [`PrevisorLimite`](sma_fpga/ambiente_limite.py#L243). Recebe nas amostras o rho estimado com ruído de
  amostragem ([linha 200 de `ambiente_limite.py`](sma_fpga/ambiente_limite.py#L200)) e faz a mesma conta.

A urgência de um setor é o maior progresso entre as hipóteses daquele setor
([`hipoteses_por_papel`](sma_fpga/logica.py#L210)).

Como a sombra não zera nada numa troca, ela vê o efeito "pausa": depois da troca, a evidência antiga só para de
crescer. Por isso há uma **histerese** ([linhas 271 a 276](sma_fpga/logica.py#L271)): depois de uma troca, o setor
só volta a sinalizar se a urgência subir 0,05 acima da que tinha na troca.

Um detalhe corrigido: as amostras chegam com os módulos **em que as cifragens foram feitas**, porque no passo em que
uma troca termina, `estado(atual)` já é o módulo novo ([`PrevisorCPA.observar`](sma_fpga/atacante.py#L162)).

### 6.3 Agente de Escolha: qual setor e em que ordem

[`LogicaEscolha`](sma_fpga/logica.py#L283) é um agente baseado em utilidade. Ele guarda a proposta mais recente de
cada Setor ([`receber_proposta`](sma_fpga/logica.py#L301)) e os sinais pendentes
([`receber_sinal`](sma_fpga/logica.py#L304)), e mantém o orçamento. A cada passo, em
[`decidir`](sma_fpga/logica.py#L310):
- se a ICAP está ocupada, **adia** (conta em `adiamentos`);
- ordena os setores pendentes pela urgência, da maior para a menor (desempate: a proposta mais antiga, depois o
  índice);
- descarta sinais **obsoletos**, cujo módulo já foi trocado;
- espera a proposta nova se a que tem é de um módulo anterior;
- descarta o pedido se o custo passa do orçamento;
- executa a primeira troca válida.

Se o ambiente recusar a troca, [`estornar`](sma_fpga/logica.py#L337) devolve o custo e a pendência.

### 6.4 O protocolo de 5 passos

Inspirado no Contract Net, com as propostas sempre atualizadas:

1. o Setor propõe o melhor módulo a cada mudança (`melhor_troca`);
2. a Escolha guarda e pré-seleciona a proposta;
3. o Trigger sinaliza com urgência (`sinal`);
4. a Escolha executa `trocarmodulo` pela ICAP, que verifica a etiqueta do módulo;
5. o ambiente atualiza os perceptos e o ciclo recomeça.

Os números (1) a (5) aparecem no log da demonstração. Há um exemplo em
[`resultados/demo_exemplo.log`](resultados/demo_exemplo.log).

---

## 7. O SMA em MASPY e o motor em Python puro

### 7.1 Os agentes MASPY

[`sma_fpga/agentes_maspy.py`](sma_fpga/agentes_maspy.py) implementa o SMA com agentes MASPY de verdade: planos
disparados por eventos (`@pl`), perceptos do ambiente, mensagens `tell` e uma ação no ambiente.

- [`AmbienteFPGA`](sma_fpga/agentes_maspy.py#L96) é o ambiente MASPY `FPGA`, construído sobre o `Simulador`. Ele
  publica os perceptos:
  - `modulo(setor, mod)`, para os Setores;
  - `estado_atual(setor, mod)`, `potencia(W, n)` e `leituras(...)`, para o Trigger;
  - `estado_icap(livre|ocupada)`, para a Escolha.

  A ação é [`trocarmodulo`](sma_fpga/agentes_maspy.py#L154). As leituras são convertidas em tuplas imutáveis por
  [`codificar_amostras`](sma_fpga/agentes_maspy.py#L165).
- [`AgenteSetor`](sma_fpga/agentes_maspy.py#L209), [`AgenteTrigger`](sma_fpga/agentes_maspy.py#L231) e
  [`AgenteEscolha`](sma_fpga/agentes_maspy.py#L265) percebem o ambiente, chamam a classe de `logica.py` e enviam as
  mensagens `melhor_troca` e `sinal`. A Escolha tem planos para guardar propostas, receber sinais e decidir.

### 7.2 O relógio: por que o MASPY é determinístico aqui

O MASPY roda cada agente na sua própria thread e não tem passo síncrono. Sem controle, a ordem das mensagens mudaria
de uma execução para outra. O [`Relogio`](sma_fpga/agentes_maspy.py#L309) faz o papel do tempo do ambiente
([`executar`](sma_fpga/agentes_maspy.py#L334)):
1. avança o ambiente um passo;
2. posta o objetivo `perceber` em cada Setor e espera;
3. posta `avaliar` no Trigger e espera;
4. posta `decidir` na Escolha e espera.

A espera é uma **barreira** ([`Sincronizador`](sma_fpga/agentes_maspy.py#L45)) que conta os objetivos postados e as
mensagens enviadas. O relógio só avança quando todos os planos e mensagens daquele passo terminaram. Assim, a execução
em MASPY é determinística para uma semente.

O [`Registro`](sma_fpga/agentes_maspy.py#L76) escreve o log pela mesma fila de impressão do MASPY, para que o terminal
mostre os fatos na ordem certa. O `AmbienteFPGA` também tira da saída uma tupla de depuração que o MASPY 2026.11.12
imprime ao criar o ambiente ([`print`](sma_fpga/agentes_maspy.py#L112)).

### 7.3 O motor puro

[`sma_fpga/motor.py`](sma_fpga/motor.py) roda o mesmo SMA sem MASPY e sem threads, para os experimentos em massa (30
sementes × muitos cenários). [`rodar_sma`](sma_fpga/motor.py#L66) segue as mesmas fases do relógio: Setores, depois
Trigger, depois Escolha. O motor também tem:
- [`criar_simulador`](sma_fpga/motor.py#L28): escolhe o modelo de contagem, o nível 1 ou o nível 2;
- [`criar_trigger`](sma_fpga/motor.py#L49): monta o Trigger de contagem ou o sombra, com o previsor do nível;
- [`rodar_politica`](sma_fpga/motor.py#L167): roda as linhas de base;
- [`rodar_central_justo`](sma_fpga/motor.py#L139): roda o central justo.

Só o motor puro tem o atraso de disparo (`atraso_sinal`, [linha 98](sma_fpga/motor.py#L98)): o sinal do Trigger fica
numa fila e chega à Escolha alguns passos depois. Com atraso 0 (a regra do SMA), nada muda.

O teste [`test_equivalencia_maspy.py`](tests/test_equivalencia_maspy.py) roda o MASPY e o motor puro nos mesmos casos
(modelo antigo, nível 1 e nível 2). Ele confere que as decisões, as mensagens e as métricas são iguais. É isso que
permite usar o motor puro nos experimentos e dizer que os resultados são os do SMA em MASPY.

### 7.4 A demonstração

[`sma_fpga/demo.py`](sma_fpga/demo.py) roda o SMA em MASPY com o log do protocolo
([`montar`](sma_fpga/demo.py#L35), [`main`](sma_fpga/demo.py#L58)). As opções são:
- `--nivel 0|1|2`: modelo de contagem, CPA real ou modelo-limite;
- `--trigger contagem|sombra`;
- `--atacante ingenuo|normalizador`;
- `--setores`, `--passos`, `--ameaca`, `--orcamento`, `--limiar`;
- `--json`, que grava métricas, decisões e log. Os testes usam essa opção.

---

## 8. Linhas de base e controladores centrais

Todas as políticas rodam no **mesmo simulador** do SMA, com a mesma ICAP única, o mesmo orçamento e a mesma duração de
troca. A interface é `iniciar(sim)` e `decidir(sim, percepcao) -> [(setor, módulo)]`, em
[`sma_fpga/politicas.py`](sma_fpga/politicas.py).

| Política | Classe | O que faz |
|---|---|---|
| `nunca` | [`Nunca`](sma_fpga/politicas.py#L22) | nunca troca; fica em A0 + B0 |
| `sempre` | [`Periodica(1)`](sma_fpga/politicas.py#L35) | uma troca atrás da outra, em rodízio de setores e módulos |
| `mais_seguro_fixo` | [`MaisSeguroFixo`](sma_fpga/politicas.py#L81) | antes de começar, põe em cada setor o módulo de maior limite (A2 + B1) |
| `fixo_barato` | [`FixoBarato`](sma_fpga/politicas.py#L98) | antes de começar, põe a combinação de **menor corrente** entre as que o CPA real não quebra em pelo menos metade das ordens (A0 + B1) |
| `central_informado` | [`CentralInformado`](sma_fpga/politicas.py#L209) | controlador central com **informação completa** (referência ideal) |
| `central_justo_*` | [`CentralJusto`](sma_fpga/central_justo.py#L102) | controlador central com a **mesma informação do SMA** |

Usadas no modelo antigo ([`linhas_de_base`](sma_fpga/politicas.py#L265)):
- [`Aleatoria`](sma_fpga/politicas.py#L61);
- [`DeteccaoRespostaFixa`](sma_fpga/politicas.py#L136): um detector de ataque com a resposta sempre igual. Também é a
  linha de base "detecção" das rodadas longas ([seção 9.1](#91-rodadas-longas-com-cpa-real-ferramentas)), com
  detecção correta em 90% e alarme falso em 1% dos passos (suposição);
- [`ControladorCentral`](sma_fpga/politicas.py#L165): o central do modelo de contagem.

### 8.1 Central informado

[`CentralInformado`](sma_fpga/politicas.py#L209) vê o que nenhum agente vê:
- se a ameaça está ativa;
- quantos traços o atacante registrou sob cada combinação;
- o rho_ef de cada combinação, pelo modelo do juiz.

Com a ICAP livre, quando o progresso projetado do atacante passa do limiar, ele testa cada troca possível e escolhe a
que deixa o menor progresso projetado ([`decidir`](sma_fpga/politicas.py#L234)). Serve de **referência ideal**, mas a
regra dele atende só o núcleo mais avançado. Por isso, com N = 4 e 8 na ameaça intermitente, ele fica pior que o
central justo.

### 8.2 Central justo

[`sma_fpga/central_justo.py`](sma_fpga/central_justo.py) existe para separar, na QP3, o efeito de **organizar** a
decisão (distribuída ou centralizada) do efeito da **informação**.

O central justo é montado com as mesmas peças que o SMA monta ([`montar_central_justo`](sma_fpga/motor.py#L127)): o
Trigger da variante, os Setores com o catálogo por módulo e os mesmos parâmetros. Durante a execução, ele recebe só a
`Percepcao` ([`decidir`](sma_fpga/central_justo.py#L168)), e há teste de que ele não alcança o simulador. Supõe a
ameaça sempre ativa, como os Triggers.

O que é igual ao SMA:
- a urgência de cada setor é a do Trigger da mesma variante ([`urgencias`](sma_fpga/central_justo.py#L138));
- o módulo novo é o que o Setor proporia.

O que muda é a organização. Com a ICAP livre, o central avalia todos os setores de uma vez. Para cada um, projeta as
urgências de todos os setores se ele trocar agora e a fila da ICAP atender o próximo
([`projetar`](sma_fpga/central_justo.py#L58)). Escolhe o plano com a menor urgência máxima; se houver empate, decide a
segunda maior, e assim por diante. Ele também pode trocar **antes** do limiar, se o plano sem troca mostrar que outro
setor passaria do limite enquanto a ICAP estiver ocupada ([`conflito_sem_troca`](sma_fpga/central_justo.py#L80)).

É um decisor só: recebe a `Percepcao` pronta e não troca mensagens (o informado também não). Para a latência
sinal→troca ser comparável com a do SMA, ele anota o passo em que a urgência de cada setor passa do limiar
([`quando_cruzou`](sma_fpga/central_justo.py#L163)) e a latência é contada desde ali; a anotação não muda a decisão.

---

## 9. A avaliação: blocos, métricas e critérios

[`sma_fpga/niveis.py`](sma_fpga/niveis.py) é o executor da avaliação principal. Cada **bloco** é uma grade de
cenários × políticas × sementes (30 por padrão), rodada pelo motor puro
([`rodar_bloco`](sma_fpga/niveis.py#L310)). O resultado de cada execução vira uma linha de CSV com as colunas de
[`COLUNAS`](sma_fpga/niveis.py#L324), e o resumo vai para `resultados/niveis/<dados>/resumo.md`.

| Bloco | Função | O que mede |
|---|---|---|
| `n1` | [`bloco_n1`](sma_fpga/niveis.py#L381) | QP1 no nível 1 (CPA real, até 4.950 cifragens), os dois atacantes |
| `validacao` | [`bloco_validacao`](sma_fpga/niveis.py#L387) | o nível 2 nos mesmos cenários curtos do nível 1, para validar o modelo-limite ([`validacao_md`](sma_fpga/niveis.py#L794)) |
| `qp2` | [`bloco_qp2`](sma_fpga/niveis.py#L409) | catálogos com 1, 2 e 3 módulos por setor ([`subconjuntos_qp2`](sma_fpga/niveis.py#L394)), níveis 1 e 2 |
| `n2` | [`bloco_n2`](sma_fpga/niveis.py#L421) | QP1 no nível 2 (100.000 cifragens), ameaça contínua e intermitente |
| `troca` | [`bloco_troca`](sma_fpga/niveis.py#L487) | QP1 em função da duração da troca, de 50 a 850 cifragens ([`T_RECONF_MS`](sma_fpga/niveis.py#L471)) |
| `qp3` | [`bloco_qp3`](sma_fpga/niveis.py#L428) | SMA × centrais com N = 2, 4 e 8 |
| `pesos` | [`bloco_pesos`](sma_fpga/niveis.py#L443) | sensibilidade ao peso da corrente (w3 = 0,5, 0,1 e 0) |
| `verif` | [`bloco_verif`](sma_fpga/niveis.py#L457) | sensibilidade ao tempo de verificar a etiqueta (0, 10 e 40 ms) |

**Métrica principal:** cifragens até o atacante ter a chave inteira. Ela é **censurada** no fim do horizonte: 4.950 ou
100.000 significam que o atacante não teve a chave até o fim. Por cenário, o resumo traz:
- a mediana e o intervalo q25–q75;
- a fração de execuções comprometidas;
- as trocas e as trocas desnecessárias;
- a corrente média da configuração ativa;
- as mensagens.

Tudo isso é calculado em [`resumir`](sma_fpga/niveis.py#L342). A energia da própria reconfiguração não entra na
corrente.

**Parâmetros do SMA na avaliação:** [`parametros_sma`](sma_fpga/niveis.py#L251) usa a antecipação = duração da troca do
cenário e o limite `q10`. As políticas comparadas estão em [`politicas_nivel`](sma_fpga/niveis.py#L259).

**Critério "compensa / perde / troca / igual"** ([`classificar`](sma_fpga/niveis.py#L523) e
[`classe`](sma_fpga/niveis.py#L542)). Cada Trigger do SMA é comparado com uma política P:
- **compensa**: o SMA protege pelo menos tanto quanto P (mediana maior ou igual e fração de comprometidos menor ou
  igual) e gasta menos corrente;
- **perde**: P protege pelo menos tanto e gasta igual ou menos;
- **troca**: um protege mais e gasta mais;
- **misto**: a proteção não se ordena;
- **igual**: só contra os centrais, quando as trocas foram exatamente as mesmas em todas as sementes. A comparação é
  pela impressão digital da sequência de trocas, em [`sha_decisoes`](sma_fpga/niveis.py#L304).

Faixas q25–q75 que se sobrepõem contam como empate de mediana, e o resumo marca quando isso decidiu a classe.

**Opções de linha de comando** ([`main`](sma_fpga/niveis.py#L816)):
- `--calibrar`;
- `--dados 2025|2026`;
- `--sementes`;
- `--blocos`;
- `--t-reconf-ms`;
- `--de-csv`, que refaz o `resumo.md` a partir dos CSVs sem rodar nada.

O `resumo.md` é reescrito só com os blocos que rodaram. Para ter o resumo completo, rode todos os blocos ou use
`--de-csv`.

**O executor antigo.** [`sma_fpga/experimentos.py`](sma_fpga/experimentos.py) é o executor do modelo de contagem
([`cenarios`](sma_fpga/experimentos.py#L50), [`executar`](sma_fpga/experimentos.py#L102)). Gera
`resultados/experimentos/`, com média e intervalo de confiança e gráficos. É histórico: os resultados do projeto são os
de `niveis.py`.

### 9.1 Rodadas longas com CPA real (`ferramentas/`)

O nível 1 do `niveis.py` para em 4.950 cifragens porque o banco do repositório tem 4.999 traços por combinação. Os
scripts de [`ferramentas/`](ferramentas) rodam o **mesmo** simulador, atacante e agentes sobre o banco longo
([seção 3.3](#33-o-fluxo-no-vivado), passo 5), com até 99.950 cifragens e 30 ordens de traços. Os resultados e os
cuidados de leitura estão no [README](README.md#rodadas-longas-com-cpa-real-100-mil-cifragens).

Políticas que o `sma_longo_baselines.py` aceita em `--politicas`, além das do `niveis.py`:
- `deteccao`: o detector com resposta fixa;
- `sma_contagem@0.3`: outro limiar do Trigger;
- `sma_contagem+4`: o sinal chega 4 passos depois (atraso de disparo);
- `sma_contagem_sem_reserva`: a regra do Setor anterior à reserva de diversidade.

Memória: cada processo carrega o banco e a tabela de hipóteses das ~100.000 cifragens; com um catálogo de 4
combinações, chega a ≈ 4 GB. Ajuste `--trabalhadores` à RAM da máquina.

O caminho do resultado com os dois setores trocando ({A0, A1} × {B0, B1}):
[`run_longo.sh`](hw/vivado/run_longo.sh) e [`juntar_pedacos.py`](ferramentas/juntar_pedacos.py) geram o banco (ou
[`montar_banco_longo.py`](ferramentas/montar_banco_longo.py), a partir dos traços do repositório);
[`sma_longo.py`](ferramentas/sma_longo.py) roda o SMA e as fixas;
[`sma_longo_baselines.py`](ferramentas/sma_longo_baselines.py), "trocar sempre" e a detecção; e
[`comparar_longo.py`](ferramentas/comparar_longo.py) faz as tabelas, o teste do sinal e a contagem de trocas por setor.

---

## 10. Arquivo por arquivo

### 10.1 `sma_fpga/` (o pacote)

| Arquivo | Papel | Principais nomes |
|---|---|---|
| [`__init__.py`](sma_fpga/__init__.py) | marca o pacote | — |
| [`catalogo.py`](sma_fpga/catalogo.py) | lê os catálogos; modelos de aproveitamento e a crença de diversidade do Setor | `Modulo`, `carregar_catalogo`, `Aproveitamento`, `DiversidadeHipoteses`, `catalogos_setores` |
| [`catalogo_gerar.py`](sma_fpga/catalogo_gerar.py) | gera `dados/catalogo.csv` do 2025.2 (circuito inteiro) com o método do Jean e confere com os números publicados por ele; define as hipóteses e a fórmula `n_de_rho` | `hipoteses`, `n_de_rho`, `rho_de_n`, `analisar`, `conferir`, `limites_cpa` |
| [`catalogo_setores.py`](sma_fpga/catalogo_setores.py) | gera o catálogo por setor do 2026.2, a matriz das 9 combinações, as correlações entre traços e a comparação com o 2025.2; aplica o critério de diversidade; grava `resultados/catalogo_setores.md` | `analisar_configs`, `montar`, `matriz_combinacoes`, `comparar_2025` |
| [`tracos.py`](sma_fpga/tracos.py) | banco de traços: corrente por cifragem de cada combinação, valores das hipóteses, estatísticas | `BancoTracos`, `estatisticas_configs`, `nome_config` |
| [`atacante.py`](sma_fpga/atacante.py) | o atacante real (CPA ingênuo e normalizador) e a sombra do Trigger | `AtacanteCPA`, `SombraCPA`, `PrevisorCPA` |
| [`simulador.py`](sma_fpga/simulador.py) | o ambiente: tempo, ICAP, orçamento, ameaça, autenticação, métricas; modelo de contagem | `Config`, `Percepcao`, `Troca`, `Simulador` |
| [`ambiente_cpa.py`](sma_fpga/ambiente_cpa.py) | nível 1: o CPA real no ambiente | `SimuladorCPA` |
| [`ambiente_limite.py`](sma_fpga/ambiente_limite.py) | nível 2: modelo-limite, juiz, réplicas e o previsor da sombra | `Acumulado`, `SimuladorLimite`, `PrevisorLimite`, `progresso_juiz` |
| [`calibracao.py`](sma_fpga/calibracao.py) | lê a calibração (kappa da sombra, parâmetros do juiz) | `kappa_calibrado`, `juiz`, `com_rho_ef`, `dados_de` |
| [`autenticacao.py`](sma_fpga/autenticacao.py) | etiqueta HMAC dos módulos e verificação | `assinar`, `verificar`, `catalogo_assinado` |
| [`logica.py`](sma_fpga/logica.py) | o raciocínio dos três agentes | `LogicaSetor`, `LogicaTrigger`, `LogicaTriggerSombra`, `LogicaEscolha`, `ParametrosSMA` |
| [`agentes_maspy.py`](sma_fpga/agentes_maspy.py) | o SMA em MASPY | `AmbienteFPGA`, `AgenteSetor`, `AgenteTrigger`, `AgenteEscolha`, `Relogio` |
| [`motor.py`](sma_fpga/motor.py) | o mesmo SMA em Python puro, as políticas e o central justo | `rodar_sma`, `rodar_politica`, `rodar_central_justo` |
| [`politicas.py`](sma_fpga/politicas.py) | linhas de base e centrais com informação completa | `Nunca`, `Periodica`, `MaisSeguroFixo`, `FixoBarato`, `CentralInformado` |
| [`central_justo.py`](sma_fpga/central_justo.py) | o central com a informação do SMA | `CentralJusto`, `projetar`, `conflito_sem_troca` |
| [`niveis.py`](sma_fpga/niveis.py) | calibração e avaliação em dois níveis (QP1, QP2, QP3) | `calibrar`, `bloco_*`, `classificar`, `main` |
| [`demo.py`](sma_fpga/demo.py) | demonstração em MASPY com log | `main` |
| [`experimentos.py`](sma_fpga/experimentos.py) | executor do modelo antigo de contagem (histórico) | `cenarios`, `executar` |
| [`premissa_invalidacao.py`](sma_fpga/premissa_invalidacao.py) | teste da premissa de que trocar invalida os traços, com o CPA do Jean sobre misturas de traços de dois módulos (histórico) | `executar`, `resumo_md` |
| [`externo/aes_target.py`](sma_fpga/externo/aes_target.py) | modelo do AES-128 em Python do Jean (estados de cada rodada, S-box, expansão de chave), sem alterações | `encrypt_states`, `key_expansion`, `SBOX` |

### 10.2 `hw/` (hardware)

| Arquivo | Papel |
|---|---|
| [`hw/README.md`](hw/README.md) | setores, módulos, fluxo do Vivado, área e tempo de cada combinação, o acoplamento entre setores |
| [`hw/vhdl/aes_iter.vhd`](hw/vhdl/aes_iter.vhd) | AES iterativo do Jean (módulo B0) |
| [`hw/vhdl/aes_iter_b1.vhd`](hw/vhdl/aes_iter_b1.vhd) | módulo B1: registrador antes da AddRoundKey |
| [`hw/vhdl/aes_iter_b2.vhd`](hw/vhdl/aes_iter_b2.vhd) | módulo B2: registradores em ping-pong |
| [`hw/vhdl/aes_pkg.vhd`](hw/vhdl/aes_pkg.vhd) | funções do AES (do Jean), com a S-box em tabela (módulos A0 e A1) |
| [`hw/vhdl/aes_pkg_a2.vhd`](hw/vhdl/aes_pkg_a2.vhd) | o mesmo pacote com a S-box calculada em GF((2⁴)²) (módulo A2), gerado |
| [`hw/vhdl/aes_sbox_pkg.vhd`](hw/vhdl/aes_sbox_pkg.vhd) | tabela da S-box (gerada pelo script do Jean) |
| [`hw/vhdl/tb_aes.vhd`](hw/vhdl/tb_aes.vhd) | testbench comportamental do Jean: grava o estado em todos os ciclos |
| [`hw/gerar_sbox_composta.py`](hw/gerar_sbox_composta.py) | gera `aes_pkg_a2.vhd` e confere a S-box nova contra a de referência |
| [`hw/gen_sbox_vhdl_jean.py`](hw/gen_sbox_vhdl_jean.py) | script original do Jean que gera `aes_sbox_pkg.vhd` |
| [`hw/conferir_estados.py`](hw/conferir_estados.py) | confere os estados dos testbenches contra o modelo Python e o vetor do FIPS-197 |
| [`hw/fase0/comportamental.sh`](hw/fase0/comportamental.sh) | simulação comportamental de conferência das combinações de RTL |
| [`hw/vivado/impl_combo.tcl`](hw/vivado/impl_combo.tcl) | implementação de uma combinação |
| [`hw/vivado/run_combo.sh`](hw/vivado/run_combo.sh) | fluxo completo de uma combinação (implementação, simulação temporizada, conferência, potência, cópia) |
| [`hw/vivado/run_all.sh`](hw/vivado/run_all.sh) | as 9 combinações em paralelo |
| [`hw/vivado/run_longo.sh`](hw/vivado/run_longo.sh) | rodada longa em pedaços de 20.000 textos, retomável |
| [`hw/vivado/xsim_pedaco.tcl`](hw/vivado/xsim_pedaco.tcl) | simulação temporizada de um pedaço de dentro do Vivado, com novas tentativas se o Windows bloquear |
| [`hw/vivado/xsim_pedaco_batch.tcl`](hw/vivado/xsim_pedaco_batch.tcl) | o mesmo em modo batch, usado pelo `run_combo.sh` com `XSIM_VIVADO=1` |
| [`hw/vivado/combos.conf`](hw/vivado/combos.conf) | lista das 9 combinações |
| [`hw/vivado/power_windows_sel.tcl`](hw/vivado/power_windows_sel.tcl) | potência por janela, a partir dos SAIF (cópia do script do Jean) |
| [`hw/vivado/tb_timing.v`](hw/vivado/tb_timing.v) | testbench da simulação temporizada (netlist + SDF) |
| [`hw/vivado/pts_5000.hex`](hw/vivado/pts_5000.hex) | os textos claros usados em todas as combinações |
| `hw/vivado/*_jean.*` | scripts originais do Jean, do fluxo de 2025 |

### 10.3 `dados/`

| Arquivo | Conteúdo | Gerado por |
|---|---|---|
| `vivado_2026_2/<combinação>/power.csv` | corrente por cifragem e janela (`enc, win, vccint_dyn_A, ...`), 4.999 cifragens | Vivado 2026.2 (`run_combo.sh`) |
| `vivado_2026_2/<combinação>/pts.hex` | os textos claros | idem |
| `vivado_2026_2/<combinação>/estados.txt` | resultado da conferência dos estados | idem |
| `vivado_2026_2/<combinação>/*.rpt` | relatórios de área (`utilization`), tempo (`timing`) e potência sem vetores | idem |
| `vivado_2025_2/<variante>/` | o mesmo para o circuito inteiro (base, explore, quick, nobram) | rodada do Jean no Vivado 2025.2 |
| `vivado_2026_2_longo/<combinação>/power.csv.gz` | corrente de 99.995 cifragens de a0b0, a1b0, a0b1 e a1b1, comprimida | Vivado 2026.2 (`run_longo.sh` e `juntar_pedacos.py`) |
| `vivado_2026_2_longo/pts_100000.hex.gz` | os 100.000 textos claros que entraram no Vivado; o traço i é o do texto i | o gerador do Jean (semente 2026) |
| [`catalogo.csv`](dados/catalogo.csv) | catálogo do circuito inteiro (2025.2) | `catalogo_gerar.py` |
| [`catalogo_setores.csv`](dados/catalogo_setores.csv) | catálogo por setor (2026.2): limites, rho por hipótese, corrente, área, critério | `catalogo_setores.py` |
| [`combinacoes_2026_2.csv`](dados/combinacoes_2026_2.csv) | as 9 combinações: rho, TTD90, quantis do CPA real, corrente, área, conferência | `catalogo_setores.py` |
| [`comparacao_2025_2026.csv`](dados/comparacao_2025_2026.csv) | a0b0 e a1b0 (2026.2) contra base e nobram (2025.2) | `catalogo_setores.py` |
| [`correlacao_tracos.csv`](dados/correlacao_tracos.csv) | correlação entre os traços das variantes de 2025 | `catalogo_gerar.py` |
| [`correlacao_tracos_setores.csv`](dados/correlacao_tracos_setores.csv) | correlação entre os traços dos módulos de cada setor | `catalogo_setores.py` |
| [`correlacao_tracos_combinacoes.csv`](dados/correlacao_tracos_combinacoes.csv) | correlação entre os traços de todas as combinações (é aí que aparece o acoplamento) | `catalogo_setores.py` |
| [`calibracao_2026.json`](dados/calibracao_2026.json), [`calibracao_2025.json`](dados/calibracao_2025.json) | kappa da sombra e parâmetros do juiz (rho_ef, ruído) | `niveis.py --calibrar` |

As linhas `Host` dos relatórios do Vivado e os caminhos de usuário foram trocados por `(removido)` e `<usuario>`. Os
números medidos não mudaram.

### 10.4 `resultados/`

| Arquivo | Conteúdo |
|---|---|
| [`niveis/2026/resumo.md`](resultados/niveis/2026/resumo.md) | **as tabelas principais**: QP1 (níveis 1 e 2), validação, QP2, duração da troca, QP3, pesos e verificação |
| `niveis/2026/*.csv` | uma linha por execução (bloco, cenário, política, semente e métricas) |
| [`niveis/2026/sma_a0a1b0_100k_ingenuo.csv`](resultados/niveis/2026/sma_a0a1b0_100k_ingenuo.csv), [`..._normalizador.csv`](resultados/niveis/2026/sma_a0a1b0_100k_normalizador.csv) | SMA × configurações fixas no catálogo {A0, A1} × {B0}, até 99.950 cifragens (`ferramentas/sma_longo.py`) |
| [`niveis/2026/sma_a0a1b0b1_100k_ingenuo.csv`](resultados/niveis/2026/sma_a0a1b0b1_100k_ingenuo.csv), [`..._normalizador.csv`](resultados/niveis/2026/sma_a0a1b0b1_100k_normalizador.csv) | o mesmo no catálogo {A0, A1} × {B0, B1}, em que os dois setores trocam |
| [`niveis/2026/baselines_a0a1b0b1_100k_ingenuo.csv`](resultados/niveis/2026/baselines_a0a1b0b1_100k_ingenuo.csv), [`..._normalizador.csv`](resultados/niveis/2026/baselines_a0a1b0b1_100k_normalizador.csv) | "trocar sempre" e detecção no mesmo catálogo (`ferramentas/sma_longo_baselines.py`) |
| [`niveis/2026/catalogos_fracos_n1.csv`](resultados/niveis/2026/catalogos_fracos_n1.csv), [`..._normalizador.csv`](resultados/niveis/2026/catalogos_fracos_n1_normalizador.csv) | SMA × cada combinação fixa em 4 catálogos de módulos fracos, até 4.950 cifragens (`ferramentas/sma_catalogos_fracos.py`) |
| [`niveis/2025/resumo.md`](resultados/niveis/2025/resumo.md) | a mesma avaliação com o circuito inteiro (catálogo {base, nobram}) |
| [`catalogo_setores.md`](resultados/catalogo_setores.md) | tabelas do catálogo por setor e a matriz das combinações |
| [`demo_exemplo.log`](resultados/demo_exemplo.log) | exemplo do log da demonstração |
| `experimentos/` | resultados e gráficos do modelo antigo de contagem |
| `premissa_invalidacao/` | resultado do teste da premissa |

### 10.5 Raiz

| Arquivo | Papel |
|---|---|
| [`requirements.txt`](requirements.txt) | versões fixadas; o MASPY é `maspy-ml==2026.11.12` |
| [`pytest.ini`](pytest.ini) | o pytest procura os testes em `tests/` e roda em modo silencioso |
| [`.gitignore`](.gitignore) | ignora caches, logs das execuções e artefatos do Vivado |
| [`.gitattributes`](.gitattributes) | finais de linha LF para scripts e HDL (os scripts do Vivado rodam no Git Bash) |

### 10.6 `ferramentas/`

Todos rodam da raiz do repositório, com `python -m ferramentas.<nome>` (`--help` lista as opções).

| Arquivo | Papel | Precisa do banco longo? |
|---|---|---|
| [`juntar_pedacos.py`](ferramentas/juntar_pedacos.py) | junta os pedaços da rodada longa do Vivado num banco por combinação e confere contra os 4.999 traços do repositório | precisa dos pedaços |
| [`montar_banco_longo.py`](ferramentas/montar_banco_longo.py) | descomprime os traços longos do repositório num banco e confere contra os 4.999 traços | gera o banco |
| [`comparar_longo.py`](ferramentas/comparar_longo.py) | tabelas SMA × fixas × "trocar sempre" × detecção, teste do sinal e, com `--banco`, trocas por setor | só para as trocas por setor |
| [`cpa_longo.py`](ferramentas/cpa_longo.py) | só o CPA, sem SMA: cifragens até a chave de cada combinação fixa | sim |
| [`sma_longo.py`](ferramentas/sma_longo.py) | SMA (contagem e sombra) × configurações fixas, em 5 durações de troca | sim |
| [`sma_longo_baselines.py`](ferramentas/sma_longo_baselines.py) | "trocar sempre", "detecção" e variações do SMA (ameaça intermitente, limiar, atraso de disparo), com latência, uso da ICAP e mensagens | sim |
| [`resumo_custos.py`](ferramentas/resumo_custos.py) | resume os CSV do script anterior | não (só os CSV) |
| [`sma_catalogos_fracos.py`](ferramentas/sma_catalogos_fracos.py) | SMA × cada combinação fixa em catálogos de módulos fracos | não (usa `dados/`) |
| [`qp3_custos.py`](ferramentas/qp3_custos.py) | repete os cenários da QP3 gravando latência, espera e contenção da ICAP e mensagens; `--conferir` compara com `qp3.csv` | não (nível 2) |

---

## 11. Os testes

São 97 testes, rodados com `python -m pytest`, em 1,5 a 3 minutos. Eles incluem 6 execuções do MASPY.

| Arquivo | O que garante |
|---|---|
| [`test_simulador.py`](tests/test_simulador.py) | o ambiente: duração da troca em passos, uma troca por vez na ICAP, orçamento nunca negativo, setor roda o módulo antigo durante a troca, ameaça intermitente, violações, trocas desnecessárias, determinismo |
| [`test_logica.py`](tests/test_logica.py) | os agentes: o Setor só propõe quando o módulo muda, a fórmula da utilidade, a antecipação na proteção útil (o módulo que chega vencido só é proposto pela reserva de diversidade, quando não há outro), o frescor; o Trigger conta e zera, sinaliza por nível; a Escolha atende a maior urgência, adia com a ICAP ocupada, respeita o orçamento, descarta sinais obsoletos, estorna |
| [`test_motor_politicas.py`](tests/test_motor_politicas.py) | o SMA de ponta a ponta no motor puro, o atraso de disparo e cada linha de base |
| [`test_equivalencia_maspy.py`](tests/test_equivalencia_maspy.py) | o MASPY e o motor puro tomam as mesmas decisões, com as mesmas mensagens e métricas |
| [`test_niveis.py`](tests/test_niveis.py) | o atacante com um trecho é igual ao CPA do Jean; o normalizador ignora o degrau e o ingênuo não; o nível 1 não reaproveita traços; a sombra rotula as cifragens pelo módulo em que foram feitas; o juiz reproduz a mediana do CPA real; os quantis contam as ordens censuradas; réplicas; autenticação recusa módulo forjado; as durações de troca dão 1, 2, 4, 8 e 17 passos; o critério compensa, perde ou troca |
| [`test_central_justo.py`](tests/test_central_justo.py) | o central justo não alcança o simulador, decide só pela percepção, troca o único setor acima do limiar, não troca sem urgência, antecipa só quando outro setor passaria do limite, é determinístico; a classe "igual" |
| [`test_catalogo.py`](tests/test_catalogo.py) | o catálogo bate com os relatórios do Vivado e com os resultados publicados pelo Jean; o rho recalculado dos `power.csv`; correlações e aproveitamento |
| [`test_experimentos.py`](tests/test_experimentos.py) | o executor antigo e o teste da premissa |

---

## 12. Como reproduzir

Instale primeiro, como no [README](README.md#instalar). Do mais rápido ao mais demorado, a partir da raiz do
repositório:

| Comando | O que faz | Tempo aproximado |
|---|---|---|
| `python -m pytest` | todos os testes | 1,5 a 3 min |
| `python -m sma_fpga.demo` | demonstração em MASPY (nível 1, Trigger sombra, atacante normalizador) | segundos |
| `python -m sma_fpga.niveis --de-csv` | refaz o `resumo.md` dos CSVs já gravados | segundos |
| `python -m sma_fpga.niveis --sementes 5 --blocos n1` | versão rápida do nível 1 | minutos |
| `python -m sma_fpga.niveis --calibrar` | recalibra o juiz e a sombra a partir do CPA real | ≈ 2 a 3 min |
| `python -m sma_fpga.catalogo_setores` | refaz o catálogo por setor dos `power.csv` | ≈ 3 min |
| `python -m sma_fpga.niveis` | a avaliação inteira com 30 sementes | ≈ 1 h |
| fluxo do Vivado em `hw/` | refaz os `power.csv` das 9 combinações | ≈ 4,5 h, 3 em paralelo |
| `python -m ferramentas.sma_catalogos_fracos --saida <csv>` | SMA × fixas nos catálogos de módulos fracos | ≈ 3 min |
| `python -m ferramentas.montar_banco_longo` | descomprime os traços longos em `banco_longo/`, sem o Vivado | ≈ 1 min |
| `python -m ferramentas.comparar_longo` | tabelas e testes dos CSVs das rodadas longas | segundos |
| `python -m ferramentas.sma_longo --banco banco_longo --catalogo "A0,A1;B0,B1" --saida <csv>` | SMA × fixos até 99.950 cifragens (repita com `--atacante normalizador`) | minutos |
| `python -m ferramentas.sma_longo_baselines --banco banco_longo --catalogo "A0,A1;B0,B1" --saida <csv>` | "trocar sempre" e detecção (idem) | minutos |
| `bash hw/vivado/run_longo.sh "a0b0 a1b0"` e `python -m ferramentas.juntar_pedacos --destino <pasta> a0b0 a1b0` | refaz no Vivado o banco longo de duas combinações | ≈ 9 a 10 h |

Os comandos com `--saida` pedem um arquivo: sem ele, o `sma_catalogos_fracos` grava por cima do CSV do repositório.

Tudo é determinístico por semente: rodar de novo dá os mesmos números.

---

## 13. Limitações que aparecem no código

- **Os setores são acoplados, mas os limites são por módulo.** O Vivado só põe a S-box em BRAM quando o registrador
  do Jean (B0) a alimenta direto ([`hw/README.md`](hw/README.md)). Por isso, o limite de 600 da A0 é o da combinação
  `a0b0`. Com a B1 ativa, a A0 quase não vaza pelas hipóteses `sbox_*`, mas o Trigger contagem continua contando o
  setor A contra 600 ([`LogicaTrigger.perceber`](sma_fpga/logica.py#L199)). Corrigir exigiria que cada setor soubesse
  o módulo do outro.
- **A sombra prevê pelo rho médio**, que erra quando o vazamento está num byte fraco ou quando os palpites errados
  correlacionam tanto quanto o certo. Isso acontece na B1 ([`calibracao.py`](sma_fpga/calibracao.py)).
- **O juiz do nível 2 é um modelo calibrado.** Ele supõe o pior caso para hipóteses que nunca quebraram nos dados, o
  que afeta a A2 + B1 ([`calibrar_juiz`](sma_fpga/niveis.py#L101)).
- **Réplicas para N > 2** são núcleos independentes com os mesmos módulos, uma aproximação.
- **Parâmetros suposições:** tempo de troca, taxa de cifragens, pesos da utilidade, limiar, orçamento, sensor interno
  de consumo e ameaça intermitente. Estão marcados no código e na tabela "O que é medido, projetado ou suposto" do
  [README](README.md).
- **Nada roda em hardware:** a corrente é estimada pelo Vivado, o DFX não foi feito no AES e a autenticação é
  modelada.

---

## 14. Glossário

| Termo | Significado | No código |
|---|---|---|
| AES-128 | cifra de bloco padrão, com chave de 128 bits e 10 rodadas | [`externo/aes_target.py`](sma_fpga/externo/aes_target.py), [`hw/vhdl/aes_iter.vhd`](hw/vhdl/aes_iter.vhd) |
| cifragem | uma execução do AES sobre um bloco | um passo = 50 cifragens ([`Config`](sma_fpga/simulador.py#L31)) |
| traço | o consumo medido de uma cifragem | uma linha de `power.csv` ([`BancoTracos`](sma_fpga/tracos.py#L42)) |
| janela 1 / 11 | o ciclo de carga e o da última rodada, onde o consumo é medido | [`JANELAS`](sma_fpga/tracos.py#L26) |
| hipótese de vazamento | o modelo do que, no circuito, comuta de acordo com a chave | [`hipoteses`](sma_fpga/catalogo_gerar.py#L57) |
| CPA | análise de potência por correlação: correlaciona hipótese e consumo para cada palpite de byte | [`AtacanteCPA`](sma_fpga/atacante.py#L33) |
| rho | correlação do palpite certo; quanto maior, mais o circuito vaza | [`estatisticas_configs`](sma_fpga/tracos.py#L101) |
| rho_ef | o rho efetivo, calibrado para o juiz do nível 2 | [`com_rho_ef`](sma_fpga/calibracao.py#L69) |
| TTD90, q10 | traços até a chave com 90% de acerto (grade do Jean); quantil de 10% no CPA real | [`_limite`](sma_fpga/logica.py#L81) |
| limite de traços | quantas cifragens um módulo aguenta antes de a chave cair | [`Modulo.limite_q10`](sma_fpga/catalogo.py#L50) |
| setor | parte do AES que pode ser trocada sozinha (A: S-boxes; B: registrador + AddRoundKey) | [`CATALOGOS_SETORES`](sma_fpga/catalogo.py#L18) |
| módulo | versão de um setor com a mesma função e estrutura diferente | [`Modulo`](sma_fpga/catalogo.py#L22) |
| combinação | o AES com um módulo em cada setor (`a0b0` … `a2b2`) | [`nome_config`](sma_fpga/tracos.py#L85) |
| trecho | cifragens seguidas sob a mesma combinação | [`AtacanteCPA.observar`](sma_fpga/atacante.py#L69) |
| DPR / DFX | reconfiguração parcial dinâmica; DFX é o nome da AMD | — |
| ICAP | porta interna de configuração; uma troca por vez | `Simulador.icap` ([`_passo_icap`](sma_fpga/simulador.py#L188)) |
| antecipação | cifragens que uma troca leva; os Triggers preveem o fim da troca | [`ParametrosSMA.antecipacao`](sma_fpga/logica.py#L35) |
| urgência | a previsão do Trigger: 1 = o atacante alcançaria o limite no fim da troca | [`Sinal`](sma_fpga/logica.py#L61) |
| proteção útil | o que um módulo protege depois de entrar: limite − antecipação | [`protecao_util`](sma_fpga/logica.py#L128) |
| reserva de diversidade | quando nenhum módulo protege além da troca, o Setor ainda propõe um com traços diferentes | [`perceber_modulo`](sma_fpga/logica.py#L155) |
| ameaça contínua / intermitente | o atacante registra sempre, ou só em períodos sorteados | [`_passo_ameaca`](sma_fpga/simulador.py#L177) |
| atacante ingênuo / normalizador | CPA com média geral, ou com a média de cada trecho subtraída | [`AtacanteCPA`](sma_fpga/atacante.py#L33) |
| juiz | o atacante do ambiente, que diz quando a chave caiu | nível 1: [`SimuladorCPA`](sma_fpga/ambiente_cpa.py#L24); nível 2: [`SimuladorLimite`](sma_fpga/ambiente_limite.py#L130) |
| núcleo / réplica | cópia de um AES de 2 setores, usada para N > 2 | [`config_do_nucleo`](sma_fpga/ambiente_limite.py#L157) |
| troca desnecessária | troca concluída com o progresso real do atacante abaixo de 0,6 do limite | [`_concluir_troca`](sma_fpga/simulador.py#L201) |
| censura | o horizonte acabou antes de o atacante ter a chave | [`quantil_censurado`](sma_fpga/niveis.py#L58) |
