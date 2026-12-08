"""SMA × cada combinação fixa, em catálogos em que TODAS as combinações quebram sozinhas (pedido do Jean).

Pergunta: se cada combinação do catálogo, fixa, é quebrada pelo CPA, quanto o SMA que troca entre elas adia ou evita a
quebra? É o nível 1 (CPA real do atacante ingênuo, ameaça contínua, ≈ 4.950 cifragens) com o banco de 4.999 traços das
9 combinações medidas no Vivado 2026.2 (dados/vivado_2026_2). As combinações fixas são medidas com o mesmo CPA e as mesmas
30 ordens de traços que o SMA usa (semente = ordem); o SMA usa os mesmos agentes, limites e parâmetros do nível 1.

Catálogos (A × B): só módulos cujas combinações quebram fixas no conjunto de 4.999 traços (dados/combinacoes_2026_2.csv:
A0+B0, A1+B0, A2+B0, A0+B2, A1+B2: 30/30; A1+B1: 28/30; A0+B1: 7/30; A2+B1 e A2+B2: 0/30).

Uso: python -m ferramentas.sma_catalogos_fracos [--saida resultados/niveis/2026/catalogos_fracos_n1.csv] [--sementes 30]
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from sma_fpga import niveis                                      # noqa: E402
from sma_fpga.catalogo import carregar_catalogo                  # noqa: E402
from sma_fpga.tracos import carregar_banco_2026, nome_config     # noqa: E402

# (rótulo, (módulos do setor A, módulos do setor B), nota)
CATALOGOS = (
    ("{A0,A1} × {B0}", (("A0", "A1"), ("B0",)), ""),
    ("{A0,A1,A2} × {B0}", (("A0", "A1", "A2"), ("B0",)), ""),
    ("{A0,A1} × {B0,B1}", (("A0", "A1"), ("B0", "B1")), "A0+B1 e A1+B1 quebram só em parte das ordens"),
    ("{A0,A1} × {B0,B2}", (("A0", "A1"), ("B0", "B2")), "B2 fora do critério de diversidade"),
)
T_RECONF_MS = niveis.T_RECONF_MS_PRINCIPAIS          # 50, 100, 200, 400 e 850 cifragens
TROCAM = ("sma_contagem", "sma_sombra")
_G: dict = {}


def _iniciar() -> None:
    _G["banco"], _G["cat"] = carregar_banco_2026(), carregar_catalogo()


def _corrente_fixa(config: str) -> float:
    """Corrente média (mA) da combinação fixa: média das janelas 1 e 11 (a mesma base da tabelinha: 55, 72, 182 mA)."""
    with open(RAIZ / "dados" / "combinacoes_2026_2.csv", newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if l["config"] == config:
                return (float(l["media_j1_mA"]) + float(l["media_j11_mA"])) / 2
    raise KeyError(config)


def _fixa(arg: tuple) -> list[dict]:
    rotulo, config, sementes, atacante = arg
    banco = _G["banco"]
    fim = (len(banco.validas) // niveis.B) * niveis.B
    corr = _corrente_fixa(config)
    out = []
    for s in range(sementes):
        n, hip = niveis.primeira_quebra(banco, config, s, atacante)
        out.append({"catalogo": rotulo, "politica": "fixo", "config": config, "duracao_cifragens": "", "semente": s,
                    "cifragens_ate_comprometimento": n if n is not None else fim, "comprometido": int(n is not None),
                    "hipotese": hip, "corrente_media_mA": corr, "n_trocas": 0})
    return out


def _sma(arg: tuple) -> list[dict]:
    rotulo, cats, pnome, ms, sementes, atacante = arg
    fn = dict(niveis.politicas_nivel())[pnome]
    base = niveis.cfg_base(cats, "cpa", niveis.PASSOS_CURTO)
    cfg0 = replace(base, atacante=atacante, ameaca="continua", t_verif_ms=0.0, t_reconf_ms=ms)
    out = []
    for s in range(sementes):
        r = fn(replace(cfg0, semente=s), _G["cat"], _G["banco"])
        m = r["metricas"]
        out.append({"catalogo": rotulo, "politica": pnome, "config": "", "duracao_cifragens": niveis.duracao_troca(cfg0),
                    "semente": s, "cifragens_ate_comprometimento": m["cifragens_ate_comprometimento"],
                    "comprometido": int(m["comprometido"]), "hipotese": m.get("hipotese_comprometimento", ""),
                    "corrente_media_mA": m["corrente_media_mA"], "n_trocas": m["n_trocas"]})
    return out


def _resumo_grupo(ls: list[dict], fim: int) -> tuple[str, str, float, float]:
    """('x/30', 'mediana ou > fim', corrente, trocas)."""
    n = len(ls)
    ns = [int(l["cifragens_ate_comprometimento"]) if int(l["comprometido"]) else None for l in ls]
    k = sum(x is not None for x in ns)
    med = niveis.quantil_censurado(ns, .5)
    return (f"{k}/{n}", f"{int(med)}" if med is not None else f"> {fim}",
            float(np.mean([float(l["corrente_media_mA"]) for l in ls])), float(np.mean([float(l["n_trocas"]) for l in ls])))


def resumo(linhas: list[dict], fim: int) -> str:
    out = []
    for rotulo, cats, nota in CATALOGOS:
        out += ["", f"== catálogo {rotulo}" + (f"   ({nota})" if nota else "")]
        out.append(f"  {'política':26s} {'troca':>6s} {'quebrou':>8s} {'mediana':>9s} {'corrente':>9s} {'trocas':>7s}")
        meds = []
        for a, b in product(*cats):
            c = nome_config((a, b))
            ls = [l for l in linhas if l["catalogo"] == rotulo and l["config"] == c]
            q, m, corr, _ = _resumo_grupo(ls, fim)
            meds.append(m)
            out.append(f"  {'fixo ' + a + '+' + b:26s} {'-':>6s} {q:>8s} {m:>9s} {corr:7.0f}mA {'-':>7s}")
        for p in TROCAM:
            for ms in T_RECONF_MS:
                ls = [l for l in linhas if l["catalogo"] == rotulo and l["politica"] == p and
                      l["t_reconf_ms"] == ms]
                q, m, corr, tr = _resumo_grupo(ls, fim)
                out.append(f"  {p:26s} {ls[0]['duracao_cifragens']:>6} {q:>8s} {m:>9s} {corr:7.0f}mA {tr:7.1f}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(RAIZ / "resultados" / "niveis" / "2026" / "catalogos_fracos_n1.csv"))
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--trabalhadores", type=int, default=6)
    ap.add_argument("--atacante", choices=("ingenuo", "normalizador"), default="ingenuo")
    a = ap.parse_args(argv)

    tarefas_fixas, tarefas_sma = [], []
    for rotulo, cats, _ in CATALOGOS:
        for x, y in product(*cats):
            tarefas_fixas.append((rotulo, nome_config((x, y)), a.sementes, a.atacante))
        for p in TROCAM:
            for ms in T_RECONF_MS:
                tarefas_sma.append((rotulo, cats, p, ms, a.sementes, a.atacante))
    t0 = time.time()
    linhas: list[dict] = []
    with ProcessPoolExecutor(a.trabalhadores, initializer=_iniciar) as ex:
        for ls in ex.map(_fixa, tarefas_fixas):
            linhas += ls
        print(f"fixas prontas ({len(tarefas_fixas)} grupos) [{time.time() - t0:.0f} s]", flush=True)
        for t, ls in zip(tarefas_sma, ex.map(_sma, tarefas_sma)):
            for l in ls:
                l["t_reconf_ms"] = t[3]
            linhas += ls
        print(f"SMA pronto ({len(tarefas_sma)} grupos) [{time.time() - t0:.0f} s]", flush=True)
    for l in linhas:
        l.setdefault("t_reconf_ms", "")
    campos = list(linhas[0])
    Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
    with open(a.saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    fim = (len(carregar_banco_2026().validas) // niveis.B) * niveis.B
    print(resumo(linhas, fim))
    print(f"\ngravado em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
