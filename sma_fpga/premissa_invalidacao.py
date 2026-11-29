"""Teste da premissa de invalidação com os traços do Vivado (P2, análise defensiva do nosso AES).

Premissa da proposta: trocar o módulo de um setor invalida os traços que o adversário
já coletou contra aquele setor. Aqui medimos, com o MESMO ataque CPA do Jean (mesmas
hipóteses, mesma correlação, sem técnica nova), o que acontece quando o conjunto de
traços mistura cifragens de antes da troca (módulo A) e de depois (módulo B).

Para cada par A -> B, hipótese do atacante e total N de traços, comparamos:
  - só A, N traços                     (nenhuma troca)
  - mistura: f·N de A + (1−f)·N de B   (o que o adversário realmente tem após a troca)
  - só B, (1−f)·N traços               (o que a premissa diz que sobra de útil)
Se a mistura recupera a chave tanto quanto "só A", a troca não invalidou os traços.
Se fica perto de "só B", a premissa se sustenta.

Variante "centralizado por trecho": o atacante subtrai a média de cada trecho (A e B)
antes da correlação, o que supõe que ele sabe quando a troca aconteceu. É pré-processamento
padrão, não um ataque novo; aparece separado no resultado.

Todas as variantes usam os mesmos textos claros (pts.hex idênticos) e a mesma chave de teste.
Tudo é simulação (potência estimada pelo Vivado 2025.2).

Uso:  python -m sma_fpga.premissa_invalidacao [--repeticoes 20]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

from . import catalogo_gerar as cg

SAIDA = cg.RAIZ / "resultados" / "premissa_invalidacao"
PARES = [("base", "quick"), ("base", "nobram"), ("quick", "nobram"), ("nobram", "base")]
TOTAIS = [800, 1600, 3200]
FRACOES_A = [1.0, 0.75, 0.5, 0.25]


def preparar(n: int = 5000):
    pts = np.array([cg.hex_to_bytes(l.strip()) for l in open(cg.DADOS / "base" / "pts.hex") if l.strip()])
    ct = cg.encrypt_states(pts, cg.KEY)[:, 10]
    hip = cg.hipoteses(pts, ct)
    tracos = {}
    for v in cg.VARIANTES:
        for janela in (1, 11):
            y, ok = cg.carregar_potencia(cg.DADOS / v / "power.csv", janela, n)
            tracos[(v, janela)] = (y, ok)
    return hip, tracos


def taxa(hs, verdade, y, idx_sets) -> tuple[float, float]:
    cheia, byts = 0, 0
    for idx in idx_sets:
        g = np.array([cg.corr_colunas(hs[p][idx], y[idx]).argmax() for p in range(16)])
        cheia += int((g == verdade).all())
        byts += int((g == verdade).sum())
    return cheia / len(idx_sets), byts / len(idx_sets)


def executar(repeticoes: int = 20, semente: int = 2026) -> list[dict]:
    hip, tracos = preparar()
    rng = np.random.default_rng(semente)
    linhas = []
    for a, b in PARES:
        # o atacante usa a melhor hipótese de A (antes da troca) ou a de B (depois)
        ha = next(r for r in cg.HIPOTESES if r == _melhor(a))
        hb = next(r for r in cg.HIPOTESES if r == _melhor(b))
        for hname in dict.fromkeys([ha, hb]):
            janela, verdade, fn = hip[hname]
            hs = [fn(p) for p in range(16)]
            ya, oka = tracos[(a, janela)]
            yb, okb = tracos[(b, janela)]
            validos = np.where(oka & okb)[0]
            for n in TOTAIS:
                for f in FRACOES_A:
                    na = int(round(f * n))
                    nb = n - na
                    mist, mist_c, so_b, so_a = [], [], [], []
                    for _ in range(repeticoes):
                        perm = rng.permutation(validos)
                        ia, ib = perm[:na], perm[na:na + nb]
                        mist.append((ia, ib))
                        so_a.append(perm[:n])
                        so_b.append(ib)
                    r_a = taxa(hs, verdade, np.where(oka, ya, 0.0), so_a)
                    r_b = taxa(hs, verdade, np.where(okb, yb, 0.0), so_b) if nb > 0 else (0.0, 0.0)
                    r_m = _taxa_mistura(hs, verdade, ya, yb, mist, centralizar=False)
                    r_c = _taxa_mistura(hs, verdade, ya, yb, mist, centralizar=True)
                    linhas.append({
                        "de": a, "para": b, "hipotese": hname, "janela": janela, "n_total": n,
                        "n_antes": na, "n_depois": nb,
                        "sucesso_so_antes_N": r_a[0], "bytes_so_antes_N": r_a[1],
                        "sucesso_mistura": r_m[0], "bytes_mistura": r_m[1],
                        "sucesso_mistura_centralizada": r_c[0], "bytes_mistura_centralizada": r_c[1],
                        "sucesso_so_depois": r_b[0], "bytes_so_depois": r_b[1],
                    })
            print(f"  {a}->{b} hipótese {hname}: ok", flush=True)
    return linhas


def _melhor(v: str) -> str:
    import json
    pub = json.load(open(cg.DADOS / "results_overnight_jean.json", encoding="utf-8"))["resultados"][v]
    validas = [(pub[h]["TTD90"], h) for h in cg.HIPOTESES if pub[h]["TTD90"] is not None]
    return min(validas)[1]


def _taxa_mistura(hs, verdade, ya, yb, conjuntos, centralizar: bool) -> tuple[float, float]:
    cheia, byts = 0, 0
    for ia, ib in conjuntos:
        sa, sb = ya[ia], yb[ib]
        if centralizar:
            sa = sa - sa.mean() if len(sa) else sa
            sb = sb - sb.mean() if len(sb) else sb
        y = np.concatenate([sa, sb])
        idx = np.concatenate([ia, ib])
        g = np.array([cg.corr_colunas(hs[p][idx], y).argmax() for p in range(16)])
        cheia += int((g == verdade).all())
        byts += int((g == verdade).sum())
    return cheia / len(conjuntos), byts / len(conjuntos)


def resumo_md(linhas: list[dict], caminho: Path) -> None:
    L = ["# Teste da premissa de invalidação (simulação, Vivado 2025.2)", "",
         "Taxa de sucesso da chave inteira (bytes certos médios de 16) com o CPA do Jean. 'antes' = traços sob o",
         "módulo antigo; 'depois' = sob o novo. A premissa prevê que a mistura renda o mesmo que 'só depois'.", "",
         "| de → para | hipótese | N | antes/depois | só antes (N) | mistura | mistura centralizada | só depois |",
         "|---|---|---|---|---|---|---|---|"]
    for r in linhas:
        if r["n_antes"] == r["n_total"]:
            continue
        L.append(f"| {r['de']} → {r['para']} | {r['hipotese']} | {r['n_total']} | {r['n_antes']}/{r['n_depois']} | "
                 f"{r['sucesso_so_antes_N']:.2f} ({r['bytes_so_antes_N']:.1f}) | {r['sucesso_mistura']:.2f} ({r['bytes_mistura']:.1f}) | "
                 f"{r['sucesso_mistura_centralizada']:.2f} ({r['bytes_mistura_centralizada']:.1f}) | "
                 f"{r['sucesso_so_depois']:.2f} ({r['bytes_so_depois']:.1f}) |")
    caminho.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Teste da premissa de invalidação")
    ap.add_argument("--repeticoes", type=int, default=20)
    args = ap.parse_args(argv)
    linhas = executar(args.repeticoes)
    SAIDA.mkdir(parents=True, exist_ok=True)
    with open(SAIDA / "premissa.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    resumo_md(linhas, SAIDA / "premissa.md")
    print(f"resultado -> {SAIDA / 'premissa.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
