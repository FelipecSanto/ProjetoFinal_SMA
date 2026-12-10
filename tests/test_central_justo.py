"""Central justo (QP3): a mesma informação do SMA, com a decisão centralizada."""
import inspect
import types
from dataclasses import replace

import numpy as np
import pytest

from sma_fpga.ambiente_limite import Acumulado
from sma_fpga.atacante import AtacanteCPA, SombraCPA
from sma_fpga.catalogo import carregar_catalogo, catalogos_setores
from sma_fpga.central_justo import CentralJusto, conflito_sem_troca, projetar
from sma_fpga.logica import LogicaSetor, LogicaTriggerSombra
from sma_fpga.motor import criar_simulador, montar_central_justo, rodar_central_justo
from sma_fpga.niveis import cfg_base, parametros_sma
from sma_fpga.simulador import Config, Percepcao, Simulador
from sma_fpga.tracos import carregar_banco_2025


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


@pytest.fixture(scope="module")
def banco():
    b = carregar_banco_2025(("base", "quick", "nobram"))
    b.H
    return b


def cfg2(**kw):
    """Nível 2, setores A e B, troca de 38 ms (400 cifragens = 8 passos)."""
    return replace(cfg_base(catalogos_setores(), "limite", 200), atacante="normalizador", **kw)


def cfg1(**kw):
    """Nível 1 com os traços do 2025.2 (circuito inteiro, um setor)."""
    base = dict(n_setores=1, modulos=("base", "nobram"), ataque="cpa", passos=99, orcamento=1000, fonte_limite="q10")
    base.update(kw)
    return Config(**base)


def alcancaveis(obj) -> list:
    """Objetos alcançáveis a partir de obj por atributos, listas, tuplas, conjuntos e dicionários (sem entrar em
    arrays do numpy, funções, módulos e classes)."""
    pula = (str, bytes, int, float, bool, type(None), np.ndarray, np.generic, type, types.FunctionType,
            types.MethodType, types.BuiltinFunctionType, types.ModuleType)
    vistos: dict = {}
    pilha = [obj]
    while pilha:
        o = pilha.pop()
        if isinstance(o, pula) or id(o) in vistos:
            continue
        vistos[id(o)] = o
        if isinstance(o, dict):
            pilha += list(o.keys()) + list(o.values())
        elif isinstance(o, (list, tuple, set, frozenset)):
            pilha += list(o)
        elif hasattr(o, "__dict__"):
            pilha += list(vars(o).values())
    return list(vistos.values())


# ------------------------------------------------------------------ garantia estrutural
@pytest.mark.parametrize("variante", ["contagem", "sombra"])
@pytest.mark.parametrize("nivel", [1, 2])
def test_central_justo_nao_alcanca_o_simulador(cat, banco, variante, nivel):
    """Depois da montagem, nada do que o central guarda leva ao simulador nem ao estado escondido dele (atacante do
    ambiente, composição dos traços, stats/rho de cada combinação, modelo do juiz, sorteios da ameaça). A decisão
    recebe só a percepção. (Na variante sombra do nível 1, o previsor guarda o banco de traços para o CPA com a chave
    conhecida, o mesmo objeto que o Trigger sombra do SMA guarda.)"""
    assert list(inspect.signature(CentralJusto.decidir).parameters) == ["self", "perc"]
    cfg = cfg1(semente=2) if nivel == 1 else cfg2(semente=2, n_setores=4, catalogos=catalogos_setores())
    sim = criar_simulador(cfg, cat, banco if nivel == 1 else None)
    central = montar_central_justo(variante, cfg, cat, sim, parametros_sma(cfg))
    for _ in range(12):
        perc = sim.avancar()
        for s, m in central.decidir(perc):
            assert sim.trocarmodulo(m, s, perc.t)[0]
    proibidos = [sim, sim.at, sim.stats, sim.tracos_adv, sim.rng] + list(sim.at)
    proibidos += [sim.atacante] if nivel == 1 else [sim.sombra, sim.rng_sombra] + list(sim.sombra)
    objs = alcancaveis(central)
    assert not any(o is x for o in objs for x in proibidos)
    assert not any(isinstance(o, (Simulador, Acumulado)) for o in objs)
    assert not any(isinstance(o, AtacanteCPA) and not isinstance(o, SombraCPA) for o in objs)


@pytest.mark.parametrize("variante", ["contagem", "sombra"])
def test_central_justo_decide_so_pela_percepcao(cat, variante):
    """As mesmas percepções, entregues a outro central montado num simulador com outro atacante, outra ameaça e outra
    semente (outro estado escondido), dão exatamente as mesmas decisões."""
    cfg = cfg2(semente=3, ameaca="intermitente", n_setores=4, catalogos=catalogos_setores())
    sim = criar_simulador(cfg, cat)
    c1 = montar_central_justo(variante, cfg, cat, sim, parametros_sma(cfg))
    percs, dec1 = [], []
    for _ in range(cfg.passos):
        perc = sim.avancar()
        percs.append(perc)
        d = c1.decidir(perc)
        dec1.append(d)
        for s, m in d:
            assert sim.trocarmodulo(m, s, perc.t)[0]
    assert sum(len(d) for d in dec1) > 0
    outro = replace(cfg, atacante="ingenuo", ameaca="continua", semente=99)
    c2 = montar_central_justo(variante, outro, cat, criar_simulador(outro, cat), parametros_sma(outro))
    assert [c2.decidir(p) for p in percs] == dec1


# ------------------------------------------------------------------ decisão
class PrevisorFixo:
    """Previsor falso do Trigger sombra: progresso (1 núcleo × 4 hipóteses) dado, subindo 0,01 por troca adiante."""

    def __init__(self, prog):
        self.prog = np.array([prog], dtype=float)

    def observar(self, amostras, estado):
        pass

    def progresso(self, antecipacao=0):
        return self.prog + 0.01 * (antecipacao // 400)


def central_sombra(cat, cfg, prog):
    p = parametros_sma(cfg)
    setores = [LogicaSetor(s, cat, cfg.modulos_do_setor(s), p, cfg.custo_troca) for s in range(2)]
    trig = LogicaTriggerSombra(2, 2, PrevisorFixo(prog), p)
    return CentralJusto("sombra", trig, setores, p, cfg.passos_reconfig(), 50, cfg.orcamento, cfg.custo_troca)


def test_central_justo_troca_o_unico_setor_acima_do_limiar(cat):
    cfg = cfg2()
    # contagem: no 1º passo, A0 = (50 + 400) / 600 = 0,75 ≥ 0,6 e B1 = 450 / 1.645 = 0,27
    c = montar_central_justo("contagem", cfg, cat, criar_simulador(cfg, cat), parametros_sma(cfg))
    assert c.decidir(Percepcao(1, {0: "A0", 1: "B1"}, 0.05, 50, icap_livre=False)) == []   # ICAP ocupada: espera
    assert c.decidir(Percepcao(2, {0: "A0", 1: "B1"}, 0.05, 50, icap_livre=True)) == [(0, "A2")]
    # a latência conta desde o passo em que o setor passou do limiar (1), e não desde a decisão (2)
    assert c.quando_cruzou(0, 2) == 1 and c.quando_cruzou(1, 2) == 2
    # sombra: hipóteses (reg_load, sbox_load, reg_last, sbox_last); o setor A responde pelas sbox_*, o B pelas reg_*
    c = central_sombra(cat, cfg, [0.10, 0.70, 0.10, 0.20])
    assert c.decidir(Percepcao(1, {0: "A0", 1: "B1"}, 0.05, 50, True)) == [(0, "A2")]
    c = central_sombra(cat, cfg, [0.70, 0.10, 0.20, 0.10])
    assert c.decidir(Percepcao(1, {0: "A2", 1: "B1"}, 0.05, 50, True)) == [(1, "B0")]


def test_central_justo_nao_troca_sem_urgencia_projetada(cat):
    # contagem, troca de 1 passo (0,96 ms = 50 cifragens), A2 + B1: B1 = (e + 50) / 1.645 passa de 0,6 com e = 950
    # (passo 19); até lá nenhuma urgência passa do limiar e o plano não mostra conflito
    cfg = cfg2(t_reconf_ms=0.96)
    c = montar_central_justo("contagem", cfg, cat, criar_simulador(cfg, cat), parametros_sma(cfg))
    decisoes = [c.decidir(Percepcao(t, {0: "A2", 1: "B1"}, 0.05, 50, True)) for t in range(1, 20)]
    assert decisoes[:18] == [[]] * 18 and decisoes[18] == [(1, "B0")]
    assert c.antecipadas == 0 and c.mensagens == 0
    # sombra com progresso baixo: nunca troca
    c = central_sombra(cat, cfg2(), [0.30, 0.40, 0.20, 0.10])
    assert all(c.decidir(Percepcao(t, {0: "A0", 1: "B0"}, 0.05, 50, True)) == [] for t in range(1, 30))


def test_plano_antecipa_so_quando_outro_setor_passaria_do_limite():
    r = [1 / 600, 1 / 600]
    # dois setores a 1 passo do limiar, subindo juntos; uma troca ocupa a ICAP 8 passos (400 cifragens). Esperando, o
    # segundo começaria em 1 + 8 passos, com 0,57 + 450/600 = 1,32: passaria do limite. Trocar agora baixa o máximo.
    ub = conflito_sem_troca([0.58, 0.57], r, [0, 1], d=8, B=50, limiar=0.6)
    assert ub == pytest.approx(1.32)
    assert projetar([0.58, 0.57], r, 0, [0, 1], 400)[0] < ub
    # longe do limiar (limite 1.645: 0,1 chega a 0,6 em 17 passos, depois das 8 da troca), ou com troca curta, não há
    # conflito
    assert conflito_sem_troca([0.1, 0.1], [1 / 1645] * 2, [0, 1], 8, 50, 0.6) is None
    assert conflito_sem_troca([0.58, 0.57], r, [0, 1], 1, 50, 0.6) is None
    # três setores igualmente urgentes: o plano não escolhe trocar um setor sem urgência (ordem lexicográfica)
    u3, r3 = [1.33, 0.24, 1.33, 1.33], [1 / 600, 1 / 1645, 1 / 600, 1 / 600]
    planos = {s: projetar(u3, r3, s, [0, 1, 2, 3], 400) for s in range(4)}
    assert min(planos, key=lambda s: (planos[s], s)) == 0


@pytest.mark.parametrize("variante", ["contagem", "sombra"])
def test_central_justo_deterministico_por_semente(cat, banco, variante):
    cfg = cfg2(semente=5, ameaca="intermitente", n_setores=4, catalogos=catalogos_setores())
    a = rodar_central_justo(cfg, variante, parametros_sma(cfg), cat)
    assert a == rodar_central_justo(cfg, variante, parametros_sma(cfg), cat)
    assert a["metricas"]["mensagens_total"] == 0                                # decisor único
    assert a["metricas"]["n_trocas"] > 0
    assert a["metricas"]["latencia_sinal_troca_passos"] >= a["metricas"]["passos_reconfig"]
    c1 = cfg1(semente=1)
    r1 = rodar_central_justo(c1, variante, parametros_sma(c1), cat, banco)
    assert r1 == rodar_central_justo(c1, variante, parametros_sma(c1), cat, banco)


def test_classe_igual_so_contra_os_centrais_com_as_mesmas_decisoes():
    from sma_fpga.niveis import classe

    def r(shas, corrente=72.0):
        return {"mediana_cifragens": 5000, "q25": 4000, "q75": 6000, "frac_comprometido": 1.0,
                "corrente_media": corrente, "shas": shas}

    a = r(("x1", "x2"))
    assert classe(a, r(("x1", "x2")), "central_justo") == "igual"          # mesmas trocas em todas as sementes
    assert classe(a, r(("x1", "y2")), "central_justo") == "perde"          # mesmo resultado médio, decisões outras
    assert classe(a, r(("x1", "x2")), "fixo_barato") == "perde"            # fixas: começam em outra configuração
    assert classe(a, r(("x1", "x2"), 80.0), "central_informado") == "igual"
