"""Confere os estados gravados pelo testbench contra o modelo Python do Jean (e o vetor do FIPS-197).

Generaliza baseline/check_states.py do Jean: aceita o arquivo de estados do testbench comportamental
(tb_aes.vhd, states.txt) ou do temporizado (tb_timing.v, states_timing.txt); os dois têm uma linha por
cifragem com o estado nos ciclos 0..10.

Uso: python hw/conferir_estados.py <estados.txt> <pts.hex>
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sma_fpga.externo.aes_target import encrypt_states, hex_to_bytes  # noqa: E402

KEY = hex_to_bytes("000102030405060708090a0b0c0d0e0f")
FIPS_PT = "00112233445566778899aabbccddeeff"
FIPS_CT = "69c4e0d86a7b0430d8cdb78070b4c55a"  # FIPS-197, apêndice C.1


def main(states_file: str, pts_file: str) -> int:
    pts_hex = [l.strip() for l in open(pts_file) if l.strip()]
    rows = [l.split() for l in open(states_file) if l.strip()]
    if not rows:
        print("nenhum estado gravado")
        return 1
    got = np.array([[np.frombuffer(bytes.fromhex(h), dtype=np.uint8) for h in r] for r in rows])
    pts = np.array([hex_to_bytes(h) for h in pts_hex[:len(got)]])
    ref = encrypt_states(pts, KEY)
    ok = bool((got == ref).all())
    fips = ""
    if pts_hex[0].lower() == FIPS_PT:
        ct0 = rows[0][10].lower()
        fips = f"; FIPS-197 C.1: {'ok' if ct0 == FIPS_CT else 'FALHOU'} ({ct0})"
        ok = ok and ct0 == FIPS_CT
    print(f"{len(got)} cifragens; estados iguais ao modelo Python em todos os ciclos: {ok}{fips}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
