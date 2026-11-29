"""Nível 2 da avaliação: modelo-limite do CPA agregado, calibrado e validado contra o nível 1.

Para horizontes longos (100.000 cifragens), muitas sementes e N = 2, 4 e 8 setores, não há traços
medidos suficientes sem reaproveitar. O modelo-limite substitui o CPA pela sua aproximação gaussiana:
com os trechos s (configuração c_s, n_s traços), a correlação agregada do palpite certo na hipótese h é

    r(h) = Σ n_s·r(c_s,h)·sd(c_s) / sqrt( N · [ Σ n_s·sd(c_s)² + E ] )

com E = variância entre as médias dos trechos no atacante ingênuo (o degrau de nível vira ruído) e
E = 0 no normalizador. Em unidades de z (o sinal que o CPA acumula): z(h) = sqrt(N)·r(h).

O juiz (o atacante do ambiente) usa r = rho_ef, por hipótese e por byte, calibrado no CPA real de cada
configuração fixa (ver calibracao.py): o perfil medido dos 16 bytes, com a escala que reproduz a mediana
das quebras; nas hipóteses que nunca quebram (palpites errados que correlacionam tanto quanto o certo,
ou vazamento fraco demais), um valor igual em todos os bytes. Cada byte soma os seus trechos e o sinal
da hipótese é o do pior byte da mistura (a chave inteira pede os 16 bytes): numa mistura, o byte fraco
de uma configuração pode ser forte na outra. A chave cai no primeiro passo em que, numa hipótese,

    z(h) + ruído(h) ≥ Z_ESTRELA,   ruído(h) = W(h) / sqrt(Σ n_s·sd(c_s)² + E),

com W(h) um passeio aleatório que soma, a cada trecho, N(0, (s·sd)²·n): é o ruído de estimação do próprio
CPA, que se renova com os traços novos (a estimativa com N e com N' traços tem correlação sqrt(N/N')).
Com um "eps" fixo por cenário, o juiz subestimava o atacante quando o progresso fica perto de 1 por um
tempo (o CPA real tem várias chances). s ("ruido") e rho_ef vêm da seção "juiz" da calibração: s
reproduz o espalhamento das quebras com a configuração fixa; rho_ef, a mediana de cada hipótese.
Média e desvio de cada configuração são medidos. A sombra do Trigger soma r = rho (o rho médio do
palpite certo), que é o que ela consegue medir, e prevê com n_de_rho (ver PrevisorLimite).

Réplicas: com mais setores do que os reais, os setores formam núcleos AES independentes (setores 0 e 1
= núcleo 0, 2 e 3 = núcleo 1, ...), cada um com os mesmos módulos medidos, B cifragens por passo e um
atacante que mede aquele núcleo separadamente (SUPOSIÇÃO, pior caso). A ICAP é uma só para todos.
Comprometido = algum núcleo comprometido.

A sombra do Trigger vê todas as cifragens (sensor interno), na visão normalizadora; o percepto dela
é o rho estimado com o ruído de amostragem de poucos traços (≈ 0,25/sqrt(N) na média de 16 bytes).
"""
from __future__ import annotations

import numpy as np

from .calibracao import com_rho_ef, dados_de, juiz, ler as ler_calibracao
from .catalogo import Aproveitamento, Modulo
from .catalogo_gerar import n_de_rho
from .simulador import Config, Percepcao, Simulador
from .tracos import JANELA_DA_HIPOTESE, nome_config


Z_ESTRELA = float(np.sqrt(2.0) * 3.719)   # ≈ 5,26: o z que a fórmula do Jean pede (n ≈ 2·z²/rho²)


class Acumulado:
    """Somas do CPA agregado de um observador num núcleo. chave: "rho_ef" (juiz, razão real, central) ou
    "rho" (sombra do Trigger). ruido > 0 (só o juiz): passeio aleatório do ruído de estimação."""

    def __init__(self, chave: str = "rho_ef", ruido: float = 0.0, rng: np.random.Generator | None = None):
        self.chave = chave
        self.ruido = ruido
        self.rng = rng
        self.W = np.zeros(4)
        self.N = 0
        self.S1 = None             # Σ n·rho·sd   (por hipótese; (4, 16) se o rho vier por byte)
        self.V = np.zeros(4)       # Σ n·sd²      (por hipótese)
        self.M1 = np.zeros(2)      # Σ n·mu       (por janela)
        self.M2 = np.zeros(2)      # Σ n·mu²      (por janela)

    def somar(self, st: dict, n: int) -> None:
        sd = st["sd"][JANELA_DA_HIPOTESE]
        self.N += n
        r = np.asarray(st.get(self.chave, st["rho"]), dtype=float)
        termo = n * r * (sd[:, None] if r.ndim == 2 else sd)
        self.S1 = termo if self.S1 is None else self.S1 + termo
        self.V += n * sd ** 2
        self.M1 += n * st["mu"]
        self.M2 += n * st["mu"] ** 2
        if self.ruido and self.rng is not None:
            self.W += self.rng.normal(0.0, 1.0, 4) * self.ruido * np.sqrt(n) * sd

    def _var(self, modo: str) -> np.ndarray:
        V = self.V.copy()
        if modo == "ingenuo":
            entre = np.maximum(self.M2 - self.M1 ** 2 / self.N, 0.0)
            V = V + entre[JANELA_DA_HIPOTESE]
        return V

    def _sinal(self) -> np.ndarray:
        """(4,) Σ n·rho·sd; por byte, o do pior byte (a chave inteira pede os 16)."""
        return self.S1.min(1) if self.S1.ndim == 2 else self.S1

    def rho(self, modo: str) -> np.ndarray:
        if self.N == 0:
            return np.zeros(4)
        return self._sinal() / np.sqrt(self.N * self._var(modo))

    def z(self, modo: str) -> np.ndarray:
        """(4,) sinal acumulado em unidades de z, sem o ruído."""
        if self.N == 0:
            return np.zeros(4)
        return self._sinal() / np.sqrt(self._var(modo))

    def z_observado(self, modo: str) -> np.ndarray:
        """(4,) o que o CPA do juiz vê: sinal + ruído de estimação."""
        if self.N == 0:
            return np.zeros(4)
        return (self._sinal() + self.W) / np.sqrt(self._var(modo))


def n_requerido(rho: np.ndarray, kappa: float) -> np.ndarray:
    """Previsão pela fórmula do Jean (usada pela sombra do Trigger, com o rho médio que ela mede)."""
    return np.array([kappa * n_de_rho(r) if r > 0 else np.inf for r in rho])


def progresso_juiz(a: Acumulado, modo: str, u_ref: float, antecipacao: int = 0) -> np.ndarray:
    """(4,) progresso do atacante pelo modelo do juiz, sem ruído: z² / u_ref, projetado para N + antecipação
    traços na mesma composição. Com a configuração fixa e u_ref = u_mediana, é N ÷ (mediana das quebras)."""
    if a.N == 0:
        return np.zeros(4)
    return np.maximum(a.z(modo), 0.0) ** 2 / u_ref * (a.N + antecipacao) / a.N


def primeira_passagem(r: float, ruido: float, z: np.ndarray, passo: int = 50) -> np.ndarray:
    """Cifragens até z + ruído ≥ Z_ESTRELA com a configuração fixa (r = rho_ef), para cada caminho.
    z: (caminhos, passos) somas acumuladas de N(0, 1) (números aleatórios comuns). inf = não quebrou."""
    i = np.arange(1, z.shape[1] + 1)
    zz = np.sqrt(passo * i) * r + ruido * z / np.sqrt(i)
    ok = zz >= Z_ESTRELA
    primeiro = ok.argmax(1)
    return np.where(ok.any(1), passo * (primeiro + 1.0), np.inf)


class SimuladorLimite(Simulador):
    def __init__(self, cfg: Config, catalogo: dict[str, Modulo], aproveitamento: Aproveitamento | None = None,
                 stats: dict | None = None):
        super().__init__(cfg, catalogo, aproveitamento)
        self.n_reais = len(cfg.catalogos) if cfg.catalogos else 1
        if cfg.n_setores % self.n_reais:
            raise ValueError("o número de setores precisa ser múltiplo do de setores reais")
        self.n_nucleos = cfg.n_setores // self.n_reais
        dados = dados_de(cfg)
        self.stats = com_rho_ef(stats if stats is not None else stats_padrao(cfg), dados)
        j = juiz(dados)
        self.u_med = j["u_mediana"]
        self.ruido = j["ruido"]
        self.rng_sombra = np.random.default_rng([cfg.semente, 1299709])
        self.at = [Acumulado("rho_ef", self.ruido, np.random.default_rng([cfg.semente, 104729, k]))
                   for k in range(self.n_nucleos)]
        self.sombra = [Acumulado("rho") for _ in range(self.n_nucleos)]
        self.cifragens = 0
        self.soma_corrente = 0.0     # Σ corrente média por núcleo da configuração ativa, por passo
        self.cifragens_comprometimento: int | None = None
        self.hipotese_comprometimento = ""
        self.nucleo_comprometido: int | None = None
        for k in range(self.n_nucleos):
            if self.config_do_nucleo(k) not in self.stats:
                raise ValueError(f"sem estatísticas da configuração {self.config_do_nucleo(k)}")

    # --------------------------------------------------------------- estrutura
    def config_do_nucleo(self, k: int, mods: list | None = None) -> str:
        mods = mods if mods is not None else self.modulo
        return nome_config(tuple(mods[k * self.n_reais:(k + 1) * self.n_reais]))

    @property
    def encerrado(self) -> bool:
        return self.cifragens_comprometimento is not None


    def progresso_atacante(self, antecipacao: int = 0, fator: float = 1.0) -> np.ndarray:
        """(n_nucleos, 4): progresso do atacante pelo modelo do juiz, sem ruído (informação completa: só o
        controlador central usa). fator < 1 = limite conservador (quantil de 10%)."""
        return np.array([progresso_juiz(a, self.cfg.atacante, self.u_med * fator, antecipacao) for a in self.at])

    # --------------------------------------------------------------- dinâmica
    def avancar(self) -> Percepcao:
        cfg = self.cfg
        self.t += 1
        self._passo_ameaca()
        B = cfg.cifragens_por_passo
        for k in range(self.n_nucleos):
            st = self.stats[self.config_do_nucleo(k)]
            self.sombra[k].somar(st, B)
            if self.ameaca_ativa:
                self.at[k].somar(st, B)
        self.cifragens += B
        if self.ameaca_ativa and self.cifragens_comprometimento is None:
            for k, a in enumerate(self.at):
                zo = a.z_observado(cfg.atacante)
                caem = [h for h in range(4) if zo[h] >= Z_ESTRELA]
                if caem:
                    from .catalogo_gerar import HIPOTESES
                    self.cifragens_comprometimento = self.cifragens
                    self.hipotese_comprometimento = "+".join(HIPOTESES[h] for h in caem)
                    self.nucleo_comprometido = k
                    self.t_comprometimento = self.t
                    break
        for s in range(cfg.n_setores):
            self.soma_custo_oper += self.cat[self.modulo[s]].custo_oper_rel
        self.soma_corrente += float(np.mean([np.mean(self.stats[self.config_do_nucleo(k)]["mu"])
                                             for k in range(self.n_nucleos)]))
        self._passo_icap()
        # percepto da sombra: rho agregado (visão normalizadora) com ruído de amostragem, por núcleo
        rho_hat = np.array([sm.rho("normalizador") + self.rng_sombra.normal(0, 0.25 / np.sqrt(sm.N), 4)
                            for sm in self.sombra])
        n_sombra = np.array([sm.N for sm in self.sombra])
        pot = np.mean([self.stats[self.config_do_nucleo(k)]["mu"][0] for k in range(self.n_nucleos)]) / 1e3
        self.ultima = Percepcao(self.t, dict(enumerate(self.modulo)), float(pot), B, self.icap_livre,
                                amostras=("resumo", rho_hat, n_sombra))
        return self.ultima

    def razao_real(self, setor: int) -> float:
        """Progresso real do atacante no núcleo do setor (juiz, sem o ruído). Só para as métricas (troca
        desnecessária); ninguém decide com isto."""
        return float(np.max(progresso_juiz(self.at[setor // self.n_reais], self.cfg.atacante, self.u_med)))

    def _concluir_troca(self) -> None:
        s, novo = self.icap["setor"], self.icap["novo"]
        troca = self.icap["troca"]
        troca.razao_real_fim = round(self.razao_real(s), 6)
        troca.desnecessaria = troca.razao_real_fim < self.cfg.limiar_desnecessaria
        self.modulo[s] = novo
        self.cifragens_desde_troca[s] = 0
        self.icap["troca"].t_fim = self.t
        self.icap = None

    def previsor_sombra(self) -> "PrevisorLimite":
        return PrevisorLimite(float(ler_calibracao(dados_de(self.cfg)).get("kappa_q10", 1.0)))

    def metricas(self) -> dict:
        m = super().metricas()
        for k in ("violacoes", "violacoes_regime", "comprometido_regime", "frac_setor_passos_excedidos",
                  "max_razao_tracos_limite"):
            m.pop(k, None)
        comp = self.cifragens_comprometimento
        m.update({
            "comprometido": int(comp is not None),
            "cifragens_ate_comprometimento": comp if comp is not None else self.cifragens,
            "censurado": int(comp is None),
            "hipotese_comprometimento": self.hipotese_comprometimento,
            "cifragens": self.cifragens,
            "corrente_media_mA": round(self.soma_corrente / max(self.t, 1), 3),
        })
        return m


class PrevisorLimite:
    """Previsão do Trigger sombra no nível 2: usa só o percepto (rho estimado e N da sombra)."""

    def __init__(self, kappa: float):
        self.kappa = kappa
        self.rho_hat = None
        self.N = None

    def observar(self, amostras: tuple, estado: tuple) -> None:
        _, self.rho_hat, self.N = amostras

    def progresso(self, antecipacao: int = 0) -> np.ndarray:
        if self.rho_hat is None:
            return np.zeros((1, 4))
        out = np.zeros_like(self.rho_hat)
        for k in range(len(self.rho_hat)):
            n = self.N[k]
            if n < 20:
                continue
            rho = self.rho_hat[k] - 0.5 / np.sqrt(n)
            out[k] = (n + antecipacao) / n_requerido(rho, self.kappa)
        return out


_CACHE_STATS: dict = {}


def stats_padrao(cfg: Config) -> dict:
    """Estatísticas medidas das configurações (2026.2 se a config usa os setores A/B; 2025.2 senão)."""
    from .tracos import carregar_banco_2025, carregar_banco_2026, estatisticas_configs
    chave = "2026" if any(m[:1] in ("A", "B") and m[1:].isdigit() for m in cfg.todos_modulos()) else "2025"
    if chave not in _CACHE_STATS:
        banco = carregar_banco_2026() if chave == "2026" else carregar_banco_2025()
        _CACHE_STATS[chave] = estatisticas_configs(banco)
    return _CACHE_STATS[chave]
