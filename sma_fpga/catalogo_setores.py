"""Catálogo por setor (QP2) a partir das 9 combinações medidas no Vivado 2026.2.

Setor A = S-boxes (A0 tabela em BRAM, A1 tabela em LUT, A2 corpo composto); setor B = registrador de
estado + AddRoundKey (B0 do Jean, B1 registrador antes da AddRoundKey, B2 ping-pong). Um módulo de um
setor é medido como o AES inteiro com só aquele setor trocado e o outro na base (A_i = a{i}b0,
B_j = a0b{j}). As 9 combinações também vão para dados/combinacoes_2026_2.csv (o nível 1 e o
modelo-limite usam todas).

Para cada configuração: rho do palpite certo por hipótese e TTD90 por hipótese (método do Jean: grade
100..3200, 20 sorteios, semente 7, aqui uma semente nova por configuração), cifragens até a chave pelo
CPA real em 30 ordens (quantil de 10% e mediana), média e desvio da corrente, área (LUTs, FFs, BRAM) e
folga de tempo (WNS). Critério de diversidade (escolha deste trabalho, explicada no README): na ordem
0, 1, 2, um módulo entra no catálogo de uso se a correlação dos seus traços com CADA módulo já aceito do
setor for ≤ 0,80 nas janelas 1 e 11 (base×quick = 0,92); de preferência, com outra hipótese dominante.
Também grava a correlação entre todas as combinações (o acoplamento entre setores aparece ali).

Uso: python -m sma_fpga.catalogo_setores
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import numpy as np

from .catalogo_gerar import (BITSTREAM_BYTES, BOOT, GRID, HIPOTESES, SEMENTE, T_RECONF_MS, atacar, corr_colunas,
                             hipoteses, n_de_rho)
from .tracos import PASTA_2025, PASTA_2026, BancoTracos, estatisticas_configs

RAIZ = Path(__file__).resolve().parent.parent
SAIDA_SETORES = RAIZ / "dados" / "catalogo_setores.csv"
SAIDA_COMBOS = RAIZ / "dados" / "combinacoes_2026_2.csv"
SAIDA_CORR = RAIZ / "dados" / "correlacao_tracos_setores.csv"
SAIDA_COMPARA = RAIZ / "dados" / "comparacao_2025_2026.csv"
LIMIAR_DIVERSIDADE = 0.80
SETORES = {"A": {"A0": "a0b0", "A1": "a1b0", "A2": "a2b0"}, "B": {"B0": "a0b0", "B1": "a0b1", "B2": "a0b2"}}
DESCRICAO = {
    "A0": "S-box em tabela; o Vivado põe em BRAM (só quando o registrador alimenta direto a S-box, isto é, com B0)",
    "A1": "S-box em tabela com -max_bram 0: ROM em LUTs (a 'nobram' do Jean)",
    "A2": "S-box calculada: inversão em GF((2^4)^2), lógica pura, sem tabela",
    "B0": "registrador de estado depois da AddRoundKey (aes_iter.vhd do Jean)",
    "B1": "registrador antes da AddRoundKey: guarda s xor k; carrega pt; a AddRoundKey vira lógica na entrada da S-box",
    "B2": "ping-pong: dois registradores que se alternam; cada um vai de s(r-2) a s(r); mux escolhe o atual",
}


def ttd_por_hipotese(banco: BancoTracos, config: str) -> dict:
    """TTD90 por hipótese com o método do Jean (grade, 20 sorteios, sucesso da chave inteira >= 90%)."""
    rng = np.random.default_rng(SEMENTE)
    hip = hipoteses(banco.pts, banco.ct)
    idx = banco.validas
    out = {}
    for nome in HIPOTESES:
        janela, verdade, fn = hip[nome]
        y = banco.y[config][:, 0 if janela == 1 else 1]
        hs = [fn(p) for p in range(16)]
        curva = {}
        for g in GRID:
            if g > len(idx):
                continue
            subs = [rng.choice(idx, g, replace=False) for _ in range(BOOT)]
            curva[g] = sum(int((atacar(hs, y, s) == verdade).all()) for s in subs) / BOOT
        out[nome] = next((g for g, f in curva.items() if f >= 0.9), None)
    return out


def ler_area(pasta: Path) -> dict:
    util = (pasta / "utilization.rpt").read_text(encoding="utf-8", errors="replace")
    pot = (pasta / "power_vectorless.rpt").read_text(encoding="utf-8", errors="replace")
    tim = (pasta / "timing.rpt").read_text(encoding="utf-8", errors="replace")

    def campo(txt, rotulo):
        m = re.search(r"\|\s*" + re.escape(rotulo) + r"\s*\|\s*([\d.]+)", txt)
        return float(m.group(1)) if m else float("nan")

    wns = re.search(r"WNS\(ns\).*?\n.*?\n\s*(-?[\d.]+)", tim)
    return {"luts": int(campo(util, "Slice LUTs")), "ffs": int(campo(util, "Slice Registers")),
            "bram_tiles": campo(util, "Block RAM Tile"), "f7": int(campo(util, "F7 Muxes")),
            "f8": int(campo(util, "F8 Muxes")), "potencia_vectorless_W": campo(pot, "Total On-Chip Power (W)"),
            "wns_ns": float(wns.group(1)) if wns else float("nan")}


def analisar_configs(banco: BancoTracos, sementes: int = 30) -> dict:
    from .niveis import primeira_quebra, quantil_censurado
    stats = estatisticas_configs(banco)
    res = {}
    for c in banco.configs:
        st = stats[c]
        ttd = ttd_por_hipotese(banco, c)
        quebras = [primeira_quebra(banco, c, s) for s in range(sementes)]
        ns = [n for n, _ in quebras if n is not None]
        hips = [h for n, h in quebras if n is not None]
        validas = [(t, h) for h, t in ttd.items() if t is not None]
        lim, hlim = min(validas) if validas else (None, "")
        res[c] = {
            "rho": dict(zip(HIPOTESES, st["rho"])), "ttd90": ttd, "limite_ttd90": lim, "hipotese_do_limite": hlim,
            "hipotese_rho_max": HIPOTESES[int(np.argmax(st["rho"]))],
            "n_est": float(n_de_rho(max(st["rho"]))),
            "cpa_q10": quantil_censurado([n for n, _ in quebras], .1),
            "cpa_mediana": quantil_censurado([n for n, _ in quebras], .5),
            "cpa_quebras": f"{len(ns)}/{sementes}",
            "cpa_hipotese_mais_comum": max(set(hips), key=hips.count) if hips else "",
            "mu": st["mu"], "sd": st["sd"], **ler_area(PASTA_2026 / c),
            "estados": (PASTA_2026 / c / "estados.txt").read_text(encoding="utf-8").strip(),
        }
    return res


def corr_tracos(banco: BancoTracos, a: str, b: str, janela: int) -> float:
    v = banco.validas
    return float(np.corrcoef(banco.y[a][v, janela], banco.y[b][v, janela])[0, 1])


def montar(banco: BancoTracos, res: dict) -> tuple[list, list, list]:
    luts_base = res["a0b0"]["luts"]
    combos, setores, corr = [], [], []
    for c, r in res.items():
        combos.append({
            "config": c, **{f"rho_{h}": round(r["rho"][h], 4) for h in HIPOTESES},
            **{f"ttd90_{h}": r["ttd90"][h] or "" for h in HIPOTESES},
            "limite_ttd90": r["limite_ttd90"] or "", "hipotese_do_limite": r["hipotese_do_limite"],
            "hipotese_rho_max": r["hipotese_rho_max"], "cpa_q10": r["cpa_q10"] or "", "cpa_mediana": r["cpa_mediana"] or "",
            "cpa_quebras": r["cpa_quebras"], "cpa_hipotese_mais_comum": r["cpa_hipotese_mais_comum"],
            "media_j1_mA": round(r["mu"][0], 3), "media_j11_mA": round(r["mu"][1], 3),
            "desvio_j1_mA": round(r["sd"][0], 4), "desvio_j11_mA": round(r["sd"][1], 4),
            "luts": r["luts"], "ffs": r["ffs"], "bram_tiles": r["bram_tiles"], "f7": r["f7"], "f8": r["f8"],
            "wns_ns": r["wns_ns"], "estados": r["estados"],
            "origem": "medido em simulação, Vivado 2026.2 (potência estimada; 4.999 cifragens; nada em placa)",
        })
    for setor, mods in SETORES.items():
        base_cfg = mods[f"{setor}0"]
        aceitos: list[str] = []          # critério guloso, na ordem 0, 1, 2: comparado a cada módulo já aceito
        for m, c in mods.items():
            r = res[c]
            for outro, c2 in mods.items():
                for j in (0, 1):
                    corr.append({"setor": setor, "modulo_a": m, "modulo_b": outro, "janela": (1, 11)[j],
                                 "correlacao": round(corr_tracos(banco, c, c2, j), 4)})
            cj1 = corr_tracos(banco, base_cfg, c, 0)
            cj11 = corr_tracos(banco, base_cfg, c, 1)
            pior = max(((corr_tracos(banco, mods[a], c, 0), corr_tracos(banco, mods[a], c, 1), a) for a in aceitos),
                       key=lambda x: max(x[0], x[1]), default=(0.0, 0.0, ""))
            muda = all(r["hipotese_rho_max"] != res[mods[a]]["hipotese_rho_max"] for a in aceitos) if aceitos else False
            diverso = not aceitos or (pior[0] <= LIMIAR_DIVERSIDADE and pior[1] <= LIMIAR_DIVERSIDADE)
            if diverso:
                aceitos.append(m)
            lim = r["limite_ttd90"] or 4999
            setores.append({
                "modulo": m, "setor": setor, "config_medida": c, "descricao": DESCRICAO[m],
                "controle": 0, "fora_do_catalogo": int(not diverso),
                "limite_tracos": lim, "hipotese_do_limite": r["hipotese_do_limite"] or "nenhuma até 3200",
                "n_est_melhor_hipotese": round(r["n_est"]), "hipotese_rho_max": r["hipotese_rho_max"],
                **{f"rho_{h}": round(r["rho"][h], 4) for h in HIPOTESES},
                **{f"ttd90_{h}": r["ttd90"][h] or "" for h in HIPOTESES},
                "limite_cpa_q10": round(r["cpa_q10"]) if r["cpa_q10"] else 4999,
                "cpa_mediana": round(r["cpa_mediana"]) if r["cpa_mediana"] else "", "cpa_quebras": r["cpa_quebras"],
                "corr_tracos_vs_base_setor_j1": round(cj1, 4), "corr_tracos_vs_base_setor_j11": round(cj11, 4),
                "corr_max_aceitos": (f"{pior[2]}: {pior[0]:.2f} / {pior[1]:.2f}" if pior[2] else ""),
                "hipotese_dominante_muda": int(muda) if not m.endswith("0") else "",
                "criterio_diversidade": ("referência do setor" if m.endswith("0") else
                                         ("passa" if diverso else "não passa")
                                         + f" (maior corr. com os já aceitos: {pior[2]} {pior[0]:.2f} / {pior[1]:.2f};"
                                         + f" limite {LIMIAR_DIVERSIDADE} nas duas janelas)"
                                         + ("; muda a hipótese dominante" if muda else "; mesma hipótese dominante")),
                "luts": r["luts"], "ffs": r["ffs"], "bram_tiles": r["bram_tiles"],
                "potencia_vectorless_W": r["potencia_vectorless_W"], "wns_ns": r["wns_ns"],
                "area_rel": round(r["luts"] / luts_base, 4),
                # custo de operação = corrente média (janelas 1 e 11) relativa à base; no DFX a área reservada
                # é a do maior módulo do setor, qualquer que seja o ativo (UG909)
                "custo_oper_rel": round(float(np.mean(r["mu"])) / float(np.mean(res["a0b0"]["mu"])), 4),
                "corrente_media_mA": round(float(np.mean(r["mu"])), 3),
                "corrente_media_j1_mA": round(r["mu"][0], 3), "corrente_desvio_j1_uA": round(r["sd"][0] * 1e3, 1),
                "bitstream_bytes": BITSTREAM_BYTES, "t_reconf_ms_min": T_RECONF_MS["min"],
                "t_reconf_ms_central": T_RECONF_MS["central"], "t_reconf_ms_max": T_RECONF_MS["max"],
                "origem_vazamento": "medido em simulação, Vivado 2026.2 (AES inteiro com só este setor trocado)",
                "origem_area": "relatorio_vivado (2026.2), AES inteiro",
                "origem_bitstream": "suposicao (bloco de bancada do DFX, não o AES; mesmo tamanho para todos)",
                "origem_tempo": "projecao (bitstream / 400, 10 e 4,6 MB/s da literatura)",
                "origem_setor": "medido: AES inteiro com este módulo no setor e o outro setor no módulo 0",
            })
    return combos, setores, corr


def matriz_combinacoes(banco: BancoTracos) -> list[dict]:
    """Correlação dos traços entre todas as combinações (mesmas cifragens), janelas 1 e 11."""
    return [{"janela": (1, 11)[j], "config_a": a, "config_b": c, "correlacao": round(corr_tracos(banco, a, c, j), 4)}
            for j in (0, 1) for a in banco.configs for c in banco.configs]


def matriz_md(linhas: list[dict], configs: list[str]) -> str:
    out = []
    for jan in (1, 11):
        d = {(l["config_a"], l["config_b"]): l["correlacao"] for l in linhas if l["janela"] == jan}
        out += [f"### Correlação entre os traços das combinações, janela {jan}", "",
                "| | " + " | ".join(configs) + " |", "|---|" + "---|" * len(configs)]
        out += ["| " + a + " | " + " | ".join(f"{d[(a, c)]:.2f}" for c in configs) + " |" for a in configs]
        out.append("")
    return "\n".join(out)


def comparar_2025(banco26: BancoTracos, res: dict) -> list[dict]:
    """a0b0 (2026.2) × base (2025.2) e a1b0 (2026.2) × nobram (2025.2): mesmos textos, mesma chave."""
    b25 = BancoTracos(PASTA_2025, ["base", "nobram"])
    b25.H
    st25 = estatisticas_configs(b25)
    out = []
    for c26, c25 in (("a0b0", "base"), ("a1b0", "nobram")):
        ttd25 = ttd_por_hipotese(b25, c25)
        v = np.intersect1d(banco26.validas, b25.validas)
        for h_i, h in enumerate(HIPOTESES):
            out.append({"config_2026_2": c26, "variante_2025_2": c25, "item": f"rho {h}",
                        "valor_2026_2": round(res[c26]["rho"][h], 4), "valor_2025_2": round(float(st25[c25]["rho"][h_i]), 4),
                        "ttd90_2026_2": res[c26]["ttd90"][h] or "", "ttd90_2025_2": ttd25[h] or "",
                        "corr_tracos_por_cifragem": ""})
        for j in (0, 1):
            out.append({"config_2026_2": c26, "variante_2025_2": c25, "item": f"corrente média janela {(1, 11)[j]} (mA)",
                        "valor_2026_2": round(float(banco26.y[c26][v, j].mean()), 3),
                        "valor_2025_2": round(float(b25.y[c25][v, j].mean()), 3), "ttd90_2026_2": "", "ttd90_2025_2": "",
                        "corr_tracos_por_cifragem": round(float(np.corrcoef(banco26.y[c26][v, j], b25.y[c25][v, j])[0, 1]), 4)})
    return out


def _acima(x, fim: str) -> str:
    """Valor numérico, ou '> fim' quando censurado (vazio/None)."""
    return f"{x:g}" if isinstance(x, (int, float)) and x else f"> {fim}"


def tabela_md(setores: list[dict], combos: list[dict], compara: list[dict]) -> str:
    h = HIPOTESES
    out = ["# Catálogo por setor (Vivado 2026.2)", "",
           "Gerado por `python -m sma_fpga.catalogo_setores`. Medido em simulação (potência estimada pelo Vivado "
           "2026.2 a partir da atividade da simulação temporizada; 4.999 cifragens, mesma chave e mesmos textos do "
           "Jean). Um módulo de um setor = AES inteiro com só aquele setor trocado e o outro no módulo 0.", "",
           f"Critério de diversidade: na ordem 0, 1, 2, o módulo entra se a correlação dos seus traços com cada "
           f"módulo já aceito do setor for ≤ {LIMIAR_DIVERSIDADE} nas janelas 1 e 11 (base × quick = 0,92 e 0,93); "
           "de preferência, com outra hipótese dominante.", "",
           "| módulo | o que muda | ρ reg_load / sbox_load / reg_last / sbox_last | TTD90 (hipótese) | cifragens até a "
           "chave, CPA real: q10 / mediana | corr. traços vs módulo 0 (j1 / j11) | hipótese de maior ρ | LUTs / FFs / "
           "BRAM | critério |", "|---|---|---|---|---|---|---|---|---|"]
    por_cfg = {c["config"]: c for c in combos}
    for l in setores:
        cc = por_cfg[l["config_medida"]]
        ttd = (f"{l['limite_tracos']} ({l['hipotese_do_limite']})" if cc["limite_ttd90"] else "> 3200 (nenhuma hipótese)")
        out.append(f"| {l['modulo']} ({l['config_medida']}) | {l['descricao']} | "
                   + " / ".join(f"{l['rho_' + x]:.3f}" for x in h)
                   + f" | {ttd} | {_acima(cc['cpa_q10'], '4999')} / {_acima(cc['cpa_mediana'], '4999')}"
                   f" ({l['cpa_quebras']}) | {l['corr_tracos_vs_base_setor_j1']:.2f} / {l['corr_tracos_vs_base_setor_j11']:.2f}"
                   f" | {l['hipotese_rho_max']} | {l['luts']} / {l['ffs']} / {l['bram_tiles']:g} | {l['criterio_diversidade']} |")
    out += ["", "## As 9 combinações (usadas pelo nível 1 e pelo modelo-limite)", "",
            "| config | ρ reg_load / sbox_load / reg_last / sbox_last | TTD90 | CPA real q10 / mediana | média j1 / j11 (mA) "
            "| LUTs / FFs / BRAM | WNS (ns) | estados |", "|---|---|---|---|---|---|---|---|"]
    for c in combos:
        out.append(f"| {c['config']} | " + " / ".join(f"{c['rho_' + x]:.3f}" for x in h)
                   + f" | {c['limite_ttd90'] or '> 3200'} ({c['hipotese_do_limite'] or '-'}) | {_acima(c['cpa_q10'], '4999')}"
                   f" / {_acima(c['cpa_mediana'], '4999')} ({c['cpa_quebras']}) | {c['media_j1_mA']} / {c['media_j11_mA']} | {c['luts']} / "
                   f"{c['ffs']} / {c['bram_tiles']:g} | {c['wns_ns']} | {'ok' if 'True' in c['estados'] else c['estados']} |")
    out += ["", "Quando o CPA real não quebra em pelo menos 10% (q10) ou metade (mediana) das 30 ordens, o valor aparece "
            "como \"> 4999\": as ordens que não quebraram contam no quantil (não são descartadas).",
            "", "## A base e a nobram do 2026.2 contra o 2025.2", "",
            "Mesmos textos, mesma chave, mesmo VHDL; muda só a versão do Vivado.", "",
            "| 2026.2 | 2025.2 | hipótese | ρ 2026.2 | ρ 2025.2 | TTD90 2026.2 | TTD90 2025.2 |", "|---|---|---|---|---|---|---|"]
    for c in compara:
        if c["item"].startswith("rho"):
            out.append(f"| {c['config_2026_2']} | {c['variante_2025_2']} | {c['item'][4:]} | {c['valor_2026_2']} | "
                       f"{c['valor_2025_2']} | {c['ttd90_2026_2'] or '> 3200'} | {c['ttd90_2025_2'] or '> 3200'} |")
    out += ["", "| 2026.2 | 2025.2 | traço | corrente média 2026.2 (mA) | corrente média 2025.2 (mA) | correlação entre os "
            "dois traços, cifragem a cifragem |", "|---|---|---|---|---|---|"]
    for c in compara:
        if not c["item"].startswith("rho"):
            out.append(f"| {c['config_2026_2']} | {c['variante_2025_2']} | {c['item'].replace(' (mA)', '')} | "
                       f"{c['valor_2026_2']} | {c['valor_2025_2']} | {c['corr_tracos_por_cifragem']} |")
    return "\n".join(out) + "\n"


def gravar(linhas: list[dict], caminho: Path) -> None:
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    banco = BancoTracos(PASTA_2026, ["a0b0", "a1b0", "a2b0", "a0b1", "a0b2", "a1b1", "a1b2", "a2b1", "a2b2"])
    banco.H
    res = analisar_configs(banco)
    combos, setores, corr = montar(banco, res)
    gravar(combos, SAIDA_COMBOS)
    gravar(setores, SAIDA_SETORES)
    gravar(corr, SAIDA_CORR)
    compara = comparar_2025(banco, res)
    gravar(compara, SAIDA_COMPARA)
    matriz = matriz_combinacoes(banco)
    gravar(matriz, RAIZ / "dados" / "correlacao_tracos_combinacoes.csv")
    (RAIZ / "resultados" / "catalogo_setores.md").write_text(
        tabela_md(setores, combos, compara) + "\n" + matriz_md(matriz, banco.configs), encoding="utf-8")
    for l in setores:
        print(f"{l['modulo']} ({l['config_medida']}): rho={[float(l['rho_' + h]) for h in HIPOTESES]} "
              f"TTD90={l['limite_tracos']} ({l['hipotese_do_limite']}) q10={l['limite_cpa_q10']} "
              f"corr_vs_base j1/j11={l['corr_tracos_vs_base_setor_j1']}/{l['corr_tracos_vs_base_setor_j11']} "
              f"LUT/FF/BRAM={l['luts']}/{l['ffs']}/{l['bram_tiles']} -> {l['criterio_diversidade']}")
    print(f"gravado: {SAIDA_SETORES.name}, {SAIDA_COMBOS.name}, {SAIDA_CORR.name}, {SAIDA_COMPARA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
