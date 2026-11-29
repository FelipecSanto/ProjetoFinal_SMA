"""Banco de traços: corrente por cifragem de cada configuração do AES, lida dos power.csv do Vivado.

Uma configuração é o AES inteiro com um módulo em cada setor (no 2026.2: 'a0b0' ... 'a2b2';
no 2025.2: 'base', 'quick', 'nobram', que são o circuito inteiro). Todas usam os mesmos 4.999
textos claros e a mesma chave, então a cifragem e tem o mesmo texto em todas as configurações e
o traço de e sob a configuração c é a linha e do power.csv de c. Nada é medido em placa: a
corrente é a estimativa do Vivado a partir da atividade simulada.

As 4 hipóteses de vazamento são as do Jean (ver catalogo_gerar.hipoteses).
"""
from __future__ import annotations

import csv
from functools import cached_property
from pathlib import Path

import numpy as np

from .catalogo_gerar import HIPOTESES, KEY, hipoteses
from .externo.aes_target import encrypt_states, hex_to_bytes

RAIZ = Path(__file__).resolve().parent.parent
PASTA_2026 = RAIZ / "dados" / "vivado_2026_2"
PASTA_2025 = RAIZ / "dados" / "vivado_2025_2"
JANELA_DA_HIPOTESE = np.array([0, 0, 1, 1])   # índice da janela (0 = janela 1, carga; 1 = janela 11, última rodada)
JANELAS = (1, 11)


def ler_potencia(caminho: Path) -> np.ndarray:
    """(n_cifragens, 2) em mA: corrente dinâmica Vccint nas janelas 1 e 11 (NaN onde falta)."""
    linhas = list(csv.DictReader(open(caminho, newline="", encoding="utf-8")))
    n = max(int(r["enc"]) for r in linhas) + 1
    y = np.full((n, 2), np.nan)
    for r in linhas:
        w = int(r["win"])
        if w in JANELAS:
            v = r["vccint_dyn_A"]
            y[int(r["enc"]), JANELAS.index(w)] = float(v) * 1e3 if v not in ("", "NA") else np.nan
    return y


class BancoTracos:
    """Traços de várias configurações sobre as mesmas cifragens."""

    def __init__(self, pasta: Path | str, configs: list[str]):
        pasta = Path(pasta)
        self.configs = list(configs)
        pts = None
        self.y: dict[str, np.ndarray] = {}
        for c in self.configs:
            p = np.array([hex_to_bytes(l.strip()) for l in open(pasta / c / "pts.hex") if l.strip()])
            if pts is None:
                pts = p
            elif not np.array_equal(p, pts):
                raise ValueError(f"pts.hex de {c} difere dos demais")
            self.y[c] = ler_potencia(pasta / c / "power.csv")
        n = min(len(v) for v in self.y.values())
        self.y = {c: v[:n] for c, v in self.y.items()}
        self.pts = pts[:n]
        self.ct = encrypt_states(self.pts, KEY)[:, 10]
        self.n = n
        ok = np.ones(n, bool)
        for v in self.y.values():
            ok &= ~np.isnan(v).any(1)
        self.validas = np.where(ok)[0]                # cifragens com traço em todas as configurações
        hip = hipoteses(self.pts, self.ct)
        self.verdade = np.array([hip[h][1] for h in HIPOTESES], dtype=np.uint8)   # (4, 16)
        self._fn = [hip[h][2] for h in HIPOTESES]

    @cached_property
    def H(self) -> np.ndarray:
        """(n, 4, 16, 256) uint8: valor de cada hipótese, byte e palpite em cada cifragem (≈ 82 MB)."""
        H = np.empty((self.n, 4, 16, 256), dtype=np.uint8)
        for j, fn in enumerate(self._fn):
            for p in range(16):
                H[:, j, p, :] = fn(p)
        return H

    def media_desvio(self, c: str) -> tuple[np.ndarray, np.ndarray]:
        """Média e desvio (mA) por janela, nas cifragens válidas."""
        v = self.y[c][self.validas]
        return v.mean(0), v.std(0)


def nome_config(modulos: tuple) -> str:
    """('A1', 'B0') -> 'a1b0'; um único módulo (2025.2) -> o próprio nome."""
    if len(modulos) == 1:
        return modulos[0]
    return "".join(m.lower() for m in modulos)


def carregar_banco_2026(configs: list[str] | None = None) -> BancoTracos:
    configs = configs or sorted(p.name for p in PASTA_2026.iterdir() if (p / "power.csv").exists())
    return BancoTracos(PASTA_2026, configs)


def carregar_banco_2025(configs: tuple = ("base", "quick", "nobram")) -> BancoTracos:
    return BancoTracos(PASTA_2025, list(configs))


def estatisticas_configs(banco: BancoTracos) -> dict[str, dict]:
    """Por configuração, com todas as cifragens válidas (medido em simulação):
    rho (4,) correlação média (16 bytes) do palpite certo por hipótese; rho_bytes (4, 16) a de cada byte;
    mu (2,) e sd (2,) da corrente (mA)
    nas janelas 1 e 11. É o que o controlador central e o modelo-limite usam como verdade."""
    if getattr(banco, "_stats", None) is not None:
        return banco._stats
    v = banco.validas
    H = banco.H[v]
    out = {}
    for c in banco.configs:
        y = banco.y[c][v]
        rho = np.zeros(4)
        rho_bytes = np.zeros((4, 16))
        for j in range(4):
            yy = y[:, JANELA_DA_HIPOTESE[j]]
            yy = yy - yy.mean()
            r = []
            for p in range(16):
                h = H[:, j, p, banco.verdade[j, p]].astype(np.float64)
                h -= h.mean()
                r.append(float(h @ yy / np.sqrt((h @ h) * (yy @ yy))))
            rho[j] = np.mean(r)
            rho_bytes[j] = r
        out[c] = {"rho": rho, "rho_bytes": rho_bytes, "mu": y.mean(0), "sd": y.std(0)}
    banco._stats = out
    return out
