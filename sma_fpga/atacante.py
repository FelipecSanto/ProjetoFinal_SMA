"""Atacante real (CPA do Jean) e o "atacante sombra" do Trigger.

AtacanteCPA: o atacante que fica no AMBIENTE e funciona como juiz. Acumula os traços que registrou
(uma linha de power.csv por cifragem, da configuração ativa naquela cifragem, sem reaproveitar
traço) e roda o CPA do Jean: para cada uma das 4 hipóteses e cada byte, o palpite é o argmax da
correlação de Pearson (com sinal) entre a hipótese e a corrente. A chave está comprometida no
primeiro instante em que, numa das hipóteses, os 16 palpites são a chave certa (o atacante confere
o palpite com um par texto/cifra conhecido).

Duas versões:
  - 'ingenuo': junta todos os traços e centra pela média geral (exatamente o CPA do Jean);
  - 'normalizador': subtrai a média de cada trecho (trecho = cifragens seguidas sob a mesma
    configuração), o que tira o degrau de nível entre módulos (ex.: base ≈ 51,6 mA, nobram ≈ 60,8 mA na janela 1).
Num trecho só, as duas são idênticas ao CPA do Jean (há teste).

Implementação por somas acumuladas por trecho: a correlação sai exata, sem guardar os traços.

SombraCPA: o mesmo cálculo feito pelo Trigger sobre os traços que ELE percebeu (potencia(W) por
cifragem; suposição: o chip mede o próprio consumo com um sensor interno e conhece os próprios
textos). Conhece a chave, então olha a correlação do palpite certo e prevê quantos traços faltam
ao atacante. Nunca lê o estado do atacante do ambiente.
"""
from __future__ import annotations

import numpy as np

from .catalogo_gerar import HIPOTESES, n_de_rho
from .tracos import JANELA_DA_HIPOTESE, BancoTracos

OFFSET_mA = 55.0   # só para estabilidade numérica das somas


class AtacanteCPA:
    MODOS = ("ingenuo", "normalizador")

    def __init__(self, banco: BancoTracos, modo: str = "normalizador"):
        if modo not in self.MODOS:
            raise ValueError(f"modo de atacante desconhecido: {modo}")
        self.b = banco
        self.modo = modo
        k = (4, 16, 256)
        self.N = 0
        self.Sh = np.zeros(k)
        self.Shh = np.zeros(k)
        # totais (versão ingênua)
        self.Shy = np.zeros(k)
        self.Sy = np.zeros(4)
        self.Syy = np.zeros(4)
        # trechos fechados (versão normalizadora): Σ_s (Shy_s − Sh_s·Sy_s/n_s) e Σ_s (Syy_s − Sy_s²/n_s)
        self.f_num = np.zeros(k)
        self.f_vy = np.zeros(4)
        self.trecho = None
        self._zerar_trecho()
        self.n_trechos = 0

    def _zerar_trecho(self) -> None:
        self.t_n = 0
        self.t_Sh = np.zeros((4, 16, 256))
        self.t_Shy = np.zeros((4, 16, 256))
        self.t_Sy = np.zeros(4)
        self.t_Syy = np.zeros(4)

    def _fechar_trecho(self) -> None:
        if self.t_n > 0:
            self.f_num += self.t_Shy - self.t_Sh * (self.t_Sy / self.t_n)[:, None, None]
            self.f_vy += self.t_Syy - self.t_Sy ** 2 / self.t_n
        self._zerar_trecho()

    def observar(self, idx: np.ndarray, trecho, y: np.ndarray | None = None) -> None:
        """Registra as cifragens idx (índices no banco) feitas sob a configuração `trecho`.

        y: corrente (mA) nas janelas 1 e 11, shape (b, 2). Se None, lê do banco (atacante do ambiente);
        a sombra do Trigger passa o que percebeu.
        """
        idx = np.asarray(idx)
        if len(idx) == 0:
            return
        if trecho != self.trecho:
            self._fechar_trecho()
            self.trecho = trecho
            self.n_trechos += 1
        Hb = self.b.H[idx].astype(np.float64)                         # (b, 4, 16, 256)
        yy = self.b.y[trecho][idx] if y is None else np.asarray(y)
        y = yy[:, JANELA_DA_HIPOTESE] - OFFSET_mA                     # (b, 4): janela de cada hipótese
        b = len(idx)
        sh = Hb.sum(0)
        shy = np.einsum("bh,bhpg->hpg", y, Hb, optimize=True)
        self.N += b
        self.Sh += sh
        self.Shh += np.einsum("bhpg,bhpg->hpg", Hb, Hb, optimize=True)
        self.Shy += shy
        self.Sy += y.sum(0)
        self.Syy += (y ** 2).sum(0)
        self.t_n += b
        self.t_Sh += sh
        self.t_Shy += shy
        self.t_Sy += y.sum(0)
        self.t_Syy += (y ** 2).sum(0)

    def correlacoes(self, modo: str | None = None) -> np.ndarray:
        """(4, 16, 256): correlação de cada hipótese, byte e palpite com a corrente acumulada."""
        modo = modo or self.modo
        N = max(self.N, 1)
        vh = self.Shh - self.Sh ** 2 / N
        if modo == "ingenuo":
            num = self.Shy - self.Sh * (self.Sy / N)[:, None, None]
            vy = self.Syy - self.Sy ** 2 / N
        else:
            num = self.f_num.copy()
            vy = self.f_vy.copy()
            if self.t_n > 0:
                num += self.t_Shy - self.t_Sh * (self.t_Sy / self.t_n)[:, None, None]
                vy += self.t_Syy - self.t_Sy ** 2 / self.t_n
        return num / (np.sqrt(np.maximum(vh, 1e-18) * np.maximum(vy, 1e-18)[:, None, None]))

    def palpites(self) -> np.ndarray:
        return self.correlacoes().argmax(-1)

    def hipoteses_que_quebram(self) -> list[str]:
        """Hipóteses em que os 16 palpites são a chave certa (o juiz conhece a chave)."""
        if self.N < 3:
            return []
        ok = (self.palpites() == self.b.verdade).all(1)
        return [HIPOTESES[j] for j in np.where(ok)[0]]

    def bytes_certos(self) -> np.ndarray:
        """(4,) quantos dos 16 bytes já são o palpite certo, por hipótese."""
        return (self.palpites() == self.b.verdade).sum(1)


class SombraCPA(AtacanteCPA):
    """O CPA que o Trigger roda sobre o que percebeu, com a chave conhecida (sempre normalizador)."""

    def __init__(self, banco: BancoTracos, kappa: float):
        super().__init__(banco, "normalizador")
        self.kappa = kappa   # calibração: traços até a chave ≈ kappa × n_de_rho(rho médio do palpite certo)

    def rho_certo(self) -> np.ndarray:
        """(4,) correlação média (16 bytes) do palpite certo, por hipótese."""
        c = self.correlacoes()
        v = self.b.verdade
        return np.array([c[j, np.arange(16), v[j]].mean() for j in range(4)])

    def progresso(self, antecipacao: int = 0) -> np.ndarray:
        """(4,) (N + antecipação) / N previsto até a chave, por hipótese (1 = o atacante, se viu tudo, teria a chave).

        rho é encolhido em 0,5/sqrt(N) (≈ 2 desvios da média de 16 bytes) para o ruído de poucos traços
        não disparar o sinal cedo.
        """
        if self.N < 20:
            return np.zeros(4)
        rho = self.rho_certo() - 0.5 / np.sqrt(self.N)
        return np.array([(self.N + antecipacao) / (self.kappa * n_de_rho(r)) if r > 0 else 0.0 for r in rho])


class PrevisorCPA:
    """Previsão do Trigger sombra no nível 1: roda a SombraCPA sobre os perceptos potencia(W)."""

    def __init__(self, banco: BancoTracos, kappa: float):
        self.sombra = SombraCPA(banco, kappa)

    def observar(self, amostras: tuple, estado: tuple) -> None:
        """amostras = (cifragens, corrente, módulos ativos durante elas). O trecho da sombra é o dos módulos
        em que as cifragens foram feitas, não o estado(atual) depois do passo: no passo em que uma troca
        termina, rotular as últimas cifragens do módulo antigo com o novo põe o degrau de nível dentro do
        trecho e estraga a normalização."""
        idx, y = amostras[0], amostras[1]
        self.sombra.observar(idx, amostras[2] if len(amostras) > 2 else estado, y)

    def progresso(self, antecipacao: int = 0) -> np.ndarray:
        """(n_nucleos=1, 4)."""
        return self.sombra.progresso(antecipacao)[None, :]
