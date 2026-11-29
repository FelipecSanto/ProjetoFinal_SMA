"""Simulador: invariantes do ambiente (ICAP, orçamento, contadores, ameaça)."""
import pytest

from sma_fpga.catalogo import carregar_catalogo
from sma_fpga.motor import criar_simulador
from sma_fpga.simulador import Config


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


# Catálogo antigo (circuito inteiro, 2025.2), só para testar a mecânica do modelo de contagem. A quick
# está FORA do catálogo dos setores (Config.modulos padrão = base, nobram), mas continua medida.
ANTIGO = ("base", "quick", "nobram")


def sim_(cat, **kw):
    kw.setdefault("modulos", ANTIGO)
    return criar_simulador(Config(**kw), cat)


def test_duracao_da_troca_em_passos():
    # 38 ms × 10.000 cifragens/s = 380 cifragens -> 8 passos de 50
    assert Config().passos_reconfig() == 8
    assert Config(t_reconf_ms=0.96).passos_reconfig() == 1
    assert Config(t_reconf_ms=83.0, taxa_cifragens_s=1000).passos_reconfig() == 2


def test_uma_troca_por_vez_na_icap(cat):
    s = sim_(cat, n_setores=2)
    s.avancar()
    assert s.trocarmodulo("quick", 0) == (True, "ok")
    assert s.trocarmodulo("quick", 1) == (False, "icap_ocupada")
    for _ in range(s.d_reconfig):
        s.avancar()
    assert s.icap_livre and s.modulo[0] == "quick"
    assert s.trocarmodulo("quick", 1) == (True, "ok")


def test_orcamento_nunca_negativo(cat):
    s = sim_(cat, n_setores=1, orcamento=2, t_reconf_ms=0.96)
    alvo = ["quick", "base", "quick"]
    resultados = []
    for novo in alvo:
        s.avancar()
        resultados.append(s.trocarmodulo(novo, 0)[1])
        s.avancar()
    assert resultados == ["ok", "ok", "sem_orcamento"]
    assert s.orcamento == 0


def test_contador_zera_na_troca(cat):
    s = sim_(cat, n_setores=2, t_reconf_ms=0.96)   # troca de 1 passo
    for _ in range(5):
        s.avancar()
    assert s.cifragens_desde_troca == [250, 250] and s.tracos_adv == [250, 250]
    s.trocarmodulo("nobram", 0)
    s.avancar()                                    # conclui a troca no fim do passo
    assert s.modulo[0] == "nobram"
    assert s.cifragens_desde_troca[0] == 0 and s.tracos_adv[0] == 0
    assert s.cifragens_desde_troca[1] == 300 and s.tracos_adv[1] == 300


def test_setor_roda_modulo_antigo_durante_a_troca(cat):
    s = sim_(cat, n_setores=1)                     # 8 passos
    s.avancar()
    s.trocarmodulo("quick", 0)
    for _ in range(s.d_reconfig - 1):
        s.avancar()
        assert s.modulo[0] == "base"
    s.avancar()
    assert s.modulo[0] == "quick"


def test_aproveitamento_entre_modulos_identicos(cat):
    s = sim_(cat, n_setores=1, t_reconf_ms=0.96, modulos=("base", "explore", "quick", "nobram"))
    s.avancar(); s.avancar()
    s.trocarmodulo("explore", 0)
    s.avancar()
    assert s.tracos_adv[0] == 150                  # base -> explore não invalida nada
    assert s.cifragens_desde_troca[0] == 0         # mas a premissa (pior caso) zera


def test_ameaca_intermitente_so_acumula_quando_ativa(cat):
    s = sim_(cat, n_setores=1, ameaca="intermitente", passos=500, semente=3)
    ativo_antes = []
    for _ in range(500):
        antes = s.tracos_adv[0]
        s.avancar()
        ativo_antes.append((s.ameaca_ativa, s.tracos_adv[0] - antes))
    assert all((d == 50) == a for a, d in ativo_antes)
    assert 0 < s.passos_ameaca < 500


def test_violacao_registrada(cat):
    s = sim_(cat, n_setores=1)
    for _ in range(32):                            # 32 × 50 = 1600 = limite da base
        s.avancar()
    assert s.violacoes == 1 and s.t_comprometimento == 32


def test_troca_desnecessaria(cat):
    s = sim_(cat, n_setores=1, ameaca="intermitente", p_ataque_inicia=0.0)   # adversário nunca ataca
    for _ in range(25):
        s.avancar()
    s.trocarmodulo("quick", 0)
    assert s.trocas[-1].desnecessaria is None and s.trocas[-1].exposicao_inicio == 1250
    for _ in range(s.d_reconfig):
        s.avancar()
    assert s.trocas[-1].desnecessaria and s.trocas[-1].razao_real_fim == 0.0


def test_troca_necessaria_avaliada_na_conclusao(cat):
    s = sim_(cat, n_setores=1)                    # ameaça contínua; troca de 8 passos
    for _ in range(12):                           # 600 cifragens (0,375 do limite) na decisão
        s.avancar()
    s.trocarmodulo("quick", 0)
    for _ in range(s.d_reconfig):
        s.avancar()
    tr = s.trocas[-1]
    assert tr.razao_real_inicio == 0.375 and tr.razao_real_fim == 0.625 and tr.desnecessaria is False


def test_violacao_em_regime(cat):
    s = sim_(cat, n_setores=1)
    assert s.aquecimento == 128                   # 2 × 3200 / 50
    for _ in range(200):
        s.avancar()
    assert s.violacoes == 1 and s.violacoes_regime == 0
    assert s.metricas()["comprometido_regime"] == 1   # continua acima do limite depois do aquecimento


def test_mesma_semente_mesmo_resultado(cat):
    def rodar():
        s = sim_(cat, n_setores=2, ameaca="intermitente", semente=11)
        return [s.avancar().potencia_W for _ in range(50)], s.passos_ameaca
    assert rodar() == rodar()


def test_modulo_fora_do_catalogo(cat):
    s = sim_(cat)
    with pytest.raises(ValueError):
        s.trocarmodulo("aggressive", 0)
    with pytest.raises(ValueError):
        criar_simulador(Config(modulos=("base", "aggressive")), cat)
