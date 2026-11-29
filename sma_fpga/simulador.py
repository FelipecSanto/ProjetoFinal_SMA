"""Simulador do ambiente: AES em N setores, adversário, ICAP única e orçamento.

É o "mundo" do SMA, sem nenhuma decisão. O ambiente MASPY (`agentes_maspy.py`)
e o motor em Python puro (`motor.py`) usam este mesmo simulador.

Tempo discreto: 1 passo = `cifragens_por_passo` cifragens do serviço. O protótipo
discretiza um sistema que, na realidade, é dinâmico e contínuo.

Toda grandeza que não vem de dado medido está marcada como SUPOSIÇÃO ou PROJEÇÃO.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .autenticacao import ModuloAssinado, catalogo_assinado, verificar
from .catalogo import MODULOS_PADRAO, Aproveitamento, Modulo


@dataclass
class Config:
    """Parâmetros do cenário. Faixas de sensibilidade no README."""

    n_setores: int = 4                      # SUPOSIÇÃO de modelagem (proposta: N = 2, 4 e 8)
    modulos: tuple = MODULOS_PADRAO         # catálogo de cada setor no modelo antigo (circuito inteiro, 2025.2)
    catalogos: tuple | None = None          # catálogo de cada setor real (2026.2: (('A0','A1','A2'), ('B0','B1','B2')));
                                            # setores além dos reais são réplicas (setor s usa catalogos[s % n_reais])
    modulo_inicial: str = "base"
    cifragens_por_passo: int = 50           # resolução do tempo discreto
    taxa_cifragens_s: float = 10_000.0      # SUPOSIÇÃO: cifragens por segundo do serviço
    t_reconf_ms: float = 38.0               # PROJEÇÃO (0,96 a 83 ms; RELATORIO_DFX §3.4)
    t_verif_ms: float = 0.0                 # SUPOSIÇÃO: tempo de verificar a etiqueta do módulo antes da ICAP
    orcamento: float = 40.0                 # SUPOSIÇÃO: unidades de custo para o horizonte
    custo_troca: float = 1.0                # SUPOSIÇÃO: mesmo bitstream para todos os módulos
    ameaca: str = "continua"                # 'continua' ou 'intermitente'
    p_ataque_inicia: float = 0.02           # SUPOSIÇÃO (intermitente): prob. por passo de começar
    p_ataque_termina: float = 0.05          # SUPOSIÇÃO (intermitente): prob. por passo de parar
    aproveitamento: str = "premissa"        # ver catalogo.Aproveitamento
    fonte_limite: str = "ttd90"             # 'ttd90' (medido, grade), 'n_est' (estimado por rho) ou 'q10' (CPA real)
    limiar_desnecessaria: float = 0.6       # troca desnecessária: traços reais < isso × limite ao concluir
    ataque: str = "contagem"                # 'contagem' (modelo abstrato), 'cpa' (nível 1), 'limite' (nível 2)
    atacante: str = "normalizador"          # 'ingenuo' ou 'normalizador' (níveis 1 e 2)
    passos: int = 1000
    semente: int = 0

    def passos_reconfig(self) -> int:
        """Duração de uma troca em passos: (t_verif + t_reconf) × taxa ÷ cifragens por passo."""
        cifragens = (self.t_verif_ms + self.t_reconf_ms) / 1000.0 * self.taxa_cifragens_s
        # round antes do ceil: 70 ms a 10.000/s dá 700,0000000000001 em ponto flutuante (seriam 15 passos, não 14)
        return max(1, math.ceil(round(cifragens / self.cifragens_por_passo, 9)))

    def modulos_do_setor(self, s: int) -> tuple:
        if self.catalogos:
            return tuple(self.catalogos[s % len(self.catalogos)])
        return tuple(self.modulos)

    def inicial_do_setor(self, s: int) -> str:
        cat = self.modulos_do_setor(s)
        return self.modulo_inicial if self.modulo_inicial in cat else cat[0]

    def todos_modulos(self) -> tuple:
        vistos: list = []
        for s in range(max(self.n_setores, len(self.catalogos or ()))):
            vistos += [m for m in self.modulos_do_setor(s) if m not in vistos]
        return tuple(vistos)


@dataclass
class Troca:
    setor: int
    de: str
    para: str
    t_inicio: int
    t_sinal: int | None
    razao_real_inicio: float          # traços do adversário / limite no momento da decisão
    exposicao_inicio: int             # cifragens desde a última troca (pior caso) na decisão
    t_fim: int | None = None
    razao_real_fim: float | None = None   # traços / limite do módulo antigo ao concluir a troca
    desnecessaria: bool | None = None     # razao_real_fim < limiar_desnecessaria (a troca podia esperar)


@dataclass
class Percepcao:
    """O que o ambiente expõe aos agentes (só o observável)."""

    t: int
    modulo: dict                      # setor -> módulo ativo  (modulo(atual, mod) / estado(atual))
    potencia_W: float                 # consumo total médio do passo (ilustrativo no modelo de contagem)
    n_leituras: int                   # uma leitura de potência por cifragem
    icap_livre: bool
    amostras: tuple | None = None     # (índices das cifragens, corrente em mA nas janelas 1 e 11, módulos ativos
                                      # durante essas cifragens): potencia(W) por cifragem. Os módulos vêm junto
                                      # porque, no passo em que uma troca termina, estado(atual) já é o módulo novo


class Simulador:
    def __init__(self, cfg: Config, catalogo: dict[str, Modulo], aproveitamento: Aproveitamento | None = None):
        faltam = [m for m in cfg.todos_modulos() if m not in catalogo]
        if faltam:
            raise ValueError(f"módulos fora do catálogo: {faltam}")
        self.cfg = cfg
        self.cat = catalogo
        self.apr = aproveitamento or Aproveitamento(cfg.aproveitamento)
        self.rng = np.random.default_rng(cfg.semente)
        n = cfg.n_setores
        self.t = 0
        self.modulo = [cfg.inicial_do_setor(s) for s in range(n)]
        self.assinados = catalogo_assinado(cfg.todos_modulos())   # catálogo fechado, com etiqueta de autenticação
        self.tracos_adv = [0.0] * n            # traços úteis do adversário contra cada setor
        self.cifragens_desde_troca = [0] * n   # verdade de referência da premissa (pior caso)
        self.excedido = [False] * n
        self.ameaca_ativa = cfg.ameaca == "continua"
        self.icap: dict | None = None          # troca em andamento
        self.orcamento = float(cfg.orcamento)
        self.d_reconfig = cfg.passos_reconfig()
        # registros (verdade do ambiente, para as métricas)
        self.trocas: list[Troca] = []
        self.recusas: dict[str, int] = {"icap_ocupada": 0, "sem_orcamento": 0, "mesmo_modulo": 0, "autenticacao": 0}
        self.violacoes = 0
        self.violacoes_regime = 0               # novas violações depois do aquecimento
        self.passos_excedidos_regime = 0        # setor×passo acima do limite depois do aquecimento
        lim_max = max(self.limite(m) for m in cfg.todos_modulos())
        self.aquecimento = math.ceil(2 * lim_max / cfg.cifragens_por_passo)
        self.t_comprometimento: int | None = None
        self.passos_excedidos = 0
        self.max_razao = 0.0
        self.passos_ameaca = 0
        self.soma_custo_oper = 0.0
        self.passos_icap_ocupada = 0
        self.ultima: Percepcao | None = None

    # ---------------------------------------------------------------- utilidades
    def limite(self, modulo: str) -> float:
        from .logica import _limite
        return _limite(self.cat[modulo], self.cfg.fonte_limite)

    def razao_real(self, setor: int) -> float:
        return self.tracos_adv[setor] / self.limite(self.modulo[setor])

    @property
    def icap_livre(self) -> bool:
        return self.icap is None

    # ---------------------------------------------------------------- dinâmica
    def avancar(self) -> Percepcao:
        """Um passo: ameaça, cifragens, adversário, ICAP. Devolve a percepção do passo."""
        cfg = self.cfg
        self.t += 1
        self._passo_ameaca()
        n = cfg.cifragens_por_passo
        for s in range(cfg.n_setores):
            self.cifragens_desde_troca[s] += n
            if self.ameaca_ativa:
                self.tracos_adv[s] += n
            r = self.razao_real(s)
            self.max_razao = max(self.max_razao, r)
            if r >= 1.0:
                self.passos_excedidos += 1
                self.passos_excedidos_regime += int(self.t > self.aquecimento)
                if not self.excedido[s]:
                    self.excedido[s] = True
                    self.violacoes += 1
                    self.violacoes_regime += int(self.t > self.aquecimento)
                    if self.t_comprometimento is None:
                        self.t_comprometimento = self.t
            self.soma_custo_oper += self.cat[self.modulo[s]].custo_oper_rel
        self._passo_icap()
        # potência ilustrativa: média das correntes dos módulos ativos (Vccint ≈ 1,0 V)
        media = np.mean([self.cat[m].corrente_media_mA for m in self.modulo]) / 1e3
        desvio = np.mean([self.cat[m].corrente_desvio_uA for m in self.modulo]) / 1e6 / math.sqrt(n)
        potencia = float(media + desvio * self.rng.standard_normal())
        self.ultima = Percepcao(self.t, dict(enumerate(self.modulo)), potencia, n, self.icap_livre)
        return self.ultima

    def _passo_ameaca(self) -> None:
        """Ameaça contínua ou intermitente (cadeia de Markov de dois estados)."""
        cfg = self.cfg
        if cfg.ameaca == "intermitente":
            if self.ameaca_ativa:
                if self.rng.random() < cfg.p_ataque_termina:
                    self.ameaca_ativa = False
            elif self.rng.random() < cfg.p_ataque_inicia:
                self.ameaca_ativa = True
        self.passos_ameaca += int(self.ameaca_ativa)

    def _passo_icap(self) -> None:
        """A troca em andamento avança; o setor roda o módulo antigo até concluir."""
        if self.icap is not None:
            self.passos_icap_ocupada += 1
            self.icap["restante"] -= 1
            if self.icap["restante"] <= 0:
                self._concluir_troca()

    @property
    def encerrado(self) -> bool:
        """Fim do cenário antes de cfg.passos (no modelo de contagem, nunca)."""
        return False

    def _concluir_troca(self) -> None:
        s, novo = self.icap["setor"], self.icap["novo"]
        antigo = self.modulo[s]
        troca = self.icap["troca"]
        troca.razao_real_fim = round(self.tracos_adv[s] / self.limite(antigo), 6)
        troca.desnecessaria = troca.razao_real_fim < self.cfg.limiar_desnecessaria
        self.modulo[s] = novo
        self.tracos_adv[s] *= self.apr.fator(antigo, novo)
        self.cifragens_desde_troca[s] = 0
        self.excedido[s] = self.razao_real(s) >= 1.0
        self.icap["troca"].t_fim = self.t
        self.icap = None

    # ---------------------------------------------------------------- ação
    def trocarmodulo(self, novo: str, setor: int, t_sinal: int | None = None,
                     pacote: ModuloAssinado | None = None) -> tuple[bool, str]:
        """Ação trocarmodulo(new, setor): verifica a etiqueta do módulo e o carrega pela ICAP (ocupa d passos).

        `pacote` é o bitstream parcial com a etiqueta. Sem ele, usa o do catálogo fechado (caminho normal).
        Um pacote sem etiqueta, adulterado ou assinado com outra chave é recusado ('autenticacao').
        """
        if novo not in self.cfg.modulos_do_setor(setor):
            raise ValueError(f"módulo {novo} fora do catálogo do setor")
        pacote = pacote if pacote is not None else self.assinados[novo]
        if pacote.nome != novo or not verificar(pacote):
            self.recusas["autenticacao"] += 1
            return False, "autenticacao"
        if self.icap is not None:
            self.recusas["icap_ocupada"] += 1
            return False, "icap_ocupada"
        if novo == self.modulo[setor]:
            self.recusas["mesmo_modulo"] += 1
            return False, "mesmo_modulo"
        if self.cfg.custo_troca > self.orcamento + 1e-9:
            self.recusas["sem_orcamento"] += 1
            return False, "sem_orcamento"
        self.orcamento -= self.cfg.custo_troca
        razao = self.razao_real(setor)
        troca = Troca(setor, self.modulo[setor], novo, self.t, t_sinal, round(razao, 6),
                      self.cifragens_desde_troca[setor])
        self.trocas.append(troca)
        self.icap = {"setor": setor, "novo": novo, "restante": self.d_reconfig, "troca": troca}
        return True, "ok"

    def configurar_inicial(self, modulos: dict[int, str]) -> None:
        """Configuração antes da execução (sem custo nem ICAP), p. ex. 'fixar o mais seguro'."""
        for s, m in modulos.items():
            if m not in self.cfg.modulos_do_setor(s):
                raise ValueError(m)
            self.modulo[s] = m

    # ---------------------------------------------------------------- métricas
    def metricas(self) -> dict:
        cfg = self.cfg
        concluidas = [tr for tr in self.trocas if tr.t_fim is not None]
        lat = [tr.t_fim - tr.t_sinal for tr in concluidas if tr.t_sinal is not None]
        espera = [tr.t_inicio - tr.t_sinal for tr in self.trocas if tr.t_sinal is not None]
        n_passos = max(1, self.t)
        return {
            "passos": self.t,
            "comprometido": int(self.t_comprometimento is not None),
            "t_comprometimento": self.t_comprometimento if self.t_comprometimento is not None else "",
            "violacoes": self.violacoes,
            "violacoes_regime": self.violacoes_regime,
            "comprometido_regime": int(self.passos_excedidos_regime > 0),
            "frac_setor_passos_excedidos": self.passos_excedidos / (n_passos * cfg.n_setores),
            "max_razao_tracos_limite": round(self.max_razao, 4),
            "n_trocas": len(self.trocas),
            "trocas_desnecessarias": sum(bool(tr.desnecessaria) for tr in concluidas),
            "orcamento_gasto": round(cfg.orcamento - self.orcamento, 4),
            "tempo_reconfig_ms_projecao": round(len(self.trocas) * cfg.t_reconf_ms, 3),
            "custo_oper_medio_rel": round(self.soma_custo_oper / (n_passos * cfg.n_setores), 4),
            "latencia_sinal_troca_passos": round(float(np.mean(lat)), 3) if lat else "",
            "espera_icap_passos": round(float(np.mean(espera)), 3) if espera else "",
            "recusas_icap_ocupada": self.recusas["icap_ocupada"],
            "recusas_autenticacao": self.recusas["autenticacao"],
            "frac_tempo_icap_ocupada": round(self.passos_icap_ocupada / n_passos, 4),
            "frac_tempo_ameaca": round(self.passos_ameaca / n_passos, 4),
            "passos_reconfig": self.d_reconfig,
        }
