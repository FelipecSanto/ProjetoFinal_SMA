"""Catálogo: coerente com os relatórios do Jean e com os dados do Vivado 2025.2."""
import json

import pytest

from sma_fpga import catalogo_gerar as cg
from sma_fpga.catalogo import Aproveitamento, carregar_catalogo, carregar_correlacoes


@pytest.fixture(scope="module")
def cat():
    return carregar_catalogo()


def test_limites_iguais_aos_relatorios(cat):
    # RELATORIO_FINAL.md §5 / RESUMO_PARA_COLEGAS.md §4.2: ≈1.600 (base), ≈3.200 (quick), ≈1.600 (nobram)
    assert cat["base"].limite_tracos == 1600
    assert cat["quick"].limite_tracos == 3200
    assert cat["nobram"].limite_tracos == 1600
    assert cat["explore"].limite_tracos == cat["base"].limite_tracos


def test_area_igual_aos_relatorios(cat):
    # RELATORIO_FINAL.md §4: LUTs 748 / 753 / 1251 e FFs 278 / 278 / 422
    assert (cat["base"].luts, cat["quick"].luts, cat["nobram"].luts) == (748, 753, 1251)
    assert (cat["base"].ffs, cat["nobram"].ffs) == (278, 422)
    # custo de operação = corrente média relativa (janelas 1 e 11), não a área (no DFX a região
    # reconfigurável tem o tamanho do maior módulo, qualquer que seja o ativo)
    assert cat["base"].custo_oper_rel == pytest.approx(1.0)
    assert cat["nobram"].custo_oper_rel == pytest.approx(cat["nobram"].corrente_media_mA / cat["base"].corrente_media_mA,
                                                         abs=1e-3)


def test_explore_so_controle(cat):
    assert cat["explore"].controle and not cat["base"].controle


def test_reconfiguracao_e_projecao(cat):
    m = cat["base"]
    assert m.bitstream_bytes == 383_476
    assert (m.t_reconf_ms_min, m.t_reconf_ms_central, m.t_reconf_ms_max) == (0.96, 38.0, 83.0)


def test_catalogo_csv_bate_com_resultados_publicados():
    """Cada rho e TTD90 do catalogo.csv é igual ao results_overnight.json do Jean."""
    import csv
    pub = json.load(open(cg.DADOS / "results_overnight_jean.json", encoding="utf-8"))["resultados"]
    for r in csv.DictReader(open(cg.SAIDA, encoding="utf-8")):
        for h in cg.HIPOTESES:
            assert float(r[f"rho_{h}"]) == pytest.approx(pub[r["modulo"]][h]["rho_medio"], abs=1e-4)
            ttd = r[f"ttd90_{h}"]
            assert (int(ttd) if ttd else None) == pub[r["modulo"]][h]["TTD90"]


def test_rho_recalculado_dos_power_csv():
    """Recalcula rho dos power.csv (sem bootstrap) e confere com o publicado."""
    res = cg.analisar(grade=[])
    pub = json.load(open(cg.DADOS / "results_overnight_jean.json", encoding="utf-8"))
    divergencias = [d for d in cg.conferir(res, pub) if "rho" in d]
    assert divergencias == []


def test_correlacoes_e_aproveitamento():
    corr = carregar_correlacoes()
    assert corr[("base", "explore")] == pytest.approx(1.0, abs=1e-3)
    assert corr[("base", "quick")] == corr[("quick", "base")]
    premissa = Aproveitamento("premissa", corr)
    assert premissa.fator("base", "quick") == 0.0          # premissa: trocar invalida
    assert premissa.fator("base", "explore") == 1.0        # traços idênticos: nada muda
    assert premissa.fator("quick", "quick") == 1.0
    sens = Aproveitamento("correlacao", corr)
    assert sens.fator("base", "quick") == pytest.approx(corr[("base", "quick")] ** 2)
    assert Aproveitamento("nenhum", corr).fator("base", "nobram") == 1.0
    with pytest.raises(ValueError):
        Aproveitamento("outro", corr)
