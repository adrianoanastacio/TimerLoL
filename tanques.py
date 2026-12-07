"""Tanques 1v1 (estilo Combat) sincronizado — abre com o comando 'tanques'.
Cada um controla o próprio tanque (sem atraso) e manda a posição;
quem digitou o comando (anfitrião) calcula os tiros e os acertos."""
import math
import random
import time
import tkinter as tk

FW, FH = 680, 440
R = 13                 # raio do tanque
TANK_V = 130.0         # px/s
TURN_V = 3.2           # rad/s
SHOT_V = 330.0
SHOT_LIFE = 2.2
BOUNCES = 2
WIN_AT = 10
BG = "#10141c"
FIELD = "#3b2f1e"
WALL = "#c9a227"
WALLS = [
    (0, 0, FW, 10), (0, FH - 10, FW, FH), (0, 0, 10, FH), (FW - 10, 0, FW, FH),
    (110, 90, 130, 350), (FW - 130, 90, FW - 110, 350),
    (FW / 2 - 60, FH / 2 - 10, FW / 2 + 60, FH / 2 + 10),
    (FW / 2 - 10, 60, FW / 2 + 10, 140), (FW / 2 - 10, FH - 140, FW / 2 + 10, FH - 60),
    (220, 60, 270, 80), (FW - 270, FH - 80, FW - 220, FH - 60),
]
SPAWN = {"h": (55, FH / 2, 0.0), "g": (FW - 55, FH / 2, math.pi)}
COLOR = {"h": "#3ddc62", "g": "#ff9a1f"}


def hits_wall(x, y, r):
    for x1, y1, x2, y2 in WALLS:
        cx, cy = max(x1, min(x, x2)), max(y1, min(y, y2))
        if (x - cx) ** 2 + (y - cy) ** 2 < r * r:
            return (x1, y1, x2, y2)
    return None


class Tanques:
    def __init__(self, app, host):
        self.app = app
        self.host = host
        self.me = "h" if host else "g"
        self.op = "g" if host else "h"
        self.win = tk.Toplevel(app.root)
        self.win.title("Tanques 1v1")
        self.win.configure(bg=BG)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.cv = tk.Canvas(self.win, width=FW, height=FH, bg=FIELD, highlightthickness=0)
        self.cv.pack(padx=8, pady=8)
        cor = "verde" if host else "laranja"
        tk.Label(self.win, bg=BG, fg="#6b7a90", font=("Segoe UI", 8),
                 text=f"você é o tanque {cor} · W/S andar · A/D girar (ou setas) · Espaço atirar · R revanche"
                 ).pack(pady=(0, 6))
        self.keys = set()
        self.win.bind("<KeyPress>", self._key)
        self.win.bind("<KeyRelease>", self._key)
        self.closed = False
        self.reset()
        self.last = time.time()
        self.last_sent = 0
        self.loop()

    def reset(self):
        self.t = {k: list(v) for k, v in SPAWN.items()}     # x, y, ângulo
        self.spin = {"h": 0.0, "g": 0.0}                     # tempo girando após levar tiro
        self.score = {"h": 0, "g": 0}
        self.shots = []          # [x, y, vx, vy, dono, ricochetes, vida]
        self.result = ""
        self.win.focus_force()

    def _key(self, e):
        k = e.keysym.lower()
        if e.type == tk.EventType.KeyPress:
            if k == "space" and "space" not in self.keys:
                self.fire()
            if k == "r":
                self.rematch()
            self.keys.add(k)
        else:
            self.keys.discard(k)

    # ---------- seu tanque ----------
    def move_me(self, dt):
        x, y, a = self.t[self.me]
        if self.spin[self.me] > 0:
            self.spin[self.me] -= dt
            a += 12 * dt
            self.t[self.me][2] = a
            return
        turn = (("d" in self.keys or "right" in self.keys) - ("a" in self.keys or "left" in self.keys))
        go = (("w" in self.keys or "up" in self.keys) - ("s" in self.keys or "down" in self.keys) * 0.6)
        a += turn * TURN_V * dt
        nx, ny = x + math.cos(a) * go * TANK_V * dt, y + math.sin(a) * go * TANK_V * dt
        if not hits_wall(nx, y, R):
            x = nx
        if not hits_wall(x, ny, R):
            y = ny
        self.t[self.me] = [x, y, a]

    def fire(self):
        if self.result or self.spin[self.me] > 0:
            return
        if any(s[4] == self.me for s in self.shots):     # 1 tiro por vez, como no Atari
            return
        x, y, a = self.t[self.me]
        shot = [x + math.cos(a) * (R + 6), y + math.sin(a) * (R + 6), a]
        if self.host:
            self.spawn_shot(*shot, "h")
        else:
            self.app.send({"a": "tank", "k": "tiro", "v": [round(v, 2) for v in shot]})
            # mostra na hora; o anfitrião confirma
            self.spawn_shot(*shot, "g")

    def spawn_shot(self, x, y, a, owner):
        self.shots = [s for s in self.shots if s[4] != owner]
        self.shots.append([x, y, math.cos(a) * SHOT_V, math.sin(a) * SHOT_V, owner, BOUNCES, SHOT_LIFE])

    # ---------- laço ----------
    def loop(self):
        if self.closed:
            return
        now = time.time()
        dt = min(0.05, now - self.last)
        self.last = now
        if not self.result:
            self.move_me(dt)
            self.step_shots(dt)
        if now - self.last_sent > 0.05:
            self.last_sent = now
            x, y, a = self.t[self.me]
            msg = {"a": "tank", "k": "eu", "p": [round(x, 1), round(y, 1), round(a, 3)]}
            if self.host:
                msg.update(k="s", sh=[[round(v, 1) for v in s[:4]] + [s[4]] for s in self.shots],
                           sc=self.score, res=self.result)
            self.app.send(msg)
        self.draw()
        self.win.after(16, self.loop)

    def step_shots(self, dt):
        keep = []
        for s in self.shots:
            s[6] -= dt
            if s[6] <= 0:
                continue
            nx, ny = s[0] + s[2] * dt, s[1] + s[3] * dt
            w = hits_wall(nx, ny, 3)
            if w:
                if s[5] <= 0:
                    continue
                s[5] -= 1
                if hits_wall(nx, s[1], 3):
                    s[2] = -s[2]
                if hits_wall(s[0], ny, 3):
                    s[3] = -s[3]
                nx, ny = s[0], s[1]
            s[0], s[1] = nx, ny
            if self.host:
                alvo = "g" if s[4] == "h" else "h"
                tx, ty, _ = self.t[alvo]
                if self.spin[alvo] <= 0 and (tx - nx) ** 2 + (ty - ny) ** 2 < (R + 3) ** 2:
                    self.hit(alvo, s[4])
                    continue
            keep.append(s)
        self.shots = keep

    def hit(self, alvo, atirador):
        self.score[atirador] += 1
        self.spin[alvo] = 1.0
        self.app.send({"a": "tank", "k": "acerto", "alvo": alvo, "sc": self.score})
        if self.score[atirador] >= WIN_AT:
            self.result = atirador

    # ---------- rede ----------
    def on_msg(self, m):
        k = m.get("k")
        try:
            if k in ("eu", "s"):
                p = [float(v) for v in m["p"]]
                self.t[self.op] = p
            if k == "s" and not self.host:
                self.score = {"h": int(m["sc"]["h"]), "g": int(m["sc"]["g"])}
                self.result = str(m.get("res", ""))[:2]
                self.shots = [[float(s[0]), float(s[1]), float(s[2]), float(s[3]), str(s[4]), BOUNCES, SHOT_LIFE]
                              for s in m.get("sh", [])][:6]
            elif k == "tiro" and self.host:
                x, y, a = (float(v) for v in m["v"])
                self.spawn_shot(x, y, a, "g")
            elif k == "acerto":
                alvo = str(m.get("alvo"))
                if alvo in self.spin:
                    self.spin[alvo] = 1.0
            elif k == "revanche" and self.host:
                self.reset()
            elif k == "fim":
                self.result = "saiu"
        except Exception:
            pass

    def rematch(self):
        if self.host:
            self.reset()
        else:
            self.app.send({"a": "tank", "k": "revanche"})

    # ---------- desenho ----------
    def draw(self):
        cv = self.cv
        cv.delete("all")
        for w in WALLS:
            cv.create_rectangle(*w, fill=WALL, outline="")
        for who in ("h", "g"):
            x, y, a = self.t[who]
            c, s = math.cos(a), math.sin(a)
            pts = []
            for px, py in ((-R, -R + 2), (R - 2, -R + 2), (R - 2, R - 2), (-R, R - 2)):
                pts += [x + px * c - py * s, y + px * s + py * c]
            cor = COLOR[who]
            if self.spin[who] > 0 and int(time.time() * 12) % 2:
                cor = "white"
            cv.create_polygon(pts, fill=cor, outline="#000000")
            cv.create_line(x, y, x + c * (R + 8), y + s * (R + 8), fill=cor, width=5)
        for sh in self.shots:
            cv.create_oval(sh[0] - 3, sh[1] - 3, sh[0] + 3, sh[1] + 3, fill="white", outline="")
        cv.create_text(40, 24, text=str(self.score["h"]), fill=COLOR["h"], font=("Consolas", 22, "bold"))
        cv.create_text(FW - 40, 24, text=str(self.score["g"]), fill=COLOR["g"], font=("Consolas", 22, "bold"))
        if self.result:
            if self.result == "saiu":
                txt = "o outro jogador saiu"
            else:
                txt = ("VOCÊ GANHOU! 🏆" if self.result == self.me else "VOCÊ PERDEU") + "   (R = revanche)"
            cv.create_rectangle(0, FH / 2 - 26, FW, FH / 2 + 26, fill="#000000", outline="")
            cv.create_text(FW / 2, FH / 2, text=txt, fill="white", font=("Segoe UI", 14, "bold"))

    def close(self):
        self.closed = True
        try:
            self.app.send({"a": "tank", "k": "fim"})
        except Exception:
            pass
        self.app.tanques = None
        self.win.destroy()
