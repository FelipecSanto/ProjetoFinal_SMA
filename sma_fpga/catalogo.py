"""Leitura do catálogo de módulos (dados/catalogo.csv) e regras de aproveitamento de traços."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO_CSV = RAIZ / "dados" / "catalogo.csv"
CORRELACAO_CSV = RAIZ / "dados" / "correlacao_tracos.csv"
CATALOGO_SETORES_CSV = RAIZ / "dados" / "catalogo_setores.csv"

# Modelo antigo (circuito inteiro, Vivado 2025.2): catálogo {base, nobram}. A 'explore' é idêntica à
# 'base' (só controle) e a 'quick' ficou FORA do catálogo: mesma hipótese que vaza e traços com
# correlação 0,92 com a base (diretiva de compilação não dá diversidade; evidência da QP2).
MODULOS_PADRAO = ("base", "nobram")
# Catálogo por setor (Vivado 2026.2): setor A = S-boxes, setor B = registrador de estado + AddRoundKey.
CATALOGOS_SETORES = (("A0", "A1", "A2"), ("B0", "B1", "B2"))


@dataclass(frozen=True)
class Modulo:
    """Uma versão equivalente de um setor do AES (uma variante de compilação).

    limite_tracos: cifragens até recuperar a chave inteira (TTD90 da melhor
        hipótese do atacante), medido em simulação para o circuito INTEIRO.
        Usá-lo como limite de um setor é suposição de modelagem.
    n_est: N estimado pela correlação (fórmula gaussiana), alternativa ao TTD90.
    custo_oper_rel: corrente média relativa à base (janelas 1 e 11, estimativa do Vivado). Não é a área:
        no DFX, a região reconfigurável tem o tamanho do maior módulo, qualquer que seja o ativo (UG909).
    luts, ffs: área de cada módulo (relatório do Vivado), só informativa.
    """

    nome: str
    limite_tracos: int
    n_est: int
    luts: int
    ffs: int
    custo_oper_rel: float
    corrente_media_mA: float
    corrente_desvio_uA: float
    t_reconf_ms_min: float
    t_reconf_ms_central: float
    t_reconf_ms_max: float
    bitstream_bytes: int
    controle: bool
    rho: tuple = ()          # correlação do palpite certo por hipótese (reg_load, sbox_load, reg_last, sbox_last)
    setor: str = ""          # '' (circuito inteiro), 'A' ou 'B'
    fora_do_catalogo: bool = False
    limite_q10: int = 0      # cifragens até a chave inteira, quantil de 10% (CPA real, configuração fixa, 30 ordens)


HIPOTESES = ("reg_load", "sbox_load", "reg_last", "sbox_last")


def carregar_catalogo(caminho: Path | str | None = None, setores: Path | str | None = None) -> dict[str, Modulo]:
    """Lê o catalogo.csv (2025.2, `catalogo_gerar.py`) e, se existir, o catalogo_setores.csv (2026.2,
    `catalogo_setores.py`). Devolve {nome: Modulo}; os nomes não se repetem entre os dois."""
    caminho = Path(caminho) if caminho else CATALOGO_CSV
    setores = Path(setores) if setores else CATALOGO_SETORES_CSV
    mods = {}
    arquivos = [caminho] + ([setores] if setores.exists() else [])
    for arq in arquivos:
        with open(arq, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                mods[r["modulo"]] = Modulo(
                    nome=r["modulo"],
                    limite_tracos=int(r["limite_tracos"]),
                    n_est=int(r["n_est_melhor_hipotese"]),
                    luts=int(r["luts"]),
                    ffs=int(r["ffs"]),
                    custo_oper_rel=float(r["custo_oper_rel"]),
                    corrente_media_mA=float(r.get("corrente_media_mA") or r["corrente_media_j1_mA"]),
                    corrente_desvio_uA=float(r["corrente_desvio_j1_uA"]),
                    t_reconf_ms_min=float(r["t_reconf_ms_min"]),
                    t_reconf_ms_central=float(r["t_reconf_ms_central"]),
                    t_reconf_ms_max=float(r["t_reconf_ms_max"]),
                    bitstream_bytes=int(r["bitstream_bytes"]),
                    controle=bool(int(r["controle"])),
                    rho=tuple(float(r[f"rho_{h}"]) for h in HIPOTESES),
                    setor=r.get("setor", ""),
                    fora_do_catalogo=bool(int(r.get("fora_do_catalogo", "0") or 0)),
                    limite_q10=int(float(r.get("limite_cpa_q10", "0") or 0)),
                )
    return mods


def carregar_correlacoes(caminho: Path | str | None = None, janela: int = 1) -> dict[tuple[str, str], float]:
    """{(a, b): correlação dos traços de a e b nas mesmas cifragens} (medido em simulação)."""
    caminho = Path(caminho) if caminho else CORRELACAO_CSV
    corr = {}
    with open(caminho, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["janela"]) == janela:
                corr[(r["modulo_a"], r["modulo_b"])] = float(r["correlacao"])
    return corr


class Aproveitamento:
    """Fração dos traços do adversário que continua útil depois de trocar de a para b.

    Modos:
      - 'premissa' (padrão do projeto): trocar o módulo invalida os traços (0), exceto
        entre módulos com traços idênticos (correlação >= 0,999, como base e explore),
        em que nada muda (1). É a premissa da proposta, ainda não testada.
      - 'correlacao' (SUPOSIÇÃO para sensibilidade): aproveita r², o quadrado da
        correlação entre os traços dos dois módulos nas mesmas cifragens.
      - 'nenhum': trocar nunca invalida (pior caso para a defesa).
    """

    MODOS = ("premissa", "correlacao", "nenhum")

    def __init__(self, modo: str = "premissa", correlacoes: dict | None = None):
        if modo not in self.MODOS:
            raise ValueError(f"modo de aproveitamento desconhecido: {modo}")
        self.modo = modo
        self.corr = correlacoes if correlacoes is not None else carregar_correlacoes()

    def fator(self, a: str, b: str) -> float:
        if a == b or self.modo == "nenhum":
            return 1.0
        r = self.corr.get((a, b), 0.0)
        if self.modo == "premissa":
            return 1.0 if r >= 0.999 else 0.0
        return max(0.0, r) ** 2


class DiversidadeHipoteses:
    """Crença do Agente de Setor sobre o quanto os traços do módulo a servem contra o módulo b.

    fator(a, b) = cosseno entre os vetores de correlação por hipótese (partes positivas) dos dois
    módulos: 1 se vazam pelas mesmas hipóteses na mesma proporção, 0 se por hipóteses disjuntas.
    Diversidade = 1 − fator. Usa só o catálogo (dado medido), não o estado do atacante.
    """

    modo = "hipoteses"

    def __init__(self, catalogo: dict[str, Modulo]):
        self.cat = catalogo

    def fator(self, a: str | None, b: str) -> float:
        if a is None:
            return 0.0
        if a == b:
            return 1.0
        ra = [max(0.0, x) for x in self.cat[a].rho]
        rb = [max(0.0, x) for x in self.cat[b].rho]
        na = sum(x * x for x in ra) ** 0.5
        nb = sum(x * x for x in rb) ** 0.5
        if na == 0 or nb == 0:
            return 0.0
        return sum(x * y for x, y in zip(ra, rb)) / (na * nb)


def catalogos_setores(catalogo: dict[str, Modulo] | None = None) -> tuple:
    """Catálogo de uso de cada setor real: os módulos medidos no 2026.2 que passam no critério de
    diversidade (os que não passam ficam no CSV, marcados fora_do_catalogo, e entram só na QP2)."""
    catalogo = catalogo or carregar_catalogo()
    out = []
    for setor in CATALOGOS_SETORES:
        mods = tuple(m for m in setor if m in catalogo and not catalogo[m].fora_do_catalogo)
        out.append(mods or setor[:1])
    return tuple(out)
