"""Executor de experimentos (QP1 e QP3): cenários × políticas × sementes.

Uso:
  python -m sma_fpga.experimentos                 # todos os blocos, 30 sementes
  python -m sma_fpga.experimentos --sementes 5 --blocos qp1   # rápido

Blocos:
  qp1          SMA × linhas de base; ameaça contínua e intermitente; 3 orçamentos (N = 4)
  limiar       sensibilidade do SMA e do central ao limiar (margem do limiar)
  premissa     sensibilidade à premissa de invalidação (modo 'correlacao' do aproveitamento)
  reconfig     sensibilidade ao tempo de troca (0,96, 38 e 83 ms, projeção)
  qp3          SMA × controlador central com N = 2, 4 e 8

Saída em resultados/experimentos/: execucoes.csv (uma linha por execução),
resumo.csv e resumo.md (média e IC de 95% por cenário e política) e gráficos PNG.
Tudo é simulação: os números de vazamento vêm da potência estimada pelo Vivado 2025.2.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from collections import defaultdict
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from .catalogo import carregar_catalogo
from .logica import ParametrosSMA
from .motor import rodar_politica, rodar_sma
from .politicas import ControladorCentral, linhas_de_base
from .simulador import Config

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "resultados" / "experimentos"

BASE = Config(n_setores=4, passos=2000)          # 2000 passos × 50 = 100.000 cifragens
ORCAMENTO_POR_SETOR = {"baixo": 12.5, "medio": 37.5, "alto": 100.0}   # SUPOSIÇÃO
METRICAS_RESUMO = ["comprometido", "comprometido_regime", "violacoes", "violacoes_regime", "frac_setor_passos_excedidos", "max_razao_tracos_limite",
                   "n_trocas", "trocas_desnecessarias", "orcamento_gasto", "tempo_reconfig_ms_projecao",
                   "custo_oper_medio_rel", "latencia_sinal_troca_passos", "espera_icap_passos",
                   "frac_tempo_icap_ocupada", "mensagens_total", "adiamentos_escolha_icap"]


def cenarios(blocos: list[str]) -> list[dict]:
    """Lista de cenários: {bloco, nome, cfg (sem semente), politicas: [nome], params}."""
    out = []
    todas = ["sma"] + [p.nome for p in linhas_de_base()] + ["central"]
    if "qp1" in blocos:
        for ameaca in ("continua", "intermitente"):
            for orc, por_setor in ORCAMENTO_POR_SETOR.items():
                cfg = replace(BASE, ameaca=ameaca, orcamento=por_setor * BASE.n_setores)
                out.append(dict(bloco="qp1", nome=f"{ameaca}|orc_{orc}", cfg=cfg, politicas=todas, limiar=0.6))
    if "limiar" in blocos:
        for ameaca in ("continua", "intermitente"):
            for limiar in (0.4, 0.6, 0.8):
                cfg = replace(BASE, ameaca=ameaca, orcamento=ORCAMENTO_POR_SETOR["alto"] * BASE.n_setores)
                out.append(dict(bloco="limiar", nome=f"{ameaca}|limiar_{limiar}", cfg=cfg,
                                politicas=["sma", "central"], limiar=limiar))
    if "premissa" in blocos:
        for ameaca in ("continua", "intermitente"):
            cfg = replace(BASE, ameaca=ameaca, orcamento=ORCAMENTO_POR_SETOR["alto"] * BASE.n_setores,
                          aproveitamento="correlacao")
            out.append(dict(bloco="premissa", nome=f"{ameaca}|aproveitamento_correlacao", cfg=cfg,
                            politicas=todas, limiar=0.6))
    if "reconfig" in blocos:
        for t_ms in (0.96, 38.0, 83.0):
            cfg = replace(BASE, ameaca="continua", t_reconf_ms=t_ms,
                          orcamento=ORCAMENTO_POR_SETOR["alto"] * BASE.n_setores)
            out.append(dict(bloco="reconfig", nome=f"continua|t_reconf_{t_ms:g}ms", cfg=cfg,
                            politicas=["sma", "sempre", "mais_seguro_fixo", "central"], limiar=0.6))
    if "qp3" in blocos:
        for ameaca in ("continua", "intermitente"):
            for n in (2, 4, 8):
                cfg = replace(BASE, ameaca=ameaca, n_setores=n, orcamento=ORCAMENTO_POR_SETOR["alto"] * n)
                out.append(dict(bloco="qp3", nome=f"{ameaca}|N_{n}", cfg=cfg, politicas=["sma", "central"],
                                limiar=0.6))
    return out


def politica(nome: str, limiar: float):
    if nome == "central":
        return ControladorCentral(limiar=limiar)
    for p in linhas_de_base():
        if p.nome == nome:
            return p
    raise ValueError(nome)


def hash_cfg(cfg: Config, limiar: float) -> str:
    d = asdict(cfg)
    d.pop("semente")
    d["limiar"] = limiar
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:10]


def executar(blocos: list[str], sementes: int, saida: Path = SAIDA, progresso: bool = True) -> list[dict]:
    cat = carregar_catalogo()
    linhas = []
    lista = cenarios(blocos)
    total = sum(len(c["politicas"]) for c in lista) * sementes
    feito, inicio = 0, time.time()
    for c in lista:
        h = hash_cfg(c["cfg"], c["limiar"])
        for nome in c["politicas"]:
            for sem in range(sementes):
                cfg = replace(c["cfg"], semente=sem)
                if nome == "sma":
                    r = rodar_sma(cfg, ParametrosSMA(limiar=c["limiar"], fonte_limite=cfg.fonte_limite), cat)
                else:
                    r = rodar_politica(cfg, politica(nome, c["limiar"]), cat)
                linha = {"bloco": c["bloco"], "cenario": c["nome"], "politica": nome, "semente": sem,
                         "hash_config": h, "n_setores": cfg.n_setores, "ameaca": cfg.ameaca,
                         "orcamento": cfg.orcamento, "limiar": c["limiar"], "t_reconf_ms": cfg.t_reconf_ms,
                         "aproveitamento": cfg.aproveitamento}
                linha.update(r["metricas"])
                linhas.append(linha)
                feito += 1
        if progresso:
            print(f"  {c['bloco']:9s} {c['nome']:38s} ok  ({feito}/{total}, {time.time() - inicio:.0f} s)", flush=True)
    saida.mkdir(parents=True, exist_ok=True)
    gravar_csv(linhas, saida / "execucoes.csv")
    return linhas


def gravar_csv(linhas: list[dict], caminho: Path) -> None:
    campos = list(dict.fromkeys(k for l in linhas for k in l))
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)


def media_ic(valores: list) -> tuple[float, float, int]:
    """Média e meia-largura do IC de 95% (t de Student ≈ 1,96 para n ≥ 30)."""
    v = np.array([float(x) for x in valores if x != "" and x is not None], dtype=float)
    if len(v) == 0:
        return float("nan"), float("nan"), 0
    if len(v) == 1:
        return float(v[0]), 0.0, 1
    t = 1.96 if len(v) >= 30 else {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78}.get(len(v), 2.26)
    return float(v.mean()), float(t * v.std(ddof=1) / math.sqrt(len(v))), len(v)


def resumir(linhas: list[dict], saida: Path = SAIDA) -> list[dict]:
    grupos = defaultdict(list)
    for l in linhas:
        grupos[(l["bloco"], l["cenario"], l["politica"])].append(l)
    resumo = []
    for (bloco, cen, pol), ls in grupos.items():
        r = {"bloco": bloco, "cenario": cen, "politica": pol, "sementes": len(ls)}
        for m in METRICAS_RESUMO:
            media, ic, n = media_ic([l.get(m, "") for l in ls])
            r[m] = round(media, 4) if not math.isnan(media) else ""
            r[f"{m}_ic95"] = round(ic, 4) if not math.isnan(ic) else ""
        resumo.append(r)
    gravar_csv(resumo, saida / "resumo.csv")
    escrever_md(resumo, saida / "resumo.md")
    return resumo


def escrever_md(resumo: list[dict], caminho: Path) -> None:
    def f(r, m, casas=2):
        v, ic = r[m], r[f"{m}_ic95"]
        return "" if v == "" else f"{v:.{casas}f} ± {ic:.{casas}f}"

    L = ["# Resumo dos experimentos", "",
         "Simulação: potência estimada pelo Vivado 2025.2 (não medida em placa); tempo de troca é projeção;",
         "pesos, limiar, orçamento, taxa de cifragens e atribuição de variantes a setores são suposições.",
         "Valores: média ± meia-largura do IC de 95% sobre as sementes.", "",
         "Colunas: comprometido = fração das sementes em que algum setor atingiu o limite de traços (em qualquer momento);",
         "regime = fração das sementes com algum setor acima do limite depois do aquecimento (2 × o maior limite, em cifragens);",
         "excedido = fração de (setor × passo) acima do limite; trocas, desnecessárias e mensagens = contagens por execução.", ""]
    for bloco in dict.fromkeys(r["bloco"] for r in resumo):
        L += [f"## Bloco {bloco}", "",
              "| cenário | política | comprometido | regime | excedido | violações | trocas | desnecessárias | orçamento gasto | latência sinal→troca (passos) | mensagens |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in [x for x in resumo if x["bloco"] == bloco]:
            L.append(f"| {r['cenario']} | {r['politica']} | {f(r, 'comprometido')} | {f(r, 'comprometido_regime')} | {f(r, 'frac_setor_passos_excedidos', 3)} | "
                     f"{f(r, 'violacoes', 1)} | {f(r, 'n_trocas', 1)} | {f(r, 'trocas_desnecessarias', 1)} | "
                     f"{f(r, 'orcamento_gasto', 1)} | {f(r, 'latencia_sinal_troca_passos', 1)} | {f(r, 'mensagens_total', 0)} |")
        L.append("")
    caminho.write_text("\n".join(L) + "\n", encoding="utf-8")


def graficos(resumo: list[dict], saida: Path = SAIDA) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    feitos = []
    qp1 = [r for r in resumo if r["bloco"] == "qp1"]
    if qp1:
        cens = list(dict.fromkeys(r["cenario"] for r in qp1))
        fig, axs = plt.subplots(2, 3, figsize=(15, 8.5), sharey=True)
        for ax, cen in zip(axs.flat, cens):
            for r in [x for x in qp1 if x["cenario"] == cen]:
                ax.errorbar(r["n_trocas"], r["frac_setor_passos_excedidos"], xerr=r["n_trocas_ic95"] or 0,
                            yerr=r["frac_setor_passos_excedidos_ic95"] or 0, fmt="o", capsize=3)
                ax.annotate(r["politica"], (r["n_trocas"], r["frac_setor_passos_excedidos"]), fontsize=8,
                            xytext=(4, 4), textcoords="offset points")
            ax.set_title(cen.replace("|", ", "), fontsize=10)
            ax.set_xlabel("trocas por execução (custo)")
            ax.grid(alpha=0.3)
        for ax in axs[:, 0]:
            ax.set_ylabel("fração setor×passo acima do limite (insegurança)")
        fig.suptitle("QP1: segurança × custo por política (N = 4, 30 sementes; simulação)")
        fig.tight_layout()
        p = saida / "qp1_seguranca_custo.png"
        fig.savefig(p, dpi=120)
        plt.close(fig)
        feitos.append(p)

        fig, ax = plt.subplots(figsize=(11, 4.5))
        pols = list(dict.fromkeys(r["politica"] for r in qp1))
        largura = 0.8 / len(cens)
        for i, cen in enumerate(cens):
            vals = [next((r["trocas_desnecessarias"] for r in qp1 if r["cenario"] == cen and r["politica"] == p), 0) or 0
                    for p in pols]
            ax.bar(np.arange(len(pols)) + i * largura, vals, largura, label=cen.replace("|", ", "))
        ax.set_xticks(np.arange(len(pols)) + 0.4 - largura / 2, pols, rotation=20)
        ax.set_ylabel("trocas desnecessárias por execução")
        ax.set_title("Trocas desnecessárias (traços reais < limiar × limite na decisão)")
        ax.legend(fontsize=7, ncol=2)
        fig.tight_layout()
        p = saida / "qp1_trocas_desnecessarias.png"
        fig.savefig(p, dpi=120)
        plt.close(fig)
        feitos.append(p)

    qp3 = [r for r in resumo if r["bloco"] == "qp3"]
    if qp3:
        fig, axs = plt.subplots(1, 2, figsize=(12, 4.5))
        for ameaca, ls in (("continua", "-"), ("intermitente", "--")):
            for pol in ("sma", "central"):
                rs = sorted([r for r in qp3 if r["cenario"].startswith(ameaca) and r["politica"] == pol],
                            key=lambda r: int(r["cenario"].split("N_")[1]))
                ns = [int(r["cenario"].split("N_")[1]) for r in rs]
                axs[0].errorbar(ns, [r["frac_setor_passos_excedidos"] for r in rs],
                                yerr=[r["frac_setor_passos_excedidos_ic95"] or 0 for r in rs], ls=ls, marker="o",
                                capsize=3, label=f"{pol}, {ameaca}")
                axs[1].plot(ns, [r["mensagens_total"] for r in rs], ls=ls, marker="o", label=f"{pol}, {ameaca}")
        axs[0].set(xlabel="N setores", ylabel="fração setor×passo acima do limite", title="QP3: segurança")
        axs[1].set(xlabel="N setores", ylabel="mensagens por execução", title="QP3: mensagens", yscale="log")
        for ax in axs:
            ax.set_xticks([2, 4, 8])
            ax.grid(alpha=0.3)
            ax.legend(fontsize=8)
        fig.tight_layout()
        p = saida / "qp3_central_x_sma.png"
        fig.savefig(p, dpi=120)
        plt.close(fig)
        feitos.append(p)
    return feitos


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Executor de experimentos (QP1 e QP3)")
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--blocos", default="qp1,limiar,premissa,reconfig,qp3")
    ap.add_argument("--saida", default=str(SAIDA))
    args = ap.parse_args(argv)
    saida = Path(args.saida)
    blocos = [b.strip() for b in args.blocos.split(",") if b.strip()]
    print(f"Experimentos: blocos {blocos}, {args.sementes} sementes por cenário e política")
    linhas = executar(blocos, args.sementes, saida)
    resumo = resumir(linhas, saida)
    figs = graficos(resumo, saida)
    print(f"{len(linhas)} execuções -> {saida / 'execucoes.csv'}")
    print(f"resumo -> {saida / 'resumo.md'}; gráficos: {[p.name for p in figs]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
