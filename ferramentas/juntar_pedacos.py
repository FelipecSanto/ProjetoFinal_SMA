"""Junta os pedaços da rodada longa do Vivado (hw/vivado/run_longo.sh) num banco de traços por combinação.

Cada pedaço k é uma pasta sim_<combo>_<N>[_o<k*(N-1)>] com power.csv (N-1 traços; a coluna enc começa em 0)
e pts.hex (N textos). O pedaço k começa no texto k*(N-1), então os traços são contíguos: o traço global i
é o da cifragem do texto i. A saída tem o mesmo layout de dados/vivado_2026_2/<combo>/ (power.csv e pts.hex),
e o BancoTracos lê sem mudança.

Usa só os pedaços consecutivos a partir do 0 (para na primeira lacuna). Confere:
  - power.csv completo (2 linhas por traço, sem NA) e pts.hex com N linhas;
  - a última linha de pts.hex de um pedaço é a primeira do seguinte;
  - se existir, os textos e a corrente dos primeiros traços batem com dados/vivado_2026_2/<combo>/ (a rodada de 5.000).

Uso: python -m ferramentas.juntar_pedacos --origem D:/sma_pf_vivado --destino D:/sma_pf_vivado/longo [a2b1 a0b1]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_5000 = RAIZ / "dados" / "vivado_2026_2"


def _pedacos(origem: Path, combo: str, n: int) -> list[tuple[int, Path]]:
    achados = []
    k = 0
    while True:
        ini = k * (n - 1)
        pasta = origem / (f"sim_{combo}_{n}" + (f"_o{ini}" if ini else ""))
        pw, pts = pasta / "power.csv", pasta / "pts.hex"
        if not (pw.exists() and pts.exists()):
            break
        linhas = pw.read_text(encoding="utf-8").splitlines()
        textos = [l for l in pts.read_text().splitlines() if l.strip()]
        if len(linhas) != 2 * (n - 1) + 1 or len(textos) != n or any("NA" in l for l in linhas[1:]):
            break
        achados.append((ini, pasta))
        k += 1
    return achados


def juntar(origem: Path, destino: Path, combo: str, n: int = 20000) -> int:
    pedacos = _pedacos(origem, combo, n)
    if not pedacos:
        raise SystemExit(f"{combo}: nenhum pedaço completo em {origem}")
    saida = destino / combo
    saida.mkdir(parents=True, exist_ok=True)
    textos: list[str] = []
    with open(saida / "power.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["enc", "win", "vccint_dyn_A", "vccint_total_A", "vccbram_dyn_A"])
        for ini, pasta in pedacos:
            t = [l.strip() for l in (pasta / "pts.hex").read_text().splitlines() if l.strip()]
            if ini and t[0] != ultimo:
                raise SystemExit(f"{combo}: o pedaço em {ini} não começa no último texto do anterior")
            ultimo = t[-1]
            textos += t[:-1]
            for r in csv.DictReader(open(pasta / "power.csv", newline="", encoding="utf-8")):
                w.writerow([int(r["enc"]) + ini, r["win"], r["vccint_dyn_A"], r["vccint_total_A"], r["vccbram_dyn_A"]])
    (saida / "pts.hex").write_text("\n".join(textos) + "\n")
    ntr = len(textos)
    # confere com a rodada de 5.000 (os 4.999 primeiros traços e textos devem ser iguais)
    ref = PASTA_5000 / combo
    if (ref / "power.csv").exists():
        t5 = [l.strip() for l in (ref / "pts.hex").read_text().splitlines() if l.strip()]
        assert t5[:ntr] == textos[:len(t5)], f"{combo}: textos diferentes da rodada de 5.000"
        a = {(int(r["enc"]), r["win"]): r["vccint_dyn_A"] for r in csv.DictReader(open(ref / "power.csv", newline=""))}
        b = {(int(r["enc"]), r["win"]): r["vccint_dyn_A"] for r in csv.DictReader(open(saida / "power.csv", newline=""))}
        comuns = [k for k in a if k in b]
        difs = [k for k in comuns if a[k] != b[k]]
        print(f"  {combo}: {len(comuns)} medidas em comum com a rodada de 5.000; {len(difs)} diferentes")
    print(f"{combo}: {len(pedacos)} pedaços -> {ntr} traços em {saida}")
    return ntr


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--origem", default="D:/sma_pf_vivado")
    ap.add_argument("--destino", required=True)
    ap.add_argument("--n", type=int, default=20000, help="textos por pedaço (N do run_longo.sh)")
    ap.add_argument("combos", nargs="*", default=["a2b1", "a0b1"])
    a = ap.parse_args(argv)
    for c in a.combos:
        juntar(Path(a.origem), Path(a.destino), c, a.n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
