# Avaliação em dois níveis (Vivado 2025.2, circuito inteiro)

Gerado por `python -m sma_fpga.niveis`. Tudo é simulação (potência estimada pelo Vivado). Métrica: cifragens até o atacante ter a chave inteira (censurada no fim do horizonte); custo: trocas.
Sementes por célula: 30. Calibração: `dados/calibracao_2025.json`.

Corrente média (mA): média, ao longo do cenário (até a chave ou o fim), da corrente da configuração ativa nas janelas 1 e 11 (estimativa do Vivado; a energia da própria reconfiguração não entra). É o único custo de operação que muda com o módulo ativo. A área não diferencia as políticas: com reconfiguração parcial (DFX), a região de cada setor tem tamanho fixo e precisa caber o maior módulo do catálogo (AMD UG909, "Create a Floorplan for the Reconfigurable Region"), e o SMA ainda paga o controlador da ICAP e o armazenamento dos bitstreams; fixar o módulo mais resistente não precisa de nada disso.

### Nível 1 (CPA real, ameaça contínua, até 4.950 cifragens): QP1

| atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|
| ingenuo | nunca | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 58.8 |
| ingenuo | mais_seguro_fixo | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| ingenuo | fixo_barato | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 58.3 |
| ingenuo | sma_sombra | 4950 (4950–4950) | 3% | 7.4 | 5.9 | 57.6 |
| ingenuo | central_justo_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 58.3 |
| ingenuo | central_justo_sombra | 4950 (4950–4950) | 3% | 7.4 | 5.9 | 57.6 |
| ingenuo | central_informado | 4950 (4950–4950) | 0% | 8.0 | 7.0 | 55.5 |
| normalizador | nunca | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| normalizador | sempre | 1200 (1012–1400) | 100% | 3.6 | 1.0 | 57.4 |
| normalizador | mais_seguro_fixo | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| normalizador | fixo_barato | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| normalizador | sma_contagem | 1200 (1012–1400) | 100% | 3.4 | 1.0 | 57.2 |
| normalizador | sma_sombra | 1225 (962–1438) | 100% | 1.6 | 0.0 | 57.9 |
| normalizador | central_justo_contagem | 1200 (1012–1400) | 100% | 3.4 | 1.0 | 57.2 |
| normalizador | central_justo_sombra | 1225 (962–1438) | 100% | 1.6 | 0.0 | 57.9 |
| normalizador | central_informado | 1200 (1012–1400) | 100% | 3.6 | 1.0 | 57.4 |

Nível 1: sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante: ingenuo, contagem: 30/30; ingenuo, sombra: 30/30; normalizador, contagem: 30/30; normalizador, sombra: 30/30.

### Validação do modelo-limite (mesmos cenários curtos, mesmas sementes)

| atacante | política | nível 1 (CPA real): mediana / comprometidos | nível 2 (limite): mediana / comprometidos |
|---|---|---|---|
| ingenuo | nunca | 900 / 100% | 950 / 100% |
| ingenuo | sempre | 4950 / 0% | 4950 / 3% |
| ingenuo | mais_seguro_fixo | 900 / 100% | 950 / 100% |
| ingenuo | fixo_barato | 900 / 100% | 950 / 100% |
| ingenuo | sma_contagem | 4950 / 0% | 4950 / 3% |
| ingenuo | sma_sombra | 4950 / 3% | 4950 / 10% |
| ingenuo | central_informado | 4950 / 0% | 4950 / 3% |
| normalizador | nunca | 900 / 100% | 950 / 100% |
| normalizador | sempre | 1200 / 100% | 1450 / 100% |
| normalizador | mais_seguro_fixo | 900 / 100% | 950 / 100% |
| normalizador | fixo_barato | 900 / 100% | 950 / 100% |
| normalizador | sma_contagem | 1200 / 100% | 1500 / 100% |
| normalizador | sma_sombra | 1225 / 100% | 1275 / 100% |
| normalizador | central_informado | 1200 / 100% | 1450 / 100% |

Diferença média das medianas: 7% (média de |log da razão| = 0.069); diferença média da fração comprometida: 1 pontos percentuais. A comparação é por célula (política × atacante): o modelo-limite não reproduz a sorte de cada ordem de cifragens.

### QP2, nível 1: módulos realmente diferentes por setor (até 4.950 cifragens)

| catalogo | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| {base} | ingenuo | sempre | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | sma_contagem | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | sma_sombra | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | central_informado | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sempre | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sma_contagem | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sma_sombra | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | central_informado | 900 (762–1050) | 100% | 0.0 | 0.0 | 51.3 |
| {base, nobram} | ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 58.8 |
| {base, nobram} | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 58.3 |
| {base, nobram} | ingenuo | sma_sombra | 4950 (4950–4950) | 3% | 7.4 | 5.9 | 57.6 |
| {base, nobram} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 8.0 | 7.0 | 55.5 |
| {base, nobram} | normalizador | sempre | 1200 (1012–1400) | 100% | 3.6 | 1.0 | 57.4 |
| {base, nobram} | normalizador | sma_contagem | 1200 (1012–1400) | 100% | 3.4 | 1.0 | 57.2 |
| {base, nobram} | normalizador | sma_sombra | 1225 (962–1438) | 100% | 1.6 | 0.0 | 57.9 |
| {base, nobram} | normalizador | central_informado | 1200 (1012–1400) | 100% | 3.6 | 1.0 | 57.4 |
| {base, quick} (diretiva) | ingenuo | sempre | 925 (800–1100) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | ingenuo | sma_contagem | 925 (800–1100) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | ingenuo | sma_sombra | 900 (800–1188) | 100% | 2.4 | 0.0 | 50.9 |
| {base, quick} (diretiva) | ingenuo | central_informado | 925 (800–1100) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sempre | 900 (750–1138) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sma_contagem | 900 (750–1138) | 100% | 2.7 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sma_sombra | 925 (750–1088) | 100% | 2.2 | 0.0 | 50.9 |
| {base, quick} (diretiva) | normalizador | central_informado | 900 (750–1138) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick, nobram} | ingenuo | sempre | 4950 (800–4950) | 43% | 8.3 | 6.7 | 53.7 |
| {base, quick, nobram} | ingenuo | sma_contagem | 925 (800–1100) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick, nobram} | ingenuo | sma_sombra | 900 (800–1188) | 100% | 2.4 | 0.0 | 50.9 |
| {base, quick, nobram} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 8.0 | 7.0 | 55.5 |
| {base, quick, nobram} | normalizador | sempre | 950 (750–1175) | 100% | 3.0 | 1.0 | 52.5 |
| {base, quick, nobram} | normalizador | sma_contagem | 900 (750–1138) | 100% | 2.7 | 1.0 | 50.8 |
| {base, quick, nobram} | normalizador | sma_sombra | 925 (750–1088) | 100% | 2.2 | 0.0 | 50.9 |
| {base, quick, nobram} | normalizador | central_informado | 950 (750–1175) | 100% | 3.0 | 1.0 | 52.5 |

### QP2, nível 2: módulos realmente diferentes por setor (até 100.000 cifragens)

| catalogo | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| {base} | ingenuo | sempre | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | sma_contagem | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | sma_sombra | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | ingenuo | central_informado | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sempre | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sma_contagem | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | sma_sombra | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base} | normalizador | central_informado | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| {base, nobram} | ingenuo | sempre | 14400 (13562–15400) | 100% | 35.6 | 20.3 | 58.7 |
| {base, nobram} | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| {base, nobram} | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| {base, nobram} | ingenuo | central_informado | 13500 (12750–15012) | 100% | 29.3 | 13.5 | 57.6 |
| {base, nobram} | normalizador | sempre | 1450 (1162–1638) | 100% | 4.0 | 1.0 | 57.5 |
| {base, nobram} | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| {base, nobram} | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| {base, nobram} | normalizador | central_informado | 1450 (1162–1638) | 100% | 4.0 | 1.0 | 57.5 |
| {base, quick} (diretiva) | ingenuo | sempre | 950 (812–1138) | 100% | 3.0 | 1.0 | 50.8 |
| {base, quick} (diretiva) | ingenuo | sma_contagem | 950 (812–1138) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | ingenuo | sma_sombra | 950 (812–1138) | 100% | 2.2 | 0.3 | 50.8 |
| {base, quick} (diretiva) | ingenuo | central_informado | 950 (812–1138) | 100% | 3.0 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sempre | 925 (725–1088) | 100% | 2.9 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sma_contagem | 925 (725–1088) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick} (diretiva) | normalizador | sma_sombra | 925 (762–1088) | 100% | 2.2 | 0.3 | 50.8 |
| {base, quick} (diretiva) | normalizador | central_informado | 925 (725–1088) | 100% | 2.9 | 1.0 | 50.8 |
| {base, quick, nobram} | ingenuo | sempre | 10500 (812–12238) | 100% | 19.5 | 9.8 | 54.0 |
| {base, quick, nobram} | ingenuo | sma_contagem | 950 (812–1138) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick, nobram} | ingenuo | sma_sombra | 950 (812–1138) | 100% | 2.2 | 0.3 | 50.8 |
| {base, quick, nobram} | ingenuo | central_informado | 13500 (12750–15012) | 100% | 29.3 | 13.5 | 57.6 |
| {base, quick, nobram} | normalizador | sempre | 1025 (725–1575) | 100% | 3.3 | 1.0 | 52.9 |
| {base, quick, nobram} | normalizador | sma_contagem | 925 (725–1088) | 100% | 2.8 | 1.0 | 50.8 |
| {base, quick, nobram} | normalizador | sma_sombra | 925 (762–1088) | 100% | 2.2 | 0.3 | 50.8 |
| {base, quick, nobram} | normalizador | central_informado | 1025 (725–1575) | 100% | 3.3 | 1.0 | 52.9 |

### Nível 2 (modelo-limite, até 100.000 cifragens): QP1

| ameaca | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| continua | ingenuo | nunca | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | ingenuo | sempre | 14400 (13562–15400) | 100% | 35.6 | 20.3 | 58.7 |
| continua | ingenuo | mais_seguro_fixo | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | ingenuo | fixo_barato | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| continua | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| continua | ingenuo | central_justo_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| continua | ingenuo | central_justo_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| continua | ingenuo | central_informado | 13500 (12750–15012) | 100% | 29.3 | 13.5 | 57.6 |
| continua | normalizador | nunca | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | normalizador | sempre | 1450 (1162–1638) | 100% | 4.0 | 1.0 | 57.5 |
| continua | normalizador | mais_seguro_fixo | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | normalizador | fixo_barato | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 |
| continua | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| continua | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| continua | normalizador | central_justo_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| continua | normalizador | central_justo_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| continua | normalizador | central_informado | 1450 (1162–1638) | 100% | 4.0 | 1.0 | 57.5 |
| intermitente | ingenuo | nunca | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | ingenuo | sempre | 46800 (39612–55788) | 100% | 117.8 | 75.8 | 59.0 |
| intermitente | ingenuo | mais_seguro_fixo | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | ingenuo | fixo_barato | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | ingenuo | sma_contagem | 49575 (38262–54100) | 100% | 113.8 | 73.5 | 58.6 |
| intermitente | ingenuo | sma_sombra | 47150 (36425–52375) | 100% | 77.0 | 50.5 | 58.5 |
| intermitente | ingenuo | central_justo_contagem | 49575 (38262–54100) | 100% | 113.8 | 73.5 | 58.6 |
| intermitente | ingenuo | central_justo_sombra | 47150 (36425–52375) | 100% | 77.0 | 50.5 | 58.5 |
| intermitente | ingenuo | central_informado | 45775 (37725–53738) | 100% | 83.5 | 40.7 | 58.2 |
| intermitente | normalizador | nunca | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | normalizador | sempre | 5800 (2888–10262) | 100% | 18.9 | 10.2 | 58.6 |
| intermitente | normalizador | mais_seguro_fixo | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | normalizador | fixo_barato | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 |
| intermitente | normalizador | sma_contagem | 4900 (3050–8438) | 100% | 16.4 | 11.1 | 58.2 |
| intermitente | normalizador | sma_sombra | 4250 (2162–7150) | 100% | 11.1 | 7.5 | 58.9 |
| intermitente | normalizador | central_justo_contagem | 4900 (3050–8438) | 100% | 16.4 | 11.1 | 58.2 |
| intermitente | normalizador | central_justo_sombra | 4250 (2162–7150) | 100% | 11.1 | 7.5 | 58.9 |
| intermitente | normalizador | central_informado | 5400 (2975–10225) | 100% | 10.1 | 2.8 | 56.2 |

Nível 2: sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante: continua, ingenuo, contagem: 30/30; continua, ingenuo, sombra: 30/30; continua, normalizador, contagem: 30/30; continua, normalizador, sombra: 30/30; intermitente, ingenuo, contagem: 30/30; intermitente, ingenuo, sombra: 30/30; intermitente, normalizador, contagem: 30/30; intermitente, normalizador, sombra: 30/30.

### QP3 (nível 2, até 100.000 cifragens): SMA × central justo × central informado

| N | ameaca | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) | mensagens (média) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | continua | ingenuo | nunca | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 1 | continua | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 | 115 |
| 1 | continua | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 | 49 |
| 1 | continua | ingenuo | central_justo_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 | 276 |
| 1 | continua | ingenuo | central_justo_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 | 257 |
| 1 | continua | ingenuo | central_informado | 13500 (12750–15012) | 100% | 29.3 | 13.5 | 57.6 | 269 |
| 1 | continua | normalizador | nunca | 950 (762–1100) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 1 | continua | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 | 13 |
| 1 | continua | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 | 6 |
| 1 | continua | normalizador | central_justo_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 | 28 |
| 1 | continua | normalizador | central_justo_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 | 24 |
| 1 | continua | normalizador | central_informado | 1450 (1162–1638) | 100% | 4.0 | 1.0 | 57.5 | 28 |
| 1 | intermitente | ingenuo | nunca | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 1 | intermitente | ingenuo | sma_contagem | 49575 (38262–54100) | 100% | 113.8 | 73.5 | 58.6 | 398 |
| 1 | intermitente | ingenuo | sma_sombra | 47150 (36425–52375) | 100% | 77.0 | 50.5 | 58.5 | 156 |
| 1 | intermitente | ingenuo | central_justo_contagem | 49575 (38262–54100) | 100% | 113.8 | 73.5 | 58.6 | 963 |
| 1 | intermitente | ingenuo | central_justo_sombra | 47150 (36425–52375) | 100% | 77.0 | 50.5 | 58.5 | 861 |
| 1 | intermitente | ingenuo | central_informado | 45775 (37725–53738) | 100% | 83.5 | 40.7 | 58.2 | 913 |
| 1 | intermitente | normalizador | nunca | 4125 (2212–6025) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 1 | intermitente | normalizador | sma_contagem | 4900 (3050–8438) | 100% | 16.4 | 11.1 | 58.2 | 57 |
| 1 | intermitente | normalizador | sma_sombra | 4250 (2162–7150) | 100% | 11.1 | 7.5 | 58.9 | 24 |
| 1 | intermitente | normalizador | central_justo_contagem | 4900 (3050–8438) | 100% | 16.4 | 11.1 | 58.2 | 135 |
| 1 | intermitente | normalizador | central_justo_sombra | 4250 (2162–7150) | 100% | 11.1 | 7.5 | 58.9 | 123 |
| 1 | intermitente | normalizador | central_informado | 5400 (2975–10225) | 100% | 10.1 | 2.8 | 56.2 | 140 |
| 2 | continua | ingenuo | nunca | 750 (650–950) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 2 | continua | ingenuo | sma_contagem | 825 (712–12962) | 100% | 16.4 | 9.2 | 56.0 | 61 |
| 2 | continua | ingenuo | sma_sombra | 850 (712–13588) | 100% | 15.8 | 8.1 | 55.4 | 36 |
| 2 | continua | ingenuo | central_justo_contagem | 825 (712–12962) | 100% | 16.4 | 9.2 | 56.0 | 255 |
| 2 | continua | ingenuo | central_justo_sombra | 850 (712–12988) | 100% | 14.8 | 7.7 | 55.2 | 252 |
| 2 | continua | ingenuo | central_informado | 825 (712–1138) | 100% | 3.7 | 1.9 | 53.9 | 57 |
| 2 | continua | normalizador | nunca | 750 (650–950) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 2 | continua | normalizador | sma_contagem | 775 (700–1100) | 100% | 2.6 | 1.0 | 55.4 | 13 |
| 2 | continua | normalizador | sma_sombra | 850 (650–1050) | 100% | 2.4 | 0.3 | 54.5 | 9 |
| 2 | continua | normalizador | central_justo_contagem | 775 (700–1100) | 100% | 2.6 | 1.0 | 55.4 | 35 |
| 2 | continua | normalizador | central_justo_sombra | 850 (650–1050) | 100% | 2.4 | 0.3 | 54.5 | 36 |
| 2 | continua | normalizador | central_informado | 775 (700–1088) | 100% | 2.5 | 1.0 | 53.9 | 35 |
| 2 | intermitente | ingenuo | nunca | 3650 (1738–5800) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 2 | intermitente | ingenuo | sma_contagem | 41625 (30312–51188) | 100% | 93.6 | 61.7 | 58.9 | 331 |
| 2 | intermitente | ingenuo | sma_sombra | 35050 (3425–46688) | 100% | 66.1 | 44.3 | 58.6 | 137 |
| 2 | intermitente | ingenuo | central_justo_contagem | 41625 (30312–51188) | 100% | 93.6 | 61.7 | 58.9 | 1489 |
| 2 | intermitente | ingenuo | central_justo_sombra | 30525 (3675–48462) | 100% | 62.2 | 41.8 | 58.2 | 1079 |
| 2 | intermitente | ingenuo | central_informado | 4700 (1738–26888) | 100% | 21.4 | 12.2 | 54.4 | 546 |
| 2 | intermitente | normalizador | nunca | 3650 (1738–5800) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 2 | intermitente | normalizador | sma_contagem | 3775 (1788–5912) | 100% | 13.4 | 10.2 | 58.6 | 50 |
| 2 | intermitente | normalizador | sma_sombra | 3625 (1475–5938) | 100% | 12.0 | 9.2 | 58.4 | 29 |
| 2 | intermitente | normalizador | central_justo_contagem | 3775 (1788–5912) | 100% | 13.4 | 10.2 | 58.6 | 208 |
| 2 | intermitente | normalizador | central_justo_sombra | 3625 (1475–5800) | 100% | 11.9 | 9.2 | 58.4 | 201 |
| 2 | intermitente | normalizador | central_informado | 3650 (1738–5900) | 100% | 5.2 | 2.3 | 53.7 | 203 |
| 4 | continua | ingenuo | nunca | 650 (600–750) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 4 | continua | ingenuo | sma_contagem | 700 (600–750) | 100% | 2.1 | 0.9 | 52.6 | 19 |
| 4 | continua | ingenuo | sma_sombra | 700 (600–888) | 100% | 2.2 | 0.5 | 52.4 | 15 |
| 4 | continua | ingenuo | central_justo_contagem | 700 (600–750) | 100% | 2.1 | 0.9 | 52.6 | 55 |
| 4 | continua | ingenuo | central_justo_sombra | 700 (600–888) | 100% | 2.2 | 0.5 | 52.5 | 59 |
| 4 | continua | ingenuo | central_informado | 700 (600–750) | 100% | 2.1 | 1.1 | 52.4 | 55 |
| 4 | continua | normalizador | nunca | 650 (600–750) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 4 | continua | normalizador | sma_contagem | 700 (600–750) | 100% | 2.1 | 0.9 | 52.6 | 19 |
| 4 | continua | normalizador | sma_sombra | 700 (600–888) | 100% | 2.2 | 0.5 | 52.4 | 15 |
| 4 | continua | normalizador | central_justo_contagem | 700 (600–750) | 100% | 2.1 | 0.9 | 52.6 | 55 |
| 4 | continua | normalizador | central_justo_sombra | 700 (600–888) | 100% | 2.2 | 0.5 | 52.4 | 58 |
| 4 | continua | normalizador | central_informado | 700 (600–750) | 100% | 2.1 | 0.9 | 52.4 | 55 |
| 4 | intermitente | ingenuo | nunca | 3650 (1588–5288) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 4 | intermitente | ingenuo | sma_contagem | 3425 (1512–6125) | 100% | 15.1 | 13.0 | 54.9 | 64 |
| 4 | intermitente | ingenuo | sma_sombra | 3525 (1562–6200) | 100% | 13.2 | 11.8 | 56.3 | 38 |
| 4 | intermitente | ingenuo | central_justo_contagem | 3325 (1512–6125) | 100% | 15.3 | 13.2 | 56.2 | 477 |
| 4 | intermitente | ingenuo | central_justo_sombra | 3725 (1550–6750) | 100% | 20.5 | 16.4 | 57.3 | 647 |
| 4 | intermitente | ingenuo | central_informado | 3650 (1588–5288) | 100% | 4.7 | 2.5 | 52.4 | 391 |
| 4 | intermitente | normalizador | nunca | 3650 (1588–5288) | 100% | 0.0 | 0.0 | 51.3 | 0 |
| 4 | intermitente | normalizador | sma_contagem | 3375 (1512–5588) | 100% | 12.6 | 9.9 | 54.8 | 55 |
| 4 | intermitente | normalizador | sma_sombra | 3250 (1438–5625) | 100% | 11.6 | 9.8 | 56.2 | 35 |
| 4 | intermitente | normalizador | central_justo_contagem | 3300 (1512–5312) | 100% | 11.4 | 9.7 | 56.2 | 350 |
| 4 | intermitente | normalizador | central_justo_sombra | 3375 (1425–5475) | 100% | 11.7 | 9.8 | 57.2 | 365 |
| 4 | intermitente | normalizador | central_informado | 3650 (1588–5288) | 100% | 4.6 | 2.2 | 52.4 | 388 |

### QP3: efeito da organização e efeito da informação

Organização: cada Trigger do SMA contra o central justo da mesma variante (a mesma informação; a decisão distribuída em três agentes ou centralizada em um). Informação: o central justo contra o central informado (a mesma decisão centralizada; o informado sabe se a ameaça está ativa, a composição dos traços do atacante e o rho de cada combinação). A classe é a do critério da QP1, do ponto de vista do primeiro: **compensa** = protege pelo menos tanto e gasta menos corrente; **perde** = o segundo protege pelo menos tanto e gasta igual ou menos; **troca** e **misto** como na QP1; **igual** = as mesmas trocas, nos mesmos passos, em todas as sementes (centralizar não muda a decisão, só as mensagens). Cada célula: mediana de cifragens até a chave (comprometidos, corrente). Mensagens: média por execução (o central conta 1 relato por setor por passo).

| N | ameaça | atacante | variante | SMA | central justo | organização (SMA × justo) | decisões iguais | mensagens SMA / justo | central informado | informação (justo × informado) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | continua | ingenuo | contagem | 14050 (100%, 58 mA) | 14050 (100%, 58 mA) | igual | 30/30 | 115 / 276 | 13500 (100%, 58 mA) | perde |
| 1 | continua | ingenuo | sombra | 13900 (100%, 58 mA) | 13900 (100%, 58 mA) | igual | 30/30 | 49 / 257 | 13500 (100%, 58 mA) | perde |
| 1 | continua | normalizador | contagem | 1500 (100%, 57 mA) | 1500 (100%, 57 mA) | igual | 30/30 | 13 / 28 | 1450 (100%, 58 mA) | compensa |
| 1 | continua | normalizador | sombra | 1275 (100%, 58 mA) | 1275 (100%, 58 mA) | igual | 30/30 | 6 / 24 | 1450 (100%, 58 mA) | perde |
| 1 | intermitente | ingenuo | contagem | 49575 (100%, 59 mA) | 49575 (100%, 59 mA) | igual | 30/30 | 398 / 963 | 45775 (100%, 58 mA) | perde |
| 1 | intermitente | ingenuo | sombra | 47150 (100%, 58 mA) | 47150 (100%, 58 mA) | igual | 30/30 | 156 / 861 | 45775 (100%, 58 mA) | perde |
| 1 | intermitente | normalizador | contagem | 4900 (100%, 58 mA) | 4900 (100%, 58 mA) | igual | 30/30 | 57 / 135 | 5400 (100%, 56 mA) | perde |
| 1 | intermitente | normalizador | sombra | 4250 (100%, 59 mA) | 4250 (100%, 59 mA) | igual | 30/30 | 24 / 123 | 5400 (100%, 56 mA) | perde |
| 2 | continua | ingenuo | contagem | 825 (100%, 56 mA) | 825 (100%, 56 mA) | igual | 30/30 | 61 / 255 | 825 (100%, 54 mA) | perde |
| 2 | continua | ingenuo | sombra | 850 (100%, 55 mA) | 850 (100%, 55 mA) | perde | 16/30 | 36 / 252 | 825 (100%, 54 mA) | perde |
| 2 | continua | normalizador | contagem | 775 (100%, 55 mA) | 775 (100%, 55 mA) | igual | 30/30 | 13 / 35 | 775 (100%, 54 mA) | perde |
| 2 | continua | normalizador | sombra | 850 (100%, 54 mA) | 850 (100%, 54 mA) | compensa | 24/30 | 9 / 36 | 775 (100%, 54 mA) | perde |
| 2 | intermitente | ingenuo | contagem | 41625 (100%, 59 mA) | 41625 (100%, 59 mA) | igual | 30/30 | 331 / 1489 | 4700 (100%, 54 mA) | troca |
| 2 | intermitente | ingenuo | sombra | 35050 (100%, 59 mA) | 30525 (100%, 58 mA) | perde | 5/30 | 137 / 1079 | 4700 (100%, 54 mA) | perde |
| 2 | intermitente | normalizador | contagem | 3775 (100%, 59 mA) | 3775 (100%, 59 mA) | igual | 30/30 | 50 / 208 | 3650 (100%, 54 mA) | perde |
| 2 | intermitente | normalizador | sombra | 3625 (100%, 58 mA) | 3625 (100%, 58 mA) | perde | 9/30 | 29 / 201 | 3650 (100%, 54 mA) | perde |
| 4 | continua | ingenuo | contagem | 700 (100%, 53 mA) | 700 (100%, 53 mA) | igual | 30/30 | 19 / 55 | 700 (100%, 52 mA) | perde |
| 4 | continua | ingenuo | sombra | 700 (100%, 52 mA) | 700 (100%, 52 mA) | compensa | 12/30 | 15 / 59 | 700 (100%, 52 mA) | perde |
| 4 | continua | normalizador | contagem | 700 (100%, 53 mA) | 700 (100%, 53 mA) | igual | 30/30 | 19 / 55 | 700 (100%, 52 mA) | perde |
| 4 | continua | normalizador | sombra | 700 (100%, 52 mA) | 700 (100%, 52 mA) | compensa | 12/30 | 15 / 58 | 700 (100%, 52 mA) | compensa |
| 4 | intermitente | ingenuo | contagem | 3425 (100%, 55 mA) | 3325 (100%, 56 mA) | compensa | 3/30 | 64 / 477 | 3650 (100%, 52 mA) | perde |
| 4 | intermitente | ingenuo | sombra | 3525 (100%, 56 mA) | 3725 (100%, 57 mA) | compensa | 2/30 | 38 / 647 | 3650 (100%, 52 mA) | perde |
| 4 | intermitente | normalizador | contagem | 3375 (100%, 55 mA) | 3300 (100%, 56 mA) | compensa | 3/30 | 55 / 350 | 3650 (100%, 52 mA) | perde |
| 4 | intermitente | normalizador | sombra | 3250 (100%, 56 mA) | 3375 (100%, 57 mA) | compensa | 2/30 | 35 / 365 | 3650 (100%, 52 mA) | perde |

### Peso do custo de operação (corrente relativa à base) na utilidade do Setor (w3, suposição), nível 2

| w3 | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| 0.5 | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| 0.5 | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| 0.5 | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| 0.5 | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| 0.1 | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| 0.1 | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| 0.1 | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| 0.1 | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| 0.0 | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| 0.0 | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| 0.0 | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| 0.0 | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |

### Módulos autenticados: tempo de verificação da etiqueta (suposição), nível 2

| t_verif_ms | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| 0.0 | ingenuo | sma_contagem | 14050 (13062–14850) | 100% | 32.8 | 19.3 | 58.2 |
| 0.0 | ingenuo | sma_sombra | 13900 (13150–14888) | 100% | 23.3 | 12.7 | 57.7 |
| 0.0 | normalizador | sma_contagem | 1500 (1162–1688) | 100% | 3.8 | 1.0 | 57.3 |
| 0.0 | normalizador | sma_sombra | 1275 (1000–1388) | 100% | 2.1 | 0.3 | 57.8 |
| 10.0 | ingenuo | sma_contagem | 14500 (12975–15488) | 100% | 26.6 | 14.4 | 58.1 |
| 10.0 | ingenuo | sma_sombra | 13925 (12825–14838) | 100% | 18.8 | 9.8 | 57.5 |
| 10.0 | normalizador | sma_contagem | 1300 (975–1738) | 100% | 3.1 | 0.0 | 56.6 |
| 10.0 | normalizador | sma_sombra | 1250 (975–1388) | 100% | 1.9 | 0.0 | 57.0 |
| 40.0 | ingenuo | sma_contagem | 13725 (762–15000) | 100% | 12.3 | 5.7 | 56.0 |
| 40.0 | ingenuo | sma_sombra | 12875 (762–14525) | 100% | 9.1 | 4.0 | 55.5 |
| 40.0 | normalizador | sma_contagem | 1025 (762–1538) | 100% | 1.9 | 0.0 | 54.6 |
| 40.0 | normalizador | sma_sombra | 1000 (762–1488) | 100% | 1.2 | 0.0 | 54.2 |
