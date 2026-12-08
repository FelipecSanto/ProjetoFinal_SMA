"""QP3 com as métricas de custo do SMA que a proposta pede e o bloco `qp3` do niveis.py não grava:
latência do sinal até a troca concluída, espera pela ICAP, contenção da ICAP (fração do tempo ocupada, decisões
adiadas) e mensagens, com N = 2, 4 e 8 setores, SMA × central justo × central informado (nível 2, modelo-limite).

Os cenários, as políticas e as sementes são os do bloco `qp3` (mesma duração de troca, 38 ms = 400 cifragens); só
mudam as colunas gravadas. Por isso as medianas de cifragens até a chave devem bater com `resultados/niveis/2026/qp3.csv`
(a conferência é feita pelo `--conferir`).

Uso: python -m ferramentas.qp3_custos --saida D:/sma_pf_vivado/longo/qp3_custos.csv [--trabalhadores 4] [--conferir]
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from sma_fpga import niveis                        # noqa: E402
from sma_fpga.catalogo import carregar_catalogo    # noqa: E402

POLITICAS = ("sma_contagem", "sma_sombra", "central_justo_contagem", "central_justo_sombra", "central_informado")
EXTRAS = ["latencia_sinal_troca_passos", "espera_icap_passos", "adiamentos_escolha_icap", "recusas_icap_ocupada",
          "mensagens_sinal", "mensagens_melhor_troca", "descartes_orcamento", "sinais_obsoletos"]
_cat = None


def _iniciar():
    global _cat
    _cat = carregar_catalogo()


def _grupo(arg):
    rotulo, cfg0, pnome, sementes = arg
    fn = dict(niveis.politicas_nivel())[pnome]
    linhas = []
    for s in range(sementes):
        r = fn(replace(cfg0, semente=s), _cat, None)
        m = dict(r["metricas"], decisoes_sha=niveis.sha_decisoes(r["decisoes"]))
        linhas.append({**rotulo, "politica": pnome, "semente": s, **{k: m.get(k, "") for k in niveis.COLUNAS + EXTRAS}})
    return linhas


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", required=True)
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--trabalhadores", type=int, default=4)
    ap.add_argument("--conferir", action="store_true", help="compara decisoes_sha com resultados/niveis/2026/qp3.csv")
    a = ap.parse_args(argv)
    _, catalogos, _ = niveis.conjunto("2026")
    n_reais = len(catalogos)
    tarefas = []
    for nucleos in (1, 2, 4):
        base = replace(niveis.cfg_base(catalogos, "limite", niveis.PASSOS_LONGO), n_setores=n_reais * nucleos,
                       catalogos=catalogos)
        for am in ("continua", "intermitente"):
            for at in ("ingenuo", "normalizador"):
                for p in POLITICAS:
                    tarefas.append(({"nivel": 2, "N": n_reais * nucleos, "atacante": at, "ameaca": am},
                                    replace(base, atacante=at, ameaca=am), p, a.sementes))
    print(f"{len(tarefas)} grupos × {a.sementes} ordens", flush=True)
    t0 = time.time()
    linhas = []
    with ProcessPoolExecutor(a.trabalhadores, initializer=_iniciar) as ex:
        for i, ls in enumerate(ex.map(_grupo, tarefas), 1):
            linhas += ls
            if i % 10 == 0 or i == len(tarefas):
                print(f"  {i}/{len(tarefas)} [{time.time() - t0:.0f} s]", flush=True)
    niveis.gravar_csv(linhas, Path(a.saida))
    print(f"gravado em {a.saida} ({len(linhas)} linhas)")
    if a.conferir:
        pub = list(csv.DictReader(open(RAIZ / "resultados" / "niveis" / "2026" / "qp3.csv", encoding="utf-8", newline="")))
        ch = lambda r: (r["N"], r["atacante"], r["ameaca"], r["politica"], r["semente"])
        P = {ch(r): r["decisoes_sha"] for r in pub}
        ok = sum(P.get(ch({k: str(v) for k, v in r.items()})) == str(r["decisoes_sha"]) for r in linhas)
        print(f"conferência com qp3.csv: {ok} de {len(linhas)} linhas com a mesma sequência de decisões")
    return 0


if __name__ == "__main__":
    sys.exit(main())
