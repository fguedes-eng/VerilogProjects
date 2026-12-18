"""Telas animadas (tk.Canvas): array sistólico, CPU escalar e a barra de corrida."""
import math
import tkinter as tk

from model import (cpu_acc_before, mac_index, sys_cycles, systolic_active, systolic_macs_done, transpose)
from themes import luminance, mix


def fmt(v):
    return "·" if v is None else str(v)


def fit_px(txt, box_w, max_px):
    """Tamanho de fonte (px) para o texto caber em box_w (fonte monoespaçada ~0.62 em)."""
    return max(6, min(max_px, box_w / (0.62 * max(2, len(txt)))))


class Panel(tk.Canvas):
    def __init__(self, master, app):
        super().__init__(master, highlightthickness=0, bd=0, bg=app.th["panel"])
        self.app = app
        self.bind("<Configure>", lambda e: app.request_draw())

    # ---- primitivas ----
    def T(self, x, y, s, color, px, bold=False, anchor="center", mono=False):
        fam = self.app.fm if mono else self.app.fs
        return self.create_text(x, y, text=s, fill=color, anchor=anchor, justify="center",
                                font=(fam, -max(6, int(round(px))), "bold" if bold else "normal"))

    def rr(self, x1, y1, x2, y2, r, **kw):
        r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
               x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.create_polygon(pts, smooth=True, **kw)

    def ink(self, bg):
        th = self.app.th
        return th["ink"] if luminance(bg) > 0.5 else th["ink_light"]

    def header(self, w, title, sub, color, cyc, total, done):
        th = self.app.th
        self.create_rectangle(0, 0, w, 54, fill=mix(th["panel"], color, 0.13), outline="")
        self.create_rectangle(0, 0, 6, 54, fill=color, outline="")
        self.T(22, 20, title, th["text"], 17, True, "w")
        self.T(22, 40, sub, th["ok"] if done else th["muted"], 11.5, False, "w")
        self.T(w - 18, 21, f"{cyc} / {total}", color, 25, True, "e", mono=True)
        self.T(w - 18, 42, "✓ CONCLUÍDO" if done else "CICLOS", th["ok"] if done else th["muted"], 10.5, True, "e")

    def pill(self, cx, cy, txt, fill, P):
        th = self.app.th
        px = max(8, 0.2 * P)
        wd = max(0.36 * P, len(txt) * px * 0.64 + 10)
        ht = max(0.25 * P, px + 7)
        self.rr(cx - wd / 2, cy - ht / 2, cx + wd / 2, cy + ht / 2, ht / 2, fill=fill,
                outline=mix(fill, th["text"], 0.55), width=1)
        self.T(cx, cy, txt, self.ink(fill), px, True, mono=True)


# ======================================================================================
class SystolicView(Panel):
    def draw(self, tg):
        self.delete("all")
        a, th = self.app, self.app.th
        w, h = self.winfo_width(), self.winfo_height()
        if w < 120 or h < 120:
            return
        N, d = a.N, a.data
        live = d is not None
        Tsys = sys_cycles(N)
        W = d["W"] if live else a.peek(a.W_e)
        cyc = 0 if (not live or tg < 0) else min(int(tg) + 1, Tsys)
        done = live and tg >= Tsys - 1e-9
        self.header(w, "ARRAY SISTÓLICO", f"{N}×{N} PEs · pesos estacionários · X → · somas ↓" if not done
                    else f"valid_out = 1 na borda {Tsys}", th["sys"], cyc, Tsys, done)

        # ---------- geometria ----------
        P = min(82, (w - 40) / (2.07 * N + 0.575), (h - 150) / (1.45 * N + 0.225))
        P = max(P, 16)
        pr = 0.45 * P                       # passo (menor) das regiões de registradores de atraso
        yc = 0.62 * P                       # célula da matriz Y
        lane_left = (N - 0.5) * pr + 0.3 * P
        total = 40 + P * (0.45 * N + 0.075 + N + 0.5 + 0.62 * N)
        ox = max(10, (w - total) / 2)
        gx0 = ox + 14 + lane_left
        gy0 = 54 + 34
        bs = 0.74 * P

        def Xp(p):
            return gx0 + (p + 0.5) * P if p >= -0.5 else gx0 + (p + 0.5) * pr

        def Yq(q):
            return gy0 + (q + 0.5) * P if q <= N - 0.5 else gy0 + N * P + (q - N + 0.5) * pr

        rowy = lambda r: Yq(r) - 0.2 * P    # fio de X de cada linha (parte de cima dos PEs)
        colx = lambda c: Xp(c) + 0.2 * P    # fio das somas de cada coluna (lado direito dos PEs)
        wire = mix(th["panel"], th["text"], 0.20)

        self.T(gx0 + N * P / 2, gy0 - 17, "grade de PEs", th["muted"], 11)
        self.T(gx0 - lane_left / 2 + 0.1 * P, gy0 - 17, "X entra", th["sys"], 11, True)

        # ---------- fios ----------
        for r in range(N):
            y = rowy(r)
            self.create_line(Xp(-r - 1), y, Xp(N - 0.3), y, fill=wire, width=2)
            for c in range(N):
                self.create_line(Xp(c) + bs / 2, y, Xp(c + 1) - bs / 2, y, fill=wire, width=2, arrow=tk.LAST,
                                 arrowshape=(7, 8, 3))
        for c in range(N):
            x = colx(c)
            self.create_line(x, gy0 - 4, x, Yq(2 * N - c), fill=wire, width=2)
            for r in range(N):
                self.create_line(x, Yq(r) + bs / 2, x, Yq(r + 1) - bs / 2, fill=wire, width=2, arrow=tk.LAST,
                                 arrowshape=(7, 8, 3))

        # ---------- registradores de atraso (entrada) e memória X ----------
        rg = 0.8 * pr
        for r in range(N):
            y = rowy(r)
            for k in range(1, r + 1):
                self.rr(Xp(-k) - rg / 2, y - rg / 2, Xp(-k) + rg / 2, y + rg / 2, 3, fill=th["panel2"],
                        outline=th["line"])
            mw, mh = 0.40 * P, 0.30 * P
            mxp = Xp(-r - 1)
            self.rr(mxp - mw / 2, y - mh / 2, mxp + mw / 2, y + mh / 2, 4, fill=mix(th["panel2"], th["sys"], 0.25),
                    outline=th["sys"])
            if P >= 40:
                self.T(mxp, y, f"X{r}", th["text"], 0.15 * P, True)
        # ---------- registradores de atraso (saída) ----------
        for c in range(N):
            x = colx(c)
            for k in range(1, N - c):
                self.rr(x - rg / 2, Yq(N + k) - rg / 2, x + rg / 2, Yq(N + k) + rg / 2, 3, fill=th["panel2"],
                        outline=th["line"])
            self.create_oval(x - 0.07 * P, Yq(2 * N - c) - 0.07 * P, x + 0.07 * P, Yq(2 * N - c) + 0.07 * P,
                             outline=th["ok"], width=2)
        if P >= 36:
            self.T(gx0 - lane_left / 2 + 0.1 * P, gy0 + N * P + 0.5 * P, "atrasos de\nentrada (skew)", th["muted"], 10.5)
            self.T(gx0 + N * P + 0.5 * P + 12 + N * yc / 2, gy0 + N * yc + 30,
                   "as colunas saem alinhadas\n(deskew) e são gravadas em Y", th["muted"], 10.5)

        # ---------- PEs ----------
        ti = int(math.floor(tg)) if live else -99
        phase = tg - ti if live else 0
        n_active = 0
        for r in range(N):
            for c in range(N):
                cx, cy = Xp(c), Yq(r)
                x1, y1, x2, y2 = cx - bs / 2, cy - bs / 2, cx + bs / 2, cy + bs / 2
                s_now = ti - r - c
                active = live and tg >= 0 and 0 <= s_now < N
                n_active += active
                eff = (s_now if phase >= 0.5 else s_now - 1) if (live and tg >= 0) else -1
                val = d["S"][c][min(eff, N - 1)][r] if (live and eff >= 0) else None
                base = th["pe"]
                inten = 0.0
                if active:
                    inten = 0.35 + 0.65 * math.sin(math.pi * phase)
                    fill = mix(base, th["sys"], 0.20 + 0.55 * inten)
                    for pad, al in ((2, 0.55), (5, 0.25)):
                        self.rr(x1 - pad, y1 - pad, x2 + pad, y2 + pad, 0.14 * P + pad, fill="",
                                outline=mix(th["panel"], th["sys"], al * inten), width=2)
                    outline = th["sys"]
                elif live and tg < 0:
                    fill = mix(base, th["accent"], 0.15 + 0.45 * abs(math.sin(math.pi * (tg + 1) * 2)))
                    outline = th["accent"]
                elif val is not None:
                    fill, outline = mix(base, th["sys"], 0.10), th["line"]
                else:
                    fill, outline = base, th["line"]
                self.rr(x1, y1, x2, y2, 0.14 * P, fill=fill, outline=outline, width=2 if active else 1)
                tc = self.ink(fill)
                if W[r][c] is not None:
                    self.T(x1 + 0.07 * P, y2 - 0.05 * P, f"w{W[r][c]}" if P >= 44 else str(W[r][c]),
                           mix(tc, fill, 0.35), max(7, 0.16 * P), False, "sw", mono=True)
                if val is not None:
                    txt = str(val)
                    self.T(cx - 0.02 * P, cy + 0.03 * P, txt, tc, fit_px(txt, bs * 0.9, 0.27 * P), True, mono=True)

        # ---------- matriz Y ----------
        ymx0 = gx0 + N * P + 0.5 * P + 12
        self.T(ymx0 + N * yc / 2, gy0 - 17, "Y = Wᵀ·X", th["ok"], 12, True)
        for c in range(N):
            for s in range(N):
                x1, y1 = ymx0 + s * yc, gy0 + c * yc
                age = tg - (s + 2 * N)
                if live and age >= -1e-9:
                    glow = max(0.0, 1 - age / 0.9)
                    fill = mix(mix(th["panel2"], th["ok"], 0.45), th["ok"], 0.55 * glow)
                    txt = str(d["Y"][c][s])
                    self.rr(x1 + 1, y1 + 1, x1 + yc - 1, y1 + yc - 1, 0.18 * yc, fill=fill, outline=th["ok"], width=1)
                    self.T(x1 + yc / 2, y1 + yc / 2, txt, self.ink(fill), fit_px(txt, yc * 0.9, 0.38 * yc), True, mono=True)
                else:
                    self.rr(x1 + 1, y1 + 1, x1 + yc - 1, y1 + yc - 1, 0.18 * yc, fill=th["panel2"], outline=th["line"])
                    self.T(x1 + yc / 2, y1 + yc / 2, "·", th["muted"], 0.4 * yc)

        # ---------- tokens ----------
        if live:
            for r in range(N):
                for s in range(N):
                    p = tg - s - r
                    if -r - 1 - 1e-9 <= p <= N - 0.3:
                        self.pill(Xp(p), rowy(r), str(d["X"][r][s]), th["sys"], P)
            for c in range(N):
                for s in range(N):
                    q = tg - s - c
                    if 1e-9 < q < 2 * N - c - 1e-9:
                        k = min(max(math.ceil(q - 1e-9) - 1, 0), N - 1)
                        self.pill(colx(c), Yq(q), str(d["S"][c][s][k]), th["psum"], P)
                    age = tg - (s + 2 * N)
                    if 0 <= age < 0.8:
                        rad = 0.12 * P + age * 0.45 * P
                        self.create_oval(colx(c) - rad, Yq(2 * N - c) - rad, colx(c) + rad, Yq(2 * N - c) + rad,
                                         outline=mix(th["panel"], th["ok"], 1 - age / 0.8), width=2)

        # ---------- rodapé ----------
        if not live:
            msg = "Aperte ▶ Executar: W é carregada nos PEs e as colunas de X entram escalonadas"
        elif tg < 0:
            msg = "ciclo 0 · en = 1 → pesos W carregados nos PEs"
        elif done:
            msg = f"valid_out = 1 · Y completo no ciclo {Tsys}"
        else:
            msg = f"ciclo {cyc}: {n_active} de {N * N} PEs calculando em paralelo"
        self.T(18, h - 16, msg, th["text"], 12, False, "w")
        if live:
            self.T(w - 18, h - 16, f"MACs: {systolic_macs_done(tg, N)} / {N ** 3}", th["sys"], 12, True, "e", mono=True)

    @staticmethod
    def active_pes(tg, n):
        return systolic_active(int(math.floor(tg)), n)


# ======================================================================================
class CpuView(Panel):
    CODE = ["for i in range(N):", "    for j in range(N):", "        acc = 0", "        for k in range(N):",
            "            acc += Wt[i][k] * X[k][j]", "        Y[i][j] = acc"]

    @staticmethod
    def phases(cpm):
        if cpm == 1:
            return ["MAC"]
        base = ["LOAD", "LOAD", "MUL", "ADD"]
        return base[-cpm:] if cpm <= 4 else base + ["stall"] * (cpm - 4)

    def draw(self, tg):
        self.delete("all")
        a, th = self.app, self.app.th
        w, h = self.winfo_width(), self.winfo_height()
        if w < 120 or h < 120:
            return
        N, cpm, d = a.N, a.cpm, a.data
        live = d is not None
        M = N ** 3
        Tcpu = M * cpm
        Wt = d["Wt"] if live else transpose(a.peek(a.W_e))
        X = d["X"] if live else a.peek(a.X_e)
        done = live and tg >= Tcpu - 1e-9
        running = live and 0 <= tg < Tcpu
        cyc = 0 if (not live or tg < 0) else min(int(tg) + 1, Tcpu)
        self.header(w, "CPU ESCALAR", f"1 MAC por vez · {cpm} ciclo(s) por MAC" if not done
                    else f"Y pronto após {M} MACs", th["cpu"], cyc, Tcpu, done)

        if running:
            mf = tg / cpm
            m = int(mf)
            frac = mf - m
            ci, cj, ck = mac_index(m, N)
            Mdone = m
        else:
            m, frac, ci, cj, ck = 0, 0.0, -1, -1, -1
            Mdone = M if done else 0

        # ---------- matrizes ----------
        opw = 34
        cs = max(16, min(54, (w - 28 - 2 * opw) / (3 * N), (h - 290) / N))
        mw = N * cs
        mx0 = (w - (3 * mw + 2 * opw)) / 2
        my0 = 54 + 36
        xs = [mx0, mx0 + mw + opw, mx0 + 2 * (mw + opw)]
        for x, t1, t2 in ((xs[0], "Wᵀ", "linha i"), (xs[1], "X", "coluna j"), (xs[2], "Y", "resultado")):
            self.T(x + mw / 2, my0 - 20, t1, th["text"], 15, True)
            self.T(x + mw / 2, my0 - 6, t2, th["muted"], 10)
        self.T(xs[0] + mw + opw / 2, my0 + mw / 2, "×", th["muted"], 22, True)
        self.T(xs[1] + mw + opw / 2, my0 + mw / 2, "=", th["muted"], 22, True)

        def cell(x, y, txt, fill, outline, tcol, lw=1):
            self.rr(x + 1, y + 1, x + cs - 1, y + cs - 1, 0.18 * cs, fill=fill, outline=outline, width=lw)
            self.T(x + cs / 2, y + cs / 2, txt, tcol, fit_px(txt, cs * 0.9, 0.40 * cs), True, mono=True)

        for i in range(N):
            for k in range(N):                                   # Wᵀ[i][k]
                fill, out, lw = th["panel2"], th["line"], 1
                if running and i == ci:
                    fill = mix(th["panel2"], th["cpu"], 0.14)
                    if k < ck:
                        fill = mix(th["panel2"], th["cpu"], 0.38)
                    elif k == ck:
                        fill, out, lw = th["cpu"], th["cpu"], 2
                cell(xs[0] + k * cs, my0 + i * cs, fmt(Wt[i][k]), fill, out, self.ink(fill), lw)
        for k in range(N):
            for j in range(N):                                   # X[k][j]
                fill, out, lw = th["panel2"], th["line"], 1
                if running and j == cj:
                    fill = mix(th["panel2"], th["cpu"], 0.14)
                    if k < ck:
                        fill = mix(th["panel2"], th["cpu"], 0.38)
                    elif k == ck:
                        fill, out, lw = th["cpu"], th["cpu"], 2
                cell(xs[1] + j * cs, my0 + k * cs, fmt(X[k][j]), fill, out, self.ink(fill), lw)
        for i in range(N):
            for j in range(N):                                   # Y[i][j]
                x, y = xs[2] + j * cs, my0 + i * cs
                if live and Mdone >= (i * N + j + 1) * N:
                    fill = mix(th["panel2"], th["ok"], 0.55)
                    cell(x, y, str(d["Y"][i][j]), fill, th["ok"], self.ink(fill))
                elif running and (i, j) == (ci, cj):
                    prev = cpu_acc_before(Wt, X, ci, cj, ck)
                    run = prev + (Wt[ci][ck] * X[ck][cj] if frac >= 0.5 else 0)
                    cell(x, y, str(run), mix(th["panel2"], th["cpu"], 0.22), th["cpu"], th["text"], 2)
                else:
                    cell(x, y, "·", th["panel2"], th["line"], th["muted"])

        # ---------- caixa da conta ----------
        ey, eh = my0 + mw + 14, 46
        self.rr(14, ey, w - 14, ey + eh, 10, fill=th["panel2"], outline=th["cpu"] if running else th["line"],
                width=2 if running else 1)
        if not live:
            self.T(w / 2, ey + eh / 2, "Aperte ▶ Executar: a CPU faz um MAC de cada vez", th["muted"], 13)
        elif tg < 0:
            self.T(w / 2, ey + eh / 2, "carregando Wᵀ e X na memória…", th["muted"], 13)
        elif done:
            self.T(w / 2, ey + eh / 2, f"✓ Y completo: {M} MACs em {Tcpu} ciclos", th["ok"], 15, True)
        else:
            prev = cpu_acc_before(Wt, X, ci, cj, ck)
            av, bv = Wt[ci][ck], X[ck][cj]
            txt = f"acc = {prev} + {av} × {bv}" + (f" = {prev + av * bv}" if frac >= 0.5 else "")
            self.T(24, ey + 12, f"MAC {m + 1}/{M}", th["muted"], 10.5, True, "w")
            self.T(w / 2, ey + eh / 2 + 4, txt, th["cpu"], fit_px(txt, w - 120, 20), True, mono=True)
            if cpm > 1:
                ph = self.phases(cpm)
                cur = min(int(frac * cpm), cpm - 1)
                chip_w = 40
                x0 = w - 24 - chip_w * len(ph)
                for n_, nm in enumerate(ph):
                    on = n_ == cur
                    self.rr(x0 + n_ * chip_w, ey + 6, x0 + n_ * chip_w + chip_w - 3, ey + 22, 4,
                            fill=th["cpu"] if on else th["panel"], outline=th["cpu"] if on else th["line"])
                    self.T(x0 + n_ * chip_w + chip_w / 2 - 1.5, ey + 14, nm, self.ink(th["cpu"]) if on else th["muted"],
                           8.5, True)

        # ---------- código ----------
        y0 = ey + eh + 10
        chips = (("i", ci), ("j", cj), ("k", ck))
        x = 14
        for nm, v in chips:
            on = running
            txt = f"{nm} = {v}" if on else f"{nm} = –"
            wd = 62
            self.rr(x, y0, x + wd, y0 + 20, 10, fill=mix(th["panel"], th["cpu"], 0.2 if on else 0.05),
                    outline=th["cpu"] if on else th["line"])
            self.T(x + wd / 2, y0 + 10, txt, th["text"] if on else th["muted"], 11, True, mono=True)
            x += wd + 6
        rem = h - 30 - (y0 + 28)
        lh = max(11, min(19, rem / 6.3))
        top = y0 + 26
        self.rr(14, top, w - 14, top + 6 * lh + 8, 10, fill=mix(th["panel"], th["bg"], 0.55), outline=th["line"])
        hl = 4 if running and not (ck == N - 1 and frac >= 0.6) else (5 if running else (5 if done else -1))
        for n_, line in enumerate(self.CODE):
            ly = top + 4 + n_ * lh
            if n_ == hl:
                self.create_rectangle(15, ly, w - 15, ly + lh, fill=mix(th["panel"], th["cpu"], 0.28), outline="")
                self.create_rectangle(15, ly, 19, ly + lh, fill=th["cpu"], outline="")
            self.T(28, ly + lh / 2, line, th["text"] if n_ == hl else th["muted"], lh * 0.74, n_ == hl, "w", mono=True)

        # ---------- rodapé ----------
        self.T(18, h - 16, f"CPU escalar · N³ = {M} multiplicações-acumulações, uma de cada vez", th["text"], 12, False, "w")
        if live:
            self.T(w - 18, h - 16, f"MACs: {Mdone} / {M}", th["cpu"], 12, True, "e", mono=True)


# ======================================================================================
class RaceView(Panel):
    def draw(self, tg):
        self.delete("all")
        a, th = self.app, self.app.th
        w, h = self.winfo_width(), self.winfo_height()
        if w < 200:
            return
        N, cpm = a.N, a.cpm
        Ts, Tc = sys_cycles(N), N ** 3 * cpm
        Tt = max(Ts, Tc)
        live = a.data is not None
        pos = max(tg, 0) if live else 0
        label_w, right_w = 170, 300
        x0, x1 = 18 + label_w, w - right_w
        rows = ((th["sys"], "ARRAY SISTÓLICO", Ts, 22), (th["cpu"], "CPU ESCALAR", Tc, 56))
        for color, name, T, y in rows:
            self.T(18, y + 11, name, color, 13, True, "w")
            self.rr(x0, y, x1, y + 22, 11, fill=th["panel2"], outline=th["line"])
            frac = min(pos, T) / Tt
            if frac > 0:
                self.rr(x0, y, max(x0 + 22, x0 + (x1 - x0) * frac), y + 22, 11, fill=color, outline="")
            fin = live and pos >= T - 1e-9
            self.T(x1 + 12, y + 11, f"{T} ciclos" + ("  ✓" if fin else ""), th["ok"] if fin else color, 14, True, "w",
                   mono=True)
        # marca de onde o array termina, sobre a faixa da CPU
        if Tc > Ts:
            mx = x0 + (x1 - x0) * Ts / Tt
            self.create_line(mx, 52, mx, 84, fill=th["sys"], width=2, dash=(3, 2))
            self.T(mx + 4, 90, "array termina aqui", th["sys"], 10, False, "w")
        # ganho
        ratio = Tc / Ts
        sp = f"{ratio:.1f}".replace(".", ",")
        gx = w - 82
        self.rr(gx - 70, 10, gx + 70, 92, 14, fill=mix(th["panel"], th["ok"], 0.12), outline=th["ok"] if ratio >= 1 else th["bad"])
        self.T(gx, 24, "GANHO", th["muted"], 10.5, True)
        self.T(gx, 52, f"{sp}×", th["ok"] if ratio >= 1 else th["bad"], 30, True, mono=True)
        self.T(gx, 79, "menos ciclos" if ratio >= 1 else "mais ciclos", th["muted"], 11)
        self.T(18, h - 10,
               f"Modelo: CPU escalar ideal, {cpm} ciclo(s)/MAC, sem custo de laço ou memória · "
               f"array: até {N * N} MACs por ciclo, latência 3N−1 = {Ts}",
               th["muted"], 10.5, False, "w")
