"""CPA real (o do Jean, via AtacanteCPA) sobre o banco longo de traços (ferramentas/juntar_pedacos.py).

Para cada combinação e cada uma das S ordens aleatórias das cifragens (mesma construção do nível 1:
default_rng([semente, 7919]).permutation, passos de 50), registra:
  - as cifragens até a chave inteira (16 bytes certos) em cada uma das 4 hipóteses (vazio = não quebrou até o fim);
  - quantos bytes estão certos, por hipótese, em alguns pontos de controle (mostra o avanço de quem não quebra).
Grava um CSV por (combinação, ordem) e imprime o resumo. Nada do ambiente do SMA é usado: é o CPA sozinho.

Uso: python -m ferramentas.cpa_longo --banco D:/sma_pf_vivado/longo --saida D:/sma_pf_vivado/longo/cpa_longo.csv a2b1 a0b1
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from sma_fpga.atacante import AtacanteCPA          # noqa: E402
from sma_fpga.catalogo_gerar import HIPOTESES, n_de_rho   # noqa: E402
from sma_fpga.niveis import B, quantil_censurado   # noqa: E402
from sma_fpga.tracos import BancoTracos, estatisticas_configs   # noqa: E402

PONTOS = (1000, 2000, 5000, 10000, 20000, 30000, 39950, 60000, 80000, 99950)   # pontos além do banco não são gravados


def uma_ordem(banco: BancoTracos, config: str, semente: int, pontos=PONTOS, modo: str = "ingenuo") -> dict:
    ordem = np.random.default_rng([semente, 7919]).permutation(banco.validas)
    at = AtacanteCPA(banco, modo)      # ingênuo = o CPA do Jean; com uma configuração só, igual ao normalizador
    quebra: list[int | None] = [None] * 4
    certos: dict[int, list[int]] = {}
    for i in range(0, len(ordem) - B + 1, B):
        at.observar(ordem[i:i + B], config)
        for h in at.hipoteses_que_quebram():
            j = HIPOTESES.index(h)
            if quebra[j] is None:
                quebra[j] = at.N
        if at.N in pontos:
            certos[at.N] = [int(x) for x in at.bytes_certos()]
    return {"quebra": quebra, "certos": certos, "N_final": at.N}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--banco", required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--modo", choices=AtacanteCPA.MODOS, default="ingenuo")
    ap.add_argument("combos", nargs="+")
    a = ap.parse_args(argv)

    banco = BancoTracos(Path(a.banco), a.combos)
    banco.H
    print(f"banco: {banco.n} traços; combinações {a.combos}; {a.sementes} ordens; atacante {a.modo}")
    stats = estatisticas_configs(banco)
    linhas = []
    for c in a.combos:
        t0 = time.time()
        res = [uma_ordem(banco, c, s, modo=a.modo) for s in range(a.sementes)]
        for s, r in enumerate(res):
            prim = min([n for n in r["quebra"] if n is not None], default=None)
            linha = {"config": c, "ordem": s, "primeira_quebra": prim if prim is not None else "",
                     "N_final": r["N_final"]}
            for j, h in enumerate(HIPOTESES):
                linha[f"quebra_{h}"] = r["quebra"][j] if r["quebra"][j] is not None else ""
            for p, v in r["certos"].items():
                for j, h in enumerate(HIPOTESES):
                    linha[f"bytes_{h}_{p}"] = v[j]
            linhas.append(linha)
        prim = [min([n for n in r["quebra"] if n is not None], default=None) for r in res]
        validos = sorted(n for n in prim if n is not None)
        print(f"\n== {c} ({time.time() - t0:.0f} s)")
        print(f"  chave inteira (qualquer hipótese): quebrou em {len(validos)}/{a.sementes} ordens até {res[0]['N_final']} traços")
        if validos:
            print(f"  cifragens até quebrar entre as que quebraram: mín {validos[0]}, mediana {int(np.median(validos))}, máx {validos[-1]}")
        q10, q50 = quantil_censurado(prim, .1), quantil_censurado(prim, .5)
        print(f"  q10 = {q10 if q10 is not None else f'> {res[0]['N_final']}'}; mediana = {q50 if q50 is not None else f'> {res[0]['N_final']}'}")
        for j, h in enumerate(HIPOTESES):
            ns = [r["quebra"][j] for r in res]
            ok = sorted(n for n in ns if n is not None)
            print(f"  {h:10s} quebrou {len(ok):2d}/{a.sementes}" + (f"; mediana {int(np.median(ok))}" if ok else "")
                  + f"; rho médio {stats[c]['rho'][j]:.4f}; n_de_rho {n_de_rho(stats[c]['rho'][j]):,.0f}".replace(",", "."))
    campos = list(dict.fromkeys(k for l in linhas for k in l))
    with open(a.saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    print(f"\ngravado em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
