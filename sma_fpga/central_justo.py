"""Controlador central "justo" (QP3): a mesma informação do SMA, com a decisão centralizada.

O central informado (`politicas.CentralInformado`) vê o que nenhum agente vê (se a ameaça está ativa, a composição
dos traços do atacante e o rho de cada combinação pelo modelo do juiz). Este central vê só o que o SMA vê, para que a
diferença entre ele e o SMA seja a organização (decisão distribuída ou centralizada, mensagens), não a informação.

Montagem (antes da execução, em `motor.montar_central_justo`): recebe as mesmas peças que o SMA monta em
`criar_trigger` e `crenca_do_setor`, ou seja, o Trigger da variante (contagem ou sombra, com o previsor dele), os
Setores (catálogo por módulo com limite q10 e corrente, crença de diversidade, proteção útil e peso da corrente) e os
parâmetros (antecipação, limiar), mais o orçamento, o custo de uma troca e quantos passos ela ocupa a ICAP. Não
recebe o simulador.

Execução: `decidir(perc)` recebe só a Percepcao (módulos ativos, ICAP livre ou ocupada, amostras de potência). Guarda
o próprio histórico (o estado do Trigger, isto é, as cifragens desde a última troca de cada setor ou a sombra, e o
orçamento que já gastou). Supõe a ameaça sempre ativa (pior caso), como os Triggers.

O que é igual ao SMA:
  - a urgência de cada setor é a do Trigger da mesma variante: contagem, (exposição + antecipação) ÷ limite do módulo
    ativo; sombra, o progresso previsto pelo CPA com a chave conhecida sobre a potência percebida, com a mesma
    histerese depois de uma troca (o setor só volta a contar quando a urgência sobe 0,05 acima da que tinha na troca);
  - o módulo novo de cada setor é o de maior utilidade do Setor (proteção útil = limite − antecipação, diversidade,
    frescor, custo da troca e w3 × corrente), o mesmo que o Setor proporia.
O que muda (o que um central faz melhor por ver todos os setores de uma vez):
  - com a ICAP livre, avalia todos os setores que têm para onde trocar, cada um com o módulo do Setor, e escolhe o que
    deixa a menor urgência máxima projetada entre todos os setores, olhando esta troca e a próxima que a fila da ICAP
    permite (`projetar`; empatada a máxima, a menor segunda, e assim por diante); desempate pela corrente do módulo
    novo, depois pelo índice;
  - troca se algum setor passou do limiar ou, antes do limiar, se o plano sem troca mostra que um setor passaria do
    limite (urgência > 1) enquanto a ICAP estivesse ocupada com outro e trocar agora diminui a urgência máxima projetada
    (`conflito_sem_troca`);
  - não troca quando nenhuma urgência passa do limiar e o plano não mostra esse conflito.

Por que o módulo vem do Setor e não do plano: a urgência projetada de um setor não depende do módulo que entra (nem o
SMA nem este central conhecem o vazamento de um módulo antes de ele entrar; só o limite do catálogo), então os outros
módulos de um mesmo setor dariam o mesmo plano. Escolher entre eles por outra regra mudaria o valor do módulo, e a
comparação com o SMA misturaria o efeito da organização com o de outro critério de módulo.

Mensagens: nenhuma. O central é um decisor só: percebe o ambiente como os agentes (percepto não conta como
mensagem, nem no SMA) e é ele mesmo quem manda trocar, então não precisa que os setores lhe contem nada. Até
10/12/2026 contava-se 1 relato por setor por passo, uma suposição que inflava o número e favorecia o SMA.

Latência: contada como a do SMA, desde o passo em que a urgência do setor passou do limiar (quando o Trigger
sinalizaria) até a troca terminar, com a espera pela ICAP. Numa troca antecipada (abaixo do limiar), conta desde a
decisão.
"""
from __future__ import annotations

import math

import numpy as np

from .logica import LogicaSetor, LogicaTrigger, LogicaTriggerSombra, ParametrosSMA
from .simulador import Percepcao

HISTERESE_SOMBRA = 0.05   # a mesma do LogicaTriggerSombra (subiu = urgência ≥ a da troca + 0,05)


def projetar(u: list, r: list, primeiro: int, elegiveis: list, dB: float) -> tuple:
    """Urgências projetadas dos setores elegíveis se `primeiro` começa a trocar agora, da maior para a menor.

    u[j]: urgência agora (já projetada para o fim de uma troca que começasse agora); r[j]: quanto ela sobe por
    cifragem; dB: cifragens que uma troca ocupa a ICAP. O `primeiro` termina a troca com u[primeiro]. Quando a ICAP
    libera (t + d), a troca seguinte vai para o setor que, deixado para depois, chegaria mais alto em t + 2d (é a
    escolha que minimiza o máximo); ele começa com u + dB·r. Os demais só podem começar a partir de t + 2d: u + 2·dB·r.
    Os setores sem módulo para onde trocar não entram (nenhuma escolha muda o que acontece com eles).

    O plano é comparado pela ordem lexicográfica desta tupla: a menor urgência máxima e, empatada a máxima, a menor
    segunda, e assim por diante. Só a máxima não basta: com três setores igualmente urgentes, quem fica para depois
    domina o máximo em todas as opções, e o desempate escolheria qualquer troca, até a de um setor sem urgência."""
    vals = [u[primeiro]]
    resto = [j for j in elegiveis if j != primeiro]
    if resto:
        em_2d = {j: u[j] + 2 * dB * r[j] for j in resto}
        seg = max(resto, key=lambda j: (em_2d[j], -j))
        vals.append(u[seg] + dB * r[seg])
        vals += [em_2d[j] for j in resto if j != seg]
    return tuple(sorted((round(v, 9) for v in vals), reverse=True))


def conflito_sem_troca(u: list, r: list, elegiveis: list, d: int, B: int, limiar: float) -> float | None:
    """Plano sem troca agora: cada setor troca quando chega ao limiar, um por vez na ICAP (d passos cada). Se o segundo
    setor a chegar ao limiar precisar da ICAP enquanto o primeiro troca e só puder começar com urgência > 1 (passaria do
    limite antes de a troca dele terminar), devolve essa urgência; senão None. Olha só as duas próximas trocas."""
    def passos_ate_o_limiar(j: int) -> float:
        if u[j] >= limiar:
            return 0
        if r[j] <= 0:
            return math.inf
        return math.ceil((limiar - u[j]) / (B * r[j]) - 1e-9)

    tau = {j: passos_ate_o_limiar(j) for j in elegiveis}
    ordem = sorted(elegiveis, key=lambda j: (tau[j], -u[j], j))
    if len(ordem) < 2:
        return None
    a, b = ordem[0], ordem[1]
    if tau[a] > d or tau[b] > tau[a] + d:
        return None
    ub = u[b] + (tau[a] + d) * B * r[b]
    return ub if ub > 1.0 else None


class CentralJusto:
    """Ver o docstring do módulo. `decidir(perc)` recebe só a percepção; não há referência ao simulador."""

    def __init__(self, variante: str, trigger, setores: list[LogicaSetor], params: ParametrosSMA, d_passos: int,
                 cifragens_por_passo: int, orcamento: float, custo_troca: float):
        if variante == "contagem" and not isinstance(trigger, LogicaTrigger):
            raise TypeError("a variante contagem usa o LogicaTrigger")
        if variante == "sombra" and not isinstance(trigger, LogicaTriggerSombra):
            raise TypeError("a variante sombra usa o LogicaTriggerSombra")
        self.variante = variante
        self.nome = f"central_justo_{variante}"
        self.trigger = trigger
        self.setores = setores
        self.n = len(setores)
        self.limiar = params.limiar
        self.ant = float(params.antecipacao)
        self.d = int(d_passos)
        self.B = int(cifragens_por_passo)
        self.orcamento = float(orcamento)
        self.custo = float(custo_troca)
        self.proposta: list[str | None] = [None] * self.n     # módulo que o Setor proporia (maior utilidade)
        self.mensagens = 0                                    # decisor único: não troca mensagens
        self.cruzou: list[int | None] = [None] * self.n       # passo em que a urgência do setor passou do limiar
        self._modulo_visto: list[str | None] = [None] * self.n
        self.antecipadas = 0                                  # trocas de um setor abaixo do limiar
        self.decisoes: list[tuple] = []                       # (t, setor, novo, urgência, motivo)

    # ------------------------------------------------------------ percepção (a mesma do SMA)
    def _perceber(self, perc: Percepcao) -> None:
        for ag in self.setores:
            mod = perc.modulo[ag.setor]
            if mod != ag.ativo:
                p = ag.perceber_modulo(mod)
                self.proposta[ag.setor] = p.novo if p is not None else None
        self.trigger.perceber(perc.modulo, perc.potencia_W, perc.n_leituras, perc.amostras)

    def urgencias(self, modulos: dict) -> tuple[list[float], list[float]]:
        """(u, r): urgência de cada setor agora, na percepção do Trigger, e quanto ela sobe por cifragem."""
        tr, n, dB = self.trigger, self.n, self.d * self.B
        if isinstance(tr, LogicaTriggerSombra):
            prog2 = np.atleast_2d(tr.previsor.progresso(self.ant + dB))
            u, r = [], []
            for s in range(n):
                us = tr.urgencia[s]
                armado = tr.urg_troca[s] is None or us >= tr.urg_troca[s] + HISTERESE_SOMBRA
                nucleo = min(s // tr.n_reais, prog2.shape[0] - 1)
                u2 = float(max(prog2[nucleo, j] for j in tr.hip_idx[s]))
                u.append(us if armado else 0.0)
                r.append(max(0.0, (u2 - us) / dB) if armado else 0.0)
            return u, r
        lim = [tr.limites[modulos[s]] for s in range(n)]
        return [(tr.exposicao[s] + self.ant) / lim[s] for s in range(n)], [1.0 / lim[s] for s in range(n)]

    def _marcar_cruzamentos(self, perc: Percepcao, u: list) -> None:
        for s in range(self.n):
            if perc.modulo[s] != self._modulo_visto[s]:       # o setor trocou: o aviso anterior acabou
                self._modulo_visto[s] = perc.modulo[s]
                self.cruzou[s] = None
            if self.cruzou[s] is None and u[s] >= self.limiar:
                self.cruzou[s] = perc.t

    def quando_cruzou(self, setor: int, agora: int) -> int:
        """Passo a partir do qual se conta a latência de uma troca do setor decidida em `agora`."""
        return agora if self.cruzou[setor] is None else self.cruzou[setor]

    # ------------------------------------------------------------ decisão (a organização)
    def decidir(self, perc: Percepcao) -> list:
        self._perceber(perc)
        u, r = self.urgencias(perc.modulo)
        self._marcar_cruzamentos(perc, u)                     # só para medir a latência; não muda a decisão
        if not perc.icap_livre or self.custo > self.orcamento + 1e-9:
            return []
        eleg = [s for s in range(self.n) if self.proposta[s] is not None]
        if not eleg:
            return []
        dB = self.d * self.B
        plano = {s: projetar(u, r, s, eleg, dB) for s in eleg}
        melhor = min(eleg, key=lambda s: (plano[s], self.setores[s].catalogo[self.proposta[s]].custo_oper_rel, s))
        if not any(u[s] >= self.limiar for s in eleg):
            ub = conflito_sem_troca(u, r, eleg, self.d, self.B, self.limiar)
            if ub is None or plano[melhor][0] >= ub - 1e-12:
                return []
        novo = self.proposta[melhor]
        self.orcamento -= self.custo
        antecipada = u[melhor] < self.limiar
        self.antecipadas += int(antecipada)
        self.decisoes.append((perc.t, melhor, novo, round(u[melhor], 6), "antecipada" if antecipada else "limiar"))
        return [(melhor, novo)]

    def recusada(self, setor: int) -> None:
        """Se o ambiente recusar a troca (não deveria: ICAP livre e orçamento conferidos), devolve o custo."""
        self.orcamento += self.custo
        if self.decisoes and self.decisoes[-1][1] == setor:
            t, s, novo, urg, motivo = self.decisoes.pop()
            self.antecipadas -= int(motivo == "antecipada")
