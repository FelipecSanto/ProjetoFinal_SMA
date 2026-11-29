"""Calibração do previsor de traços contra o CPA real (nível 1), uma por conjunto de dados.

kappa: cifragens até o atacante ter a chave inteira ≈ kappa × n_de_rho(rho), em que rho é a correlação
média (16 bytes) do palpite certo na hipótese que mais vaza e n_de_rho é a fórmula gaussiana do Jean.
Calibrado com cenários estáticos (um módulo fixo, nenhuma troca) do CPA real, 30 ordens das cifragens:
  - kappa_mediana: mediana das cifragens até a chave ÷ n_de_rho (mediana entre as configurações);
  - kappa_q10: o mesmo com o quantil de 10% (conservador; é o que os Triggers e o central usam);
  - sigma_log: espalhamento (desvio do log) em torno de kappa_mediana.
Esse previsor (rho médio do palpite certo) é o do Trigger sombra: é o que ele consegue medir. Ele erra
quando o vazamento está num byte fraco ou quando palpites errados correlacionam tanto quanto o certo
("fantasmas"): na B1 (a0b1), rho médio 0,21 em reg_load prevê ≈ 610 cifragens, e o CPA real só quebra
em 7 de 30 ordens até 4.950.

O juiz (modelo-limite do nível 2, razão real das métricas e controlador central) usa outra coisa, a
seção "juiz": para cada configuração c e hipótese h, a mediana das cifragens até o CPA real acertar os 16
bytes naquela hipótese (30 ordens, censura contada) define rho_ef[c,h]: o r tal que o modelo do juiz
(ambiente_limite: z = sqrt(N)·r mais um passeio aleatório de ruído, quebra em z ≥ Z_ESTRELA) tenha essa
mediana. O tamanho do ruído (s) reproduz o espalhamento (sigma_log) das quebras medidas. Assim, numa
configuração fixa, o juiz reproduz o CPA real; nas misturas de trechos, o rho_ef se soma como o rho
(aproximação, conferida pela validação nível 1 × nível 2). Quando a hipótese quebra em menos da metade
das ordens, a mediana vem de uma log-normal com esse sigma_log e a fração que quebrou até 4.950; quando
não quebra em nenhuma, SUPOSIÇÃO: o maior vazamento compatível com 0 de 30 (fração 1/60), o que é
pessimista para o defensor.

Arquivos: dados/calibracao_2025.json (circuito inteiro, Vivado 2025.2) e dados/calibracao_2026.json
(setores A e B, Vivado 2026.2), gravados por `python -m sma_fpga.niveis --calibrar --dados <2025|2026>`.
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
KAPPA_PADRAO = 1.0
SIGMA_LOG_PADRAO = 0.25


def arquivo(dados: str) -> Path:
    return RAIZ / "dados" / f"calibracao_{dados}.json"


def dados_de(cfg) -> str:
    """'2026' se a configuração usa os módulos por setor (A*/B*), senão '2025'."""
    return "2026" if any(m[:1] in ("A", "B") and m[1:].isdigit() for m in cfg.todos_modulos()) else "2025"


def ler(dados: str = "2025") -> dict:
    a = arquivo(dados)
    return json.loads(a.read_text(encoding="utf-8")) if a.exists() else {}


def kappa_calibrado(dados: str = "2025") -> float:
    """kappa conservador (quantil de 10%), usado por quem DECIDE: os dois Triggers e o controlador central."""
    return float(ler(dados).get("kappa_q10", KAPPA_PADRAO))


def juiz(dados: str = "2025") -> dict:
    """Parâmetros do juiz (modelo-limite, razão real e controlador central), que usam rho_ef por hipótese:
    ruido (s do passeio aleatório), u_mediana e u_q10 (z² na mediana e no quantil de 10% das quebras com a
    configuração fixa). Sem a seção 'juiz' (calibração antiga): sem ruído e o z da fórmula do Jean."""
    j = ler(dados).get("juiz")
    if j:
        return {"ruido": float(j["ruido"]), "u_mediana": float(j["u_mediana"]), "u_q10": float(j["u_q10"]),
                "sigma_log": float(j["sigma_log"])}
    u = 2.0 * 3.719 ** 2
    return {"ruido": 0.0, "u_mediana": u, "u_q10": u, "sigma_log": SIGMA_LOG_PADRAO}


def com_rho_ef(stats: dict, dados: str) -> dict:
    """Acrescenta a cada configuração o rho_ef calibrado ((4, 16): por hipótese e byte); sem calibração,
    rho_ef = rho (4,)."""
    import numpy as np
    ref = ler(dados).get("juiz", {}).get("rho_ef", {})
    return {c: {**st, "rho_ef": np.array(ref[c], dtype=float) if c in ref else np.asarray(st["rho"], dtype=float)}
            for c, st in stats.items()}


def gravar(dados_cal: dict, dados: str) -> None:
    arquivo(dados).write_text(json.dumps(dados_cal, indent=2, ensure_ascii=False), encoding="utf-8")
