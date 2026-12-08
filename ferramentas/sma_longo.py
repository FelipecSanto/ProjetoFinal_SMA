"""SMA × configurações fixas com o CPA REAL no banco longo (até ~100.000 traços).

É o nível 1 (ambiente_cpa.SimuladorCPA, o atacante é o juiz) com horizonte de até 99.950 cifragens, em vez
de 4.950. O catálogo (`--catalogo`) só pode usar combinações com traços longos (a0b0, a1b0, a0b1, a1b1 e a2b1),
com os mesmos agentes, limites e parâmetros do nível 1; os resultados valem para o catálogo escolhido.

Com o catálogo padrão, {A0, A2} × {B1}, as políticas fixas são nunca (A0+B1, o "fixo barato") e mais_seguro_fixo
(A2+B1); com outro, cada combinação fixa é medida direto com o CPA. Além delas, sma_contagem e sma_sombra em
5 durações de troca (50, 100, 200, 400 e 850 cifragens). 30 ordens de traços (semente = ordem), atacante ingênuo ou
normalizador, ameaça contínua, sem reaproveitar traços.

Uso: python -m ferramentas.sma_longo --banco banco_longo --catalogo "A0,A1;B0,B1" --saida <csv> [--atacante normalizador]
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from itertools import product                     # noqa: E402

from sma_fpga import niveis                       # noqa: E402
from sma_fpga.catalogo import carregar_catalogo   # noqa: E402
from sma_fpga.tracos import BancoTracos, nome_config   # noqa: E402

CATALOGO_PADRAO = "A0,A2;B1"                      # setor A = {A0, A2}, setor B = {B1}: o "fixo barato" e o "mais seguro fixo"
T_RECONF_MS = (0.96, 10.0, 20.0, 38.0, 83.0)      # 50, 100, 200, 400 e 850 cifragens
FIXAS = ("nunca", "mais_seguro_fixo")
TROCAM = ("sma_contagem", "sma_sombra")
_G: dict = {}


def _catalogo(texto: str) -> tuple:
    """'A0,A1;B0' -> (('A0', 'A1'), ('B0',))."""
    return tuple(tuple(m.strip() for m in setor.split(",")) for setor in texto.split(";"))


def _configs(cats: tuple) -> list[str]:
    return [nome_config(c) for c in product(*cats)]


def _iniciar(pasta: str, configs: list[str]) -> None:
    banco = BancoTracos(Path(pasta), configs)
    banco.H
    _G["banco"], _G["cat"] = banco, carregar_catalogo()


def _corrente_fixa(config: str) -> float:
    """Corrente média (mA) da combinação fixa: média das janelas 1 e 11 (a mesma base da tabelinha)."""
    with open(RAIZ / "dados" / "combinacoes_2026_2.csv", newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if l["config"] == config:
                return (float(l["media_j1_mA"]) + float(l["media_j11_mA"])) / 2
    return float("nan")


def _fixa(arg: tuple) -> list[dict]:
    """Uma combinação fixa, medida direto com o CPA (mesmas ordens e mesmo atacante do SMA): cifragens até quebrar."""
    rotulo, config, atacante, sementes = arg
    banco = _G["banco"]
    fim = (len(banco.validas) // niveis.B) * niveis.B
    corr = _corrente_fixa(config)
    out = []
    for s in range(sementes):
        n, hip = niveis.primeira_quebra(banco, config, s, atacante)
        m = {"cifragens_ate_comprometimento": n if n is not None else fim, "comprometido": int(n is not None),
             "censurado": int(n is None), "hipotese_comprometimento": hip, "cifragens": fim, "n_trocas": 0,
             "corrente_media_mA": corr}
        out.append({**rotulo, "politica": "fixo_" + config, "semente": s, **{k: m.get(k, "") for k in niveis.COLUNAS}})
    return out


def _grupo(arg: tuple) -> list[dict]:
    rotulo, cfg0, pnome, sementes = arg
    fn = dict(niveis.politicas_nivel())[pnome]
    linhas = []
    for s in range(sementes):
        r = fn(replace(cfg0, semente=s), _G["cat"], _G["banco"])
        m = dict(r["metricas"], decisoes_sha=niveis.sha_decisoes(r["decisoes"]))
        linhas.append({**rotulo, "politica": pnome, "semente": s, **{k: m.get(k, "") for k in niveis.COLUNAS}})
    return linhas


def resumo(linhas: list[dict]) -> str:
    grupos: dict = {}
    for l in linhas:
        grupos.setdefault((l["politica"], l["duracao_cifragens"]), []).append(l)
    out = [f"{'política':18s} {'troca':>7s} {'quebrou':>8s} {'cifragens até quebrar':>40s} {'corrente':>9s} {'trocas':>7s}"]
    ordem = sorted(grupos, key=lambda k: (not (k[0] in FIXAS or k[0].startswith("fixo_")), k[0], str(k[1]).zfill(5)))
    for k in ordem:
        ls = grupos[k]
        n = len(ls)
        q = sorted(int(l["cifragens_ate_comprometimento"]) for l in ls if int(l["comprometido"]))
        fim = max(int(l["cifragens"]) for l in ls)
        quebrou = f"{len(q)}/{n}"
        if q:
            quant = f"mín {q[0]}, mediana {int(np.median(q))}, máx {q[-1]}" if len(q) == n else \
                f"as {len(q)} que quebraram: mín {q[0]}, mediana {int(np.median(q))}, máx {q[-1]}"
        else:
            quant = f"> {fim}"
        corr = np.mean([float(l["corrente_media_mA"]) for l in ls])
        tr = np.mean([float(l["n_trocas"]) for l in ls])
        out.append(f"{k[0]:18s} {str(k[1]):>7s} {quebrou:>8s} {quant:>40s} {corr:8.0f}mA {tr:7.1f}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--banco", required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--trabalhadores", type=int, default=4)
    ap.add_argument("--atacante", choices=("ingenuo", "normalizador"), default="ingenuo")
    ap.add_argument("--catalogo", default=CATALOGO_PADRAO,
                    help="módulos de cada setor, setores separados por ';' (padrão 'A0,A2;B1'). Com outro catálogo, as "
                         "combinações fixas são medidas uma a uma com o CPA, em vez das políticas nunca/mais_seguro_fixo")
    a = ap.parse_args(argv)
    CATALOGOS = _catalogo(a.catalogo)
    CONFIGS = _configs(CATALOGOS)
    padrao = a.catalogo == CATALOGO_PADRAO

    n_traços = sum(1 for _ in open(Path(a.banco) / CONFIGS[0] / "pts.hex") if _.strip())
    passos = n_traços // 50 + 1
    base = niveis.cfg_base(CATALOGOS, "cpa", passos)
    c0 = replace(base, atacante=a.atacante, ameaca="continua", t_verif_ms=0.0)
    pols = {p[0] for p in niveis.politicas_nivel()}
    assert set(FIXAS + TROCAM) <= pols
    tarefas = []
    rot = {"nivel": 1, "ameaca": "continua", "atacante": a.atacante}
    fixas_cpa = [] if padrao else [({**rot, "duracao_cifragens": "independe", "t_reconf_ms": ""}, c, a.atacante, a.sementes)
                                   for c in CONFIGS]
    for p in (FIXAS if padrao else ()):
        tarefas.append(({**rot, "duracao_cifragens": "independe", "t_reconf_ms": ""}, c0, p, a.sementes))
    for ms in T_RECONF_MS:
        c = replace(c0, t_reconf_ms=ms)
        for p in TROCAM:
            tarefas.append(({**rot, "duracao_cifragens": niveis.duracao_troca(c), "t_reconf_ms": ms}, c, p, a.sementes))
    print(f"{len(tarefas)} grupos × {a.sementes} ordens; catálogo {CATALOGOS}; atacante {a.atacante}; "
          f"{passos} passos máx.", flush=True)
    t0 = time.time()
    linhas: list[dict] = []
    with ProcessPoolExecutor(a.trabalhadores, initializer=_iniciar, initargs=(a.banco, CONFIGS)) as ex:
        for ls in ex.map(_fixa, fixas_cpa):
            linhas += ls
            print(f"  fixa {ls[0]['politica']} pronta [{time.time() - t0:.0f} s]", flush=True)
        for i, ls in enumerate(ex.map(_grupo, tarefas), 1):
            linhas += ls
            print(f"  grupo {i}/{len(tarefas)} pronto ({ls[0]['politica']}, troca {ls[0]['duracao_cifragens']}) "
                  f"[{time.time() - t0:.0f} s]", flush=True)
    with open(a.saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print("\n" + resumo(linhas))
    print(f"\ngravado em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
