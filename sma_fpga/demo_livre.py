"""Demonstração EXPERIMENTAL: o mesmo SMA em MASPY do demo.py, mas SEM a barreira do Relogio.

Isso NÃO é usado por nenhum resultado do projeto (slides, testes, resumo.md). É um script
educacional, criado para responder uma pergunta de apresentação: "em campo o SMA rodaria sem
aquela barreira de sincronização?" A resposta é sim, e este script tenta mostrar como isso se
pareceria: o ambiente avança num relógio de parede (tempo real, `--intervalo` segundos por passo),
e os agentes (Setor, Trigger, Escolha) recebem seus objetivos SEM esperar uns pelos outros -
exatamente como aconteceria com três processos reais reagindo a eventos de hardware, cada um no
seu próprio ritmo, em vez do protocolo rígido de 5 fases do `Relogio` original.

O preço de tirar a barreira (e a lição real deste script): o `Simulador` por trás do ambiente é um
objeto Python comum, não pensado para acesso concorrente. No relógio original, a barreira também
servia (sem dizer isso explicitamente) para garantir que só uma thread mexesse no `Simulador` por
vez. Aqui, a thread principal (que chama `ambiente.avancar()`) e a thread do Agente de Escolha (que
pode chamar `ambiente.trocarmodulo()` a qualquer momento) podem colidir. Por isso este script tem
um lock mínimo só para não travar feio - mas ainda pode produzir decisões "atrasadas" (a Escolha
decidindo com uma proposta ou sinal de um passo que já passou) e a ordem das linhas do log pode
sair fora de (1)(2)(3)(4)(5). Isso é esperado e é o ponto: no hardware real, cada agente falaria
com um recurso físico separado (sensor, ICAP, fila de mensagens), não com um único objeto Python
compartilhado - então essa "race" é um artefato de como a simulação é montada em memória, não algo
que aconteceria do mesmo jeito em campo.

Uso:
  python -m sma_fpga.demo_livre                      # mesmos padrões do demo.py (nível 1, CPA real)
  python -m sma_fpga.demo_livre --passos 20 --intervalo 0.3
  python -m sma_fpga.demo_livre --nivel 2 --setores 4 --passos 60 --intervalo 0.1
"""
from __future__ import annotations

import argparse
import sys
import threading
import time

from .agentes_maspy import AMBIENTE, AgenteEscolha, AgenteSetor, AgenteTrigger, AmbienteFPGA, Registro
from .catalogo import carregar_catalogo
from .demo import montar
from .logica import LogicaEscolha, LogicaSetor
from .motor import crenca_do_setor, criar_simulador, criar_trigger

from maspy import Admin, Goal


class SincronizadorLivre:
    """Mesma interface do Sincronizador original (mais/menos/erro), mas sem barreira: `esperar()`
    não bloqueia nunca. Os agentes continuam contando mensagens normalmente (AgenteSMA.enviar
    chama `mais`); só não existe mais ninguém travando o relógio até elas serem processadas."""

    def __init__(self):
        self.pendente = 0
        self.erros: list[str] = []
        self.lock = threading.Lock()

    def mais(self, n: int = 1) -> None:
        with self.lock:
            self.pendente += n

    def menos(self) -> None:
        with self.lock:
            self.pendente -= 1

    def erro(self, msg: str) -> None:
        with self.lock:
            self.erros.append(msg)
        print(f"[ERRO em thread de agente] {msg}", file=sys.stderr)

    def esperar(self, timeout: float = 30.0) -> None:
        return  # de propósito: não espera nada, é exatamente isso que tiramos


class RelogioLivre:
    """Como `Relogio` (agentes_maspy.py), mas o ambiente avança num relógio de parede e os agentes
    recebem os objetivos de cada fase todos de uma vez, sem esperar a fase anterior terminar."""

    def __init__(self, cfg, params=None, catalogo=None, trigger: str = "contagem", banco=None,
                 intervalo: float = 0.2):
        catalogo = catalogo or carregar_catalogo()
        self.cfg = cfg
        self.intervalo = intervalo
        self.sync = SincronizadorLivre()
        self.reg = Registro(imprimir=True)
        self.lock_ambiente = threading.Lock()   # só para não corromper o Simulador; não serializa as FASES
        sim = criar_simulador(cfg, catalogo, banco)
        crenca = crenca_do_setor(cfg, catalogo, sim)
        Admin().console_settings(show_exec=False)
        self.ambiente = AmbienteFPGA(sim, self.reg)
        self.setores = [AgenteSetor(s, LogicaSetor(s, catalogo, cfg.modulos_do_setor(s), params, cfg.custo_troca,
                                                   crenca), self.sync, self.reg) for s in range(cfg.n_setores)]
        self.trigger = AgenteTrigger(criar_trigger(trigger, cfg, catalogo, params, sim), self.sync, self.reg)
        self.escolha = AgenteEscolha(LogicaEscolha(cfg.n_setores, cfg.orcamento), self.sync, self.reg)
        Admin().connect_to(self.setores + [self.trigger, self.escolha], [self.ambiente])

    def _avancar_ambiente(self):
        with self.lock_ambiente:
            return self.ambiente.avancar()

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
                perc = self._avancar_ambiente()
                t = perc.t
                # as 3 fases são DISPARADAS juntas, sem esperar - é a thread do MASPY de cada agente
                # que decide quando de fato processa, exatamente como aconteceria em campo
                for ag in self.setores:
                    ag.add(Goal("perceber", (t,)))
                self.trigger.add(Goal("avaliar", (t,)))
                self.escolha.add(Goal("decidir", (t,)))
                time.sleep(self.intervalo)   # o "relógio de parede": o ambiente não espera ninguém
        finally:
            Admin().stop_system()
            sistema.join(timeout=10)
        if self.sync.erros:
            print(f"\n{len(self.sync.erros)} erro(s) em threads de agente (ver acima).", file=sys.stderr)
        return self.ambiente.sim.metricas()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Demonstração experimental do SMA em MASPY, sem a barreira do Relogio")
    ap.add_argument("--nivel", type=int, choices=[0, 1, 2], default=1)
    ap.add_argument("--dados", choices=["auto", "2025", "2026"], default="auto")
    ap.add_argument("--trigger", choices=["contagem", "sombra"], default="sombra")
    ap.add_argument("--atacante", choices=["ingenuo", "normalizador"], default="normalizador")
    ap.add_argument("--setores", type=int, default=0)
    ap.add_argument("--passos", type=int, default=0)
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--ameaca", choices=["continua", "intermitente"], default="continua")
    ap.add_argument("--orcamento", type=float, default=40.0)
    ap.add_argument("--limiar", type=float, default=0.6)
    ap.add_argument("--aproveitamento", choices=["premissa", "correlacao", "nenhum"], default="premissa")
    ap.add_argument("--intervalo", type=float, default=0.2, help="segundos de relógio de parede entre passos do ambiente")
    args = ap.parse_args(argv)
    if args.nivel == 0:
        args.trigger = "contagem"

    cfg, params, banco = montar(args)
    print(f"SMA em MASPY SEM BARREIRA (experimental): {cfg.n_setores} setores, {cfg.passos} passos, "
          f"intervalo={args.intervalo}s - a ordem do log pode sair fora de (1)(2)(3)(4)(5); isso é esperado.\n")
    rel = RelogioLivre(cfg, params, trigger=args.trigger, banco=banco, intervalo=args.intervalo)
    m = rel.executar(args.passos)
    print("\nResumo (simulação; nada medido em placa; execução NÃO determinística - rode de novo e compare):")
    for k in ["comprometido", "cifragens_ate_comprometimento", "hipotese_comprometimento", "n_trocas",
              "corrente_media_mA"]:
        print(f"  {k}: {m.get(k, '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
