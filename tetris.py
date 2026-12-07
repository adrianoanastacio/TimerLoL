"""Tetris 1v1 sincronizado (abre com o comando 'tetris' no minichat)."""
import random
import tkinter as tk

W, H = 10, 20
C = 26          # célula do seu tabuleiro
OC = 13         # célula do tabuleiro do adversário
COLORS = [None, "#00d8ff", "#ffd500", "#b04dff", "#3ddc62", "#ff4d4d",
          "#3d7bff", "#ff9a1f", "#5c6573"]
SHAPES = [
    None,
    [[1, 1, 1, 1]],             # I
    [[2, 2], [2, 2]],           # O
    [[0, 3, 0], [3, 3, 3]],     # T
    [[0, 4, 4], [4, 4, 0]],     # S
    [[5, 5, 0], [0, 5, 5]],     # Z
    [[6, 0, 0], [6, 6, 6]],     # J
    [[0, 0, 7], [7, 7, 7]],     # L
]
PANEL = 90      # coluna do "guardar" e "próxima"
PC = 16         # célula das miniaturas
ATTACK = {1: 0, 2: 1, 3: 2, 4: 4}
BG = "#10141c"


def rot(m):
    return [list(r) for r in zip(*m[::-1])]


class Tetris:
    def __init__(self, app, seed):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("Tetris 1v1")
        self.win.configure(bg=BG)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.cv = tk.Canvas(self.win, width=W * C + 30 + PANEL + W * OC + 10, height=H * C + 10,
                            bg=BG, highlightthickness=0)
        self.cv.pack(padx=8, pady=8)
        self.info = tk.Label(self.win, bg=BG, fg="white", font=("Consolas", 10), justify="left")
        self.info.pack(anchor="w", padx=8)
        tk.Label(self.win, bg=BG, fg="#6b7a90", font=("Segoe UI", 8),
                 text="← → mover · ↑ girar · ↓ descer · Espaço cair · C/Shift guardar · R revanche").pack(pady=(0, 6))
        for k, f in (("<Left>", lambda e: self.move(-1)), ("<Right>", lambda e: self.move(1)),
                     ("<Down>", lambda e: self.soft()), ("<Up>", lambda e: self.rotate()),
                     ("<space>", lambda e: self.hard()), ("<c>", lambda e: self.hold()),
                     ("<C>", lambda e: self.hold()), ("<Shift_L>", lambda e: self.hold()),
                     ("<Shift_R>", lambda e: self.hold()), ("<r>", lambda e: self.rematch()),
                     ("<R>", lambda e: self.rematch())):
            self.win.bind(k, f)
        self._job = None
        self.closed = False
        self.reset(seed)

    # ---------- estado ----------
    def reset(self, seed):
        if self._job:
            self.win.after_cancel(self._job)
        self.rng = random.Random(seed)   # mesma sequência de peças nos dois PCs
        self.queue = []
        self.held = None
        self.can_hold = True
        self.board = [[0] * W for _ in range(H)]
        self.opp = "0" * (W * H)
        self.opp_score = 0
        self.score = self.lines = 0
        self.pending = 0
        self.alive = False
        self.result = ""
        self.last_sent = ""
        self.spawn()
        self.countdown(3)
        self.win.focus_force()

    def countdown(self, n):
        if self.closed:
            return
        self.result = f"começa em {n}…" if n else ""
        self.draw()
        if n:
            self._job = self.win.after(1000, self.countdown, n - 1)
        else:
            self.alive = True
            self.fall()
            self.sync()

    def next_piece(self):
        while len(self.queue) < 2:
            bag = list(range(1, 8))
            self.rng.shuffle(bag)
            self.queue += bag
        return self.queue.pop(0)

    def spawn(self, pid=None):
        self.pid = pid or self.next_piece()
        if not self.queue:
            bag = list(range(1, 8))
            self.rng.shuffle(bag)
            self.queue += bag
        self.p = SHAPES[self.pid]
        self.px = W // 2 - len(self.p[0]) // 2
        self.py = 0
        if self.hit(self.p, self.px, self.py):
            self.lose()

    def hit(self, s, x, y):
        for r, row in enumerate(s):
            for c, v in enumerate(row):
                if v:
                    X, Y = x + c, y + r
                    if X < 0 or X >= W or Y >= H or (Y >= 0 and self.board[Y][X]):
                        return True
        return False

    # ---------- controles ----------
    def move(self, d):
        if self.alive and not self.hit(self.p, self.px + d, self.py):
            self.px += d
            self.draw()

    def rotate(self):
        if not self.alive:
            return
        s = rot(self.p)
        for kick in (0, -1, 1, -2, 2):
            if not self.hit(s, self.px + kick, self.py):
                self.p, self.px = s, self.px + kick
                self.draw()
                return

    def hold(self):
        if not self.alive or not self.can_hold:
            return
        self.can_hold = False
        if self.held is None:
            self.held = self.pid
            self.spawn()
        else:
            self.held, pid = self.pid, self.held
            self.spawn(pid)
        self.draw()

    def soft(self):
        if self.alive:
            if not self.hit(self.p, self.px, self.py + 1):
                self.py += 1
                self.score += 1
                self.draw()
            else:
                self.lock()

    def hard(self):
        if not self.alive:
            return
        while not self.hit(self.p, self.px, self.py + 1):
            self.py += 1
            self.score += 2
        self.lock()

    def fall(self):
        if not self.alive:
            return
        if not self.hit(self.p, self.px, self.py + 1):
            self.py += 1
        else:
            self.lock()
        self.draw()
        delay = max(120, 700 - self.lines * 25)
        self._job = self.win.after(delay, self.fall)

    def lock(self):
        for r, row in enumerate(self.p):
            for c, v in enumerate(row):
                if v and self.py + r >= 0:
                    self.board[self.py + r][self.px + c] = v
        full = [r for r in range(H) if all(self.board[r])]
        n = len(full)
        if n:
            self.board = [[0] * W for _ in range(n)] + \
                         [row for i, row in enumerate(self.board) if i not in full]
            self.lines += n
            self.score += (0, 100, 300, 500, 800)[n]
            atk = ATTACK[n]
            cancel = min(atk, self.pending)      # suas linhas anulam o lixo recebido
            self.pending -= cancel
            atk -= cancel
            if atk:
                self.app.send({"a": "tet", "k": "lixo", "n": atk})
        if self.pending:
            self.add_garbage(self.pending)
            self.pending = 0
        self.can_hold = True
        self.spawn()
        self.draw()

    def add_garbage(self, n):
        n = min(n, H)
        hole = random.randrange(W)
        self.board = self.board[n:] + [[0 if c == hole else 8 for c in range(W)] for _ in range(n)]

    def lose(self):
        self.alive = False
        self.result = "VOCÊ PERDEU  (R = revanche)"
        self.app.send({"a": "tet", "k": "fim", "score": self.score})
        self.draw()

    def rematch(self):
        seed = random.randrange(1 << 30)
        self.app.send({"a": "tet", "k": "start", "seed": seed})
        self.reset(seed)

    # ---------- rede ----------
    def snapshot(self):
        b = [row[:] for row in self.board]
        if self.alive:
            for r, row in enumerate(self.p):
                for c, v in enumerate(row):
                    if v and 0 <= self.py + r < H:
                        b[self.py + r][self.px + c] = v
        return "".join(str(v) for row in b for v in row)

    def sync(self):
        if self.closed:
            return
        snap = self.snapshot()
        if snap != self.last_sent:
            self.last_sent = snap
            self.app.send({"a": "tet", "k": "estado", "b": snap, "score": self.score})
        self.win.after(200, self.sync)

    def on_msg(self, m):
        k = m.get("k")
        if k == "estado":
            b = str(m.get("b", ""))
            if len(b) == W * H:
                self.opp = b
                self.opp_score = int(m.get("score", 0))
        elif k == "lixo":
            self.pending += max(0, min(int(m.get("n", 0)), 10))
        elif k == "fim":
            if self.alive:
                self.alive = False
                self.result = "VOCÊ GANHOU! 🏆  (R = revanche)"
        self.draw()

    # ---------- desenho ----------
    def draw(self):
        cv = self.cv
        cv.delete("all")
        ox = oy = 5
        cv.create_rectangle(ox - 2, oy - 2, ox + W * C + 2, oy + H * C + 2, outline="#2a3446")
        # fantasma
        gy = self.py
        while self.alive and not self.hit(self.p, self.px, gy + 1):
            gy += 1
        for y in range(H):
            for x in range(W):
                v = self.board[y][x]
                if v:
                    self.cell(ox + x * C, oy + y * C, C, COLORS[v])
        if self.alive:
            for r, row in enumerate(self.p):
                for c, v in enumerate(row):
                    if v:
                        X, Y = ox + (self.px + c) * C, oy + (gy + r) * C
                        cv.create_rectangle(X + 2, Y + 2, X + C - 2, Y + C - 2, outline="#4a5568")
                        if self.py + r >= 0:
                            self.cell(ox + (self.px + c) * C, oy + (self.py + r) * C, C, COLORS[v])
        # lixo pendente
        if self.pending:
            h = min(self.pending, H) * C
            cv.create_rectangle(ox + W * C + 6, oy + H * C - h, ox + W * C + 12, oy + H * C,
                                fill="#ff4d4d", outline="")
        # guardar / próxima
        px = ox + W * C + 22
        for titulo, pid, y0, apagado in (("GUARDADA", self.held, oy, not self.can_hold),
                                          ("PRÓXIMA", self.queue[0] if self.queue else None, oy + 90, False)):
            cv.create_text(px, y0, anchor="nw", fill="#8b97a8", font=("Segoe UI", 8), text=titulo)
            cv.create_rectangle(px, y0 + 14, px + 4 * PC + 8, y0 + 14 + 3 * PC + 8, outline="#2a3446")
            if pid:
                s = SHAPES[pid]
                bx = px + 4 + (4 - len(s[0])) * PC / 2
                by = y0 + 18 + (3 - len(s)) * PC / 2
                for r, row in enumerate(s):
                    for c, v in enumerate(row):
                        if v:
                            self.cell(bx + c * PC, by + r * PC, PC, "#4a5568" if apagado else COLORS[v])
        # adversário
        ax = ox + W * C + 30 + PANEL
        cv.create_text(ax, oy, anchor="nw", fill="#8b97a8", font=("Segoe UI", 8),
                       text=f"adversário  {self.opp_score}")
        ay = oy + 16
        cv.create_rectangle(ax - 1, ay - 1, ax + W * OC + 1, ay + H * OC + 1, outline="#2a3446")
        for i, ch in enumerate(self.opp):
            if ch != "0" and ch.isdigit():
                self.cell(ax + (i % W) * OC, ay + (i // W) * OC, OC, COLORS[int(ch)])
        if self.result:
            cv.create_rectangle(ox, oy + H * C / 2 - 22, ox + W * C, oy + H * C / 2 + 22,
                                fill="#000000", outline="")
            cv.create_text(ox + W * C / 2, oy + H * C / 2, fill="white",
                           font=("Segoe UI", 11, "bold"), text=self.result)
        self.info.configure(text=f"pontos {self.score}   linhas {self.lines}")

    def cell(self, x, y, s, col):
        self.cv.create_rectangle(x + 1, y + 1, x + s - 1, y + s - 1, fill=col, outline="")

    def close(self):
        self.alive = False
        self.closed = True
        try:
            self.app.send({"a": "tet", "k": "fim", "score": self.score})
        except Exception:
            pass
        self.app.tet = None
        self.win.destroy()
