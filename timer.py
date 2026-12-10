"""
Timer LoL - overlay sincronizado entre dois PCs.
Clique esquerdo no ícone = inicia/reinicia | clique direito = cancela
Roda do mouse no ícone = muda a haste (0/10/18/20/28/38)
Minichat: "adc cdbota", "mid cdbase", "top 420", "jg" (inicia), "sup x" (cancela)
Atalhos globais: Ctrl+Shift+Enter = foca o chat | Ctrl+Shift+1..5 = inicia o timer daquela linha
Arraste pela barrinha do topo para mover. Ctrl+Shift+Q = fechar.
"""
import json, os, queue, sys, time, uuid, threading, re, urllib.request, urllib.parse, urllib.error
import tkinter as tk
import tkinter.font as tkfont

try:
    import winsound
except ImportError:
    winsound = None

import paho.mqtt.client as mqtt

try:
    import keyboard  # atalhos globais (funcionam com o jogo em foco)
except ImportError:
    keyboard = None

BASE = os.path.dirname(os.path.abspath(sys.argv[0]))
sys.path.insert(0, BASE)
CFG_PATH = os.path.join(BASE, "config.json")
HASTES = [0, 10, 18, 20, 28, 38]
BG = "#10141c"
ICON = 44


LOCAL_PATH = os.path.join(BASE, "local.json")   # preferências deste PC (não vão pro GitHub)
LOCAL_KEYS = ("apelido", "escala", "posicao")


def load_cfg():
    with open(CFG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)
    try:
        with open(LOCAL_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    with open(LOCAL_PATH, "w", encoding="utf-8") as f:
        json.dump({k: cfg[k] for k in LOCAL_KEYS if k in cfg}, f, indent=2, ensure_ascii=False)


def cooldown(base, haste):
    return base * 100 / (100 + haste)


def beep():
    if winsound:
        threading.Thread(
            target=lambda: (winsound.Beep(880, 120), winsound.Beep(1320, 180)),
            daemon=True).start()


def beep_msg():
    if winsound:
        threading.Thread(target=lambda: winsound.Beep(660, 60), daemon=True).start()


class App:
    def __init__(self):
        self.cfg = load_cfg()
        self.me = uuid.uuid4().hex
        try:
            self.nick = self.cfg.get("apelido") or os.getlogin()
        except Exception:
            self.nick = "eu"
        self.inbox = queue.Queue()
        self.tet = None
        self.pong = None
        self.tanques = None
        self.sala = self._get_sala()
        self.topic = "timerlol/" + self.sala
        n = len(self.cfg["linhas"])
        self.end = [None] * n
        self.haste = [0] * n

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", self.cfg.get("opacidade", 0.85))
        self.root.configure(bg=BG)
        self.scale = float(self.cfg.get("escala", 1.0))
        self.F = {k: tkfont.Font(self.root, family=f, size=s, weight=w) for k, (f, s, w) in self.FONTS.items()}
        self._apply_font_sizes()
        self.icon_path = [None] * n
        x, y = self.cfg.get("posicao", [20, 200])
        self.root.geometry(f"+{x}+{y}")

        bar = tk.Label(self.root, text="⠿ ⠿ ⠿", bg="#1d2533", fg="#6b7a90",
                       font=self.F["bar"], cursor="fleur")
        bar.pack(fill="x")
        fechar = tk.Label(bar, text="✕", bg="#1d2533", fg="#ff7b72",
                          font=self.F["x"], cursor="hand2")
        fechar.place(relx=1.0, x=-4, rely=0.5, anchor="e")
        fechar.bind("<Button-1>", lambda e: self.quit())
        bar.bind("<ButtonPress-1>", self._drag_start)
        bar.bind("<B1-Motion>", self._drag)
        bar.bind("<ButtonRelease-1>", self._drag_end)

        # ---- relógio da partida ----
        self.match_start = None
        self.clock = tk.Label(self.root, text="⏱ partida  --:--", bg="#1d2533", fg="#c9d1d9",
                              font=self.F["clock"], cursor="hand2", anchor="w", padx=6)
        self.clock.pack(fill="x", padx=4, pady=(2, 2))
        self.clock.bind("<Button-1>", lambda e: self.set_match(0) if self.match_start is None else None)
        self.clock.bind("<Button-3>", lambda e: self.set_match(None))
        self.clock.bind("<MouseWheel>", lambda e: self.shift_match(1 if e.delta > 0 else -1))

        self.imgs, self.time_lbl, self.haste_lbl, self.icon_lbl = [], [], [], []
        self.ret_lbl = []
        self.champs = None  # nome normalizado -> id do Data Dragon
        self.dd_ver = None
        for i, linha in enumerate(self.cfg["linhas"]):
            row = tk.Frame(self.root, bg=BG)
            row.pack(anchor="w", padx=4, pady=2)
            img = self._load_icon(linha.get("icone"))
            self.imgs.append(img)
            ic = tk.Label(row, bg=BG, cursor="hand2",
                          image=img if img else "",
                          text="" if img else linha.get("nome", str(i + 1)),
                          width=self.icon_px if img else 4, height=self.icon_px if img else 2,
                          fg="white", font=self.F["lane"],
                          relief="flat")
            if not img:
                ic.configure(bg="#2a3446")
            ic.pack(side="left")
            self.icon_lbl.append(ic)
            ic.bind("<Button-1>", lambda e, i=i: self.start(i))
            ic.bind("<Button-3>", lambda e, i=i: self.cancel(i))
            ic.bind("<MouseWheel>", lambda e, i=i: self.cycle_haste(i, 1 if e.delta > 0 else -1))
            col = tk.Frame(row, bg=BG)
            col.pack(side="left", padx=6)
            line = tk.Frame(col, bg=BG)
            line.pack(anchor="w")
            t = tk.Label(line, text="pronto", bg=BG, fg="#7ee787",
                         font=self.F["time"], width=6, anchor="w")
            t.pack(side="left")
            rl = tk.Label(line, text="", bg="#1d2533", fg="#ffd500", font=self.F["ret"],
                          cursor="hand2", padx=4)
            rl.bind("<Button-1>", lambda e, i=i: self.copy_lane(i))
            self.ret_lbl.append(rl)
            h = tk.Label(col, text="", bg=BG, fg="#8b97a8", font=self.F["small"], anchor="w")
            h.pack(anchor="w")
            self.time_lbl.append(t)
            self.haste_lbl.append(h)
            self._update_haste_lbl(i)

        # ---- minichat ----
        self.log = tk.Label(self.root, text="", bg=BG, fg="#c9d1d9", justify="left",
                            anchor="w", font=self.F["log"], wraplength=int(190 * self.scale))
        self.log.pack(fill="x", padx=4)
        self.lines = []
        self.entry = tk.Entry(self.root, bg="#1d2533", fg="white", insertbackground="white",
                              relief="flat", font=self.F["entry"], width=18)
        self.entry.pack(fill="x", padx=4, pady=(2, 0))
        self.entry.bind("<Return>", self._on_enter)
        self.entry.bind("<Escape>", lambda e: self.entry.delete(0, "end"))

        self.status = tk.Label(self.root, text="conectando…", bg=BG, fg="#6b7a90",
                               font=self.F["status"])
        self.status.pack(fill="x")
        grip = tk.Label(self.status, text="◢", bg=BG, fg="#6b7a90", cursor="size_nw_se",
                        font=self.F["bar"])
        grip.place(relx=1.0, rely=1.0, anchor="se")
        grip.bind("<ButtonPress-1>", lambda e: setattr(self, "_g", (e.x_root, self.scale)))
        grip.bind("<B1-Motion>", self._grip_drag)
        grip.bind("<ButtonRelease-1>", lambda e: save_cfg(self.cfg))

        self._setup_mqtt()
        self._setup_hotkeys()
        self.root.after(100, self.tick)

    # ---------- sala (fica só neste PC, fora do GitHub) ----------
    def _get_sala(self):
        p = os.path.join(BASE, "sala.txt")
        if os.path.exists(p):
            v = open(p, encoding="utf-8").read().strip()
            if v:
                return v
        from tkinter import simpledialog
        r = tk.Tk(); r.withdraw()
        v = simpledialog.askstring("Timer LoL", "Código da sala (o mesmo nos dois PCs):", parent=r)
        r.destroy()
        if not v:
            sys.exit(0)
        v = v.strip()
        open(p, "w", encoding="utf-8").write(v)
        return v

    # ---------- ícones ----------
    def _load_icon(self, name):
        if not name:
            return None
        path = os.path.join(BASE, "icons", name)
        if not os.path.exists(path):
            return None
        try:
            from PIL import Image, ImageTk
            im = Image.open(path).convert("RGBA").resize((self.icon_px, self.icon_px), Image.LANCZOS)
            return ImageTk.PhotoImage(im)
        except ImportError:
            img = tk.PhotoImage(file=path)
            f = max(1, img.width() // self.icon_px)
            return img.subsample(f, f)

    # ---------- tamanho ----------
    FONTS = {"bar": ("Segoe UI", 8, "normal"), "x": ("Segoe UI", 9, "bold"),
             "lane": ("Segoe UI", 11, "bold"), "time": ("Consolas", 16, "bold"),
             "small": ("Segoe UI", 8, "normal"), "log": ("Consolas", 8, "normal"),
             "entry": ("Consolas", 10, "normal"), "status": ("Segoe UI", 7, "normal"),
             "clock": ("Consolas", 11, "bold"), "ret": ("Consolas", 10, "bold")}

    def _apply_font_sizes(self):
        for k, (f, s, w) in self.FONTS.items():
            self.F[k].configure(size=max(6, round(s * self.scale)))
        self.icon_px = max(20, round(ICON * self.scale))

    def set_scale(self, s):
        self.scale = max(0.6, min(2.5, s))
        self.cfg["escala"] = round(self.scale, 2)
        self._apply_font_sizes()
        self.log.configure(wraplength=int(190 * self.scale))
        for i, p in enumerate(self.icon_path):
            if p:
                self._apply_icon_quiet(i, p)

    def _apply_icon_quiet(self, i, path):
        try:
            from PIL import Image, ImageTk
            im = Image.open(path).convert("RGBA").resize((self.icon_px, self.icon_px), Image.LANCZOS)
            img = ImageTk.PhotoImage(im)
        except ImportError:
            img = tk.PhotoImage(file=path)
        self.set_icon(i, img)

    def _grip_drag(self, e):
        x0, s0 = self._g
        ns = round(s0 + (e.x_root - x0) / 200, 2)
        if abs(ns - self.scale) >= 0.05:
            self.set_scale(ns)

    # ---------- arrastar ----------
    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def _drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _drag_end(self, e):
        self.cfg["posicao"] = [self.root.winfo_x(), self.root.winfo_y()]
        save_cfg(self.cfg)

    # ---------- lógica ----------
    def _dur(self, i):
        return cooldown(self.cfg["linhas"][i]["cooldown"], self.haste[i])

    def _update_haste_lbl(self, i):
        base = self.cfg["linhas"][i]["cooldown"]
        txt = f"{base}s"
        if self.haste[i]:
            nome = {10: "bota", 18: "runa", 28: "runa+bota"}.get(self.haste[i], f"haste {self.haste[i]}")
            txt += f"  ·  {nome} → {self._dur(i):.0f}s"
        self.haste_lbl[i].configure(text=txt)

    def start(self, i, remaining=None, haste=None, broadcast=True):
        if haste is not None:
            self.haste[i] = haste
            self._update_haste_lbl(i)
        if remaining is None:
            remaining = self._dur(i)
        self.end[i] = time.time() + remaining
        if broadcast:
            self.send({"a": "start", "s": i, "r": remaining, "h": self.haste[i]})
            self.copy_lane(i, quiet=True)

    def cancel(self, i, broadcast=True):
        self.end[i] = None
        if broadcast:
            self.send({"a": "cancel", "s": i})

    def cycle_haste(self, i, step, broadcast=True):
        k = HASTES.index(self.haste[i]) if self.haste[i] in HASTES else 0
        self.haste[i] = HASTES[(k + step) % len(HASTES)]
        self._update_haste_lbl(i)
        if broadcast:
            self.send({"a": "haste", "s": i, "h": self.haste[i]})

    def tick(self):
        while not self.inbox.empty():
            self.handle(self.inbox.get())
        now = time.time()
        if self.match_start is None:
            self.clock.configure(text="⏱ partida  --:--  (clique p/ iniciar)", fg="#8b97a8")
        else:
            self.clock.configure(text=f"⏱ partida  {self.fmt(now - self.match_start)}", fg="#c9d1d9")
        for i, end in enumerate(self.end):
            lbl = self.time_lbl[i]
            rl = self.ret_lbl[i]
            txt = self.ret_text(i)
            if txt:
                if rl.cget("text") != txt and not getattr(rl, "_flash", False):
                    rl.configure(text=txt)
                if not rl.winfo_ismapped():
                    rl.pack(side="left", padx=(2, 0))
            elif rl.winfo_ismapped():
                rl.pack_forget()
            if end is None:
                lbl.configure(text="pronto", fg="#7ee787")
                continue
            rem = end - now
            if rem <= 0:
                self.end[i] = None
                beep()
                lbl.configure(text="pronto", fg="#7ee787")
                continue
            m, s = divmod(int(rem + 0.999), 60)
            lbl.configure(text=f"{m}:{s:02d}", fg="#ff7b72" if rem <= 10 else "white")
        self.root.after(100, self.tick)

    # ---------- relógio da partida ----------
    @staticmethod
    def fmt(sec):
        sec = max(0, int(sec))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def set_match(self, elapsed, broadcast=True):
        self.match_start = None if elapsed is None else time.time() - elapsed
        if broadcast:
            self.send({"a": "match", "e": elapsed})

    def shift_match(self, d):
        if self.match_start is not None:
            self.set_match(time.time() - self.match_start + d)

    def ret_text(self, i):
        """Ex.: 'ADC flash 14:32' — minuto da partida em que o feitiço volta."""
        if self.match_start is None or self.end[i] is None:
            return ""
        linha = self.cfg["linhas"][i]
        nome = linha.get("nome", str(i + 1))
        feit = " flash" if linha.get("cooldown") == 300 else ""
        return f"{nome}{feit} {self.fmt(self.end[i] - self.match_start)}"

    def copy_lane(self, i, quiet=False):
        txt = self.ret_text(i)
        if not txt:
            if not quiet:
                self.add_log("inicie o relógio da partida (clique no ⏱)")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)
        self.root.update()
        rl = self.ret_lbl[i]
        rl._flash = True
        rl.configure(text="copiado! ✓", fg="#7ee787")

        def back():
            rl._flash = False
            rl.configure(text=self.ret_text(i), fg="#ffd500")
        self.root.after(900, back)

    @staticmethod
    def parse_clock(s):
        if re.fullmatch(r"\d{1,3}:\d{1,2}", s):
            m, sec = s.split(":")
            return int(m) * 60 + int(sec)
        if s.isdigit():
            return int(s)
        return None

    # ---------- minichat ----------
    MODOS = {"cdbase": 0, "cdbota": 10, "cdruna": 18, "cdrunabota": 28}

    def add_log(self, txt):
        self.lines = (self.lines + [txt])[-7:]
        self.log.configure(text="\n".join(self.lines))

    def _on_enter(self, e=None):
        txt = self.entry.get().strip()
        self.entry.delete(0, "end")
        if txt:
            self.run_cmd(txt, broadcast=True)

    def run_cmd(self, txt, broadcast):
        nomes = [l.get("nome", str(i + 1)).lower() for i, l in enumerate(self.cfg["linhas"])]
        tok = txt.lower().split()
        if tok and tok[0] == "nick" and len(tok) > 1:
            self.nick = txt.split(None, 1)[1][:12]
            self.cfg["apelido"] = self.nick
            save_cfg(self.cfg)
            self.add_log(f"apelido: {self.nick}")
            return
        if tok and tok[0] in ("partida", "p"):
            arg = tok[1] if len(tok) > 1 else ""
            if arg == "":
                self.set_match(0)
                self.add_log("partida iniciada 00:00")
            elif arg in ("x", "parar"):
                self.set_match(None)
                self.add_log("relógio parado")
            elif re.fullmatch(r"[+-]\d+", arg) and self.match_start is not None:
                self.shift_match(int(arg))
                self.add_log(f"partida ajustada {arg}s")
            elif self.parse_clock(arg) is not None:
                self.set_match(self.parse_clock(arg))
                self.add_log(f"partida em {self.fmt(self.parse_clock(arg))}")
            else:
                self.add_log("use: partida | partida 12:34 | partida +5 | partida x")
            return
        if tok and tok[0] == "tamanho" and len(tok) > 1 and tok[1].rstrip("%").isdigit():
            self.set_scale(int(tok[1].rstrip("%")) / 100)
            save_cfg(self.cfg)
            self.add_log(f"tamanho {int(self.scale * 100)}%")
            return
        if tok and tok[0] == "elo" and len(tok) > 1:
            self.lookup_elo(txt.split(None, 1)[1])
            return
        if tok and tok[0] in ("tanques", "tanque", "combat"):
            self.open_tanques(host=True)
            self.send({"a": "tank", "k": "start"})
            self.add_log("> tanques 1v1!")
            return
        if tok and tok[0] == "pong":
            self.open_pong(host=True)
            self.send({"a": "pong", "k": "start"})
            self.add_log("> pong 1v1!")
            return
        if tok and tok[0] == "tetris":
            seed = __import__("random").randrange(1 << 30)
            self.open_tetris(seed)
            self.send({"a": "tet", "k": "start", "seed": seed})
            self.add_log("> tetris 1v1!")
            return
        if tok and tok[0] in ("ajuda", "help", "?"):
            self.add_log("lane [cdbase|cdbota|cdruna|cdrunabota|300|-10|+5|x|campeão|limpar]")
            return
        alvos = []
        if tok and tok[0] in ("todos", "all"):
            alvos = list(range(len(nomes)))
        elif tok and tok[0] in nomes:
            alvos = [nomes.index(tok[0])]
        if not alvos:
            if broadcast:
                self.add_log(f"{self.nick}: {txt}")
                self.send({"a": "chat", "n": self.nick, "txt": txt})
            return
        arg = tok[1] if len(tok) > 1 else ""
        for i in alvos:
            if arg == "":
                self.start(i, broadcast=False)
            elif arg in self.MODOS:
                self.haste[i] = self.MODOS[arg]
                self._update_haste_lbl(i)
            elif re.fullmatch(r"[+-]\d+", arg):
                d = int(arg)
                if self.end[i] is None:          # não estava rodando: inicia já descontando
                    self.end[i] = time.time() + self._dur(i)
                self.end[i] += d
                if broadcast and len(alvos) == 1:
                    self.root.after(10, self.copy_lane, i, True)
            elif arg.isdigit():
                self.cfg["linhas"][i]["cooldown"] = int(arg)
                self._update_haste_lbl(i)
            elif arg in ("limpar", "texto"):
                self.icon_path[i] = None
                self.set_icon(i, None)
            elif arg in ("x", "stop", "parar"):
                self.cancel(i, broadcast=False)
            else:
                self.load_champ(i, "".join(tok[1:]))
        self.add_log(("> " if broadcast else "< ") + txt)
        if broadcast:
            msg = {"a": "cmd", "txt": txt}
            if arg == "":
                msg["r"] = {str(i): self.end[i] - time.time() for i in alvos}
            self.send(msg)

    # ---------- ícones de campeão (Data Dragon oficial da Riot) ----------
    DD = "https://ddragon.leagueoflegends.com"

    @staticmethod
    def _norm(t):
        return re.sub(r"[^a-z0-9]", "", t.lower())

    def _fetch_champs(self):
        if self.champs is None:
            with urllib.request.urlopen(self.DD + "/api/versions.json", timeout=10) as r:
                self.dd_ver = json.load(r)[0]
            url = f"{self.DD}/cdn/{self.dd_ver}/data/pt_BR/champion.json"
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.load(r)["data"]
            m = {}
            for cid, c in data.items():
                m[self._norm(cid)] = cid
                m[self._norm(c["name"])] = cid
            self.champs = m
        return self.champs

    def _find_champ(self, q):
        m = self._fetch_champs()
        q = self._norm(q)
        if q in m:
            return m[q]
        hits = {cid for k, cid in m.items() if k.startswith(q)}
        if len(hits) == 1:
            return hits.pop()
        hits = hits or {cid for k, cid in m.items() if q in k}
        return hits.pop() if len(hits) == 1 else None

    def load_champ(self, i, q):
        def work():
            try:
                cid = self._find_champ(q)
                if not cid:
                    self.root.after(0, self.add_log, f"? campeão '{q}'")
                    return
                cache = os.path.join(BASE, "icons", "cache")
                os.makedirs(cache, exist_ok=True)
                p = os.path.join(cache, cid + ".png")
                if not os.path.exists(p):
                    url = f"{self.DD}/cdn/{self.dd_ver}/img/champion/{cid}.png"
                    urllib.request.urlretrieve(url, p)
                self.root.after(0, self._apply_icon, i, p, cid)
            except Exception as ex:
                self.root.after(0, self.add_log, f"erro ícone: {ex.__class__.__name__}")
        threading.Thread(target=work, daemon=True).start()

    def _apply_icon(self, i, path, cid):
        try:
            from PIL import Image, ImageTk
            im = Image.open(path).convert("RGBA").resize((self.icon_px, self.icon_px), Image.LANCZOS)
            img = ImageTk.PhotoImage(im)
        except ImportError:
            img = tk.PhotoImage(file=path)
            f = max(1, img.width() // self.icon_px)
            img = img.subsample(f, f)
        self.icon_path[i] = path
        self.set_icon(i, img)
        self.add_log(f"{self.cfg['linhas'][i].get('nome')} = {cid}")

    def set_icon(self, i, img):
        self.imgs[i] = img
        lbl = self.icon_lbl[i]
        if img:
            lbl.configure(image=img, text="", width=self.icon_px, height=self.icon_px, bg=BG)
        else:
            lbl.configure(image="", text=self.cfg["linhas"][i].get("nome", str(i + 1)),
                          width=4, height=2, bg="#2a3446")

    # ---------- rede ----------
    def _setup_mqtt(self):
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:
            self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = lambda *a: self.inbox.put({"_status": "desconectado… tentando de novo"})
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 10)
        self.client.connect_async(self.cfg.get("broker", "broker.hivemq.com"), 1883, 30)
        self.client.loop_start()

    def _on_connect(self, client, *a):
        client.subscribe(self.topic)
        self.inbox.put({"_status": f"sala: {self.sala} ✓"})

    def _on_message(self, client, userdata, msg):
        try:
            self.inbox.put(json.loads(msg.payload.decode()))
        except Exception:
            pass

    def send(self, data):
        data["id"] = self.me
        data["t"] = time.time()
        try:
            self.client.publish(self.topic, json.dumps(data))
        except Exception:
            pass

    def handle(self, m):
        if "_elo" in m:
            self.add_log(m["_elo"])
            self.send({"a": "chat", "n": self.nick, "txt": m["_elo"]})
            return
        if "_status" in m:
            self.status.configure(text=m["_status"])
            return
        if m.get("id") == self.me:
            return
        if m.get("a") == "match":
            e = m.get("e")
            self.set_match(None if e is None else float(e), broadcast=False)
            return
        if m.get("a") == "tank":
            if m.get("k") == "start":
                self.open_tanques(host=False)
                self.add_log("< tanques 1v1!")
            elif self.tanques:
                self.tanques.on_msg(m)
            return
        if m.get("a") == "pong":
            if m.get("k") == "start":
                self.open_pong(host=False)
                self.add_log("< pong 1v1!")
            elif self.pong:
                self.pong.on_msg(m)
            return
        if m.get("a") == "tet":
            if m.get("k") == "start":
                self.open_tetris(int(m.get("seed", 0)))
                self.add_log("< tetris 1v1!")
            elif self.tet:
                self.tet.on_msg(m)
            return
        if m.get("a") == "chat":
            self.add_log(f"{str(m.get('n', '?'))[:12]}: {str(m.get('txt', ''))[:160]}")
            beep_msg()
            return
        if m.get("a") == "cmd":
            txt = str(m.get("txt", ""))[:60]
            self.run_cmd(txt, broadcast=False)
            for k, r in (m.get("r") or {}).items():
                if k.isdigit() and int(k) < len(self.end):
                    self.end[int(k)] = time.time() + float(r)
            return
        i = m.get("s")
        if not isinstance(i, int) or not (0 <= i < len(self.end)):
            return
        if m["a"] == "start":
            self.start(i, remaining=float(m["r"]), haste=m.get("h", 0), broadcast=False)
        elif m["a"] == "cancel":
            self.cancel(i, broadcast=False)
        elif m["a"] == "haste":
            self.haste[i] = m.get("h", 0)
            self._update_haste_lbl(i)

    # ---------- atalhos ----------
    def _setup_hotkeys(self):
        if not keyboard:
            return
        for i in range(len(self.end)):
            keyboard.add_hotkey(f"ctrl+shift+{i + 1}", lambda i=i: self.root.after(0, self.start, i))
        keyboard.add_hotkey("ctrl+shift+0", lambda: self.root.after(0, self.set_match, 0))
        for i in range(len(self.end)):
            keyboard.add_hotkey(f"ctrl+alt+{i + 1}", lambda i=i: self.root.after(0, self.copy_lane, i))
        keyboard.add_hotkey("ctrl+shift+enter", lambda: self.root.after(0, self._focus_chat))
        keyboard.add_hotkey("ctrl+shift+q", lambda: self.root.after(0, self.quit))

    # ---------- elo (API oficial da Riot) ----------
    TIERS = {"IRON": "Ferro", "BRONZE": "Bronze", "SILVER": "Prata", "GOLD": "Ouro",
             "PLATINUM": "Platina", "EMERALD": "Esmeralda", "DIAMOND": "Diamante",
             "MASTER": "Mestre", "GRANDMASTER": "Grão-Mestre", "CHALLENGER": "Desafiante"}
    FILAS = {"RANKED_SOLO_5x5": "Solo/Duo", "RANKED_FLEX_SR": "Flex"}

    def lookup_elo(self, riot_id):
        p = os.path.join(BASE, "apikey.txt")
        key = re.sub(r"[^A-Za-z0-9-]", "", open(p, encoding="utf-8-sig", errors="ignore").read()) if os.path.exists(p) else ""
        if not key:
            self.add_log("falta a chave: crie apikey.txt (veja o README)")
            return
        if "#" not in riot_id:
            self.add_log("use: elo Nome#TAG")
            return
        nome, tag = [x.strip() for x in riot_id.rsplit("#", 1)]
        self.add_log(f"buscando {nome}#{tag}…")

        def get(url):
            req = urllib.request.Request(url, headers={"X-Riot-Token": key, "User-Agent": "Mozilla/5.0 TimerLoL", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)

        def work():
            q = urllib.parse.quote
            etapa = "conta"
            try:
                acc = get(f"https://americas.api.riotgames.com/riot/account/v1/accounts/"
                          f"by-riot-id/{q(nome)}/{q(tag)}")
                etapa = "elo"
                ent = get(f"https://br1.api.riotgames.com/lol/league/v4/entries/by-puuid/{acc['puuid']}")
                partes = []
                for e in sorted(ent, key=lambda e: e["queueType"] != "RANKED_SOLO_5x5"):
                    fila = self.FILAS.get(e["queueType"])
                    if not fila:
                        continue
                    tier = self.TIERS.get(e["tier"], e["tier"])
                    div = "" if e["tier"] in ("MASTER", "GRANDMASTER", "CHALLENGER") else " " + e["rank"]
                    wr = round(100 * e["wins"] / max(1, e["wins"] + e["losses"]))
                    partes.append(f"{fila}: {tier}{div} {e['leaguePoints']} PdL ({wr}% WR)")
                res = f"{acc['gameName']}#{acc['tagLine']} — " + (" | ".join(partes) or "sem ranqueada")
            except urllib.error.HTTPError as ex:
                res = {404: f"{nome}#{tag} não encontrado", 401: "chave inválida",
                       403: "chave vencida/inválida", 429: "muitas buscas, espere um pouco"}.get(
                    ex.code, f"erro {ex.code}") + f" [{etapa}, chave {key[:10]}…{key[-4:]}]"
            except Exception as ex:
                res = f"erro: {ex.__class__.__name__}"
            self.inbox.put({"_elo": res})
        threading.Thread(target=work, daemon=True).start()

    def open_tanques(self, host):
        from tanques import Tanques
        if self.tanques:
            self.tanques.closed = True
            self.tanques.win.destroy()
        self.tanques = Tanques(self, host)

    def open_pong(self, host):
        from pong import Pong
        if self.pong:
            self.pong.closed = True
            self.pong.win.destroy()
        self.pong = Pong(self, host)

    def open_tetris(self, seed):
        from tetris import Tetris
        if self.tet:
            self.tet.reset(seed)
        else:
            self.tet = Tetris(self, seed)

    def _focus_chat(self):
        self.root.focus_force()
        self.entry.focus_set()

    def quit(self):
        try:
            self.client.loop_stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
