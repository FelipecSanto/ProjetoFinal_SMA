"""Resumo dos CSV de `sma_longo_baselines.py` (custos, sensibilidade, catálogo resistente): por duração de troca e política,
mediana de cifragens até quebrar, quebras, trocas, trocas desnecessárias, latência sinal→troca, espera pela ICAP, fração
do tempo com a ICAP ocupada, decisões adiadas, mensagens e corrente.

Uso: python -m ferramentas.resumo_custos D:/sma_pf_vivado/longo/custos_a0a1b0_100k_continua_ingenuo.csv [--duracoes 50,200,400]
     python -m ferramentas.resumo_custos sens_....csv --ref custos_....csv   (junta o `sma_contagem` do --ref para comparar)
"""
from __future__ import annotations

import argparse
import csv
import sys

import numpy as np


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def _media(ls, k):
    a = np.array([_f(l.get(k)) for l in ls])
    return float(np.nanmean(a)) if np.isfinite(a).any() else float("nan")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--ref", help="outro CSV: acrescenta só as linhas da política sma_contagem dele")
    ap.add_argument("--duracoes", default="", help="durações da troca em cifragens, separadas por vírgula (vazio = todas)")
    a = ap.parse_args(argv)
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8", newline="")))
    if a.ref:
        rows += [r for r in csv.DictReader(open(a.ref, encoding="utf-8", newline="")) if r["politica"] == "sma_contagem"]
    durs = [d for d in a.duracoes.split(",") if d] or sorted({r["duracao_cifragens"] for r in rows}, key=_f)
    g: dict = {}
    for r in rows:
        g.setdefault((r["duracao_cifragens"], r["politica"]), []).append(r)
    print("troca politica | mediana | quebra | trocas | desnec | %desn | latência(passos) | espera | ICAP% | adiados | msgs | mA")
    for d in durs:
        for (dd, pol), ls in sorted(g.items()):
            if dd != d:
                continue
            v = np.array([_f(l["cifragens_ate_comprometimento"]) for l in ls])
            q = sum(int(l["comprometido"]) for l in ls)
            tr, de = _media(ls, "n_trocas"), _media(ls, "trocas_desnecessarias")
            print(f"{d:>4} {pol:20} | {np.median(v):7.0f} | {q:2d}/{len(ls)} | {tr:6.1f} | {de:6.1f} | "
                  f"{100 * de / tr if tr else float('nan'):4.0f}% | {_media(ls, 'latencia_sinal_troca_passos'):5.2f} | "
                  f"{_media(ls, 'espera_icap_passos'):5.2f} | {100 * _media(ls, 'frac_tempo_icap_ocupada'):3.0f} | "
                  f"{_media(ls, 'adiamentos_escolha_icap'):6.0f} | {_media(ls, 'mensagens_total'):5.0f} | "
                  f"{_media(ls, 'corrente_media_mA'):3.0f}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
