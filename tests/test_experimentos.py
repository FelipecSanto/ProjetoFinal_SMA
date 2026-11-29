"""Executor de experimentos e teste da premissa: reprodutibilidade e formato das saídas."""
import csv

import numpy as np
import pytest

from sma_fpga import experimentos as ex
from sma_fpga import premissa_invalidacao as pi


def test_cenarios_cobrem_os_blocos():
    cens = ex.cenarios(["qp1", "limiar", "premissa", "reconfig", "qp3"])
    blocos = {c["bloco"] for c in cens}
    assert blocos == {"qp1", "limiar", "premissa", "reconfig", "qp3"}
    qp1 = [c for c in cens if c["bloco"] == "qp1"]
    assert len(qp1) == 6 and all("sma" in c["politicas"] and "central" in c["politicas"] for c in qp1)
    assert sorted({c["cfg"].n_setores for c in cens if c["bloco"] == "qp3"}) == [2, 4, 8]


def test_mesma_semente_mesmo_resultado(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "BASE", ex.Config(n_setores=2, passos=150))
    a = ex.executar(["qp1"], sementes=2, saida=tmp_path / "a", progresso=False)
    b = ex.executar(["qp1"], sementes=2, saida=tmp_path / "b", progresso=False)
    assert a == b
    assert (tmp_path / "a" / "execucoes.csv").read_text(encoding="utf-8") == \
           (tmp_path / "b" / "execucoes.csv").read_text(encoding="utf-8")


def test_resumo_e_graficos(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "BASE", ex.Config(n_setores=2, passos=150))
    linhas = ex.executar(["qp1", "qp3"], sementes=2, saida=tmp_path, progresso=False)
    resumo = ex.resumir(linhas, tmp_path)
    grupos = {(r["bloco"], r["cenario"], r["politica"]) for r in resumo}
    assert len(grupos) == len(resumo)
    assert all(r["sementes"] == 2 for r in resumo)
    figs = ex.graficos(resumo, tmp_path)
    assert {p.name for p in figs} == {"qp1_seguranca_custo.png", "qp1_trocas_desnecessarias.png", "qp3_central_x_sma.png"}
    assert "## Bloco qp1" in (tmp_path / "resumo.md").read_text(encoding="utf-8")
    with open(tmp_path / "execucoes.csv", encoding="utf-8") as f:
        linhas_csv = list(csv.DictReader(f))
    assert len(linhas_csv) == len(linhas) and {"semente", "hash_config", "politica"} <= set(linhas_csv[0])


def test_media_ic():
    m, ic, n = ex.media_ic([1, 1, 1])
    assert (m, ic, n) == (1.0, 0.0, 3)
    m, ic, n = ex.media_ic(list(range(30)) + [""])
    assert n == 30 and m == pytest.approx(14.5) and ic == pytest.approx(1.96 * np.std(range(30), ddof=1) / np.sqrt(30))


def test_premissa_mistura_sem_trecho_B_igual_a_so_A():
    """Com f = 1 (nenhum traço depois da troca), a mistura é o próprio conjunto 'só antes'."""
    hip, tracos = pi.preparar()
    janela, verdade, fn = hip["sbox_load"]
    hs = [fn(p) for p in range(16)]
    ya, oka = tracos[("base", janela)]
    rng = np.random.default_rng(0)
    idx = rng.permutation(np.where(oka)[0])[:1600]
    vazio = np.array([], dtype=int)
    so_a = pi.taxa(hs, verdade, np.where(oka, ya, 0.0), [idx])
    mist = pi._taxa_mistura(hs, verdade, ya, ya, [(idx, vazio)], centralizar=False)
    assert so_a == mist


def test_premissa_melhor_hipotese():
    assert pi._melhor("base") == "sbox_load" and pi._melhor("nobram") == "reg_last"
