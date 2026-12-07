"""Pong 1v1 sincronizado (abre com o comando 'pong' no minichat).
Quem digita 'pong' é o anfitrião: ele calcula a bola e manda o estado pro outro."""
import random
import time
import tkinter as tk

FW, FH = 640, 380
PW, PH = 10, 70
BALL = 10
SPEED = 360.0       # px/s da raquete
BALL_V0 = 300.0
WIN_AT = 7
BG = "#10141c"


class Pong:
    def __init__(self, app, host):
        self.app = app
        self.host = host
        self.win = tk.Toplevel(app.root)
        self.win.title("Pong 1v1")
        self.win.configure(bg=BG)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.cv = tk.Canvas(self.win, width=FW, height=FH, bg="#0b0e14", highlightthickness=0)
        self.cv.pack(padx=8, pady=8)
        lado = "esquerda" if host else "direita"
        tk.Label(self.win, bg=BG, fg="#6b7a90", font=("Segoe UI", 8),
                 text=f"você é a raquete da {lado} · W/S ou ↑/↓ · R revanche").pack(pady=(0, 6))
        self.keys = set()
        for k in ("<KeyPress>", "<KeyRelease>"):
            self.win.bind(k, self._key)
        self.closed = False
        self.reset()
        self.last = time.time()
        self.last_sent = 0
        self.loop()

    # ---------- estado ----------
    def reset(self):
        self.ly = self.ry = FH / 2 - PH / 2
        self.sl = self.sr = 0
        self.result = ""
        self.serve(random.choice((-1, 1)), delay=1.5)
        self.win.focus_force()

    def serve(self, direction, delay=1.0):
        self.bx, self.by = FW / 2 - BALL / 2, FH / 2 - BALL / 2
        self.vx = self.vy = 0.0
        self.serve_at = time.time() + delay
        self.serve_dir = direction

    def _key(self, e):
        k = e.keysym.lower()
        if e.type == tk.EventType.KeyPress:
            self.keys.add(k)
            if k == "r":
                self.rematch()
        else:
            self.keys.discard(k)

    # ---------- laço ----------
    def loop(self):
        if self.closed:
            return
        now = time.time()
        dt = min(0.05, now - self.last)
        self.last = now

        # sua raquete (local, sem atraso)
        d = (("s" in self.keys or "down" in self.keys) - ("w" in self.keys or "up" in self.keys))
        if self.host:
            self.ly = max(0, min(FH - PH, self.ly + d * SPEED * dt))
        else:
            self.ry = max(0, min(FH - PH, self.ry + d * SPEED * dt))

        if not self.result:
            if self.host:
                self.physics(dt, now)
            else:
                # convidado: prevê a bola entre um pacote e outro
                self.bx += self.vx * dt
                self.by += self.vy * dt
                if self.by < 0 or self.by > FH - BALL:
                    self.vy = -self.vy
                    self.by = max(0, min(FH - BALL, self.by))

        if now - self.last_sent > 0.05:
            self.last_sent = now
            if self.host:
                self.app.send({"a": "pong", "k": "s", "b": [round(self.bx, 1), round(self.by, 1),
                               round(self.vx, 1), round(self.vy, 1)], "l": round(self.ly, 1),
                               "sc": [self.sl, self.sr], "res": self.result})
            else:
                self.app.send({"a": "pong", "k": "p", "y": round(self.ry, 1)})
        self.draw()
        self.win.after(16, self.loop)

    def physics(self, dt, now):
        if self.result:
            return
        if self.vx == 0 and now >= self.serve_at:
            ang = random.uniform(-0.6, 0.6)
            self.vx = self.serve_dir * BALL_V0
            self.vy = BALL_V0 * ang
        self.bx += self.vx * dt
        self.by += self.vy * dt
        if self.by <= 0 or self.by >= FH - BALL:
            self.vy = -self.vy
            self.by = max(0, min(FH - BALL, self.by))
        # raquete esquerda
        if self.vx < 0 and 20 <= self.bx <= 20 + PW and self.ly - BALL <= self.by <= self.ly + PH:
            self.bounce(self.ly, 1, 20 + PW)
        # raquete direita
        rx = FW - 20 - PW
        if self.vx > 0 and rx - BALL <= self.bx <= rx and self.ry - BALL <= self.by <= self.ry + PH:
            self.bounce(self.ry, -1, rx - BALL)
        if self.bx < -BALL:
            self.sr += 1
            self.point(-1)
        elif self.bx > FW:
            self.sl += 1
            self.point(1)

    def bounce(self, py, direction, x):
        rel = ((self.by + BALL / 2) - (py + PH / 2)) / (PH / 2)   # -1 a 1
        speed = min(900, (self.vx ** 2 + self.vy ** 2) ** 0.5 * 1.06)
        self.vx = direction * speed * (1 - 0.35 * abs(rel))
        self.vy = speed * 0.8 * rel
        self.bx = x

    def point(self, direction):
        if self.sl >= WIN_AT or self.sr >= WIN_AT:
            self.result = "esquerda" if self.sl > self.sr else "direita"
            self.vx = self.vy = 0
        else:
            self.serve(direction)

    # ---------- rede ----------
    def on_msg(self, m):
        k = m.get("k")
        if k == "p" and self.host:
            self.ry = float(m.get("y", self.ry))
        elif k == "s" and not self.host:
            try:
                self.bx, self.by, self.vx, self.vy = (float(v) for v in m["b"])
                self.ly = float(m["l"])
                self.sl, self.sr = (int(v) for v in m["sc"])
                self.result = str(m.get("res", ""))[:10]
            except Exception:
                pass
        elif k == "revanche" and self.host:
            self.reset()
        elif k == "fim":
            self.result = "saiu"

    def rematch(self):
        if self.host:
            self.reset()
        else:
            self.app.send({"a": "pong", "k": "revanche"})

    # ---------- desenho ----------
    def draw(self):
        cv = self.cv
        cv.delete("all")
        for y in range(0, FH, 20):
            cv.create_rectangle(FW / 2 - 1, y, FW / 2 + 1, y + 10, fill="#2a3446", outline="")
        cv.create_text(FW / 2 - 50, 30, text=str(self.sl), fill="white", font=("Consolas", 28, "bold"))
        cv.create_text(FW / 2 + 50, 30, text=str(self.sr), fill="white", font=("Consolas", 28, "bold"))
        me_l = "#00d8ff" if self.host else "white"
        me_r = "white" if self.host else "#00d8ff"
        cv.create_rectangle(20, self.ly, 20 + PW, self.ly + PH, fill=me_l, outline="")
        cv.create_rectangle(FW - 20 - PW, self.ry, FW - 20, self.ry + PH, fill=me_r, outline="")
        cv.create_rectangle(self.bx, self.by, self.bx + BALL, self.by + BALL, fill="#ffd500", outline="")
        if self.result:
            if self.result == "saiu":
                txt = "o outro jogador saiu"
            else:
                ganhei = (self.result == "esquerda") == self.host
                txt = ("VOCÊ GANHOU! 🏆" if ganhei else "VOCÊ PERDEU") + "   (R = revanche)"
            cv.create_rectangle(0, FH / 2 - 26, FW, FH / 2 + 26, fill="#000000", outline="")
            cv.create_text(FW / 2, FH / 2, text=txt, fill="white", font=("Segoe UI", 14, "bold"))

    def close(self):
        self.closed = True
        try:
            self.app.send({"a": "pong", "k": "fim"})
        except Exception:
            pass
        self.app.pong = None
        self.win.destroy()
