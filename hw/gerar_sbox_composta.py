"""Gera hw/vhdl/aes_pkg_a2.vhd: o pacote aes_pkg do Jean com a S-box calculada (módulo A2).

A2 = S-box por inversão em corpo composto GF((2^4)^2), em lógica, sem tabela. O resto do pacote
(sub_bytes, shift_rows, mix_columns, next_round_key) é cópia do aes_pkg.vhd do Jean; só a função
sbox_f muda. O script confere as 256 entradas contra a SBOX do Jean (aes_target.SBOX) antes de gravar.

Construção (padrão da literatura de S-box compacta, sem mascaramento):
  GF(16)  = GF(2)[z]/(z^4 + z + 1)
  GF(256) ~ GF(16)[X]/(X^2 + X + LAMBDA)   (LAMBDA escolhido para o polinômio ser irredutível)
  isomorfismo: y^i -> beta^i, com beta raiz de y^8 + y^4 + y^3 + y + 1 no corpo composto
  inversa de a = ah*X + al:  d = ah^2*LAMBDA + ah*al + al^2;  a^-1 = (ah*X + (ah+al)) * d^-1
  S(b) = A * iso^-1(inv(iso(b))) + 0x63  (a matriz de saída já junta iso^-1 e a afim A)

Uso: python hw/gerar_sbox_composta.py
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from sma_fpga.externo.aes_target import SBOX  # noqa: E402


# ---------- GF(16) ----------
def mul16(a: int, b: int) -> int:
    p = 0
    for i in range(4):
        if (a >> i) & 1:
            p ^= b << i
    for k in (6, 5, 4):  # z^4 = z + 1
        if (p >> k) & 1:
            p ^= (1 << k) | (0b11 << (k - 4))
    return p & 0xF


INV16 = [0] + [next(y for y in range(1, 16) if mul16(x, y) == 1) for x in range(1, 16)]


def escolher_lambda() -> int:
    for lam in range(1, 16):
        if all(mul16(t, t) ^ t ^ lam for t in range(16)):  # X^2 + X + lam sem raiz em GF(16)
            return lam
    raise RuntimeError("sem lambda")


LAMBDA = 0xC if all(mul16(t, t) ^ t ^ 0xC for t in range(16)) else escolher_lambda()


# ---------- corpo composto ----------
def mulc(a: int, b: int) -> int:
    ah, al, bh, bl = a >> 4, a & 0xF, b >> 4, b & 0xF
    hh = mul16(ah, bh)
    h = hh ^ mul16(ah, bl) ^ mul16(al, bh)  # X^2 = X + LAMBDA
    l = mul16(hh, LAMBDA) ^ mul16(al, bl)
    return (h << 4) | l


def potc(a: int, n: int) -> int:
    r = 0x01
    for _ in range(n):
        r = mulc(r, a)
    return r


def achar_beta() -> int:
    for beta in range(2, 256):
        v = potc(beta, 8) ^ potc(beta, 4) ^ potc(beta, 3) ^ beta ^ 0x01
        if v == 0:
            return beta
    raise RuntimeError("sem raiz")


BETA = achar_beta()


# ---------- matrizes sobre GF(2): linhas como máscaras de 8 bits ----------
def matriz_de_colunas(cols: list[int]) -> list[int]:
    """cols[j] = imagem do bit j. Devolve linhas[i] = máscara dos bits de entrada que somam no bit i."""
    return [sum(((cols[j] >> i) & 1) << j for j in range(8)) for i in range(8)]


def aplicar(linhas: list[int], x: int) -> int:
    return sum((bin(linhas[i] & x).count("1") & 1) << i for i in range(8))


def inverter(linhas: list[int]) -> list[int]:
    a = [[(linhas[i] >> j) & 1 for j in range(8)] + [int(i == k) for k in range(8)] for i in range(8)]
    for c in range(8):
        p = next(r for r in range(c, 8) if a[r][c])
        a[c], a[p] = a[p], a[c]
        for r in range(8):
            if r != c and a[r][c]:
                a[r] = [x ^ y for x, y in zip(a[r], a[c])]
    return [sum(a[i][8 + j] << j for j in range(8)) for i in range(8)]


def compor(m1: list[int], m2: list[int]) -> list[int]:
    """m1 * m2 (aplica m2 e depois m1)."""
    cols = [aplicar(m1, aplicar(m2, 1 << j)) for j in range(8)]
    return matriz_de_colunas(cols)


ISO = matriz_de_colunas([potc(BETA, j) for j in range(8)])
ISO_INV = inverter(ISO)
AFIM = matriz_de_colunas([sum(1 << ((j - s) % 8) for s in (0, 4, 5, 6, 7)) for j in range(8)])
SAIDA = compor(AFIM, ISO_INV)


def sbox_composta(b: int) -> int:
    """Mesmas equações do VHDL gerado."""
    c = aplicar(ISO, b)
    ah, al = c >> 4, c & 0xF
    d = mul16(mul16(ah, ah), LAMBDA) ^ mul16(ah, al) ^ mul16(al, al)
    di = INV16[d]
    oh, ol = mul16(ah, di), mul16(ah ^ al, di)
    return aplicar(SAIDA, (oh << 4) | ol) ^ 0x63


def conferir() -> None:
    erros = [b for b in range(256) if sbox_composta(b) != SBOX[b]]
    if erros:
        raise SystemExit(f"S-box composta difere da tabela em {len(erros)} entradas, ex.: {erros[:5]}")


def eq_matriz(nome: str, linhas: list[int]) -> str:
    corpo = []
    for i in range(7, -1, -1):
        termos = [f"x({j})" for j in range(8) if (linhas[i] >> j) & 1]
        corpo.append(f"    r({i}) := {' xor '.join(termos)};")
    return (f"  function {nome}(x : std_logic_vector(7 downto 0)) return std_logic_vector is\n"
            f"    variable r : std_logic_vector(7 downto 0);\n  begin\n" + "\n".join(corpo) +
            "\n    return r;\n  end function;\n")


def gerar_vhdl() -> str:
    jean = (AQUI / "vhdl" / "aes_pkg.vhd").read_text(encoding="utf-8")
    ini = jean.index("  function sbox_f(")
    fim = jean.index("end function;", ini) + len("end function;\n")
    casos = "\n".join(f'      when "{x:04b}" => return "{INV16[x]:04b}";' for x in range(16))
    nova = f"""  -- ===== Módulo A2: S-box por inversão em GF((2^4)^2), lógica pura, sem tabela =====
  -- GF(16) = GF(2)[z]/(z^4+z+1); corpo composto GF(16)[X]/(X^2+X+{LAMBDA}); beta = 0x{BETA:02x}.
  -- Gerado por hw/gerar_sbox_composta.py, que confere as 256 entradas contra a SBOX do Jean.
  function mul16(a, b : std_logic_vector(3 downto 0)) return std_logic_vector is
    variable p : std_logic_vector(6 downto 0) := (others => '0');
  begin
    for i in 0 to 3 loop
      for j in 0 to 3 loop
        p(i + j) := p(i + j) xor (a(i) and b(j));
      end loop;
    end loop;
    -- reducao: z^4 = z+1, z^5 = z^2+z, z^6 = z^3+z^2
    return (p(3) xor p(6)) & (p(2) xor p(5) xor p(6)) & (p(1) xor p(4) xor p(5)) & (p(0) xor p(4));
  end function;

  function inv16(d : std_logic_vector(3 downto 0)) return std_logic_vector is
  begin
    case d is
{casos}
      when others => return "0000";
    end case;
  end function;

{eq_matriz("iso_in", ISO)}
{eq_matriz("iso_out_afim", SAIDA)}
  function sbox_f(b : std_logic_vector(7 downto 0)) return std_logic_vector is
    constant LAMBDA : std_logic_vector(3 downto 0) := "{LAMBDA:04b}";
    variable c                      : std_logic_vector(7 downto 0);
    variable ah, al, d, di, oh, ol  : std_logic_vector(3 downto 0);
  begin
    c  := iso_in(b);
    ah := c(7 downto 4);
    al := c(3 downto 0);
    d  := mul16(mul16(ah, ah), LAMBDA) xor mul16(ah, al) xor mul16(al, al);
    di := inv16(d);
    oh := mul16(ah, di);
    ol := mul16(ah xor al, di);
    return iso_out_afim(oh & ol) xor x"63";
  end function;
"""
    texto = jean[:ini] + nova + jean[fim:]
    texto = texto.replace("use work.aes_sbox_pkg.all;\n", "")
    cab = ("-- GERADO por hw/gerar_sbox_composta.py a partir do aes_pkg.vhd do Jean - nao editar a mao.\n"
           "-- Unica diferenca: sbox_f calculada em corpo composto (modulo A2), sem a tabela aes_sbox_pkg.\n")
    return cab + texto


def main() -> None:
    conferir()
    out = AQUI / "vhdl" / "aes_pkg_a2.vhd"
    out.write_text(gerar_vhdl(), encoding="utf-8", newline="\n")
    print(f"LAMBDA={LAMBDA:#x} BETA={BETA:#04x}; 256/256 entradas iguais a SBOX; escrito {out}")


if __name__ == "__main__":
    main()
