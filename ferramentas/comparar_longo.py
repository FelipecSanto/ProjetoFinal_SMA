"""Compara o SMA com as configurações fixas, "trocar sempre" e detecção nos CSVs das rodadas longas.

Lê `sma_<catálogo>_100k_<atacante>.csv` (de sma_longo.py) e `baselines_<catálogo>_100k_<atacante>.csv` (de
sma_longo_baselines.py) e mostra, por atacante: a mediana de cifragens até a chave de cada política em cada duração de
troca; a razão entre o SMA (Trigger contagem) e a melhor configuração fixa; e, ordem a ordem, em quantas das 30 o SMA
dura mais ou menos que cada alternativa, com o p do teste do sinal. Com `--banco`, também roda o SMA e conta as trocas
de cada setor (leva alguns minutos e ≈ 4 GB de RAM).

Uso: python -m ferramentas.comparar_longo [--catalogo a0a1b0b1] [--banco banco_longo]
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from dataclasses import replace
from math import comb
from pathlib import Path
from statistics import mean, median

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

COL = "cifragens_ate_comprometimento"
CATALOGOS = {"a0a1b0b1": "A0,A1;B0,B1", "a0a1b0": "A0,A1;B0"}
DURACOES = ("50", "100", "200", "400", "850")


def _ler(caminho: Path) -> dict:
    """(política, duração) -> {semente: linha}."""
    out: dict = {}
    with open(caminho, newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            out.setdefault((l["politica"], l["duracao_cifragens"]), {})[int(l["semente"])] = l
    return out


def _mediana(grupo: dict) -> float:
    return median(float(l[COL]) for l in grupo.values())


def teste_do_sinal(a: dict, b: dict) -> tuple[int, int, float]:
    """Pareado por semente: (ordens em que a dura mais, em que dura menos, p bicaudal; empates fora)."""
    pares = [(float(a[s][COL]), float(b[s][COL])) for s in a if s in b]
    mais, menos = sum(x > y for x, y in pares), sum(x < y for x, y in pares)
    n = mais + menos
    p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(mais, menos) + 1)) / 2 ** n)
    return mais, menos, p


def _linha(nome: str, duracao: str, grupo: dict) -> str:
    quebrou = sum(int(l["comprometido"]) for l in grupo.values())
    corrente = mean(float(l["corrente_media_mA"]) for l in grupo.values())
    trocas = mean(float(l["n_trocas"]) for l in grupo.values())
    return (f"{nome:14s} {duracao:>6s} {quebrou:>4d}/{len(grupo):<4d} {_mediana(grupo):>9.0f} "
            f"{corrente:>6.0f} mA {trocas:>7.1f}")


def comparar(pasta: Path, tag: str, atacante: str) -> None:
    dados = _ler(pasta / f"sma_{tag}_100k_{atacante}.csv")
    base = pasta / f"baselines_{tag}_100k_{atacante}.csv"
    if base.exists():
        dados.update(_ler(base))
    fixas = sorted(k for k in dados if k[0].startswith("fixo_"))
    politicas = [p for p in ("sempre", "deteccao", "sma_contagem", "sma_sombra") if any(k[0] == p for k in dados)]
    print(f"\n===== atacante {atacante}")
    print(f"{'política':14s} {'troca':>6s} {'quebrou':>9s} {'mediana':>9s} {'corrente':>9s} {'trocas':>7s}")
    for k in fixas:
        print(_linha(k[0], "-", dados[k]))
    for p in politicas:
        for d in DURACOES:
            if (p, d) in dados:
                print(_linha(p, d, dados[(p, d)]))
    melhor = max(fixas, key=lambda k: _mediana(dados[k]))
    print(f"\nSMA (contagem) contra cada alternativa; melhor fixa: {melhor[0]} (mediana {_mediana(dados[melhor]):.0f})")
    print("mais/menos = ordens em que o SMA dura mais/menos; p do teste do sinal")
    for d in DURACOES:
        sma = dados.get(("sma_contagem", d))
        if not sma:
            continue
        partes = [f"troca {d:>3s}: {_mediana(sma) / _mediana(dados[melhor]):.1f}× a melhor fixa"]
        for nome, chave in [(k[0], k) for k in fixas] + [(p, (p, d)) for p in ("sempre", "deteccao")]:
            if chave in dados:
                mais, menos, p = teste_do_sinal(sma, dados[chave])
                partes.append(f"{nome} {mais}/{menos} (p {p:.2g})")
        print("  " + "; ".join(partes))


def trocas_por_setor(banco_pasta: str, catalogo: str, t_reconf_ms: float, sementes: int) -> None:
    from ferramentas import sma_longo
    from sma_fpga import niveis

    cats = sma_longo._catalogo(catalogo)
    sma_longo._iniciar(banco_pasta, sma_longo._configs(cats))
    banco, cat = sma_longo._G["banco"], sma_longo._G["cat"]
    fn = dict(niveis.politicas_nivel())["sma_contagem"]
    for atacante in ("ingenuo", "normalizador"):
        base = replace(niveis.cfg_base(cats, "cpa", banco.n // 50 + 1), atacante=atacante, ameaca="continua",
                       t_verif_ms=0.0, t_reconf_ms=t_reconf_ms)
        contagem: Counter = Counter()
        for s in range(sementes):
            contagem.update((d[1], d[2]) for d in fn(replace(base, semente=s), cat, banco)["decisoes"])
        por_setor = ", ".join(
            f"setor {'AB'[i]}: {sum(n for (j, _), n in contagem.items() if j == i) / sementes:.1f} ("
            + ", ".join(f"para {m} {n / sementes:.1f}" for (j, m), n in sorted(contagem.items()) if j == i) + ")"
            for i in sorted({j for j, _ in contagem}))
        print(f"  {atacante}, troca de {niveis.duracao_troca(base)}: trocas por ordem; {por_setor}", flush=True)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pasta", default=str(RAIZ / "resultados" / "niveis" / "2026"), help="onde estão os CSV")
    ap.add_argument("--catalogo", choices=sorted(CATALOGOS), default="a0a1b0b1")
    ap.add_argument("--banco", help="banco longo (montar_banco_longo.py); com ele, conta as trocas por setor")
    ap.add_argument("--t-reconf-ms", type=float, default=20.0, help="duração da troca na contagem (20 ms = 200 cifragens)")
    ap.add_argument("--sementes", type=int, default=30)
    a = ap.parse_args(argv)
    for atacante in ("ingenuo", "normalizador"):
        comparar(Path(a.pasta), a.catalogo, atacante)
    if a.banco:
        print("\nTrocas por setor do SMA (contagem):")
        trocas_por_setor(a.banco, CATALOGOS[a.catalogo], a.t_reconf_ms, a.sementes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
