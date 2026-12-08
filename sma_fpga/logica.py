"""Raciocínio dos três agentes, sem dependência do MASPY.

Os agentes MASPY (`agentes_maspy.py`) delegam a decisão a estas classes, e o motor
em Python puro (`motor.py`) usa as mesmas classes. Assim as duas execuções tomam
as mesmas decisões (há um teste que confere isso).

Nomes seguem o PEAS da proposta:
  - Trigger: percebe potencia(W) e estado(atual); mantém estado(passado) com a
    exposição por setor; envia `sinal` com urgência à Escolha.
  - Setor: percebe modulo(atual, mod); mantém o `catalogo`; envia `melhor_troca`
    sempre que o módulo ativo muda; U(m) = w1·ganho_seguranca − w2·custo_reconfig − w3·custo_oper.
  - Escolha: recebe `sinal` e `melhor_troca`; percebe o estado da ICAP; mantém o
    `orcamento` e a proposta mais recente de cada setor; executa trocarmodulo(new, setor).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .catalogo import Aproveitamento, Modulo


@dataclass
class ParametrosSMA:
    """Parâmetros de decisão. Todos são SUPOSIÇÃO; faixas no README."""

    w1: float = 1.0          # peso do ganho de segurança
    w2: float = 0.1          # peso do custo de reconfiguração
    w3: float = 0.5          # peso do custo de operação (corrente relativa à base, módulo ativo)
    limiar: float = 0.6      # Trigger: sinaliza quando exposição ≥ limiar × limite do módulo
    niveis: tuple = (0.6, 0.8, 0.95)   # níveis de urgência; reenvia só quando o nível sobe
    r_frescor: float = 0.5   # Setor: penalidade de módulo usado há pouco (1 − r^idade)
    fonte_limite: str = "ttd90"
    antecipacao: int = 0     # Trigger: cifragens que uma troca leva (d × B); prevê a exposição no FIM da troca.
                             # 0 = como no PI §6 original; nos níveis 1 e 2 usa-se d × B (os dois Triggers iguais).
    reserva_diversidade: bool = True    # Setor (regra do SMA desde 06/12/2026): se NENHUM módulo protege além da troca
                             # (limite ≤ antecipação), ainda propõe o de melhor utilidade entre os que têm traços
                             # diversos, e o SMA continua alternando módulos (protege contra o atacante ingênuo, que
                             # mistura traços de configurações diferentes). False = regra original: não propõe nada
                             # e o SMA vira o módulo fixo (só muda algo quando a troca leva ≥ o menor limite do catálogo).
    atraso_sinal: int = 0    # sensibilidade (atraso de disparo): passos entre o Trigger sinalizar e a Escolha receber o
                             # sinal (0 = sem atraso, a regra do SMA). Só o motor usa: nenhuma decisão muda com 0.

    def __post_init__(self):
        self.niveis = tuple(sorted(set((self.limiar,) + tuple(n for n in self.niveis if n > self.limiar))))


@dataclass(frozen=True)
class MelhorTroca:
    """Mensagem melhor_troca(setor, ativo, novo, utilidade, custo)."""

    setor: int
    ativo: str
    novo: str
    utilidade: float
    custo: float


@dataclass(frozen=True)
class Sinal:
    """Mensagem sinal(setor, urgência, módulo). Urgência = exposição / limite do módulo ativo.

    O módulo a que o sinal se refere vai junto, para a Escolha descartar sinais de um
    módulo que já foi trocado (o Trigger continua sinalizando enquanto a troca está na ICAP).
    """

    setor: int
    urgencia: float
    modulo: str


@dataclass(frozen=True)
class Decisao:
    setor: int
    novo: str
    custo: float
    t_sinal: int


def _limite(m: Modulo, fonte: str) -> float:
    """Limite de traços do módulo segundo a fonte: 'ttd90' (Jean), 'n_est' (fórmula) ou 'q10'
    (quantil de 10% das cifragens até a chave no CPA real; cai para o TTD90 se não houver)."""
    if fonte == "q10":
        return float(m.limite_q10 or m.limite_tracos)
    return float(m.limite_tracos if fonte == "ttd90" else m.n_est)


# ============================================================================ Setor
class LogicaSetor:
    """Agente de Setor (utilidade): escolhe o módulo de maior utilidade do seu catálogo.

    ganho_seguranca(m) = (limite(m) − a) / (maior limite do catálogo − a)   # proteção útil relativa
                         × diversidade(ativo, m)                   # 0 se os traços do ativo servem para m
                         × frescor(m)                              # 1 se nunca usado; 1 − r^idade se usado
    a = antecipação (cifragens que uma troca leva). Por quê: o Trigger pede a próxima troca quando
    exposição + a chega ao limite, então um módulo protege, depois de entrar, só limite − a cifragens.
    Um módulo com limite ≤ a já chega vencido (o Trigger pede outra troca no mesmo passo): ganho 0, e o
    Setor nem o considera candidato; se nenhum outro módulo protege além da troca, não propõe nada. Com
    a = 0 (PI §6 original) é a fórmula antiga, limite(m) / maior limite.
    idade = quantas trocas deste setor desde que m deixou de ser o ativo (o adversário
    pode ainda guardar traços coletados sob m).
    custo_reconfig = custo da troca (mesmo bitstream para todos: SUPOSIÇÃO).
    custo_oper = corrente média relativa à base com o módulo ativo (janelas 1 e 11, estimativa do Vivado;
    catálogo). Não é a área: no DFX, a região reconfigurável de cada setor tem tamanho fixo e precisa
    caber o maior módulo do catálogo (UG909), então a área reservada não muda com o módulo ativo.
    """

    def __init__(self, setor: int, catalogo: dict[str, Modulo], modulos: tuple, params: ParametrosSMA,
                 custo_troca: float = 1.0, aproveitamento: Aproveitamento | None = None):
        self.setor = setor
        self.catalogo = {m: catalogo[m] for m in modulos}   # dado interno 'catálogo'
        self.params = params
        self.custo_troca = custo_troca
        self.apr = aproveitamento or Aproveitamento("premissa")
        self.ativo: str | None = None
        self.n_trocas = 0
        self.ultimo_uso: dict[str, int] = {}                 # módulo -> nº da troca em que deixou de ser ativo
        self.lim_max = max(_limite(m, params.fonte_limite) for m in self.catalogo.values())
        self.antecipacao = float(params.antecipacao)

    def frescor(self, m: str) -> float:
        if m not in self.ultimo_uso:
            return 1.0
        idade = self.n_trocas - self.ultimo_uso[m] + 1
        return 1.0 - self.params.r_frescor ** idade

    def protecao_util(self, m: str) -> float:
        """Fração da maior proteção útil do catálogo: (limite(m) − antecipação) / (maior limite − antecipação)."""
        a = self.antecipacao
        if self.lim_max <= a:
            return 0.0
        return max(0.0, _limite(self.catalogo[m], self.params.fonte_limite) - a) / (self.lim_max - a)

    def ganho_seguranca(self, m: str) -> float:
        diversidade = 1.0 - self.apr.fator(self.ativo, m)
        return self.protecao_util(m) * diversidade * self.frescor(m)

    def utilidade(self, m: str) -> float:
        p = self.params
        return (p.w1 * self.ganho_seguranca(m)
                - p.w2 * self.custo_troca
                - p.w3 * self.catalogo[m].custo_oper_rel)

    def perceber_modulo(self, modulo_atual: str) -> MelhorTroca | None:
        """Percepto modulo(atual, mod). Devolve a nova melhor troca se o módulo mudou."""
        if modulo_atual == self.ativo:
            return None
        if self.ativo is not None:
            self.n_trocas += 1
            self.ultimo_uso[self.ativo] = self.n_trocas
        self.ativo = modulo_atual
        # candidatos: os outros módulos que protegem além da própria troca (limite > antecipação)
        candidatos = [m for m in self.catalogo if m != modulo_atual and self.protecao_util(m) > 0.0]
        if not candidatos and self.params.reserva_diversidade:
            # reserva: nenhum protege além da troca; fica a diversidade (os traços do ativo não servem para m)
            candidatos = [m for m in self.catalogo if m != modulo_atual and 1.0 - self.apr.fator(self.ativo, m) > 0.0]
        if not candidatos:
            return None
        # empate: ordem do catálogo (determinístico)
        melhor = max(candidatos, key=lambda m: (round(self.utilidade(m), 12), -list(self.catalogo).index(m)))
        return MelhorTroca(self.setor, modulo_atual, melhor, round(self.utilidade(melhor), 6), self.custo_troca)


# ============================================================================ Trigger
class LogicaTrigger:
    """Agente Trigger (objetivos): garantir que nenhum setor chegue ao limite de traços.

    Premissa: a exposição de cada setor = cifragens desde a última troca daquele setor,
    no pior caso (o adversário registrou todas). Não é medida: o Trigger conta as
    leituras de potencia(W), uma por cifragem, e zera a contagem do setor quando
    percebe, por estado(atual), que o módulo dele mudou.
    """

    def __init__(self, n_setores: int, catalogo: dict[str, Modulo], params: ParametrosSMA):
        self.params = params
        self.limites = {m: _limite(mod, params.fonte_limite) for m, mod in catalogo.items()}
        self.exposicao = [0] * n_setores          # estado(passado): exposição por setor
        self.modulo: list[str | None] = [None] * n_setores
        self.nivel_enviado = [0] * n_setores
        self.historico: list[tuple] = []          # estado(passado): (setor, módulo, exposição ao trocar)
        self.potencias: list[float] = []          # estado(passado): histórico de consumo (W)

    def nivel(self, razao: float) -> int:
        return sum(razao >= n for n in self.params.niveis)

    def perceber(self, estado_atual: dict, potencia_W: float, n_leituras: int, amostras=None) -> list[Sinal]:
        """Perceptos estado(atual) e potencia(W). Devolve os sinais a enviar (ordem dos setores)."""
        self.potencias.append(potencia_W)
        sinais = []
        for s in range(len(self.exposicao)):
            mod = estado_atual[s]
            self.exposicao[s] += n_leituras
            if self.modulo[s] is not None and mod != self.modulo[s]:
                self.historico.append((s, self.modulo[s], self.exposicao[s]))
                self.exposicao[s] = 0
                self.nivel_enviado[s] = 0
            self.modulo[s] = mod
            razao = (self.exposicao[s] + self.params.antecipacao) / self.limites[mod]
            nv = self.nivel(razao)
            if nv > self.nivel_enviado[s]:
                self.nivel_enviado[s] = nv
                sinais.append(Sinal(s, round(razao, 6), mod))
        return sinais


HIPOTESES = ("reg_load", "sbox_load", "reg_last", "sbox_last")


def hipoteses_por_papel(n_reais: int) -> tuple:
    """Hipóteses que cada setor real responde. 1 setor (circuito inteiro): todas. 2 setores (2026.2):
    setor A (S-boxes) -> sbox_*; setor B (registrador + AddRoundKey) -> reg_*. As hipóteses do Jean têm
    o nome do elemento físico cuja comutação modelam; a atribuição é SUPOSIÇÃO conferida com os dados
    (catálogo por setor: trocar só o setor muda as hipóteses dele)."""
    if n_reais == 1:
        return (HIPOTESES,)
    if n_reais == 2:
        return (("sbox_load", "sbox_last"), ("reg_load", "reg_last"))
    raise ValueError(n_reais)


class LogicaTriggerSombra:
    """Agente Trigger com previsão por "atacante sombra".

    Percebe potencia(W) de cada cifragem e estado(atual). Roda o CPA do Jean, com a chave conhecida,
    sobre os traços que ELE percebeu (suposição: sensor interno de consumo), por hipótese, e prevê
    quanto falta para o atacante ter a chave: progresso(h) = N ÷ (kappa × N previsto pela correlação
    do palpite certo). Não lê o estado do atacante do ambiente. Como a sombra é o CPA normalizador
    sobre todos os trechos, ela vê o efeito "pausa": trocar não zera o que já foi coletado para uma
    hipótese, só deixa de alimentá-la (e os traços novos a diluem).

    Urgência do setor = maior progresso entre as hipóteses que o setor responde (hipoteses_por_papel).
    Sinaliza quando o nível sobe. Depois de uma troca do setor, só volta a sinalizar se a urgência
    SUBIR em relação à da troca (+0,05): se a evidência antiga só está decaindo, não pede outra troca;
    se o módulo novo também alimenta o atacante, pede. Abaixo de 0,8 × limiar, tudo volta a zero.
    """

    def __init__(self, n_setores: int, n_reais: int, previsor, params: ParametrosSMA):
        self.params = params
        self.previsor = previsor
        self.n_reais = n_reais
        papeis = hipoteses_por_papel(n_reais)
        self.hip_idx = [[HIPOTESES.index(h) for h in papeis[s % n_reais]] for s in range(n_setores)]
        self.urgencia = [0.0] * n_setores          # estado(passado): previsão por setor
        self.modulo: list[str | None] = [None] * n_setores
        self.nivel_enviado = [0] * n_setores
        self.urg_troca: list[float | None] = [None] * n_setores   # urgência quando o módulo do setor mudou
        self.historico: list[tuple] = []          # (setor, módulo, urgência ao trocar)
        self.potencias: list[float] = []

    def nivel(self, razao: float) -> int:
        return sum(razao >= n for n in self.params.niveis)

    def perceber(self, estado_atual: dict, potencia_W: float, n_leituras: int, amostras=None) -> list[Sinal]:
        self.potencias.append(potencia_W)
        n = len(self.urgencia)
        if amostras is not None:
            self.previsor.observar(amostras, tuple(estado_atual[s] for s in range(n)))
        prog = np.atleast_2d(self.previsor.progresso(self.params.antecipacao))
        sinais = []
        for s in range(n):
            mod = estado_atual[s]
            nucleo = min(s // self.n_reais, prog.shape[0] - 1)
            urg = float(max(prog[nucleo, j] for j in self.hip_idx[s]))
            if self.modulo[s] is not None and mod != self.modulo[s]:
                self.historico.append((s, self.modulo[s], round(self.urgencia[s], 4)))
                self.urg_troca[s] = urg
                self.nivel_enviado[s] = 0
            self.modulo[s] = mod
            self.urgencia[s] = urg
            if urg < 0.8 * self.params.limiar:
                self.nivel_enviado[s] = 0
                self.urg_troca[s] = None
            nv = self.nivel(urg)
            subiu = self.urg_troca[s] is None or urg >= self.urg_troca[s] + 0.05
            if nv > self.nivel_enviado[s] and subiu:
                self.nivel_enviado[s] = nv
                sinais.append(Sinal(s, round(urg, 6), mod))
        return sinais


# ============================================================================ Escolha
class LogicaEscolha:
    """Agente de Escolha (utilidade): qual setor reconfigurar e em que ordem.

    Guarda a proposta mais recente de cada setor e os sinais pendentes. A cada passo,
    se a ICAP está livre, atende o setor de maior urgência (desempate: proposta mais
    antiga, isto é, setor há mais tempo com o mesmo módulo; depois o índice). Adia se
    a ICAP está ocupada; descarta o pedido se o custo excede o orçamento.
    """

    def __init__(self, n_setores: int, orcamento: float):
        self.orcamento = float(orcamento)        # dado interno 'orçamento'
        self.propostas: dict[int, tuple[MelhorTroca, int]] = {}   # setor -> (proposta, t recebida)
        self.pendentes: dict[int, tuple[float, int, str]] = {}    # setor -> (urgência, t do 1º sinal, módulo)
        self.adiamentos = 0                      # contenção: decisões adiadas por ICAP ocupada
        self.descartes = 0                       # pedidos descartados por orçamento
        self.obsoletos = 0                       # sinais de um módulo que já foi trocado
        self.n_setores = n_setores

    def receber_proposta(self, p: MelhorTroca, t: int) -> None:
        self.propostas[p.setor] = (p, t)

    def receber_sinal(self, sig: Sinal, t: int) -> None:
        urg, t0, mod = self.pendentes.get(sig.setor, (0.0, t, sig.modulo))
        if mod != sig.modulo:                    # sinal sobre outro módulo: recomeça
            urg, t0 = 0.0, t
        self.pendentes[sig.setor] = (max(urg, sig.urgencia), t0, sig.modulo)

    def decidir(self, t: int, icap_livre: bool, modulos_atuais: dict) -> Decisao | None:
        if not self.pendentes:
            return None
        if not icap_livre:
            self.adiamentos += 1
            return None
        ordem = sorted(self.pendentes, key=lambda s: (-self.pendentes[s][0],
                                                       self.propostas.get(s, (None, t))[1], s))
        for s in ordem:
            if self.pendentes[s][2] != modulos_atuais[s]:
                self.obsoletos += 1                # o módulo já mudou: sinal vencido
                del self.pendentes[s]
                continue
            if s not in self.propostas:
                continue
            p, _ = self.propostas[s]
            if p.ativo != modulos_atuais[s]:
                continue                          # proposta velha: espera a nova do setor
            if p.custo > self.orcamento + 1e-9:
                self.descartes += 1
                del self.pendentes[s]
                continue
            _, t_sinal, _ = self.pendentes.pop(s)
            self.orcamento -= p.custo
            return Decisao(s, p.novo, p.custo, t_sinal)
        return None

    def estornar(self, d: Decisao) -> None:
        """Se o ambiente recusar a troca, devolve o custo e a pendência."""
        self.orcamento += d.custo
        self.pendentes.setdefault(d.setor, (1.0, d.t_sinal, ""))
