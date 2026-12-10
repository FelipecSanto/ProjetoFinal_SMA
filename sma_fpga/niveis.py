"""Avaliação em dois níveis (QP1, QP2 e QP3) com o atacante real no ambiente.

Nível 1 (verdade de referência): cenários curtos com o CPA real do Jean sobre os traços do Vivado,
sem reaproveitar traços (até 4.999 cifragens). Nível 2: modelo-limite (aproximação gaussiana do CPA
agregado), calibrado com o nível 1 e validado nos mesmos cenários curtos; depois usado em horizontes
longos, 30 sementes e N = 2, 4 e 8 setores.

Métrica principal: cifragens até o comprometimento (primeira vez que o atacante tem a chave inteira),
censurada no fim do horizonte, e o custo (trocas).

Uso:
  python -m sma_fpga.niveis --calibrar                 # kappa e sigma_log -> dados/calibracao_<dados>.json
  python -m sma_fpga.niveis                            # tudo (nível 1, validação, nível 2)
  python -m sma_fpga.niveis --sementes 5 --blocos n1   # versão rápida
  --dados 2025 usa os traços do 2025.2 (circuito inteiro, catálogo {base, nobram}) em vez do 2026.2.
  --de-csv não roda nada: refaz o resumo.md a partir dos CSV já gravados dos blocos pedidos.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from .atacante import AtacanteCPA
from .calibracao import gravar as gravar_calibracao
from .catalogo import CATALOGOS_SETORES, carregar_catalogo, catalogos_setores
from .catalogo_gerar import HIPOTESES, n_de_rho, rho_de_n
from .logica import ParametrosSMA
from .motor import rodar_central_justo, rodar_politica, rodar_sma
from .politicas import CentralInformado, FixoBarato, MaisSeguroFixo, Nunca, Periodica
from .simulador import Config
from .tracos import carregar_banco_2025, carregar_banco_2026, estatisticas_configs, nome_config

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "resultados" / "niveis"
B = 50


# ============================================================================ conjuntos de dados
def conjunto(nome: str):
    """(banco, catálogos por setor, configs estáticas para calibrar)."""
    if nome == "2025":
        banco = carregar_banco_2025(("base", "quick", "nobram"))
        return banco, (("base", "nobram"),), ["base", "quick", "nobram"]
    banco = carregar_banco_2026()
    return banco, catalogos_setores(), list(banco.configs)


# ============================================================================ calibração
def quantil_censurado(ns: list, p: float) -> float | None:
    """Quantil p das cifragens até a chave contando as ordens que NÃO quebraram (None = censurada, depois do
    fim dos traços). Devolve None se o quantil depende de uma ordem censurada (só se sabe que fica acima do
    fim). Descartar as censuradas antes do quantil puxaria o valor para baixo quando nem todas quebram."""
    if not ns:
        return None
    validos = [float(n) for n in ns if n is not None]
    if not validos:
        return None
    x = np.array([float(n) if n is not None else 1e12 for n in ns])
    q = float(np.quantile(x, p))
    return q if q <= max(validos) else None


def primeira_quebra(banco, config: str, semente: int, modo: str = "normalizador") -> tuple[int | None, str]:
    """Cifragens até o CPA real ter a chave inteira, com a configuração fixa (mesma ordem do nível 1)."""
    ordem = np.random.default_rng([semente, 7919]).permutation(banco.validas)
    at = AtacanteCPA(banco, modo)
    for i in range(0, len(ordem) - B + 1, B):
        at.observar(ordem[i:i + B], config)
        q = at.hipoteses_que_quebram()
        if q:
            return at.N, "+".join(q)
    return None, ""


def quebras_por_hipotese(banco, config: str, semente: int, modo: str = "normalizador") -> list[int | None]:
    """(4,) cifragens até o CPA real acertar os 16 bytes em cada hipótese (None = não acertou até o fim);
    mesma ordem do nível 1. O mínimo das 4 é a primeira_quebra."""
    ordem = np.random.default_rng([semente, 7919]).permutation(banco.validas)
    at = AtacanteCPA(banco, modo)
    out: list[int | None] = [None] * 4
    for i in range(0, len(ordem) - B + 1, B):
        at.observar(ordem[i:i + B], config)
        for h in at.hipoteses_que_quebram():
            j = HIPOTESES.index(h)
            if out[j] is None:
                out[j] = at.N
        if all(o is not None for o in out):
            break
    return out


def calibrar_juiz(banco, configs: list[str], qs: dict, sementes: int, caminhos: int = 2000) -> dict:
    """Parâmetros do juiz (ver ambiente_limite): ruído s e rho_ef[c][h], por simulação do próprio modelo.

    1. sigma_log: espalhamento (desvio do log em torno da mediana) das quebras medidas, nas hipóteses em que
       todas as ordens quebraram.
    2. Mediana de cada (c, h): medida; com menos da metade quebrando, log-normal com sigma_log e a fração que
       quebrou até o fim; sem nenhuma quebra, SUPOSIÇÃO pessimista (fração 1/(2·sementes)).
    3. s: o ruído com que o espalhamento simulado com a configuração fixa é sigma_log.
    4. rho_ef[c][h]: o r com que a mediana simulada é a do item 2.
    """
    from statistics import NormalDist
    from .ambiente_limite import primeira_passagem
    fim = (len(banco.validas) // B) * B
    logs, medidas = [], []
    for c in configs:
        for j in range(4):
            ns = [q[j] for q in qs[c]]
            if all(n is not None for n in ns):
                m = quantil_censurado(ns, .5)
                logs += [math.log(n / m) for n in ns]
                medidas.append(m)
    sigma = float(np.std(logs)) if logs else 0.25
    med, info = {}, {}
    for c in configs:
        med[c], info[c] = [], {}
        # hipóteses sem nenhuma quebra: a fração suposta 1/(2·sementes) é dividida entre elas, para a chave
        # inteira (a primeira das hipóteses) também ficar em ≈ 1/(2·sementes) até o fim
        zeros = sum(all(q[j] is None for q in qs[c]) for j in range(4))
        for j, h in enumerate(HIPOTESES):
            ns = [q[j] for q in qs[c]]
            k = sum(n is not None for n in ns)
            m = quantil_censurado(ns, .5)
            if m is not None:
                fonte = "mediana medida"
            else:
                p = k / sementes if k else 0.5 / (sementes * zeros)
                m = fim * math.exp(-sigma * NormalDist().inv_cdf(p))
                fonte = (f"log-normal: {k}/{sementes} quebraram até {fim}" if k else
                         f"SUPOSIÇÃO: nenhuma quebra até {fim}; maior vazamento compatível "
                         f"(fração 1/{2 * sementes * zeros}, {zeros} hipóteses sem quebra)")
            med[c].append(m)
            info[c][h] = {"quebras": f"{k}/{sementes}", "mediana": round(m, 1), "fonte": fonte}

    rng = np.random.default_rng(20261127)
    Z = np.cumsum(rng.normal(size=(caminhos, 1000)), axis=1)       # até 50.000 cifragens

    def r_para(mediana: float, s: float) -> float:
        lo, hi = 1e-3, 0.95
        for _ in range(40):
            meio = math.sqrt(lo * hi)
            if np.median(primeira_passagem(meio, s, Z)) > mediana:
                lo = meio
            else:
                hi = meio
        return hi          # o menor r com mediana simulada ≤ a medida (a grade é de 50 cifragens)

    def espalhamento(s: float, mediana: float) -> float:
        n = primeira_passagem(r_para(mediana, s), s, Z)
        n = n[np.isfinite(n)]
        return float(np.std(np.log(n / np.median(n))))

    tipica = float(np.median(medidas)) if medidas else 1000.0
    lo, hi = 0.0, 3.0
    for _ in range(25):
        meio = (lo + hi) / 2
        if espalhamento(meio, tipica) < sigma:
            lo = meio
        else:
            hi = meio
    s = (lo + hi) / 2
    rho_esc = {c: [r_para(m, s) for m in med[c]] for c in configs}
    stats = estatisticas_configs(banco)
    rho_ef = {}
    for c in configs:
        rho_ef[c] = []
        for j in range(4):
            rb = np.asarray(stats[c]["rho_bytes"][j], dtype=float)
            quebrou = info[c][HIPOTESES[j]]["quebras"][0] != "0"
            if quebrou and rb.min() > 0:      # perfil medido dos 16 bytes, na escala que dá a mediana
                rho_ef[c].append([round(float(x), 5) for x in rb * rho_esc[c][j] / rb.min()])
                info[c][HIPOTESES[j]]["perfil"] = "por byte (medido)"
            else:                              # nunca quebrou: valor igual em todos os bytes
                rho_ef[c].append([round(rho_esc[c][j], 5)] * 16)
                info[c][HIPOTESES[j]]["perfil"] = "igual nos 16 bytes"
    r_tip = r_para(tipica, s)
    n_tip = primeira_passagem(r_tip, s, Z)
    u_med = tipica * r_tip ** 2
    u_q10 = u_med * float(np.quantile(n_tip, .1) / np.median(n_tip))
    # conferência: chave inteira (primeira das 4 hipóteses, ruídos independentes) × CPA real
    Z4 = np.cumsum(rng.normal(size=(4, caminhos, 1000)), axis=2)
    for c in configs:
        n4 = np.min([primeira_passagem(min(rho_ef[c][j]), s, Z4[j]) for j in range(4)], axis=0)
        prim = [min([n for n in q if n is not None], default=None) for q in qs[c]]
        mprim = quantil_censurado(prim, .5)
        info[c]["conferencia"] = {
            "mediana_chave_inteira_cpa_real": mprim if mprim is not None else f"> {fim}",
            "quebras_cpa_real": f"{sum(p is not None for p in prim)}/{sementes}",
            "previsao_do_juiz": float(np.median(n4)),
            "juiz_quebra_ate_o_fim": f"{float(np.mean(n4 <= fim)):.0%}"}
    return {"descricao": "juiz (modelo-limite, razão real e central): z = sqrt(N)·rho_ef + passeio aleatório de ruído "
                         "(s = ruido), quebra em z ≥ Z_ESTRELA; rho_ef por configuração e hipótese reproduz a mediana "
                         "do CPA real; s reproduz o espalhamento (sigma_log); progresso = z²/u_mediana; o central usa "
                         "u_q10 (quantil de 10%)",
            "ruido": round(s, 4), "sigma_log": round(sigma, 4), "u_mediana": round(u_med, 3),
            "u_q10": round(u_q10, 3), "mediana_tipica": tipica, "rho_ef": rho_ef, "por_config": info}


def calibrar(banco, configs: list[str], sementes: int = 30) -> dict:
    stats = estatisticas_configs(banco)
    por_config, logs = {}, []
    qs = {c: [quebras_por_hipotese(banco, c, s) for s in range(sementes)] for c in configs}
    for c in configs:
        ns = [min([n for n in q if n is not None], default=None) for q in qs[c]]
        validos = [n for n in ns if n is not None]
        rho = stats[c]["rho"]
        n_prev = min(n_de_rho(r) for r in rho if r > 0)
        info = {"rho": [round(float(r), 4) for r in rho], "n_de_rho": round(float(n_prev), 1),
                "quebras": len(validos), "sementes": sementes}
        mediana = quantil_censurado(ns, .5)
        if mediana is not None:   # pelo menos metade das ordens quebrou
            info["mediana"] = mediana
            info["q10"] = quantil_censurado(ns, .1)
            info["kappa_mediana"] = info["mediana"] / n_prev
            info["kappa_q10"] = info["q10"] / n_prev
            logs += [math.log(n / n_prev) for n in validos]
        por_config[c] = info
    km = [v["kappa_mediana"] for v in por_config.values() if "kappa_mediana" in v]
    kq = [v["kappa_q10"] for v in por_config.values() if "kappa_q10" in v]
    kappa_mediana = float(np.median(km))
    sigma = float(np.std(np.array(logs) - math.log(kappa_mediana)))
    return {
        "descricao": "previsor do Trigger sombra: cifragens até a chave inteira (CPA real do Jean, configuração "
                     "fixa) ≈ kappa × n_de_rho(rho médio do palpite certo na hipótese que mais vaza); kappa_q10 "
                     "(quantil de 10%) é o conservador que os Triggers usam. O juiz usa a seção 'juiz'.",
        "kappa_mediana": round(kappa_mediana, 4),
        "kappa_q10": round(float(np.median(kq)), 4),
        "sigma_log": round(sigma, 4),
        "sementes": sementes,
        "por_config": por_config,
        "juiz": calibrar_juiz(banco, configs, qs, sementes),
    }


# ============================================================================ cenários
def duracao_troca(cfg: Config) -> int:
    """Duração de uma troca em cifragens, como o simulador a executa: passos_reconfig() × cifragens por passo
    (o simulador arredonda (t_verif + t_reconf) × taxa para cima, em passos inteiros)."""
    return cfg.passos_reconfig() * cfg.cifragens_por_passo


def parametros_sma(cfg: Config, w3: float = 0.5, reserva: bool = True) -> ParametrosSMA:
    """Parâmetros do SMA nos níveis 1 e 2: os dois Triggers (e a proteção útil do Setor) antecipam a duração
    da troca do cenário. O central justo recebe estes mesmos parâmetros; o central informado usa a mesma duração
    (sim.d_reconfig) na projeção dele. `reserva` é a reserva de diversidade do Setor (logica.ParametrosSMA), que é a
    regra do SMA; `reserva=False` reproduz a regra anterior (traços de 06/12/2026 e antes), só para comparação."""
    return ParametrosSMA(antecipacao=duracao_troca(cfg), fonte_limite="q10", w3=w3, reserva_diversidade=reserva)


def politicas_nivel(w3: float = 0.5):
    """(nome, função(cfg, cat, banco) -> resultado). Os dois Triggers do SMA antecipam a duração da troca. O central
    justo de cada variante usa os mesmos parâmetros e as mesmas peças do SMA dessa variante (ver central_justo.py); o
    central informado é a referência ideal (informação completa)."""
    def sma(trigger):
        def f(cfg, cat, banco):
            return rodar_sma(cfg, parametros_sma(cfg, w3), cat, trigger=trigger, banco=banco)
        return f

    def justo(variante):
        def f(cfg, cat, banco):
            return rodar_central_justo(cfg, variante, parametros_sma(cfg, w3), cat, banco)
        return f

    def pol(obj_fn):
        return lambda cfg, cat, banco: rodar_politica(cfg, obj_fn(), cat, banco)

    return [
        ("nunca", pol(Nunca)),
        ("sempre", pol(lambda: Periodica(1))),
        ("mais_seguro_fixo", pol(MaisSeguroFixo)),
        ("fixo_barato", pol(FixoBarato)),
        ("sma_contagem", sma("contagem")),
        ("sma_sombra", sma("sombra")),
        ("central_justo_contagem", justo("contagem")),
        ("central_justo_sombra", justo("sombra")),
        ("central_informado", pol(CentralInformado)),
    ]


# As políticas da tag pf-codigo-v2 (o central informado se chamava "central"). A validação do modelo-limite continua só
# com elas: o central justo entra nos blocos n1, n2, qp3 e troca.
ANTIGAS = ("nunca", "sempre", "mais_seguro_fixo", "fixo_barato", "sma_contagem", "sma_sombra", "central_informado")
CENTRAIS_JUSTOS = ("central_justo_contagem", "central_justo_sombra")


def justo_de(trigger: str) -> str:
    """O central justo da mesma variante de um Trigger do SMA (sma_contagem -> central_justo_contagem)."""
    return "central_justo_" + trigger.replace("sma_", "")


def hash_cfg(cfg: Config) -> str:
    return hashlib.sha1(json.dumps(asdict(cfg), sort_keys=True, default=str).encode()).hexdigest()[:10]


def sha_decisoes(decisoes: list) -> str:
    """Impressão digital da sequência de trocas (passo, setor, módulo novo): duas execuções decidiram igual se e só se
    (salvo colisão) têm a mesma."""
    return hashlib.sha1(json.dumps([[int(t), int(s), str(m)] for t, s, m in decisoes]).encode()).hexdigest()[:10]


def rodar_bloco(nome: str, cfgs: list[tuple[dict, Config]], cat, banco, sementes: int, politicas=None) -> list[dict]:
    linhas = []
    politicas = politicas or politicas_nivel()
    for rotulo, cfg0 in cfgs:
        for pnome, fn in politicas:
            for s in range(sementes):
                cfg = replace(cfg0, semente=s)
                r = fn(cfg, cat, banco)
                m = dict(r["metricas"], decisoes_sha=sha_decisoes(r["decisoes"]))
                linhas.append({"bloco": nome, **rotulo, "politica": pnome, "semente": s, "hash_cfg": hash_cfg(cfg),
                               **{k: m.get(k, "") for k in COLUNAS}})
    return linhas


COLUNAS = ["cifragens_ate_comprometimento", "comprometido", "censurado", "hipotese_comprometimento", "cifragens",
           "n_trocas", "trocas_desnecessarias", "orcamento_gasto", "custo_oper_medio_rel", "mensagens_total", "frac_tempo_icap_ocupada",
           "frac_tempo_ameaca", "recusas_autenticacao", "passos_reconfig", "corrente_media_mA",
           "trocas_antecipadas", "decisoes_sha"]


def iguais_ao_sma(linhas: list[dict], chaves: list[str]) -> dict:
    """{(chaves..., variante): (sementes em que o central justo decidiu exatamente como o SMA da mesma variante, n)}."""
    sha = {(tuple(l[k] for k in chaves), l["politica"], l["semente"]): l["decisoes_sha"] for l in linhas}
    out: dict = {}
    for (g, pol, sem), h in sha.items():
        if pol not in ("sma_contagem", "sma_sombra") or (g, justo_de(pol), sem) not in sha:
            continue
        k, n = out.get(g + (pol.replace("sma_", ""),), (0, 0))
        out[g + (pol.replace("sma_", ""),)] = (k + int(h == sha[(g, justo_de(pol), sem)]), n + 1)
    return out


def resumir(linhas: list[dict], chaves: list[str]) -> list[dict]:
    grupos: dict = {}
    for l in linhas:
        grupos.setdefault(tuple(l[k] for k in chaves), []).append(l)
    out = []
    for g, ls in grupos.items():
        n = np.array([float(l["cifragens_ate_comprometimento"]) for l in ls])
        comp = np.array([int(l["comprometido"]) for l in ls])
        trocas = np.array([float(l["n_trocas"]) for l in ls])
        desn = np.array([float(l["trocas_desnecessarias"] or 0) for l in ls])
        corr = np.array([float(l.get("corrente_media_mA") or "nan") for l in ls])
        shas = tuple(l.get("decisoes_sha", "") for l in sorted(ls, key=lambda l: int(l["semente"])))
        out.append({**dict(zip(chaves, g)), "n": len(ls), "desnecessarias_media": float(desn.mean()), "shas": shas,
                    "mediana_cifragens": float(np.median(n)), "q25": float(np.quantile(n, .25)),
                    "q75": float(np.quantile(n, .75)), "frac_comprometido": float(comp.mean()),
                    "trocas_media": float(trocas.mean()),
                    "corrente_media": float(np.nanmean(corr)) if np.isfinite(corr).any() else float("nan")})
    return out


def gravar_csv(linhas: list[dict], caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)


# ============================================================================ blocos
def cfg_base(catalogos: tuple, ataque: str, passos: int) -> Config:
    n_reais = len(catalogos)
    return Config(n_setores=n_reais, modulos=catalogos[0], catalogos=catalogos if n_reais > 1 else None,
                  ataque=ataque, passos=passos, orcamento=1000, fonte_limite="q10")


PASSOS_CURTO = 99       # 4.950 cifragens: o máximo sem reaproveitar traços (4.999 medidas)
PASSOS_LONGO = 2000     # 100.000 cifragens (nível 2)


def bloco_n1(catalogos, cat, banco, sementes):
    base = cfg_base(catalogos, "cpa", PASSOS_CURTO)
    return rodar_bloco("n1", [({"nivel": 1, "atacante": a, "ameaca": "continua"}, replace(base, atacante=a))
                              for a in ("ingenuo", "normalizador")], cat, banco, sementes)


def bloco_validacao(catalogos, cat, sementes):
    base = cfg_base(catalogos, "limite", PASSOS_CURTO)
    pols = [p for p in politicas_nivel() if p[0] in ANTIGAS]
    return rodar_bloco("validacao", [({"nivel": 2, "atacante": a, "ameaca": "continua"}, replace(base, atacante=a))
                                     for a in ("ingenuo", "normalizador")], cat, None, sementes, pols)


def subconjuntos_qp2(catalogos) -> list[tuple[str, tuple]]:
    """Catálogos com 1, 2 e 3 módulos por setor (QP2). Com o 2025.2, inclui a quick para mostrar que um
    módulo que só muda a diretiva de compilação não conta como diferente."""
    if len(catalogos) == 1:
        return [("{base}", (("base",),)), ("{base, nobram}", (("base", "nobram"),)),
                ("{base, quick} (diretiva)", (("base", "quick"),)),
                ("{base, quick, nobram}", (("base", "quick", "nobram"),))]
    A, Bs = CATALOGOS_SETORES   # todos os medidos, inclusive os que não passam no critério (QP2)
    def r(a, b, nota=""):
        return ("{" + ", ".join(a) + "} × {" + ", ".join(b) + "}" + (f" ({nota})" if nota else ""), (tuple(a), tuple(b)))
    return [r(A[:1], Bs[:1]), r(A[:2], Bs[:1]), r(A, Bs[:1]),
            r(A[:1], Bs[:2]), r(A[:2], Bs[:2]), r(A, Bs[:2], "catálogo"),
            r(A[:1], Bs, "B2 fora do critério"), r(A, Bs, "B2 fora do critério")]


def bloco_qp2(catalogos, cat, banco, sementes, nivel: int):
    pols = [p for p in politicas_nivel() if p[0] in ("sma_contagem", "sma_sombra", "sempre", "central_informado")]
    cfgs = []
    ataque, passos = ("cpa", PASSOS_CURTO) if nivel == 1 else ("limite", PASSOS_LONGO)
    for rotulo, cats in subconjuntos_qp2(catalogos):
        base = cfg_base(cats, ataque, passos)
        for a in ("ingenuo", "normalizador"):
            cfgs.append(({"nivel": nivel, "catalogo": rotulo, "atacante": a, "ameaca": "continua"},
                         replace(base, atacante=a)))
    return rodar_bloco(f"qp2_n{nivel}", cfgs, cat, banco if nivel == 1 else None, sementes, pols)


def bloco_n2(catalogos, cat, sementes):
    base = cfg_base(catalogos, "limite", PASSOS_LONGO)
    cfgs = [({"nivel": 2, "atacante": a, "ameaca": am}, replace(base, atacante=a, ameaca=am))
            for am in ("continua", "intermitente") for a in ("ingenuo", "normalizador")]
    return rodar_bloco("n2", cfgs, cat, None, sementes)


def bloco_qp3(catalogos, cat, sementes):
    n_reais = len(catalogos)
    pols = [p for p in politicas_nivel() if p[0] in ("nunca", "sma_contagem", "sma_sombra") + CENTRAIS_JUSTOS
            + ("central_informado",)]
    cfgs = []
    for nucleos in (1, 2, 4):
        base = replace(cfg_base(catalogos, "limite", PASSOS_LONGO), n_setores=n_reais * nucleos,
                       catalogos=catalogos)
        for am in ("continua", "intermitente"):
            for a in ("ingenuo", "normalizador"):
                cfgs.append(({"nivel": 2, "N": n_reais * nucleos, "atacante": a, "ameaca": am},
                             replace(base, atacante=a, ameaca=am)))
    return rodar_bloco("qp3", cfgs, cat, None, sementes, pols)


def bloco_pesos(catalogos, cat, sementes):
    """Sensibilidade ao peso do custo de operação na utilidade do Setor (w3; SUPOSIÇÃO, padrão 0,5), nível 2.
    Desde o fechamento de 28/11, o custo de operação é a corrente média relativa à base (custo_oper_rel do
    catálogo), não a área."""
    linhas = []
    base = cfg_base(catalogos, "limite", PASSOS_LONGO)
    for w3 in (0.5, 0.1, 0.0):
        pols = [p for p in politicas_nivel(w3) if p[0] in ("sma_contagem", "sma_sombra")]
        cfgs = [({"nivel": 2, "w3": w3, "atacante": a, "ameaca": "continua"}, replace(base, atacante=a))
                for a in ("ingenuo", "normalizador")]
        linhas += rodar_bloco("pesos", cfgs, cat, None, sementes, pols)
    return linhas


def bloco_verif(catalogos, cat, sementes):
    """Sensibilidade ao tempo de verificar a etiqueta do módulo antes da ICAP (SUPOSIÇÃO: 0, 10 e 40 ms)."""
    pols = [p for p in politicas_nivel() if p[0] in ("sma_contagem", "sma_sombra")]
    base = cfg_base(catalogos, "limite", PASSOS_LONGO)
    cfgs = [({"nivel": 2, "t_verif_ms": tv, "atacante": a, "ameaca": "continua"},
             replace(base, atacante=a, t_verif_ms=tv)) for tv in (0.0, 10.0, 40.0) for a in ("ingenuo", "normalizador")]
    return rodar_bloco("verif", cfgs, cat, None, sementes, pols)


# Duração da troca: t_reconf (PROJEÇÃO, faixa de 0,96 a 83 ms) a 10.000 cifragens/s, com t_verif = 0. Os cinco
# pontos principais dão 1, 2, 4, 8 e 17 passos de 50 cifragens (50, 100, 200, 400 e 850 cifragens). A classificação
# "compensa / perde / troca" virou entre 200 e 400 e entre 400 e 850; os intermediários ficam em volta do limite da
# A1 (300: 250 e 300 cifragens) e do da A0 e B0 (600: 500 e 650). A variável é a duração em cifragens: outras
# combinações de tempo e taxa dão a mesma (38 ms a ≈ 1.300 cifragens/s também é 1 passo).
T_RECONF_MS_PRINCIPAIS = (0.96, 10.0, 20.0, 38.0, 83.0)
T_RECONF_MS_INTERMEDIARIOS = (25.0, 30.0, 50.0, 65.0)
T_RECONF_MS = tuple(sorted(T_RECONF_MS_PRINCIPAIS + T_RECONF_MS_INTERMEDIARIOS))
TROCAM = ("sempre", "sma_contagem", "sma_sombra") + CENTRAIS_JUSTOS + ("central_informado",)   # em cada duração
FIXAS = ("nunca", "mais_seguro_fixo", "fixo_barato")               # não trocam: uma vez só, como referência
# contra quem cada Trigger é classificado; "central_justo" = o da mesma variante do Trigger
COMPARADAS = ("fixo_barato", "mais_seguro_fixo", "central_justo", "central_informado")
NOME_COMPARADA = {"fixo_barato": "fixo barato (A0 + B1)", "mais_seguro_fixo": "mais seguro fixo (A2 + B1)",
                  "central_justo": "central justo da mesma variante",
                  "central_informado": "central informado (referência ideal)"}


def _referencia(contra: str, trigger: str) -> str:
    return justo_de(trigger) if contra == "central_justo" else contra


def bloco_troca(catalogos, cat, banco, sementes, nivel: int, t_reconf_ms=T_RECONF_MS) -> list[dict]:
    """Duração da troca × política. Nível 1: CPA real, ameaça contínua, até 4.950 cifragens. Nível 2: até
    100.000 cifragens, ameaça contínua e intermitente. As políticas que trocam rodam em cada duração; as fixas
    rodam uma vez (com a duração padrão, que elas não usam: ver test_politicas_fixas_nao_dependem_da_duracao)."""
    ataque, passos = ("cpa", PASSOS_CURTO) if nivel == 1 else ("limite", PASSOS_LONGO)
    ameacas = ("continua",) if nivel == 1 else ("continua", "intermitente")
    base = cfg_base(catalogos, ataque, passos)
    pols = politicas_nivel()
    trocam = [p for p in pols if p[0] in TROCAM]
    fixas = [p for p in pols if p[0] in FIXAS]
    c_fixas, c_trocam = [], []
    for am in ameacas:
        for a in ("ingenuo", "normalizador"):
            c0 = replace(base, atacante=a, ameaca=am, t_verif_ms=0.0)
            rot = {"nivel": nivel, "ameaca": am, "atacante": a}
            c_fixas.append(({**rot, "duracao_cifragens": "independe", "passos_troca": "", "t_reconf_ms": ""}, c0))
            for ms in t_reconf_ms:
                c = replace(c0, t_reconf_ms=ms)
                c_trocam.append(({**rot, "duracao_cifragens": duracao_troca(c), "passos_troca": c.passos_reconfig(),
                                  "t_reconf_ms": ms}, c))
    b = banco if nivel == 1 else None
    return (rodar_bloco(f"troca_n{nivel}", c_fixas, cat, b, sementes, fixas) +
            rodar_bloco(f"troca_n{nivel}", c_trocam, cat, b, sementes, trocam))


def _sobrepoe(x: dict, y: dict) -> bool:
    return x["q25"] <= y["q75"] and y["q25"] <= x["q75"]


def _protege_ao_menos(x: dict, y: dict, sobreposicao: bool = True) -> bool:
    """x protege pelo menos tanto quanto y: mediana de cifragens até a chave ≥ (ou faixas q25–q75 que se
    sobrepõem = empate) e fração de comprometidos ≤."""
    med = x["mediana_cifragens"] >= y["mediana_cifragens"] or (sobreposicao and _sobrepoe(x, y))
    return med and x["frac_comprometido"] <= y["frac_comprometido"] + 1e-12


def classificar(sma: dict, p: dict, sobreposicao: bool = True) -> str:
    """Compara um Trigger do SMA com a política P (linhas de resumir):
    compensa = o SMA protege pelo menos tanto quanto P e gasta menos corrente;
    perde    = P protege pelo menos tanto quanto o SMA e gasta igual ou menos;
    troca    = o SMA protege mais e gasta mais, ou protege menos e gasta menos;
    misto    = a proteção não se ordena (mediana melhor e fração de comprometidos pior, ou o contrário).
    A energia das trocas não entra na corrente."""
    s_ge = _protege_ao_menos(sma, p, sobreposicao)
    p_ge = _protege_ao_menos(p, sma, sobreposicao)
    cs, cp = sma["corrente_media"], p["corrente_media"]
    if s_ge and cs < cp:
        return "compensa"
    if p_ge and cp <= cs:
        return "perde"
    if s_ge or p_ge:
        return "troca"
    return "misto"


def classe(sma: dict, p: dict, contra: str, sobreposicao: bool = True) -> str:
    """classificar, mais a classe "igual": contra um dos centrais (que começam na mesma configuração do SMA), se as
    trocas foram as mesmas, nos mesmos passos, em todas as sementes, o resultado é o mesmo e só as mensagens mudam.
    Pelo critério, resultado idêntico daria "perde" (a outra protege tanto e gasta igual)."""
    if contra in ("central_justo", "central_informado") and sma.get("shas") and sma.get("shas") == p.get("shas") \
            and all(sma["shas"]):
        return "igual"
    return classificar(sma, p, sobreposicao)


def _rotulo_duracao(r: dict) -> str:
    if r["duracao_cifragens"] == "independe":
        return "independe"
    ms = f"{float(r['t_reconf_ms']):g}".replace(".", ",")
    return f"{int(r['duracao_cifragens'])} ({ms} ms)"


def _ordem_troca(r: dict) -> tuple:
    d = -1 if r["duracao_cifragens"] == "independe" else int(r["duracao_cifragens"])
    ordem_pol = list(FIXAS) + list(TROCAM)
    return (("continua", "intermitente").index(r["ameaca"]), ("ingenuo", "normalizador").index(r["atacante"]), d,
            ordem_pol.index(r["politica"]))


def resumo_troca(linhas: list[dict]) -> list[dict]:
    return sorted(resumir(linhas, ["nivel", "ameaca", "atacante", "duracao_cifragens", "t_reconf_ms", "politica"]),
                  key=_ordem_troca)


def classificacoes_troca(res: list[dict]) -> list[dict]:
    """Uma linha por (ameaça, atacante, duração, Trigger, P): classe e se a sobreposição q25–q75 a decidiu. P é o
    fixo barato, o mais seguro fixo, o central justo da mesma variante do Trigger ("central_justo") e o central
    informado (referência ideal)."""
    por = {(r["ameaca"], r["atacante"], r["duracao_cifragens"], r["politica"]): r for r in res}
    out = []
    for r in res:
        if r["politica"] not in ("sma_contagem", "sma_sombra"):
            continue
        am, at, d = r["ameaca"], r["atacante"], r["duracao_cifragens"]
        for pn in COMPARADAS:
            ref = _referencia(pn, r["politica"])
            p = por[(am, at, "independe" if ref in FIXAS else d, ref)]
            c, c_estrita = classe(r, p, pn), classe(r, p, pn, sobreposicao=False)
            out.append({"ameaca": am, "atacante": at, "duracao_cifragens": d, "t_reconf_ms": r["t_reconf_ms"],
                        "trigger": r["politica"], "contra": pn, "classe": c, "sobreposicao_decidiu": c != c_estrita,
                        "classe_sem_sobreposicao": c_estrita})
    return out


def tabela_troca_md(linhas: list[dict], nivel: int) -> str:
    res = resumo_troca(linhas)
    hz = "CPA real, até 4.950 cifragens" if nivel == 1 else "modelo-limite, até 100.000 cifragens"
    ast = " (*)" if nivel == 2 else ""
    out = [f"### Duração da troca, nível {nivel} ({hz})", "",
           "Duração de uma troca em cifragens = (t_verif + t_reconf) × taxa, arredondada para cima em passos de 50 "
           "cifragens; aqui t_verif = 0 e taxa = 10.000 cifragens/s (as duas são suposições), e os ms entre "
           "parênteses são o t_reconf. A mesma duração sai de outras combinações (38 ms a ≈ 1.300 cifragens/s "
           "também dá 1 passo de 50 cifragens). Pontos principais: 50, 100, 200, 400 e 850 cifragens; os de 250, 300, "
           "500 e 650 foram acrescentados porque a classificação do SMA contra as referências fixas virou entre 200 e "
           "400 e entre 400 e 850 (ficam em volta do limite da A1, 300, e do da A0 e da B0, 600). As políticas fixas não "
           "trocam e não dependem da duração: aparecem uma vez, como referência (\"independe\"). O central justo de "
           "cada variante tem a informação do SMA dessa variante; o central informado tem informação completa.", "",
           "| ameaça | atacante | duração da troca (cifragens) | política | mediana (q25–q75) cifragens até a chave | "
           "comprometidos | trocas (média) | corrente média (mA) |", "|---|---|---|---|---|---|---|---|"]
    for r in res:
        nome = r["politica"] + (ast if r["politica"] == "mais_seguro_fixo" else "")
        out.append(f"| {r['ameaca']} | {r['atacante']} | {_rotulo_duracao(r)} | {nome} | "
                   f"{r['mediana_cifragens']:.0f} ({r['q25']:.0f}–{r['q75']:.0f}) | {100 * r['frac_comprometido']:.0f}% | "
                   f"{r['trocas_media']:.1f} | {r['corrente_media']:.1f} |")
    if nivel == 2:
        out += ["", "(*) No nível 2, o mais_seguro_fixo (A2 + B1) nunca quebrou nos dados medidos; o juiz usa para ele a "
                    "SUPOSIÇÃO pessimista (maior vazamento compatível), ver a calibração."]
    return "\n".join(out) + "\n"


def _texto_duracoes(ds: list[int], todas: list[int]) -> str:
    if not ds:
        return "em nenhuma das durações testadas"
    if ds == todas[:len(ds)]:
        return f"quando a troca leva até {ds[-1]} cifragens"
    nomes = [str(d) for d in ds]
    lista = nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]
    return f"só quando a troca leva {lista} cifragens"


CLASSES = ("igual", "compensa", "perde", "troca", "misto")


def conclusao_troca_md(por_nivel: dict) -> str:
    """Em que durações cada Trigger compensa contra cada referência, nos três cenários de cada atacante (nível 1
    contínua; nível 2 contínua e intermitente), e a contagem das classes contra o central justo e o informado.
    por_nivel: {nivel: linhas do bloco troca}."""
    todas = [dict(c, nivel=n) for n, ls in por_nivel.items() for c in classificacoes_troca(resumo_troca(ls))]
    duracoes = sorted({int(c["duracao_cifragens"]) for c in todas})
    out = ["### Em que condições o SMA compensa (duração da troca)", "",
           "Gerado das tabelas acima. \"Nos três cenários\" = nível 1 (ameaça contínua) e nível 2 (contínua e "
           "intermitente), com o mesmo atacante. Compensar = proteger pelo menos tanto e gastar menos corrente. "
           "† = em pelo menos um cenário dessa duração, o \"compensa\" veio da sobreposição das faixas q25–q75 "
           "(empate de mediana). A energia das trocas e as mensagens não entram; o número de trocas está nas tabelas "
           "de duração. Central justo = o da mesma variante do Trigger.", "",
           "| contra | atacante | Trigger | durações em que compensa nos três cenários | em pelo menos um cenário |",
           "|---|---|---|---|---|"]
    frases = []
    for p in COMPARADAS:
        partes = []
        for at in ("ingenuo", "normalizador"):
            textos = {}
            for tg in ("sma_contagem", "sma_sombra"):
                cs = [c for c in todas if c["contra"] == p and c["atacante"] == at and c["trigger"] == tg]
                por_d: dict = {}
                pela_faixa: set = set()       # durações em que a sobreposição q25–q75 deu o "compensa"
                for c in cs:
                    d = int(c["duracao_cifragens"])
                    por_d.setdefault(d, []).append(c["classe"] == "compensa")
                    if c["classe"] == "compensa" and c["sobreposicao_decidiu"]:
                        pela_faixa.add(d)
                em_todos = [d for d in duracoes if por_d.get(d) and all(por_d[d])]
                em_algum = [d for d in duracoes if por_d.get(d) and any(por_d[d])]

                def marca(ds):
                    return ", ".join(f"{d}{'†' if d in pela_faixa else ''}" for d in ds) or "—"
                out.append(f"| {p} | {at} | {tg.replace('sma_', '')} | {marca(em_todos)} | {marca(em_algum)} |")
                textos[tg] = _texto_duracoes(em_todos, duracoes)
            if textos["sma_contagem"] == textos["sma_sombra"]:
                partes.append(f"contra o atacante {at}, {textos['sma_contagem']} (os dois Triggers)")
            else:
                partes.append(f"contra o atacante {at}, {textos['sma_contagem']} (contagem) e "
                              f"{textos['sma_sombra'].replace('quando a troca leva ', '')} (sombra)")
        frases.append(f"- Em relação ao **{NOME_COMPARADA[p]}**, o SMA compensa na corrente " + "; ".join(partes) + ".")
    out += ["", "Nos três cenários:", ""] + frases
    out += ["", "Classes contra os dois centrais, somadas nos três cenários e nas durações (uma célula = cenário × "
                "duração; † não muda a contagem, só a marca nas tabelas por nível):", "",
            "| contra | atacante | Trigger | " + " | ".join(CLASSES) + " |", "|---|---|---|" + "---|" * len(CLASSES)]
    for p in ("central_justo", "central_informado"):
        for at in ("ingenuo", "normalizador"):
            for tg in ("sma_contagem", "sma_sombra"):
                cs = [c["classe"] for c in todas if c["contra"] == p and c["atacante"] == at and c["trigger"] == tg]
                out.append(f"| {p} | {at} | {tg.replace('sma_', '')} | " + " | ".join(str(cs.count(k)) for k in CLASSES)
                           + " |")
    return "\n".join(out) + "\n"


def tabela_compensa_md(linhas: list[dict], nivel: int) -> str:
    cl = classificacoes_troca(resumo_troca(linhas))
    ig = iguais_ao_sma(linhas, ["ameaca", "atacante", "duracao_cifragens"])
    out = [f"### O SMA compensa? Nível {nivel}, por duração da troca", "",
           "Cada Trigger contra o fixo_barato, o mais_seguro_fixo, o central justo da mesma variante (mesma informação, "
           "decisão centralizada) e o central informado (informação completa: referência ideal), os dois centrais na "
           "mesma duração. **compensa**: o SMA protege pelo menos tanto (mediana de cifragens até a chave maior ou igual "
           "e fração de comprometidos menor ou igual) e gasta menos corrente; **perde**: a outra política protege pelo "
           "menos tanto e gasta igual ou menos; **troca**: o SMA protege mais e gasta mais, ou protege menos e gasta "
           "menos; **misto**: a proteção não se ordena. Empate de mediana quando as faixas q25–q75 se sobrepõem; † = essa "
           "regra decidiu a classe (sem ela, a classe entre colchetes); **igual** (só contra os centrais): as mesmas "
           "trocas, nos mesmos passos, em todas as sementes, então o mesmo resultado, e só as mensagens mudam. A "
           "energia das trocas e as mensagens não entram; o número de trocas está na tabela acima. \"Decisões "
           "iguais\" = sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA "
           "da mesma variante."
           + (" (*) suposição pessimista no mais_seguro_fixo." if nivel == 2 else ""),
           "", "| ameaça | atacante | duração da troca (cifragens) | Trigger | × fixo_barato | × mais_seguro_fixo"
           + ("*" if nivel == 2 else "") + " | × central justo | × central informado (ideal) | decisões iguais ao "
           "central justo |", "|---|---|---|---|---|---|---|---|---|"]
    grupos: dict = {}
    for c in cl:
        grupos.setdefault((c["ameaca"], c["atacante"], c["duracao_cifragens"], c["t_reconf_ms"], c["trigger"]), {})[c["contra"]] = c
    for (am, at, d, ms, tg), cs in grupos.items():
        celulas = [cs[p]["classe"] + (f" † [{cs[p]['classe_sem_sobreposicao']}]" if cs[p]["sobreposicao_decidiu"] else "")
                   for p in COMPARADAS]
        rot = _rotulo_duracao({"duracao_cifragens": d, "t_reconf_ms": ms})
        k, n = ig.get((am, at, d, tg.replace("sma_", "")), (0, 0))
        out.append(f"| {am} | {at} | {rot} | {tg.replace('sma_', '')} | " + " | ".join(celulas) + f" | {k}/{n} |")
    return "\n".join(out) + "\n"


# ============================================================================ relatório
def tabela_md(res: list[dict], linhas_k: list[str], titulo: str, extra: dict | None = None) -> str:
    cab = linhas_k + ["mediana (q25–q75) cifragens até a chave", "comprometidos", "trocas (média)",
                      "desnecessárias (média)", "corrente média (mA)"]
    if extra:
        cab.append(extra["titulo"])
    out = [f"### {titulo}", "", "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    for r in res:
        linha = ("| " + " | ".join(str(r[k]) for k in linhas_k) +
                 f" | {r['mediana_cifragens']:.0f} ({r['q25']:.0f}–{r['q75']:.0f}) | "
                 f"{100 * r['frac_comprometido']:.0f}% | {r['trocas_media']:.1f} | {r['desnecessarias_media']:.1f} | "
                 f"{r['corrente_media']:.1f} |")
        if extra:
            linha += f" {extra['valores'][tuple(r[k] for k in linhas_k)]:.0f} |"
        out.append(linha)
    return "\n".join(out) + "\n"


def tabela_qp3(q3: list[dict]) -> str:
    chaves = ["N", "ameaca", "atacante", "politica"]
    res = resumir(q3, chaves)
    msgs: dict = {}
    for l in q3:
        msgs.setdefault(tuple(l[k] for k in chaves), []).append(float(l["mensagens_total"] or 0))
    return tabela_md(res, chaves, "QP3 (nível 2, até 100.000 cifragens): SMA × central justo × central informado",
                     {"titulo": "mensagens (média)", "valores": {k: float(np.mean(v)) for k, v in msgs.items()}})


def iguais_md(linhas: list[dict], chaves: list[str], titulo: str) -> str:
    """Uma linha com as sementes em que o central justo decidiu exatamente como o SMA da mesma variante."""
    ig = iguais_ao_sma(linhas, chaves)
    partes = [f"{', '.join(str(x) for x in g[:-1])}, {g[-1]}: {k}/{n}" for g, (k, n) in ig.items()]
    return (f"{titulo}: sementes em que o central justo fez exatamente as mesmas trocas, nos mesmos passos, que o SMA "
            f"da mesma variante: " + "; ".join(partes) + ".\n")


def qp3_efeitos_md(q3: list[dict]) -> str:
    """Separa as duas diferenças da QP3: SMA × central justo (organização, com a mesma informação) e central justo ×
    central informado (informação, com a mesma organização centralizada)."""
    chaves = ["N", "ameaca", "atacante", "politica"]
    res = {tuple(r[k] for k in chaves): r for r in resumir(q3, chaves)}
    msgs: dict = {}
    for l in q3:
        msgs.setdefault(tuple(l[k] for k in chaves), []).append(float(l["mensagens_total"] or 0))
    ig = iguais_ao_sma(q3, ["N", "ameaca", "atacante"])

    def f(r):
        return f"{r['mediana_cifragens']:.0f} ({100 * r['frac_comprometido']:.0f}%, {r['corrente_media']:.0f} mA)"

    out = ["### QP3: efeito da organização e efeito da informação", "",
           "Organização: cada Trigger do SMA contra o central justo da mesma variante (a mesma informação; a decisão "
           "distribuída em três agentes ou centralizada em um). Informação: o central justo contra o central informado "
           "(a mesma decisão centralizada; o informado sabe se a ameaça está ativa, a composição dos traços do atacante "
           "e o rho de cada combinação). A classe é a do critério da QP1, do ponto de vista do primeiro: **compensa** = "
           "protege pelo menos tanto e gasta menos corrente; **perde** = o segundo protege pelo menos tanto e gasta igual "
           "ou menos; **troca** e **misto** como na QP1; **igual** = as mesmas trocas, nos mesmos passos, em todas as "
           "sementes (centralizar não muda a decisão, só as mensagens). Cada célula: mediana de cifragens até a chave "
           "(comprometidos, corrente). Mensagens: média por execução (o central é um decisor só e não troca mensagens).",
           "",
           "| N | ameaça | atacante | variante | SMA | central justo | organização (SMA × justo) | decisões iguais | "
           "mensagens SMA / justo | central informado | informação (justo × informado) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    Ns = sorted({k[0] for k in res}, key=int)
    for N in Ns:
        for am in ("continua", "intermitente"):
            for at in ("ingenuo", "normalizador"):
                ci = res.get((N, am, at, "central_informado"))
                for var in ("contagem", "sombra"):
                    sm, cj = res.get((N, am, at, f"sma_{var}")), res.get((N, am, at, f"central_justo_{var}"))
                    if sm is None or cj is None or ci is None:
                        continue
                    k, n = ig.get((N, am, at, var), (0, 0))
                    ms = np.mean(msgs[(N, am, at, f"sma_{var}")])
                    mj = np.mean(msgs[(N, am, at, f"central_justo_{var}")])
                    out.append(f"| {N} | {am} | {at} | {var} | {f(sm)} | {f(cj)} | {classe(sm, cj, 'central_justo')} | "
                               f"{k}/{n} | {ms:.0f} / {mj:.0f} | {f(ci)} | {classe(cj, ci, 'central_informado')} |")
    return "\n".join(out) + "\n"


def validacao_md(n1: list[dict], val: list[dict]) -> str:
    r1 = {(r["atacante"], r["politica"]): r for r in resumir(n1, ["atacante", "politica"])}
    r2 = {(r["atacante"], r["politica"]): r for r in resumir(val, ["atacante", "politica"])}
    out = ["### Validação do modelo-limite (mesmos cenários curtos, mesmas sementes)", "",
           "| atacante | política | nível 1 (CPA real): mediana / comprometidos | nível 2 (limite): mediana / comprometidos |",
           "|---|---|---|---|"]
    dif, acordo = [], []
    for k in r1:
        if k in r2:
            a, b = r1[k], r2[k]
            out.append(f"| {k[0]} | {k[1]} | {a['mediana_cifragens']:.0f} / {100 * a['frac_comprometido']:.0f}% | "
                       f"{b['mediana_cifragens']:.0f} / {100 * b['frac_comprometido']:.0f}% |")
            dif.append(abs(math.log(b["mediana_cifragens"] / a["mediana_cifragens"])))
            acordo.append(abs(a["frac_comprometido"] - b["frac_comprometido"]))
    out.append("")
    out.append(f"Diferença média das medianas: {100 * (math.exp(np.mean(dif)) - 1):.0f}% "
               f"(média de |log da razão| = {np.mean(dif):.3f}); diferença média da fração comprometida: "
               f"{100 * np.mean(acordo):.0f} pontos percentuais. A comparação é por célula (política × atacante): "
               "o modelo-limite não reproduz a sorte de cada ordem de cifragens.")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dados", default="2026", choices=["2025", "2026"])
    ap.add_argument("--calibrar", action="store_true")
    ap.add_argument("--sementes", type=int, default=30)
    ap.add_argument("--blocos", default="n1,validacao,qp2,n2,troca,qp3,pesos,verif")
    ap.add_argument("--t-reconf-ms", default=",".join(f"{x:g}" for x in T_RECONF_MS),
                    help="bloco troca: t_reconf em ms, separados por vírgula")
    ap.add_argument("--de-csv", action="store_true",
                    help="não roda: refaz o resumo.md a partir dos CSV já gravados dos blocos pedidos")
    args = ap.parse_args(argv)
    banco, catalogos, configs = conjunto(args.dados)
    banco.H
    cat = carregar_catalogo()
    if args.calibrar:
        t = time.time()
        cal = calibrar(banco, configs, args.sementes)
        cal["dados"] = args.dados
        gravar_calibracao(cal, args.dados)
        print(json.dumps({k: v for k, v in cal.items() if k not in ("por_config", "juiz")}, ensure_ascii=False, indent=1))
        for c, v in cal["por_config"].items():
            print(f"  {c}: {v}")
        j = cal["juiz"]
        print(f"juiz: ruido={j['ruido']} sigma_log={j['sigma_log']} u_mediana={j['u_mediana']} u_q10={j['u_q10']}")
        for c, v in j["por_config"].items():
            hs = " | ".join(f"{h} {v[h]['quebras']} med {v[h]['mediana']:.0f} rho_ef(pior byte) {min(j['rho_ef'][c][i]):.4f}"
                            for i, h in enumerate(HIPOTESES))
            cf = v["conferencia"]
            print(f"  {c}: {hs} || chave inteira: CPA real {cf['mediana_chave_inteira_cpa_real']} "
                  f"({cf['quebras_cpa_real']}), juiz {cf['previsao_do_juiz']:.0f} ({cf['juiz_quebra_ate_o_fim']} até o fim)")
        print(f"({time.time() - t:.0f} s)")
        return 0
    blocos = args.blocos.split(",")
    pasta = SAIDA / args.dados
    pasta.mkdir(parents=True, exist_ok=True)
    titulo = "Vivado 2026.2, setores A e B" if args.dados == "2026" else "Vivado 2025.2, circuito inteiro"
    md = [f"# Avaliação em dois níveis ({titulo})", "",
          "Gerado por `python -m sma_fpga.niveis`. Tudo é simulação (potência estimada pelo Vivado). "
          "Métrica: cifragens até o atacante ter a chave inteira (censurada no fim do horizonte); custo: trocas.",
          f"Sementes por célula: {args.sementes}. Calibração: `dados/calibracao_{args.dados}.json`.", "",
          "Corrente média (mA): média, ao longo do cenário (até a chave ou o fim), da corrente da configuração "
          "ativa nas janelas 1 e 11 (estimativa do Vivado; a energia da própria reconfiguração não entra). É o "
          "único custo de operação que muda com o módulo ativo. A área não diferencia as políticas: com "
          "reconfiguração parcial (DFX), a região de cada setor tem tamanho fixo e precisa caber o maior módulo do "
          "catálogo (AMD UG909, \"Create a Floorplan for the Reconfigurable Region\"), e o SMA ainda paga o "
          "controlador da ICAP e o armazenamento dos bitstreams; fixar o módulo mais resistente não precisa de "
          "nada disso.", ""]
    t0 = time.time()

    def obter(nome_csv: str, rodar) -> list[dict]:
        """Roda o bloco e grava o CSV, ou (--de-csv) lê o CSV já gravado."""
        if args.de_csv:
            with open(pasta / nome_csv, encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        linhas = rodar()
        gravar_csv(linhas, pasta / nome_csv)
        return linhas

    n1 = None
    if "n1" in blocos:
        n1 = obter("n1.csv", lambda: bloco_n1(catalogos, cat, banco, args.sementes))
        md.append(tabela_md(resumir(n1, ["atacante", "politica"]), ["atacante", "politica"],
                            "Nível 1 (CPA real, ameaça contínua, até 4.950 cifragens): QP1"))
        md.append(iguais_md(n1, ["atacante"], "Nível 1"))
        print(f"n1 ok ({time.time() - t0:.0f} s)")
    if "validacao" in blocos:
        val = obter("validacao.csv", lambda: bloco_validacao(catalogos, cat, args.sementes))
        if n1 is not None:
            md.append(validacao_md(n1, val))
        print(f"validacao ok ({time.time() - t0:.0f} s)")
    if "qp2" in blocos:
        for nivel in (1, 2):
            q = obter(f"qp2_n{nivel}.csv", lambda: bloco_qp2(catalogos, cat, banco, args.sementes, nivel))
            hz = " (até 4.950 cifragens)" if nivel == 1 else " (até 100.000 cifragens)"
            md.append(tabela_md(resumir(q, ["catalogo", "atacante", "politica"]), ["catalogo", "atacante", "politica"],
                                f"QP2, nível {nivel}: módulos realmente diferentes por setor{hz}"))
            print(f"qp2 n{nivel} ok ({time.time() - t0:.0f} s)")
    if "n2" in blocos:
        n2 = obter("n2.csv", lambda: bloco_n2(catalogos, cat, args.sementes))
        md.append(tabela_md(resumir(n2, ["ameaca", "atacante", "politica"]), ["ameaca", "atacante", "politica"],
                            "Nível 2 (modelo-limite, até 100.000 cifragens): QP1"))
        md.append(iguais_md(n2, ["ameaca", "atacante"], "Nível 2"))
        print(f"n2 ok ({time.time() - t0:.0f} s)")
    if "troca" in blocos:
        tms = tuple(float(x) for x in args.t_reconf_ms.split(","))
        por_nivel = {}
        for nivel in (1, 2):
            tr = obter(f"troca_n{nivel}.csv", lambda: bloco_troca(catalogos, cat, banco, args.sementes, nivel, tms))
            md.append(tabela_troca_md(tr, nivel))
            md.append(tabela_compensa_md(tr, nivel))
            por_nivel[nivel] = tr
            print(f"troca n{nivel} ok ({time.time() - t0:.0f} s)")
        md.append(conclusao_troca_md(por_nivel))
    if "qp3" in blocos:
        q3 = obter("qp3.csv", lambda: bloco_qp3(catalogos, cat, args.sementes))
        md.append(tabela_qp3(q3))
        md.append(qp3_efeitos_md(q3))
        print(f"qp3 ok ({time.time() - t0:.0f} s)")
    if "pesos" in blocos:
        pe = obter("pesos.csv", lambda: bloco_pesos(catalogos, cat, args.sementes))
        md.append(tabela_md(resumir(pe, ["w3", "atacante", "politica"]), ["w3", "atacante", "politica"],
                            "Peso do custo de operação (corrente relativa à base) na utilidade do Setor "
                            "(w3, suposição), nível 2"))
        print(f"pesos ok ({time.time() - t0:.0f} s)")
    if "verif" in blocos:
        ve = obter("verif.csv", lambda: bloco_verif(catalogos, cat, args.sementes))
        md.append(tabela_md(resumir(ve, ["t_verif_ms", "atacante", "politica"]), ["t_verif_ms", "atacante", "politica"],
                            "Módulos autenticados: tempo de verificação da etiqueta (suposição), nível 2"))
        print(f"verif ok ({time.time() - t0:.0f} s)")
    (pasta / "resumo.md").write_text("\n".join(md), encoding="utf-8")
    print(f"resumo em {pasta / 'resumo.md'} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
