"""Lógica de cada agente (Setor, Trigger, Escolha), sem MASPY."""
import pytest

from sma_fpga.catalogo import Aproveitamento, carregar_catalogo
from sma_fpga.logica import LogicaEscolha, LogicaSetor, LogicaTrigger, MelhorTroca, ParametrosSMA, Sinal

MODS = ("base", "quick", "nobram")


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


@pytest.fixture
def params():
    return ParametrosSMA()


# ------------------------------------------------------------------ Setor
def test_setor_propoe_so_quando_o_modulo_muda(cat, params):
    s = LogicaSetor(0, cat, MODS, params)
    p = s.perceber_modulo("base")
    assert isinstance(p, MelhorTroca) and p.ativo == "base"
    assert s.perceber_modulo("base") is None
    assert s.perceber_modulo("quick") is not None


def test_setor_utilidade_formula(cat, params):
    s = LogicaSetor(0, cat, MODS, params)
    s.perceber_modulo("base")
    # quick: limite 3200 (maior), nunca usado, diferente da base -> ganho 1
    assert s.ganho_seguranca("quick") == pytest.approx(1.0)
    assert s.ganho_seguranca("nobram") == pytest.approx(0.5)
    u = params.w1 * 1.0 - params.w2 * 1.0 - params.w3 * cat["quick"].custo_oper_rel
    assert s.utilidade("quick") == pytest.approx(u)


def test_setor_desconta_a_antecipacao_e_nao_propoe_modulo_que_chega_vencido(cat):
    """Com antecipação a (cifragens que a troca leva), um módulo protege só limite − a depois de entrar; com
    limite ≤ a, o Trigger pede outra troca no mesmo passo (urgência = a ÷ limite ≥ 1). Caso real: A1, q10 = 300,
    troca de 400 cifragens."""
    from sma_fpga.catalogo import catalogos_setores
    A = catalogos_setores()[0]
    assert A == ("A0", "A1", "A2")
    p = ParametrosSMA(fonte_limite="q10", antecipacao=400, reserva_diversidade=False)   # regra sem a reserva
    s = LogicaSetor(0, cat, A, p)
    s.perceber_modulo("A2")
    lim = {m: cat[m].limite_q10 for m in A}
    assert lim["A1"] <= 400 < lim["A0"] < lim["A2"]
    assert s.protecao_util("A1") == 0.0 and s.ganho_seguranca("A1") == 0.0
    assert s.protecao_util("A0") == pytest.approx((lim["A0"] - 400) / (lim["A2"] - 400))
    for ativo in ("A0", "A2", "A0", "A2"):          # nunca propõe A1, qualquer que seja o ativo
        prop = s.perceber_modulo(ativo)
        assert prop is not None and prop.novo != "A1"
    # sem antecipação (PI §6 original), a fórmula é a antiga: limite / maior limite
    s0 = LogicaSetor(0, cat, A, ParametrosSMA(fonte_limite="q10"))
    s0.perceber_modulo("A2")
    assert s0.protecao_util("A1") == pytest.approx(lim["A1"] / lim["A2"])


def test_setor_sem_candidato_util_nao_propoe_sem_a_reserva(cat):
    p = ParametrosSMA(fonte_limite="q10", antecipacao=400, reserva_diversidade=False)
    s = LogicaSetor(0, cat, ("A2", "A1"), p)
    assert s.perceber_modulo("A2") is None          # a única alternativa (A1) chega vencida


def test_setor_reserva_de_diversidade_propoe_o_modulo_vencido_so_se_nao_ha_outro(cat):
    """A reserva de diversidade é a regra do SMA: se nenhum módulo protege além da troca o Setor ainda propõe um
    diverso (o atacante ingênuo perde com a mistura de configurações); se há candidato útil, nada muda."""
    from dataclasses import replace
    from sma_fpga.catalogo import catalogos_setores
    p1 = ParametrosSMA(fonte_limite="q10", antecipacao=400)
    assert p1.reserva_diversidade is True                        # o padrão é a regra com a reserva
    p0 = replace(p1, reserva_diversidade=False)
    s0 = LogicaSetor(0, cat, ("A2", "A1"), p0)
    s1 = LogicaSetor(0, cat, ("A2", "A1"), p1)
    assert s0.perceber_modulo("A2") is None and s1.perceber_modulo("A2").novo == "A1"
    # com candidato útil (A0 chega com proteção) as duas regras dão a mesma proposta
    A = catalogos_setores()[0]
    a0 = LogicaSetor(0, cat, A, p0)
    a1 = LogicaSetor(0, cat, A, p1)
    for ativo in ("A2", "A0", "A2", "A0"):
        assert a0.perceber_modulo(ativo) == a1.perceber_modulo(ativo)


def test_setor_prefere_quick_partindo_da_base(cat, params):
    s = LogicaSetor(0, cat, MODS, params)
    assert s.perceber_modulo("base").novo == "quick"


def test_setor_penaliza_modulo_usado_ha_pouco(cat, params):
    s = LogicaSetor(0, cat, MODS, params)
    s.perceber_modulo("base")
    s.perceber_modulo("quick")
    assert s.frescor("base") == pytest.approx(0.5)      # acabou de sair: 1 − 0,5¹
    assert s.frescor("nobram") == 1.0
    s.perceber_modulo("nobram")
    assert s.frescor("base") == pytest.approx(0.75)     # 1 − 0,5²


def test_setor_diversidade_zero_entre_identicos(cat, params):
    s = LogicaSetor(0, cat, ("base", "explore", "quick"), params, aproveitamento=Aproveitamento("premissa"))
    s.perceber_modulo("base")
    assert s.ganho_seguranca("explore") == 0.0


# ------------------------------------------------------------------ Trigger
def test_trigger_conta_cifragens_e_zera_na_troca(cat, params):
    tr = LogicaTrigger(2, cat, params)
    for _ in range(10):
        tr.perceber({0: "base", 1: "base"}, 0.05, 50)
    assert tr.exposicao == [500, 500]
    tr.perceber({0: "quick", 1: "base"}, 0.05, 50)
    assert tr.exposicao == [0, 550]
    assert tr.historico[-1] == (0, "base", 550)


def test_trigger_sinaliza_por_nivel_de_urgencia(cat, params):
    tr = LogicaTrigger(1, cat, params)
    enviados = []
    for _ in range(32):
        enviados += tr.perceber({0: "base"}, 0.05, 50)
    # níveis 0,6 / 0,8 / 0,95 do limite 1600 -> 1 sinal por nível
    assert [round(s.urgencia, 5) for s in enviados] == [0.625, 0.8125, 0.96875]
    assert all(s.modulo == "base" for s in enviados)


def test_trigger_limiar_parametro(cat):
    tr = LogicaTrigger(1, cat, ParametrosSMA(limiar=0.3))
    primeiros = []
    for _ in range(10):
        primeiros += tr.perceber({0: "base"}, 0.05, 50)
    assert primeiros and primeiros[0].urgencia == pytest.approx(500 / 1600)


# ------------------------------------------------------------------ Escolha
def prop(setor, ativo="base", novo="quick", u=0.4, custo=1.0):
    return MelhorTroca(setor, ativo, novo, u, custo)


def test_escolha_atende_maior_urgencia(cat):
    e = LogicaEscolha(3, orcamento=5)
    for s in range(3):
        e.receber_proposta(prop(s), t=1)
    e.receber_sinal(Sinal(0, 0.62, "base"), 10)
    e.receber_sinal(Sinal(2, 0.81, "base"), 10)
    d = e.decidir(10, True, {0: "base", 1: "base", 2: "base"})
    assert (d.setor, d.novo, d.t_sinal) == (2, "quick", 10)
    assert e.orcamento == 4 and 2 not in e.pendentes


def test_escolha_adia_com_icap_ocupada(cat):
    e = LogicaEscolha(1, orcamento=5)
    e.receber_proposta(prop(0), 1)
    e.receber_sinal(Sinal(0, 0.7, "base"), 2)
    assert e.decidir(2, False, {0: "base"}) is None
    assert e.adiamentos == 1 and 0 in e.pendentes


def test_escolha_descarta_acima_do_orcamento(cat):
    e = LogicaEscolha(1, orcamento=0.5)
    e.receber_proposta(prop(0, custo=1.0), 1)
    e.receber_sinal(Sinal(0, 0.7, "base"), 2)
    assert e.decidir(2, True, {0: "base"}) is None
    assert e.descartes == 1 and not e.pendentes and e.orcamento == 0.5


def test_escolha_descarta_sinal_de_modulo_ja_trocado(cat):
    e = LogicaEscolha(1, orcamento=5)
    e.receber_proposta(prop(0, ativo="quick", novo="base"), 30)
    e.receber_sinal(Sinal(0, 0.97, "base"), 25)        # chegou enquanto a troca estava na ICAP
    assert e.decidir(31, True, {0: "quick"}) is None
    assert e.obsoletos == 1 and not e.pendentes


def test_escolha_espera_proposta_valida(cat):
    e = LogicaEscolha(1, orcamento=5)
    e.receber_proposta(prop(0, ativo="base"), 1)
    e.receber_sinal(Sinal(0, 0.7, "nobram"), 5)
    assert e.decidir(5, True, {0: "nobram"}) is None    # proposta ainda é da base
    assert 0 in e.pendentes


def test_escolha_estorno(cat):
    e = LogicaEscolha(1, orcamento=2)
    e.receber_proposta(prop(0), 1)
    e.receber_sinal(Sinal(0, 0.7, "base"), 2)
    d = e.decidir(2, True, {0: "base"})
    e.estornar(d)
    assert e.orcamento == 2 and 0 in e.pendentes


def test_parametros_niveis_incluem_limiar():
    assert ParametrosSMA(limiar=0.5).niveis == (0.5, 0.6, 0.8, 0.95)
    assert ParametrosSMA(limiar=0.9).niveis == (0.9, 0.95)
