-- Modulo B1 do setor B (registrador de estado + AddRoundKey): registrador ANTES da AddRoundKey.
-- Copia do aes_iter.vhd do Jean com uma mudanca estrutural, sem mascaramento:
--   o registrador u_r guarda o estado SEM a chave da rodada (u_r = s_r xor k_r);
--   a AddRoundKey vira logica combinacional na entrada da S-box: s = u_r xor rk_r.
-- Na carga, u_r recebe pt (nao pt xor key). Mesma latencia: carga + 10 ciclos, uma rodada por ciclo.
-- state_o = s (o estado s_r do FIPS-197), entao o testbench e a conferencia de estados do Jean valem.
library ieee;
use ieee.std_logic_1164.all;
use work.aes_pkg.all;

entity aes_iter is
  port (
    clk     : in  std_logic;
    rst     : in  std_logic;
    start   : in  std_logic;
    pt      : in  std_logic_vector(127 downto 0);
    key     : in  std_logic_vector(127 downto 0);
    state_o : out std_logic_vector(127 downto 0);
    done    : out std_logic
  );
end entity aes_iter;

architecture rtl of aes_iter is
  signal u_r    : word128 := (others => '0');
  signal rk_r   : word128 := (others => '0');
  signal s      : word128;
  signal rnd    : natural range 0 to 10 := 0;
  signal busy_r : std_logic := '0';
  signal done_r : std_logic := '0';
begin

  s <= u_r xor rk_r;

  process (clk)
    variable nrk : word128;
    variable nst : word128;
  begin
    if rising_edge(clk) then
      done_r <= '0';
      if rst = '1' then
        u_r    <= (others => '0');
        rk_r   <= (others => '0');
        rnd    <= 0;
        busy_r <= '0';
      elsif start = '1' then
        u_r    <= pt;
        rk_r   <= key;
        rnd    <= 1;
        busy_r <= '1';
      elsif busy_r = '1' then
        nrk := next_round_key(rk_r, rnd);
        nst := shift_rows(sub_bytes(s));
        if rnd /= 10 then
          nst := mix_columns(nst);
        end if;
        u_r  <= nst;
        rk_r <= nrk;
        if rnd = 10 then
          busy_r <= '0';
          done_r <= '1';
          rnd    <= 0;
        else
          rnd <= rnd + 1;
        end if;
      end if;
    end if;
  end process;

  state_o <= s;
  done    <= done_r;

end architecture rtl;
