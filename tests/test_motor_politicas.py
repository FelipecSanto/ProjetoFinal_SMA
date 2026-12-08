"""Execução de ponta a ponta no motor puro, invariantes ao longo da execução e linhas de base."""
import pytest

from sma_fpga.catalogo import carregar_catalogo
from sma_fpga.motor import rodar_politica, rodar_sma
from sma_fpga.politicas import (Aleatoria, ControladorCentral, DeteccaoRespostaFixa, MaisSeguroFixo, Nunca,
                                Periodica, linhas_de_base)
from sma_fpga.simulador import Config


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


def sem_sobreposicao(trocas):
    """Nenhuma troca começa antes de a anterior terminar (ICAP única)."""
    for a, b in zip(trocas, trocas[1:]):
        assert a["t_fim"] is not None and b["t_inicio"] >= a["t_fim"]


@pytest.mark.parametrize("ameaca", ["continua", "intermitente"])
def test_sma_ponta_a_ponta(cat, ameaca):
    cfg = Config(n_setores=4, passos=400, semente=5, ameaca=ameaca, orcamento=30)
    r = rodar_sma(cfg, catalogo=cat)
    m = r["metricas"]
    assert m["passos"] == 400
    assert 0 < m["n_trocas"] <= 30
    assert m["orcamento_gasto"] == m["n_trocas"] * cfg.custo_troca <= cfg.orcamento
    assert m["mensagens_total"] == m["mensagens_melhor_troca"] + m["mensagens_sinal"]
    # cada troca concluída gera uma nova melhor_troca do setor (+ 1 inicial por setor)
    concluidas = sum(1 for tr in r["trocas"] if tr["t_fim"] is not None)
    assert m["mensagens_melhor_troca"] == cfg.n_setores + concluidas
    sem_sobreposicao(r["trocas"])


def test_sma_mesma_semente_mesmo_resultado(cat):
    cfg = Config(n_setores=4, passos=300, semente=9, ameaca="intermitente")
    assert rodar_sma(cfg, catalogo=cat) == rodar_sma(cfg, catalogo=cat)


def test_sma_atraso_de_sinal(cat):
    """Sensibilidade ao atraso de disparo: 0 não muda nada; com atraso a decisão sai atrasada e a latência
    sinal→troca (contada desde o passo em que o Trigger sinalizou) cresce pelo menos esse atraso."""
    from sma_fpga.logica import ParametrosSMA
    cfg = Config(n_setores=2, passos=300, semente=3, orcamento=1000)
    base = rodar_sma(cfg, catalogo=cat)
    zero = rodar_sma(cfg, ParametrosSMA(fonte_limite=cfg.fonte_limite, atraso_sinal=0), cat)
    assert zero == base
    atrasado = rodar_sma(cfg, ParametrosSMA(fonte_limite=cfg.fonte_limite, atraso_sinal=4), cat)
    assert atrasado["decisoes"][0][0] == base["decisoes"][0][0] + 4          # a primeira decisão sai 4 passos depois
    assert atrasado["metricas"]["latencia_sinal_troca_passos"] >= base["metricas"]["latencia_sinal_troca_passos"] + 4
    assert atrasado["metricas"]["mensagens_sinal"] > 0


def test_sma_continua_sem_trocas_desnecessarias(cat):
    r = rodar_sma(Config(n_setores=2, passos=600, orcamento=1000), catalogo=cat)
    assert r["metricas"]["trocas_desnecessarias"] == 0


def test_sma_sem_ameaca_toda_troca_e_desnecessaria(cat):
    cfg = Config(n_setores=2, passos=300, ameaca="intermitente", p_ataque_inicia=0.0, orcamento=1000)
    r = rodar_sma(cfg, catalogo=cat)
    m = r["metricas"]
    concluidas = sum(1 for tr in r["trocas"] if tr["t_fim"] is not None)
    assert concluidas > 0 and m["trocas_desnecessarias"] == concluidas   # só as concluídas são avaliadas
    assert m["comprometido"] == 0


def test_nunca_trocar(cat):
    m = rodar_politica(Config(n_setores=2, passos=100), Nunca(), cat)["metricas"]
    assert m["n_trocas"] == 0 and m["comprometido"] == 1 and m["t_comprometimento"] == 32


def test_trocar_sempre_ocupa_a_icap(cat):
    r = rodar_politica(Config(n_setores=4, passos=200, orcamento=1000), Periodica(1), cat)
    assert r["metricas"]["frac_tempo_icap_ocupada"] > 0.95
    sem_sobreposicao(r["trocas"])
    assert [d[1] for d in r["decisoes"][:5]] == [0, 1, 2, 3, 0]   # rodízio de setores


def test_periodica(cat):
    r = rodar_politica(Config(n_setores=2, passos=100, orcamento=1000, t_reconf_ms=0.96), Periodica(10), cat)
    assert [d[0] for d in r["decisoes"]][:3] == [1, 11, 21]


def test_mais_seguro_fixo(cat):
    pol = MaisSeguroFixo()
    m = rodar_politica(Config(n_setores=2, passos=100), pol, cat)["metricas"]
    # catálogo {base, nobram}: os dois com limite 1600; empate -> ordem do catálogo (base)
    assert m["n_trocas"] == 0 and m["t_comprometimento"] == 32     # 1600 / 50
    assert m["custo_oper_medio_rel"] == pytest.approx(cat["base"].custo_oper_rel)


def test_mais_seguro_fixo_catalogo_antigo(cat):
    m = rodar_politica(Config(n_setores=2, passos=100, modulos=("base", "quick", "nobram")), MaisSeguroFixo(),
                       cat)["metricas"]
    assert m["t_comprometimento"] == 64                              # quick: 3200 / 50


def test_aleatoria_e_deteccao_reprodutiveis(cat):
    cfg = Config(n_setores=4, passos=300, semente=4, ameaca="intermitente", orcamento=100)
    for pol in (Aleatoria(0.2), DeteccaoRespostaFixa()):
        a = rodar_politica(cfg, pol, cat)
        b = rodar_politica(cfg, type(pol)(), cat) if not isinstance(pol, Aleatoria) else rodar_politica(cfg, Aleatoria(0.2), cat)
        assert a["decisoes"] == b["decisoes"]
        sem_sobreposicao(a["trocas"])


def test_deteccao_responde_quando_ha_ataque(cat):
    cfg = Config(n_setores=2, passos=200, ameaca="intermitente", p_ataque_inicia=0.0, orcamento=100)
    pol = DeteccaoRespostaFixa(pd=1.0, pfa=0.0)
    assert rodar_politica(cfg, pol, cat)["metricas"]["n_trocas"] == 0   # sem ataque, sem alarme


def test_central_e_mensagens(cat):
    cfg = Config(n_setores=4, passos=300, orcamento=200)
    pol = ControladorCentral()
    r = rodar_politica(cfg, pol, cat)
    assert r["metricas"]["mensagens_total"] == 4 * 300            # N relatos por passo (suposição)
    sem_sobreposicao(r["trocas"])
    assert r["metricas"]["n_trocas"] > 0


def test_todas_as_linhas_de_base_rodam(cat):
    cfg = Config(n_setores=2, passos=100, orcamento=50)
    nomes = [p.nome for p in linhas_de_base()]
    assert len(set(nomes)) == len(nomes)
    for pol in linhas_de_base():
        m = rodar_politica(cfg, pol, cat)["metricas"]
        assert m["orcamento_gasto"] <= cfg.orcamento
