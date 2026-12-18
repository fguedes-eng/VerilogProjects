"""Modelo de tempo e valores das duas animações (sem Tk, para poder testar).

Convenção do array (a mesma do RTL): PE[r][c] guarda W[r][c]; X[r][s] entra na linha r;
somas descem pela coluna c; Y[c][s] = soma_r W[r][c] * X[r][s]  (Y = Wᵀ·X).

Tempo em ciclos (tg). Ciclo k (1-based) ocupa tg em [k-1, k). Registradores "guardam" os valores
nos instantes inteiros; durante o ciclo o valor viaja do registrador atual para o seguinte.

Array sistólico (verificado contra o RTL no Verilator):
  * PE(r,c) calcula a amostra s no ciclo (0-based) t = s + r + c
  * a coluna s de Y fica pronta no instante tg = s + 2N  (borda s+2N)
  * valid_out sobe na borda 3N-1  -> latência total = 3N-1 ciclos
CPU escalar (modelo ideal): N³ MACs, um por vez, `cpm` ciclos cada.
"""


def sys_cycles(n):
    return 3 * n - 1


def cpu_cycles(n, cpm=1):
    return n ** 3 * cpm


def partials(W, X):
    """S[c][s][r] = soma parcial da coluna c, amostra s, depois do PE da linha r."""
    n = len(W)
    S = [[[0] * n for _ in range(n)] for _ in range(n)]
    for c in range(n):
        for s in range(n):
            acc = 0
            for r in range(n):
                acc += W[r][c] * X[r][s]
                S[c][s][r] = acc
    return S


def transpose(M):
    return [list(row) for row in zip(*M)]


def mac_index(m, n):
    """MAC número m (0-based) do laço i,j,k da CPU -> (i, j, k)."""
    return m // (n * n), (m // n) % n, m % n


def cpu_acc_before(Wt, X, i, j, k):
    return sum(Wt[i][kk] * X[kk][j] for kk in range(k))


def systolic_active(t, n):
    """PEs (r, c, s) calculando no ciclo 0-based t."""
    return [(r, c, t - r - c) for r in range(n) for c in range(n) if 0 <= t - r - c < n]


def systolic_macs_done(tg, n):
    """MACs concluídos até o instante tg (MAC (r,c,s) termina em tg = s+r+c+1)."""
    return sum(1 for r in range(n) for c in range(n) for s in range(n) if s + r + c + 1 <= tg + 1e-9)
