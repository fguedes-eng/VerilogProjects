"""Array sistólico × CPU: animação lado a lado de Y = Wᵀ·X, com ciclos contados em cada lado.

O array é verificado em paralelo contra o RTL real (Verilator) quando ele estiver instalado.
Atalhos: Espaço = executar/pausar · ← → = voltar/avançar um ciclo · Home = reiniciar · End = ir ao fim.
"""
import math
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

from model import cpu_cycles, partials, sys_cycles, transpose
from sim_backend import Sim, SimError, expected
from themes import THEMES, mix, pick_fonts
from views import CpuView, RaceView, SystolicView


class FlatButton(tk.Label):
    """Botão feito de Label: respeita cores em qualquer sistema."""

    def __init__(self, master, text, command, bg, fg, font, hover=0.14, padx=16, pady=7):
        super().__init__(master, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady, cursor="hand2")
        self._bg, self._fg, self._cmd, self._hover, self._on = bg, fg, command, hover, True
        self.bind("<Enter>", lambda e: self._on and self.config(bg=mix(self._bg, "#ffffff", self._hover)))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: self._on and self._cmd())

    def enable(self, on):
        self._on = on
        self.config(fg=self._fg if on else mix(self._bg, self._fg, 0.35), cursor="hand2" if on else "arrow")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Array sistólico × CPU — Wᵀ·X animado")
        self.geometry("1500x940")
        self.minsize(1180, 780)
        self.sim, self.sim_lock, self.q = Sim(), threading.Lock(), queue.Queue()
        self.size_v, self.width_v = tk.IntVar(value=3), tk.IntVar(value=8)
        self.acc_v, self.cpm_v = tk.IntVar(value=20), tk.IntVar(value=1)
        self.speed_v = tk.DoubleVar(value=3.0)
        self.theme_v = tk.StringVar(value="Neon")
        self.th = THEMES["Neon"]
        self.fs, self.fm = pick_fonts(self)
        self.N, self.cpm = 3, 1
        self.data, self.tg, self.playing = None, -1.0, False
        self.need, self.run_id, self.rtl = True, 0, ("idle", "RTL: ainda não verificado")
        self.W_e, self.X_e = [], []
        self.mats_open = True
        self.build()
        self._example()
        self.protocol("WM_DELETE_WINDOW", self._close)
        for key, fn in (("<space>", self.toggle_play), ("<Right>", self.step_fwd), ("<Left>", self.step_back),
                        ("<Home>", self.restart), ("<End>", self.to_end)):
            self.bind(key, lambda e, f=fn: None if isinstance(self.focus_get(), (tk.Entry, tk.Spinbox)) else f())
        self.last = time.perf_counter()
        self.after(20, self.tick)

    # ------------------------------------------------------------------ propriedades
    @property
    def Tsys(self):
        return sys_cycles(self.N)

    @property
    def Tcpu(self):
        return cpu_cycles(self.N, self.cpm)

    @property
    def Ttot(self):
        return max(self.Tsys, self.Tcpu)

    # ------------------------------------------------------------------ construção da interface
    def _btn(self, parent, text, cmd, primary=False, **kw):
        th = self.th
        bg = th["accent"] if primary else th["panel2"]
        fg = th["btn_fg"] if primary else th["text"]
        return FlatButton(parent, text, cmd, bg, fg, (self.fs, -13, "bold"), **kw)

    def _lbl(self, parent, text, color=None, px=13, bold=False, mono=False, bg=None):
        th = self.th
        return tk.Label(parent, text=text, fg=color or th["text"], bg=bg or th["bg"], justify="left",
                        font=(self.fm if mono else self.fs, -px, "bold" if bold else "normal"))

    def _spin(self, parent, var, lo, hi):
        th = self.th
        return tk.Spinbox(parent, from_=lo, to=hi, width=3, textvariable=var, command=self._param_changed,
                          font=(self.fm, -13), bg=th["entry"], fg=th["text"], insertbackground=th["text"],
                          buttonbackground=th["panel2"], relief="flat", highlightthickness=1,
                          highlightbackground=th["line"], highlightcolor=th["accent"], justify="center")

    def build(self):
        th = self.th
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=th["bg"])

        # ---- título ----
        hd = tk.Frame(self, bg=th["bg"])
        hd.pack(fill="x", padx=20, pady=(14, 4))
        self._lbl(hd, "SISTÓLICO", th["sys"], 27, True).pack(side="left")
        self._lbl(hd, "  vs  ", th["muted"], 18).pack(side="left")
        self._lbl(hd, "CPU", th["cpu"], 27, True).pack(side="left")
        self._lbl(hd, "     Y = Wᵀ · X — a mesma conta, dois jeitos de calcular", th["muted"], 14).pack(side="left")
        om = tk.OptionMenu(hd, self.theme_v, *THEMES, command=self._theme)
        om.config(bg=th["panel2"], fg=th["text"], activebackground=th["line"], activeforeground=th["text"],
                  relief="flat", highlightthickness=0, bd=0, font=(self.fs, -13, "bold"), padx=10)
        om["menu"].config(bg=th["panel2"], fg=th["text"], activebackground=th["accent"], activeforeground="#ffffff",
                          font=(self.fs, -13))
        om.pack(side="right")
        self._lbl(hd, "Tema ", th["muted"], 13).pack(side="right")

        # ---- parâmetros ----
        self.params = tk.Frame(self, bg=th["bg"])
        self.params.pack(fill="x", padx=20, pady=4)
        pr = self.params
        for text, var, lo, hi in (("SIZE", self.size_v, 2, 8), ("WIDTH", self.width_v, 2, 16),
                                  ("ACC", self.acc_v, 8, 32), ("ciclos/MAC da CPU", self.cpm_v, 1, 8)):
            self._lbl(pr, text, th["muted"], 13).pack(side="left", padx=(0, 4))
            sp = self._spin(pr, var, lo, hi)
            sp.pack(side="left", padx=(0, 14))
            sp.bind("<Return>", lambda e: self._param_changed())
            sp.bind("<FocusOut>", lambda e: self._param_changed())
        for text, fn in (("Aleatório", self._random), ("X = identidade", self._identity), ("Zerar", self._clear),
                         ("Pasta RTL…", self._pick_rtl)):
            self._btn(pr, text, fn, padx=12, pady=5).pack(side="left", padx=3)
        self.btn_mats = self._btn(pr, "▾ matrizes" if self.mats_open else "▸ matrizes", self._toggle_mats,
                                  padx=12, pady=5)
        self.btn_mats.pack(side="right")

        # ---- matrizes de entrada ----
        self.mats = tk.Frame(self, bg=th["bg"])
        if self.mats_open:
            self.mats.pack(fill="x", padx=20, pady=(2, 4))
        self._grids()

        # ---- transporte ----
        self.transport = tr = tk.Frame(self, bg=th["bg"])
        tr.pack(fill="x", padx=20, pady=(6, 6))
        self.btn_play = self._btn(tr, "▶  Executar", self.toggle_play, primary=True, padx=22, pady=8)
        self.btn_play.pack(side="left", padx=(0, 8))
        self._btn(tr, "↺ Reiniciar", self.restart, padx=12, pady=8).pack(side="left", padx=3)
        self._btn(tr, "◀ Ciclo", self.step_back, padx=12, pady=8).pack(side="left", padx=3)
        self._btn(tr, "Ciclo ▶", self.step_fwd, padx=12, pady=8).pack(side="left", padx=3)
        self._btn(tr, "Fim »", self.to_end, padx=12, pady=8).pack(side="left", padx=3)
        self._lbl(tr, "   velocidade", th["muted"], 13).pack(side="left")
        tk.Scale(tr, from_=0.5, to=40, resolution=0.5, orient="horizontal", variable=self.speed_v, length=200,
                 showvalue=False, bg=th["accent"], fg=th["text"], troughcolor=th["line"], highlightthickness=0,
                 bd=0, width=12, sliderlength=22, sliderrelief="flat", activebackground=mix(th["accent"], "#ffffff", 0.3), command=lambda v: self._speed_lbl()
                 ).pack(side="left", padx=6)
        self.lbl_speed = self._lbl(tr, "", th["text"], 13, True, True)
        self.lbl_speed.pack(side="left")
        self._speed_lbl()
        self.lbl_clock = self._lbl(tr, "", th["muted"], 14, True, True)
        self.lbl_clock.pack(side="right")

        # ---- painéis ----
        body = tk.Frame(self, bg=th["bg"])
        body.pack(fill="both", expand=True, padx=20, pady=(2, 4))
        body.columnconfigure((0, 1), weight=1, uniform="p")
        body.rowconfigure(0, weight=1)
        self.bd_sys = tk.Frame(body, bg=th["line"], padx=1, pady=1)
        self.bd_cpu = tk.Frame(body, bg=th["line"], padx=1, pady=1)
        self.bd_sys.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.bd_cpu.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.sv = SystolicView(self.bd_sys, self)
        self.cv = CpuView(self.bd_cpu, self)
        self.sv.pack(fill="both", expand=True)
        self.cv.pack(fill="both", expand=True)

        # ---- corrida ----
        bd_r = tk.Frame(self, bg=th["line"], padx=1, pady=1)
        bd_r.pack(fill="x", padx=20, pady=(4, 4))
        self.race = RaceView(bd_r, self)
        self.race.config(height=118)
        self.race.pack(fill="x")

        # ---- status ----
        st = tk.Frame(self, bg=th["bg"])
        st.pack(fill="x", padx=20, pady=(2, 10))
        self.chip = tk.Label(st, text="", font=(self.fs, -12, "bold"), padx=10, pady=3)
        self.chip.pack(side="left")
        self._lbl(st, "Espaço: executar/pausar  ·  ← →: um ciclo  ·  Home/End", th["muted"], 12).pack(side="right")
        self._chip_update()
        self._sync_buttons()
        self.request_draw()

    # ------------------------------------------------------------------ matrizes de entrada
    def _grids(self):
        th = self.th
        for w in self.mats.winfo_children():
            w.destroy()
        N = self.N

        def block(col, title, sub, color):
            fr = tk.Frame(self.mats, bg=th["bg"])
            fr.grid(row=0, column=col, padx=(0, 26), sticky="n")
            head = tk.Frame(fr, bg=th["bg"])
            head.grid(row=0, column=0, columnspan=N, sticky="w", pady=(0, 3))
            self._lbl(head, title, color, 15, True).pack(side="left")
            self._lbl(head, "  " + sub, th["muted"], 12).pack(side="left")
            grid = []
            for r in range(N):
                row = []
                for c in range(N):
                    e = tk.Entry(fr, width=5 if N <= 5 else 4, justify="center", font=(self.fm, -13), bg=th["entry"],
                                 fg=th["text"], insertbackground=th["text"], relief="flat", highlightthickness=1,
                                 highlightbackground=th["line"], highlightcolor=color)
                    e.grid(row=r + 1, column=c, padx=1, pady=1, ipady=3)
                    e.bind("<KeyRelease>", lambda ev: self.mark_dirty())
                    row.append(e)
                grid.append(row)
            return grid

        self.W_e = block(0, "W", "pesos (ficam parados nos PEs)", th["accent"])
        self.X_e = block(1, "X", "entra pela esquerda, escalonado", th["sys"])
        info = tk.Frame(self.mats, bg=th["bg"])
        info.grid(row=0, column=2, sticky="nw")
        self._lbl(info, "Y = Wᵀ · X", th["ok"], 15, True).pack(anchor="w")
        self._lbl(info, "PE[r][c] guarda W[r][c]; as somas descem\npela coluna. Edite as matrizes e aperte\n"
                  "▶ Executar.", th["muted"], 12).pack(anchor="w")

    def _toggle_mats(self):
        self.mats_open = not self.mats_open
        if self.mats_open:
            self.mats.pack(fill="x", padx=20, pady=(2, 4), after=self.params)
        else:
            self.mats.pack_forget()
        self.btn_mats.config(text="▾ matrizes" if self.mats_open else "▸ matrizes")
        self.request_draw()

    def peek(self, grid):
        out = []
        for row in grid:
            vals = []
            for e in row:
                try:
                    vals.append(int(e.get()))
                except (ValueError, tk.TclError):
                    vals.append(None)
            out.append(vals)
        return out

    def _read(self, grid, name):
        wd = self.width_v.get()
        lo, hi = -(1 << (wd - 1)), (1 << (wd - 1)) - 1
        M = []
        for r, row in enumerate(grid):
            vals = []
            for c, e in enumerate(row):
                try:
                    v = int(e.get())
                except ValueError:
                    raise ValueError(f"{name}[{r}][{c}] não é um inteiro: '{e.get()}'")
                if not lo <= v <= hi:
                    raise ValueError(f"{name}[{r}][{c}] = {v} fora da faixa [{lo}, {hi}] para WIDTH={wd}")
                vals.append(v)
            M.append(vals)
        return M

    def _set(self, grid, M):
        for r, row in enumerate(grid):
            for c, e in enumerate(row):
                e.delete(0, "end")
                e.insert(0, str(M[r][c]))

    def _example(self):
        n = self.N
        self._set(self.W_e, [[1, 2, 3], [2, 3, 1], [3, 3, 2]] if n == 3 else
                  [[r * n + c + 1 for c in range(n)] for r in range(n)])
        # X "interessante" (com identidade quase tudo vira zero e a animação perde graça)
        self._set(self.X_e, [[1, 0, 2], [3, 1, 1], [2, 2, 1]] if n == 3 else
                  [[(r * 3 + c * 2) % 4 for c in range(n)] for r in range(n)])
        self.mark_dirty()

    def _identity(self):
        n = self.N
        self._set(self.X_e, [[int(r == c) for c in range(n)] for r in range(n)])
        self.mark_dirty()

    def _random(self):
        n = self.N
        hi = min((1 << (self.width_v.get() - 1)) - 1, 9)
        rnd = lambda: [[random.randint(-hi, hi) for _ in range(n)] for _ in range(n)]
        self._set(self.W_e, rnd())
        self._set(self.X_e, rnd())
        self.mark_dirty()

    def _clear(self):
        n = self.N
        self._set(self.W_e, [[0] * n for _ in range(n)])
        self._set(self.X_e, [[0] * n for _ in range(n)])
        self.mark_dirty()

    def _pick_rtl(self):
        d = filedialog.askdirectory(initialdir=self.sim.rtl_dir, title="Pasta com os .sv do projeto")
        if d:
            self.sim.rtl_dir = d
            self.mark_dirty()
            self._set_chip("idle", f"RTL: {d}")

    def _param_changed(self):
        try:
            n, cpm = int(self.size_v.get()), int(self.cpm_v.get())
            self.width_v.get(), self.acc_v.get()
        except (tk.TclError, ValueError):
            return
        n, cpm = max(2, min(8, n)), max(1, min(8, cpm))
        changed = n != self.N
        self.N, self.cpm = n, cpm
        if changed:
            self._grids()
            self._example()
            self.speed_v.set(float(max(3.0, min(40.0, round(self.Tcpu / 14 * 2) / 2))))
            self._speed_lbl()
        self.mark_dirty()

    def _theme(self, name):
        saved = ([[e.get() for e in r] for r in self.W_e], [[e.get() for e in r] for r in self.X_e])
        self.th = THEMES[name]
        self.data, self.playing, self.tg = None, False, -1.0
        self.run_id += 1
        self.build()
        for grid, vals in zip((self.W_e, self.X_e), saved):
            for r, row in enumerate(grid):
                for c, e in enumerate(row):
                    e.delete(0, "end")
                    e.insert(0, vals[r][c])
        self._set_chip("idle", "RTL: ainda não verificado")

    # ------------------------------------------------------------------ preparação e RTL
    def prepare(self):
        try:
            W, X = self._read(self.W_e, "W"), self._read(self.X_e, "X")
            self.cpm = max(1, min(8, int(self.cpm_v.get())))
        except (ValueError, tk.TclError) as e:
            messagebox.showerror("Entrada inválida", str(e))
            return False
        N = self.N
        self.data = dict(W=W, X=X, Wt=transpose(W), Y=expected(W, X), S=partials(W, X))
        self.tg = -1.0
        self.run_id += 1
        rid, wd, acc, Y = self.run_id, self.width_v.get(), self.acc_v.get(), self.data["Y"]
        self._set_chip("run", "RTL: compilando e simulando no Verilator…")
        threading.Thread(target=self._rtl_worker, args=(rid, N, wd, acc, W, X, Y), daemon=True).start()
        return True

    def _rtl_worker(self, rid, n, wd, acc, W, X, Y):
        with self.sim_lock:
            try:
                self.sim.build(n, wd, acc)
                self.q.put((rid, "res", self.sim.run(W, X), Y, n))
            except SimError as e:
                self.q.put((rid, "err", str(e)))
            except Exception as e:  # noqa: BLE001
                self.q.put((rid, "err", f"{type(e).__name__}: {e}"))

    def _poll(self):
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                return
            if msg[0] != self.run_id:
                continue
            if msg[1] == "err":
                if "Verilator não encontrado" in msg[2]:
                    self._set_chip("na", "RTL: Verilator não encontrado — a animação usa o modelo verificado")
                else:
                    print(msg[2])
                    self._set_chip("bad", "RTL: erro ao compilar/simular (detalhes no terminal)")
                continue
            _, _, res, Y, n = msg
            if not res["ok"]:
                self._set_chip("bad", "RTL: TIMEOUT — valid_out nunca subiu")
            elif res["Y"] != Y:
                self._set_chip("bad", "RTL: Y obtido DIFERE do esperado")
            elif res["cycles"] != sys_cycles(n):
                self._set_chip("warn", f"RTL: Y confere, mas valid_out na borda {res['cycles']} "
                                       f"(modelo: {sys_cycles(n)})")
            else:
                self._set_chip("ok", f"RTL verificado (Verilator): Y confere · valid_out na borda {res['cycles']}")

    def _set_chip(self, kind, text):
        self.rtl = (kind, text)
        self._chip_update()

    def _chip_update(self):
        th = self.th
        kind, text = self.rtl
        col = {"ok": th["ok"], "bad": th["bad"], "warn": th["cpu"], "run": th["accent"],
               "na": th["muted"], "idle": th["muted"]}[kind]
        try:
            self.chip.config(text=("● " if kind != "idle" else "○ ") + text, fg=col, bg=mix(th["bg"], col, 0.16))
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ transporte
    def mark_dirty(self):
        self.data, self.playing, self.tg = None, False, -1.0
        self.run_id += 1
        if hasattr(self, "btn_play"):
            self._set_chip("idle", "RTL: ainda não verificado")
            self._sync_buttons()
            self.request_draw()

    def toggle_play(self):
        if self.data is None:
            if not self.prepare():
                return
            self.playing = True
        elif self.playing:
            self.playing = False
        else:
            if self.tg >= self.Ttot - 1e-9:
                self.tg = -1.0
            self.playing = True
        self._sync_buttons()
        self.request_draw()

    def _ensure(self):
        return self.data is not None or self.prepare()

    def step_fwd(self):
        if not self._ensure():
            return
        self.playing = False
        self.tg = min(math.floor(self.tg + 1e-9) + 1, self.Ttot)
        self._sync_buttons()
        self.request_draw()

    def step_back(self):
        if not self._ensure():
            return
        self.playing = False
        self.tg = max(-1.0, math.ceil(self.tg - 1e-9) - 1)
        self._sync_buttons()
        self.request_draw()

    def restart(self):
        if self.data is not None:
            self.tg, self.playing = -1.0, False
        self._sync_buttons()
        self.request_draw()

    def to_end(self):
        if not self._ensure():
            return
        self.playing, self.tg = False, float(self.Ttot)
        self._sync_buttons()
        self.request_draw()

    def _sync_buttons(self):
        if self.data is None:
            txt = "▶  Executar"
        elif self.playing:
            txt = "❚❚  Pausar"
        elif self.tg >= self.Ttot - 1e-9:
            txt = "↻  Rodar de novo"
        elif self.tg <= -1.0 + 1e-9:
            txt = "▶  Executar"
        else:
            txt = "▶  Continuar"
        self.btn_play.config(text=txt)

    def _speed_lbl(self):
        self.lbl_speed.config(text=f"{self.speed_v.get():g} ciclos/s")

    # ------------------------------------------------------------------ laço de animação
    def request_draw(self):
        self.need = True

    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.last, 0.1)
        self.last = now
        self._poll()
        if self.playing and self.data is not None:
            self.tg += dt * self.speed_v.get()
            if self.tg >= self.Ttot:
                self.tg, self.playing = float(self.Ttot), False
                self._sync_buttons()
            self.need = True
        if self.need:
            self.need = False
            self.redraw()
        self.after(16, self.tick)

    def redraw(self):
        tg = self.tg
        self.sv.draw(tg)
        self.cv.draw(tg)
        self.race.draw(tg)
        live = self.data is not None
        self.bd_sys.config(bg=self.th["ok"] if live and tg >= self.Tsys - 1e-9 else self.th["line"])
        self.bd_cpu.config(bg=self.th["ok"] if live and tg >= self.Tcpu - 1e-9 else self.th["line"])
        clk = max(0, min(int(tg) + 1, self.Ttot)) if live and tg >= 0 else 0
        self.lbl_clock.config(text=f"relógio global: ciclo {clk}")

    def _close(self):
        self.sim.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
