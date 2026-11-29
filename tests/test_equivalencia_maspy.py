"""O SMA em MASPY e o motor em Python puro tomam as mesmas decisões nas mesmas sementes.

Cada execução MASPY roda num processo separado (o Admin do MASPY é um singleton). A configuração do
lado puro é montada pela mesma função da demonstração (demo.montar), com os mesmos argumentos.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from sma_fpga import demo
from sma_fpga.motor import rodar_sma

RAIZ = Path(__file__).resolve().parent.parent

CASOS = [
    # modelo antigo de contagem (premissa), circuito inteiro
    ["--nivel", "0", "--setores", "2", "--passos", "80", "--semente", "1", "--orcamento", "40"],
    ["--nivel", "0", "--setores", "4", "--passos", "150", "--semente", "3", "--ameaca", "intermitente",
     "--orcamento", "12"],
    ["--nivel", "0", "--setores", "3", "--passos", "120", "--semente", "7", "--orcamento", "100"],
    # nível 1: CPA real no ambiente (traços do 2025.2, sempre presentes no repositório)
    ["--nivel", "1", "--dados", "2025", "--trigger", "sombra", "--atacante", "ingenuo", "--semente", "2"],
    ["--nivel", "1", "--dados", "2025", "--trigger", "contagem", "--atacante", "normalizador", "--semente", "4"],
    # nível 2: modelo-limite, réplicas e ameaça intermitente
    ["--nivel", "2", "--dados", "2025", "--trigger", "sombra", "--setores", "2", "--passos", "300",
     "--ameaca", "intermitente", "--semente", "5"],
]


def rodar_maspy(tmp_path, args):
    saida = tmp_path / "maspy.json"
    cmd = [sys.executable, "-m", "sma_fpga.demo", "--silencioso", "--json", str(saida)] + args
    proc = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", timeout=600)
    assert proc.returncode == 0, proc.stderr[-2000:]
    return json.loads(saida.read_text(encoding="utf-8"))


def rodar_puro(args):
    import argparse
    ns = argparse.Namespace(nivel=0, dados="auto", trigger="sombra", atacante="normalizador", setores=0, passos=0,
                            semente=1, ameaca="continua", orcamento=40.0, limiar=0.6, aproveitamento="premissa")
    it = iter(args)
    for k in it:
        v = next(it)
        campo = k[2:]
        atual = getattr(ns, campo)
        setattr(ns, campo, type(atual)(v) if not isinstance(atual, str) else v)
    if ns.nivel == 0:
        ns.trigger = "contagem"
    cfg, params, banco = demo.montar(ns)
    return rodar_sma(cfg, params, trigger=ns.trigger, banco=banco)


@pytest.mark.parametrize("args", CASOS, ids=lambda a: "-".join(a[1::2]))
def test_mesmas_decisoes(tmp_path, args):
    maspy = rodar_maspy(tmp_path, args)
    puro = rodar_puro(args)
    assert [tuple(d) for d in maspy["decisoes"]] == [tuple(d) for d in puro["decisoes"]]
    assert maspy["mensagens"] == puro["mensagens"]
    for k, v in puro["metricas"].items():
        assert maspy["metricas"][k] == v, k
    assert len(maspy["decisoes"]) > 0
