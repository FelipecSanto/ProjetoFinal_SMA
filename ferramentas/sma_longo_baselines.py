"""Linhas de base da proposta (QP1) no catálogo fraco, com o CPA REAL no banco longo (~100.000 traços).

A proposta compara o SMA com "trocar sempre" ("sempre": uma troca atrás da outra, limitada só pela ICAP) e com
"responder sempre igual à detecção" ("deteccao": detector com pd = 0,9 e pfa = 0,01, resposta fixa). Aqui as duas rodam
no mesmo cenário da tabelinha do catálogo fraco ({A0, A1} × {B0}, 30 ordens, ameaça contínua, sem reaproveitar traços,
até 99.950 cifragens) e nas mesmas 5 durações de troca do SMA, para comparar com os fixos e com o SMA de contagem de
`sma_longo.py` (que já tem `sma_a0a1b0_100k_*.csv`).

Uso: python -m ferramentas.sma_longo_baselines --banco D:/sma_pf_vivado/longo --atacante ingenuo \\
        --saida D:/sma_pf_vivado/longo/baselines_a0a1b0_100k_ingenuo.csv [--politicas sempre,deteccao]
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

from ferramentas import sma_longo                  # noqa: E402
from sma_fpga import niveis                        # noqa: E402
from sma_fpga.motor import rodar_politica, rodar_sma  # noqa: E402
from sma_fpga.politicas import DeteccaoRespostaFixa  # noqa: E402


# métricas além de niveis.COLUNAS: latência do sinal até a troca concluída, espera pela ICAP, contenção e mensagens
EXTRAS = ["latencia_sinal_troca_passos", "espera_icap_passos", "adiamentos_escolha_icap", "recusas_icap_ocupada",
          "mensagens_sinal", "mensagens_melhor_troca"]


def _funcao(nome: str):
    if nome == "deteccao":
        return lambda cfg, cat, banco: rodar_politica(cfg, DeteccaoRespostaFixa(), cat, banco)
    if "@" in nome or "+" in nome:      # sma_contagem@0.3 (outro limiar do Trigger), sma_contagem+4 (sinal chega 4 passos
        base, _, resto = nome.partition("@") if "@" in nome else (nome, "", "")   # depois), sma_contagem@0.45+4 (os dois)
        atraso = 0
        if "+" in base:
            base, _, a = base.partition("+")
            atraso = int(a)
        limiar = None
        if resto:
            lim, _, a = resto.partition("+")
            limiar = float(lim)
            atraso = int(a) if a else atraso
        trigger = base.split("_")[1]

        def f(cfg, cat, banco):
            p = niveis.parametros_sma(cfg)
            p = type(p)(limiar=p.limiar if limiar is None else limiar, antecipacao=p.antecipacao,
                        fonte_limite=p.fonte_limite, w3=p.w3, reserva_diversidade=p.reserva_diversidade,
                        atraso_sinal=atraso)
            return rodar_sma(cfg, p, cat, trigger=trigger, banco=banco)
        return f
    if nome in ("sma_contagem_reserva", "sma_sombra_reserva", "sma_contagem_sem_reserva", "sma_sombra_sem_reserva"):
        # "_reserva" = com a reserva de diversidade do Setor (desde 06/12 é a regra: igual a sma_contagem/sma_sombra);
        # "_sem_reserva" = regra anterior, só para reproduzir/comparar os traços de 06/12 sem a reserva
        trigger = nome.split("_")[1]
        reserva = not nome.endswith("sem_reserva")
        return lambda cfg, cat, banco: rodar_sma(cfg, niveis.parametros_sma(cfg, reserva=reserva), cat,
                                                 trigger=trigger, banco=banco)
    return dict(niveis.politicas_nivel())[nome]


def _grupo(arg: tuple) -> list[dict]:
    rotulo, cfg0, pnome, sementes = arg
    fn = _funcao(pnome)
    linhas = []
    for s in range(sementes):
        r = fn(replace(cfg0, semente=s), sma_longo._G["cat"], sma_longo._G["banco"])
        m = dict(r["metricas"], decisoes_sha=niveis.sha_decisoes(r["decisoes"]))
        linhas.append({**rotulo, "politica": pnome, "semente": s,
                       **{k: m.get(k, "") for k in niveis.COLUNAS + EXTRAS}})
    return linhas


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--banco", required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--trabalhadores", type=int, default=4)
    ap.add_argument("--atacante", choices=("ingenuo", "normalizador"), default="ingenuo")
    ap.add_argument("--catalogo", default="A0,A1;B0")
    ap.add_argument("--politicas", default="sempre,deteccao")
    ap.add_argument("--ameaca", choices=("continua", "intermitente"), default="continua",
                    help="intermitente: o atacante liga e desliga (cadeia de Markov do simulador; ≈ 28,6%% dos passos ativo)")
    ap.add_argument("--duracoes", default="", help="índices (0 a 4) de sma_longo.T_RECONF_MS; vazio = as 5")
    a = ap.parse_args(argv)
    cats = sma_longo._catalogo(a.catalogo)
    configs = sma_longo._configs(cats)
    pols = [p.strip() for p in a.politicas.split(",") if p.strip()]
    idx = [int(i) for i in a.duracoes.split(",") if i.strip()] or list(range(len(sma_longo.T_RECONF_MS)))

    n_tracos = sum(1 for _ in open(Path(a.banco) / configs[0] / "pts.hex") if _.strip())
    passos = n_tracos // 50 + 1
    c0 = replace(niveis.cfg_base(cats, "cpa", passos), atacante=a.atacante, ameaca=a.ameaca, t_verif_ms=0.0)
    rot = {"nivel": 1, "ameaca": a.ameaca, "atacante": a.atacante}
    tarefas = []
    for i in idx:
        ms = sma_longo.T_RECONF_MS[i]
        c = replace(c0, t_reconf_ms=ms)
        for p in pols:
            tarefas.append(({**rot, "duracao_cifragens": niveis.duracao_troca(c), "t_reconf_ms": ms}, c, p, a.sementes))
    print(f"{len(tarefas)} grupos × {a.sementes} ordens; catálogo {cats}; atacante {a.atacante}; políticas {pols}; "
          f"{passos} passos máx.", flush=True)
    t0 = time.time()
    linhas: list[dict] = []
    with ProcessPoolExecutor(a.trabalhadores, initializer=sma_longo._iniciar, initargs=(a.banco, configs)) as ex:
        for i, ls in enumerate(ex.map(_grupo, tarefas), 1):
            linhas += ls
            print(f"  grupo {i}/{len(tarefas)} pronto ({ls[0]['politica']}, troca {ls[0]['duracao_cifragens']}) "
                  f"[{time.time() - t0:.0f} s]", flush=True)
    with open(a.saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print("\n" + sma_longo.resumo(linhas))
    print(f"\ngravado em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
