-- Modulo B2 do setor B (registrador de estado + AddRoundKey): registrador PING-PONG.
-- Copia do aes_iter.vhd do Jean com uma mudanca estrutural, sem mascaramento:
--   dois registradores de estado (a_r, b_r) que se alternam; a rodada r grava no registrador que
--   NAO tem o estado atual. Cada registrador vai de s(r-2) para s(r); um mux escolhe o estado atual.
-- Mesma latencia: carga + 10 ciclos, uma rodada por ciclo. state_o = estado atual s_r.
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
  signal a_r    : word128 := (others => '0');
  signal b_r    : word128 := (others => '0');
  signal sel_r  : std_logic := '0';  -- '0': estado atual em a_r; '1': em b_r
  signal s      : word128;
  signal rk_r   : word128 := (others => '0');
  signal rnd    : natural range 0 to 10 := 0;
  signal busy_r : std_logic := '0';
  signal done_r : std_logic := '0';
begin

  s <= a_r when sel_r = '0' else b_r;

  process (clk)
    variable nrk : word128;
    variable nst : word128;
  begin
    if rising_edge(clk) then
      done_r <= '0';
      if rst = '1' then
        a_r    <= (others => '0');
        b_r    <= (others => '0');
        sel_r  <= '0';
        rk_r   <= (others => '0');
        rnd    <= 0;
        busy_r <= '0';
      elsif start = '1' then
        a_r    <= pt xor key;
        sel_r  <= '0';
        rk_r   <= key;
        rnd    <= 1;
        busy_r <= '1';
      elsif busy_r = '1' then
        nrk := next_round_key(rk_r, rnd);
        nst := shift_rows(sub_bytes(s));
        if rnd /= 10 then
          nst := mix_columns(nst);
        end if;
        if sel_r = '0' then
          b_r <= nst xor nrk;
        else
          a_r <= nst xor nrk;
        end if;
        sel_r <= not sel_r;
        rk_r  <= nrk;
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
