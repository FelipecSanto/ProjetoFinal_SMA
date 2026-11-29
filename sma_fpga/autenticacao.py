"""Módulos autenticados (termo do PEAS do Agente de Setor).

Definição usada: cada módulo do catálogo leva uma etiqueta de autenticação (HMAC-SHA256, com uma chave
do dispositivo, sobre o nome e o bitstream parcial do módulo). A ação trocarmodulo verifica a etiqueta
ANTES de carregar o módulo pela ICAP e recusa módulo sem etiqueta, adulterado ou assinado com outra
chave. O catálogo é fechado: só módulos assinados na montagem do catálogo existem.

MODELADO NA SIMULAÇÃO, NÃO IMPLEMENTADO EM HARDWARE. O suporte do Zynq-7000/Vivado à autenticação de
bitstream parcial ainda precisa ser confirmado. Aqui:
  - os "bitstreams" são bytes simulados (não existe bitstream parcial do AES; o DFX só foi feito num
    bloco de bancada);
  - a chave é de teste e fica no código;
  - o tempo de verificação é um parâmetro (Config.t_verif_ms, SUPOSIÇÃO, padrão 0) somado ao da troca.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

CHAVE_TESTE = hashlib.sha256(b"chave de teste do dispositivo (simulacao do SMA, PF Grupo 9)").digest()


@dataclass(frozen=True)
class ModuloAssinado:
    """Pacote que vai para a ICAP: nome, bitstream parcial e etiqueta (None = sem assinatura)."""

    nome: str
    bitstream: bytes
    etiqueta: bytes | None


def _mac(chave: bytes, nome: str, bitstream: bytes) -> bytes:
    # o nome entra no MAC: um bitstream válido não pode ser carregado com o nome de outro módulo
    return hmac.new(chave, nome.encode("utf-8") + b"\x00" + bitstream, hashlib.sha256).digest()


def bitstream_simulado(nome: str) -> bytes:
    """Conteúdo simulado do bitstream parcial de um módulo (não há bitstream real do AES)."""
    return hashlib.sha256(f"bitstream parcial simulado do modulo {nome}".encode("utf-8")).digest()


def assinar(nome: str, bitstream: bytes, chave: bytes = CHAVE_TESTE) -> ModuloAssinado:
    return ModuloAssinado(nome, bitstream, _mac(chave, nome, bitstream))


def verificar(pacote: ModuloAssinado, chave: bytes = CHAVE_TESTE) -> bool:
    """True só se a etiqueta existe e confere com o nome e o bitstream (comparação em tempo constante)."""
    if pacote.etiqueta is None:
        return False
    return hmac.compare_digest(_mac(chave, pacote.nome, pacote.bitstream), pacote.etiqueta)


def catalogo_assinado(nomes) -> dict[str, ModuloAssinado]:
    """Catálogo fechado: cada módulo assinado na montagem."""
    return {n: assinar(n, bitstream_simulado(n)) for n in nomes}
