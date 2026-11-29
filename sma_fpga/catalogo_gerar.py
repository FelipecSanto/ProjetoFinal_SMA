"""Gera dados/catalogo.csv a partir dos traços de potência do Vivado (QP2).

Recalcula, para cada variante (módulo) e hipótese de vazamento, a correlação do
palpite certo (rho) e o TTD90 (menor N da grade com >= 90% de sucesso da chave
inteira), com o mesmo método de `analyze_overnight.py` do Jean (mesma semente,
mesma grade, mesma ordem de variantes e hipóteses), e confere com os números
publicados em `results_overnight_jean.json`.

Uso:  python -m sma_fpga.catalogo_gerar [--rapido]

Origem de cada coluna (coluna `origem_*` no CSV):
  - medido_simulacao : estimativa de potência do Vivado 2025.2 + CPA (nada medido em placa)
  - relatorio_vivado : utilization.rpt / power_vectorless.rpt (Vivado 2025.2)
  - projecao         : tamanho do bitstream / taxas de ICAP da literatura (RELATORIO_DFX.md §3.4)
  - suposicao        : escolha de modelagem, sem dado medido
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

from .externo.aes_target import HW, INV_SBOX, SBOX, SR_SRC, encrypt_states, hex_to_bytes, key_expansion

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados" / "vivado_2025_2"
SAIDA = RAIZ / "dados" / "catalogo.csv"

KEY = hex_to_bytes("000102030405060708090a0b0c0d0e0f")   # chave fixa dos testes do Jean
G = np.arange(256, dtype=np.uint8)
GRID = [100, 200, 400, 800, 1600, 3200, 5000, 8000]           # mesma grade do Jean
BOOT = 20                                                      # mesmas repetições do Jean
SEMENTE = 7                                                    # mesma semente do Jean
VARIANTES = ["base", "explore", "quick", "nobram"]             # ordem de variants.conf (aggressive falhou)
HIPOTESES = ["reg_load", "sbox_load", "reg_last", "sbox_last"]

# Reconfiguração: só existe o bloco de bancada do DFX (RELATORIO_DFX.md §3.3 e §3.4).
BITSTREAM_BYTES = 383_476          # parcial do bloco de bancada, NÃO do AES
T_RECONF_MS = {"min": 0.96, "central": 38.0, "max": 83.0}   # 400, 10 e 4,6 MB/s (projeção)


def carregar_potencia(caminho: Path, janela: int, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Corrente dinâmica Vccint (A) por cifragem, numa janela; NaN onde falta."""
    p = np.full(n, np.nan)
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["win"]) == janela and int(r["enc"]) < n:
                p[int(r["enc"])] = float(r["vccint_dyn_A"])
    return p, ~np.isnan(p)


def hipoteses(pts: np.ndarray, ct: np.ndarray) -> dict:
    """{nome: (janela, chave verdadeira, função byte -> matriz (N, 256))}, como no Jean."""
    k0 = KEY
    k10 = key_expansion(KEY)[10]
    return {
        "reg_load": (1, k0, lambda p: HW[pts[:, p][:, None] ^ G[None, :]]),
        "sbox_load": (1, k0, lambda p: HW[SBOX[pts[:, p][:, None] ^ G[None, :]] ^ 0x63]),
        "reg_last": (11, k10, lambda p: HW[INV_SBOX[ct[:, p][:, None] ^ G[None, :]] ^ ct[:, SR_SRC[p]][:, None]]),
        "sbox_last": (11, k10, lambda p: HW[(ct[:, p][:, None] ^ G[None, :]) ^ SBOX[ct[:, SR_SRC[p]]][:, None]]),
    }


def corr_colunas(h: np.ndarray, y: np.ndarray) -> np.ndarray:
    h = h.astype(np.float64)
    h -= h.mean(0)
    yy = y - y.mean()
    return (h.T @ yy) / (np.sqrt((h ** 2).sum(0) * (yy ** 2).sum()) + 1e-18)


def atacar(hs: list, y: np.ndarray, idx: np.ndarray) -> np.ndarray:
    return np.array([corr_colunas(hs[p][idx], y[idx]).argmax() for p in range(16)])


def n_de_rho(rho: float, z: float = 3.719) -> float:
    rho = max(min(rho, 0.999), 1e-6)
    return 3 + 8 * (z / np.log((1 + rho) / (1 - rho))) ** 2


def rho_de_n(n: float, z: float = 3.719) -> float:
    """Inversa de n_de_rho: o rho que daria n traços pela fórmula do Jean."""
    if n <= 3:
        return 0.999
    return float(np.tanh(z / np.sqrt((n - 3) / 8) / 2))


def ler_area(var: str) -> dict:
    """LUTs, FFs e BRAM do utilization.rpt; potência total do power_vectorless.rpt."""
    util = (DADOS / var / "utilization.rpt").read_text(encoding="utf-8", errors="replace")
    pot = (DADOS / var / "power_vectorless.rpt").read_text(encoding="utf-8", errors="replace")

    def campo(txt, rotulo):
        m = re.search(r"\|\s*" + re.escape(rotulo) + r"\s*\|\s*([\d.]+)", txt)
        return float(m.group(1)) if m else float("nan")

    return {
        "luts": int(campo(util, "Slice LUTs")),
        "ffs": int(campo(util, "Slice Registers")),
        "bram_tiles": campo(util, "Block RAM Tile"),
        "potencia_vectorless_W": campo(pot, "Total On-Chip Power (W)"),
    }


def analisar(n: int = 5000, grade: list[int] | None = None, boot: int = BOOT) -> dict:
    """Recalcula rho e TTD90 por variante e hipótese (método e semente do Jean)."""
    grade = grade or GRID
    pts = np.array([hex_to_bytes(l.strip()) for l in open(DADOS / "base" / "pts.hex") if l.strip()])
    for v in VARIANTES:  # todas as variantes usam os mesmos textos claros
        outros = np.array([hex_to_bytes(l.strip()) for l in open(DADOS / v / "pts.hex") if l.strip()])
        if not np.array_equal(outros, pts):
            raise ValueError(f"pts.hex de {v} difere do da base")
    ct = encrypt_states(pts, KEY)[:, 10]
    hip = hipoteses(pts, ct)
    rng = np.random.default_rng(SEMENTE)
    res: dict = {}
    for v in VARIANTES:
        res[v] = {}
        caminho = DADOS / v / "power.csv"
        for nome in HIPOTESES:
            janela, verdade, fn = hip[nome]
            y, ok = carregar_potencia(caminho, janela, n)
            idx = np.where(ok)[0]
            hs = [fn(p) for p in range(16)]
            yy = y.copy()
            yy[~ok] = 0
            rho = np.array([corr_colunas(hs[p][idx], yy[idx])[verdade[p]] for p in range(16)])
            curva = {}
            for g in grade:
                if g > len(idx):
                    continue
                subs = [idx] if g == len(idx) else [rng.choice(idx, g, replace=False) for _ in range(boot)]
                cheia = sum(int((atacar(hs, yy, s) == verdade).all()) for s in subs)
                curva[g] = cheia / len(subs)
            ttd = next((g for g, f in curva.items() if f >= 0.9), None)
            res[v][nome] = {"rho_medio": float(rho.mean()), "ttd90": ttd,
                            "n_est": float(n_de_rho(rho.mean())), "curva": curva}
        for janela in (1, 11):
            y, ok = carregar_potencia(caminho, janela, n)
            res[v][f"stat_{janela}"] = {"media_mA": float(np.nanmean(y) * 1e3), "desvio_uA": float(np.nanstd(y) * 1e6)}
    # correlação entre os traços de cada variante e os da base (mesmas cifragens)
    for janela in (1, 11):
        yb, okb = carregar_potencia(DADOS / "base" / "power.csv", janela, n)
        for v in VARIANTES:
            yv, okv = carregar_potencia(DADOS / v / "power.csv", janela, n)
            ok = okb & okv
            res[v][f"corr_base_{janela}"] = float(np.corrcoef(yb[ok], yv[ok])[0, 1])
    return res


def conferir(res: dict, publicado: dict) -> list[str]:
    """Compara com results_overnight_jean.json; devolve a lista de divergências."""
    div = []
    for v in VARIANTES:
        for h in HIPOTESES:
            pub = publicado["resultados"][v][h]
            meu = res[v][h]
            if abs(pub["rho_medio"] - meu["rho_medio"]) > 1e-6:
                div.append(f"{v}/{h}: rho {meu['rho_medio']:.6f} != publicado {pub['rho_medio']:.6f}")
            if pub["TTD90"] != meu["ttd90"]:
                div.append(f"{v}/{h}: TTD90 {meu['ttd90']} != publicado {pub['TTD90']}")
    return div


def limites_cpa(sementes: int = 30) -> dict:
    """Quantil de 10% e mediana das cifragens até a chave inteira (CPA real do Jean, módulo fixo, 30 ordens
    das cifragens). É o limite que os Triggers usam nos níveis 1 e 2 (o TTD90 pede 90% de acerto e fica
    acima da primeira quebra)."""
    from .niveis import primeira_quebra, quantil_censurado
    from .tracos import BancoTracos
    banco = BancoTracos(DADOS, VARIANTES)
    banco.H
    out = {}
    for v in VARIANTES:
        ns = [primeira_quebra(banco, v, s)[0] for s in range(sementes)]
        out[v] = {"q10": quantil_censurado(ns, .1) or 0.0, "mediana": quantil_censurado(ns, .5) or 0.0}
    return out


def montar_linhas(res: dict) -> list[dict]:
    area = {v: ler_area(v) for v in VARIANTES}
    lim_cpa = limites_cpa()
    linhas = []
    for v in VARIANTES:
        r = res[v]
        validas = [(r[h]["ttd90"], h) for h in HIPOTESES if r[h]["ttd90"] is not None]
        ttd, hip = min(validas) if validas else (None, "")
        melhor_rho = max(HIPOTESES, key=lambda h: r[h]["rho_medio"])
        linha = {
            "modulo": v,
            "controle": int(v == "explore"),   # idêntica à base: só controle
            # quick: medida, mas FORA do catálogo dos setores (diretiva de compilação não dá diversidade:
            # mesma hipótese que vaza e traços com correlação 0,92 com a base). Evidência da QP2.
            "fora_do_catalogo": int(v == "quick"),
            "setor": "",
            "limite_tracos": ttd,
            "hipotese_do_limite": hip,
            "n_est_melhor_hipotese": round(r[melhor_rho]["n_est"]),
            "hipotese_rho_max": melhor_rho,
        }
        for h in HIPOTESES:
            linha[f"rho_{h}"] = round(r[h]["rho_medio"], 4)
            linha[f"ttd90_{h}"] = r[h]["ttd90"] if r[h]["ttd90"] is not None else ""
        linha.update(area[v])
        corrente = (r["stat_1"]["media_mA"] + r["stat_11"]["media_mA"]) / 2
        corrente_base = (res["base"]["stat_1"]["media_mA"] + res["base"]["stat_11"]["media_mA"]) / 2
        linha["area_rel"] = round(area[v]["luts"] / area["base"]["luts"], 4)
        # custo de operação = corrente média relativa (no DFX a área reservada é a do maior módulo)
        linha["custo_oper_rel"] = round(corrente / corrente_base, 4)
        linha["corrente_media_mA"] = round(corrente, 3)
        linha["limite_cpa_q10"] = round(lim_cpa[v]["q10"])
        linha["cpa_mediana"] = round(lim_cpa[v]["mediana"])
        linha["corr_tracos_vs_base_j1"] = round(r["corr_base_1"], 4)
        linha["corr_tracos_vs_base_j11"] = round(r["corr_base_11"], 4)
        linha["corrente_media_j1_mA"] = round(r["stat_1"]["media_mA"], 3)
        linha["corrente_desvio_j1_uA"] = round(r["stat_1"]["desvio_uA"], 1)
        linha["bitstream_bytes"] = BITSTREAM_BYTES
        linha["t_reconf_ms_min"] = T_RECONF_MS["min"]
        linha["t_reconf_ms_central"] = T_RECONF_MS["central"]
        linha["t_reconf_ms_max"] = T_RECONF_MS["max"]
        linha["origem_vazamento"] = "medido_simulacao (Vivado 2025.2, potência estimada; 5000 cifragens)"
        linha["origem_area"] = "relatorio_vivado (2025.2)"
        linha["origem_bitstream"] = "suposicao (bloco de bancada do DFX, não o AES; mesmo tamanho para todos)"
        linha["origem_tempo"] = "projecao (bitstream / 400, 10 e 4,6 MB/s da literatura)"
        linha["origem_setor"] = "suposicao (números do circuito inteiro, atribuídos a cada setor)"
        linhas.append(linha)
    return linhas


def correlacao_pares(n: int = 5000) -> list[dict]:
    """Correlação entre os traços de duas variantes nas mesmas cifragens (janelas 1 e 11).

    Mede o quanto os traços de um módulo se parecem com os de outro. Serve para a
    análise de sensibilidade da premissa de invalidação (modo 'correlacao').
    """
    linhas = []
    for janela in (1, 11):
        series = {v: carregar_potencia(DADOS / v / "power.csv", janela, n) for v in VARIANTES}
        for a in VARIANTES:
            for b in VARIANTES:
                ok = series[a][1] & series[b][1]
                r = float(np.corrcoef(series[a][0][ok], series[b][0][ok])[0, 1])
                linhas.append({"janela": janela, "modulo_a": a, "modulo_b": b, "correlacao": round(r, 4)})
    return linhas


def gravar(linhas: list[dict], caminho: Path = SAIDA) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(SAIDA))
    args = ap.parse_args(argv)
    res = analisar()
    publicado = json.load(open(DADOS / "results_overnight_jean.json", encoding="utf-8"))
    div = conferir(res, publicado)
    linhas = montar_linhas(res)
    gravar(linhas, Path(args.saida))
    gravar(correlacao_pares(), Path(args.saida).with_name("correlacao_tracos.csv"))
    print(f"catálogo gravado em {args.saida} (e correlacao_tracos.csv ao lado)")
    for l in linhas:
        print(f"  {l['modulo']:8s} limite={l['limite_tracos']} ({l['hipotese_do_limite']}) "
              f"LUTs={l['luts']} FFs={l['ffs']} corr_vs_base_j1={l['corr_tracos_vs_base_j1']}")
    if div:
        print("DIVERGÊNCIAS com o publicado:")
        for d in div:
            print("  ", d)
        return 1
    print("Conferência: rho e TTD90 iguais aos publicados (results_overnight_jean.json).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
