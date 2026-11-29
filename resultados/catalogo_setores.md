# Catálogo por setor (Vivado 2026.2)

Gerado por `python -m sma_fpga.catalogo_setores`. Medido em simulação (potência estimada pelo Vivado 2026.2 a partir da atividade da simulação temporizada; 4.999 cifragens, mesma chave e mesmos textos do Jean). Um módulo de um setor = AES inteiro com só aquele setor trocado e o outro no módulo 0.

Critério de diversidade: na ordem 0, 1, 2, o módulo entra se a correlação dos seus traços com cada módulo já aceito do setor for ≤ 0.8 nas janelas 1 e 11 (base × quick = 0,92 e 0,93); de preferência, com outra hipótese dominante.

| módulo | o que muda | ρ reg_load / sbox_load / reg_last / sbox_last | TTD90 (hipótese) | cifragens até a chave, CPA real: q10 / mediana | corr. traços vs módulo 0 (j1 / j11) | hipótese de maior ρ | LUTs / FFs / BRAM | critério |
|---|---|---|---|---|---|---|---|---|
| A0 (a0b0) | S-box em tabela; o Vivado põe em BRAM (só quando o registrador alimenta direto a S-box, isto é, com B0) | 0.092 / 0.189 / 0.044 / 0.184 | 1600 (sbox_load) | 600 / 750 (30/30) | 1.00 / 1.00 | sbox_load | 748 / 278 / 4.5 | referência do setor |
| A1 (a1b0) | S-box em tabela com -max_bram 0: ROM em LUTs (a 'nobram' do Jean) | 0.235 / 0.078 / 0.229 / 0.050 | 800 (reg_last) | 300 / 450 (30/30) | 0.45 / 0.30 | reg_load | 1251 / 422 / 0 | passa (maior corr. com os já aceitos: A0 0.45 / 0.30; limite 0.8 nas duas janelas); muda a hipótese dominante |
| A2 (a2b0) | S-box calculada: inversão em GF((2^4)^2), lógica pura, sem tabela | 0.105 / 0.035 / 0.102 / 0.017 | > 3200 (nenhuma hipótese) | 1895 / 2875 (30/30) | 0.20 / 0.11 | reg_load | 1593 / 262 / 0 | passa (maior corr. com os já aceitos: A1 0.42 / 0.39; limite 0.8 nas duas janelas); mesma hipótese dominante |
| B0 (a0b0) | registrador de estado depois da AddRoundKey (aes_iter.vhd do Jean) | 0.092 / 0.189 / 0.044 / 0.184 | 1600 (sbox_load) | 600 / 750 (30/30) | 1.00 / 1.00 | sbox_load | 748 / 278 / 4.5 | referência do setor |
| B1 (a0b1) | registrador antes da AddRoundKey: guarda s xor k; carrega pt; a AddRoundKey vira lógica na entrada da S-box | 0.210 / 0.064 / 0.158 / 0.035 | > 3200 (nenhuma hipótese) | 1645 / > 4999 (7/30) | 0.34 / 0.21 | reg_load | 1244 / 270 / 1 | passa (maior corr. com os já aceitos: B0 0.34 / 0.21; limite 0.8 nas duas janelas); muda a hipótese dominante |
| B2 (a0b2) | ping-pong: dois registradores que se alternam; cada um vai de s(r-2) a s(r); mux escolhe o atual | 0.228 / 0.078 / 0.219 / 0.054 | 800 (reg_last) | 400 / 600 (30/30) | 0.45 / 0.30 | reg_load | 1589 / 399 / 1 | não passa (maior corr. com os já aceitos: B1 0.81 / 0.63; limite 0.8 nas duas janelas); mesma hipótese dominante |

## As 9 combinações (usadas pelo nível 1 e pelo modelo-limite)

| config | ρ reg_load / sbox_load / reg_last / sbox_last | TTD90 | CPA real q10 / mediana | média j1 / j11 (mA) | LUTs / FFs / BRAM | WNS (ns) | estados |
|---|---|---|---|---|---|---|---|
| a0b0 | 0.092 / 0.189 / 0.044 / 0.184 | 1600 (sbox_load) | 600 / 750 (30/30) | 55.181 / 54.294 | 748 / 278 / 4.5 | 1.926 | ok |
| a1b0 | 0.235 / 0.078 / 0.229 / 0.050 | 800 (reg_last) | 300 / 450 (30/30) | 68.502 / 78.082 | 1251 / 422 / 0 | 3.288 | ok |
| a2b0 | 0.105 / 0.035 / 0.102 / 0.017 | > 3200 (-) | 1895 / 2875 (30/30) | 159.007 / 204.864 | 1593 / 262 / 0 | 0.28 | ok |
| a0b1 | 0.210 / 0.064 / 0.158 / 0.035 | > 3200 (-) | 1645 / > 4999 (7/30) | 68.397 / 75.785 | 1244 / 270 / 1 | 3.163 | ok |
| a0b2 | 0.228 / 0.078 / 0.219 / 0.054 | 800 (reg_last) | 400 / 600 (30/30) | 86.42 / 91.669 | 1589 / 399 / 1 | 2.316 | ok |
| a1b1 | 0.200 / 0.065 / 0.158 / 0.041 | > 3200 (-) | 2740 / 4050 (28/30) | 73.246 / 80.851 | 1315 / 294 / 0 | 3.22 | ok |
| a1b2 | 0.228 / 0.086 / 0.213 / 0.059 | 800 (reg_last) | 445 / 550 (30/30) | 90.684 / 101.734 | 1713 / 423 / 0 | 2.268 | ok |
| a2b1 | 0.070 / 0.033 / 0.024 / 0.016 | > 3200 (-) | > 4999 / > 4999 (0/30) | 156.178 / 208.128 | 1594 / 262 / 0 | 0.313 | ok |
| a2b2 | 0.071 / 0.025 / 0.031 / 0.016 | > 3200 (-) | > 4999 / > 4999 (0/30) | 209.051 / 276.037 | 2035 / 391 / 0 | 0.136 | ok |

Quando o CPA real não quebra em pelo menos 10% (q10) ou metade (mediana) das 30 ordens, o valor aparece como "> 4999": as ordens que não quebraram contam no quantil (não são descartadas).

## A base e a nobram do 2026.2 contra o 2025.2

Mesmos textos, mesma chave, mesmo VHDL; muda só a versão do Vivado.

| 2026.2 | 2025.2 | hipótese | ρ 2026.2 | ρ 2025.2 | TTD90 2026.2 | TTD90 2025.2 |
|---|---|---|---|---|---|---|
| a0b0 | base | reg_load | 0.0923 | 0.0878 | > 3200 | > 3200 |
| a0b0 | base | sbox_load | 0.1893 | 0.1836 | 1600 | 1600 |
| a0b0 | base | reg_last | 0.0438 | 0.0469 | > 3200 | > 3200 |
| a0b0 | base | sbox_last | 0.184 | 0.174 | > 3200 | > 3200 |
| a1b0 | nobram | reg_load | 0.2347 | 0.2098 | 3200 | > 3200 |
| a1b0 | nobram | sbox_load | 0.0777 | 0.1047 | > 3200 | > 3200 |
| a1b0 | nobram | reg_last | 0.2285 | 0.1998 | 800 | 1600 |
| a1b0 | nobram | sbox_last | 0.0495 | 0.074 | > 3200 | > 3200 |

| 2026.2 | 2025.2 | traço | corrente média 2026.2 (mA) | corrente média 2025.2 (mA) | correlação entre os dois traços, cifragem a cifragem |
|---|---|---|---|---|---|
| a0b0 | base | corrente média janela 1 | 55.181 | 51.576 | 0.9891 |
| a0b0 | base | corrente média janela 11 | 54.294 | 50.935 | 0.9847 |
| a1b0 | nobram | corrente média janela 1 | 68.502 | 60.754 | 0.9496 |
| a1b0 | nobram | corrente média janela 11 | 78.082 | 72.939 | 0.9305 |

### Correlação entre os traços das combinações, janela 1

| | a0b0 | a1b0 | a2b0 | a0b1 | a0b2 | a1b1 | a1b2 | a2b1 | a2b2 |
|---|---|---|---|---|---|---|---|---|---|
| a0b0 | 1.00 | 0.45 | 0.20 | 0.34 | 0.45 | 0.33 | 0.48 | 0.17 | 0.16 |
| a1b0 | 0.45 | 1.00 | 0.42 | 0.79 | 0.88 | 0.75 | 0.89 | 0.28 | 0.27 |
| a2b0 | 0.20 | 0.42 | 1.00 | 0.41 | 0.43 | 0.39 | 0.42 | 0.48 | 0.54 |
| a0b1 | 0.34 | 0.79 | 0.41 | 1.00 | 0.81 | 0.87 | 0.82 | 0.33 | 0.28 |
| a0b2 | 0.45 | 0.88 | 0.43 | 0.81 | 1.00 | 0.78 | 0.90 | 0.31 | 0.32 |
| a1b1 | 0.33 | 0.75 | 0.39 | 0.87 | 0.78 | 1.00 | 0.79 | 0.33 | 0.28 |
| a1b2 | 0.48 | 0.89 | 0.42 | 0.82 | 0.90 | 0.79 | 1.00 | 0.30 | 0.29 |
| a2b1 | 0.17 | 0.28 | 0.48 | 0.33 | 0.31 | 0.33 | 0.30 | 1.00 | 0.49 |
| a2b2 | 0.16 | 0.27 | 0.54 | 0.28 | 0.32 | 0.28 | 0.29 | 0.49 | 1.00 |

### Correlação entre os traços das combinações, janela 11

| | a0b0 | a1b0 | a2b0 | a0b1 | a0b2 | a1b1 | a1b2 | a2b1 | a2b2 |
|---|---|---|---|---|---|---|---|---|---|
| a0b0 | 1.00 | 0.30 | 0.11 | 0.21 | 0.30 | 0.24 | 0.32 | 0.07 | 0.08 |
| a1b0 | 0.30 | 1.00 | 0.39 | 0.60 | 0.85 | 0.61 | 0.83 | 0.10 | 0.13 |
| a2b0 | 0.11 | 0.39 | 1.00 | 0.30 | 0.39 | 0.31 | 0.36 | 0.39 | 0.52 |
| a0b1 | 0.21 | 0.60 | 0.30 | 1.00 | 0.63 | 0.78 | 0.60 | 0.21 | 0.13 |
| a0b2 | 0.30 | 0.85 | 0.39 | 0.63 | 1.00 | 0.65 | 0.86 | 0.12 | 0.15 |
| a1b1 | 0.24 | 0.61 | 0.31 | 0.78 | 0.65 | 1.00 | 0.63 | 0.25 | 0.13 |
| a1b2 | 0.32 | 0.83 | 0.36 | 0.60 | 0.86 | 0.63 | 1.00 | 0.12 | 0.14 |
| a2b1 | 0.07 | 0.10 | 0.39 | 0.21 | 0.12 | 0.25 | 0.12 | 1.00 | 0.44 |
| a2b2 | 0.08 | 0.13 | 0.52 | 0.13 | 0.15 | 0.13 | 0.14 | 0.44 | 1.00 |
