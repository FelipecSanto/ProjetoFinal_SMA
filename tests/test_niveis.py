"""Atacante real (nível 1), modelo-limite (nível 2), Trigger sombra, central e módulos autenticados."""
from dataclasses import replace

import numpy as np
import pytest

from sma_fpga.ambiente_limite import Acumulado, SimuladorLimite
from sma_fpga.atacante import AtacanteCPA, SombraCPA
from sma_fpga.autenticacao import CHAVE_TESTE, ModuloAssinado, assinar, bitstream_simulado, verificar
from sma_fpga.catalogo import carregar_catalogo
from sma_fpga.catalogo_gerar import corr_colunas
from sma_fpga.logica import LogicaTriggerSombra, ParametrosSMA
from sma_fpga.motor import criar_simulador, rodar_politica, rodar_sma
from sma_fpga.niveis import primeira_quebra
from sma_fpga.politicas import CentralInformado, Nunca
from sma_fpga.simulador import Config
from sma_fpga.tracos import carregar_banco_2025, estatisticas_configs


@pytest.fixture(scope="module")
def banco():
    b = carregar_banco_2025(("base", "quick", "nobram"))
    b.H
    return b


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


def cfg1(**kw):
    base = dict(n_setores=1, modulos=("base", "nobram"), ataque="cpa", passos=99, orcamento=1000, fonte_limite="q10")
    base.update(kw)
    return Config(**base)


# ------------------------------------------------------------------ atacante (CPA do Jean)
def test_atacante_um_trecho_igual_ao_cpa_do_jean(banco):
    idx = banco.validas[:1000]
    for modo in ("ingenuo", "normalizador"):
        at = AtacanteCPA(banco, modo)
        for i in range(0, 1000, 50):
            at.observar(idx[i:i + 50], "base")
        c = at.correlacoes()
        y = banco.y["base"][idx, 0]
        ref = corr_colunas(banco.H[idx][:, 1, 3, :], y)      # sbox_load, byte 3, janela 1
        assert np.allclose(c[1, 3], ref, atol=1e-9)


def test_normalizador_ignora_degrau_de_nivel_e_ingenuo_nao(banco):
    idx = banco.validas[:800]
    sem = AtacanteCPA(banco, "normalizador")
    sem.observar(idx, "base")
    com_n, com_i = AtacanteCPA(banco, "normalizador"), AtacanteCPA(banco, "ingenuo")
    y = banco.y["base"][idx].copy()
    y2 = y.copy()
    y2[400:] += 9.0                                          # degrau de 9 mA (≈ base -> nobram)
    for at in (com_n, com_i):
        at.observar(idx[:400], "t1", y2[:400])
        at.observar(idx[400:], "t2", y2[400:])
    assert com_n.n_trechos == 2
    # com o degrau, o normalizador fica perto do sem degrau; o ingênuo perde quase toda a correlação
    ref = sem.correlacoes()[1, :, :]
    certo = banco.verdade[1]
    r_ref = ref[np.arange(16), certo].mean()
    r_n = com_n.correlacoes()[1][np.arange(16), certo].mean()
    r_i = com_i.correlacoes()[1][np.arange(16), certo].mean()
    assert r_n > 0.8 * r_ref and r_i < 0.5 * r_ref


def test_sombra_progresso_cresce_com_os_tracos(banco):
    sb = SombraCPA(banco, kappa=1.0)
    progs = []
    for i in range(0, 600, 50):
        sb.observar(banco.validas[i:i + 50], ("base",), banco.y["base"][banco.validas[i:i + 50]])
        progs.append(sb.progresso().max())
    assert progs[-1] > progs[3] > 0


# ------------------------------------------------------------------ nível 1
def test_nivel1_nao_reaproveita_tracos_e_juiz_bate_com_primeira_quebra(banco, cat):
    sim = criar_simulador(cfg1(semente=3), cat, banco)
    vistos = []
    while not sim.encerrado:
        p = sim.avancar()
        vistos += list(p.amostras[0])
    assert len(vistos) == len(set(vistos))                   # cada cifragem (e traço) uma vez só
    n, _ = primeira_quebra(banco, "base", 3)
    assert sim.cifragens_comprometimento == n                # o juiz é o mesmo CPA da calibração


def test_nivel1_trocar_sempre_derruba_o_ingenuo(banco, cat):
    from sma_fpga.politicas import Periodica
    m = rodar_politica(cfg1(atacante="ingenuo", semente=0), Periodica(1), cat, banco)["metricas"]
    assert m["comprometido"] == 0 and m["n_trocas"] > 5      # o degrau de nível entre base e nobram


def test_sombra_rotula_as_cifragens_pelo_modulo_em_que_foram_feitas(banco, cat):
    """No passo em que a troca termina, estado(atual) já é o módulo novo, mas as cifragens do passo são do
    antigo. A sombra precisa pô-las no trecho do módulo antigo: com o rótulo errado, o degrau de nível fica
    dentro do trecho e a normalização se perde (defeito achado com a2b0: a correlação caía de 0,2 a 0,01)."""
    from sma_fpga.atacante import PrevisorCPA
    sim = criar_simulador(cfg1(semente=0), cat, banco)
    prev = PrevisorCPA(banco, 1.0)
    par = SombraCPA(banco, 1.0)
    while sim.t < 30:
        c = sim.config_ativa()
        perc = sim.avancar()
        prev.observar(perc.amostras, tuple(perc.modulo[s] for s in range(sim.cfg.n_setores)))
        par.observar(perc.amostras[0], c)
        if sim.t == 2:
            assert sim.trocarmodulo("nobram", 0, 2)[0]
    assert sim.config_ativa() == "nobram"
    assert prev.sombra.n_trechos == par.n_trechos == 2
    assert np.allclose(prev.sombra.rho_certo(), par.rho_certo())


def test_nivel1_central_e_os_dois_triggers_rodam(banco, cat):
    for trig in ("contagem", "sombra"):
        r = rodar_sma(cfg1(semente=1), ParametrosSMA(antecipacao=400, fonte_limite="q10"), cat, trigger=trig,
                      banco=banco)
        assert r["metricas"]["cifragens"] > 0
    m = rodar_politica(cfg1(semente=1), CentralInformado(), cat, banco)["metricas"]
    assert m["mensagens_total"] == 0 and m["n_trocas"] > 0


# ------------------------------------------------------------------ nível 2
def test_acumulado_um_trecho_devolve_o_rho_medido(banco):
    st = estatisticas_configs(banco)["nobram"]
    a = Acumulado()
    a.somar(st, 500)
    assert np.allclose(a.rho("ingenuo"), st["rho"]) and np.allclose(a.rho("normalizador"), st["rho"])


def test_juiz_estatico_reproduz_a_mediana_do_cpa_real(cat):
    """Com a configuração fixa, o juiz do nível 2 quebra perto da mediana medida no CPA real (900 na base)."""
    from sma_fpga.calibracao import ler
    medida = ler("2025")["juiz"]["por_config"]["base"]["conferencia"]["mediana_chave_inteira_cpa_real"]
    ns = []
    for s in range(30):
        sim = SimuladorLimite(Config(n_setores=1, modulos=("base", "nobram"), ataque="limite", passos=500,
                                     semente=s, fonte_limite="q10"), cat)
        while not sim.encerrado and sim.t < 500:
            sim.avancar()
        ns.append(sim.cifragens_comprometimento)
    assert abs(np.median(ns) - medida) <= 100   # dois passos de 50


def test_juiz_por_byte_soma_os_trechos_de_cada_byte():
    """O byte fraco de uma configuração, forte na outra: a mistura fica melhor que o pior byte de cada uma."""
    fraco0 = np.full((4, 16), 0.2)
    fraco0[:, 0] = 0.02
    fraco1 = np.full((4, 16), 0.2)
    fraco1[:, 1] = 0.02
    st0 = {"rho": fraco0.mean(1), "rho_ef": fraco0, "mu": np.zeros(2), "sd": np.ones(2)}
    st1 = {"rho": fraco1.mean(1), "rho_ef": fraco1, "mu": np.zeros(2), "sd": np.ones(2)}
    a = Acumulado("rho_ef")
    a.somar(st0, 500)
    a.somar(st1, 500)
    assert np.allclose(a.rho("normalizador"), 0.11)          # (0,2 + 0,02) / 2 no pior byte
    so0 = Acumulado("rho_ef")
    so0.somar(st0, 1000)
    assert np.all(a.z("normalizador") > so0.z("normalizador"))


def test_quantil_censurado_conta_as_ordens_que_nao_quebraram():
    from sma_fpga.niveis import quantil_censurado
    assert quantil_censurado([100, 200, 300, None], .5) == 250
    assert quantil_censurado([100, None, None, None], .5) is None      # a mediana fica depois do fim
    assert quantil_censurado([100.0] * 7 + [None] * 23, .1) == 100.0


def test_fixo_barato_escolhe_a_configuracao_de_menor_corrente_que_resiste(cat):
    """2026: entre as combinações do catálogo que o CPA real não quebra em pelo menos metade das ordens (a0b1 e
    a2b1), a de menor corrente é a0b1 (só a B1). 2025: nenhuma resiste; fica a de maior mediana (a base)."""
    from sma_fpga.catalogo import catalogos_setores
    from sma_fpga.politicas import FixoBarato
    cats = catalogos_setores()
    sim = SimuladorLimite(Config(n_setores=2, modulos=cats[0], catalogos=cats, ataque="limite", passos=10,
                                 fonte_limite="q10"), cat)
    assert FixoBarato().escolher(sim) == ("A0", "B1")
    sim25 = SimuladorLimite(Config(n_setores=1, modulos=("base", "nobram"), ataque="limite", passos=10,
                                   fonte_limite="q10"), cat)
    assert FixoBarato().escolher(sim25) == ("base",)


def test_limite_replicas_formam_nucleos(cat):
    cfg = Config(n_setores=4, modulos=("base", "nobram"), ataque="limite", passos=10, fonte_limite="q10")
    sim = SimuladorLimite(cfg, cat)
    assert sim.n_nucleos == 4 and sim.n_reais == 1


# ------------------------------------------------------------------ Trigger sombra
class PrevisorFixo:
    def __init__(self, seq):
        self.seq = list(seq)
        self.v = 0.0

    def observar(self, amostras, estado):
        self.v = self.seq.pop(0)

    def progresso(self, antecipacao=0):
        return np.array([[self.v] * 4])


def test_sombra_nao_repete_sinal_enquanto_a_evidencia_decai_e_repete_se_subir():
    tr = LogicaTriggerSombra(1, 1, PrevisorFixo([0.7, 0.7, 0.68, 0.66, 0.75, 0.9]), ParametrosSMA())
    s1 = tr.perceber({0: "base"}, 0.05, 50, amostras=())
    assert len(s1) == 1                                       # 0,7 passa do limiar 0,6
    assert tr.perceber({0: "nobram"}, 0.05, 50, amostras=()) == []    # trocou: referência 0,7
    assert tr.perceber({0: "nobram"}, 0.05, 50, amostras=()) == []    # 0,68: decaindo
    assert tr.perceber({0: "nobram"}, 0.05, 50, amostras=()) == []    # 0,66
    s = tr.perceber({0: "nobram"}, 0.05, 50, amostras=())             # 0,75 ≥ 0,7 + 0,05: subiu
    assert len(s) == 1 and s[0].modulo == "nobram"


# ------------------------------------------------------------------ módulos autenticados
def test_autenticacao_aceita_o_catalogo_e_recusa_modulo_forjado(cat):
    sim = criar_simulador(Config(n_setores=2, modulos=("base", "nobram"), passos=10), cat)
    bom = sim.assinados["nobram"]
    assert verificar(bom)
    forjados = [
        ModuloAssinado("nobram", bom.bitstream, None),                                   # sem etiqueta
        ModuloAssinado("nobram", bom.bitstream[:-1] + bytes([bom.bitstream[-1] ^ 1]), bom.etiqueta),  # adulterado
        assinar("nobram", bom.bitstream, chave=b"outra chave"),                           # outra chave
        ModuloAssinado("nobram", sim.assinados["base"].bitstream, sim.assinados["base"].etiqueta),    # troca de nome
    ]
    for f in forjados:
        assert sim.trocarmodulo("nobram", 0, pacote=f) == (False, "autenticacao")
        assert sim.icap_livre and sim.modulo[0] == "base"     # nada foi carregado
    assert sim.recusas["autenticacao"] == len(forjados)
    assert sim.orcamento == 40.0                               # recusa não gasta orçamento
    assert sim.trocarmodulo("nobram", 0) == (True, "ok")       # o do catálogo fechado passa


def test_tempo_de_verificacao_entra_na_troca():
    assert Config(t_reconf_ms=38.0).passos_reconfig() == 8
    assert Config(t_reconf_ms=38.0, t_verif_ms=10.0).passos_reconfig() == 10   # 480 cifragens


class PrevisorRegistra:
    """Previsor falso do Trigger sombra: guarda a antecipação que o Trigger pede."""
    def __init__(self):
        self.ant = None

    def observar(self, amostras, estado):
        pass

    def progresso(self, antecipacao=0):
        self.ant = antecipacao
        return np.zeros((1, 4))


def test_cinco_duracoes_dao_1_2_4_8_17_passos_e_a_antecipacao_acompanha(cat):
    from sma_fpga.catalogo import catalogos_setores
    from sma_fpga.logica import LogicaSetor, LogicaTrigger
    from sma_fpga.niveis import (T_RECONF_MS, T_RECONF_MS_INTERMEDIARIOS, T_RECONF_MS_PRINCIPAIS, cfg_base,
                                 duracao_troca, parametros_sma)
    base = replace(cfg_base(catalogos_setores(), "limite", 20), t_verif_ms=0.0)
    assert base.taxa_cifragens_s == 10_000 and base.cifragens_por_passo == 50
    assert [replace(base, t_reconf_ms=ms).passos_reconfig() for ms in T_RECONF_MS_PRINCIPAIS] == [1, 2, 4, 8, 17]
    assert [replace(base, t_reconf_ms=ms).passos_reconfig() for ms in T_RECONF_MS_INTERMEDIARIOS] == [5, 6, 10, 13]
    assert replace(base, t_reconf_ms=70.0).passos_reconfig() == 14       # 700,0000000000001 em ponto flutuante
    passos = [replace(base, t_reconf_ms=ms).passos_reconfig() for ms in T_RECONF_MS]
    for ms, d in zip(T_RECONF_MS, passos):
        cfg = replace(base, t_reconf_ms=ms)
        ant = 50 * d
        assert duracao_troca(cfg) == ant
        p = parametros_sma(cfg)
        assert p.antecipacao == ant
        # Trigger contagem: no 1º passo, urgência = (50 + antecipação) / 600 (limite q10 da A0 e da B0)
        tr = LogicaTrigger(2, cat, p)
        sinais = tr.perceber({0: "A0", 1: "B0"}, 0.05, 50)
        urg = (50 + ant) / 600
        assert [round(s.urgencia, 6) for s in sinais] == ([round(urg, 6)] * 2 if urg >= 0.6 else [])
        # Trigger sombra: pede ao previsor a projeção para o fim de uma troca
        prev = PrevisorRegistra()
        LogicaTriggerSombra(2, 2, prev, p).perceber({0: "A0", 1: "B0"}, 0.05, 50, amostras=())
        assert prev.ant == ant
        # Setor: a proteção útil desconta a mesma antecipação (A0 e B0 = 600: úteis só com troca < 600)
        assert (LogicaSetor(0, cat, ("A0", "A1", "A2"), p).protecao_util("A0") > 0) == (ant < 600)
        # central: projeta com a duração do simulador, a mesma
        assert SimuladorLimite(cfg, cat).d_reconfig == d


def test_politicas_fixas_nao_dependem_da_duracao(cat):
    from sma_fpga.catalogo import catalogos_setores
    from sma_fpga.niveis import FIXAS, cfg_base, politicas_nivel
    pols = dict(politicas_nivel())
    for s in range(2):
        base = replace(cfg_base(catalogos_setores(), "limite", 200), atacante="normalizador", semente=s)
        for nome in FIXAS:
            ms = [pols[nome](replace(base, t_reconf_ms=t), cat, None)["metricas"] for t in (0.96, 83.0)]
            assert [m.pop("passos_reconfig") for m in ms] == [1, 17]
            assert ms[0] == ms[1]


def test_classificar_compensa_perde_troca():
    from sma_fpga.niveis import classificar

    def r(med, q25, q75, frac, corrente):
        return {"mediana_cifragens": med, "q25": q25, "q75": q75, "frac_comprometido": frac, "corrente_media": corrente}

    sma = r(4950, 4950, 4950, 0.0, 149)
    assert classificar(sma, r(4950, 4950, 4950, 0.0, 182)) == "compensa"   # mesma proteção, menos corrente
    assert classificar(sma, r(4950, 4950, 4950, 0.23, 72)) == "troca"      # protege mais, gasta mais
    assert classificar(r(4950, 4950, 4950, 0.2, 149), r(4950, 4950, 4950, 0.0, 182)) == "troca"   # menos e menos
    assert classificar(r(4950, 4950, 4950, 0.2, 149), r(4950, 4950, 4950, 0.0, 72)) == "perde"
    # medianas 5000 × 5500 com faixas que se sobrepõem: empate de proteção (a regra decide a classe)
    a, b = r(5000, 4000, 6000, 1.0, 60), r(5500, 4500, 7000, 1.0, 72)
    assert classificar(a, b) == "compensa" and classificar(a, b, sobreposicao=False) == "troca"
    assert classificar(r(5000, 4000, 6000, 1.0, 80), b) == "perde"
    assert classificar(r(9000, 8000, 9500, 0.5, 80), r(5000, 4000, 6000, 0.2, 72)) == "misto"


def test_catalogo_por_setor_e_replicas():
    cfg = Config(n_setores=4, catalogos=(("A0", "A1"), ("B0", "B1", "B2")))
    assert cfg.modulos_do_setor(2) == ("A0", "A1") and cfg.modulos_do_setor(3) == ("B0", "B1", "B2")
    assert cfg.todos_modulos() == ("A0", "A1", "B0", "B1", "B2")
