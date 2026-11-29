"""Linhas de base (sem agentes) e controladores centrais com informação completa (QP3; o central justo, com a
informação do SMA, fica em central_justo.py).

Todas rodam no MESMO simulador do SMA (`motor.rodar_politica`), com as mesmas
restrições: ICAP única, orçamento compartilhado e duração da troca.

Interface: iniciar(sim); decidir(sim, percepcao) -> lista de (setor, novo_modulo).
"""
from __future__ import annotations

import numpy as np

from .simulador import Percepcao, Simulador


def proximo_ciclico(modulos: tuple, atual: str) -> str:
    """Próximo módulo na ordem fixa do catálogo (base -> quick -> nobram -> base)."""
    i = modulos.index(atual)
    return modulos[(i + 1) % len(modulos)]


class Nunca:
    """Nunca reconfigura."""

    nome = "nunca"
    mensagens = 0

    def iniciar(self, sim: Simulador) -> None:
        pass

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        return []


class Periodica:
    """A cada `periodo` passos, troca o próximo setor (rodízio) para o próximo módulo do ciclo.

    periodo = 1 é 'trocar sempre': uma troca atrás da outra, limitada só pela ICAP e
    pelo orçamento.
    """

    mensagens = 0

    def __init__(self, periodo: int = 1):
        self.periodo = max(1, int(periodo))
        self.nome = "sempre" if self.periodo == 1 else f"periodica_{self.periodo}"

    def iniciar(self, sim: Simulador) -> None:
        self.proximo_setor = 0
        self.ultimo = -10**9

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        if not sim.icap_livre or perc.t - self.ultimo < self.periodo:
            return []
        s = self.proximo_setor
        self.proximo_setor = (s + 1) % sim.cfg.n_setores
        self.ultimo = perc.t
        return [(s, proximo_ciclico(sim.cfg.modulos_do_setor(s), sim.modulo[s]))]


class Aleatoria:
    """A cada passo, com probabilidade p, troca um setor sorteado para um módulo sorteado."""

    mensagens = 0

    def __init__(self, p: float = 0.1):
        self.p = p
        self.nome = f"aleatoria_{p:g}"

    def iniciar(self, sim: Simulador) -> None:
        self.rng = np.random.default_rng(sim.cfg.semente + 1_000_003)

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        if self.rng.random() >= self.p or not sim.icap_livre:
            return []
        s = int(self.rng.integers(sim.cfg.n_setores))
        outros = [m for m in sim.cfg.modulos_do_setor(s) if m != sim.modulo[s]]
        return [(s, outros[int(self.rng.integers(len(outros)))])]


class MaisSeguroFixo:
    """Fixa, antes de começar, o módulo de maior limite de traços em todos os setores."""

    nome = "mais_seguro_fixo"
    mensagens = 0

    def iniciar(self, sim: Simulador) -> None:
        fixos = {}
        for s in range(sim.cfg.n_setores):
            cat = sim.cfg.modulos_do_setor(s)
            fixos[s] = max(cat, key=lambda m: (sim.limite(m), -cat.index(m)))
        sim.configurar_inicial(fixos)

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        return []


class FixoBarato:
    """Fixa, antes de começar, a configuração de MENOR corrente entre as que o CPA real não quebra em pelo menos
    metade das ordens (calibração, configuração fixa, 30 ordens até 4.950); se nenhuma resiste, a de maior
    mediana (empate: menor corrente). É a referência de custo para o SMA: com DFX, a área reservada é a do
    maior módulo de qualquer jeito, e o que muda com o módulo ativo é a corrente. Só nos níveis 1 e 2."""

    nome = "fixo_barato"
    mensagens = 0

    def escolher(self, sim: Simulador) -> tuple:
        import itertools
        from .calibracao import dados_de, ler
        from .tracos import nome_config
        n_reais = getattr(sim, "n_reais", 1)
        conf = ler(dados_de(sim.cfg)).get("juiz", {}).get("por_config", {})
        opcoes = []
        for mods in itertools.product(*[sim.cfg.modulos_do_setor(s) for s in range(n_reais)]):
            c = nome_config(mods)
            if c not in conf or c not in sim.stats:
                continue
            k, n = (int(x) for x in conf[c]["conferencia"]["quebras_cpa_real"].split("/"))
            med = conf[c]["conferencia"]["mediana_chave_inteira_cpa_real"]
            med = float("inf") if isinstance(med, str) else float(med)
            corrente = float(np.mean(sim.stats[c]["mu"]))
            opcoes.append((k < n / 2, med, -corrente, mods))
        resistem = [o for o in opcoes if o[0]]
        if resistem:
            return min(resistem, key=lambda o: -o[2])[3]
        return max(opcoes, key=lambda o: (o[1], o[2]))[3]

    def iniciar(self, sim: Simulador) -> None:
        mods = self.escolher(sim)
        sim.configurar_inicial({s: mods[s % len(mods)] for s in range(sim.cfg.n_setores)})

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        return []


class DeteccaoRespostaFixa:
    """Um detector de ataque dispara; a resposta é sempre a mesma troca.

    Detector (SUPOSIÇÃO): a cada passo, se o ataque está ativo, dispara com
    probabilidade `pd`; se não está, dispara com probabilidade `pfa` (alarme falso).
    Resposta fixa: o próximo setor do rodízio vai para o próximo módulo do ciclo.
    """

    mensagens = 0

    def __init__(self, pd: float = 0.9, pfa: float = 0.01):
        self.pd, self.pfa = pd, pfa
        self.nome = "deteccao_resposta_fixa"

    def iniciar(self, sim: Simulador) -> None:
        self.rng = np.random.default_rng(sim.cfg.semente + 2_000_003)
        self.proximo_setor = 0
        self.alarmes = 0

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        dispara = self.rng.random() < (self.pd if sim.ameaca_ativa else self.pfa)
        self.alarmes += int(dispara)
        if not dispara or not sim.icap_livre:
            return []
        s = self.proximo_setor
        self.proximo_setor = (s + 1) % sim.cfg.n_setores
        return [(s, proximo_ciclico(sim.cfg.modulos_do_setor(s), sim.modulo[s]))]


class ControladorCentral:
    """Controlador central com informação completa (referência da QP3).

    Vê o que nenhum agente vê: os traços REAIS do adversário por setor, se a ameaça
    está ativa e quanto cada troca realmente invalida (o modo de aproveitamento do
    ambiente). Quando a ICAP está livre, troca o setor de maior razão projetada para
    o fim da troca, se ela passar de `limiar`; escolhe o módulo que deixa menos
    traços úteis e tem maior limite, descontada a área.

    Mensagens (SUPOSIÇÃO para a QP3): para ter informação completa, cada setor
    reporta seu estado a cada passo: N mensagens por passo.
    """

    nome = "central"

    def __init__(self, limiar: float = 0.6, w3: float = 0.5):
        self.limiar, self.w3 = limiar, w3
        self.mensagens = 0

    def iniciar(self, sim: Simulador) -> None:
        self.mensagens = 0

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        cfg = sim.cfg
        self.mensagens += cfg.n_setores
        if not sim.icap_livre or cfg.custo_troca > sim.orcamento + 1e-9:
            return []
        avanco = sim.d_reconfig * cfg.cifragens_por_passo if sim.ameaca_ativa else 0
        proj = [(sim.tracos_adv[s] + avanco) / sim.limite(sim.modulo[s]) for s in range(cfg.n_setores)]
        s = int(np.argmax(proj))
        if proj[s] < self.limiar:
            return []
        atual = sim.modulo[s]

        def valor(m: str) -> float:
            restante = sim.tracos_adv[s] * sim.apr.fator(atual, m)
            folga = 1.0 - restante / sim.limite(m)
            return folga * sim.limite(m) / max(sim.limite(x) for x in cat) - self.w3 * sim.cat[m].custo_oper_rel

        cat = cfg.modulos_do_setor(s)
        novo = max((m for m in cat if m != atual), key=lambda m: (valor(m), -cat.index(m)))
        return [(s, novo)]


class CentralInformado:
    """Controlador central com informação completa, para os níveis 1 e 2 (QP3).

    Vê o que nenhum agente vê: se a ameaça está ativa, a composição dos traços que o atacante registrou
    (quantos sob cada configuração) e o rho medido de cada configuração por hipótese. Quando a ICAP está
    livre e o progresso projetado do atacante (fim de uma troca começada agora) passa do limiar no
    núcleo mais avançado, escolhe, entre os setores desse núcleo e os módulos do catálogo, a troca que
    deixa o menor progresso projetado depois de mais 2 trocas de traços; desempata pela área.
    Usa o modelo do juiz (rho_ef de cada configuração) com o limite conservador dele (quantil de 10%).
    Mensagens: 1 relato por setor por passo (SUPOSIÇÃO). Nas saídas dos níveis 1 e 2 chama-se central_informado (até a
    tag pf-codigo-v2, "central"); o central com a informação do SMA é o central justo (central_justo.py).
    """

    nome = "central_informado"

    def __init__(self, limiar: float = 0.6, w3: float = 0.5, kappa: float | None = None):
        self.limiar, self.w3, self.kappa_fixo = limiar, w3, kappa
        self.mensagens = 0

    def iniciar(self, sim: Simulador) -> None:
        from .calibracao import dados_de, juiz
        self.mensagens = 0
        j = juiz(dados_de(sim.cfg))
        self.kappa = self.kappa_fixo or j["u_q10"] / j["u_mediana"]   # fator do limite (1 = mediana)

    def decidir(self, sim: Simulador, perc: Percepcao) -> list:
        from .ambiente_limite import progresso_juiz
        import copy
        cfg = sim.cfg
        self.mensagens += cfg.n_setores
        if not sim.icap_livre or cfg.custo_troca > sim.orcamento + 1e-9:
            return []
        B = cfg.cifragens_por_passo
        ant = sim.d_reconfig * B if sim.ameaca_ativa else 0
        prog = sim.progresso_atacante(ant, self.kappa)
        k, _h = np.unravel_index(int(np.argmax(prog)), prog.shape)
        if prog[k].max() < self.limiar:
            return []
        melhor, chave_melhor = None, None
        for papel in range(sim.n_reais):
            s = k * sim.n_reais + papel
            cat = cfg.modulos_do_setor(s)
            for m in cat:
                if m == sim.modulo[s]:
                    continue
                mods = list(sim.modulo)
                mods[s] = m
                a = copy.deepcopy(sim.at[k])
                a.somar(sim.stats[sim.config_do_nucleo(k, mods)], 2 * sim.d_reconfig * B)
                futuro = float(np.max(progresso_juiz(a, cfg.atacante, sim.u_med * self.kappa)))
                chave = (round(futuro, 9), self.w3 * sim.cat[m].custo_oper_rel, s, cat.index(m))
                if chave_melhor is None or chave < chave_melhor:
                    melhor, chave_melhor = (s, m), chave
        return [melhor] if melhor else []


def linhas_de_base() -> list:
    """As linhas de base da QP1, na ordem do relatório."""
    return [Nunca(), Periodica(1), Periodica(20), Aleatoria(0.1), MaisSeguroFixo(), DeteccaoRespostaFixa()]
