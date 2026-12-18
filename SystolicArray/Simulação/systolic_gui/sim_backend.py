"""Ponte entre o Python e o Verilator: compila o testbench, escreve entrada.txt, roda e lê saida.txt."""
import glob
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


class SimError(Exception):
    pass


class Sim:
    def __init__(self, rtl_dir=None, tb_path=None):
        self.rtl_dir = rtl_dir or os.path.join(HERE, "rtl")
        self.tb_path = tb_path or os.path.join(HERE, "tb_file.sv")
        self.work = tempfile.mkdtemp(prefix="systolic_sim_")
        self.key = None
        self.log = ""

    def _exe(self):
        return os.path.join(self.work, "obj", "sim")

    def build(self, size, width, acc, force=False):
        """Recompila só se SIZE/WIDTH/ACC ou os arquivos mudaram."""
        if shutil.which("verilator") is None:
            raise SimError("Verilator não encontrado no PATH (precisa da versão 5 ou superior).")
        files = sorted(glob.glob(os.path.join(self.rtl_dir, "*.sv")) +
                       glob.glob(os.path.join(self.rtl_dir, "*.v")))
        if not files:
            raise SimError(f"Nenhum .sv/.v em {self.rtl_dir}")
        stamp = tuple(os.path.getmtime(f) for f in files + [self.tb_path])
        key = (size, width, acc, tuple(files), stamp)
        if not force and key == self.key and os.path.exists(self._exe()):
            return False
        cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "-Wno-lint", "-Wno-style",
               "--top-module", "tb_file", "--Mdir", os.path.join(self.work, "obj"), "-o", "sim",
               f"-GSIZE={size}", f"-GWIDTH={width}", f"-GACC={acc}", "-j", "0",
               *files, self.tb_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.log = r.stdout + r.stderr
        if r.returncode != 0 or not os.path.exists(self._exe()):
            raise SimError("Falha ao compilar:\n" + self.log[-3000:])
        self.key = key
        return True

    def run(self, W, X, timeout=30):
        """W e X: listas de listas de int (size x size). Retorna {'ok','cycles','Y'}."""
        size = len(W)
        fin = os.path.join(self.work, "entrada.txt")
        fout = os.path.join(self.work, "saida.txt")
        if os.path.exists(fout):
            os.remove(fout)
        with open(fin, "w") as f:
            for M in (W, X):
                for row in M:
                    f.write(" ".join(str(v) for v in row) + "\n")
        try:
            r = subprocess.run([self._exe(), f"+in={fin}", f"+out={fout}"],
                               capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SimError("O simulador passou do limite de tempo.")
        if not os.path.exists(fout):
            raise SimError("O simulador não gerou saida.txt:\n" + (r.stdout + r.stderr)[-2000:])
        with open(fout) as f:
            lines = [l.strip() for l in f if l.strip()]
        if lines[0] == "TIMEOUT":
            return {"ok": False, "cycles": None, "Y": None}
        cycles = int(lines[0].split()[1])
        Y = [[int(v) for v in l.split()] for l in lines[1:1 + size]]
        return {"ok": True, "cycles": cycles, "Y": Y}

    def close(self):
        shutil.rmtree(self.work, ignore_errors=True)


def expected(W, X):
    """Y[c][s] = soma_r W[r][c] * X[r][s]  (Y = Wᵀ·X, convenção do array)."""
    n = len(W)
    return [[sum(W[r][c] * X[r][s] for r in range(n)) for s in range(n)] for c in range(n)]
