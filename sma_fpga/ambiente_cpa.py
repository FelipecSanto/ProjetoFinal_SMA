"""Nível 1 da avaliação: o atacante real fica no ambiente e é o juiz (PI §3 e §5).

Cada passo tem B cifragens. A cifragem e, sob a configuração ativa c (um módulo em cada setor real),
emite o traço da linha e do power.csv de c. A ordem das cifragens é uma permutação (semente) das
4.999 cifragens medidas, e cada traço é usado uma vez só: sem reaproveitar traços, o cenário dura
no máximo 4.999 cifragens (≈ 100 passos de 50). O atacante (CPA do Jean, ingênuo ou normalizador)
registra as cifragens enquanto a ameaça está ativa e, a cada passo, tenta a chave. Comprometido =
primeiro passo em que uma das 4 hipóteses dá os 16 bytes certos.

É a verdade de referência: o Trigger nunca lê o estado deste atacante; só o controlador central
(QP3) tem informação completa.
"""
from __future__ import annotations

import numpy as np

from .ambiente_limite import Acumulado, progresso_juiz
from .atacante import AtacanteCPA
from .catalogo import Aproveitamento, Modulo
from .simulador import Config, Percepcao, Simulador
from .tracos import BancoTracos, estatisticas_configs, nome_config


class SimuladorCPA(Simulador):
    def __init__(self, cfg: Config, catalogo: dict[str, Modulo], banco: BancoTracos,
                 aproveitamento: Aproveitamento | None = None):
        super().__init__(cfg, catalogo, aproveitamento)
        n_reais = len(cfg.catalogos) if cfg.catalogos else 1
        if cfg.n_setores != n_reais:
            raise ValueError("no nível 1 o número de setores é o de setores reais (sem réplicas)")
        self.banco = banco
        self.atacante = AtacanteCPA(banco, cfg.atacante)
        from .calibracao import com_rho_ef, dados_de, juiz
        self.stats = com_rho_ef(estatisticas_configs(banco), dados_de(cfg))
        self.u_med = juiz(dados_de(cfg))["u_mediana"]
        self.n_reais = n_reais
        self.n_nucleos = 1
        self.at = [Acumulado("rho_ef")]   # composição do que o atacante registrou, com rho_ef/sd (só o central lê)
        # ordem das cifragens: própria semente, separada da ameaça
        self.ordem = np.random.default_rng([cfg.semente, 7919]).permutation(banco.validas)
        self.pos = 0
        self.cifragens = 0
        self.horizonte_passos = len(self.ordem) // cfg.cifragens_por_passo
        self.cifragens_comprometimento: int | None = None
        self.hipotese_comprometimento = ""
        self.cifragens_registradas = 0
        self.soma_corrente = 0.0     # Σ corrente média da configuração ativa (janelas 1 e 11), por passo
        for m in cfg.todos_modulos():
            if nome_config(tuple(self._config_com(m))) not in banco.y:
                raise ValueError(f"sem traços para a configuração com o módulo {m}")

    def _config_com(self, m: str) -> list[str]:
        """Configuração com m no seu setor e os outros setores no módulo inicial (para validar o banco)."""
        mods = [self.cfg.inicial_do_setor(s) for s in range(self.cfg.n_setores)]
        for s in range(self.cfg.n_setores):
            if m in self.cfg.modulos_do_setor(s):
                mods[s] = m
        return mods

    def config_ativa(self) -> str:
        return nome_config(tuple(self.modulo))

    def config_do_nucleo(self, k: int, mods: list | None = None) -> str:
        return nome_config(tuple(mods if mods is not None else self.modulo))

    def progresso_atacante(self, antecipacao: int = 0, fator: float = 1.0) -> np.ndarray:
        """(1, 4): progresso do atacante pelo modelo do juiz aplicado à composição do que ele registrou
        (informação completa; só o controlador central usa). fator < 1 = limite conservador."""
        return progresso_juiz(self.at[0], self.cfg.atacante, self.u_med * fator, antecipacao)[None, :]

    @property
    def encerrado(self) -> bool:
        return self.t >= self.horizonte_passos or self.cifragens_comprometimento is not None


    def avancar(self) -> Percepcao:
        cfg = self.cfg
        self.t += 1
        self._passo_ameaca()
        B = cfg.cifragens_por_passo
        idx = self.ordem[self.pos:self.pos + B]
        self.pos += B
        self.cifragens += len(idx)
        c = self.config_ativa()
        mods_amostra = tuple(self.modulo[s] for s in range(cfg.n_setores))   # módulos durante estas cifragens
        if self.ameaca_ativa:
            self.atacante.observar(idx, c)
            self.at[0].somar(self.stats[c], len(idx))
            self.cifragens_registradas += len(idx)
            if self.cifragens_comprometimento is None:
                quebram = self.atacante.hipoteses_que_quebram()
                if quebram:
                    self.cifragens_comprometimento = self.cifragens
                    self.hipotese_comprometimento = "+".join(quebram)
                    self.t_comprometimento = self.t
        for s in range(cfg.n_setores):
            self.soma_custo_oper += self.cat[self.modulo[s]].custo_oper_rel
        self.soma_corrente += float(np.mean(self.stats[c]["mu"]))
        self._passo_icap()
        y = self.banco.y[c][idx]
        self.ultima = Percepcao(self.t, dict(enumerate(self.modulo)), float(y[:, 0].mean()) / 1e3, len(idx),
                                self.icap_livre, amostras=(idx, y, mods_amostra))
        return self.ultima

    def razao_real(self, setor: int) -> float:
        """Progresso real estimado do atacante (composição real dos traços dele × rho_ef de cada
        configuração, modelo do juiz). Só para as métricas (troca desnecessária); ninguém decide com isto."""
        return float(np.max(progresso_juiz(self.at[0], self.cfg.atacante, self.u_med)))

    def _concluir_troca(self) -> None:
        s, novo = self.icap["setor"], self.icap["novo"]
        troca = self.icap["troca"]
        troca.razao_real_fim = round(self.razao_real(s), 6)
        troca.desnecessaria = troca.razao_real_fim < self.cfg.limiar_desnecessaria
        self.modulo[s] = novo
        self.cifragens_desde_troca[s] = 0
        troca.t_fim = self.t
        self.icap = None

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
            "cifragens_registradas": self.cifragens_registradas,
            "trechos_atacante": self.atacante.n_trechos,
            "corrente_media_mA": round(self.soma_corrente / max(self.t, 1), 3),
        })
        return m
