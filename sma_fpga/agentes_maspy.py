"""O SMA em MASPY: ambiente FPGA, Agente Trigger, Agente de Escolha e Agentes de Setor.

Os agentes são agentes MASPY de verdade: raciocinam por planos disparados por
eventos (@pl), percebem o ambiente pelos perceptos, trocam mensagens pelo canal do
MASPY (tell) e agem no ambiente (trocarmodulo). A decisão em si fica nas classes
de `logica.py`, as mesmas que o motor em Python puro usa.

Reprodutibilidade (decisão técnica): o MASPY roda cada agente na sua própria
thread e não tem modo de passo síncrono. O `Relogio` faz o papel do tempo do
ambiente: avança um passo, avisa os agentes na ordem do protocolo e só avança de
novo quando todos os planos e mensagens daquele passo terminaram (barreira). Assim
a execução é determinística para uma semente e toma as mesmas decisões do motor
puro (teste `test_equivalencia_maspy`).

Perceptos do ambiente "FPGA" (nomes do PEAS):
  modulo(setor, mod)       -> Agentes de Setor (modulo(atual, mod))
  estado_atual(setor, mod) -> Trigger (estado(atual))
  potencia(W, n)           -> Trigger: consumo médio do passo e nº de leituras (1 por cifragem)
  leituras(tipo, a, b, c)  -> Trigger: as leituras do passo. Nível 1: ('tracos', cifragens, corrente em mA
                              nas janelas 1 e 11 de cada cifragem, módulos ativos durante essas cifragens).
                              Nível 2: ('resumo', rho estimado, N, ()).
  estado_icap(livre|ocupada) -> Escolha
Mensagens: melhor_troca (Setor -> Escolha) e sinal (Trigger -> Escolha).
Ação: trocarmodulo(new, setor) (Escolha -> ambiente, pela ICAP).
"""
from __future__ import annotations

import threading
import time
from collections import Counter
from dataclasses import asdict

from maspy import Admin, Agent, Any, Belief, Environment, Goal, Percept, gain, pl, tell

import numpy as np

from .catalogo import carregar_catalogo
from .logica import LogicaEscolha, LogicaSetor, MelhorTroca, ParametrosSMA, Sinal
from .motor import crenca_do_setor, criar_simulador, criar_trigger
from .simulador import Config, Simulador

AMBIENTE = "FPGA"


class Sincronizador:
    """Barreira do relógio: conta trabalho pendente (objetivos postados e mensagens enviadas)."""

    def __init__(self):
        self.cond = threading.Condition()
        self.pendente = 0
        self.erros: list[str] = []

    def mais(self, n: int = 1) -> None:
        with self.cond:
            self.pendente += n

    def menos(self) -> None:
        with self.cond:
            self.pendente -= 1
            if self.pendente <= 0:
                self.cond.notify_all()

    def erro(self, msg: str) -> None:
        with self.cond:
            self.erros.append(msg)
            self.cond.notify_all()

    def esperar(self, timeout: float = 30.0) -> None:
        with self.cond:
            if not self.cond.wait_for(lambda: self.pendente <= 0 or self.erros, timeout):
                raise TimeoutError(f"barreira não fechou: {self.pendente} item(ns) pendente(s)")
        if self.erros:
            raise RuntimeError("erro dentro de um plano MASPY: " + " | ".join(self.erros))


class Registro:
    """Log legível do protocolo de 5 passos e contadores de mensagens."""

    def __init__(self, imprimir: bool = False):
        self.imprimir = imprimir
        self.linhas: list[str] = []
        self.mensagens: Counter = Counter()
        self.lock = threading.Lock()

    def __call__(self, texto: str) -> None:
        with self.lock:
            self.linhas.append(texto)
            if self.imprimir:
                # O MASPY não imprime na hora: Admin, ambiente e agentes põem as mensagens numa fila que
                # uma thread do Admin esvazia em lotes. Um print direto aqui saía antes delas (as linhas do
                # MASPY apareciam fora de ordem). Pela mesma fila, a ordem do terminal é a ordem dos fatos.
                Admin().print_queue.put(texto)


# ============================================================================ ambiente
class AmbienteFPGA(Environment):
    """Ambiente MASPY sobre o `Simulador`: perceptos e a ação trocarmodulo."""

    def __init__(self, sim: Simulador, registro: Registro):
        super().__init__(AMBIENTE)
        self.sim = sim
        self.reg = registro
        self.decisoes: list[tuple] = []
        for s in range(sim.cfg.n_setores):
            self.create(Percept("modulo", (s, sim.modulo[s]), adds_event=False), log=False)
            self.create(Percept("estado_atual", (s, sim.modulo[s]), adds_event=False), log=False)
        self.create(Percept("potencia", (0.0, 0), adds_event=False), log=False)
        self.create(Percept("leituras", ("nenhuma", (), (), ()), adds_event=False), log=False)
        self.create(Percept("estado_icap", ("livre",), adds_event=False), log=False)
        self.chave_anunciada = False

    def print(self, *args, **kwargs) -> None:
        """O MASPY 2026.11.12 (maspy/environment.py, no __init__ de Environment) imprime ao criar o ambiente
        "Environment <nome> created" seguido da tupla de depuração (percepts, show_exec, logging), que aqui é
        (None, False, False). Mantém a primeira linha e tira só a tupla."""
        if args and isinstance(args[0], str) and args[0].startswith(f"Environment {self.my_name} created"):
            args = (f"Environment {self.my_name} created",) + args[1:]
        super().print(*args, **kwargs)

    def _trocar_percepto(self, nome: str, chave, valores) -> None:
        n = len(valores)
        padrao = Percept(nome, (chave,) + (Any,) * (n - 1)) if chave is not None else Percept(nome, (Any,) * n)
        atual = self.get(padrao)
        if atual is not None:
            self.delete(atual, log=False)
        self.create(Percept(nome, valores, adds_event=False), log=False)

    def avancar(self):
        """Um passo do ambiente (chamado pelo Relogio) e atualização dos perceptos."""
        antes = list(self.sim.modulo)
        perc = self.sim.avancar()
        for s, mod in perc.modulo.items():
            if mod != antes[s]:
                if self.sim.cfg.ataque == "contagem":
                    fator = self.sim.apr.fator(antes[s], mod)
                    efeito = ("traços do adversário contra o setor invalidados (premissa)" if fator == 0
                              else f"adversário aproveita {fator:.0%} dos traços (modo {self.sim.apr.modo})")
                else:
                    cfg_nova = self.sim.config_do_nucleo(s // self.sim.n_reais)
                    efeito = (f"configuração {cfg_nova}; o atacante ({self.sim.cfg.atacante}) guarda os traços que "
                              "já registrou (nada é zerado)")
                self.reg(f"[t={perc.t}] (5) ambiente atualiza: setor_{s} agora roda {mod}; {efeito}")
            self._trocar_percepto("modulo", s, (s, mod))
            self._trocar_percepto("estado_atual", s, (s, mod))
        if not self.chave_anunciada and getattr(self.sim, "cifragens_comprometimento", None) is not None:
            self.chave_anunciada = True
            self.reg(f"[t={perc.t}] (juiz) o atacante do ambiente tem a chave inteira: hipótese "
                     f"{self.sim.hipotese_comprometimento}, depois de {self.sim.cifragens_comprometimento} cifragens")
        self._trocar_percepto("potencia", None, (round(perc.potencia_W, 9), perc.n_leituras))
        self._trocar_percepto("leituras", None, codificar_amostras(perc.amostras))
        self._trocar_percepto("estado_icap", None, ("livre" if perc.icap_livre else "ocupada",))
        return perc

    def trocarmodulo(self, agt, novo, setor, t_sinal=None):
        """Ação do Agente de Escolha: carrega `novo` no `setor` pela ICAP."""
        ok, motivo = self.sim.trocarmodulo(novo, setor, t_sinal)
        if ok:
            self.decisoes.append((self.sim.t, setor, novo))
            self._trocar_percepto("estado_icap", None, ("ocupada",))
            self.reg(f"[t={self.sim.t}] (4) {agt} executa trocarmodulo({novo}, setor_{setor}) pela ICAP "
                     f"(ocupada por {self.sim.d_reconfig} passos; orçamento restante {self.sim.orcamento:g})")
        return ok, motivo


def codificar_amostras(amostras) -> tuple:
    """Leituras do passo como tupla (o percepto do MASPY guarda valores imutáveis)."""
    if amostras is None:
        return ("nenhuma", (), (), ())
    if isinstance(amostras[0], str):          # nível 2: ('resumo', rho estimado, N)
        _, rho, n = amostras
        return ("resumo", tuple(tuple(float(v) for v in r) for r in rho), tuple(int(x) for x in n), ())
    idx, y, mods = amostras                   # nível 1: cifragens, corrente (mA) nas janelas 1 e 11, módulos
    return ("tracos", tuple(int(i) for i in idx), tuple(tuple(float(v) for v in r) for r in y), tuple(mods))


def decodificar_amostras(valores: tuple):
    tipo, a, b = valores[:3]
    if tipo == "tracos":
        return np.array(a, dtype=np.int64), np.array(b, dtype=np.float64), tuple(valores[3])
    if tipo == "resumo":
        return "resumo", np.array(a, dtype=np.float64), np.array(b, dtype=np.int64)
    return None


# ============================================================================ agentes
class AgenteSMA(Agent):
    """Base: conta mensagens e trabalho para a barreira do relógio."""

    def __init__(self, nome: str, sync: Sincronizador, registro: Registro):
        super().__init__(nome, show_exec=False, show_cycle=False, max_intentions=1)
        self.sync = sync
        self.reg = registro

    def enviar(self, destino: str, crenca: Belief) -> None:
        self.sync.mais()
        with self.reg.lock:
            self.reg.mensagens[crenca.name] += 1
        self.send(destino, tell, crenca)

    def _executar(self, fn, *args) -> None:
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001  (o erro volta ao relógio pela barreira)
            self.sync.erro(f"{self.my_name}: {e!r}")
        finally:
            self.sync.menos()


class AgenteSetor(AgenteSMA):
    """Agente de Setor (utilidade). Percebe modulo(atual, mod); envia melhor_troca quando muda."""

    def __init__(self, setor: int, logica: LogicaSetor, sync: Sincronizador, registro: Registro):
        super().__init__(f"setor_{setor}", sync, registro)
        self.setor = setor
        self.logica = logica

    @pl(gain, Goal("perceber", Any))
    def perceber(self, src, t):
        self._executar(self._perceber, t)

    def _perceber(self, t):
        self.perceive(AMBIENTE)
        crenca = self.get(Belief("modulo", (self.setor, Any), AMBIENTE))
        p = self.logica.perceber_modulo(crenca.values[1])
        if p is not None:
            self.reg(f"[t={t}] (1) {self.my_name} propõe melhor_troca: {p.ativo} -> {p.novo} "
                     f"(U={p.utilidade:.3f}, custo={p.custo:g})")
            self.enviar("escolha", Belief("melhor_troca", (p.setor, p.ativo, p.novo, p.utilidade, p.custo, t)))


class AgenteTrigger(AgenteSMA):
    """Agente Trigger (objetivos). Conta cifragens por setor (premissa) e envia sinal com urgência."""

    def __init__(self, logica: LogicaTrigger, sync: Sincronizador, registro: Registro):
        super().__init__("trigger", sync, registro)
        self.logica = logica
        # objetivo explícito do PEAS (o plano 'avaliar' trabalha por ele a cada passo)
        self.add(Belief("objetivo", ("nenhum setor atinge o limite de traços",), adds_event=False))

    @pl(gain, Goal("avaliar", Any))
    def avaliar(self, src, t):
        self._executar(self._avaliar, t)

    def _avaliar(self, t):
        self.perceive(AMBIENTE)
        estados = self.get(Belief("estado_atual", (Any, Any), AMBIENTE), all=True) or []
        estado_atual = {b.values[0]: b.values[1] for b in estados}
        pot = self.get(Belief("potencia", (Any, Any), AMBIENTE))
        watts, n = pot.values
        leit = self.get(Belief("leituras", (Any, Any, Any, Any), AMBIENTE))
        amostras = decodificar_amostras(leit.values) if leit is not None else None
        for sig in self.logica.perceber(estado_atual, watts, n, amostras):
            if hasattr(self.logica, "exposicao"):
                ant = self.logica.params.antecipacao
                base = (f"exposição={self.logica.exposicao[sig.setor]} + {ant} previstas até o fim da troca, "
                        f"limite {self.logica.limites[sig.modulo]:g}" if ant else
                        f"exposição={self.logica.exposicao[sig.setor]} cifragens, limite {self.logica.limites[sig.modulo]:g}")
            else:
                base = "previsão do atacante sombra"
            self.reg(f"[t={t}] (3) trigger envia sinal: setor_{sig.setor} ({sig.modulo}) "
                     f"urgência={sig.urgencia:.2f} ({base})")
            self.enviar("escolha", Belief("sinal", (sig.setor, sig.urgencia, sig.modulo, t)))


class AgenteEscolha(AgenteSMA):
    """Agente de Escolha (utilidade). Guarda propostas e sinais; executa trocarmodulo."""

    def __init__(self, logica: LogicaEscolha, sync: Sincronizador, registro: Registro):
        super().__init__("escolha", sync, registro)
        self.logica = logica

    @pl(gain, Belief("melhor_troca", (Any, Any, Any, Any, Any, Any)))
    def guardar_proposta(self, src, msg):
        self._executar(self._guardar_proposta, src, msg)

    def _guardar_proposta(self, src, msg):
        setor, ativo, novo, u, custo, t = msg
        self.logica.receber_proposta(MelhorTroca(setor, ativo, novo, u, custo), t)
        self.reg(f"[t={t}] (2) escolha guarda a proposta de setor_{setor} ({ativo} -> {novo})")
        self.rm(Belief("melhor_troca", msg, src))

    @pl(gain, Belief("sinal", (Any, Any, Any, Any)))
    def receber_sinal(self, src, msg):
        self._executar(self._receber_sinal, src, msg)

    def _receber_sinal(self, src, msg):
        setor, urg, modulo, t = msg
        self.logica.receber_sinal(Sinal(setor, urg, modulo), t)
        self.rm(Belief("sinal", msg, src))

    @pl(gain, Goal("decidir", Any))
    def decidir(self, src, t):
        self._executar(self._decidir, t)

    def _decidir(self, t):
        self.perceive(AMBIENTE)
        valor = self.get(Belief("estado_icap", (Any,), AMBIENTE)).values
        icap = valor if isinstance(valor, str) else valor[0]   # o MASPY desembrulha tuplas de 1 campo
        mods = self.get(Belief("modulo", (Any, Any), AMBIENTE), all=True) or []
        modulos = {b.values[0]: b.values[1] for b in mods}
        d = self.logica.decidir(t, icap == "livre", modulos)
        if d is not None:
            ok, _motivo = self.trocarmodulo(d.novo, d.setor, d.t_sinal)
            if not ok:
                self.logica.estornar(d)


# ============================================================================ relógio
class Relogio:
    """Tempo do ambiente: avança um passo e avisa os agentes na ordem do protocolo."""

    def __init__(self, cfg: Config, params: ParametrosSMA | None = None, catalogo=None, imprimir: bool = False,
                 trigger: str = "contagem", banco=None):
        catalogo = catalogo or carregar_catalogo()
        self.cfg = cfg
        self.params = params or ParametrosSMA(fonte_limite=cfg.fonte_limite)
        self.sync = Sincronizador()
        self.reg = Registro(imprimir)
        sim = criar_simulador(cfg, catalogo, banco)
        crenca = crenca_do_setor(cfg, catalogo, sim)
        Admin().console_settings(show_exec=False)
        self.ambiente = AmbienteFPGA(sim, self.reg)
        self.setores = [AgenteSetor(s, LogicaSetor(s, catalogo, cfg.modulos_do_setor(s), self.params, cfg.custo_troca,
                                                   crenca), self.sync, self.reg) for s in range(cfg.n_setores)]
        self.trigger = AgenteTrigger(criar_trigger(trigger, cfg, catalogo, self.params, sim), self.sync, self.reg)
        self.escolha = AgenteEscolha(LogicaEscolha(cfg.n_setores, cfg.orcamento), self.sync, self.reg)
        Admin().connect_to(self.setores + [self.trigger, self.escolha], [self.ambiente])

    def _postar(self, agente: Agent, objetivo: Goal) -> None:
        self.sync.mais()
        agente.add(objetivo)
        self.sync.esperar()

    def executar(self, passos: int | None = None) -> dict:
        passos = passos or self.cfg.passos
        sistema = threading.Thread(target=Admin().start_system, daemon=True, name="maspy_admin")
        sistema.start()
        inicio = time.time()
        while not Admin().start_event.is_set() and time.time() - inicio < 10:
            time.sleep(0.01)
        try:
            for _ in range(passos):
                if self.ambiente.sim.encerrado:
                    break
                perc = self.ambiente.avancar()
                t = perc.t
                # fase 1: cada Agente de Setor percebe seu módulo (propõe se mudou)
                self.sync.mais(len(self.setores))
                for ag in self.setores:
                    ag.add(Goal("perceber", (t,)))
                self.sync.esperar()
                # fase 2: Trigger avalia a exposição e sinaliza
                self._postar(self.trigger, Goal("avaliar", (t,)))
                # fase 3: Escolha decide e, se for o caso, executa trocarmodulo
                self._postar(self.escolha, Goal("decidir", (t,)))
        finally:
            Admin().stop_system()
            sistema.join(timeout=10)
        return self.resultado()

    def resultado(self) -> dict:
        sim = self.ambiente.sim
        esc = self.escolha.logica
        msgs = dict(self.reg.mensagens)
        m = sim.metricas()
        m.update({
            "mensagens_total": sum(msgs.values()),
            "mensagens_melhor_troca": msgs.get("melhor_troca", 0),
            "mensagens_sinal": msgs.get("sinal", 0),
            "adiamentos_escolha_icap": esc.adiamentos,
            "descartes_orcamento": esc.descartes,
            "sinais_obsoletos": esc.obsoletos,
        })
        return {"metricas": m, "decisoes": self.ambiente.decisoes,
                "mensagens": {"melhor_troca": msgs.get("melhor_troca", 0), "sinal": msgs.get("sinal", 0)},
                "trocas": [asdict(tr) for tr in sim.trocas], "log": self.reg.linhas}
