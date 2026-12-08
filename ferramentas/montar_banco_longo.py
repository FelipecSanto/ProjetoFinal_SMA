"""Descomprime os traços longos do repositório num banco que as ferramentas das rodadas longas leem.

`dados/vivado_2026_2_longo/` guarda, comprimidos, os 99.995 traços de a0b0, a1b0, a0b1 e a1b1 (Vivado 2026.2,
hw/vivado/run_longo.sh) e `pts_100000.hex`, os textos claros que entraram no Vivado, os mesmos nas quatro (o traço i
é o do texto i). A saída tem o layout de dados/vivado_2026_2/<combo>/ (power.csv e pts.hex). Confere os textos e a
corrente dos primeiros 4.999 traços com os de dados/vivado_2026_2/.

Uso: python -m ferramentas.montar_banco_longo [--destino banco_longo] [a0b0 a1b0 a0b1 a1b1]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEM = RAIZ / "dados" / "vivado_2026_2_longo"
CURTO = RAIZ / "dados" / "vivado_2026_2"


def _medidas(linhas: list[str]) -> dict:
    return {(r["enc"], r["win"]): r["vccint_dyn_A"] for r in csv.DictReader(linhas)}


def montar(destino: Path, combo: str) -> None:
    potencia = gzip.decompress((ORIGEM / combo / "power.csv.gz").read_bytes())
    longo = _medidas(potencia.decode().splitlines())
    n_tracos = max(int(enc) for enc, _ in longo) + 1
    textos = gzip.decompress((ORIGEM / "pts_100000.hex.gz").read_bytes()).decode().split()[:n_tracos]
    saida = destino / combo
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "pts.hex").write_text("\n".join(textos) + "\n")
    (saida / "power.csv").write_bytes(potencia)

    textos_curtos = (CURTO / combo / "pts.hex").read_text().split()
    curto = _medidas((CURTO / combo / "power.csv").read_text(encoding="utf-8").splitlines())
    comuns = [k for k in curto if k in longo]
    diferentes = sum(curto[k] != longo[k] for k in comuns)
    n = min(len(textos), len(textos_curtos))
    if diferentes or not comuns or textos[:n] != textos_curtos[:n]:
        raise SystemExit(f"{combo}: os traços longos não batem com os de {CURTO / combo}")
    print(f"{combo}: {len(textos)} traços em {saida} ({len(comuns)} medidas iguais às da rodada de 5.000)")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--destino", default=str(RAIZ / "banco_longo"))
    ap.add_argument("combos", nargs="*")
    a = ap.parse_args(argv)
    todas = sorted(p.parent.name for p in ORIGEM.glob("*/power.csv.gz"))
    for c in a.combos or todas:
        if c not in todas:
            raise SystemExit(f"{c}: sem traços longos no repositório (há: {', '.join(todas)})")
        montar(Path(a.destino), c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
