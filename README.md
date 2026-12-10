# SMA contra ataques de canal lateral: reconfiguração parcial de um AES-128 em FPGA

Protótipo do Projeto Final do Grupo 9 em Sistemas Multiagentes (CAIA103, UTFPR, Profa. Célia Ghedini Ralha).
Grupo: Emerson Felipe da Costa Aguiar, Felipe Costa Santos, Jean Carlos do Nascimento Cunha e Thiago Seiji Miyasawa.

O sistema multiagente decide **quando**, **onde** (qual setor) e **para qual módulo** reconfigurar um AES-128
dividido em setores, para atrasar ao máximo um atacante que acumula traços de consumo e aplica CPA, com o
menor custo de reconfiguração. Três tipos de agente, em dois níveis, como no PEAS da proposta:

| Agente | Tipo | Percebe | Mantém | Age |
|---|---|---|---|---|
| Trigger | objetivos (BDI) | `potencia(W)` por cifragem, `estado(atual)` | `estado(passado)`: histórico e previsão por setor | envia `sinal` (setor, urgência) à Escolha |
| Escolha | utilidade | `sinal`, `melhor_troca`, estado da ICAP | `orçamento`, a proposta mais recente de cada setor | `trocarmodulo(new, setor)`; adia ou descarta |
| Setor (× N) | utilidade | `modulo(atual, mod)` | `catálogo` do seu setor (custo, vazamento por hipótese, último uso), módulos autenticados | envia `melhor_troca` sempre que o módulo muda |

Protocolo (inspirado no Contract Net, com propostas sempre atualizadas): (1) o Setor propõe o melhor módulo a
cada mudança; (2) a Escolha guarda e pré-seleciona; (3) o Trigger sinaliza com urgência; (4) a Escolha executa
`trocarmodulo` pela ICAP, que verifica a etiqueta do módulo; (5) o ambiente atualiza e o ciclo recomeça.

> **Tudo é simulação.** A corrente é estimada pelo Vivado a partir da atividade do circuito simulado, não
> medida em placa. O DFX existente é de um bloco de bancada; o tempo de reconfiguração é projeção; a
> autenticação dos módulos é modelada. Resultado negativo é resultado.

**Explicação detalhada de cada pasta, arquivo e conceito, com links para o código: [GUIA_DO_CODIGO.md](GUIA_DO_CODIGO.md).**

## Instalar

Requer Python 3.12 ou mais novo (o MASPY exige 3.12+). No Windows, a partir da raiz do repositório:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

(em Linux/macOS: `.venv/bin/python`). As versões estão fixadas em `requirements.txt`; o MASPY é o pacote
`maspy-ml==2026.11.12`.

## Rodar

Todos os comandos a partir da raiz do repositório, com o Python do `.venv`:

```bash
python -m pytest                                   # 97 testes (≈ 1,5 a 3 min; inclui 6 execuções MASPY)
python -m sma_fpga.demo                            # demonstração em MASPY: nível 1, CPA real, setores A e B
python -m sma_fpga.demo --trigger contagem --atacante ingenuo
python -m sma_fpga.demo --nivel 2 --setores 4 --passos 400 --ameaca intermitente
python -m sma_fpga.catalogo_setores                # catálogo por setor a partir dos power.csv do 2026.2 (≈ 3 min)
python -m sma_fpga.niveis --calibrar               # calibra o previsor da sombra e o juiz contra o CPA real (≈ 2 min)
python -m sma_fpga.niveis                          # níveis 1 e 2: QP1, QP2, QP3, duração da troca (30 sementes; ≈ 1 h)
python -m sma_fpga.niveis --sementes 5 --blocos n1 # versão rápida
python -m sma_fpga.niveis --blocos troca --t-reconf-ms 0.96,38,83   # só a duração da troca, com outros tempos
python -m sma_fpga.niveis --dados 2025             # o mesmo com o 2025.2 (circuito inteiro, catálogo {base, nobram})
python -m sma_fpga.niveis --de-csv                 # só refaz o resumo.md a partir dos CSV já gravados (segundos)
```

Outros: `python -m sma_fpga.catalogo_gerar` (catálogo do 2025.2, circuito inteiro, confere com o publicado
pelo Jean), `python -m sma_fpga.experimentos` (modelo antigo de contagem, com a premissa da proposta) e
`python -m sma_fpga.premissa_invalidacao` (o teste da premissa, ≈ 30 min). O fluxo do Vivado está em
[hw/README.md](hw/README.md).

Saídas: `resultados/niveis/2026/resumo.md` (QP1, QP2, QP3, validação, duração da troca), `resultados/catalogo_setores.md`
(catálogo por setor), `resultados/demo_exemplo.log` e os CSV de cada bloco.

## Como o código está organizado

| Arquivo | O que faz |
|---|---|
| `hw/` | VHDL copiado do Jean e os módulos novos (A2, B1, B2); fluxo do Vivado 2026.2 ([hw/README.md](hw/README.md)) |
| `sma_fpga/catalogo_setores.py` | QP2: catálogo por setor a partir das 9 combinações do 2026.2; critério de diversidade |
| `sma_fpga/catalogo_gerar.py` | catálogo do 2025.2 (circuito inteiro), conferido com os números publicados pelo Jean |
| `sma_fpga/catalogo.py` | lê os catálogos; crença do Setor sobre diversidade (por hipótese) |
| `sma_fpga/tracos.py` | banco de traços: corrente por cifragem de cada configuração, hipóteses do Jean |
| `sma_fpga/atacante.py` | atacante real (CPA do Jean, ingênuo e normalizador) e a sombra do Trigger |
| `sma_fpga/simulador.py` | o ambiente: setores, ICAP única, orçamento, ameaça, módulos autenticados; modelo antigo de contagem |
| `sma_fpga/ambiente_cpa.py` | nível 1: o atacante real no ambiente, juiz da chave, sem reaproveitar traços |
| `sma_fpga/ambiente_limite.py` | nível 2: modelo-limite do CPA agregado, réplicas para N maior que os setores reais |
| `sma_fpga/calibracao.py` | calibração contra o CPA real: previsor da sombra (kappa) e juiz do nível 2 (rho_ef, ruído) |
| `sma_fpga/autenticacao.py` | etiqueta HMAC de cada módulo e verificação antes da ICAP (modelado) |
| `sma_fpga/logica.py` | o raciocínio dos três agentes, com os dois Triggers (contagem e sombra) |
| `sma_fpga/agentes_maspy.py` | o SMA em MASPY: ambiente `FPGA`, agentes, mensagens pelo canal do MASPY e o relógio |
| `sma_fpga/motor.py` | a mesma lógica em Python puro, para os experimentos em massa |
| `sma_fpga/politicas.py` | linhas de base e o central informado (informação completa; referência ideal da QP3) |
| `sma_fpga/central_justo.py` | o central justo (QP3): a informação do SMA, com a decisão centralizada |
| `sma_fpga/niveis.py` | avaliação em dois níveis: calibração, QP1, validação, QP2, QP3, duração da troca |
| `sma_fpga/experimentos.py`, `premissa_invalidacao.py` | modelo antigo de contagem e o teste da premissa (histórico) |
| `sma_fpga/demo.py` | demonstração em MASPY |
| `ferramentas/` | rodadas longas com CPA real (até 99.950 cifragens), "trocar sempre" e detecção, custos e sensibilidade ([abaixo](#rodadas-longas-com-cpa-real-100-mil-cifragens)) |
| `dados/vivado_2026_2/`, `dados/vivado_2025_2/` | `power.csv`, `pts.hex` e relatórios de área, tempo e potência |
| `dados/vivado_2026_2_longo/` | traços longos (99.995) de a0b0, a1b0, a0b1 e a1b1, comprimidos, e os textos claros |

### Decisão técnica: MASPY e reprodutibilidade

O MASPY roda cada agente em uma thread e não tem passo síncrono. O `Relogio` (em `agentes_maspy.py`) faz o
papel do tempo do ambiente: avança um passo, avisa os agentes na ordem do protocolo (Setores → Trigger →
Escolha) e só avança de novo quando todos os planos e mensagens daquele passo terminaram (uma barreira que conta
objetivos postados e mensagens enviadas). Assim o SMA em MASPY é determinístico para uma semente. Os agentes
são agentes MASPY de verdade (planos `@pl`, crenças vindas de perceptos, mensagens `tell` e ação no ambiente);
a decisão em si fica em `logica.py`, que o motor puro também usa. O teste `tests/test_equivalencia_maspy.py`
roda o MASPY e o motor puro nos mesmos casos (modelo antigo, nível 1 com o CPA real e nível 2) e confere que
decisões, mensagens e métricas são iguais.

Log da demonstração: o MASPY não imprime na hora; Admin, ambiente e agentes põem as mensagens numa fila que
uma thread do Admin esvazia em lotes, e as linhas do protocolo iam direto para o terminal, por isso saíam
antes. Agora as linhas do protocolo entram na mesma fila e o log sai na ordem dos fatos.

## Setores e módulos (hardware)

Detalhes, arquivos e o fluxo em [hw/README.md](hw/README.md). Resumo:

- **Setor A, S-boxes** (as 16 do SubBytes e as 4 da expansão de chave). Responde às hipóteses `sbox_*`.
  Módulos: A0 tabela em BRAM, A1 tabela em LUTs (`-max_bram 0`), A2 S-box calculada em GF((2⁴)²).
- **Setor B, registrador de estado + AddRoundKey.** Responde às hipóteses `reg_*`. Módulos: B0 do Jean,
  B1 registrador antes da AddRoundKey, B2 registrador ping-pong.
- Expansão de chave e MixColumns não viraram setores (com a chave fixa a expansão não muda o CPA; nenhuma
  hipótese aponta para o MixColumns). Nada de mascaramento.
- Cada módulo é medido como o AES inteiro com só aquele setor trocado e o outro no módulo 0. As **9
  combinações** foram simuladas (Vivado 2026.2, 5.000 cifragens cada), então o ambiente tem o traço real de
  qualquer combinação de módulos, sem aproximação.
- A base e a nobram foram rodadas de novo no 2026.2 (a0b0 e a1b0) e comparadas com o 2025.2.
- **Critério de diversidade** (escolha deste trabalho): na ordem 0, 1, 2, um módulo entra no catálogo de uso
  se a correlação dos seus traços com cada módulo já aceito do setor for ≤ 0,80 nas janelas 1 e 11 (base ×
  quick = 0,92 e 0,93); de preferência, com outra hipótese dominante. Quem não passa fica fora do catálogo de
  uso, mas medido (e entra na QP2).
- **Os setores não são independentes no FPGA**: a S-box só fica em BRAM com o registrador do Jean (B0); com
  B1 ou B2 ela vai para LUTs. Como as 9 combinações foram medidas, o ambiente usa o traço real de cada uma.
- A **quick** saiu do catálogo e fica no `catalogo.csv` como linha medida, `fora_do_catalogo = 1`: só muda
  diretivas de compilação, os traços têm correlação 0,92 com a base e a mesma hipótese vaza.

## O atacante no ambiente e a avaliação em dois níveis

O atacante "de verdade" é parte do ambiente (PI §3) e os agentes não o observam (PI §5). Ele é o **juiz**:
recebe, a cada cifragem, a próxima linha do `power.csv` da configuração ativa, roda o CPA do Jean sobre o que
registrou e diz quando tem a chave inteira (os 16 bytes certos numa das 4 hipóteses). Duas versões:
**ingênuo** (junta tudo e centra pela média geral, exatamente o CPA do Jean) e **normalizador** (subtrai a
média de cada trecho; trecho = cifragens seguidas sob a mesma configuração).

- **Nível 1, CPA real** (`ambiente_cpa.py`): cenários de até 4.950 cifragens, cada traço usado uma vez, em
  ordem sorteada pela semente. É a verdade de referência.
- **Nível 2, modelo-limite** (`ambiente_limite.py`): aproximação gaussiana do CPA agregado. Cada trecho soma
  ao sinal do atacante n × rho_ef × desvio, por hipótese e por byte, e o sinal de uma hipótese é o do pior
  byte (a chave inteira pede os 16). A chave cai quando z = sinal ÷ sqrt(Σ n·desvio²) mais um passeio
  aleatório de ruído passa de um limiar. O ruído é o do próprio estimador do CPA: renova-se com os traços
  novos, então, quando o progresso fica perto de 1 por um tempo, o atacante tem várias chances, como no CPA
  real. Detalhes em "Calibração e validação" abaixo. Depois de validado nos cenários curtos, é usado até
  100.000 cifragens, 30 sementes e N = 2, 4 e 8. Com mais setores do que os 2 reais, os extras são
  **réplicas**: cada par (A, B) é um núcleo AES independente com os mesmos módulos medidos e um atacante que o
  mede separadamente (aproximação, pior caso); a ICAP é uma só.
- **Métrica**: cifragens até o comprometimento (censurada no fim do horizonte) e o custo (trocas, trocas
  desnecessárias, orçamento).

### Calibração e validação (`python -m sma_fpga.niveis --calibrar`)

- O CPA real roda com cada configuração fixa, em 30 ordens das cifragens, e anota quando acerta os 16 bytes
  em cada hipótese. Os quantis contam as ordens que não quebraram (descartá-las puxava a mediana para baixo:
  a B1 quebra em só 7 de 30 ordens até 4.950).
- **O rho médio do palpite certo não prevê o CPA em todas as configurações.** Na B1, `reg_load` tem rho 0,21,
  mas os palpites errados correlacionam tanto quanto o certo ("fantasmas") e a hipótese nunca dá a chave; a
  que quebra (`reg_last`) tem rho médio 0,16, mas um byte com 0,04. Pelo rho médio, a B1 cairia com ≈ 610
  cifragens; no CPA real, a mediana passa de 4.950.
- Por isso o **juiz** (nível 2, a razão real das métricas e o central informado) usa rho_ef por hipótese e
  byte: o perfil medido dos 16 bytes, na escala que reproduz a mediana medida daquela hipótese. Hipótese que
  nunca quebra recebe um valor igual nos 16 bytes: o maior vazamento compatível com 0 de 30 (**suposição**
  pessimista para o defensor). O tamanho do ruído reproduz o espalhamento medido (desvio do log ≈ 0,30).
- A **sombra do Trigger** continua com o rho médio que ela mesma mede (é o que um agente consegue observar) e
  prevê por N ÷ (kappa × n_de_rho(rho)), com kappa do quantil de 10%. Na B1 ela superestima o atacante.
- A **validação** compara nível 1 e nível 2 nos mesmos cenários curtos, mesmas sementes, por célula (política
  × atacante); o resultado está no `resumo.md`.

## O Setor: utilidade de cada módulo

U(m) = w1 × ganho_seguranca(m) − w2 × custo da troca − w3 × custo de operação(m), com
ganho_seguranca(m) = proteção útil × diversidade × frescor e proteção útil = (limite(m) − a) ÷ (maior limite
do catálogo − a), a = antecipação (as cifragens que uma troca leva). O Trigger pede a próxima troca quando
exposição + a chega ao limite, então um módulo protege só limite − a cifragens depois de entrar; com limite ≤ a
ele chega vencido (o Trigger pede outra troca no mesmo passo) e o Setor nem o considera candidato. Caso real:
a A1 tem q10 = 300 e a troca leva 400 cifragens. Com a = 0 é a fórmula antiga.

**Reserva de diversidade** (regra desde 06/12/2026): se **nenhum** outro módulo do setor protege além da troca, o
Setor ainda propõe o de melhor utilidade entre os que têm traços diferentes, em vez de não propor nada. No catálogo
{A0, A1} × {B0} com troca de 400 cifragens, isso leva o SMA de 750 para 15.300 cifragens contra o atacante ingênuo.
**Efeito colateral:** a Escolha não distingue essa proposta de uma útil, e ela pode ocupar a ICAP na frente da troca
útil do outro setor. Em {A0, A1} × {B0, B1}, contra o normalizador e com troca de 400, o atacante passa a ter a chave
até 4.950 cifragens em 30 de 30 ordens (11 de 30 sem a reserva), porque a primeira troca para a B1 sai 800 cifragens
mais tarde. `reserva_diversidade=False` reproduz a regra anterior.

O custo de operação é a corrente média relativa à base com o módulo ativo, não a área: com DFX, a região de
cada setor tem o tamanho do maior módulo, qualquer que seja o ativo (ver [hw/README.md](hw/README.md)).

## Os dois Triggers

Os dois só usam os próprios perceptos e nunca leem o estado do atacante do ambiente. Os dois antecipam a
duração de uma troca (d × B cifragens): preveem a situação no fim de uma troca que comece agora.

- **Contagem** (PI §6): a exposição de cada setor é o número de cifragens desde a última troca dele (pior
  caso), comparada ao limite do módulo no catálogo; zera na troca. A urgência é (exposição + antecipação) ÷
  limite, e o log mostra as duas parcelas ("exposição=0 + 400 previstas até o fim da troca, limite 600").
- **Atacante sombra**: roda o CPA do Jean com a chave conhecida sobre as leituras de `potencia(W)` que
  percebeu (suposição: o chip mede o próprio consumo a cada cifragem, por exemplo com um sensor interno), na
  versão normalizadora, por hipótese. Prevê o progresso do atacante como N ÷ (kappa × n_de_rho(rho do palpite
  certo)). Como não zera nada, vê o efeito "pausa": depois de uma troca, a evidência antiga só deixa de crescer
  (e é diluída pelos traços novos). A urgência de um setor é o maior progresso entre as hipóteses dele
  (setor A: `sbox_*`; setor B: `reg_*`). As leituras chegam com os módulos ativos durante aquelas cifragens
  (percepto `leituras(tipo, a, b, c)`): no passo em que uma troca termina, `estado(atual)` já é o módulo novo,
  mas as cifragens ainda foram feitas no antigo. Rotular pelo estado atual punha o degrau de nível dentro do
  trecho e cegava a sombra depois de cada troca (defeito corrigido nesta versão, com teste).

O limite do catálogo (Trigger contagem) e o kappa da sombra vêm da mesma fonte: o quantil de 10% das
cifragens até a chave no CPA real com o módulo fixo (o TTD90 do Jean pede 90% de acerto e fica acima da
primeira quebra).

## Módulos autenticados

Definição: o bitstream parcial de cada módulo tem uma etiqueta de autenticação (HMAC-SHA256 com uma chave do
dispositivo, sobre o nome e o bitstream) gerada na montagem do catálogo; `trocarmodulo` verifica a etiqueta
antes de carregar pela ICAP e recusa módulo sem etiqueta, adulterado, assinado com outra chave ou com o nome
trocado. O catálogo é fechado. O tempo de verificação é parâmetro (`Config.t_verif_ms`, suposição, padrão 0;
sensibilidade com 10 e 40 ms). Há teste que tenta carregar módulos forjados.

**Modelado na simulação, não implementado em hardware; o suporte do Zynq-7000/Vivado à autenticação de
bitstream parcial ainda precisa ser confirmado.** Os "bitstreams" do código são bytes simulados (não existe
bitstream parcial do AES) e a chave é de teste.

## O que é medido, projetado ou suposto

| Grandeza | Valor | Origem |
|---|---|---|
| Traço de cada combinação de módulos (9) | `dados/vivado_2026_2/*/power.csv` | **medido em simulação**, Vivado 2026.2 |
| rho por hipótese, TTD90, cifragens até a chave | `dados/combinacoes_2026_2.csv`, `catalogo_setores.csv` | **medido em simulação** + CPA do Jean |
| Área e folga de tempo | `hw/README.md` | **relatório do Vivado 2026.2** |
| Custo de operação do módulo (utilidade do Setor) | corrente média relativa à base, janelas 1 e 11 | **medido em simulação** (estimativa do Vivado) |
| Área reservada com DFX | a do maior módulo de cada setor, qualquer que seja o ativo | **AMD UG909** ("Create a Floorplan for the Reconfigurable Region") |
| Bitstream parcial | 383.476 B, do bloco de bancada, igual para todos | **suposição** sobre dado de outro circuito |
| Tempo de troca | 0,96 / 38 / 83 ms (padrão: 38 ms); bloco `troca` do `niveis.py` varre 0,96, 10, 20, 38 e 83 ms | **projeção** (tamanho ÷ taxas de ICAP da literatura) |
| Tempo de verificar a etiqueta | 0 ms (sensibilidade: 10 e 40 ms) | **suposição** |
| Taxa de cifragens do serviço | 10.000 por segundo (uma troca de 38 ms = 380 cifragens, executada em 8 passos = 400) | **suposição** |
| Cifragens por passo | 50 | escolha de discretização |
| Ameaça intermitente | começa com p = 0,02 e termina com p = 0,05 por passo | **suposição** |
| Sensor interno de consumo (Trigger sombra) | uma leitura por cifragem, nas janelas 1 e 11 | **suposição** |
| Setor → hipóteses (A: `sbox_*`, B: `reg_*`) | usado pela sombra para escolher o setor | **suposição**, conferida com o catálogo |
| Réplicas para N > 2 | núcleos independentes, atacante por núcleo | **aproximação** |
| kappa da sombra; rho_ef e ruído do juiz | `dados/calibracao_2026.json` (e `_2025`) | **calibrado** com o CPA real |
| Hipótese que nunca quebra em 30 ordens | maior vazamento compatível com 0/30 | **suposição** (pessimista para o defensor) |
| Critério de diversidade | correlação ≤ 0,80 nas duas janelas com cada módulo já aceito do setor | **escolha deste trabalho** |
| Pesos da utilidade, limiar, níveis, frescor | w = 1 / 0,1 / 0,5; 0,6 (0,6 / 0,8 / 0,95); 1 − 0,5^idade | **suposição** |
| Proteção útil de um módulo (utilidade do Setor) | (limite − antecipação) ÷ (maior limite − antecipação); módulo com limite ≤ antecipação só é candidato pela reserva de diversidade | **escolha deste trabalho** |
| Traços longos de a0b0, a1b0, a0b1, a1b1 e a2b1 | 99.995 por combinação; os quatro primeiros em `dados/vivado_2026_2_longo/` (comprimidos), o a2b1 fora do repositório | **medido em simulação**, Vivado 2026.2 |
| Detector da linha de base "detecção" | acerta 90% e dá alarme falso em 1% dos passos | **suposição** |

## Linhas de base e controladores centrais

Níveis 1 e 2: `nunca` (nunca troca), `sempre` (uma troca atrás da outra, em rodízio), `mais_seguro_fixo` (cada
setor no módulo de maior limite desde o início; em 2026, A2 + B1), `fixo_barato` (a configuração de menor
corrente entre as que o CPA real não quebra em pelo menos metade das ordens; em 2026, A0 + B1; em 2025, nenhuma
resiste e fica a base) e dois controladores centrais (QP3; cada um é um decisor só e não troca mensagens):

- `central_informado` (em versões anteriores, `central`): informação completa. Vê se a ameaça está ativa, a
  composição dos traços que o atacante registrou e o rho_ef de cada configuração (o modelo do juiz, com o limite
  do quantil de 10%), e escolhe a troca que deixa o menor progresso projetado do atacante. É a referência ideal.
- `central_justo_contagem` e `central_justo_sombra` (`central_justo.py`): a informação do SMA da mesma variante,
  com a decisão centralizada. Na montagem, recebe as mesmas peças que o SMA monta (o Trigger da variante, com o
  previsor da sombra, e os Setores, com o catálogo por módulo, a crença de diversidade, a proteção útil e o peso
  da corrente); na execução, só a `Percepcao` (há teste de que ele não alcança o simulador e de que as mesmas
  percepções dão as mesmas decisões). A urgência de cada setor é a do Trigger e o módulo novo é o do Setor; o que
  muda é a organização: com a ICAP livre, ele escolhe o setor cujo plano (esta troca e a próxima que a fila
  permite) deixa a menor urgência máxima projetada entre todos os setores (empatada a máxima, a menor segunda, e
  assim por diante; depois a corrente) e pode trocar antes do limiar se o plano sem troca mostrar que outro setor
  passaria do limite com a ICAP ocupada.

## Resultados

Tabelas completas em `resultados/niveis/2026/resumo.md` (e `2025/` para o circuito inteiro) e em
`resultados/catalogo_setores.md`. 30 sementes por célula, ameaça contínua,
catálogo {A0, A1, A2} × {B0, B1}. Cifragens até o atacante ter a chave, mediana (fração comprometida);
4.950 e 100.000 = não teve a chave até o fim. Corrente: média da configuração ativa nas janelas 1 e 11, ao
longo do cenário (a energia de cada reconfiguração não entra).

| | Trigger contagem | Trigger sombra | nunca (A0+B0) | sempre | central informado | mais seguro fixo (A2+B1) | fixo barato (A0+B1) |
|---|---|---|---|---|---|---|---|
| Nível 1, ingênuo | 4.950 (0%), 12 trocas, 149 mA | 4.950 (17%), 5,5 trocas, 149 mA | 750, 55 mA | 4.950 (0%), 105 mA | 4.950 (0%), 2 trocas, 171 mA | 4.950 (0%), 182 mA | 4.950 (23%), 72 mA |
| Nível 1, normalizador | 4.950 (0%), 12 trocas, 149 mA | 4.950 (20%), 5,4 trocas, 149 mA | 750, 55 mA | 900, 69 mA | 4.950 (0%), 5 trocas, 153 mA | 4.950 (0%), 182 mA | 4.950 (23%), 72 mA |
| Nível 2, ingênuo | 100.000 (7%), 233 trocas, 148 mA | 100.000 (13%), 200 trocas, 120 mA | 825, 55 mA | 100.000 (7%), 103 mA | 100.000 (7%), 4 trocas, 82 mA | 7.950\*, 182 mA | 6.400, 72 mA |
| Nível 2, normalizador | 5.925, 14 trocas, 143 mA | 4.375, 6,3 trocas, 151 mA | 825, 55 mA | 1.025, 78 mA | 8.450, 14 trocas, 138 mA | 7.950\*, 182 mA | 6.400, 72 mA |

\* a2b1 não quebrou em nenhuma ordem medida; o valor do nível 2 vem da suposição pessimista do juiz.

- Os dois Triggers atrasam o atacante normalizador até o fim do nível 1 na maioria das ordens e de 5 a 7
  vezes no horizonte longo, mas não impedem a chave. O ganho vem dos módulos resistentes (A2, B1).
- **Área não é vantagem de ninguém**: com DFX, a região de cada setor tem o tamanho do maior módulo (UG909),
  então o SMA reserva a área de A2 e B1 de qualquer jeito. O custo que muda com o módulo ativo é a corrente.
- **Na corrente, o SMA só compensa no horizonte curto** (até 4.950: a contagem empata com o mais seguro fixo
  gastando 18% menos) **e contra o atacante ingênuo**. Contra o normalizador no horizonte longo, fixar A0 + B1
  dá a mesma proteção com metade da corrente, sem trocar. É um resultado negativo válido.
- **Duração da troca** (bloco `troca`, de 50 a 850 cifragens; critério compensa / perde / troca em
  `niveis.classificar`): em relação ao fixo barato, o SMA compensa na corrente só contra o atacante ingênuo,
  quando a troca leva até 250 cifragens (nos dois Triggers, níveis 1 e 2); contra o normalizador, em nenhuma das
  durações testadas. Até 250 cifragens a A1 ainda é candidata e o SMA alterna módulos baratos (bom contra o
  ingênuo, ruim contra o normalizador, com centenas de trocas); de 500 em diante, em parte das ordens a chave sai
  antes de a proteção entrar (contra o ingênuo, contagem, nível 1: 2, 14 e 25 de 30 ordens com 500, 650 e 850
  cifragens), e nas demais o SMA segura até o fim.
- A sombra troca metade das vezes que a contagem, com menos trocas desnecessárias, e cai antes.
- QP2: passar no critério de diversidade não basta para proteger: a A1 é diferente da A0, mas não protege além
  da própria troca de 400. Alternada com a A0 pela reserva, em {A0, A1} × {B0} ela adia a quebra contra o ingênuo
  (contagem, nível 2: 825 → 18.400 cifragens) e muito pouco contra o normalizador (825 → 1.300). A B2, fora do
  critério, nunca é escolhida pelo SMA; com setores acoplados, a sombra pode pedir troca do setor errado.
- QP3, separando organização e informação:
  - **Organização (SMA × central justo, a mesma informação):** com N = 2, centralizar não muda a proteção (a
    sombra decide igual ao SMA em todas as sementes contra o normalizador; nos outros casos, faixas sobrepostas e
    até 4 mA de diferença). Contra o normalizador, também não muda com N = 4 e 8. Contra o ingênuo, com vários
    núcleos na mesma ICAP, o central ajuda (N = 4, ameaça contínua: 67% × 83 a 100% de comprometidos), com mais
    trocas. A explicação provável é a regra dele, que olha duas trocas à frente (não testamos isso isolado).
  - **Custos:** o central é um decisor só e não troca mensagens; o SMA troca de 17 a 875 por execução com N = 2
    (é o custo de distribuir a decisão). A latência, contada nos dois desde que a urgência passa do limiar, é
    parecida com N = 2; com 8 setores e ameaça intermitente, o SMA termina as trocas antes (contagem, ingênuo:
    110 × 217 ms).
  - **Informação (central justo × central informado):** com N = 2, o informado protege mais contra o normalizador
    (8.450 × 4.375 a 6.450) e segura o ingênuo com 4 trocas em vez de ≈ 200. Com N = 4 e 8 na ameaça
    intermitente, fica pior que o justo: a regra dele atende só o núcleo mais avançado.
  - Com N = 4 e 8 e uma ICAP, na ameaça contínua, nenhuma política passa de ≈ 600 a 800 cifragens contra o
    normalizador.
- QP1 contra o central justo da mesma variante: nos três cenários, o SMA compensa só com troca de 300 cifragens
  (contagem). A sombra decide igual ou compensa na maioria das células; a contagem perde na maioria, em geral por
  pouco.
- Validação do nível 2: diferença média das medianas de 3% (2026) e 7% (2025); contra o normalizador, o nível
  2 é pessimista para os Triggers (sombra: 77% comprometidos × 20% no CPA real).

## Rodadas longas com CPA real (100 mil cifragens)

O nível 1 do `niveis.py` para em 4.950 cifragens. Para ir além sem o modelo-limite, as combinações a0b0, a1b0, a0b1,
a1b1 e a2b1 foram simuladas no Vivado até 99.995 traços cada. O atacante, os agentes e os parâmetros são os do nível 1,
com 30 ordens de traços e ameaça contínua. "SMA" aqui é o Trigger contagem; mediana de cifragens até a chave.

**Módulos fracos, {A0, A1} × {B0}** (só o setor A troca; as duas configurações fixas quebram). Todas as células
quebraram em 30 de 30 ordens. Dados: `resultados/niveis/2026/sma_a0a1b0_100k_*.csv`.

| | A0+B0 fixo | A1+B0 fixo | SMA, troca de 50 a 200 | SMA, troca de 400 | SMA, troca de 850 |
|---|---|---|---|---|---|
| Atacante ingênuo | 750 | 425 | 15.475 | 15.300 | 750 |
| Atacante normalizador | 750 | 425 | 1.550 | 1.375 | 750 |
| Corrente (ingênuo / normalizador) | 55 mA | 73 mA | 61 / 60 mA | 64 / 62 mA | 56 mA |

O SMA adia a quebra, não a impede. Boa parte do ganho contra o ingênuo vem de ele não descontar a diferença de
corrente média entre A0 e A1; o número conservador é o do normalizador (2,1 e 3,6 vezes os fixos).

**Os dois setores trocando, {A0, A1} × {B0, B1}.** As quatro configurações fixas quebram, e todas as células quebraram
em 30 de 30 ordens. Dados: `resultados/niveis/2026/sma_a0a1b0b1_100k_*.csv` e `baselines_a0a1b0b1_100k_*.csv`.

| | A0+B0 fixo | A1+B0 fixo | A0+B1 fixo | A1+B1 fixo |
|---|---|---|---|---|
| Cifragens até a chave (os dois atacantes) | 750 | 425 | 4.500 | 2.725 |
| Corrente | 55 mA | 73 mA | 72 mA | 77 mA |

| Atacante | Política | troca de 50 | 100 | 200 | 400 | 850 |
|---|---|---|---|---|---|---|
| ingênuo | SMA | 25.200 | 27.475 | 17.250 | 32.100 | 750 |
| ingênuo | trocar sempre | 17.975 | 18.875 | 17.425 | 18.025 | 750 |
| ingênuo | resposta à detecção | 18.250 | 18.900 | 18.425 | 19.950 | 750 |
| normalizador | SMA | 1.875 | 1.775 | 1.575 | 1.450 | 750 |
| normalizador | trocar sempre | 1.350 | 1.450 | 1.200 | 1.100 | 750 |
| normalizador | resposta à detecção | 1.325 | 1.350 | 1.200 | 1.100 | 750 |

- **Contra o ingênuo** o SMA ganha das quatro fixas (com troca de 50 a 400, de 3,8 a 7,1 vezes a melhor, A0+B1), com
  68 a 70 mA contra 72 mA dela. Contra "trocar sempre" e a detecção, ordem a ordem (teste do sinal pareado), ele fica à
  frente com troca de 50, 100 e 400 (p ≤ 0,043) e não há diferença com 200.
- **Contra o normalizador** o SMA fica à frente das duas políticas com troca de 50 a 200 (p < 0,001), mas **perde para
  as fixas A0+B1 e A1+B1** (com troca de 50, a diferença para a A1+B1 não é clara ordem a ordem).
- Os dois setores trocam: com troca de 200 e o ingênuo, em média 55 trocas no setor A e 27 no setor B por ordem.
- Em relação ao catálogo {A0, A1} × {B0}, o SMA contra o ingênuo sobe de 15.475 para 25.200 a 27.475 com troca de 50 e
  100; com 200 fica em 17.250, sem diferença clara.
- Ressalvas: em 1 das 30 ordens a chave sai com 350 cifragens, antes de a proteção entrar; o resultado do SMA não varia
  de forma monótona com a duração da troca, e o motivo não foi investigado; ameaça intermitente, custos e sensibilidade
  não foram rodados neste catálogo.

**Módulos mais resistentes, {A0, A2} × {B1}** (o CSV desta rodada não está no repositório; refaça com
`ferramentas/sma_longo.py`), nos dois atacantes:

| | A0+B1 fixo | A2+B1 fixo | SMA, troca de 50 a 400 |
|---|---|---|---|
| Ordens quebradas | 30 de 30 (mediana 4.500) | 0 de 30 | 0 de 30 |
| Corrente | 72 mA | 182 mA | 153 mA, 129 trocas |

Isso **contradiz o nível 2** em dois pontos: o A2+B1 não quebrou em 99.950 cifragens (o juiz supõe o pior caso e
estimava 7.950), e o A0+B1 fixo quebra (mediana 4.500), então a frase acima de que ele dá no horizonte longo a mesma
proteção que o SMA não se sustenta neste catálogo. Falta recalibrar o nível 2, o que pede traços longos das outras
combinações. Nada mostra que o A2+B1 nunca quebre: uma das hipóteses ainda avançava no fim.

**Catálogos fracos em 4.950 cifragens** (`catalogos_fracos_n1*.csv`; {A0,A1}×{B0}, {A0,A1,A2}×{B0}, {A0,A1}×{B0,B1} e
{A0,A1}×{B0,B2}): com troca de 50 a 200, o ingênuo não teve a chave contra o SMA em nenhum; o normalizador teve em
todos (medianas de 950 a 2.075). Nessas durações, onde o catálogo tem um módulo forte (A2, B1), a melhor configuração
fixa que o usa protege mais que o SMA contra o normalizador.

**Como refazer** (a partir da raiz). Não precisa do Vivado: os traços longos de a0b0, a1b0, a0b1 e a1b1 vêm no
repositório. Cada processo das rodadas longas chega a ≈ 4 GB de RAM (`--trabalhadores`, padrão 4).

```bash
python -m ferramentas.montar_banco_longo                      # descomprime os traços longos em banco_longo/
python -m ferramentas.comparar_longo                          # tabelas e testes dos CSVs do repositório
python -m ferramentas.comparar_longo --banco banco_longo      # e conta as trocas por setor
python -m ferramentas.sma_longo --banco banco_longo --catalogo "A0,A1;B0,B1" --saida <csv>            # SMA e fixas
python -m ferramentas.sma_longo_baselines --banco banco_longo --catalogo "A0,A1;B0,B1" --saida <csv>  # sempre e detecção
python -m ferramentas.sma_catalogos_fracos --saida <csv>      # não precisa do banco longo
python -m ferramentas.qp3_custos --saida <csv> --conferir     # latência, ICAP e mensagens (nível 2)
```

Os dois comandos de comparação aceitam `--atacante normalizador`, e `--catalogo "A0,A1;B0"` refaz o catálogo em que só
o setor A troca. Para gerar os traços de novo no Vivado (várias horas; os textos são o `pts_100000.hex.gz` da pasta dos
traços longos, descomprimido na pasta de trabalho):

```bash
XSIM_VIVADO=1 MAXTENT=25 bash hw/vivado/run_longo.sh "a1b1" 5 5   # ver o cabeçalho do script
python -m ferramentas.juntar_pedacos --destino <pasta> a1b1
```

O `sma_longo_baselines.py` também faz a ameaça intermitente (`--ameaca intermitente`) e a sensibilidade ao limiar e ao
atraso de disparo (`--politicas`, ver o [guia](GUIA_DO_CODIGO.md#91-rodadas-longas-com-cpa-real-ferramentas)).

## Limitações

Simulação de uma família de FPGA (Zynq-7000) e de um circuito pequeno; potência estimada, não medida; dois
setores reais, com réplicas para N maior; o atacante usa as 4 hipóteses do Jean (um atacante que ataque cada
configuração separadamente seria mais forte que o normalizador); DFX não feito no AES; tempo de reconfiguração
projetado; autenticação modelada; o protótipo discretiza o tempo; o juiz do nível 2 é um modelo calibrado (erro
médio de 4 a 7% na validação, maior em células isoladas) e supõe o pior caso para hipóteses que não quebraram
nos dados; a sombra prevê pelo rho médio, que erra na B1. Os limites dos Triggers e do Setor são por módulo,
medidos com o outro setor no módulo 0, mas os setores são acoplados (com a B1, a S-box sai da BRAM e a A0 deixa
de vazar pelas `sbox_*`); o Trigger contagem conta a A0 contra 600 mesmo com a B1 ativa. Corrigir exige que cada
setor saiba o módulo do outro. Nada foi validado em hardware.
