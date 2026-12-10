"""Motor em Python puro: roda o SMA (mesma lógica dos agentes MASPY) e as linhas de base.

Serve para os experimentos em massa (30+ sementes), que precisam ser rápidos e
reprodutíveis. A ordem das fases é a mesma do relógio do MASPY (`agentes_maspy.py`):

  passo t:  ambiente avança (cifragens, adversário, ICAP)
            fase 1  Setores percebem modulo(atual, mod) e, se mudou, enviam melhor_troca
            fase 2  Trigger percebe potencia(W) e estado(atual) e envia sinal(es)
            fase 3  Escolha percebe a ICAP e decide; executa trocarmodulo(new, setor)
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from typing import Callable

from .catalogo import Aproveitamento, DiversidadeHipoteses, carregar_catalogo
from .logica import LogicaEscolha, LogicaSetor, LogicaTrigger, LogicaTriggerSombra, ParametrosSMA
from .simulador import Config, Simulador

TRIGGERS = ("contagem", "sombra")


def n_reais(cfg: Config) -> int:
    return len(cfg.catalogos) if cfg.catalogos else 1


def criar_simulador(cfg: Config, catalogo=None, banco=None) -> Simulador:
    catalogo = catalogo or carregar_catalogo()
    if cfg.ataque == "cpa":
        from .ambiente_cpa import SimuladorCPA
        if banco is None:
            raise ValueError("o nível 1 (ataque='cpa') precisa do banco de traços")
        return SimuladorCPA(cfg, catalogo, banco, Aproveitamento(cfg.aproveitamento))
    if cfg.ataque == "limite":
        from .ambiente_limite import SimuladorLimite
        return SimuladorLimite(cfg, catalogo, Aproveitamento(cfg.aproveitamento))
    return Simulador(cfg, catalogo, Aproveitamento(cfg.aproveitamento))


def crenca_do_setor(cfg: Config, catalogo, sim: Simulador):
    """No modelo de contagem o Setor acredita na premissa da proposta (trocar invalida, salvo módulos
    idênticos). Com os catálogos medidos por hipótese (níveis 1 e 2), a crença vem do catálogo."""
    if cfg.ataque == "contagem":
        return Aproveitamento("premissa", sim.apr.corr)
    return DiversidadeHipoteses(catalogo)


def criar_trigger(tipo: str, cfg: Config, catalogo, params: ParametrosSMA, sim: Simulador):
    todos = cfg.todos_modulos()
    if tipo == "contagem":
        return LogicaTrigger(cfg.n_setores, {m: catalogo[m] for m in todos}, params)
    if tipo == "sombra":
        if cfg.ataque == "cpa":
            from .atacante import PrevisorCPA
            from .calibracao import dados_de, kappa_calibrado
            previsor = PrevisorCPA(sim.banco, kappa_calibrado(dados_de(cfg)))
        elif cfg.ataque == "limite":
            previsor = sim.previsor_sombra()
        else:
            raise ValueError("o Trigger sombra precisa de traços (ataque='cpa' ou 'limite')")
        return LogicaTriggerSombra(cfg.n_setores, n_reais(cfg), previsor, params)
    raise ValueError(f"Trigger desconhecido: {tipo}")


def rodar_sma(cfg: Config, params: ParametrosSMA | None = None, catalogo=None,
              registrar: Callable[[str], None] | None = None, trigger: str = "contagem", banco=None) -> dict:
    """Executa o SMA de dois níveis no motor puro. Devolve métricas, decisões e mensagens."""
    catalogo = catalogo or carregar_catalogo()
    params = params or ParametrosSMA(fonte_limite=cfg.fonte_limite)
    sim = criar_simulador(cfg, catalogo, banco)
    crenca = crenca_do_setor(cfg, catalogo, sim)
    setores = [LogicaSetor(s, catalogo, cfg.modulos_do_setor(s), params, cfg.custo_troca, crenca)
               for s in range(cfg.n_setores)]
    trig = criar_trigger(trigger, cfg, catalogo, params, sim)
    escolha = LogicaEscolha(cfg.n_setores, cfg.orcamento)
    msgs: Counter = Counter()
    decisoes = []
    a_caminho: list = []                        # sinais atrasados (atraso_sinal > 0): (passo de entrega, passo do sinal, sinal)
    log = registrar or (lambda _m: None)
    for _ in range(cfg.passos):
        if sim.encerrado:
            break
        perc = sim.avancar()
        t = perc.t
        # fase 1: Setores
        for ag in setores:
            p = ag.perceber_modulo(perc.modulo[ag.setor])
            if p is not None:
                msgs["melhor_troca"] += 1
                escolha.receber_proposta(p, t)
                log(f"[t={t}] (1) setor_{p.setor} propõe {p.ativo}->{p.novo} U={p.utilidade:.3f} custo={p.custo:g}")
        # fase 2: Trigger (com atraso_sinal > 0 o sinal chega à Escolha só depois desses passos; a latência
        # sinal→troca continua contada a partir do passo em que o Trigger sinalizou)
        for sig in trig.perceber(perc.modulo, perc.potencia_W, perc.n_leituras, perc.amostras):
            msgs["sinal"] += 1
            log(f"[t={t}] (3) Trigger sinaliza setor_{sig.setor} urgência={sig.urgencia:.2f}")
            if params.atraso_sinal > 0:
                a_caminho.append((t + params.atraso_sinal, t, sig))
            else:
                escolha.receber_sinal(sig, t)
        while a_caminho and a_caminho[0][0] <= t:
            _, t_origem, sig = a_caminho.pop(0)
            escolha.receber_sinal(sig, t_origem)
        # fase 3: Escolha
        d = escolha.decidir(t, sim.icap_livre, perc.modulo)
        if d is not None:
            ok, motivo = sim.trocarmodulo(d.novo, d.setor, d.t_sinal)
            if ok:
                decisoes.append((t, d.setor, d.novo))
                log(f"[t={t}] (4) Escolha executa trocarmodulo({d.novo}, setor_{d.setor}) pela ICAP")
            else:
                escolha.estornar(d)
    m = sim.metricas()
    m.update({
        "mensagens_total": sum(msgs.values()),
        "mensagens_melhor_troca": msgs["melhor_troca"],
        "mensagens_sinal": msgs["sinal"],
        "adiamentos_escolha_icap": escolha.adiamentos,
        "descartes_orcamento": escolha.descartes,
        "sinais_obsoletos": escolha.obsoletos,
    })
    return {"metricas": m, "decisoes": decisoes, "mensagens": dict(msgs),
            "trocas": [asdict(tr) for tr in sim.trocas]}


def montar_central_justo(variante: str, cfg: Config, catalogo, sim: Simulador, params: ParametrosSMA):
    """Monta o central justo com as mesmas peças que o rodar_sma monta (crenca_do_setor, LogicaSetor e
    criar_trigger). O simulador entra só aqui, como no SMA; o CentralJusto não guarda referência a ele."""
    from .central_justo import CentralJusto
    crenca = crenca_do_setor(cfg, catalogo, sim)
    setores = [LogicaSetor(s, catalogo, cfg.modulos_do_setor(s), params, cfg.custo_troca, crenca)
               for s in range(cfg.n_setores)]
    trig = criar_trigger(variante, cfg, catalogo, params, sim)
    return CentralJusto(variante, trig, setores, params, cfg.passos_reconfig(), cfg.cifragens_por_passo,
                        cfg.orcamento, cfg.custo_troca)


def rodar_central_justo(cfg: Config, variante: str = "contagem", params: ParametrosSMA | None = None, catalogo=None,
                        banco=None, registrar: Callable[[str], None] | None = None) -> dict:
    """Executa o central justo (QP3). A cada passo ele recebe só a Percepcao; o laço executa as trocas que ele pede."""
    catalogo = catalogo or carregar_catalogo()
    params = params or ParametrosSMA(fonte_limite=cfg.fonte_limite)
    sim = criar_simulador(cfg, catalogo, banco)
    central = montar_central_justo(variante, cfg, catalogo, sim, params)
    decisoes = []
    log = registrar or (lambda _m: None)
    for _ in range(cfg.passos):
        if sim.encerrado:
            break
        perc = sim.avancar()
        for setor, novo in central.decidir(perc):
            ok, _ = sim.trocarmodulo(novo, setor, central.quando_cruzou(setor, perc.t))
            if ok:
                decisoes.append((perc.t, setor, novo))
                log(f"[t={perc.t}] central_justo_{variante} executa trocarmodulo({novo}, setor_{setor}) "
                    f"({central.decisoes[-1][4]}, urgência={central.decisoes[-1][3]:.2f})")
            else:
                central.recusada(setor)
    m = sim.metricas()
    m.update({"mensagens_total": central.mensagens, "mensagens_melhor_troca": "", "mensagens_sinal": "",
              "adiamentos_escolha_icap": "", "descartes_orcamento": "", "sinais_obsoletos": "",
              "trocas_antecipadas": central.antecipadas})
    return {"metricas": m, "decisoes": decisoes, "trocas": [asdict(tr) for tr in sim.trocas]}


def rodar_politica(cfg: Config, politica, catalogo=None, banco=None) -> dict:
    """Executa uma política sem agentes (linha de base ou controlador central)."""
    catalogo = catalogo or carregar_catalogo()
    sim = criar_simulador(cfg, catalogo, banco)
    politica.iniciar(sim)
    decisoes = []
    for _ in range(cfg.passos):
        if sim.encerrado:
            break
        perc = sim.avancar()
        for setor, novo in politica.decidir(sim, perc):
            ok, _ = sim.trocarmodulo(novo, setor, perc.t)
            if ok:
                decisoes.append((perc.t, setor, novo))
    m = sim.metricas()
    m.update({"mensagens_total": getattr(politica, "mensagens", 0), "mensagens_melhor_troca": "",
              "mensagens_sinal": "", "adiamentos_escolha_icap": "", "descartes_orcamento": "", "sinais_obsoletos": ""})
    return {"metricas": m, "decisoes": decisoes, "trocas": [asdict(tr) for tr in sim.trocas]}
