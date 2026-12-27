# -*- coding: utf-8 -*-
"""
CaretImage 1  -  by caretsoft
사진 여러 장을 한 번에 줄이고 · 바꾸고 · 워터마크 넣고 · 이름 바꾸는 윈도우 프로그램

  - 끌어다 놓기 · 폴더째 추가 · 파일 오른쪽 클릭 [보내기]
  - 크기: 긴 변 / 가로 / 세로 / 비율 / 정사각(흰 여백·가운데 자르기)
  - 형식: JPG · PNG · WebP (원본 유지 가능), 품질, 목표 용량(KB)
  - 워터마크: 글자 · 로고, 9곳 위치 또는 반복
  - 이름 바꾸기: {이름} {번호} {날짜} {가로} {세로}
  - 용도별 추천값: 상세페이지 · 대표 이미지 · 블로그 · 메일 첨부 · 카톡 · 웹
  - 원본은 절대 덮어쓰지 않음, 파일은 PC 밖으로 전송하지 않음
"""
import json
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

import caretcore as cc
import caretui as ui
import imgengine as E
from caretui import C, FONT, FlatButton

APP = "CaretImage"
APP_KO = "칼렛이미지"
VERSION = "1.2.2"
ICON = "banners/caretimage_icon.png"
HELP_URL = "https://caretsoft.co.kr/image"
SPEC = ui.AppSpec(APP, VERSION, "사진 한 번에 줄이기·바꾸기", ICON, sendto=True,
                  tips=["사진이나 폴더를 창에 끌어다 놓으면 바로 목록에 들어가요.",
                        "원본은 그대로 두고, 결과는 원본 옆 'CaretImage' 폴더에 저장돼요."],
                  privacy="사진은 PC 밖으로 전송되지 않아요.")


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
def settings_path():
    p = os.path.join(cc.data_dir(), APP)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "settings.json")


def load_settings():
    s = {"opts": E.merge(E.DEFAULT_OPTS, {}), "preset": "", "custom": [], "telemetry": True}
    try:
        with open(settings_path(), encoding="utf-8") as f:
            d = json.load(f)
        s["opts"] = E.merge(s["opts"], d.get("opts") or {})
        for k in ("preset", "custom", "telemetry"):
            if k in d:
                s[k] = d[k]
    except Exception:
        pass
    return s


def save_settings(s):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 작은 부품
# ---------------------------------------------------------------------------
class Seg(tk.Frame):
    """세그먼트 버튼 (하나만 선택)."""

    def __init__(self, master, items, var, command=None, bg=None, cols=None):
        super().__init__(master, bg=bg or C["panel"])
        self.var, self.command, self.btns = var, command, {}
        cols = cols or len(items)
        for i, (val, label) in enumerate(items):
            b = FlatButton(self, text=label, font=(FONT, 9), padx=6, pady=5,
                           command=lambda v=val: self.pick(v))
            b.grid(row=i // cols, column=i % cols, sticky="ew", padx=(0, 3), pady=(0, 3))
            self.grid_columnconfigure(i % cols, weight=1, uniform="s")
            self.btns[val] = b
        var.trace_add("write", lambda *a: self.paint())
        self.paint()

    def pick(self, v):
        self.var.set(v)
        if self.command:
            self.command()

    def paint(self):
        cur = self.var.get()
        for v, b in self.btns.items():
            on = v == cur
            b.restyle(bg=C["acc"] if on else C["surf"], hover=C["acc_h"] if on else C["surf2"],
                      fg="white" if on else C["text"])


def num_entry(master, var, width=7):
    vc = master.register(lambda s: s == "" or (s.isdigit() and len(s) <= 6))
    return tk.Entry(master, textvariable=var, width=width, validate="key", validatecommand=(vc, "%P"),
                    bg=C["surf"], fg=C["text"], insertbackground=C["text"], relief="flat",
                    font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["acc"])


def text_entry(master, var, width=20):
    return tk.Entry(master, textvariable=var, width=width, bg=C["surf"], fg=C["text"], insertbackground=C["text"],
                    relief="flat", font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"],
                    highlightcolor=C["acc"])


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["panel"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["panel"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def slider(master, var, lo, hi, command=None, bg=None):
    def snap(v):
        iv = int(round(float(v)))
        if var.get() != iv:
            var.set(iv)
    return ttk.Scale(master, from_=lo, to=hi, orient="horizontal", value=var.get(), style="CI.Horizontal.TScale",
                     command=snap, variable=var)


def safe_int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def friendly_error(ex):
    t = str(ex).lower()
    if "truncated" in t or "cannot identify" in t or "broken" in t or "corrupt" in t:
        return "손상됐거나 다 받지 못한 사진이에요"
    if isinstance(ex, MemoryError) or "decompression bomb" in t:
        return "사진이 너무 커서 열 수 없어요"
    if isinstance(ex, PermissionError):
        return "파일을 열 권한이 없어요"
    return str(ex)[:60]


# ---------------------------------------------------------------------------
# 메인 창
# ---------------------------------------------------------------------------
class App:
    def __init__(self, files=None, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = load_settings()
        self.items = []          # dict(path, w, h, size, result, status)
        self.q = queue.Queue()
        self.running = False
        self.cancel = threading.Event()
        self.preview_gen = 0
        self.logo_cache = {}
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        self._vars()
        self.build()
        ui.fit_window(r, self.P(1180), self.P(760), self.P(1040), self.P(680))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.after(100, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.add_paths)
            ui.watch_inbox(r, APP, lambda p: (self.add_paths(p), ui.bring_to_front(r)))
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
        if files:
            r.after(200, lambda: self.add_paths(files))

    # --- 스타일 ---
    def _style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("CI.Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                     rowheight=self.P(28), borderwidth=0, font=(FONT, 9))
        st.map("CI.Treeview", background=[("selected", "#1d3a31")], foreground=[("selected", "#ffffff")])
        st.configure("CI.Treeview.Heading", background=C["surf"], foreground=C["sub"], relief="flat",
                     font=(FONT, 9), padding=(8, 6))
        st.map("CI.Treeview.Heading", background=[("active", C["surf2"])])
        st.layout("CI.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("CI.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0,
                     arrowcolor=C["sub"], relief="flat", gripcount=0, lightcolor=C["surf2"], darkcolor=C["surf2"],
                     bordercolor=C["panel"], arrowsize=self.P(12))
        st.map("CI.Vertical.TScrollbar", background=[("active", C["line"])])
        st.configure("CI.Horizontal.TScale", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["panel"], sliderlength=self.P(16))
        st.map("CI.Horizontal.TScale", background=[("active", C["acc_h"])])

    # --- 옵션 변수 ---
    def _vars(self):
        o = self.settings["opts"]
        co = E.merge(E.DEFAULT_OPTS, o)["cutout"]
        V = lambda v: tk.StringVar(value=str(v))
        B = lambda v: tk.BooleanVar(value=bool(v))
        self.v = {
            "rmode": V(o["resize"]["mode"]), "rval": V(o["resize"]["value"]), "square": V(o["resize"]["square"]),
            "noup": B(o["resize"]["no_upscale"]),
            "fmt": V(o["format"]), "quality": tk.IntVar(value=int(o["quality"])),
            "limit": B(int(o["target_kb"] or 0) > 0), "kb": V(o["target_kb"] or 500), "strip": B(o["strip"]),
            "wm": B(o["watermark"]["on"]), "wkind": V(o["watermark"]["kind"]), "wtext": V(o["watermark"]["text"]),
            "wimage": V(o["watermark"]["image"]), "wsize": tk.IntVar(value=int(o["watermark"]["size"])),
            "wop": tk.IntVar(value=int(o["watermark"]["opacity"])), "wpos": V(o["watermark"]["pos"]),
            "wcolor": V(o["watermark"]["color"]),
            "rn": B(o["rename"]["on"]), "pattern": V(cc.tok(o["rename"]["pattern"])), "start": V(o["rename"]["start"]),
            "digits": V(o["rename"]["digits"]),
            "omode": V(o["output"]["mode"]), "folder": V(o["output"]["folder"]),
            "cut": B(False), "cbg": V(co["bg"]), "ccolor": V(co["color"]), "cfit": V(co["fit"]), "cshadow": B(co["shadow"]),
        }
        self.preset = tk.StringVar(value=self.settings.get("preset", ""))
        self._loading = False
        for key, var in self.v.items():
            var.trace_add("write", lambda *a, k=key: self.on_change(k))

    def opts(self):
        v = self.v
        g = lambda k: v[k].get()
        return {
            "resize": {"mode": g("rmode"), "value": safe_int(g("rval"), 0), "square": g("square"),
                       "no_upscale": bool(g("noup")), "bg": "#ffffff"},
            "format": g("fmt"), "quality": int(g("quality")),
            "target_kb": safe_int(g("kb"), 0) if g("limit") else 0, "strip": bool(g("strip")),
            "watermark": {"on": bool(g("wm")), "kind": g("wkind"), "text": g("wtext"), "image": g("wimage"),
                          "size": int(g("wsize")), "opacity": int(g("wop")), "pos": g("wpos"), "color": g("wcolor")},
            "rename": {"on": bool(g("rn")), "pattern": cc.untok(g("pattern")), "start": safe_int(g("start"), 1),
                       "digits": safe_int(g("digits"), 2)},
            "output": {"mode": g("omode"), "sub": "CaretImage", "folder": g("folder")},
            "cutout": {"on": bool(g("cut")), "bg": g("cbg"), "color": g("ccolor"), "fit": g("cfit"), "margin": 8,
                       "shadow": bool(g("cshadow"))},
        }

    def apply_opts(self, o, preset_id=""):
        self._loading = True
        o = E.merge(self.opts(), o)
        m = {"rmode": o["resize"]["mode"], "rval": o["resize"]["value"], "square": o["resize"]["square"],
             "noup": o["resize"]["no_upscale"], "fmt": o["format"], "quality": o["quality"],
             "limit": int(o["target_kb"] or 0) > 0, "kb": o["target_kb"] or self.v["kb"].get(), "strip": o["strip"],
             "cut": o["cutout"]["on"], "cbg": o["cutout"]["bg"], "ccolor": o["cutout"]["color"], "cfit": o["cutout"]["fit"],
             "cshadow": o["cutout"]["shadow"]}
        for k, val in m.items():
            self.v[k].set(val)
        self._loading = False
        self.preset.set(preset_id)
        self.on_change("preset")

    def on_change(self, key):
        if self._loading:
            return
        if key == "cut" and self.v["cut"].get() and not self.demo:
            import cutengine as K
            if not K.model_ready():
                self.v["cut"].set(False)
                self.get_model(then=lambda: self.v["cut"].set(True))
                return
        if key in ("rmode", "rval", "square", "noup", "fmt", "quality", "limit", "kb") and key != "preset":
            if self.preset.get() and not getattr(self, "_from_preset", False):
                self.preset.set("")
        self.refresh_panel()
        self.schedule_preview()

    # --- 화면 구성 ---
    def build(self):
        r, P = self.root, self.P
        r.grid_columnconfigure(0, weight=1)
        r.grid_rowconfigure(2, weight=1)

        head = tk.Frame(r, bg=C["bg"])
        head.grid(row=0, column=0, sticky="ew", padx=P(20), pady=(P(14), P(10)))
        self._mark = ImageTk.PhotoImage(ui.app_mark(ICON, P(34)))
        tk.Label(head, image=self._mark, bg=C["bg"]).pack(side="left")
        tt = tk.Frame(head, bg=C["bg"])
        tt.pack(side="left", padx=P(10))
        nm = tk.Frame(tt, bg=C["bg"])  # 영문 이름 + 한글 이름
        nm.pack(anchor="w")
        tk.Label(nm, text=APP, bg=C["bg"], fg=C["text"], font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(tt, text=f"{APP_KO} · 사진 여러 장을 한 번에 줄이고 · 바꾸고 · 이름 붙이기", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w")
        FlatButton(head, text="설정", command=self.open_settings, font=(FONT, 9)).pack(side="right")
        FlatButton(head, text="사용법", command=lambda: webbrowser.open(HELP_URL), font=(FONT, 9)).pack(side="right", padx=P(6))

        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=1, column=0, sticky="ew", padx=P(20))
        self.render_topbar()

        body = tk.Frame(r, bg=C["bg"])
        body.grid(row=2, column=0, sticky="nsew", padx=P(20), pady=(P(6), 0))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self.build_left(body)
        self.build_right(body)

        foot = tk.Frame(r, bg=C["bg"])
        foot.grid(row=3, column=0, sticky="ew", padx=P(20), pady=(P(10), P(12)))
        self.banner = ui.BannerRow(foot, self.remote, height=P(52), gap=P(10))  # 배너 3칸(기본·옆·세 번째)
        self.banner.pack(anchor="center")
        self.status = tk.Label(r, text="", bg=C["bg"], fg=C["mute"], font=(FONT, 8), anchor="w")

    def render_topbar(self):
        for w in self.topbar.winfo_children():
            w.destroy()
        upd = self.remote.update_info()
        if upd:
            ub = tk.Frame(self.topbar, bg="#1d3a31", cursor="hand2")
            ub.pack(fill="x", pady=(0, self.P(8)))
            self.upd_label = tk.Label(ub, text=cc.tr(f"새 버전 {upd['latest']}이 나왔어요") +
                                      (f"  ·  {upd['notes']}" if upd.get("notes") else ""), bg="#1d3a31",
                                      fg="#bdf5df", font=(FONT, 9), anchor="w", padx=12, pady=7)
            self.upd_label.pack(side="left", fill="x", expand=True)
            b = tk.Label(ub, text="업데이트", bg=C["acc"], fg="white", font=(FONT, 9, "bold"), padx=12, pady=3)
            b.pack(side="right", padx=8)
            for w in (ub, self.upd_label, b):
                w.bind("<Button-1>", lambda e, u=upd: ui.start_update(
                    self.root, SPEC, u, lambda t: self.upd_label.config(text=t)))
        note = self.remote.notice()
        if note:
            nl = tk.Label(self.topbar, text=cc.tr("공지  ") + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT, 8), anchor="w")
            nl.pack(fill="x", pady=(0, self.P(6)))
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.config(cursor="hand2")
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

    # 왼쪽: 목록 + 미리보기
    def build_left(self, body):
        P = self.P
        left = tk.Frame(body, bg=C["bg"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, P(14)))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=3)
        left.grid_rowconfigure(2, weight=2)

        bar = tk.Frame(left, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(8)))
        FlatButton(bar, text="＋ 사진 추가", command=self.pick_files, bg=C["surf2"], font=(FONT, 10, "bold")).pack(side="left")
        FlatButton(bar, text="＋ 폴더 추가", command=self.pick_folder, font=(FONT, 10)).pack(side="left", padx=P(6))
        self.btn_remove = FlatButton(bar, text="선택 빼기", command=self.remove_selected, font=(FONT, 9))
        self.btn_remove.pack(side="left")
        self.btn_clear = FlatButton(bar, text="모두 비우기", command=self.clear, font=(FONT, 9))
        self.btn_clear.pack(side="left", padx=P(6))
        self.count = tk.Label(bar, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9))
        self.count.pack(side="right")

        self.listbox = tk.Frame(left, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        self.listbox.grid(row=1, column=0, sticky="nsew")
        self.listbox.grid_columnconfigure(0, weight=1)
        self.listbox.grid_rowconfigure(0, weight=1)
        cols = ("name", "px", "size", "result")
        self.tree = ttk.Treeview(self.listbox, columns=cols, show="headings", style="CI.Treeview", selectmode="extended")
        for c, t, w, a in (("name", "파일", 260, "w"), ("px", "크기", 110, "center"), ("size", "용량", 80, "e"),
                           ("result", "결과", 230, "w")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=P(w), anchor=a, stretch=(c in ("name", "result")))
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(self.listbox, orient="vertical", command=self.tree.yview, style="CI.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.tag_configure("ok", foreground=C["acc_h"])
        self.tree.tag_configure("err", foreground=C["danger"])
        self.tree.tag_configure("warn", foreground=C["warn"])
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.schedule_preview())
        self.tree.bind("<Delete>", lambda e: self.remove_selected())
        self.tree.bind("<Double-1>", self.open_result)

        # 비어 있을 때 안내
        self.empty = tk.Frame(self.listbox, bg=C["panel"])
        drop = tk.Canvas(self.empty, bg=C["panel"], highlightthickness=0)
        drop.pack(fill="both", expand=True, padx=P(18), pady=P(18))
        self._drop_canvas = drop
        drop.bind("<Configure>", self._draw_drop)
        drop.bind("<Button-1>", lambda e: self.pick_files())
        drop.config(cursor="hand2")

        # 미리보기
        pv = tk.Frame(left, bg=C["bg"])
        pv.grid(row=2, column=0, sticky="nsew", pady=(P(10), 0))
        pv.grid_columnconfigure(0, weight=1, uniform="pv")
        pv.grid_columnconfigure(1, weight=1, uniform="pv")
        pv.grid_rowconfigure(0, weight=1)
        self.pv = {}
        for i, (key, title) in enumerate((("before", "원본"), ("after", "결과 미리보기"))):
            box = tk.Frame(pv, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
            box.grid(row=0, column=i, sticky="nsew", padx=(0, P(5)) if i == 0 else (P(5), 0))
            box.grid_rowconfigure(1, weight=1)
            box.grid_columnconfigure(0, weight=1)
            hd = tk.Frame(box, bg=C["panel"])
            hd.grid(row=0, column=0, sticky="ew", padx=P(12), pady=(P(8), P(4)))
            tk.Label(hd, text=title, bg=C["panel"], fg=C["text"], font=(FONT, 9, "bold")).pack(side="left")
            info = tk.Label(hd, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 9))
            info.pack(side="right")
            img = tk.Label(box, bg=C["canvas"], fg=C["mute"], font=(FONT, 9), text="")
            img.grid(row=1, column=0, sticky="nsew", padx=P(8), pady=(0, P(8)))
            self.pv[key] = {"info": info, "img": img, "photo": None, "pil": None}
            img.bind("<Configure>", lambda e, k=key: self._fit_preview(k))
        self.refresh_list()

    def _draw_drop(self, e=None):
        c, P = self._drop_canvas, self.P
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50:
            return
        c.create_rectangle(2, 2, w - 2, h - 2, outline=C["line"], dash=(6, 5), width=2)
        cx, cy = w // 2, h // 2
        if not hasattr(self, "_drop_icon"):
            self._drop_icon = ImageTk.PhotoImage(ui.app_mark(ICON, P(56)))
        c.create_image(cx, cy - P(52), image=self._drop_icon)
        c.create_text(cx, cy + P(4), text="여기에 사진이나 폴더를 끌어다 놓으세요", fill=C["text"], font=(FONT, 14, "bold"))
        c.create_text(cx, cy + P(34), text="또는 눌러서 사진 고르기  ·  JPG · PNG · WebP · BMP · GIF · TIFF" +
                      (" · HEIC" if E.HEIF else ""), fill=C["sub"], font=(FONT, 9))
        c.create_text(cx, cy + P(58), text="원본은 그대로 두고, 결과는 새 폴더에 저장돼요", fill=C["mute"], font=(FONT, 9))

    # 오른쪽: 옵션
    def build_right(self, body):
        P = self.P
        W = P(372)
        right = tk.Frame(body, bg=C["panel"], width=W, highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        cv = tk.Canvas(right, bg=C["panel"], highlightthickness=0, width=W - 2)
        cv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(right, orient="vertical", command=cv.yview, style="CI.Vertical.TScrollbar")
        cv.configure(yscrollcommand=sb.set)
        self.opt = tk.Frame(cv, bg=C["panel"])
        win = cv.create_window(0, 0, window=self.opt, anchor="nw")

        def sync(_e=None):
            cv.configure(scrollregion=cv.bbox("all"))
            need = self.opt.winfo_reqheight() > cv.winfo_height()
            if need and not sb.winfo_ismapped():
                sb.grid(row=0, column=1, sticky="ns")
            elif not need and sb.winfo_ismapped():
                sb.grid_remove()
            cv.itemconfigure(win, width=cv.winfo_width())
        self.opt.bind("<Configure>", sync)
        cv.bind("<Configure>", sync)

        def wheel(e):
            if self.opt.winfo_reqheight() > cv.winfo_height():
                cv.yview_scroll(int(-e.delta / 120) if e.delta else (1 if e.num == 5 else -1), "units")
        for w in (cv, self.opt):
            w.bind("<Enter>", lambda e: (self.root.bind_all("<MouseWheel>", wheel),
                                         self.root.bind_all("<Button-4>", wheel), self.root.bind_all("<Button-5>", wheel)))
            w.bind("<Leave>", lambda e: (self.root.unbind_all("<MouseWheel>"), self.root.unbind_all("<Button-4>"),
                                         self.root.unbind_all("<Button-5>")))
        self.build_options()

        act = tk.Frame(right, bg=C["panel"])
        act.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Frame(act, bg=C["line"], height=1).pack(fill="x")
        ai = tk.Frame(act, bg=C["panel"])
        ai.pack(fill="x", padx=P(16), pady=P(12))
        self.summary = tk.Label(ai, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 9), anchor="w", justify="left",
                                wraplength=W - P(40))
        self.summary.pack(fill="x", pady=(0, P(8)))
        self.go = FlatButton(ai, text="변환 시작", command=self.start, bg=C["acc"], hover=C["acc_h"], fg="white",
                             font=(FONT, 12, "bold"), pady=P(11))
        self.go.pack(fill="x")
        row = tk.Frame(ai, bg=C["panel"])
        row.pack(fill="x", pady=(P(8), 0))
        self.open_btn = tk.Label(row, text="결과 폴더 열기", bg=C["panel"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        self.open_btn.bind("<Button-1>", lambda e: self.open_output())
        self.save_preset = tk.Label(row, text="이 설정 저장", bg=C["panel"], fg=C["sub"], font=(FONT, 9), cursor="hand2")
        self.save_preset.pack(side="right")
        self.save_preset.bind("<Button-1>", lambda e: self.save_custom())

    def section(self, title, toggle=None, desc=""):
        P = self.P
        f = tk.Frame(self.opt, bg=C["panel"])
        f.pack(fill="x", padx=P(16), pady=(P(14), 0))
        h = tk.Frame(f, bg=C["panel"])
        h.pack(fill="x")
        if toggle is not None:
            check(h, title, toggle).pack(side="left")
            h.winfo_children()[0].config(font=(FONT, 10, "bold"))
        else:
            tk.Label(h, text=title, bg=C["panel"], fg=C["text"], font=(FONT, 10, "bold")).pack(side="left")
        if desc:
            tk.Label(h, text=desc, bg=C["panel"], fg=C["mute"], font=(FONT, 8)).pack(side="right")
        body = tk.Frame(f, bg=C["panel"])
        body.pack(fill="x", pady=(P(6), 0))
        return body

    def build_options(self):
        P, v = self.P, self.v
        # 용도
        b = self.section("어디에 쓰실 건가요?", desc="누르면 아래 값이 맞춰져요")
        self.preset_box = tk.Frame(b, bg=C["panel"])
        self.preset_box.pack(fill="x")
        self.render_presets()

        # 배경 지우기 (누끼)
        b = self.section("배경 지우기 (누끼)", toggle=v["cut"], desc="AI가 PC 안에서 처리")
        self.cut_body = tk.Frame(b, bg=C["panel"])
        Seg(self.cut_body, [("transparent", "투명"), ("white", "흰 배경"), ("color", "색 배경")], v["cbg"]).pack(fill="x")
        self.cut_colors = tk.Frame(self.cut_body, bg=C["panel"])
        self.cswatches = {}
        for col in ("#f1f3f5", "#fff4e6", "#e7f5ff", "#ebfbee", "#fff0f6", "#212529"):
            sw = tk.Label(self.cut_colors, bg=col, width=3, cursor="hand2", highlightthickness=2)
            sw.pack(side="left", padx=(0, P(6)), pady=(P(4), 0))
            sw.bind("<Button-1>", lambda e, c=col: v["ccolor"].set(c))
            self.cswatches[col] = sw
        FlatButton(self.cut_colors, text="다른 색", font=(FONT, 8), padx=6, pady=2, command=self.pick_cut_color).pack(side="left", pady=(P(4), 0))
        Seg(self.cut_body, [("none", "원래 크기"), ("subject", "물건에 맞춰 자르기"), ("square", "정사각 가운데")],
            v["cfit"]).pack(fill="x", pady=(P(6), 0))
        check(self.cut_body, "바닥 그림자 살짝 넣기", v["cshadow"]).pack(fill="x", pady=(P(4), 0))
        self.cut_note = tk.Label(self.cut_body, text="", bg=C["panel"], fg=C["mute"], font=(FONT, 8), anchor="w", justify="left")
        self.cut_note.pack(fill="x", pady=(P(2), 0))

        # 크기
        b = self.section("크기")
        Seg(b, [("none", "그대로"), ("long", "긴 변"), ("width", "가로"), ("height", "세로"), ("percent", "비율"),
                ("square", "정사각")], v["rmode"], cols=3).pack(fill="x")
        self.size_row = tk.Frame(b, bg=C["panel"])
        self.size_row.pack(fill="x", pady=(P(4), 0))
        self.size_label = tk.Label(self.size_row, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 9))
        self.size_label.pack(side="left")
        num_entry(self.size_row, v["rval"]).pack(side="left", padx=P(6))
        self.size_unit = tk.Label(self.size_row, text="px", bg=C["panel"], fg=C["sub"], font=(FONT, 9))
        self.size_unit.pack(side="left")
        self.sq_row = tk.Frame(b, bg=C["panel"])
        Seg(self.sq_row, [("pad", "흰 여백 넣기"), ("crop", "가운데 자르기")], v["square"]).pack(fill="x", pady=(P(4), 0))
        self.noup = check(b, "작은 사진은 키우지 않기", v["noup"])
        self.noup.pack(fill="x", pady=(P(4), 0))

        # 형식 · 용량
        b = self.section("형식 · 용량")
        Seg(b, [("keep", "원본대로"), ("jpg", "JPG"), ("png", "PNG"), ("webp", "WebP")], v["fmt"]).pack(fill="x")
        self.q_row = tk.Frame(b, bg=C["panel"])
        self.q_row.pack(fill="x", pady=(P(6), 0))
        tk.Label(self.q_row, text="품질", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        self.q_val = tk.Label(self.q_row, text="", bg=C["panel"], fg=C["text"], font=(FONT, 9, "bold"), width=8, anchor="e")
        self.q_val.pack(side="right")
        slider(self.q_row, v["quality"], 40, 100).pack(side="left", fill="x", expand=True, padx=P(8))
        lim = tk.Frame(b, bg=C["panel"])
        lim.pack(fill="x", pady=(P(4), 0))
        check(lim, "한 장 용량을", v["limit"]).pack(side="left")
        self.kb_entry = num_entry(lim, v["kb"], width=6)
        self.kb_entry.pack(side="left", padx=P(4))
        tk.Label(lim, text="KB 이하로", bg=C["panel"], fg=C["text"], font=(FONT, 9)).pack(side="left")
        check(b, "위치·촬영 정보 지우기 (개인정보 보호, 권장)", v["strip"]).pack(fill="x", pady=(P(2), 0))

        # 워터마크
        b = self.section("워터마크 넣기", toggle=v["wm"])
        self.wm_body = b
        Seg(b, [("text", "글자"), ("image", "로고 이미지")], v["wkind"]).pack(fill="x")
        self.wm_text_row = tk.Frame(b, bg=C["panel"])
        text_entry(self.wm_text_row, v["wtext"], 30).pack(fill="x", ipady=P(3))
        cl = tk.Frame(self.wm_text_row, bg=C["panel"])
        cl.pack(fill="x", pady=(P(4), 0))
        tk.Label(cl, text="색", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        self.swatches = {}
        for col in ("#ffffff", "#111111", "#12b886", "#ff4d4f"):
            sw = tk.Label(cl, bg=col, width=2, cursor="hand2", highlightthickness=2)
            sw.pack(side="left", padx=(P(6), 0))
            sw.bind("<Button-1>", lambda e, c=col: v["wcolor"].set(c))
            self.swatches[col] = sw
        self.wm_img_row = tk.Frame(b, bg=C["panel"])
        FlatButton(self.wm_img_row, text="로고 파일 고르기", command=self.pick_logo, font=(FONT, 9)).pack(side="left")
        self.logo_name = tk.Label(self.wm_img_row, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 8))
        self.logo_name.pack(side="left", padx=P(8))
        self.wm_more = tk.Frame(b, bg=C["panel"])
        pos = tk.Frame(self.wm_more, bg=C["panel"])
        pos.pack(side="left", anchor="n", pady=(P(6), 0))
        tk.Label(pos, text="위치", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).grid(row=0, column=0, columnspan=3, sticky="w")
        self.pos_btns = {}
        for i, key in enumerate(("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br")):
            pb = tk.Label(pos, text="", bg=C["surf"], width=3, height=1, cursor="hand2")
            pb.grid(row=1 + i // 3, column=i % 3, padx=1, pady=1)
            pb.bind("<Button-1>", lambda e, k=key: v["wpos"].set(k))
            self.pos_btns[key] = pb
        tb = tk.Label(pos, text="반복", bg=C["surf"], fg=C["text"], font=(FONT, 8), cursor="hand2")
        tb.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        tb.bind("<Button-1>", lambda e: v["wpos"].set("tile"))
        self.pos_btns["tile"] = tb
        sl = tk.Frame(self.wm_more, bg=C["panel"])
        sl.pack(side="left", fill="x", expand=True, padx=(P(14), 0), pady=(P(6), 0))
        tk.Label(sl, text="크기", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w")
        slider(sl, v["wsize"], 2, 40).pack(fill="x")
        tk.Label(sl, text="진하기", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w", pady=(P(4), 0))
        slider(sl, v["wop"], 10, 100).pack(fill="x")

        # 이름
        b = self.section("이름 바꾸기", toggle=v["rn"])
        self.rn_body = tk.Frame(b, bg=C["panel"])
        text_entry(self.rn_body, v["pattern"], 30).pack(fill="x", ipady=P(3))
        chips = tk.Frame(self.rn_body, bg=C["panel"])
        chips.pack(fill="x", pady=(P(4), 0))
        for tok in ("{이름}", "{번호}", "{날짜}", "{가로}", "{세로}"):
            tok = cc.tok(tok)
            FlatButton(chips, text=tok, font=(FONT, 8), padx=6, pady=2,
                       command=lambda t=tok: v["pattern"].set(v["pattern"].get() + t)).pack(side="left", padx=(0, 3))
        nr = tk.Frame(self.rn_body, bg=C["panel"])
        nr.pack(fill="x", pady=(P(6), 0))
        tk.Label(nr, text="시작 번호", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        num_entry(nr, v["start"], 5).pack(side="left", padx=P(6))
        tk.Label(nr, text="자릿수", bg=C["panel"], fg=C["sub"], font=(FONT, 9)).pack(side="left", padx=(P(8), 0))
        num_entry(nr, v["digits"], 3).pack(side="left", padx=P(6))
        self.rn_example = tk.Label(self.rn_body, text="", bg=C["panel"], fg=C["acc"], font=(FONT, 9), anchor="w")
        self.rn_example.pack(fill="x", pady=(P(4), 0))

        # 저장 위치
        b = self.section("저장 위치")
        Seg(b, [("sub", "원본 옆 새 폴더"), ("folder", "직접 고르기")], v["omode"], command=self._omode_pick).pack(fill="x")
        self.out_label = tk.Label(b, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 8), anchor="w", justify="left",
                                  wraplength=P(330), cursor="hand2")
        self.out_label.pack(fill="x", pady=(P(4), 0))
        self.out_label.bind("<Button-1>", lambda e: v["omode"].get() == "folder" and self.pick_out())
        tk.Frame(self.opt, bg=C["panel"], height=P(14)).pack()
        self.refresh_panel()

    def render_presets(self):
        for w in self.preset_box.winfo_children():
            w.destroy()
        items = [(p["id"], p["name"], p["desc"], p["opts"]) for p in E.PRESETS]
        items += [(f"c{i}", c["name"], "내가 저장한 설정", c["opts"]) for i, c in enumerate(self.settings.get("custom", []))]
        self.preset_cards = {}
        for i, (pid, name, desc, o) in enumerate(items):
            card = tk.Frame(self.preset_box, bg=C["surf"], cursor="hand2")
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 4) if i % 2 == 0 else (0, 0), pady=(0, 4))
            self.preset_box.grid_columnconfigure(i % 2, weight=1, uniform="p")
            a = tk.Label(card, text=name, bg=C["surf"], fg=C["text"], font=(FONT, 10, "bold"), anchor="w")
            a.pack(fill="x", padx=10, pady=(7, 0))
            d = tk.Label(card, text=desc, bg=C["surf"], fg=C["mute"], font=(FONT, 8), anchor="w")
            d.pack(fill="x", padx=10, pady=(0, 7))
            parts = (card, a, d)
            for w in parts:
                w.bind("<Button-1>", lambda e, p=pid, oo=o: self.pick_preset(p, oo))
                if pid.startswith("c"):
                    w.bind("<Button-3>", lambda e, p=pid: self.delete_custom(p))
            self.preset_cards[pid] = parts

    def pick_preset(self, pid, o):
        self._from_preset = True
        self.apply_opts(o, pid)
        self._from_preset = False
        if self.v["cut"].get() and not self.demo:
            import cutengine as K
            if not K.model_ready():
                self.get_model()

    # --- 화면 상태 갱신 ---
    def refresh_panel(self):
        if not hasattr(self, "rn_example"):
            return
        v, P = self.v, self.P
        mode = v["rmode"].get()
        labels = {"long": "긴 변을", "width": "가로를", "height": "세로를", "percent": "원본의", "square": "한 변"}
        if mode == "none":
            self.size_row.pack_forget()
        else:
            self.size_row.pack(fill="x", pady=(P(6), 0), after=self.size_row.master.winfo_children()[0])
            self.size_label.config(text=labels.get(mode, ""))
            self.size_unit.config(text="% 로" if mode == "percent" else ("px 로" if mode != "square" else "px 정사각형"))
        if mode == "square":
            self.sq_row.pack(fill="x", after=self.size_row)
        else:
            self.sq_row.pack_forget()
        self.noup.config(state="disabled" if mode in ("none", "percent") else "normal")
        fmt = v["fmt"].get()
        self.q_val.config(text=f"{v['quality'].get()}" + ("  (PNG는 무손실)" if fmt == "png" else ""))
        self.kb_entry.config(state="normal" if v["limit"].get() else "disabled")
        # 워터마크
        on = v["wm"].get()
        for row in (self.wm_body.winfo_children()[0], self.wm_text_row, self.wm_img_row, self.wm_more):
            row.pack_forget()
        if on:
            self.wm_body.winfo_children()[0].pack(fill="x")
            (self.wm_text_row if v["wkind"].get() == "text" else self.wm_img_row).pack(fill="x", pady=(P(6), 0))
            self.wm_more.pack(fill="x")
        for k, b in self.pos_btns.items():
            b.config(bg=C["acc"] if v["wpos"].get() == k else C["surf"])
        for col, sw in self.swatches.items():
            sw.config(highlightbackground=C["acc"] if v["wcolor"].get() == col else C["panel"])
        img = v["wimage"].get()
        self.logo_name.config(text=os.path.basename(img) if img else "PNG(투명 배경)를 추천해요")
        # 누끼
        if v["cut"].get():
            self.cut_body.pack(fill="x")
            if v["cbg"].get() == "color":
                self.cut_colors.pack(fill="x", after=self.cut_body.winfo_children()[0])
            else:
                self.cut_colors.pack_forget()
            for col, sw in self.cswatches.items():
                sw.config(highlightbackground=C["acc"] if v["ccolor"].get() == col else C["panel"])
            self.cut_note.config(text=(cc.tr("투명은 PNG로 저장돼요 · ") if v["cbg"].get() == "transparent" else "")
                                 + cc.tr("사진 한 장에 2~5초 걸려요. 사람·물건·동물 모두 돼요."))
        else:
            self.cut_body.pack_forget()
        # 이름
        if v["rn"].get():
            self.rn_body.pack(fill="x")
            first = self.items[0]["path"] if self.items else "사진.jpg"
            o = self.opts()
            sz = E.target_size(self.items[0]["w"] or 1600, self.items[0]["h"] or 1200, o["resize"]) if self.items and self.items[0]["w"] else (1600, 1200)
            ext = E.OUT_EXT[E.out_format(first, o["format"])]
            names = [E.make_name(first, i, o, sz) + ext for i in range(2)]
            self.rn_example.config(text=cc.tr("예)  ") + "   ".join(dict.fromkeys(names)))
        else:
            self.rn_body.pack_forget()
        # 저장 위치
        if v["omode"].get() == "folder":
            f = v["folder"].get()
            self.out_label.config(text=(f or cc.tr("눌러서 폴더를 고르세요")) + cc.tr("   (바꾸려면 누르기)"),
                                  fg=C["text"] if f else C["warn"])
        else:
            ex = os.path.join(os.path.dirname(self.items[0]["path"]), "CaretImage") if self.items else "원본폴더\\CaretImage"
            self.out_label.config(text=ex, fg=C["sub"])
        # 용도 카드
        for pid, parts in getattr(self, "preset_cards", {}).items():
            on = pid == self.preset.get()
            for w in parts:
                w.config(bg="#1d3a31" if on else C["surf"])
        self.refresh_summary()

    def refresh_summary(self):
        if not hasattr(self, "go"):
            return
        n = len(self.items)
        o = self.opts()
        if self.running:
            return
        if not n:
            self.summary.config(text="사진을 넣으면 여기서 결과를 미리 알려드려요.")
            self.go.config(text="변환 시작")
            self.go.set_enabled(False)
            return
        r = o["resize"]
        size = {"none": "크기 그대로", "long": f"긴 변 {r['value']}px", "width": f"가로 {r['value']}px",
                "height": f"세로 {r['value']}px", "percent": f"{r['value']}%",
                "square": f"{r['value']}px 정사각"}[r["mode"]]
        fmt = {"keep": "원본 형식", "jpg": "JPG", "png": "PNG", "webp": "WebP"}[o["format"]]
        cut = o["cutout"]
        if cut["on"] and cut["bg"] == "transparent" and o["format"] in ("jpg", "keep"):
            fmt = "PNG(투명)"
        bits = (["배경 지우기"] if cut["on"] else []) + [size, fmt]
        if o["target_kb"]:
            bits.append(f"{o['target_kb']}KB 이하")
        if o["watermark"]["on"]:
            bits.append("워터마크")
        if o["rename"]["on"]:
            bits.append("이름 바꾸기")
        self.summary.config(text=" · ".join(bits))
        self.go.config(text=f"변환 시작  ·  {n}장")
        bad = o["output"]["mode"] == "folder" and not o["output"]["folder"]
        bad = bad or (r["mode"] != "none" and r["value"] <= 0)
        self.go.set_enabled(not bad)

    def refresh_list(self):
        n = len(self.items)
        if n:
            self.empty.place_forget()
        else:
            self.empty.place(x=0, y=0, relwidth=1, relheight=1)
        total = sum(i["size"] or 0 for i in self.items)
        self.count.config(text=f"{n}장  ·  {E.human(total)}" if n else "")
        self.btn_remove.set_enabled(n > 0 and not self.running)
        self.btn_clear.set_enabled(n > 0 and not self.running)
        if hasattr(self, "summary"):
            self.refresh_panel()

    # --- 파일 넣기 ---
    def pick_files(self):
        if self.running:
            return
        exts = " ".join(f"*{e}" for e in sorted(E.READ_EXT))
        fs = filedialog.askopenfilenames(title="사진 고르기", filetypes=[("사진", exts), ("모든 파일", "*.*")])
        if fs:
            self.add_paths(list(fs))

    def pick_folder(self):
        if self.running:
            return
        d = filedialog.askdirectory(title="폴더 고르기 (안쪽 폴더까지 모두)")
        if d:
            self.add_paths([d])

    def add_paths(self, paths):
        if self.running:
            return
        new = E.collect(paths)
        have = {os.path.normcase(i["path"]) for i in self.items}
        added = 0
        for p in new:
            if os.path.normcase(p) in have:
                continue
            w, h, size = E.probe(p)
            item = {"path": p, "w": w, "h": h, "size": size, "result": None, "id": None}
            item["id"] = self.tree.insert("", "end", values=(os.path.basename(p), f"{w}×{h}" if w else "열 수 없음",
                                                              E.human(size), ""), tags=() if w else ("err",))
            self.items.append(item)
            added += 1
        if paths and not new:
            self.flash(cc.tr("사진 파일이 없어요 (JPG · PNG · WebP · BMP · GIF · TIFF") + (" · HEIC" if E.HEIF else "") + ")")
        elif added and not self.tree.selection():
            self.tree.selection_set(self.items[0]["id"])
        self.refresh_list()
        self.schedule_preview()

    def remove_selected(self):
        if self.running:
            return
        sel = set(self.tree.selection())
        if not sel:
            return
        for iid in sel:
            self.tree.delete(iid)
        self.items = [i for i in self.items if i["id"] not in sel]
        self.refresh_list()
        self.schedule_preview()

    def clear(self):
        if self.running:
            return
        self.tree.delete(*self.tree.get_children())
        self.items = []
        self.refresh_list()
        self.schedule_preview()

    def pick_logo(self):
        f = filedialog.askopenfilename(title="로고 이미지 고르기", filetypes=[("이미지", "*.png *.jpg *.jpeg *.webp")])
        if f:
            self.logo_cache.pop(f, None)
            self.v["wimage"].set(f)

    def _omode_pick(self):
        if self.v["omode"].get() == "folder" and not self.v["folder"].get():
            self.pick_out()

    def pick_out(self):
        d = filedialog.askdirectory(title="저장할 폴더 고르기")
        if d:
            self.v["folder"].set(d)

    def flash(self, text, color=None):
        self.summary.config(text=text, fg=color or C["warn"])
        self.root.after(3500, lambda: (self.summary.config(fg=C["sub"]), self.refresh_summary()))

    # --- 누끼 부품 ---
    def pick_cut_color(self):
        from tkinter import colorchooser
        c = colorchooser.askcolor(color=self.v["ccolor"].get(), parent=self.root)
        if c and c[1]:
            self.v["ccolor"].set(c[1])

    def get_model(self, then=None):
        """배경 지우기 부품(약 46MB)을 처음 한 번 받는다"""
        if getattr(self, "_dl", False):
            return
        if not messagebox.askyesno(APP, "배경 지우기를 처음 쓰려면 AI 부품(약 46MB)을 한 번 받아야 해요.\n"
                                        "받은 뒤에는 인터넷 없이도 되고, 사진은 PC 밖으로 보내지 않아요.\n\n지금 받을까요?",
                                   parent=self.root):
            return
        self._dl = True
        import cutengine as K

        def prog(got, total):
            self.q.put(("dl", f"배경 지우기 부품 받는 중…  {got / 1e6:.0f}MB" + (f" / {total / 1e6:.0f}MB" if total else "")))

        def work():
            try:
                K.download_model(prog)
                self.q.put(("dl_done", then))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("dl_err", str(ex)))
        threading.Thread(target=work, daemon=True).start()

    # --- 미리보기 ---
    def current_item(self):
        sel = self.tree.selection()
        for i in self.items:
            if sel and i["id"] == sel[0]:
                return i
        return self.items[0] if self.items else None

    def schedule_preview(self):
        if getattr(self, "_pv_job", None):
            self.root.after_cancel(self._pv_job)
        self._pv_job = self.root.after(300, self.make_preview)

    def make_preview(self):
        it = self.current_item()
        self.preview_gen += 1
        gen = self.preview_gen
        if not it or not it["w"]:
            for k in self.pv:
                self.set_preview(k, None, "")
            self.pv["before"]["img"].config(text="")
            return
        self.pv["after"]["info"].config(text="계산 중…")
        opts, path = self.opts(), it["path"]

        def work():
            try:
                src, _ = E.open_image(path)
                src.thumbnail((1400, 1400))
                im, data, fmt, note = E.render(path, opts, self.logo_cache)
                self.q.put(("preview", (gen, it, src, im, len(data), fmt, note)))
            except Exception as ex:
                self.q.put(("preview", (gen, it, None, None, 0, "", str(ex))))
        threading.Thread(target=work, daemon=True).start()

    def show_preview(self, payload):
        gen, it, src, im, n, fmt, note = payload
        if gen != self.preview_gen:
            return
        if src is None:
            self.set_preview("after", None, "미리보기를 만들지 못했어요")
            return
        self.set_preview("before", src, f"{it['w']}×{it['h']}  ·  {E.human(it['size'])}")
        pct = (1 - n / it["size"]) * 100 if it["size"] else 0
        cut = self.v["cut"].get()
        tail = cc.tr(f"  ({pct:.0f}% 줄어요)") if pct >= 1 else (cc.tr("  (원본보다 커요)") if pct < -1 and not cut else "")
        if cut and im.mode == "RGBA":  # 투명한 곳을 바둑판으로 보여 준다
            note = ""
            tile = 12
            bg = Image.new("RGBA", im.size, (236, 236, 236, 255))
            from PIL import ImageDraw
            d = ImageDraw.Draw(bg)
            for yy in range(0, im.height, tile):
                for xx in range((yy // tile) % 2 * tile, im.width, tile * 2):
                    d.rectangle((xx, yy, xx + tile - 1, yy + tile - 1), fill=(200, 200, 200, 255))
            bg.alpha_composite(im)
            im = bg
        self.set_preview("after", im, f"{im.width}×{im.height}  ·  {fmt.upper()} 약 {E.human(n)}{tail}",
                         warn=(pct < -1 and not cut) or bool(note))
        if note:
            self.pv["after"]["info"].config(text=self.pv["after"]["info"]["text"] + "  ·  " + note)

    def set_preview(self, key, im, info, warn=False):
        p = self.pv[key]
        p["pil"] = im
        p["info"].config(text=info, fg=C["warn"] if warn else C["sub"])
        self._fit_preview(key)

    def _fit_preview(self, key):
        p = self.pv[key]
        lb = p["img"]
        if p["pil"] is None:
            lb.config(image="", text="")
            return
        w, h = max(40, lb.winfo_width() - 8), max(40, lb.winfo_height() - 8)
        im = p["pil"].copy()
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        im.thumbnail((w, h), Image.LANCZOS)
        p["photo"] = ImageTk.PhotoImage(im)
        lb.config(image=p["photo"], text="")

    # --- 변환 ---
    def start(self):
        if self.running:
            self.cancel.set()
            self.go.config(text="멈추는 중…")
            return
        if not self.items or not self.go.enabled:
            return
        o = self.opts()
        if o["cutout"]["on"] and not self.demo:
            import cutengine as K
            if not K.model_ready():
                self.get_model(then=self.start)
                return
        if o["watermark"]["on"] and o["watermark"]["kind"] == "image" and not os.path.exists(o["watermark"]["image"] or ""):
            self.flash("워터마크 로고 파일을 골라 주세요")
            return
        self.running = True
        self.cancel.clear()
        self.settings["opts"] = o
        self.settings["preset"] = self.preset.get()
        save_settings(self.settings)
        self.go.config(text="멈추기")
        self.go.restyle(bg=C["surf2"], hover=C["danger"], fg=C["text"])
        self.open_btn.pack_forget()
        for it in self.items:
            it["result"] = None
            self.tree.item(it["id"], values=(os.path.basename(it["path"]), self.tree.set(it["id"], "px"),
                                             self.tree.set(it["id"], "size"), "기다리는 중"), tags=())
        self.refresh_list()
        items = [dict(i) for i in self.items]
        threading.Thread(target=self.worker, args=(items, o), daemon=True).start()
        if not self.demo:
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="convert")
            if o["cutout"]["on"]:
                cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="cutout")

    def worker(self, items, o):
        taken, done = set(), 0
        workers = 1 if o.get("cutout", {}).get("on") else max(1, min(4, (os.cpu_count() or 2) - 1))  # 누끼는 AI가 이미 여러 코어를 씀
        logo = {}

        def one(it):
            if self.cancel.is_set() or not it["w"]:
                return None
            try:
                return E.render(it["path"], o, logo)
            except Exception as ex:
                return ex
        with ThreadPoolExecutor(workers) as ex:
            futs = [ex.submit(one, it) for it in items]
            for idx, (it, fu) in enumerate(zip(items, futs)):
                if self.cancel.is_set():
                    for f in futs:
                        f.cancel()
                    break
                self.q.put(("row", (it["id"], "처리 중…", "")))
                res = fu.result()
                if res is None:
                    self.q.put(("row", (it["id"], "건너뜀 (열 수 없는 파일)" if not it["w"] else "멈춤", "err")))
                    continue
                if isinstance(res, Exception):
                    self.q.put(("row", (it["id"], cc.tr("실패: ") + cc.tr(friendly_error(res)), "err")))
                    continue
                im, data, fmt, note = res
                try:
                    folder = E.out_dir(it["path"], o)
                    os.makedirs(folder, exist_ok=True)
                    dst = E.unique(os.path.join(folder, E.make_name(it["path"], done, o, im.size) + E.OUT_EXT[fmt]), taken)
                    with open(dst, "wb") as f:
                        f.write(data)
                except Exception as e2:
                    self.q.put(("row", (it["id"], f"저장 실패: {str(e2)[:60]}", "err")))
                    continue
                done += 1
                pct = (1 - len(data) / it["size"]) * 100 if it["size"] else 0
                txt = f"{im.width}×{im.height} · {E.human(len(data))}" + (f"  (−{pct:.0f}%)" if pct >= 1 else "")
                if note:
                    txt += f"  · {note}"
                self.q.put(("result", (it["id"], dst, it["size"], len(data), txt, "warn" if note else "ok")))
                self.q.put(("progress", (idx + 1, len(items))))
        self.q.put(("finished", done))

    def finish(self, done):
        self.running = False
        self.go.restyle(bg=C["acc"], hover=C["acc_h"], fg="white")
        res = [i["result"] for i in self.items if i.get("result")]
        before = sum(r["before"] for r in res)
        after = sum(r["after"] for r in res)
        self.refresh_list()
        if res:
            pct = (1 - after / before) * 100 if before else 0
            msg = cc.tr(f"{len(res)}장 완료  ·  {E.human(before)} → {E.human(after)}") + (cc.tr(f"  ({pct:.0f}% 줄었어요)") if pct >= 1 else "")
            if self.cancel.is_set():
                msg = cc.tr("멈췄어요. ") + msg
            self.summary.config(text=msg, fg=C["acc_h"])
            self.open_btn.pack(side="left")
            self.last_output = res[0]["dst"]
            self.root.after(8000, lambda: (self.summary.config(fg=C["sub"])))
        else:
            self.summary.config(text="저장된 사진이 없어요. 목록의 결과 칸을 확인해 주세요.", fg=C["warn"])

    def open_output(self):
        p = getattr(self, "last_output", None)
        if p and os.path.exists(p):
            ui.reveal(p)

    def open_result(self, e):
        iid = self.tree.identify_row(e.y)
        for it in self.items:
            if it["id"] == iid:
                p = (it.get("result") or {}).get("dst") or it["path"]
                if os.path.exists(p):
                    ui.open_path(p)

    # --- 사용자 설정 저장 ---
    def save_custom(self):
        win = tk.Toplevel(self.root)
        win.title("이 설정 저장")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        f = tk.Frame(win, bg=C["bg"])
        f.pack(padx=24, pady=20)
        tk.Label(f, text="이름을 붙여 두면 '어디에 쓰실 건가요?'에 생겨요.", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w")
        name = tk.StringVar(value=f"내 설정 {len(self.settings.get('custom', [])) + 1}")
        e = text_entry(f, name, 28)
        e.pack(fill="x", pady=(10, 4), ipady=4)
        e.select_range(0, "end")
        e.focus_set()
        tk.Label(f, text="지울 때는 카드를 마우스 오른쪽 클릭하세요.", bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w")

        def ok():
            n = name.get().strip()[:14]
            if not n:
                return
            o = self.opts()
            keep = {k: o[k] for k in ("resize", "format", "quality", "target_kb", "strip")}
            self.settings.setdefault("custom", []).append({"name": n, "opts": keep})
            self.settings["custom"] = self.settings["custom"][-6:]
            save_settings(self.settings)
            self.render_presets()
            self.preset.set(f"c{len(self.settings['custom']) - 1}")
            self.refresh_panel()
            win.destroy()
        FlatButton(f, text="저장", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white",
                   font=(FONT, 10, "bold")).pack(anchor="e", pady=(12, 0))
        win.bind("<Return>", lambda ev: ok())
        win.bind("<Escape>", lambda ev: win.destroy())

    def delete_custom(self, pid):
        i = int(pid[1:])
        c = self.settings.get("custom", [])
        if i < len(c) and messagebox.askyesno(APP, f"'{c[i]['name']}' 설정을 지울까요?"):
            c.pop(i)
            save_settings(self.settings)
            self.preset.set("")
            self.render_presets()
            self.refresh_panel()

    # --- 설정 창 ---
    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title(f"{APP} 설정")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        f = tk.Frame(win, bg=C["bg"])
        f.pack(padx=26, pady=22)
        tk.Label(f, text=f"{APP} {VERSION}", bg=C["bg"], fg=C["text"], font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(f, text="사진은 PC 안에서만 처리하고, 원본은 절대 덮어쓰지 않아요.", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 사진 정보는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        cc.i18n.lang_row(f, bg=C["bg"], fg=C["text"], sub=C["sub"], font=(FONT, 10)).pack(anchor="w", pady=(8, 0))
        tk.Label(f, text="제거: Windows 설정 → 앱 → 설치된 앱 → CaretImage → 제거", bg=C["bg"], fg=C["mute"],
                 font=(FONT, 8)).pack(anchor="w", pady=(14, 0))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(16, 0))
        lk = tk.Label(row, text="caretsoft.co.kr  ·  cs@caretbio.com", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(ui.HOME_URL))

        def ok():
            self.settings["telemetry"] = bool(tel.get())
            save_settings(self.settings)
            win.destroy()
        FlatButton(row, text="확인", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=22).pack(side="right")

    # --- 메시지 루프 ---
    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "preview":
                    self.show_preview(val)
                elif kind == "row":
                    iid, text, tag = val
                    if self.tree.exists(iid):
                        self.tree.set(iid, "result", text)
                        self.tree.item(iid, tags=(tag,) if tag else ())
                        if text == "처리 중…":
                            self.tree.see(iid)
                elif kind == "result":
                    iid, dst, before, after, text, tag = val
                    for it in self.items:
                        if it["id"] == iid:
                            it["result"] = {"dst": dst, "before": before, "after": after}
                    if self.tree.exists(iid):
                        self.tree.set(iid, "result", text)
                        self.tree.item(iid, tags=(tag,))
                elif kind == "progress":
                    a, b = val
                    self.summary.config(text=f"변환 중  {a} / {b}", fg=C["text"])
                elif kind == "finished":
                    self.finish(val)
                elif kind == "dl":
                    self.summary.config(text=val, fg=C["text"])
                elif kind == "dl_done":
                    self._dl = False
                    self.flash("배경 지우기 준비 끝 ✓", C["acc_h"])
                    if val:
                        val()
                elif kind == "dl_err":
                    self._dl = False
                    self.flash(val[:120], C["danger"])
                elif kind == "remote":
                    self.render_topbar()
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def close(self):
        if self.running and not messagebox.askyesno(APP, "변환 중이에요. 멈추고 닫을까요?"):
            return
        self.cancel.set()
        self.settings["opts"] = self.opts()
        self.settings["preset"] = self.preset.get()
        save_settings(self.settings)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():

    if "--selftest" in sys.argv:  # 빌드 서버에서 exe가 제대로 도는지 확인 (결과: %TEMP%\caretsoft_selftest.txt)
        import tempfile
        out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
        try:
            from PIL import Image as _I
            src = os.path.join(tempfile.gettempdir(), "ci_selftest.jpg")
            _I.new("RGB", (1200, 800), (18, 184, 134)).save(src)
            E.render(src, E.PRESETS[0]["opts"])
            assert ui.app_mark(ICON, 32).size == (32, 32)
            import onnxruntime as _ort  # 누끼 AI 실행 부품이 함께 들어갔는지
            import cutengine as _K
            assert "CPUExecutionProvider" in _ort.get_available_providers()
            _t = _I.new("RGBA", (200, 100), (0, 0, 0, 0))
            _t.paste((200, 30, 30, 255), (50, 20, 150, 80))
            assert _K.compose(_t, bg="white", fit="square").size == (116, 116)
            r = tk.Tk(); r.withdraw(); r.update(); r.destroy()
            msg = "OK"
        except Exception as ex:  # noqa: BLE001
            import traceback
            msg = "FAIL " + repr(ex) + "\n" + traceback.format_exc()
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"{APP} {VERSION}: {msg}\n")
        sys.exit(0 if msg == "OK" else 1)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--uninstall" in sys.argv:
        ui.uninstall(SPEC)
        return
    need = ui.needs_install(SPEC)
    if need == "launched":
        return
    if need:
        ui.InstallerWindow(SPEC).run()
        return
    if not ui.single_instance(APP):
        ui.send_to_running(APP, [os.path.abspath(a) for a in args])
        return
    App(files=args, demo="--demo" in sys.argv).run()


if __name__ == "__main__":
    main()
