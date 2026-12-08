# Avaliação em dois níveis (Vivado 2026.2, setores A e B)

Gerado por `python -m sma_fpga.niveis`. Tudo é simulação (potência estimada pelo Vivado). Métrica: cifragens até o atacante ter a chave inteira (censurada no fim do horizonte); custo: trocas.
Sementes por célula: 30. Calibração: `dados/calibracao_2026.json`.

Corrente média (mA): média, ao longo do cenário (até a chave ou o fim), da corrente da configuração ativa nas janelas 1 e 11 (estimativa do Vivado; a energia da própria reconfiguração não entra). É o único custo de operação que muda com o módulo ativo. A área não diferencia as políticas: com reconfiguração parcial (DFX), a região de cada setor tem tamanho fixo e precisa caber o maior módulo do catálogo (AMD UG909, "Create a Floorplan for the Reconfigurable Region"), e o SMA ainda paga o controlador da ICAP e o armazenamento dos bitstreams; fixar o módulo mais resistente não precisa de nada disso.

### Nível 1 (CPA real, ameaça contínua, até 4.950 cifragens): QP1

| atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|
| ingenuo | nunca | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 105.3 |
| ingenuo | mais_seguro_fixo | 4950 (4950–4950) | 0% | 0.0 | 0.0 | 182.2 |
| ingenuo | fixo_barato | 4950 (4950–4950) | 23% | 0.0 | 0.0 | 72.1 |
| ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 149.4 |
| ingenuo | sma_sombra | 4950 (4950–4950) | 17% | 5.5 | 4.0 | 148.8 |
| ingenuo | central_justo_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 143.8 |
| ingenuo | central_justo_sombra | 4950 (4950–4950) | 17% | 5.5 | 4.0 | 148.8 |
| ingenuo | central_informado | 4950 (4950–4950) | 0% | 2.0 | 2.0 | 170.6 |
| normalizador | nunca | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| normalizador | sempre | 900 (850–1050) | 100% | 3.8 | 1.4 | 68.7 |
| normalizador | mais_seguro_fixo | 4950 (4950–4950) | 0% | 0.0 | 0.0 | 182.2 |
| normalizador | fixo_barato | 4950 (4950–4950) | 23% | 0.0 | 0.0 | 72.1 |
| normalizador | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 9.0 | 149.4 |
| normalizador | sma_sombra | 4950 (4950–4950) | 20% | 5.4 | 1.2 | 148.7 |
| normalizador | central_justo_contagem | 4950 (4950–4950) | 0% | 12.0 | 9.0 | 143.8 |
| normalizador | central_justo_sombra | 4950 (4950–4950) | 20% | 5.4 | 1.2 | 148.7 |
| normalizador | central_informado | 4950 (4950–4950) | 0% | 5.0 | 4.0 | 152.8 |

Nível 1: sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante: ingenuo, contagem: 0/30; ingenuo, sombra: 30/30; normalizador, contagem: 0/30; normalizador, sombra: 30/30.

### Validação do modelo-limite (mesmos cenários curtos, mesmas sementes)

| atacante | política | nível 1 (CPA real): mediana / comprometidos | nível 2 (limite): mediana / comprometidos |
|---|---|---|---|
| ingenuo | nunca | 750 / 100% | 825 / 100% |
| ingenuo | sempre | 4950 / 0% | 4950 / 7% |
| ingenuo | mais_seguro_fixo | 4950 / 0% | 4950 / 3% |
| ingenuo | fixo_barato | 4950 / 23% | 4950 / 20% |
| ingenuo | sma_contagem | 4950 / 0% | 4950 / 7% |
| ingenuo | sma_sombra | 4950 / 17% | 4950 / 13% |
| ingenuo | central_informado | 4950 / 0% | 4950 / 7% |
| normalizador | nunca | 750 / 100% | 825 / 100% |
| normalizador | sempre | 900 / 100% | 1025 / 100% |
| normalizador | mais_seguro_fixo | 4950 / 0% | 4950 / 3% |
| normalizador | fixo_barato | 4950 / 23% | 4950 / 20% |
| normalizador | sma_contagem | 4950 / 0% | 4950 / 23% |
| normalizador | sma_sombra | 4950 / 20% | 4375 / 77% |
| normalizador | central_informado | 4950 / 0% | 4950 / 10% |

Diferença média das medianas: 3% (média de |log da razão| = 0.032); diferença média da fração comprometida: 9 pontos percentuais. A comparação é por célula (política × atacante): o modelo-limite não reproduz a sorte de cada ordem de cifragens.

### QP2, nível 1: módulos realmente diferentes por setor (até 4.950 cifragens)

| catalogo | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| {A0} × {B0} | ingenuo | sempre | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | sma_contagem | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | central_informado | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sempre | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sma_contagem | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | central_informado | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0, A1} × {B0} | ingenuo | sempre | 4950 (4950–4950) | 0% | 11.0 | 11.0 | 63.2 |
| {A0, A1} × {B0} | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 63.7 |
| {A0, A1} × {B0} | ingenuo | sma_sombra | 4400 (3950–4950) | 63% | 2.9 | 1.7 | 66.7 |
| {A0, A1} × {B0} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 5.0 | 4.0 | 57.7 |
| {A0, A1} × {B0} | normalizador | sempre | 900 (850–1338) | 100% | 2.6 | 1.0 | 62.8 |
| {A0, A1} × {B0} | normalizador | sma_contagem | 900 (850–1350) | 100% | 3.4 | 1.0 | 62.6 |
| {A0, A1} × {B0} | normalizador | sma_sombra | 1025 (900–1100) | 100% | 1.0 | 0.0 | 61.8 |
| {A0, A1} × {B0} | normalizador | central_informado | 900 (850–1350) | 100% | 3.4 | 1.0 | 62.6 |
| {A0, A1, A2} × {B0} | ingenuo | sempre | 4950 (4950–4950) | 0% | 11.0 | 11.0 | 96.2 |
| {A0, A1, A2} × {B0} | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 7.0 | 6.0 | 143.4 |
| {A0, A1, A2} × {B0} | ingenuo | sma_sombra | 4950 (4950–4950) | 17% | 1.0 | 0.0 | 148.7 |
| {A0, A1, A2} × {B0} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 2.0 | 2.0 | 80.4 |
| {A0, A1, A2} × {B0} | normalizador | sempre | 900 (850–1988) | 100% | 3.3 | 1.0 | 73.3 |
| {A0, A1, A2} × {B0} | normalizador | sma_contagem | 4300 (3225–4950) | 63% | 5.6 | 3.0 | 143.7 |
| {A0, A1, A2} × {B0} | normalizador | sma_sombra | 3300 (2812–4025) | 100% | 1.0 | 0.0 | 143.5 |
| {A0, A1, A2} × {B0} | normalizador | central_informado | 4950 (4950–4950) | 7% | 11.0 | 6.0 | 106.0 |
| {A0} × {B0, B1} | ingenuo | sempre | 4950 (4950–4950) | 7% | 10.3 | 8.4 | 62.1 |
| {A0} × {B0, B1} | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 7.0 | 7.0 | 66.3 |
| {A0} × {B0, B1} | ingenuo | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 5.0 | 4.0 | 57.5 |
| {A0} × {B0, B1} | normalizador | sempre | 2250 (1412–2750) | 100% | 5.0 | 1.5 | 61.2 |
| {A0} × {B0, B1} | normalizador | sma_contagem | 4950 (4038–4950) | 37% | 6.4 | 3.9 | 66.2 |
| {A0} × {B0, B1} | normalizador | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1} | normalizador | central_informado | 2225 (1825–2950) | 100% | 6.4 | 2.8 | 61.7 |
| {A0, A1} × {B0, B1} | ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 68.9 |
| {A0, A1} × {B0, B1} | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 67.4 |
| {A0, A1} × {B0, B1} | ingenuo | sma_sombra | 4950 (4950–4950) | 17% | 9.8 | 8.0 | 68.2 |
| {A0, A1} × {B0, B1} | ingenuo | central_informado | 4950 (4950–4950) | 0% | 2.0 | 2.0 | 74.6 |
| {A0, A1} × {B0, B1} | normalizador | sempre | 900 (850–1050) | 100% | 3.2 | 1.0 | 64.9 |
| {A0, A1} × {B0, B1} | normalizador | sma_contagem | 900 (850–1438) | 100% | 3.8 | 1.0 | 63.3 |
| {A0, A1} × {B0, B1} | normalizador | sma_sombra | 1025 (900–1100) | 100% | 2.0 | 0.0 | 62.1 |
| {A0, A1} × {B0, B1} | normalizador | central_informado | 4250 (3338–4838) | 80% | 9.5 | 3.0 | 68.6 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 105.3 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 149.4 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sma_sombra | 4950 (4950–4950) | 17% | 5.5 | 4.0 | 148.8 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | central_informado | 4950 (4950–4950) | 0% | 2.0 | 2.0 | 170.6 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sempre | 900 (850–1050) | 100% | 3.8 | 1.4 | 68.7 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 9.0 | 149.4 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sma_sombra | 4950 (4950–4950) | 20% | 5.4 | 1.2 | 148.7 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | central_informado | 4950 (4950–4950) | 0% | 5.0 | 4.0 | 152.8 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sempre | 4950 (4950–4950) | 7% | 10.3 | 8.4 | 69.2 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 7.0 | 7.0 | 66.3 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | central_informado | 4950 (4950–4950) | 3% | 4.0 | 3.9 | 80.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sempre | 1350 (1250–1838) | 100% | 3.7 | 0.9 | 68.3 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_contagem | 4950 (4038–4950) | 37% | 6.4 | 3.9 | 66.2 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_sombra | 750 (650–850) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | central_informado | 1275 (1200–1400) | 100% | 3.6 | 2.0 | 71.0 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sempre | 4950 (4950–4950) | 0% | 13.0 | 12.0 | 117.8 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 11.0 | 149.4 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_sombra | 4950 (4950–4950) | 17% | 5.5 | 4.0 | 148.8 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | central_informado | 4950 (4950–4950) | 0% | 2.0 | 2.0 | 220.6 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sempre | 900 (850–1050) | 93% | 4.0 | 1.3 | 70.7 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 9.0 | 149.4 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_sombra | 4950 (4950–4950) | 20% | 5.4 | 1.2 | 148.7 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | central_informado | 4950 (4950–4950) | 0% | 5.0 | 4.0 | 152.8 |

### QP2, nível 2: módulos realmente diferentes por setor (até 100.000 cifragens)

| catalogo | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| {A0} × {B0} | ingenuo | sempre | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | sma_contagem | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | ingenuo | central_informado | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sempre | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sma_contagem | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0} | normalizador | central_informado | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0, A1} × {B0} | ingenuo | sempre | 18700 (17825–19738) | 100% | 40.1 | 23.3 | 63.3 |
| {A0, A1} × {B0} | ingenuo | sma_contagem | 18400 (18200–19488) | 100% | 45.0 | 25.2 | 63.3 |
| {A0, A1} × {B0} | ingenuo | sma_sombra | 16250 (14488–17800) | 100% | 24.2 | 11.7 | 63.7 |
| {A0, A1} × {B0} | ingenuo | central_informado | 22900 (21750–24162) | 100% | 46.4 | 26.1 | 62.0 |
| {A0, A1} × {B0} | normalizador | sempre | 1125 (812–1488) | 100% | 3.0 | 0.9 | 62.0 |
| {A0, A1} × {B0} | normalizador | sma_contagem | 1300 (812–1400) | 100% | 3.3 | 0.9 | 61.9 |
| {A0, A1} × {B0} | normalizador | sma_sombra | 1050 (900–1200) | 100% | 1.4 | 0.1 | 62.4 |
| {A0, A1} × {B0} | normalizador | central_informado | 1300 (812–1400) | 100% | 3.3 | 0.9 | 61.9 |
| {A0, A1, A2} × {B0} | ingenuo | sempre | 100000 (100000–100000) | 7% | 208.2 | 207.2 | 100.0 |
| {A0, A1, A2} × {B0} | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 120.5 | 120.4 | 142.5 |
| {A0, A1, A2} × {B0} | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 122.1 | 120.6 | 118.4 |
| {A0, A1, A2} × {B0} | ingenuo | central_informado | 100000 (100000–100000) | 7% | 24.3 | 24.3 | 66.4 |
| {A0, A1, A2} × {B0} | normalizador | sempre | 925 (812–2250) | 100% | 3.8 | 0.9 | 75.5 |
| {A0, A1, A2} × {B0} | normalizador | sma_contagem | 3800 (2925–4275) | 100% | 4.9 | 2.8 | 137.0 |
| {A0, A1, A2} × {B0} | normalizador | sma_sombra | 3025 (2725–3562) | 100% | 1.0 | 0.1 | 146.2 |
| {A0, A1, A2} × {B0} | normalizador | central_informado | 4600 (3838–5438) | 100% | 9.9 | 5.3 | 100.1 |
| {A0} × {B0, B1} | ingenuo | sempre | 31725 (29950–34575) | 100% | 64.8 | 36.9 | 62.5 |
| {A0} × {B0, B1} | ingenuo | sma_contagem | 37275 (33725–39050) | 100% | 49.5 | 28.9 | 66.2 |
| {A0} × {B0, B1} | ingenuo | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1} | ingenuo | central_informado | 30050 (27700–31875) | 100% | 62.4 | 28.0 | 61.8 |
| {A0} × {B0, B1} | normalizador | sempre | 2300 (1675–3162) | 100% | 5.7 | 1.6 | 61.4 |
| {A0} × {B0, B1} | normalizador | sma_contagem | 4200 (3500–5000) | 100% | 6.0 | 3.6 | 65.3 |
| {A0} × {B0, B1} | normalizador | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1} | normalizador | central_informado | 2725 (1912–3350) | 100% | 6.6 | 2.7 | 61.6 |
| {A0, A1} × {B0, B1} | ingenuo | sempre | 26925 (25288–28000) | 100% | 63.4 | 37.3 | 68.2 |
| {A0, A1} × {B0, B1} | ingenuo | sma_contagem | 41950 (40038–42938) | 100% | 97.9 | 58.8 | 68.1 |
| {A0, A1} × {B0, B1} | ingenuo | sma_sombra | 26075 (22412–27725) | 100% | 54.8 | 30.2 | 67.4 |
| {A0, A1} × {B0, B1} | ingenuo | central_informado | 48025 (45288–53300) | 100% | 86.5 | 40.1 | 68.2 |
| {A0, A1} × {B0, B1} | normalizador | sempre | 1025 (812–1725) | 100% | 3.7 | 0.9 | 64.7 |
| {A0, A1} × {B0, B1} | normalizador | sma_contagem | 1325 (812–1800) | 100% | 3.9 | 0.9 | 63.3 |
| {A0, A1} × {B0, B1} | normalizador | sma_sombra | 1050 (900–1200) | 100% | 2.6 | 0.1 | 63.1 |
| {A0, A1} × {B0, B1} | normalizador | central_informado | 2725 (2462–3875) | 100% | 7.3 | 2.8 | 68.7 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sempre | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 103.2 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| {A0, A1, A2} × {B0, B1} (catálogo) | ingenuo | central_informado | 100000 (100000–100000) | 7% | 3.8 | 3.7 | 81.7 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sempre | 1025 (812–3350) | 100% | 5.5 | 2.3 | 77.6 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| {A0, A1, A2} × {B0, B1} (catálogo) | normalizador | central_informado | 8450 (6200–10550) | 100% | 13.7 | 7.5 | 137.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sempre | 43000 (41700–44562) | 100% | 87.1 | 50.4 | 70.2 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_contagem | 37275 (33725–39050) | 100% | 49.5 | 28.9 | 66.2 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | ingenuo | central_informado | 75700 (72625–80138) | 100% | 146.0 | 71.9 | 67.8 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sempre | 1400 (1300–2238) | 100% | 3.8 | 0.9 | 68.2 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_contagem | 4200 (3500–5000) | 100% | 6.0 | 3.6 | 65.3 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_sombra | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| {A0} × {B0, B1, B2} (B2 fora do critério) | normalizador | central_informado | 1300 (1200–2050) | 100% | 4.4 | 1.9 | 69.5 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sempre | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 115.1 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | ingenuo | central_informado | 100000 (100000–100000) | 7% | 3.8 | 3.7 | 98.8 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sempre | 1025 (812–3250) | 100% | 5.6 | 1.9 | 83.4 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| {A0, A1, A2} × {B0, B1, B2} (B2 fora do critério) | normalizador | central_informado | 8500 (6575–10338) | 100% | 13.5 | 7.6 | 146.2 |

### Nível 2 (modelo-limite, até 100.000 cifragens): QP1

| ameaca | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| continua | ingenuo | nunca | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| continua | ingenuo | sempre | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 103.2 |
| continua | ingenuo | mais_seguro_fixo | 7950 (7125–9025) | 100% | 0.0 | 0.0 | 182.2 |
| continua | ingenuo | fixo_barato | 6400 (5725–7612) | 100% | 0.0 | 0.0 | 72.1 |
| continua | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| continua | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| continua | ingenuo | central_justo_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.4 |
| continua | ingenuo | central_justo_sombra | 100000 (100000–100000) | 13% | 183.0 | 181.3 | 121.5 |
| continua | ingenuo | central_informado | 100000 (100000–100000) | 7% | 3.8 | 3.7 | 81.7 |
| continua | normalizador | nunca | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 |
| continua | normalizador | sempre | 1025 (812–3350) | 100% | 5.5 | 2.3 | 77.6 |
| continua | normalizador | mais_seguro_fixo | 7950 (7125–9025) | 100% | 0.0 | 0.0 | 182.2 |
| continua | normalizador | fixo_barato | 6400 (5725–7612) | 100% | 0.0 | 0.0 | 72.1 |
| continua | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| continua | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| continua | normalizador | central_justo_contagem | 6450 (4812–7212) | 100% | 14.8 | 8.3 | 138.8 |
| continua | normalizador | central_justo_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| continua | normalizador | central_informado | 8450 (6200–10550) | 100% | 13.7 | 7.5 | 137.7 |
| intermitente | ingenuo | nunca | 3925 (1912–5938) | 100% | 0.0 | 0.0 | 54.7 |
| intermitente | ingenuo | sempre | 100000 (100000–100000) | 0% | 250.0 | 248.7 | 106.7 |
| intermitente | ingenuo | mais_seguro_fixo | 28775 (23112–33788) | 100% | 0.0 | 0.0 | 182.2 |
| intermitente | ingenuo | fixo_barato | 25900 (20525–31088) | 100% | 0.0 | 0.0 | 72.1 |
| intermitente | ingenuo | sma_contagem | 100000 (100000–100000) | 0% | 250.0 | 249.0 | 154.2 |
| intermitente | ingenuo | sma_sombra | 100000 (100000–100000) | 20% | 187.3 | 180.6 | 138.4 |
| intermitente | ingenuo | central_justo_contagem | 100000 (100000–100000) | 0% | 250.0 | 249.0 | 154.1 |
| intermitente | ingenuo | central_justo_sombra | 100000 (100000–100000) | 23% | 166.2 | 159.6 | 141.8 |
| intermitente | ingenuo | central_informado | 100000 (100000–100000) | 7% | 4.4 | 4.3 | 130.5 |
| intermitente | normalizador | nunca | 3925 (1912–5938) | 100% | 0.0 | 0.0 | 54.7 |
| intermitente | normalizador | sempre | 8850 (4462–14538) | 100% | 28.6 | 18.7 | 101.2 |
| intermitente | normalizador | mais_seguro_fixo | 28775 (23112–33788) | 100% | 0.0 | 0.0 | 182.2 |
| intermitente | normalizador | fixo_barato | 25900 (20525–31088) | 100% | 0.0 | 0.0 | 72.1 |
| intermitente | normalizador | sma_contagem | 26075 (19850–31125) | 100% | 61.8 | 33.8 | 153.1 |
| intermitente | normalizador | sma_sombra | 20800 (12562–30588) | 100% | 44.5 | 22.6 | 154.3 |
| intermitente | normalizador | central_justo_contagem | 21525 (13375–30575) | 100% | 55.1 | 33.0 | 151.3 |
| intermitente | normalizador | central_justo_sombra | 18100 (12412–27612) | 100% | 39.5 | 20.6 | 158.6 |
| intermitente | normalizador | central_informado | 29000 (22238–35762) | 100% | 38.1 | 21.9 | 127.2 |

Nível 2: sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante: continua, ingenuo, contagem: 0/30; continua, ingenuo, sombra: 4/30; continua, normalizador, contagem: 0/30; continua, normalizador, sombra: 30/30; intermitente, ingenuo, contagem: 0/30; intermitente, ingenuo, sombra: 5/30; intermitente, normalizador, contagem: 0/30; intermitente, normalizador, sombra: 7/30.

### Duração da troca, nível 1 (CPA real, até 4.950 cifragens)

Duração de uma troca em cifragens = (t_verif + t_reconf) × taxa, arredondada para cima em passos de 50 cifragens; aqui t_verif = 0 e taxa = 10.000 cifragens/s (as duas são suposições), e os ms entre parênteses são o t_reconf. A mesma duração sai de outras combinações (38 ms a ≈ 1.300 cifragens/s também dá 1 passo de 50 cifragens). Pontos principais: 50, 100, 200, 400 e 850 cifragens; os de 250, 300, 500 e 650 foram acrescentados porque a classificação do SMA contra as referências fixas virou entre 200 e 400 e entre 400 e 850 (ficam em volta do limite da A1, 300, e do da A0 e da B0, 600). As políticas fixas não trocam e não dependem da duração: aparecem uma vez, como referência ("independe"). O central justo de cada variante tem a informação do SMA dessa variante; o central informado tem informação completa.

| ameaça | atacante | duração da troca (cifragens) | política | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| continua | ingenuo | independe | nunca | 750 (650–850) | 100% | 0.0 | 54.7 |
| continua | ingenuo | independe | mais_seguro_fixo | 4950 (4950–4950) | 0% | 0.0 | 182.2 |
| continua | ingenuo | independe | fixo_barato | 4950 (4950–4950) | 23% | 0.0 | 72.1 |
| continua | ingenuo | 50 (0,96 ms) | sempre | 4950 (4950–4950) | 0% | 99.0 | 105.5 |
| continua | ingenuo | 50 (0,96 ms) | sma_contagem | 4950 (4950–4950) | 0% | 23.0 | 69.1 |
| continua | ingenuo | 50 (0,96 ms) | sma_sombra | 4950 (4950–4950) | 0% | 48.1 | 70.3 |
| continua | ingenuo | 50 (0,96 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 23.0 | 69.0 |
| continua | ingenuo | 50 (0,96 ms) | central_justo_sombra | 4950 (4950–4950) | 0% | 47.9 | 70.4 |
| continua | ingenuo | 50 (0,96 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 173.1 |
| continua | ingenuo | 100 (10 ms) | sempre | 4950 (4950–4950) | 0% | 50.0 | 105.3 |
| continua | ingenuo | 100 (10 ms) | sma_contagem | 4950 (4950–4950) | 0% | 23.0 | 69.1 |
| continua | ingenuo | 100 (10 ms) | sma_sombra | 4950 (4950–4950) | 3% | 32.1 | 69.9 |
| continua | ingenuo | 100 (10 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 23.0 | 69.2 |
| continua | ingenuo | 100 (10 ms) | central_justo_sombra | 4950 (4950–4950) | 3% | 32.0 | 69.9 |
| continua | ingenuo | 100 (10 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 173.1 |
| continua | ingenuo | 200 (20 ms) | sempre | 4950 (4950–4950) | 0% | 25.0 | 105.3 |
| continua | ingenuo | 200 (20 ms) | sma_contagem | 4950 (4950–4950) | 0% | 21.0 | 70.1 |
| continua | ingenuo | 200 (20 ms) | sma_sombra | 4950 (4950–4950) | 7% | 18.8 | 69.5 |
| continua | ingenuo | 200 (20 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 21.0 | 69.1 |
| continua | ingenuo | 200 (20 ms) | central_justo_sombra | 4950 (4950–4950) | 7% | 18.8 | 69.5 |
| continua | ingenuo | 200 (20 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 173.1 |
| continua | ingenuo | 250 (25 ms) | sempre | 4950 (4950–4950) | 0% | 20.0 | 102.8 |
| continua | ingenuo | 250 (25 ms) | sma_contagem | 4950 (4950–4950) | 0% | 18.0 | 70.6 |
| continua | ingenuo | 250 (25 ms) | sma_sombra | 4950 (4950–4950) | 7% | 15.8 | 69.2 |
| continua | ingenuo | 250 (25 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 19.0 | 68.8 |
| continua | ingenuo | 250 (25 ms) | central_justo_sombra | 4950 (4950–4950) | 7% | 15.8 | 69.2 |
| continua | ingenuo | 250 (25 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 173.1 |
| continua | ingenuo | 300 (30 ms) | sempre | 4950 (4950–4950) | 0% | 17.0 | 105.4 |
| continua | ingenuo | 300 (30 ms) | sma_contagem | 4950 (4950–4950) | 0% | 11.0 | 143.0 |
| continua | ingenuo | 300 (30 ms) | sma_sombra | 4950 (4950–4950) | 10% | 6.5 | 157.4 |
| continua | ingenuo | 300 (30 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 13.0 | 148.6 |
| continua | ingenuo | 300 (30 ms) | central_justo_sombra | 4950 (4950–4950) | 10% | 6.5 | 157.4 |
| continua | ingenuo | 300 (30 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 173.1 |
| continua | ingenuo | 400 (38 ms) | sempre | 4950 (4950–4950) | 0% | 13.0 | 105.3 |
| continua | ingenuo | 400 (38 ms) | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 149.4 |
| continua | ingenuo | 400 (38 ms) | sma_sombra | 4950 (4950–4950) | 17% | 5.5 | 148.8 |
| continua | ingenuo | 400 (38 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 12.0 | 143.8 |
| continua | ingenuo | 400 (38 ms) | central_justo_sombra | 4950 (4950–4950) | 17% | 5.5 | 148.8 |
| continua | ingenuo | 400 (38 ms) | central_informado | 4950 (4950–4950) | 0% | 2.0 | 170.6 |
| continua | ingenuo | 500 (50 ms) | sempre | 4950 (4950–4950) | 7% | 9.4 | 97.7 |
| continua | ingenuo | 500 (50 ms) | sma_contagem | 4950 (4950–4950) | 7% | 9.4 | 139.6 |
| continua | ingenuo | 500 (50 ms) | sma_sombra | 4950 (1762–4950) | 27% | 4.3 | 136.6 |
| continua | ingenuo | 500 (50 ms) | central_justo_contagem | 4950 (4950–4950) | 7% | 9.4 | 131.4 |
| continua | ingenuo | 500 (50 ms) | central_justo_sombra | 4950 (1762–4950) | 27% | 4.3 | 136.6 |
| continua | ingenuo | 500 (50 ms) | central_informado | 4950 (4950–4950) | 7% | 1.9 | 160.4 |
| continua | ingenuo | 650 (65 ms) | sempre | 4950 (650–4950) | 47% | 4.9 | 77.5 |
| continua | ingenuo | 650 (65 ms) | sma_contagem | 4950 (650–4950) | 47% | 4.9 | 101.2 |
| continua | ingenuo | 650 (65 ms) | sma_sombra | 750 (650–4950) | 57% | 2.6 | 101.8 |
| continua | ingenuo | 650 (65 ms) | central_justo_contagem | 4950 (650–4950) | 47% | 4.9 | 97.6 |
| continua | ingenuo | 650 (65 ms) | central_justo_sombra | 750 (650–4950) | 57% | 2.6 | 101.8 |
| continua | ingenuo | 650 (65 ms) | central_informado | 4950 (650–4950) | 47% | 1.7 | 113.1 |
| continua | ingenuo | 850 (83 ms) | sempre | 750 (650–850) | 83% | 1.9 | 63.2 |
| continua | ingenuo | 850 (83 ms) | sma_contagem | 750 (650–850) | 83% | 1.9 | 69.0 |
| continua | ingenuo | 850 (83 ms) | sma_sombra | 750 (650–850) | 87% | 1.4 | 68.5 |
| continua | ingenuo | 850 (83 ms) | central_justo_contagem | 750 (650–850) | 83% | 1.9 | 66.5 |
| continua | ingenuo | 850 (83 ms) | central_justo_sombra | 750 (650–850) | 87% | 1.4 | 68.5 |
| continua | ingenuo | 850 (83 ms) | central_informado | 750 (650–850) | 83% | 1.2 | 72.1 |
| continua | normalizador | independe | nunca | 750 (650–850) | 100% | 0.0 | 54.7 |
| continua | normalizador | independe | mais_seguro_fixo | 4950 (4950–4950) | 0% | 0.0 | 182.2 |
| continua | normalizador | independe | fixo_barato | 4950 (4950–4950) | 23% | 0.0 | 72.1 |
| continua | normalizador | 50 (0,96 ms) | sempre | 4950 (3550–4950) | 47% | 86.5 | 105.4 |
| continua | normalizador | 50 (0,96 ms) | sma_contagem | 2075 (1800–2875) | 100% | 10.9 | 68.4 |
| continua | normalizador | 50 (0,96 ms) | sma_sombra | 1050 (962–1150) | 100% | 5.1 | 65.5 |
| continua | normalizador | 50 (0,96 ms) | central_justo_contagem | 2950 (2300–3488) | 97% | 14.0 | 68.7 |
| continua | normalizador | 50 (0,96 ms) | central_justo_sombra | 1050 (962–1150) | 100% | 5.1 | 65.5 |
| continua | normalizador | 50 (0,96 ms) | central_informado | 4950 (4950–4950) | 0% | 14.0 | 163.3 |
| continua | normalizador | 100 (10 ms) | sempre | 4700 (3662–4950) | 53% | 44.0 | 104.9 |
| continua | normalizador | 100 (10 ms) | sma_contagem | 1900 (1762–2538) | 100% | 10.6 | 68.5 |
| continua | normalizador | 100 (10 ms) | sma_sombra | 1000 (950–1100) | 100% | 3.6 | 64.7 |
| continua | normalizador | 100 (10 ms) | central_justo_contagem | 3050 (2800–3275) | 100% | 14.2 | 68.6 |
| continua | normalizador | 100 (10 ms) | central_justo_sombra | 1000 (950–1100) | 100% | 3.6 | 64.7 |
| continua | normalizador | 100 (10 ms) | central_informado | 4950 (4950–4950) | 0% | 9.0 | 164.4 |
| continua | normalizador | 200 (20 ms) | sempre | 4400 (4112–4950) | 67% | 21.3 | 103.5 |
| continua | normalizador | 200 (20 ms) | sma_contagem | 1975 (1862–2350) | 100% | 8.7 | 68.5 |
| continua | normalizador | 200 (20 ms) | sma_sombra | 1000 (850–1138) | 100% | 2.7 | 63.9 |
| continua | normalizador | 200 (20 ms) | central_justo_contagem | 2900 (2512–3738) | 93% | 13.2 | 68.3 |
| continua | normalizador | 200 (20 ms) | central_justo_sombra | 1000 (850–1138) | 100% | 2.7 | 63.9 |
| continua | normalizador | 200 (20 ms) | central_informado | 4950 (4950–4950) | 0% | 6.0 | 158.9 |
| continua | normalizador | 250 (25 ms) | sempre | 4300 (2700–4950) | 57% | 15.4 | 99.6 |
| continua | normalizador | 250 (25 ms) | sma_contagem | 2100 (1362–2200) | 100% | 6.9 | 68.3 |
| continua | normalizador | 250 (25 ms) | sma_sombra | 975 (900–1088) | 100% | 2.5 | 63.6 |
| continua | normalizador | 250 (25 ms) | central_justo_contagem | 2400 (2200–3738) | 97% | 11.2 | 68.9 |
| continua | normalizador | 250 (25 ms) | central_justo_sombra | 975 (900–1088) | 100% | 2.5 | 63.6 |
| continua | normalizador | 250 (25 ms) | central_informado | 4950 (4950–4950) | 0% | 5.0 | 157.8 |
| continua | normalizador | 300 (30 ms) | sempre | 2775 (950–3825) | 87% | 9.0 | 86.8 |
| continua | normalizador | 300 (30 ms) | sma_contagem | 4950 (4950–4950) | 0% | 11.0 | 143.0 |
| continua | normalizador | 300 (30 ms) | sma_sombra | 4950 (4950–4950) | 13% | 6.4 | 157.1 |
| continua | normalizador | 300 (30 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 13.0 | 148.6 |
| continua | normalizador | 300 (30 ms) | central_justo_sombra | 4950 (4950–4950) | 13% | 6.4 | 157.1 |
| continua | normalizador | 300 (30 ms) | central_informado | 4950 (4950–4950) | 0% | 5.0 | 159.8 |
| continua | normalizador | 400 (38 ms) | sempre | 900 (850–1050) | 100% | 3.8 | 68.7 |
| continua | normalizador | 400 (38 ms) | sma_contagem | 4950 (4950–4950) | 0% | 12.0 | 149.4 |
| continua | normalizador | 400 (38 ms) | sma_sombra | 4950 (4950–4950) | 20% | 5.4 | 148.7 |
| continua | normalizador | 400 (38 ms) | central_justo_contagem | 4950 (4950–4950) | 0% | 12.0 | 143.8 |
| continua | normalizador | 400 (38 ms) | central_justo_sombra | 4950 (4950–4950) | 20% | 5.4 | 148.7 |
| continua | normalizador | 400 (38 ms) | central_informado | 4950 (4950–4950) | 0% | 5.0 | 152.8 |
| continua | normalizador | 500 (50 ms) | sempre | 1025 (1000–1050) | 100% | 2.4 | 63.1 |
| continua | normalizador | 500 (50 ms) | sma_contagem | 4950 (4950–4950) | 7% | 9.4 | 139.6 |
| continua | normalizador | 500 (50 ms) | sma_sombra | 4950 (1662–4950) | 30% | 4.3 | 136.6 |
| continua | normalizador | 500 (50 ms) | central_justo_contagem | 4950 (4950–4950) | 10% | 9.1 | 128.7 |
| continua | normalizador | 500 (50 ms) | central_justo_sombra | 4950 (1662–4950) | 30% | 4.3 | 136.6 |
| continua | normalizador | 500 (50 ms) | central_informado | 4950 (4950–4950) | 10% | 5.5 | 88.7 |
| continua | normalizador | 650 (65 ms) | sempre | 750 (650–1200) | 97% | 1.9 | 59.6 |
| continua | normalizador | 650 (65 ms) | sma_contagem | 4950 (650–4950) | 47% | 4.9 | 101.2 |
| continua | normalizador | 650 (65 ms) | sma_sombra | 750 (650–4950) | 60% | 2.5 | 101.1 |
| continua | normalizador | 650 (65 ms) | central_justo_contagem | 775 (650–4950) | 53% | 4.5 | 92.4 |
| continua | normalizador | 650 (65 ms) | central_justo_sombra | 750 (650–4950) | 60% | 2.5 | 101.1 |
| continua | normalizador | 650 (65 ms) | central_informado | 775 (650–4950) | 53% | 3.5 | 75.3 |
| continua | normalizador | 850 (83 ms) | sempre | 750 (650–850) | 100% | 1.2 | 55.4 |
| continua | normalizador | 850 (83 ms) | sma_contagem | 750 (650–850) | 83% | 1.9 | 69.0 |
| continua | normalizador | 850 (83 ms) | sma_sombra | 750 (650–850) | 87% | 1.4 | 68.5 |
| continua | normalizador | 850 (83 ms) | central_justo_contagem | 750 (650–850) | 87% | 1.8 | 64.2 |
| continua | normalizador | 850 (83 ms) | central_justo_sombra | 750 (650–850) | 87% | 1.4 | 68.5 |
| continua | normalizador | 850 (83 ms) | central_informado | 750 (650–850) | 87% | 1.8 | 61.7 |

### O SMA compensa? Nível 1, por duração da troca

Cada Trigger contra o fixo_barato, o mais_seguro_fixo, o central justo da mesma variante (mesma informação, decisão centralizada) e o central informado (informação completa: referência ideal), os dois centrais na mesma duração. **compensa**: o SMA protege pelo menos tanto (mediana de cifragens até a chave maior ou igual e fração de comprometidos menor ou igual) e gasta menos corrente; **perde**: a outra política protege pelo menos tanto e gasta igual ou menos; **troca**: o SMA protege mais e gasta mais, ou protege menos e gasta menos; **misto**: a proteção não se ordena. Empate de mediana quando as faixas q25–q75 se sobrepõem; † = essa regra decidiu a classe (sem ela, a classe entre colchetes); **igual** (só contra os centrais): as mesmas trocas, nos mesmos passos, em todas as sementes, então o mesmo resultado, e só as mensagens mudam. A energia das trocas e as mensagens não entram; o número de trocas está na tabela acima. "Decisões iguais" = sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante.

| ameaça | atacante | duração da troca (cifragens) | Trigger | × fixo_barato | × mais_seguro_fixo | × central justo | × central informado (ideal) | decisões iguais ao central justo |
|---|---|---|---|---|---|---|---|---|
| continua | ingenuo | 50 (0,96 ms) | contagem | compensa | compensa | perde | compensa | 0/30 |
| continua | ingenuo | 50 (0,96 ms) | sombra | compensa | compensa | compensa | compensa | 23/30 |
| continua | ingenuo | 100 (10 ms) | contagem | compensa | compensa | compensa | compensa | 0/30 |
| continua | ingenuo | 100 (10 ms) | sombra | compensa | troca | compensa | troca | 25/30 |
| continua | ingenuo | 200 (20 ms) | contagem | compensa | compensa | perde | compensa | 0/30 |
| continua | ingenuo | 200 (20 ms) | sombra | compensa | troca | perde | troca | 28/30 |
| continua | ingenuo | 250 (25 ms) | contagem | compensa | compensa | perde | compensa | 0/30 |
| continua | ingenuo | 250 (25 ms) | sombra | compensa | troca | perde | troca | 28/30 |
| continua | ingenuo | 300 (30 ms) | contagem | troca | compensa | compensa | compensa | 0/30 |
| continua | ingenuo | 300 (30 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | ingenuo | 400 (38 ms) | contagem | troca | compensa | perde | compensa | 0/30 |
| continua | ingenuo | 400 (38 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | ingenuo | 500 (50 ms) | contagem | troca | troca | perde | compensa | 0/30 |
| continua | ingenuo | 500 (50 ms) | sombra | perde | troca | igual | troca | 30/30 |
| continua | ingenuo | 650 (65 ms) | contagem | perde | troca | perde | compensa | 0/30 |
| continua | ingenuo | 650 (65 ms) | sombra | perde | troca | igual | troca | 30/30 |
| continua | ingenuo | 850 (83 ms) | contagem | troca | troca | perde | compensa | 0/30 |
| continua | ingenuo | 850 (83 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 50 (0,96 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 50 (0,96 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 100 (10 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 100 (10 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 200 (20 ms) | contagem | troca | troca | perde | troca | 0/30 |
| continua | normalizador | 200 (20 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 250 (25 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 250 (25 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 300 (30 ms) | contagem | troca | compensa | compensa | compensa | 0/30 |
| continua | normalizador | 300 (30 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 400 (38 ms) | contagem | troca | compensa | perde | compensa | 0/30 |
| continua | normalizador | 400 (38 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 500 (50 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 500 (50 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 650 (65 ms) | contagem | perde | troca | troca | troca | 0/30 |
| continua | normalizador | 650 (65 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 850 (83 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 850 (83 ms) | sombra | troca | troca | igual | perde | 30/30 |

### Duração da troca, nível 2 (modelo-limite, até 100.000 cifragens)

Duração de uma troca em cifragens = (t_verif + t_reconf) × taxa, arredondada para cima em passos de 50 cifragens; aqui t_verif = 0 e taxa = 10.000 cifragens/s (as duas são suposições), e os ms entre parênteses são o t_reconf. A mesma duração sai de outras combinações (38 ms a ≈ 1.300 cifragens/s também dá 1 passo de 50 cifragens). Pontos principais: 50, 100, 200, 400 e 850 cifragens; os de 250, 300, 500 e 650 foram acrescentados porque a classificação do SMA contra as referências fixas virou entre 200 e 400 e entre 400 e 850 (ficam em volta do limite da A1, 300, e do da A0 e da B0, 600). As políticas fixas não trocam e não dependem da duração: aparecem uma vez, como referência ("independe"). O central justo de cada variante tem a informação do SMA dessa variante; o central informado tem informação completa.

| ameaça | atacante | duração da troca (cifragens) | política | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| continua | ingenuo | independe | nunca | 825 (650–950) | 100% | 0.0 | 54.7 |
| continua | ingenuo | independe | mais_seguro_fixo (*) | 7950 (7125–9025) | 100% | 0.0 | 182.2 |
| continua | ingenuo | independe | fixo_barato | 6400 (5725–7612) | 100% | 0.0 | 72.1 |
| continua | ingenuo | 50 (0,96 ms) | sempre | 100000 (100000–100000) | 0% | 1000.0 | 144.3 |
| continua | ingenuo | 50 (0,96 ms) | sma_contagem | 39075 (36950–40525) | 100% | 173.6 | 69.0 |
| continua | ingenuo | 50 (0,96 ms) | sma_sombra | 23800 (20700–25812) | 100% | 220.6 | 68.6 |
| continua | ingenuo | 50 (0,96 ms) | central_justo_contagem | 39575 (37462–40775) | 100% | 175.6 | 69.0 |
| continua | ingenuo | 50 (0,96 ms) | central_justo_sombra | 21275 (19250–23038) | 100% | 194.8 | 68.8 |
| continua | ingenuo | 50 (0,96 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 78.7 |
| continua | ingenuo | 100 (10 ms) | sempre | 100000 (100000–100000) | 0% | 1000.0 | 106.8 |
| continua | ingenuo | 100 (10 ms) | sma_contagem | 38950 (37075–40150) | 100% | 173.4 | 69.0 |
| continua | ingenuo | 100 (10 ms) | sma_sombra | 23925 (21700–26200) | 100% | 158.8 | 68.0 |
| continua | ingenuo | 100 (10 ms) | central_justo_contagem | 40225 (37800–41238) | 100% | 177.4 | 69.0 |
| continua | ingenuo | 100 (10 ms) | central_justo_sombra | 21375 (17812–23588) | 100% | 129.3 | 68.4 |
| continua | ingenuo | 100 (10 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 78.8 |
| continua | ingenuo | 200 (20 ms) | sempre | 100000 (100000–100000) | 0% | 500.0 | 106.7 |
| continua | ingenuo | 200 (20 ms) | sma_contagem | 24825 (23538–26950) | 100% | 101.2 | 69.9 |
| continua | ingenuo | 200 (20 ms) | sma_sombra | 23750 (21338–25612) | 100% | 96.0 | 68.1 |
| continua | ingenuo | 200 (20 ms) | central_justo_contagem | 41600 (39825–42925) | 100% | 171.6 | 68.4 |
| continua | ingenuo | 200 (20 ms) | central_justo_sombra | 23200 (20750–26200) | 100% | 90.5 | 68.0 |
| continua | ingenuo | 200 (20 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 78.9 |
| continua | ingenuo | 250 (25 ms) | sempre | 100000 (100000–100000) | 7% | 373.5 | 103.2 |
| continua | ingenuo | 250 (25 ms) | sma_contagem | 24700 (23138–26238) | 100% | 85.2 | 69.9 |
| continua | ingenuo | 250 (25 ms) | sma_sombra | 25525 (23375–27300) | 100% | 87.8 | 67.8 |
| continua | ingenuo | 250 (25 ms) | central_justo_contagem | 41575 (39025–43050) | 100% | 144.9 | 68.4 |
| continua | ingenuo | 250 (25 ms) | central_justo_sombra | 22575 (20238–25600) | 100% | 71.3 | 68.2 |
| continua | ingenuo | 250 (25 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 78.9 |
| continua | ingenuo | 300 (30 ms) | sempre | 100000 (100000–100000) | 7% | 311.8 | 103.1 |
| continua | ingenuo | 300 (30 ms) | sma_contagem | 100000 (100000–100000) | 7% | 213.8 | 135.4 |
| continua | ingenuo | 300 (30 ms) | sma_sombra | 100000 (100000–100000) | 7% | 273.0 | 126.1 |
| continua | ingenuo | 300 (30 ms) | central_justo_contagem | 100000 (100000–100000) | 7% | 240.9 | 146.7 |
| continua | ingenuo | 300 (30 ms) | central_justo_sombra | 100000 (100000–100000) | 7% | 245.1 | 128.3 |
| continua | ingenuo | 300 (30 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 78.9 |
| continua | ingenuo | 400 (38 ms) | sempre | 100000 (100000–100000) | 7% | 233.4 | 103.2 |
| continua | ingenuo | 400 (38 ms) | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 147.6 |
| continua | ingenuo | 400 (38 ms) | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 119.5 |
| continua | ingenuo | 400 (38 ms) | central_justo_contagem | 100000 (100000–100000) | 7% | 233.4 | 147.4 |
| continua | ingenuo | 400 (38 ms) | central_justo_sombra | 100000 (100000–100000) | 13% | 183.0 | 121.5 |
| continua | ingenuo | 400 (38 ms) | central_informado | 100000 (100000–100000) | 7% | 3.8 | 81.7 |
| continua | ingenuo | 500 (50 ms) | sempre | 100000 (100000–100000) | 10% | 180.1 | 101.3 |
| continua | ingenuo | 500 (50 ms) | sma_contagem | 100000 (100000–100000) | 10% | 180.1 | 144.2 |
| continua | ingenuo | 500 (50 ms) | sma_sombra | 100000 (100000–100000) | 23% | 144.5 | 111.5 |
| continua | ingenuo | 500 (50 ms) | central_justo_contagem | 100000 (100000–100000) | 10% | 180.1 | 144.0 |
| continua | ingenuo | 500 (50 ms) | central_justo_sombra | 100000 (100000–100000) | 23% | 134.9 | 115.4 |
| continua | ingenuo | 500 (50 ms) | central_informado | 100000 (100000–100000) | 10% | 3.7 | 83.1 |
| continua | ingenuo | 650 (65 ms) | sempre | 100000 (650–100000) | 40% | 92.9 | 85.8 |
| continua | ingenuo | 650 (65 ms) | sma_contagem | 100000 (650–100000) | 40% | 92.9 | 114.3 |
| continua | ingenuo | 650 (65 ms) | sma_sombra | 100000 (650–100000) | 40% | 88.9 | 99.7 |
| continua | ingenuo | 650 (65 ms) | central_justo_contagem | 100000 (650–100000) | 40% | 92.9 | 114.0 |
| continua | ingenuo | 650 (65 ms) | central_justo_sombra | 100000 (650–100000) | 40% | 84.3 | 102.4 |
| continua | ingenuo | 650 (65 ms) | central_informado | 100000 (650–100000) | 40% | 2.9 | 75.8 |
| continua | ingenuo | 850 (83 ms) | sempre | 825 (650–100000) | 70% | 36.2 | 70.2 |
| continua | ingenuo | 850 (83 ms) | sma_contagem | 825 (650–100000) | 70% | 36.2 | 84.5 |
| continua | ingenuo | 850 (83 ms) | sma_sombra | 825 (650–950) | 77% | 27.4 | 72.0 |
| continua | ingenuo | 850 (83 ms) | central_justo_contagem | 825 (650–100000) | 70% | 36.2 | 84.3 |
| continua | ingenuo | 850 (83 ms) | central_justo_sombra | 825 (650–950) | 77% | 26.5 | 72.2 |
| continua | ingenuo | 850 (83 ms) | central_informado | 825 (650–100000) | 70% | 2.0 | 66.5 |
| continua | normalizador | independe | nunca | 825 (650–950) | 100% | 0.0 | 54.7 |
| continua | normalizador | independe | mais_seguro_fixo (*) | 7950 (7125–9025) | 100% | 0.0 | 182.2 |
| continua | normalizador | independe | fixo_barato | 6400 (5725–7612) | 100% | 0.0 | 72.1 |
| continua | normalizador | 50 (0,96 ms) | sempre | 3475 (2912–4212) | 100% | 70.5 | 105.2 |
| continua | normalizador | 50 (0,96 ms) | sma_contagem | 2275 (1800–2812) | 100% | 10.0 | 67.8 |
| continua | normalizador | 50 (0,96 ms) | sma_sombra | 1025 (812–1350) | 100% | 5.2 | 64.9 |
| continua | normalizador | 50 (0,96 ms) | central_justo_contagem | 2625 (2212–2950) | 100% | 11.4 | 67.8 |
| continua | normalizador | 50 (0,96 ms) | central_justo_sombra | 1025 (812–1350) | 100% | 5.2 | 64.9 |
| continua | normalizador | 50 (0,96 ms) | central_informado | 8375 (7112–9950) | 100% | 80.5 | 139.4 |
| continua | normalizador | 100 (10 ms) | sempre | 3325 (3025–3450) | 100% | 33.9 | 104.1 |
| continua | normalizador | 100 (10 ms) | sma_contagem | 2050 (1750–2300) | 100% | 9.4 | 67.5 |
| continua | normalizador | 100 (10 ms) | sma_sombra | 1000 (850–1250) | 100% | 3.9 | 64.8 |
| continua | normalizador | 100 (10 ms) | central_justo_contagem | 2800 (2462–3000) | 100% | 11.8 | 67.5 |
| continua | normalizador | 100 (10 ms) | central_justo_sombra | 1000 (850–1250) | 100% | 3.9 | 64.8 |
| continua | normalizador | 100 (10 ms) | central_informado | 8150 (7125–9962) | 100% | 41.4 | 144.4 |
| continua | normalizador | 200 (20 ms) | sempre | 2975 (2762–4088) | 100% | 15.6 | 97.2 |
| continua | normalizador | 200 (20 ms) | sma_contagem | 1950 (1438–1950) | 100% | 7.4 | 67.0 |
| continua | normalizador | 200 (20 ms) | sma_sombra | 1125 (812–1325) | 100% | 3.3 | 64.4 |
| continua | normalizador | 200 (20 ms) | central_justo_contagem | 2600 (2300–3025) | 100% | 10.9 | 67.2 |
| continua | normalizador | 200 (20 ms) | central_justo_sombra | 1125 (812–1325) | 100% | 3.2 | 64.4 |
| continua | normalizador | 200 (20 ms) | central_informado | 9075 (7525–10512) | 100% | 24.3 | 138.4 |
| continua | normalizador | 250 (25 ms) | sempre | 3375 (2312–3500) | 100% | 12.1 | 94.3 |
| continua | normalizador | 250 (25 ms) | sma_contagem | 1700 (1062–2138) | 100% | 6.2 | 67.2 |
| continua | normalizador | 250 (25 ms) | sma_sombra | 1100 (812–1350) | 100% | 3.2 | 64.3 |
| continua | normalizador | 250 (25 ms) | central_justo_contagem | 2250 (2150–2775) | 100% | 9.4 | 67.8 |
| continua | normalizador | 250 (25 ms) | central_justo_sombra | 1100 (812–1350) | 100% | 3.0 | 64.4 |
| continua | normalizador | 250 (25 ms) | central_informado | 8375 (7400–10262) | 100% | 19.9 | 136.9 |
| continua | normalizador | 300 (30 ms) | sempre | 2775 (850–3162) | 100% | 8.9 | 87.7 |
| continua | normalizador | 300 (30 ms) | sma_contagem | 6250 (5675–7638) | 100% | 14.9 | 133.2 |
| continua | normalizador | 300 (30 ms) | sma_sombra | 4250 (3438–5262) | 100% | 7.7 | 159.4 |
| continua | normalizador | 300 (30 ms) | central_justo_contagem | 6100 (4775–7250) | 100% | 15.4 | 141.0 |
| continua | normalizador | 300 (30 ms) | central_justo_sombra | 4250 (3438–5262) | 100% | 7.7 | 159.4 |
| continua | normalizador | 300 (30 ms) | central_informado | 9375 (7425–10800) | 100% | 18.3 | 139.4 |
| continua | normalizador | 400 (38 ms) | sempre | 1025 (812–3350) | 100% | 5.5 | 77.6 |
| continua | normalizador | 400 (38 ms) | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 142.9 |
| continua | normalizador | 400 (38 ms) | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 151.1 |
| continua | normalizador | 400 (38 ms) | central_justo_contagem | 6450 (4812–7212) | 100% | 14.8 | 138.8 |
| continua | normalizador | 400 (38 ms) | central_justo_sombra | 4375 (3425–4838) | 100% | 6.3 | 151.1 |
| continua | normalizador | 400 (38 ms) | central_informado | 8450 (6200–10550) | 100% | 13.7 | 137.7 |
| continua | normalizador | 500 (50 ms) | sempre | 1050 (900–1300) | 100% | 3.6 | 70.4 |
| continua | normalizador | 500 (50 ms) | sma_contagem | 6200 (4825–7062) | 100% | 11.3 | 137.1 |
| continua | normalizador | 500 (50 ms) | sma_sombra | 3975 (2925–4838) | 100% | 5.1 | 138.6 |
| continua | normalizador | 500 (50 ms) | central_justo_contagem | 5650 (4512–6825) | 100% | 11.1 | 127.9 |
| continua | normalizador | 500 (50 ms) | central_justo_sombra | 3975 (2925–4838) | 100% | 5.1 | 138.6 |
| continua | normalizador | 500 (50 ms) | central_informado | 8550 (7300–10300) | 100% | 12.9 | 99.5 |
| continua | normalizador | 650 (65 ms) | sempre | 1050 (650–1250) | 100% | 1.8 | 59.3 |
| continua | normalizador | 650 (65 ms) | sma_contagem | 4700 (650–6125) | 100% | 6.5 | 108.3 |
| continua | normalizador | 650 (65 ms) | sma_sombra | 3575 (650–4875) | 100% | 3.6 | 118.3 |
| continua | normalizador | 650 (65 ms) | central_justo_contagem | 4300 (650–6112) | 100% | 6.0 | 101.3 |
| continua | normalizador | 650 (65 ms) | central_justo_sombra | 3575 (650–4875) | 100% | 3.6 | 118.3 |
| continua | normalizador | 650 (65 ms) | central_informado | 5250 (650–9388) | 100% | 7.4 | 85.7 |
| continua | normalizador | 850 (83 ms) | sempre | 825 (650–950) | 100% | 1.4 | 56.3 |
| continua | normalizador | 850 (83 ms) | sma_contagem | 825 (650–4450) | 100% | 3.1 | 80.5 |
| continua | normalizador | 850 (83 ms) | sma_sombra | 825 (650–950) | 100% | 2.1 | 79.3 |
| continua | normalizador | 850 (83 ms) | central_justo_contagem | 825 (650–950) | 100% | 2.6 | 70.9 |
| continua | normalizador | 850 (83 ms) | central_justo_sombra | 825 (650–950) | 100% | 2.0 | 79.3 |
| continua | normalizador | 850 (83 ms) | central_informado | 825 (650–950) | 100% | 3.4 | 66.8 |
| intermitente | ingenuo | independe | nunca | 3925 (1912–5938) | 100% | 0.0 | 54.7 |
| intermitente | ingenuo | independe | mais_seguro_fixo (*) | 28775 (23112–33788) | 100% | 0.0 | 182.2 |
| intermitente | ingenuo | independe | fixo_barato | 25900 (20525–31088) | 100% | 0.0 | 72.1 |
| intermitente | ingenuo | 50 (0,96 ms) | sempre | 100000 (100000–100000) | 0% | 1000.0 | 144.3 |
| intermitente | ingenuo | 50 (0,96 ms) | sma_contagem | 100000 (100000–100000) | 7% | 474.1 | 70.0 |
| intermitente | ingenuo | 50 (0,96 ms) | sma_sombra | 86000 (55012–95075) | 77% | 664.2 | 69.5 |
| intermitente | ingenuo | 50 (0,96 ms) | central_justo_contagem | 100000 (100000–100000) | 7% | 474.1 | 70.0 |
| intermitente | ingenuo | 50 (0,96 ms) | central_justo_sombra | 72725 (44938–100000) | 70% | 591.9 | 69.5 |
| intermitente | ingenuo | 50 (0,96 ms) | central_informado | 100000 (100000–100000) | 7% | 7.5 | 133.6 |
| intermitente | ingenuo | 100 (10 ms) | sempre | 100000 (100000–100000) | 0% | 1000.0 | 106.8 |
| intermitente | ingenuo | 100 (10 ms) | sma_contagem | 100000 (100000–100000) | 7% | 473.9 | 70.0 |
| intermitente | ingenuo | 100 (10 ms) | sma_sombra | 72700 (12450–93100) | 83% | 413.0 | 69.5 |
| intermitente | ingenuo | 100 (10 ms) | central_justo_contagem | 100000 (100000–100000) | 7% | 472.4 | 70.0 |
| intermitente | ingenuo | 100 (10 ms) | central_justo_sombra | 80400 (46975–98200) | 77% | 413.9 | 69.5 |
| intermitente | ingenuo | 100 (10 ms) | central_informado | 100000 (100000–100000) | 7% | 6.4 | 132.7 |
| intermitente | ingenuo | 200 (20 ms) | sempre | 100000 (100000–100000) | 0% | 500.0 | 106.7 |
| intermitente | ingenuo | 200 (20 ms) | sma_contagem | 80250 (71950–92550) | 80% | 347.6 | 71.1 |
| intermitente | ingenuo | 200 (20 ms) | sma_sombra | 78575 (55700–92638) | 83% | 284.9 | 69.4 |
| intermitente | ingenuo | 200 (20 ms) | central_justo_contagem | 100000 (100000–100000) | 0% | 444.0 | 69.4 |
| intermitente | ingenuo | 200 (20 ms) | central_justo_sombra | 71175 (45688–80925) | 87% | 237.9 | 69.5 |
| intermitente | ingenuo | 200 (20 ms) | central_informado | 100000 (100000–100000) | 7% | 5.5 | 130.1 |
| intermitente | ingenuo | 250 (25 ms) | sempre | 100000 (100000–100000) | 0% | 400.0 | 106.7 |
| intermitente | ingenuo | 250 (25 ms) | sma_contagem | 78725 (66938–100000) | 70% | 293.9 | 71.1 |
| intermitente | ingenuo | 250 (25 ms) | sma_sombra | 80300 (66275–98100) | 77% | 269.0 | 69.4 |
| intermitente | ingenuo | 250 (25 ms) | central_justo_contagem | 100000 (100000–100000) | 0% | 372.0 | 69.3 |
| intermitente | ingenuo | 250 (25 ms) | central_justo_sombra | 70625 (3750–96638) | 80% | 194.3 | 69.7 |
| intermitente | ingenuo | 250 (25 ms) | central_informado | 100000 (100000–100000) | 7% | 5.1 | 126.6 |
| intermitente | ingenuo | 300 (30 ms) | sempre | 100000 (100000–100000) | 0% | 334.0 | 106.5 |
| intermitente | ingenuo | 300 (30 ms) | sma_contagem | 100000 (100000–100000) | 0% | 229.0 | 141.2 |
| intermitente | ingenuo | 300 (30 ms) | sma_sombra | 100000 (100000–100000) | 20% | 236.6 | 139.7 |
| intermitente | ingenuo | 300 (30 ms) | central_justo_contagem | 100000 (100000–100000) | 0% | 258.0 | 153.3 |
| intermitente | ingenuo | 300 (30 ms) | central_justo_sombra | 100000 (100000–100000) | 20% | 213.6 | 141.2 |
| intermitente | ingenuo | 300 (30 ms) | central_informado | 100000 (100000–100000) | 7% | 4.5 | 124.6 |
| intermitente | ingenuo | 400 (38 ms) | sempre | 100000 (100000–100000) | 0% | 250.0 | 106.7 |
| intermitente | ingenuo | 400 (38 ms) | sma_contagem | 100000 (100000–100000) | 0% | 250.0 | 154.2 |
| intermitente | ingenuo | 400 (38 ms) | sma_sombra | 100000 (100000–100000) | 20% | 187.3 | 138.4 |
| intermitente | ingenuo | 400 (38 ms) | central_justo_contagem | 100000 (100000–100000) | 0% | 250.0 | 154.1 |
| intermitente | ingenuo | 400 (38 ms) | central_justo_sombra | 100000 (100000–100000) | 23% | 166.2 | 141.8 |
| intermitente | ingenuo | 400 (38 ms) | central_informado | 100000 (100000–100000) | 7% | 4.4 | 130.5 |
| intermitente | ingenuo | 500 (50 ms) | sempre | 100000 (100000–100000) | 0% | 200.0 | 106.5 |
| intermitente | ingenuo | 500 (50 ms) | sma_contagem | 100000 (100000–100000) | 0% | 200.0 | 154.1 |
| intermitente | ingenuo | 500 (50 ms) | sma_sombra | 100000 (40038–100000) | 27% | 141.6 | 135.9 |
| intermitente | ingenuo | 500 (50 ms) | central_justo_contagem | 100000 (100000–100000) | 0% | 200.0 | 153.9 |
| intermitente | ingenuo | 500 (50 ms) | central_justo_sombra | 100000 (100000–100000) | 23% | 136.7 | 138.7 |
| intermitente | ingenuo | 500 (50 ms) | central_informado | 100000 (100000–100000) | 10% | 5.1 | 132.8 |
| intermitente | ingenuo | 650 (65 ms) | sempre | 100000 (100000–100000) | 20% | 124.5 | 99.9 |
| intermitente | ingenuo | 650 (65 ms) | sma_contagem | 100000 (100000–100000) | 3% | 148.9 | 150.7 |
| intermitente | ingenuo | 650 (65 ms) | sma_sombra | 100000 (39812–100000) | 27% | 111.1 | 136.3 |
| intermitente | ingenuo | 650 (65 ms) | central_justo_contagem | 100000 (100000–100000) | 3% | 148.9 | 150.2 |
| intermitente | ingenuo | 650 (65 ms) | central_justo_sombra | 100000 (35425–100000) | 27% | 105.4 | 140.1 |
| intermitente | ingenuo | 650 (65 ms) | central_informado | 100000 (9312–100000) | 30% | 3.0 | 116.0 |
| intermitente | ingenuo | 850 (83 ms) | sempre | 100000 (7162–100000) | 33% | 80.2 | 95.8 |
| intermitente | ingenuo | 850 (83 ms) | sma_contagem | 100000 (100000–100000) | 7% | 110.2 | 147.2 |
| intermitente | ingenuo | 850 (83 ms) | sma_sombra | 100000 (100000–100000) | 23% | 89.7 | 129.3 |
| intermitente | ingenuo | 850 (83 ms) | central_justo_contagem | 100000 (100000–100000) | 7% | 110.2 | 146.7 |
| intermitente | ingenuo | 850 (83 ms) | central_justo_sombra | 100000 (100000–100000) | 23% | 85.6 | 133.3 |
| intermitente | ingenuo | 850 (83 ms) | central_informado | 100000 (2525–100000) | 40% | 2.4 | 104.9 |
| intermitente | normalizador | independe | nunca | 3925 (1912–5938) | 100% | 0.0 | 54.7 |
| intermitente | normalizador | independe | mais_seguro_fixo (*) | 28775 (23112–33788) | 100% | 0.0 | 182.2 |
| intermitente | normalizador | independe | fixo_barato | 25900 (20525–31088) | 100% | 0.0 | 72.1 |
| intermitente | normalizador | 50 (0,96 ms) | sempre | 11450 (7050–16662) | 100% | 270.8 | 106.3 |
| intermitente | normalizador | 50 (0,96 ms) | sma_contagem | 6475 (4675–12162) | 100% | 44.9 | 69.5 |
| intermitente | normalizador | 50 (0,96 ms) | sma_sombra | 4875 (1650–10088) | 100% | 63.0 | 69.5 |
| intermitente | normalizador | 50 (0,96 ms) | central_justo_contagem | 7375 (5175–14175) | 100% | 49.6 | 69.5 |
| intermitente | normalizador | 50 (0,96 ms) | central_justo_sombra | 4350 (1650–6962) | 100% | 52.2 | 69.3 |
| intermitente | normalizador | 50 (0,96 ms) | central_informado | 28275 (20275–35788) | 100% | 257.9 | 131.3 |
| intermitente | normalizador | 100 (10 ms) | sempre | 12350 (5988–16475) | 100% | 132.8 | 105.8 |
| intermitente | normalizador | 100 (10 ms) | sma_contagem | 6350 (4762–12838) | 100% | 43.8 | 69.5 |
| intermitente | normalizador | 100 (10 ms) | sma_sombra | 4450 (1912–8162) | 100% | 43.1 | 69.4 |
| intermitente | normalizador | 100 (10 ms) | central_justo_contagem | 7250 (5012–14388) | 100% | 48.2 | 69.5 |
| intermitente | normalizador | 100 (10 ms) | central_justo_sombra | 4825 (1912–7762) | 100% | 39.1 | 69.6 |
| intermitente | normalizador | 100 (10 ms) | central_informado | 28325 (20288–33400) | 100% | 137.6 | 133.3 |
| intermitente | normalizador | 200 (20 ms) | sempre | 12525 (5900–18562) | 100% | 68.4 | 104.8 |
| intermitente | normalizador | 200 (20 ms) | sma_contagem | 6175 (4650–11175) | 100% | 37.2 | 70.2 |
| intermitente | normalizador | 200 (20 ms) | sma_sombra | 3975 (1750–7988) | 100% | 26.4 | 68.9 |
| intermitente | normalizador | 200 (20 ms) | central_justo_contagem | 7625 (4575–14362) | 100% | 45.0 | 69.0 |
| intermitente | normalizador | 200 (20 ms) | central_justo_sombra | 4050 (1738–6750) | 100% | 23.0 | 69.1 |
| intermitente | normalizador | 200 (20 ms) | central_informado | 28550 (22125–34950) | 100% | 71.7 | 128.7 |
| intermitente | normalizador | 250 (25 ms) | sempre | 10900 (5300–16312) | 100% | 49.8 | 103.9 |
| intermitente | normalizador | 250 (25 ms) | sma_contagem | 6375 (3875–11050) | 100% | 29.7 | 70.1 |
| intermitente | normalizador | 250 (25 ms) | sma_sombra | 5275 (1962–9938) | 100% | 25.6 | 68.7 |
| intermitente | normalizador | 250 (25 ms) | central_justo_contagem | 7100 (4312–11550) | 100% | 35.2 | 69.2 |
| intermitente | normalizador | 250 (25 ms) | central_justo_sombra | 4175 (1838–7688) | 100% | 21.0 | 69.0 |
| intermitente | normalizador | 250 (25 ms) | central_informado | 27850 (22950–32862) | 100% | 56.2 | 125.9 |
| intermitente | normalizador | 300 (30 ms) | sempre | 10750 (5425–15538) | 100% | 41.2 | 104.1 |
| intermitente | normalizador | 300 (30 ms) | sma_contagem | 26275 (18412–32450) | 100% | 60.1 | 140.6 |
| intermitente | normalizador | 300 (30 ms) | sma_sombra | 18250 (13050–27975) | 100% | 51.3 | 154.9 |
| intermitente | normalizador | 300 (30 ms) | central_justo_contagem | 24500 (19962–30825) | 100% | 64.2 | 151.6 |
| intermitente | normalizador | 300 (30 ms) | central_justo_sombra | 20600 (13012–29512) | 100% | 51.4 | 157.3 |
| intermitente | normalizador | 300 (30 ms) | central_informado | 29525 (22950–36038) | 100% | 51.2 | 126.1 |
| intermitente | normalizador | 400 (38 ms) | sempre | 8850 (4462–14538) | 100% | 28.6 | 101.2 |
| intermitente | normalizador | 400 (38 ms) | sma_contagem | 26075 (19850–31125) | 100% | 61.8 | 153.1 |
| intermitente | normalizador | 400 (38 ms) | sma_sombra | 20800 (12562–30588) | 100% | 44.5 | 154.3 |
| intermitente | normalizador | 400 (38 ms) | central_justo_contagem | 21525 (13375–30575) | 100% | 55.1 | 151.3 |
| intermitente | normalizador | 400 (38 ms) | central_justo_sombra | 18100 (12412–27612) | 100% | 39.5 | 158.6 |
| intermitente | normalizador | 400 (38 ms) | central_informado | 29000 (22238–35762) | 100% | 38.1 | 127.2 |
| intermitente | normalizador | 500 (50 ms) | sempre | 7025 (4412–13988) | 100% | 22.0 | 97.4 |
| intermitente | normalizador | 500 (50 ms) | sma_contagem | 23050 (15750–31138) | 100% | 48.4 | 152.3 |
| intermitente | normalizador | 500 (50 ms) | sma_sombra | 17975 (10125–29188) | 100% | 33.0 | 150.1 |
| intermitente | normalizador | 500 (50 ms) | central_justo_contagem | 23625 (15600–30712) | 100% | 48.3 | 150.5 |
| intermitente | normalizador | 500 (50 ms) | central_justo_sombra | 20225 (10000–27688) | 100% | 30.9 | 152.4 |
| intermitente | normalizador | 500 (50 ms) | central_informado | 26025 (18538–33675) | 100% | 27.0 | 109.5 |
| intermitente | normalizador | 650 (65 ms) | sempre | 6175 (4825–13625) | 100% | 16.3 | 91.7 |
| intermitente | normalizador | 650 (65 ms) | sma_contagem | 22600 (15775–30662) | 100% | 34.8 | 148.4 |
| intermitente | normalizador | 650 (65 ms) | sma_sombra | 18300 (9775–27338) | 100% | 25.2 | 149.6 |
| intermitente | normalizador | 650 (65 ms) | central_justo_contagem | 22650 (13562–30875) | 100% | 35.3 | 145.9 |
| intermitente | normalizador | 650 (65 ms) | central_justo_sombra | 17625 (9775–27488) | 100% | 24.3 | 153.7 |
| intermitente | normalizador | 650 (65 ms) | central_informado | 20800 (4850–31800) | 100% | 19.2 | 96.6 |
| intermitente | normalizador | 850 (83 ms) | sempre | 7225 (1562–19725) | 100% | 13.4 | 87.4 |
| intermitente | normalizador | 850 (83 ms) | sma_contagem | 22100 (14212–25500) | 100% | 23.9 | 143.7 |
| intermitente | normalizador | 850 (83 ms) | sma_sombra | 20100 (10075–28862) | 100% | 20.8 | 141.9 |
| intermitente | normalizador | 850 (83 ms) | central_justo_contagem | 21450 (14362–30675) | 100% | 25.9 | 141.6 |
| intermitente | normalizador | 850 (83 ms) | central_justo_sombra | 20600 (10075–28288) | 100% | 20.5 | 146.4 |
| intermitente | normalizador | 850 (83 ms) | central_informado | 17900 (2525–30850) | 100% | 13.3 | 93.7 |

(*) No nível 2, o mais_seguro_fixo (A2 + B1) nunca quebrou nos dados medidos; o juiz usa para ele a SUPOSIÇÃO pessimista (maior vazamento compatível), ver a calibração.

### O SMA compensa? Nível 2, por duração da troca

Cada Trigger contra o fixo_barato, o mais_seguro_fixo, o central justo da mesma variante (mesma informação, decisão centralizada) e o central informado (informação completa: referência ideal), os dois centrais na mesma duração. **compensa**: o SMA protege pelo menos tanto (mediana de cifragens até a chave maior ou igual e fração de comprometidos menor ou igual) e gasta menos corrente; **perde**: a outra política protege pelo menos tanto e gasta igual ou menos; **troca**: o SMA protege mais e gasta mais, ou protege menos e gasta menos; **misto**: a proteção não se ordena. Empate de mediana quando as faixas q25–q75 se sobrepõem; † = essa regra decidiu a classe (sem ela, a classe entre colchetes); **igual** (só contra os centrais): as mesmas trocas, nos mesmos passos, em todas as sementes, então o mesmo resultado, e só as mensagens mudam. A energia das trocas e as mensagens não entram; o número de trocas está na tabela acima. "Decisões iguais" = sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA da mesma variante. (*) suposição pessimista no mais_seguro_fixo.

| ameaça | atacante | duração da troca (cifragens) | Trigger | × fixo_barato | × mais_seguro_fixo* | × central justo | × central informado (ideal) | decisões iguais ao central justo |
|---|---|---|---|---|---|---|---|---|
| continua | ingenuo | 50 (0,96 ms) | contagem | compensa | compensa | perde | troca | 2/30 |
| continua | ingenuo | 50 (0,96 ms) | sombra | compensa | compensa | compensa | troca | 2/30 |
| continua | ingenuo | 100 (10 ms) | contagem | compensa | compensa | perde | troca | 0/30 |
| continua | ingenuo | 100 (10 ms) | sombra | compensa | compensa | compensa | troca | 3/30 |
| continua | ingenuo | 200 (20 ms) | contagem | compensa | compensa | perde | troca | 0/30 |
| continua | ingenuo | 200 (20 ms) | sombra | compensa | compensa | perde † [troca] | troca | 3/30 |
| continua | ingenuo | 250 (25 ms) | contagem | compensa | compensa | perde | troca | 0/30 |
| continua | ingenuo | 250 (25 ms) | sombra | compensa | compensa | compensa | troca | 3/30 |
| continua | ingenuo | 300 (30 ms) | contagem | troca | compensa | compensa | perde | 0/30 |
| continua | ingenuo | 300 (30 ms) | sombra | troca | compensa | compensa | perde | 2/30 |
| continua | ingenuo | 400 (38 ms) | contagem | troca | compensa | perde | perde | 0/30 |
| continua | ingenuo | 400 (38 ms) | sombra | troca | compensa | compensa | perde | 4/30 |
| continua | ingenuo | 500 (50 ms) | contagem | troca | compensa | perde | perde | 0/30 |
| continua | ingenuo | 500 (50 ms) | sombra | troca | compensa | compensa | perde | 7/30 |
| continua | ingenuo | 650 (65 ms) | contagem | troca | compensa | perde | perde | 0/30 |
| continua | ingenuo | 650 (65 ms) | sombra | troca | compensa | compensa | perde | 12/30 |
| continua | ingenuo | 850 (83 ms) | contagem | troca † [misto] | compensa † [misto] | perde | perde | 0/30 |
| continua | ingenuo | 850 (83 ms) | sombra | misto | misto | compensa | perde | 23/30 |
| continua | normalizador | 50 (0,96 ms) | contagem | troca | troca | compensa † [troca] | troca | 2/30 |
| continua | normalizador | 50 (0,96 ms) | sombra | troca | troca | igual | troca | 30/30 |
| continua | normalizador | 100 (10 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 100 (10 ms) | sombra | troca | troca | perde | troca | 29/30 |
| continua | normalizador | 200 (20 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 200 (20 ms) | sombra | troca | troca | compensa | troca | 29/30 |
| continua | normalizador | 250 (25 ms) | contagem | troca | troca | troca | troca | 0/30 |
| continua | normalizador | 250 (25 ms) | sombra | troca | troca | compensa | troca | 25/30 |
| continua | normalizador | 300 (30 ms) | contagem | perde | compensa † [troca] | compensa | compensa † [troca] | 0/30 |
| continua | normalizador | 300 (30 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 400 (38 ms) | contagem | perde | compensa † [troca] | perde | perde | 0/30 |
| continua | normalizador | 400 (38 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 500 (50 ms) | contagem | perde | troca | perde † [troca] | perde | 0/30 |
| continua | normalizador | 500 (50 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 650 (65 ms) | contagem | perde | troca | perde † [troca] | perde | 0/30 |
| continua | normalizador | 650 (65 ms) | sombra | perde | troca | igual | perde | 30/30 |
| continua | normalizador | 850 (83 ms) | contagem | perde | troca | perde | perde | 0/30 |
| continua | normalizador | 850 (83 ms) | sombra | perde | troca | perde | perde | 27/30 |
| intermitente | ingenuo | 50 (0,96 ms) | contagem | compensa | compensa | perde | compensa | 0/30 |
| intermitente | ingenuo | 50 (0,96 ms) | sombra | compensa | compensa | troca † [misto] | troca | 5/30 |
| intermitente | ingenuo | 100 (10 ms) | contagem | compensa | compensa | compensa | compensa | 0/30 |
| intermitente | ingenuo | 100 (10 ms) | sombra | compensa | compensa | perde | troca | 7/30 |
| intermitente | ingenuo | 200 (20 ms) | contagem | compensa | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 200 (20 ms) | sombra | compensa | compensa | compensa | troca | 5/30 |
| intermitente | ingenuo | 250 (25 ms) | contagem | compensa | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 250 (25 ms) | sombra | compensa | compensa | compensa | troca | 3/30 |
| intermitente | ingenuo | 300 (30 ms) | contagem | troca | compensa | compensa | troca | 0/30 |
| intermitente | ingenuo | 300 (30 ms) | sombra | troca | compensa | compensa | perde | 6/30 |
| intermitente | ingenuo | 400 (38 ms) | contagem | troca | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 400 (38 ms) | sombra | troca | compensa | compensa | perde | 5/30 |
| intermitente | ingenuo | 500 (50 ms) | contagem | troca | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 500 (50 ms) | sombra | troca | compensa | troca | perde | 6/30 |
| intermitente | ingenuo | 650 (65 ms) | contagem | troca | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 650 (65 ms) | sombra | troca | compensa | compensa | troca | 7/30 |
| intermitente | ingenuo | 850 (83 ms) | contagem | troca | compensa | perde | troca | 0/30 |
| intermitente | ingenuo | 850 (83 ms) | sombra | troca | compensa | compensa | troca | 5/30 |
| intermitente | normalizador | 50 (0,96 ms) | contagem | troca | troca | compensa † [troca] | troca | 0/30 |
| intermitente | normalizador | 50 (0,96 ms) | sombra | troca | troca | perde † [troca] | troca | 12/30 |
| intermitente | normalizador | 100 (10 ms) | contagem | troca | troca | perde | troca | 0/30 |
| intermitente | normalizador | 100 (10 ms) | sombra | troca | troca | compensa † [troca] | troca | 10/30 |
| intermitente | normalizador | 200 (20 ms) | contagem | troca | troca | perde | troca | 0/30 |
| intermitente | normalizador | 200 (20 ms) | sombra | troca | troca | compensa † [troca] | troca | 10/30 |
| intermitente | normalizador | 250 (25 ms) | contagem | troca | troca | perde | troca | 0/30 |
| intermitente | normalizador | 250 (25 ms) | sombra | troca | troca | compensa | troca | 7/30 |
| intermitente | normalizador | 300 (30 ms) | contagem | perde † [troca] | compensa † [troca] | compensa | perde | 0/30 |
| intermitente | normalizador | 300 (30 ms) | sombra | perde | compensa † [troca] | compensa † [troca] | perde | 7/30 |
| intermitente | normalizador | 400 (38 ms) | contagem | perde † [troca] | compensa † [troca] | perde † [troca] | perde | 0/30 |
| intermitente | normalizador | 400 (38 ms) | sombra | perde | compensa † [troca] | compensa | perde | 7/30 |
| intermitente | normalizador | 500 (50 ms) | contagem | perde | compensa † [troca] | perde | perde | 0/30 |
| intermitente | normalizador | 500 (50 ms) | sombra | perde | compensa † [troca] | compensa † [troca] | perde | 8/30 |
| intermitente | normalizador | 650 (65 ms) | contagem | perde | compensa † [troca] | perde | perde † [troca] | 0/30 |
| intermitente | normalizador | 650 (65 ms) | sombra | perde | compensa † [troca] | compensa | perde | 10/30 |
| intermitente | normalizador | 850 (83 ms) | contagem | perde | compensa † [troca] | perde † [troca] | perde † [troca] | 0/30 |
| intermitente | normalizador | 850 (83 ms) | sombra | perde | compensa † [troca] | compensa † [troca] | perde † [troca] | 8/30 |

### Em que condições o SMA compensa (duração da troca)

Gerado das tabelas acima. "Nos três cenários" = nível 1 (ameaça contínua) e nível 2 (contínua e intermitente), com o mesmo atacante. Compensar = proteger pelo menos tanto e gastar menos corrente. † = em pelo menos um cenário dessa duração, o "compensa" veio da sobreposição das faixas q25–q75 (empate de mediana). A energia das trocas e as mensagens não entram; o número de trocas está nas tabelas de duração. Central justo = o da mesma variante do Trigger.

| contra | atacante | Trigger | durações em que compensa nos três cenários | em pelo menos um cenário |
|---|---|---|---|---|
| fixo_barato | ingenuo | contagem | 50, 100, 200, 250 | 50, 100, 200, 250 |
| fixo_barato | ingenuo | sombra | 50, 100, 200, 250 | 50, 100, 200, 250 |
| fixo_barato | normalizador | contagem | — | — |
| fixo_barato | normalizador | sombra | — | — |
| mais_seguro_fixo | ingenuo | contagem | 50, 100, 200, 250, 300, 400 | 50, 100, 200, 250, 300, 400, 500, 650, 850† |
| mais_seguro_fixo | ingenuo | sombra | 50 | 50, 100, 200, 250, 300, 400, 500, 650, 850 |
| mais_seguro_fixo | normalizador | contagem | 300†, 400† | 300†, 400†, 500†, 650†, 850† |
| mais_seguro_fixo | normalizador | sombra | — | 300†, 400†, 500†, 650†, 850† |
| central_justo | ingenuo | contagem | 300 | 100, 300 |
| central_justo | ingenuo | sombra | — | 50, 100, 200, 250, 300, 400, 500, 650, 850 |
| central_justo | normalizador | contagem | 300 | 50†, 300 |
| central_justo | normalizador | sombra | — | 100†, 200†, 250, 300†, 400, 500†, 650, 850† |
| central_informado | ingenuo | contagem | — | 50, 100, 200, 250, 300, 400, 500, 650, 850 |
| central_informado | ingenuo | sombra | — | 50 |
| central_informado | normalizador | contagem | — | 300†, 400 |
| central_informado | normalizador | sombra | — | — |

Nos três cenários:

- Em relação ao **fixo barato (A0 + B1)**, o SMA compensa na corrente contra o atacante ingenuo, quando a troca leva até 250 cifragens (os dois Triggers); contra o atacante normalizador, em nenhuma das durações testadas (os dois Triggers).
- Em relação ao **mais seguro fixo (A2 + B1)**, o SMA compensa na corrente contra o atacante ingenuo, quando a troca leva até 400 cifragens (contagem) e até 50 cifragens (sombra); contra o atacante normalizador, só quando a troca leva 300 e 400 cifragens (contagem) e em nenhuma das durações testadas (sombra).
- Em relação ao **central justo da mesma variante**, o SMA compensa na corrente contra o atacante ingenuo, só quando a troca leva 300 cifragens (contagem) e em nenhuma das durações testadas (sombra); contra o atacante normalizador, só quando a troca leva 300 cifragens (contagem) e em nenhuma das durações testadas (sombra).
- Em relação ao **central informado (referência ideal)**, o SMA compensa na corrente contra o atacante ingenuo, em nenhuma das durações testadas (os dois Triggers); contra o atacante normalizador, em nenhuma das durações testadas (os dois Triggers).

Classes contra os dois centrais, somadas nos três cenários e nas durações (uma célula = cenário × duração; † não muda a contagem, só a marca nas tabelas por nível):

| contra | atacante | Trigger | igual | compensa | perde | troca | misto |
|---|---|---|---|---|---|---|---|
| central_justo | ingenuo | contagem | 0 | 5 | 22 | 0 | 0 |
| central_justo | ingenuo | sombra | 5 | 16 | 4 | 2 | 0 |
| central_justo | normalizador | contagem | 0 | 5 | 13 | 9 | 0 |
| central_justo | normalizador | sombra | 14 | 10 | 3 | 0 | 0 |
| central_informado | ingenuo | contagem | 0 | 11 | 5 | 11 | 0 |
| central_informado | ingenuo | sombra | 0 | 1 | 8 | 18 | 0 |
| central_informado | normalizador | contagem | 0 | 3 | 9 | 15 | 0 |
| central_informado | normalizador | sombra | 0 | 0 | 13 | 14 | 0 |

### QP3 (nível 2, até 100.000 cifragens): SMA × central justo × central informado

| N | ameaca | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) | mensagens (média) |
|---|---|---|---|---|---|---|---|---|---|
| 2 | continua | ingenuo | nunca | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 2 | continua | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 | 817 |
| 2 | continua | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 | 408 |
| 2 | continua | ingenuo | central_justo_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.4 | 3734 |
| 2 | continua | ingenuo | central_justo_sombra | 100000 (100000–100000) | 13% | 183.0 | 181.3 | 121.5 | 3469 |
| 2 | continua | ingenuo | central_informado | 100000 (100000–100000) | 7% | 3.8 | 3.7 | 81.7 | 3734 |
| 2 | continua | normalizador | nunca | 825 (650–950) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 2 | continua | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 | 52 |
| 2 | continua | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 | 17 |
| 2 | continua | normalizador | central_justo_contagem | 6450 (4812–7212) | 100% | 14.8 | 8.3 | 138.8 | 238 |
| 2 | continua | normalizador | central_justo_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 | 167 |
| 2 | continua | normalizador | central_informado | 8450 (6200–10550) | 100% | 13.7 | 7.5 | 137.7 | 331 |
| 2 | intermitente | ingenuo | nunca | 3925 (1912–5938) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 2 | intermitente | ingenuo | sma_contagem | 100000 (100000–100000) | 0% | 250.0 | 249.0 | 154.2 | 875 |
| 2 | intermitente | ingenuo | sma_sombra | 100000 (100000–100000) | 20% | 187.3 | 180.6 | 138.4 | 383 |
| 2 | intermitente | ingenuo | central_justo_contagem | 100000 (100000–100000) | 0% | 250.0 | 249.0 | 154.1 | 4000 |
| 2 | intermitente | ingenuo | central_justo_sombra | 100000 (100000–100000) | 23% | 166.2 | 159.6 | 141.8 | 3170 |
| 2 | intermitente | ingenuo | central_informado | 100000 (100000–100000) | 7% | 4.4 | 4.3 | 130.5 | 3752 |
| 2 | intermitente | normalizador | nunca | 3925 (1912–5938) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 2 | intermitente | normalizador | sma_contagem | 26075 (19850–31125) | 100% | 61.8 | 33.8 | 153.1 | 218 |
| 2 | intermitente | normalizador | sma_sombra | 20800 (12562–30588) | 100% | 44.5 | 22.6 | 154.3 | 97 |
| 2 | intermitente | normalizador | central_justo_contagem | 21525 (13375–30575) | 100% | 55.1 | 33.0 | 151.3 | 882 |
| 2 | intermitente | normalizador | central_justo_sombra | 18100 (12412–27612) | 100% | 39.5 | 20.6 | 158.6 | 817 |
| 2 | intermitente | normalizador | central_informado | 29000 (22238–35762) | 100% | 38.1 | 21.9 | 127.2 | 1153 |
| 4 | continua | ingenuo | nunca | 650 (600–738) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 4 | continua | ingenuo | sma_contagem | 700 (600–950) | 100% | 2.2 | 1.2 | 77.0 | 17 |
| 4 | continua | ingenuo | sma_sombra | 800 (600–36450) | 83% | 60.1 | 56.2 | 93.7 | 134 |
| 4 | continua | ingenuo | central_justo_contagem | 700 (600–100000) | 67% | 84.6 | 83.2 | 89.2 | 2698 |
| 4 | continua | ingenuo | central_justo_sombra | 775 (600–100000) | 67% | 82.4 | 80.5 | 89.6 | 2700 |
| 4 | continua | ingenuo | central_informado | 700 (600–950) | 100% | 2.2 | 1.2 | 77.0 | 59 |
| 4 | continua | normalizador | nunca | 650 (600–738) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 4 | continua | normalizador | sma_contagem | 700 (600–950) | 100% | 2.2 | 1.2 | 77.0 | 17 |
| 4 | continua | normalizador | sma_sombra | 800 (600–3875) | 100% | 4.5 | 1.5 | 100.9 | 17 |
| 4 | continua | normalizador | central_justo_contagem | 700 (600–5288) | 100% | 6.4 | 4.7 | 83.4 | 191 |
| 4 | continua | normalizador | central_justo_sombra | 775 (600–3575) | 100% | 4.5 | 1.3 | 98.7 | 158 |
| 4 | continua | normalizador | central_informado | 700 (600–950) | 100% | 2.2 | 1.2 | 61.0 | 59 |
| 4 | intermitente | ingenuo | nunca | 3325 (1488–5750) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 4 | intermitente | ingenuo | sma_contagem | 100000 (100000–100000) | 17% | 208.9 | 207.8 | 141.8 | 844 |
| 4 | intermitente | ingenuo | sma_sombra | 17450 (9700–96675) | 73% | 96.8 | 88.8 | 146.3 | 213 |
| 4 | intermitente | ingenuo | central_justo_contagem | 100000 (100000–100000) | 0% | 250.0 | 248.9 | 153.8 | 8000 |
| 4 | intermitente | ingenuo | central_justo_sombra | 100000 (9612–100000) | 43% | 146.1 | 139.3 | 142.6 | 4824 |
| 4 | intermitente | ingenuo | central_informado | 4025 (1562–100000) | 70% | 4.6 | 3.4 | 85.2 | 2594 |
| 4 | intermitente | normalizador | nunca | 3325 (1488–5750) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 4 | intermitente | normalizador | sma_contagem | 19875 (12575–30250) | 100% | 49.3 | 38.2 | 139.7 | 205 |
| 4 | intermitente | normalizador | sma_sombra | 12600 (7250–18300) | 100% | 33.3 | 23.1 | 157.7 | 84 |
| 4 | intermitente | normalizador | central_justo_contagem | 19600 (12638–25925) | 100% | 50.9 | 35.1 | 148.8 | 1610 |
| 4 | intermitente | normalizador | central_justo_sombra | 12100 (7525–19138) | 100% | 31.7 | 21.9 | 157.1 | 1097 |
| 4 | intermitente | normalizador | central_informado | 4025 (1562–18688) | 100% | 14.6 | 9.6 | 74.0 | 834 |
| 8 | continua | ingenuo | nunca | 600 (500–650) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 8 | continua | ingenuo | sma_contagem | 600 (512–650) | 100% | 1.9 | 0.9 | 61.8 | 33 |
| 8 | continua | ingenuo | sma_sombra | 600 (500–688) | 100% | 1.9 | 0.3 | 60.9 | 18 |
| 8 | continua | ingenuo | central_justo_contagem | 600 (512–650) | 100% | 1.9 | 0.8 | 55.7 | 93 |
| 8 | continua | ingenuo | central_justo_sombra | 600 (500–688) | 100% | 1.9 | 0.4 | 61.0 | 94 |
| 8 | continua | ingenuo | central_informado | 600 (512–650) | 100% | 1.9 | 0.9 | 61.8 | 93 |
| 8 | continua | normalizador | nunca | 600 (500–650) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 8 | continua | normalizador | sma_contagem | 600 (512–650) | 100% | 1.9 | 0.9 | 61.8 | 33 |
| 8 | continua | normalizador | sma_sombra | 600 (500–688) | 100% | 1.9 | 0.3 | 60.9 | 18 |
| 8 | continua | normalizador | central_justo_contagem | 600 (512–650) | 100% | 1.9 | 0.8 | 55.7 | 93 |
| 8 | continua | normalizador | central_justo_sombra | 600 (500–688) | 100% | 1.9 | 0.4 | 61.0 | 94 |
| 8 | continua | normalizador | central_informado | 600 (512–650) | 100% | 1.9 | 0.9 | 55.9 | 93 |
| 8 | intermitente | ingenuo | nunca | 3250 (1450–5262) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 8 | intermitente | ingenuo | sma_contagem | 100000 (1450–100000) | 47% | 135.5 | 134.2 | 121.0 | 565 |
| 8 | intermitente | ingenuo | sma_sombra | 9200 (1450–15375) | 100% | 37.0 | 30.3 | 142.8 | 111 |
| 8 | intermitente | ingenuo | central_justo_contagem | 100000 (1450–100000) | 40% | 157.2 | 155.4 | 124.0 | 10048 |
| 8 | intermitente | ingenuo | central_justo_sombra | 8600 (1450–14712) | 100% | 39.2 | 34.1 | 139.5 | 2483 |
| 8 | intermitente | ingenuo | central_informado | 3250 (1450–5275) | 100% | 3.3 | 1.9 | 64.1 | 688 |
| 8 | intermitente | normalizador | nunca | 3250 (1450–5262) | 100% | 0.0 | 0.0 | 54.7 | 0 |
| 8 | intermitente | normalizador | sma_contagem | 8500 (1450–30188) | 100% | 37.2 | 33.3 | 118.4 | 171 |
| 8 | intermitente | normalizador | sma_sombra | 7600 (1450–13750) | 100% | 23.1 | 18.8 | 141.2 | 80 |
| 8 | intermitente | normalizador | central_justo_contagem | 11125 (1450–18588) | 100% | 28.5 | 23.7 | 116.9 | 1799 |
| 8 | intermitente | normalizador | central_justo_sombra | 7150 (1450–13475) | 100% | 23.6 | 19.9 | 138.9 | 1490 |
| 8 | intermitente | normalizador | central_informado | 3250 (1450–5275) | 100% | 3.3 | 1.9 | 57.2 | 688 |

### QP3: efeito da organização e efeito da informação

Organização: cada Trigger do SMA contra o central justo da mesma variante (a mesma informação; a decisão distribuída em três agentes ou centralizada em um). Informação: o central justo contra o central informado (a mesma decisão centralizada; o informado sabe se a ameaça está ativa, a composição dos traços do atacante e o rho de cada combinação). A classe é a do critério da QP1, do ponto de vista do primeiro: **compensa** = protege pelo menos tanto e gasta menos corrente; **perde** = o segundo protege pelo menos tanto e gasta igual ou menos; **troca** e **misto** como na QP1; **igual** = as mesmas trocas, nos mesmos passos, em todas as sementes (centralizar não muda a decisão, só as mensagens). Cada célula: mediana de cifragens até a chave (comprometidos, corrente). Mensagens: média por execução (o central conta 1 relato por setor por passo).

| N | ameaça | atacante | variante | SMA | central justo | organização (SMA × justo) | decisões iguais | mensagens SMA / justo | central informado | informação (justo × informado) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | continua | ingenuo | contagem | 100000 (7%, 148 mA) | 100000 (7%, 147 mA) | perde | 0/30 | 817 / 3734 | 100000 (7%, 82 mA) | perde |
| 2 | continua | ingenuo | sombra | 100000 (13%, 119 mA) | 100000 (13%, 122 mA) | compensa | 4/30 | 408 / 3469 | 100000 (7%, 82 mA) | perde |
| 2 | continua | normalizador | contagem | 5925 (100%, 143 mA) | 6450 (100%, 139 mA) | perde | 0/30 | 52 / 238 | 8450 (100%, 138 mA) | perde |
| 2 | continua | normalizador | sombra | 4375 (100%, 151 mA) | 4375 (100%, 151 mA) | igual | 30/30 | 17 / 167 | 8450 (100%, 138 mA) | perde |
| 2 | intermitente | ingenuo | contagem | 100000 (0%, 154 mA) | 100000 (0%, 154 mA) | perde | 0/30 | 875 / 4000 | 100000 (7%, 130 mA) | troca |
| 2 | intermitente | ingenuo | sombra | 100000 (20%, 138 mA) | 100000 (23%, 142 mA) | compensa | 5/30 | 383 / 3170 | 100000 (7%, 130 mA) | perde |
| 2 | intermitente | normalizador | contagem | 26075 (100%, 153 mA) | 21525 (100%, 151 mA) | perde | 0/30 | 218 / 882 | 29000 (100%, 127 mA) | perde |
| 2 | intermitente | normalizador | sombra | 20800 (100%, 154 mA) | 18100 (100%, 159 mA) | compensa | 7/30 | 97 / 817 | 29000 (100%, 127 mA) | perde |
| 4 | continua | ingenuo | contagem | 700 (100%, 77 mA) | 700 (67%, 89 mA) | troca | 0/30 | 17 / 2698 | 700 (100%, 77 mA) | troca |
| 4 | continua | ingenuo | sombra | 800 (83%, 94 mA) | 775 (67%, 90 mA) | perde | 18/30 | 134 / 2700 | 700 (100%, 77 mA) | troca |
| 4 | continua | normalizador | contagem | 700 (100%, 77 mA) | 700 (100%, 83 mA) | compensa | 0/30 | 17 / 191 | 700 (100%, 61 mA) | perde |
| 4 | continua | normalizador | sombra | 800 (100%, 101 mA) | 775 (100%, 99 mA) | perde | 20/30 | 17 / 158 | 700 (100%, 61 mA) | perde |
| 4 | intermitente | ingenuo | contagem | 100000 (17%, 142 mA) | 100000 (0%, 154 mA) | troca | 0/30 | 844 / 8000 | 4025 (70%, 85 mA) | troca |
| 4 | intermitente | ingenuo | sombra | 17450 (73%, 146 mA) | 100000 (43%, 143 mA) | perde | 2/30 | 213 / 4824 | 4025 (70%, 85 mA) | troca |
| 4 | intermitente | normalizador | contagem | 19875 (100%, 140 mA) | 19600 (100%, 149 mA) | compensa | 0/30 | 205 / 1610 | 4025 (100%, 74 mA) | perde |
| 4 | intermitente | normalizador | sombra | 12600 (100%, 158 mA) | 12100 (100%, 157 mA) | perde | 3/30 | 84 / 1097 | 4025 (100%, 74 mA) | perde |
| 8 | continua | ingenuo | contagem | 600 (100%, 62 mA) | 600 (100%, 56 mA) | perde | 0/30 | 33 / 93 | 600 (100%, 62 mA) | compensa |
| 8 | continua | ingenuo | sombra | 600 (100%, 61 mA) | 600 (100%, 61 mA) | compensa | 21/30 | 18 / 94 | 600 (100%, 62 mA) | compensa |
| 8 | continua | normalizador | contagem | 600 (100%, 62 mA) | 600 (100%, 56 mA) | perde | 0/30 | 33 / 93 | 600 (100%, 56 mA) | compensa |
| 8 | continua | normalizador | sombra | 600 (100%, 61 mA) | 600 (100%, 61 mA) | compensa | 21/30 | 18 / 94 | 600 (100%, 56 mA) | perde |
| 8 | intermitente | ingenuo | contagem | 100000 (47%, 121 mA) | 100000 (40%, 124 mA) | troca | 0/30 | 565 / 10048 | 3250 (100%, 64 mA) | troca |
| 8 | intermitente | ingenuo | sombra | 9200 (100%, 143 mA) | 8600 (100%, 140 mA) | perde | 4/30 | 111 / 2483 | 3250 (100%, 64 mA) | perde |
| 8 | intermitente | normalizador | contagem | 8500 (100%, 118 mA) | 11125 (100%, 117 mA) | perde | 0/30 | 171 / 1799 | 3250 (100%, 57 mA) | perde |
| 8 | intermitente | normalizador | sombra | 7600 (100%, 141 mA) | 7150 (100%, 139 mA) | perde | 4/30 | 80 / 1490 | 3250 (100%, 57 mA) | perde |

### Peso do custo de operação (corrente relativa à base) na utilidade do Setor (w3, suposição), nível 2

| w3 | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| 0.5 | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| 0.5 | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| 0.5 | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| 0.5 | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| 0.1 | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| 0.1 | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| 0.1 | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| 0.1 | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| 0.0 | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| 0.0 | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| 0.0 | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| 0.0 | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |

### Módulos autenticados: tempo de verificação da etiqueta (suposição), nível 2

| t_verif_ms | atacante | politica | mediana (q25–q75) cifragens até a chave | comprometidos | trocas (média) | desnecessárias (média) | corrente média (mA) |
|---|---|---|---|---|---|---|---|
| 0.0 | ingenuo | sma_contagem | 100000 (100000–100000) | 7% | 233.4 | 232.4 | 147.6 |
| 0.0 | ingenuo | sma_sombra | 100000 (100000–100000) | 13% | 199.5 | 197.7 | 119.5 |
| 0.0 | normalizador | sma_contagem | 5925 (5038–7200) | 100% | 14.3 | 8.3 | 142.9 |
| 0.0 | normalizador | sma_sombra | 4375 (3425–4838) | 100% | 6.3 | 1.7 | 151.1 |
| 10.0 | ingenuo | sma_contagem | 100000 (100000–100000) | 10% | 180.1 | 178.2 | 144.2 |
| 10.0 | ingenuo | sma_sombra | 100000 (100000–100000) | 23% | 144.5 | 142.8 | 111.5 |
| 10.0 | normalizador | sma_contagem | 6200 (4825–7062) | 100% | 11.3 | 5.3 | 137.1 |
| 10.0 | normalizador | sma_sombra | 3975 (2925–4838) | 100% | 5.1 | 1.5 | 138.6 |
| 40.0 | ingenuo | sma_contagem | 825 (650–100000) | 60% | 50.7 | 49.2 | 94.3 |
| 40.0 | ingenuo | sma_sombra | 825 (650–100000) | 63% | 45.2 | 43.8 | 81.7 |
| 40.0 | normalizador | sma_contagem | 825 (650–4838) | 100% | 4.0 | 1.6 | 89.5 |
| 40.0 | normalizador | sma_sombra | 825 (650–3875) | 100% | 2.4 | 0.6 | 92.7 |
