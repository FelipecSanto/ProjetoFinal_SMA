"""Demonstração: o SMA rodando em MASPY, com log legível do protocolo de 5 passos.

Uso:
  python -m sma_fpga.demo                         # nível 1: CPA real no ambiente, setores A e B (2026.2)
  python -m sma_fpga.demo --trigger contagem --atacante ingenuo
  python -m sma_fpga.demo --nivel 2 --setores 4 --passos 400 --ameaca intermitente
  python -m sma_fpga.demo --nivel 0 --setores 4   # modelo antigo de contagem (premissa), circuito inteiro
  python -m sma_fpga.demo --json saida.json --silencioso   # usado pelos testes

Protocolo (inspirado no Contract Net, com propostas sempre atualizadas):
  (1) o Setor propõe o melhor módulo a cada mudança
  (2) a Escolha guarda e pré-seleciona a melhor troca
  (3) o Trigger sinaliza, com urgência
  (4) a Escolha executa trocarmodulo pela ICAP (depois de verificar a etiqueta do módulo)
  (5) o ambiente atualiza e o ciclo recomeça
No nível 1, o "(juiz)" é o atacante do ambiente: avisa quando tem a chave inteira.
"""
from __future__ import annotations

import argparse
import json
import sys

from .catalogo import catalogos_setores
from .logica import ParametrosSMA
from .simulador import Config


def dados_disponiveis() -> str:
    from .tracos import PASTA_2026
    ok = PASTA_2026.exists() and sum((p / "power.csv").exists() for p in PASTA_2026.iterdir()) >= 9
    return "2026" if ok else "2025"


def montar(args) -> tuple[Config, ParametrosSMA, object]:
    dados = dados_disponiveis() if args.dados == "auto" else args.dados
    catalogos = catalogos_setores() if dados == "2026" else (("base", "nobram"),)
    ataque = {0: "contagem", 1: "cpa", 2: "limite"}[args.nivel]
    banco = None
    if args.nivel == 0:
        cfg = Config(n_setores=args.setores or 4, passos=args.passos or 120, semente=args.semente,
                     ameaca=args.ameaca, orcamento=args.orcamento, aproveitamento=args.aproveitamento)
        return cfg, ParametrosSMA(limiar=args.limiar), None
    n_reais = len(catalogos)
    setores = n_reais if args.nivel == 1 else (args.setores or n_reais)
    cfg = Config(n_setores=setores, modulos=catalogos[0], catalogos=catalogos if n_reais > 1 else None,
                 ataque=ataque, atacante=args.atacante, passos=args.passos or (99 if args.nivel == 1 else 400),
                 semente=args.semente, ameaca=args.ameaca, orcamento=args.orcamento, fonte_limite="q10")
    params = ParametrosSMA(limiar=args.limiar, fonte_limite="q10",
                           antecipacao=cfg.passos_reconfig() * cfg.cifragens_por_passo)
    if args.nivel == 1:
        from .tracos import carregar_banco_2025, carregar_banco_2026
        banco = carregar_banco_2026() if dados == "2026" else carregar_banco_2025()
        banco.H
    return cfg, params, banco


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Demonstração do SMA em MASPY")
    ap.add_argument("--nivel", type=int, choices=[0, 1, 2], default=1,
                    help="0 = modelo antigo de contagem; 1 = CPA real no ambiente; 2 = modelo-limite")
    ap.add_argument("--dados", choices=["auto", "2025", "2026"], default="auto")
    ap.add_argument("--trigger", choices=["contagem", "sombra"], default="sombra")
    ap.add_argument("--atacante", choices=["ingenuo", "normalizador"], default="normalizador")
    ap.add_argument("--setores", type=int, default=0, help="nível 0 e 2 (no nível 1 = setores reais)")
    ap.add_argument("--passos", type=int, default=0)
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--ameaca", choices=["continua", "intermitente"], default="continua")
    ap.add_argument("--orcamento", type=float, default=40.0)
    ap.add_argument("--limiar", type=float, default=0.6)
    ap.add_argument("--aproveitamento", choices=["premissa", "correlacao", "nenhum"], default="premissa")
    ap.add_argument("--json", help="grava métricas, decisões e log em JSON")
    ap.add_argument("--silencioso", action="store_true", help="não imprime o log passo a passo")
    args = ap.parse_args(argv)
    if args.nivel == 0:
        args.trigger = "contagem"

    from .agentes_maspy import Relogio   # importa o MASPY só aqui

    cfg, params, banco = montar(args)
    if not args.silencioso:
        nivel = {0: "modelo de contagem (premissa)", 1: "nível 1, CPA real no ambiente",
                 2: "nível 2, modelo-limite"}[args.nivel]
        cats = " | ".join(f"setor_{s}: {{{', '.join(cfg.modulos_do_setor(s))}}}" for s in range(min(cfg.n_setores, 2)))
        print(f"SMA em MASPY ({nivel}): {cfg.n_setores} setores [{cats}], {cfg.passos} passos de "
              f"{cfg.cifragens_por_passo} cifragens, ameaça {cfg.ameaca}, atacante {cfg.atacante}, "
              f"Trigger {args.trigger}, troca = {cfg.passos_reconfig()} passos (projeção de {cfg.t_reconf_ms:g} ms "
              f"a {cfg.taxa_cifragens_s:g} cifragens/s, suposição), orçamento {cfg.orcamento:g}\n")
    rel = Relogio(cfg, params, imprimir=not args.silencioso, trigger=args.trigger, banco=banco)
    res = rel.executar()
    m = res["metricas"]
    if not args.silencioso:
        print("\nResumo (simulação; nada medido em placa):")
        chaves = (["comprometido", "t_comprometimento", "violacoes", "max_razao_tracos_limite", "trocas_desnecessarias"]
                  if args.nivel == 0 else ["comprometido", "cifragens_ate_comprometimento", "hipotese_comprometimento",
                                           "corrente_media_mA"])
        for k in chaves + ["n_trocas", "orcamento_gasto", "mensagens_melhor_troca", "mensagens_sinal",
                           "latencia_sinal_troca_passos", "adiamentos_escolha_icap", "recusas_autenticacao"]:
            print(f"  {k}: {m.get(k, '')}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
