# -*- coding: utf-8 -*-
"""
CaretView 1  -  by caretsoft  (칼렛뷰)
광고 없이 빠른 무료 사진 뷰어 · 간단 편집 · 인쇄

  - 보기: 같은 폴더 사진 넘기기(←/→·휠), 확대·축소(Ctrl+휠), 맞춤·1:1, 전체 화면, 슬라이드쇼, 움짤 재생, 여러 쪽 TIFF
  - 사진 목록: 폴더 썸네일, 정렬, 여러 장 고르기, 오른쪽 클릭 메뉴
  - 고치기: 자르기·크기·회전·뒤집기·색 보정·효과·모자이크·흐림·적목·글자·화살표·네모·원·펜·형광펜·테두리·배경 지우기(누끼), 되돌리기
  - 인쇄: 맞춤·채움·실제 크기·인화 10×15·13×18·증명사진·여권사진·한 장에 여러 장
  - 일괄 변환(형식·크기·이름), GIF 만들기, 이어 붙이기, 바탕화면 지정, 휴지통, 복사, 촬영 정보
  - 사진은 PC 밖으로 나가지 않음. 원본은 묻고 나서만 덮어씀.
"""
import collections
import hashlib
import json
import os
import queue
import random
import sys
import threading
import time
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageDraw, ImageTk

import caretcore as cc
import caretui as ui
import viewengine as V
from caretui import C, FONT, FlatButton

APP = "CaretView"
APP_KO = "칼렛뷰"
VERSION = "1.2.0"
ICON = "banners/caretview_icon.png"
HELP_URL = "https://caretsoft.co.kr/view"
SPEC = ui.AppSpec(APP, VERSION, "사진 보기·간단 편집·인쇄", ICON, sendto=True,
                  tips=["사진을 두 번 누르면 칼렛뷰로 열려요(기본 사진 앱으로 고른 경우).",
                        "←/→ 또는 마우스 휠로 넘기고, Ctrl+휠로 크게 볼 수 있어요."],
                  privacy="사진은 PC 밖으로 전송되지 않아요.")
SWATCHES = ["#ff3b30", "#ffcc00", "#34c759", "#0a84ff", "#ffffff", "#111111"]
BG_COLORS = {"dark": "#0e0f12", "gray": "#3a3d44", "white": "#f4f4f4", "check": "#0e0f12"}


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
def settings_path():
    p = os.path.join(cc.data_dir(), APP)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "settings.json")


DEFAULTS = {"wheel": "nav", "bg": "dark", "fit": "shrink", "slide_sec": 3, "slide_random": False, "quality": 92,
            "sort": "name", "desc": False, "thumb": 150, "ask_overwrite": True, "telemetry": True, "info": False,
            "last_folder": "", "recent": [], "keep_exif": True, "print": {"layout": "fit", "margin": 5, "rotate": True,
                                                                           "caption": False}}


def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        with open(settings_path(), encoding="utf-8") as f:
            d = json.load(f)
        for k, v in d.items():
            if k in s:
                s[k] = v
    except Exception:
        pass
    return s


def save_settings(s):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["bg"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["bg"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def radio(master, text, var, value, command=None, bg=None):
    return tk.Radiobutton(master, text=text, variable=var, value=value, command=command, bg=bg or C["bg"],
                          fg=C["text"], selectcolor=C["surf"], activebackground=bg or C["bg"],
                          activeforeground=C["text"], font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def entry(master, var, width=10):
    return tk.Entry(master, textvariable=var, width=width, bg=C["surf"], fg=C["text"], insertbackground=C["text"],
                    relief="flat", font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"],
                    highlightcolor=C["acc"])


def label(master, text, fg=None, size=9, bold=False, **kw):
    return tk.Label(master, text=text, bg=kw.pop("bg", C["bg"]), fg=fg or C["sub"],
                    font=(FONT, size, "bold" if bold else "normal"), anchor="w", justify="left", **kw)


def slider(master, var, lo, hi, command=None, length=200):
    """ttk 막대 + 값 표시. var는 IntVar(정수로 맞춰 둠)."""
    f = tk.Frame(master, bg=master["bg"])
    val = tk.Label(f, text=str(var.get()), bg=master["bg"], fg=C["text"], font=(FONT, 8), width=4, anchor="e")

    def moved(v):
        n = int(round(float(v)))
        if var.get() != n:
            var.set(n)
        val.config(text=str(n))
        if command:
            command(n)
    sc = ttk.Scale(f, from_=lo, to=hi, orient="horizontal", length=length, style="CV.Horizontal.TScale",
                   value=var.get(), command=moved)
    sc.pack(side="left")
    val.pack(side="left", padx=(4, 0))
    var.trace_add("write", lambda *a: (abs(sc.get() - var.get()) > 0.5 and sc.set(var.get()), val.config(text=str(var.get()))))
    return f


def center(win, root):
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x = root.winfo_rootx() + (root.winfo_width() - w) // 2
    y = root.winfo_rooty() + max(0, (root.winfo_height() - h) // 3)
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


def dialog(root, title):
    win = tk.Toplevel(root)
    win.title(f"{title} · {APP}")
    win.configure(bg=C["bg"])
    win.transient(root)
    win.resizable(False, False)
    f = tk.Frame(win, bg=C["bg"])
    f.pack(padx=22, pady=18, fill="both", expand=True)
    win.bind("<Escape>", lambda e: win.destroy())
    win.after(10, lambda: center(win, root))
    return win, f


def menu(root):
    return tk.Menu(root, tearoff=0, bg=C["panel"], fg=C["text"], activebackground=C["acc"], activeforeground="white",
                   bd=0, font=(FONT, 9))


def checker(w, h, s=10):
    im = Image.new("RGB", (w, h), (60, 62, 68))
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range((y // s % 2) * s, w, s * 2):
            d.rectangle((x, y, x + s - 1, y + s - 1), fill=(84, 87, 94))
    return im


# ---------------------------------------------------------------------------
# 썸네일 캐시 (디스크 + 메모리)
# ---------------------------------------------------------------------------
class Thumbs:
    def __init__(self, size):
        self.size = size
        self.dir = os.path.join(cc.cache_dir(), "caretview_thumbs")
        os.makedirs(self.dir, exist_ok=True)
        self.mem = collections.OrderedDict()  # path -> PIL
        self.pool = ThreadPoolExecutor(3)
        self.pending = set()

    def key(self, path):
        try:
            st = os.stat(path)
        except OSError:
            return None
        h = hashlib.md5(f"{os.path.normcase(path)}|{st.st_mtime_ns}|{st.st_size}|{self.size}".encode("utf-8")).hexdigest()
        return os.path.join(self.dir, h[:2], h + ".jpg")

    def get(self, path):
        im = self.mem.get(path)
        if im is not None:
            self.mem.move_to_end(path)
        return im

    def request(self, path, done):
        if path in self.pending or path in self.mem:
            return
        self.pending.add(path)
        self.pool.submit(self._load, path, done)

    def _load(self, path, done):
        im = None
        k = self.key(path)
        try:
            if k and os.path.exists(k):
                im = Image.open(k)
                im.load()
        except Exception:
            im = None
        if im is None:
            im = V.thumbnail(path, self.size)
            if im is not None and k:
                try:
                    os.makedirs(os.path.dirname(k), exist_ok=True)
                    bg = Image.new("RGB", im.size, (40, 42, 48))
                    bg.paste(im, mask=im.getchannel("A") if im.mode == "RGBA" else None)
                    bg.save(k, "JPEG", quality=82)
                except Exception:
                    pass
        done(path, im)

    def put(self, path, im):
        self.pending.discard(path)
        if im is None:
            return
        self.mem[path] = im
        while len(self.mem) > 600:
            self.mem.popitem(last=False)

    def forget(self, path):
        self.mem.pop(path, None)
        k = self.key(path)
        try:
            if k and os.path.exists(k):
                os.remove(k)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# 본 창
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
        self.q = queue.Queue()
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        self.mode = "browse"
        self.files, self.idx = [], -1
        self.pic, self.work = None, None
        self.cache = collections.OrderedDict()   # path -> Pic
        self.loading = set()
        self.pool = ThreadPoolExecutor(2)
        self.zoom = None          # None = 맞춤, 숫자 = 배율(불러온 그림 기준)
        self.cx = self.cy = 0.0   # 화면 가운데에 보이는 그림 좌표
        self.frame_i, self._anim_job = 0, None
        self.page = 0
        self.edit = False
        self.undo, self.redo = [], []
        self.dirty = False
        self.tool = tk.StringVar(value="crop")
        self.color = "#ff3b30"
        self.width = tk.IntVar(value=6)
        self.text_size = tk.IntVar(value=48)
        self.crop_ratio = tk.StringVar(value="free")
        self.full = False
        self.slide_job = None
        self.thumbs = Thumbs(256)
        self.br_folder = ""
        self.br_items = []        # [(kind, path)]
        self.br_sel = set()
        self.br_anchor = None
        self.br_top = 0
        self._photos = {}
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        self.build()
        ui.fit_window(r, self.P(1240), self.P(820), self.P(900), self.P(600))
        r.protocol("WM_DELETE_WINDOW", self.close)
        self.bind_keys()
        r.after(60, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.on_drop)
            ui.watch_inbox(r, APP, lambda p: (self.handle_args(p), ui.bring_to_front(r)))
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
        r.after(30, lambda: self.handle_args(files or []))

    def _style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("CV.Horizontal.TScale", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["bg"], sliderlength=self.P(14))
        st.map("CV.Horizontal.TScale", background=[("active", C["acc_h"])])
        st.configure("Vertical.TScrollbar", background=C["surf2"], troughcolor=C["bg"], borderwidth=0, arrowcolor=C["sub"],
                     relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"], bordercolor=C["bg"])

    # ------------------------------------------------------------------ 화면 구성
    def build(self):
        r, P = self.root, self.P
        r.grid_columnconfigure(0, weight=1)
        r.grid_rowconfigure(2, weight=1)
        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=0, column=0, sticky="ew", padx=P(12), pady=(P(6), 0))
        self.render_topbar()
        self.tbar = tk.Frame(r, bg=C["bg"])
        self.tbar.grid(row=1, column=0, sticky="ew", padx=P(12), pady=(P(6), P(6)))
        self.stage = tk.Frame(r, bg=C["canvas"])
        self.stage.grid(row=2, column=0, sticky="nsew")
        self.stage.grid_rowconfigure(0, weight=1)
        self.stage.grid_columnconfigure(0, weight=1)
        self.statusbar = tk.Frame(r, bg=C["bg"])
        self.statusbar.grid(row=3, column=0, sticky="ew", padx=P(12), pady=(P(4), 0))
        self.status = label(self.statusbar, "", size=9)
        self.status.pack(side="left")
        self.status_r = label(self.statusbar, "", size=9)
        self.status_r.pack(side="right")
        self.pending_bar = tk.Frame(self.statusbar, bg=C["bg"])
        self.foot = tk.Frame(r, bg=C["bg"])
        self.foot.grid(row=4, column=0, sticky="ew", padx=P(12), pady=(P(6), P(8)))
        self.banner = ui.BannerRow(self.foot, self.remote, height=P(44), gap=P(10))  # 배너 3칸, 전체 화면에선 숨김
        self.banner.pack(anchor="center")

        # 보기 화면
        self.viewer = tk.Frame(self.stage, bg=C["canvas"])
        self.viewer.grid_rowconfigure(0, weight=1)
        self.viewer.grid_columnconfigure(0, weight=1)
        self.cv = tk.Canvas(self.viewer, bg=BG_COLORS.get(self.settings["bg"], C["canvas"]), highlightthickness=0, bd=0)
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.info = tk.Frame(self.viewer, bg=C["panel"], width=P(290))
        self.info.grid_propagate(False)
        self.cv.bind("<Configure>", lambda e: self.render())
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<ButtonPress-3>", self.on_rpress)
        self.cv.bind("<B3-Motion>", self.on_rdrag)
        self.cv.bind("<ButtonRelease-3>", self.on_rrelease)
        self.cv.bind("<Double-Button-1>", lambda e: (not self.edit) and self.toggle_full())
        self.cv.bind("<MouseWheel>", self.on_wheel)
        self.cv.bind("<Button-4>", lambda e: self.on_wheel(e, 120))
        self.cv.bind("<Button-5>", lambda e: self.on_wheel(e, -120))
        self.cv.bind("<Motion>", self.on_motion)

        # 사진 목록 화면
        self.browser = tk.Frame(self.stage, bg=C["bg"])
        self.build_browser()
        self.show_browser()

    def render_topbar(self):
        for w in self.topbar.winfo_children():
            w.destroy()
        upd = self.remote.update_info()
        if upd:
            ub = tk.Frame(self.topbar, bg="#1d3a31", cursor="hand2")
            ub.pack(fill="x", pady=(0, self.P(4)))
            self.upd_label = tk.Label(ub, text=cc.tr(f"새 버전 {upd['latest']}이 나왔어요") +
                                      (f"  ·  {upd['notes']}" if upd.get("notes") else ""), bg="#1d3a31",
                                      fg="#bdf5df", font=(FONT, 9), anchor="w", padx=12, pady=5)
            self.upd_label.pack(side="left", fill="x", expand=True)
            b = tk.Label(ub, text="업데이트", bg=C["acc"], fg="white", font=(FONT, 9, "bold"), padx=12, pady=2)
            b.pack(side="right", padx=8)
            for w in (ub, self.upd_label, b):
                w.bind("<Button-1>", lambda e, u=upd: ui.start_update(
                    self.root, SPEC, u, lambda t: self.upd_label.config(text=t)))
        note = self.remote.notice()
        if note:
            nl = tk.Label(self.topbar, text=cc.tr("공지  ") + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT, 8), anchor="w")
            nl.pack(fill="x")
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.config(cursor="hand2")
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

    def _brand(self, bar):
        P = self.P
        if not hasattr(self, "_mark"):
            self._mark = ImageTk.PhotoImage(ui.app_mark(ICON, P(28)))
        tk.Label(bar, image=self._mark, bg=C["bg"]).pack(side="left")
        nm = tk.Frame(bar, bg=C["bg"])
        nm.pack(side="left", padx=(P(6), P(12)))
        tk.Label(nm, text=APP, bg=C["bg"], fg=C["text"], font=(FONT, 11, "bold")).pack(anchor="w")
        tk.Label(nm, text=APP_KO, bg=C["bg"], fg=C["sub"], font=(FONT, 8)).pack(anchor="w")

    def _btn(self, bar, text, cmd, tip=None, accent=False, side="left", pad=0):
        b = FlatButton(bar, text=text, command=cmd, font=(FONT, 9, "bold" if accent else "normal"), padx=10, pady=5,
                       bg=C["acc"] if accent else None, hover=C["acc_h"] if accent else None,
                       fg="white" if accent else None)
        b.pack(side=side, padx=(pad, self.P(3)))
        if tip:
            ui.tooltip(b, tip)
        return b

    def _sep(self, bar):
        tk.Frame(bar, bg=C["line"], width=1, height=self.P(22)).pack(side="left", padx=self.P(6))

    def build_view_toolbar(self):
        bar = self.tbar
        for w in bar.winfo_children():
            w.destroy()
        self._brand(bar)
        B = self._btn
        B(bar, "사진 목록", self.show_browser, "폴더 사진을 썸네일로 보기 (Ctrl+T)")
        B(bar, "열기", self.open_dialog, "사진 열기 (Ctrl+O)")
        self._sep(bar)
        B(bar, "◀", lambda: self.step(-1), "이전 사진 (←)")
        B(bar, "▶", lambda: self.step(1), "다음 사진 (→)")
        self._sep(bar)
        B(bar, "맞춤", self.zoom_fit, "창에 맞추기 (0)")
        B(bar, "1:1", lambda: self.zoom_to(1.0), "원래 크기 (1)")
        B(bar, "－", lambda: self.zoom_step(1 / 1.25), "작게 (-)")
        B(bar, "＋", lambda: self.zoom_step(1.25), "크게 (+)")
        self._sep(bar)
        B(bar, "⟲", lambda: self.quick_rotate(-90), "왼쪽으로 돌리기 (Ctrl+L)")
        B(bar, "⟳", lambda: self.quick_rotate(90), "오른쪽으로 돌리기 (Ctrl+R)")
        self._sep(bar)
        B(bar, "고치기", self.enter_edit, "자르기·크기·색·글자·모자이크 (Ctrl+E)", accent=True)
        B(bar, "인쇄", self.print_dialog, "인쇄 (Ctrl+P)")
        B(bar, "슬라이드쇼", self.slideshow, "슬라이드쇼 (F5)")
        B(bar, "전체 화면", self.toggle_full, "전체 화면 (F11 · 두 번 클릭)")
        B(bar, "정보", self.toggle_info, "촬영 정보 (I)")
        B(bar, "⋯ 더보기", self.more_menu, "복사·저장·이름 바꾸기·바탕화면·휴지통")
        B(bar, "설정", self.open_settings, side="right")
        B(bar, "사용법", lambda: webbrowser.open(HELP_URL), side="right")

    def build_edit_toolbar(self):
        bar = self.tbar
        for w in bar.winfo_children():
            w.destroy()
        P = self.P
        row1 = tk.Frame(bar, bg=C["bg"])
        row1.pack(fill="x")
        row2 = tk.Frame(bar, bg=C["bg"])
        row2.pack(fill="x", pady=(P(5), 0))
        tk.Label(row1, text="고치기", bg=C["bg"], fg=C["acc"], font=(FONT, 11, "bold")).pack(side="left", padx=(0, P(10)))
        self.tool_btns = {}
        for key, t, tip in (("crop", "자르기", "끌어서 영역을 고른 뒤 [자르기 적용]"), ("mosaic", "모자이크", "끌어서 가리기"),
                            ("blur", "흐림", "끌어서 흐리게"), ("redeye", "적목", "빨간 눈 주위를 끌기"),
                            ("text", "글자", "글자를 넣을 곳을 누르기"), ("arrow", "화살표", ""), ("rect", "네모", ""),
                            ("ellipse", "원", ""), ("pen", "펜", ""), ("highlight", "형광펜", "")):
            b = FlatButton(row1, text=t, command=lambda k=key: self.set_tool(k), font=(FONT, 9), padx=10, pady=5)
            b.pack(side="left", padx=(0, P(3)))
            if tip:
                ui.tooltip(b, tip)
            self.tool_btns[key] = b
        self._sep(row1)
        B = self._btn
        B(row1, "⟲", lambda: self.apply(lambda im: V.rotate(im, -90)), "왼쪽으로 돌리기")
        B(row1, "⟳", lambda: self.apply(lambda im: V.rotate(im, 90)), "오른쪽으로 돌리기")
        B(row1, "좌우", lambda: self.apply(lambda im: V.flip(im, True)), "좌우 뒤집기")
        B(row1, "상하", lambda: self.apply(lambda im: V.flip(im, False)), "상하 뒤집기")
        self.btn_close_edit = B(row1, "닫기", self.leave_edit, side="right")
        B(row1, "다른 이름으로", self.save_as, side="right")
        B(row1, "저장", self.save_over, accent=True, side="right")

        B(row2, "크기", self.resize_dialog, "가로·세로 픽셀 바꾸기")
        B(row2, "색 보정", self.adjust_dialog, "밝기·대비·채도·선명도·감마·색온도")
        B(row2, "효과 ▾", self.effect_menu)
        B(row2, "테두리", self.border_dialog, "액자 테두리")
        B(row2, "배경 지우기", self.cutout_dialog, "AI가 사람·물건만 남기고 배경을 지워요 (누끼)")
        self._sep(row2)
        B(row2, "↶ 되돌리기", self.do_undo, "Ctrl+Z")
        B(row2, "↷ 다시", self.do_redo, "Ctrl+Y")
        self._sep(row2)
        self.opt = tk.Frame(row2, bg=C["bg"])
        self.opt.pack(side="left")
        self.set_tool(self.tool.get())

    def set_tool(self, key):
        self.tool.set(key)
        for k, b in getattr(self, "tool_btns", {}).items():
            on = k == key
            b.restyle(bg=C["acc"] if on else C["surf"], hover=C["acc_h"] if on else C["surf2"], fg="white" if on else C["text"])
        self.cv.delete("sel")
        self.sel = None
        o = getattr(self, "opt", None)
        if not o:
            return
        for w in o.winfo_children():
            w.destroy()
        P = self.P
        if key == "crop":
            label(o, "비율").pack(side="left")
            for v, t in (("free", "자유"), ("1:1", "1:1"), ("4:3", "4:3"), ("3:2", "3:2"), ("16:9", "16:9"), ("3:4", "3:4")):
                radio(o, t, self.crop_ratio, v).pack(side="left", padx=(P(4), 0))
            self._btn(o, "자르기 적용", self.apply_crop, "Enter", accent=True, pad=P(10))
        elif key in ("text", "arrow", "rect", "ellipse", "pen", "highlight"):
            label(o, "색").pack(side="left")
            for c in SWATCHES:
                s = tk.Label(o, bg=c, width=2, cursor="hand2", relief="solid" if c == self.color else "flat", bd=1)
                s.pack(side="left", padx=(P(3), 0), ipady=P(1))
                s.bind("<Button-1>", lambda e, c=c: (setattr(self, "color", c), self.set_tool(key)))
            pick = tk.Label(o, text="…", bg=C["surf"], fg=C["text"], cursor="hand2", width=2)
            pick.pack(side="left", padx=(P(3), P(10)))
            pick.bind("<Button-1>", lambda e: self.pick_color(key))
            if key == "text":
                label(o, "크기").pack(side="left")
                slider(o, self.text_size, 12, 240, length=P(160)).pack(side="left")
            else:
                label(o, "굵기").pack(side="left")
                slider(o, self.width, 1, 40, length=P(140)).pack(side="left")
        elif key in ("mosaic", "blur", "redeye"):
            label(o, "사진 위를 끌어서 영역을 고르면 바로 적용돼요. 잘못하면 Ctrl+Z.").pack(side="left")

    def pick_color(self, key):
        c = colorchooser.askcolor(self.color, parent=self.root)[1]
        if c:
            self.color = c
            self.set_tool(key)

    # ------------------------------------------------------------------ 화면 전환
    def show_browser(self, folder=None):
        if self.edit and not self.leave_edit():
            return
        self.stop_slideshow()
        self.mode = "browse"
        self.viewer.grid_forget()
        self.browser.grid(row=0, column=0, sticky="nsew")
        self.build_browse_toolbar()
        folder = folder or (os.path.dirname(self.files[self.idx]) if self.files and self.idx >= 0 else None) \
            or self.br_folder or self.settings.get("last_folder") or default_pictures()
        if folder != self.br_folder or not self.br_items:
            self.set_folder(folder, select=self.files[self.idx] if self.files and self.idx >= 0 else None)
        else:
            self.br_draw()
        self.update_status()

    def show_viewer(self):
        self.mode = "view"
        self.browser.grid_forget()
        self.viewer.grid(row=0, column=0, sticky="nsew")
        if not self.edit:
            self.build_view_toolbar()
        self.cv.focus_set()

    # ------------------------------------------------------------------ 열기
    def handle_args(self, args):
        flags = {a for a in args if a.startswith("--")}
        paths = [a for a in args if not a.startswith("--")]
        if not paths:
            if self.mode == "browse" and not self.br_items:
                self.show_browser()
            return
        p = os.path.abspath(paths[0])
        if os.path.isdir(p) or "--browse" in flags:
            self.show_browser(p if os.path.isdir(p) else os.path.dirname(p))
            return
        if len(paths) > 1:  # 여러 장을 보내면 그 사진들만 넘겨 본다
            self.files = [os.path.abspath(x) for x in paths if V.is_image(x)]
            self.open_index(0)
        else:
            self.open_file(p)
        if "--edit" in flags:
            self.root.after(200, self.enter_edit)
        elif "--print" in flags:
            self.root.after(300, self.print_dialog)

    def on_drop(self, paths):
        self.handle_args(paths)

    def open_dialog(self):
        exts = " ".join("*" + e for e in sorted(V.ALL_EXT))
        p = filedialog.askopenfilenames(parent=self.root, title="사진 열기", initialdir=self.br_folder or None,
                                        filetypes=[("사진", exts), ("모든 파일", "*.*")])
        if p:
            self.handle_args(list(p))

    def open_file(self, path):
        folder = os.path.dirname(path)
        _, files = V.list_folder(folder, self.settings["sort"], self.settings["desc"])
        if not any(os.path.normcase(f) == os.path.normcase(path) for f in files):
            files.append(path)
        self.files = files
        i = next(i for i, f in enumerate(files) if os.path.normcase(f) == os.path.normcase(path))
        self.remember_folder(folder)
        self.open_index(i)

    def remember_folder(self, folder):
        self.settings["last_folder"] = folder
        rec = [f for f in self.settings.get("recent", []) if os.path.normcase(f) != os.path.normcase(folder)]
        self.settings["recent"] = [folder] + rec[:7]

    def open_index(self, i):
        if not self.files:
            return
        if self.dirty and not self.ask_discard():
            return
        self.idx = max(0, min(i, len(self.files) - 1))
        self.page = 0
        self.zoom = None
        self.dirty = False
        self.work = None
        self.undo, self.redo = [], []
        self.hide_pending()
        self.show_viewer()
        path = self.files[self.idx]
        pic = self.cache.get(path)
        if pic:
            self.cache.move_to_end(path)
            self.set_pic(pic)
        else:
            self.pic = None
            self.cv.delete("all")
            self.cv.create_text(max(200, self.cv.winfo_width()) // 2, max(200, self.cv.winfo_height()) // 2, text="불러오는 중…",
                                fill=C["mute"], font=(FONT, 11), tags="msg")
            self.update_status()
            self.load_async(path, show=True)
        self.preload()

    def draft_size(self):
        return (self.root.winfo_screenwidth(), self.root.winfo_screenheight())

    def load_async(self, path, show=False, page=0, full=False):
        key = (path, page, full)
        if key in self.loading:
            return
        self.loading.add(key)

        def work():
            try:
                pic = V.open_pic(path, draft=None if full else self.draft_size(), page=page)
                pic.full = full or pic.image.size[0] >= pic.orig_size[0] or pic.fmt in ("RAW", "SVG")
                self.q.put(("pic", (path, pic, show, page)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("picerr", (path, ex, show)))
            finally:
                self.loading.discard(key)
        self.pool.submit(work)

    def preload(self):
        for d in (1, -1, 2):
            j = self.idx + d
            if 0 <= j < len(self.files) and self.files[j] not in self.cache:
                self.load_async(self.files[j])

    def got_pic(self, path, pic, show, page):
        if page == 0:
            self.cache[path] = pic
            self.cache.move_to_end(path)
            while len(self.cache) > 6:
                self.cache.popitem(last=False)
        if show and self.files and self.idx >= 0 and self.files[self.idx] == path and page == self.page:
            keep = self.zoom is not None and self.pic is not None and self.pic.path == path
            old_w = self.cur_image().width if keep and self.cur_image() else None
            self.set_pic(pic)
            if keep and old_w:  # 원본 크기로 바꿔 불러왔을 때 배율·위치를 그대로
                k = pic.image.width / old_w
                self.zoom, self.cx, self.cy = self.zoom / k, self.cx * k, self.cy * k
                self.render()
            if getattr(self, "_after_full", None):
                f, self._after_full = self._after_full, None
                f()

    def set_pic(self, pic):
        self.pic = pic
        self.work = None
        self.frame_i = 0
        self._scaled = None
        self.stop_anim()
        if self.zoom is None:
            im = self.cur_image()
            self.cx, self.cy = im.width / 2, im.height / 2
        self.render()
        self.update_status()
        if self.settings.get("info"):
            self.fill_info()
        if pic.animated and not self.edit:
            self.play_anim()

    def ensure_full(self, then):
        """편집·확대 전에 원본 크기 그림이 필요하면 불러온 뒤 then()"""
        if not self.pic or getattr(self.pic, "full", True):
            then()
            return
        self._after_full = then
        self.status.config(text="원본 크기로 불러오는 중…")
        self.load_async(self.pic.path, show=True, page=self.page, full=True)

    def cur_image(self):
        if self.work is not None:
            return self.work
        if not self.pic:
            return None
        if self.pic.animated and not self.edit:
            return self.pic.frames[self.frame_i % len(self.pic.frames)][0]
        return self.pic.image

    # ------------------------------------------------------------------ 그리기
    def fit_zoom(self, im=None):
        im = im or self.cur_image()
        cw, ch = max(1, self.cv.winfo_width()), max(1, self.cv.winfo_height())
        z = min(cw / im.width, ch / im.height)
        if self.settings.get("fit") == "shrink" and not self.full and self.pic:
            z = min(z, self.pic.orig_size[0] / im.width if self.work is None else 1.0)  # 원본보다 키우지 않음
        return z

    def z(self):
        return self.zoom if self.zoom is not None else self.fit_zoom()

    def render(self):
        cv = self.cv
        im = self.cur_image() if self.mode == "view" or self.edit else None
        if im is None:
            return
        cw, ch = cv.winfo_width(), cv.winfo_height()
        if cw < 10 or ch < 10:
            return
        z = self.z()
        W, H = im.width * z, im.height * z
        if W <= cw:
            self.cx = im.width / 2
        else:
            self.cx = min(max(self.cx, cw / 2 / z), im.width - cw / 2 / z)
        if H <= ch:
            self.cy = im.height / 2
        else:
            self.cy = min(max(self.cy, ch / 2 / z), im.height - ch / 2 / z)
        ox, oy = cw / 2 - self.cx * z, ch / 2 - self.cy * z
        self.map = (ox, oy, z)
        x0, y0 = max(0, -ox / z), max(0, -oy / z)
        x1, y1 = min(im.width, (cw - ox) / z), min(im.height, (ch - oy) / z)
        key = (id(im), round(z, 5), round(x0), round(y0), round(x1), round(y1), cw, ch, self.settings["bg"])
        if getattr(self, "_scaled", None) and self._scaled[0] == key:
            photo = self._scaled[1]
        else:
            reg = im.crop((int(x0), int(y0), int(x1 + 0.999), int(y1 + 0.999)))
            dw, dh = max(1, round(reg.width * z)), max(1, round(reg.height * z))
            if z < 1:
                out = reg.resize((dw, dh), Image.BILINEAR, reducing_gap=2.0)
            elif z <= 3:
                out = reg.resize((dw, dh), Image.BICUBIC)
            else:
                out = reg.resize((dw, dh), Image.NEAREST)
            if out.mode == "RGBA":
                if self.settings["bg"] == "check":
                    base = checker(dw, dh)
                else:
                    base = Image.new("RGB", (dw, dh), BG_COLORS.get(self.settings["bg"], "#0e0f12"))
                base.paste(out, mask=out.getchannel("A"))
                out = base
            photo = ImageTk.PhotoImage(out)
            self._scaled = (key, photo)
        cv.delete("img", "msg")
        cv.create_image(ox + int(x0) * z, oy + int(y0) * z, image=photo, anchor="nw", tags="img")
        cv.tag_lower("img")
        if self.edit and getattr(self, "sel", None):
            self.draw_sel()
        self.update_zoom_label()

    def update_zoom_label(self):
        if self.mode != "view" or not self.pic:
            return
        im = self.cur_image()
        pct = self.z() * im.width / max(1, self.pic.orig_size[0]) * 100
        self.status_r.config(text=f"{pct:.0f}%" + (cc.tr("  ·  맞춤") if self.zoom is None else ""))

    def update_status(self):
        if self.mode == "browse":
            n_img = sum(1 for k, _ in self.br_items if k == "file")
            s = f"{self.br_folder}   ·   사진 {n_img}장"
            if self.br_sel:
                s += f"   ·   {len(self.br_sel)}장 고름"
            self.status.config(text=s)
            self.status_r.config(text="")
            return
        if not self.files or self.idx < 0:
            self.status.config(text="")
            return
        p = self.files[self.idx]
        t = f"{os.path.basename(p)}   ·   {self.idx + 1} / {len(self.files)}"
        if self.pic and self.pic.path == p:
            w, h = self.pic.orig_size
            t += f"   ·   {w}×{h}   ·   {V.human(safe_size(p))}   ·   {self.pic.fmt}"
            if self.pic.pages > 1:
                t += f"   ·   {self.page + 1}/{self.pic.pages}쪽 (PgUp/PgDn)"
            if self.pic.animated:
                t += f"   ·   움짤 {len(self.pic.frames)}장"
        if self.dirty:
            t += "   ·   고친 내용 저장 안 됨"
        self.status.config(text=t)
        self.root.title(f"{os.path.basename(p)} - {APP}")
        self.update_zoom_label()

    # 움짤
    def play_anim(self):
        self.stop_anim()
        if not self.pic or not self.pic.animated or self.edit or self.mode != "view":
            return
        d = self.pic.frames[self.frame_i % len(self.pic.frames)][1] or 100

        def nxt():
            self.frame_i = (self.frame_i + 1) % len(self.pic.frames)
            self._scaled = None
            self.render()
            self.play_anim()
        self._anim_job = self.root.after(d, nxt)

    def stop_anim(self):
        if self._anim_job:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None

    # ------------------------------------------------------------------ 확대·이동
    def zoom_fit(self):
        self.zoom = None
        self.render()

    def zoom_to(self, z_orig, at=None):
        """z_orig: 원본 기준 배율"""
        if not self.pic:
            return

        def go():
            im = self.cur_image()
            z = z_orig * self.pic.orig_size[0] / im.width
            z = max(0.02, min(z, 40))
            if at:
                ox, oy, oz = self.map
                ix, iy = (at[0] - ox) / oz, (at[1] - oy) / oz
                cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
                self.cx, self.cy = ix - (at[0] - cw / 2) / z, iy - (at[1] - ch / 2) / z
            self.zoom = z
            self.render()
        if z_orig * self.pic.orig_size[0] > self.cur_image().width * 1.01:
            self.ensure_full(go)
        else:
            go()

    def zoom_step(self, k, at=None):
        if not self.pic:
            return
        im = self.cur_image()
        cur = self.z() * im.width / self.pic.orig_size[0]
        self.zoom_to(cur * k, at)

    def on_wheel(self, e, delta=None):
        d = delta if delta is not None else e.delta
        ctrl = bool(e.state & 0x0004)
        if self.mode != "view":
            return
        if ctrl or self.edit or self.settings.get("wheel") == "zoom":
            self.zoom_step(1.15 if d > 0 else 1 / 1.15, (e.x, e.y))
        else:
            self.step(-1 if d > 0 else 1)

    def on_rpress(self, e):
        self._pan = (e.x, e.y, self.cx, self.cy, False)

    def on_rdrag(self, e):
        if getattr(self, "_pan", None):
            x, y, cx, cy, _ = self._pan
            z = self.z()
            self.cx, self.cy = cx - (e.x - x) / z, cy - (e.y - y) / z
            self._pan = (x, y, cx, cy, True)
            self.render()

    def on_rrelease(self, e):
        moved = getattr(self, "_pan", (0, 0, 0, 0, False))[4]
        self._pan = None
        if not moved and not self.edit and self.mode == "view":
            self.context_menu(e)

    def on_press(self, e):
        if self.edit:
            return self.edit_press(e)
        self._pan = (e.x, e.y, self.cx, self.cy, False)
        self.cv.config(cursor="fleur")

    def on_drag(self, e):
        if self.edit:
            return self.edit_drag(e)
        self.on_rdrag(e)

    def on_release(self, e):
        if self.edit:
            return self.edit_release(e)
        self._pan = None
        self.cv.config(cursor="")

    def on_motion(self, e):
        if self.full and not self.slide_job:
            pass

    # ------------------------------------------------------------------ 넘기기
    def step(self, d):
        if self.mode != "view" or not self.files:
            return
        if self.pic and self.pic.pages > 1 and False:
            return
        n = len(self.files)
        j = self.idx + d
        if j < 0 or j >= n:
            self.flash("처음 사진이에요" if j < 0 else "마지막 사진이에요")
            return
        self.open_index(j)

    def page_step(self, d):
        if self.pic and self.pic.pages > 1:
            p = max(0, min(self.page + d, self.pic.pages - 1))
            if p != self.page:
                self.page = p
                self.load_async(self.pic.path, show=True, page=p)
                return True
        return False

    def flash(self, text):
        cv = self.cv
        cv.delete("flash")
        x, y = cv.winfo_width() // 2, cv.winfo_height() - self.P(40)
        t = cv.create_text(x, y, text=text, fill="white", font=(FONT, 10, "bold"), tags="flash")
        b = cv.bbox(t)
        if b:
            cv.create_rectangle(b[0] - 12, b[1] - 6, b[2] + 12, b[3] + 6, fill="#000000", outline="", stipple="gray50",
                                tags="flash")
            cv.tag_raise(t)
        self.root.after(1200, lambda: cv.delete("flash"))

    # ------------------------------------------------------------------ 보기 화면에서 바로 돌리기
    def quick_rotate(self, deg):
        if not self.pic or self.mode != "view":
            return
        if self.pic.animated:
            self.flash("움직이는 사진은 돌릴 수 없어요")
            return

        def go():
            base = self.work if self.work is not None else self.pic.image
            self.work = V.rotate(base, deg)
            self.dirty = True
            self._scaled = None
            self.zoom = None
            self.render()
            self.update_status()
            self.show_pending()
        self.ensure_full(go)

    def show_pending(self):
        b = self.pending_bar
        for w in b.winfo_children():
            w.destroy()
        label(b, "돌린 사진을 ", fg=C["warn"]).pack(side="left")
        FlatButton(b, text="저장", command=self.save_over, font=(FONT, 8, "bold"), padx=8, pady=2, bg=C["acc"],
                   hover=C["acc_h"], fg="white").pack(side="left")
        FlatButton(b, text="다른 이름으로", command=self.save_as, font=(FONT, 8), padx=8, pady=2).pack(side="left", padx=3)
        FlatButton(b, text="원래대로", command=self.revert, font=(FONT, 8), padx=8, pady=2).pack(side="left")
        b.pack(side="right", padx=(0, self.P(12)))

    def hide_pending(self):
        self.pending_bar.pack_forget()

    def revert(self):
        self.work = None
        self.dirty = False
        self.undo, self.redo = [], []
        self._scaled = None
        self.hide_pending()
        self.render()
        self.update_status()

    def ask_discard(self):
        r = messagebox.askyesnocancel(APP, "고친 내용을 저장할까요?\n\n[예] 저장  ·  [아니요] 버리기  ·  [취소] 그대로 있기",
                                      parent=self.root)
        if r is None:
            return False
        if r:
            return self.save_over()
        self.revert()
        return True

    # ------------------------------------------------------------------ 고치기
    def enter_edit(self):
        if self.mode == "browse":
            sel = self.br_selected_files()
            if sel:
                self.files, self.idx = self.br_files(), self.br_files().index(sel[0])
                self.open_index(self.idx)
            else:
                return
        if not self.pic:
            return
        if self.pic.fmt == "SVG":
            messagebox.showinfo(APP, "SVG는 그림 그대로 고칠 수 없어요. 고친 뒤 PNG 등으로 저장돼요.", parent=self.root)

        def go():
            self.stop_anim()
            if self.pic.animated:
                self.flash("움직이는 사진은 첫 장만 고쳐요")
            self.edit = True
            if self.work is None:
                self.work = self.pic.frames[0][0].copy()
            self.build_edit_toolbar()
            self.zoom = None
            self._scaled = None
            self.render()
            self.update_status()
        self.ensure_full(go)

    def leave_edit(self):
        if self.dirty and not self.ask_discard():
            return False
        self.edit = False
        self.cv.delete("sel")
        self.sel = None
        self.build_view_toolbar()
        self.hide_pending()
        self._scaled = None
        self.render()
        if self.pic and self.pic.animated:
            self.play_anim()
        return True

    def push_undo(self):
        self.undo.append(self.work)
        self.undo = self.undo[-25:]
        self.redo = []

    def apply(self, fn, busy=False):
        if self.work is None:
            if not self.pic:
                return
            self.work = self.pic.image.copy()
        prev = self.work
        if busy:
            self.root.config(cursor="watch")
            self.root.update_idletasks()
        try:
            out = fn(self.work)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, f"적용하지 못했어요: {ex}", parent=self.root)
            return
        finally:
            self.root.config(cursor="")
        self.undo.append(prev)
        self.undo = self.undo[-25:]
        self.redo = []
        self.work = out
        self.dirty = True
        self._scaled = None
        if out.size != prev.size:
            self.zoom = None
        self.render()
        self.update_status()

    def do_undo(self):
        if self.undo:
            self.redo.append(self.work)
            self.work = self.undo.pop()
            self.dirty = bool(self.undo)
            self._scaled = None
            self.render()
            self.update_status()

    def do_redo(self):
        if self.redo:
            self.undo.append(self.work)
            self.work = self.redo.pop()
            self.dirty = True
            self._scaled = None
            self.render()
            self.update_status()

    def to_img(self, x, y):
        ox, oy, z = self.map
        im = self.cur_image()
        return (min(max((x - ox) / z, 0), im.width), min(max((y - oy) / z, 0), im.height))

    def to_cv(self, x, y):
        ox, oy, z = self.map
        return ox + x * z, oy + y * z

    def edit_press(self, e):
        t = self.tool.get()
        p = self.to_img(e.x, e.y)
        if t == "text":
            self.text_dialog(p)
            return
        self._drag = [p]
        self.sel = None
        self.cv.delete("sel")

    def edit_drag(self, e):
        if not getattr(self, "_drag", None):
            return
        t = self.tool.get()
        p = self.to_img(e.x, e.y)
        if t == "crop" and self.crop_ratio.get() != "free":
            a, b = (float(v) for v in self.crop_ratio.get().split(":"))
            x0, y0 = self._drag[0]
            w, h = p[0] - x0, p[1] - y0
            if abs(w) / a > abs(h) / b:
                h = (abs(w) / a * b) * (1 if h >= 0 else -1)
            else:
                w = (abs(h) / b * a) * (1 if w >= 0 else -1)
            p = (x0 + w, y0 + h)
        if t in ("pen", "highlight"):
            self._drag.append(p)
        else:
            self._drag = [self._drag[0], p]
        self.sel = (t, list(self._drag))
        self.draw_sel()

    def draw_sel(self):
        cv = self.cv
        cv.delete("sel")
        if not self.sel:
            return
        t, pts = self.sel
        cp = [self.to_cv(*p) for p in pts]
        col = self.color
        w = max(1, self.width.get() * self.map[2])
        if t in ("crop", "mosaic", "blur", "redeye"):
            (x0, y0), (x1, y1) = cp[0], cp[-1]
            if t == "crop":
                ox, oy, z = self.map
                im = self.cur_image()
                ax0, ay0, ax1, ay1 = ox, oy, ox + im.width * z, oy + im.height * z
                l, r_ = sorted((x0, x1))
                tp, b = sorted((y0, y1))
                for rect in ((ax0, ay0, ax1, tp), (ax0, b, ax1, ay1), (ax0, tp, l, b), (r_, tp, ax1, b)):
                    cv.create_rectangle(*rect, fill="#000000", stipple="gray50", outline="", tags="sel")
                ix0, iy0 = pts[0]
                ix1, iy1 = pts[-1]
                cv.create_text(r_, b + 12, text=f"{abs(int(ix1 - ix0))}×{abs(int(iy1 - iy0))}", fill="white", anchor="ne",
                               font=(FONT, 9, "bold"), tags="sel")
            cv.create_rectangle(x0, y0, x1, y1, outline="white", dash=(4, 3), width=1, tags="sel")
        elif t == "arrow" or t == "line":
            cv.create_line(*cp[0], *cp[-1], fill=col, width=w, arrow="last" if t == "arrow" else None,
                           arrowshape=(w * 4, w * 4.5, w * 1.6), tags="sel")
        elif t == "rect":
            cv.create_rectangle(*cp[0], *cp[-1], outline=col, width=w, tags="sel")
        elif t == "ellipse":
            cv.create_oval(*cp[0], *cp[-1], outline=col, width=w, tags="sel")
        elif t in ("pen", "highlight") and len(cp) > 1:
            cv.create_line(*[c for p in cp for c in p], fill=col, width=w * (3 if t == "highlight" else 1),
                           stipple="gray50" if t == "highlight" else "", capstyle="round", smooth=True, tags="sel")

    def edit_release(self, e):
        if not getattr(self, "_drag", None):
            return
        t = self.tool.get()
        pts = self._drag
        self._drag = None
        if len(pts) < 2:
            return
        box = (pts[0][0], pts[0][1], pts[-1][0], pts[-1][1])
        w = self.width.get()
        if t == "crop":
            return  # [자르기 적용]이나 Enter로
        self.cv.delete("sel")
        self.sel = None
        if t == "mosaic":
            self.apply(lambda im: V.mosaic(im, box))
        elif t == "blur":
            self.apply(lambda im: V.blur_region(im, box))
        elif t == "redeye":
            self.apply(lambda im: V.redeye(im, box))
        elif t in ("arrow", "rect", "ellipse", "pen", "highlight"):
            c = self.color
            self.apply(lambda im: V.draw_shape(im, t, [(int(x), int(y)) for x, y in pts], c, w))

    def apply_crop(self):
        if not self.sel or self.sel[0] != "crop":
            self.flash("사진 위를 끌어서 자를 영역을 먼저 고르세요")
            return
        (x0, y0), (x1, y1) = self.sel[1][0], self.sel[1][-1]
        if abs(x1 - x0) < 4 or abs(y1 - y0) < 4:
            return
        box = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        self.cv.delete("sel")
        self.sel = None
        self.apply(lambda im: V.crop(im, box))

    def text_dialog(self, pos):
        win, f = dialog(self.root, "글자 넣기")
        label(f, "넣을 글자 (여러 줄 가능)").pack(anchor="w")
        tx = tk.Text(f, width=34, height=4, bg=C["surf"], fg=C["text"], insertbackground=C["text"], relief="flat",
                     font=(FONT, 11), highlightthickness=1, highlightbackground=C["line"])
        tx.pack(fill="x", pady=(4, 8))
        tx.focus_set()
        bg = tk.BooleanVar(value=False)
        ol = tk.BooleanVar(value=True)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x")
        check(row, "검은 바탕 깔기", bg).pack(side="left")
        check(row, "테두리", ol).pack(side="left", padx=10)
        label(f, f"크기 {self.text_size.get()} · 색은 위 막대에서 고르세요", fg=C["mute"], size=8).pack(anchor="w", pady=(6, 0))

        def ok():
            s = tx.get("1.0", "end").strip()
            win.destroy()
            if s:
                size, col = self.text_size.get(), self.color
                self.apply(lambda im: V.draw_text(im, (int(pos[0]), int(pos[1])), s, col, size, ol.get(), bg.get()))
        FlatButton(f, text="넣기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(12, 0))
        win.bind("<Control-Return>", lambda e: ok())

    def resize_dialog(self):
        im = self.cur_image()
        if im is None:
            return
        win, f = dialog(self.root, "크기")
        label(f, f"지금 {im.width} × {im.height} 픽셀", fg=C["text"], bold=True).pack(anchor="w")
        wv, hv = tk.StringVar(value=str(im.width)), tk.StringVar(value=str(im.height))
        keep = tk.BooleanVar(value=True)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(10, 4))
        label(row, "가로").pack(side="left")
        ew = entry(row, wv, 7)
        ew.pack(side="left", padx=(4, 12))
        label(row, "세로").pack(side="left")
        eh = entry(row, hv, 7)
        eh.pack(side="left", padx=4)
        check(f, "비율 유지", keep).pack(anchor="w")
        lock = {"busy": False}

        def sync(src):
            if lock["busy"] or not keep.get():
                return
            lock["busy"] = True
            try:
                if src == "w":
                    hv.set(str(max(1, round(int(wv.get()) * im.height / im.width))))
                else:
                    wv.set(str(max(1, round(int(hv.get()) * im.width / im.height))))
            except ValueError:
                pass
            lock["busy"] = False
        wv.trace_add("write", lambda *a: sync("w"))
        hv.trace_add("write", lambda *a: sync("h"))
        pr = tk.Frame(f, bg=C["bg"])
        pr.pack(anchor="w", pady=(8, 0))
        for pct in (25, 50, 75):
            FlatButton(pr, text=f"{pct}%", command=lambda p=pct: wv.set(str(max(1, im.width * p // 100))),
                       font=(FONT, 9), padx=10, pady=4).pack(side="left", padx=(0, 4))
        for long in (800, 1280, 1920):
            FlatButton(pr, text=f"긴 변 {long}", font=(FONT, 9), padx=10, pady=4,
                       command=lambda L=long: (wv.set(str(L)) if im.width >= im.height else hv.set(str(L)))).pack(side="left", padx=(0, 4))

        def ok():
            try:
                w_, h_ = int(wv.get()), int(hv.get())
            except ValueError:
                return
            if not (1 <= w_ <= 30000 and 1 <= h_ <= 30000):
                return
            win.destroy()
            self.apply(lambda x: V.resize(x, w_, h_), busy=True)
        FlatButton(f, text="바꾸기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(14, 0))
        win.bind("<Return>", lambda e: ok())

    def adjust_dialog(self):
        im = self.cur_image()
        if im is None:
            return
        win, f = dialog(self.root, "색 보정")
        vars_ = {}
        small = im.copy()
        small.thumbnail((1400, 1400))
        names = (("bright", "밝기"), ("contrast", "대비"), ("saturation", "채도"), ("sharp", "선명도"), ("gamma", "감마(어두운 곳)"),
                 ("warmth", "색온도(따뜻하게)"))
        state = {"job": None}

        def preview(*_):
            if state["job"]:
                self.root.after_cancel(state["job"])

            def run():
                kw = {k: v.get() for k, v in vars_.items()}
                self._preview_work = V.adjust(small, **kw)
                self._scaled = None
                self.render_preview()
            state["job"] = self.root.after(60, run)
        for k, t in names:
            row = tk.Frame(f, bg=C["bg"])
            row.pack(fill="x")
            label(row, t, width=14).pack(side="left")
            vars_[k] = tk.IntVar(value=0)
            slider(row, vars_[k], -100, 100, command=preview, length=self.P(240)).pack(side="left")
        br = tk.Frame(f, bg=C["bg"])
        br.pack(fill="x", pady=(12, 0))

        def reset():
            for v in vars_.values():
                v.set(0)
            preview()

        def done(apply_):
            kw = {k: v.get() for k, v in vars_.items()}
            self._preview_work = None
            win.destroy()
            self._scaled = None
            if apply_ and any(kw.values()):
                self.apply(lambda x: V.adjust(x, **kw), busy=True)
            else:
                self.render()
        FlatButton(br, text="처음대로", command=reset, font=(FONT, 9)).pack(side="left")
        FlatButton(br, text="적용", command=lambda: done(True), bg=C["acc"], hover=C["acc_h"], fg="white",
                   font=(FONT, 10, "bold"), padx=20).pack(side="right")
        FlatButton(br, text="취소", command=lambda: done(False), font=(FONT, 9)).pack(side="right", padx=6)
        win.protocol("WM_DELETE_WINDOW", lambda: done(False))

    def render_preview(self):
        """색 보정 미리보기: 작은 그림을 맞춤 크기로"""
        pw = getattr(self, "_preview_work", None)
        if pw is None:
            return
        cv = self.cv
        cw, ch = cv.winfo_width(), cv.winfo_height()
        z = min(cw / pw.width, ch / pw.height, 1.0 if pw.width < cw else 99)
        out = pw.resize((max(1, int(pw.width * z)), max(1, int(pw.height * z))), Image.BILINEAR)
        if out.mode == "RGBA":
            b = Image.new("RGB", out.size, BG_COLORS.get(self.settings["bg"]))
            b.paste(out, mask=out.getchannel("A"))
            out = b
        self._pv_photo = ImageTk.PhotoImage(out)
        cv.delete("img")
        cv.create_image(cw // 2, ch // 2, image=self._pv_photo, tags="img")

    def effect_menu(self):
        m = menu(self.root)
        for k, t in V.EFFECTS:
            m.add_command(label=t, command=lambda k=k: self.apply(lambda im: V.effect(im, k), busy=True))
        x, y = self.root.winfo_pointerxy()
        m.tk_popup(x, y)

    def border_dialog(self):
        win, f = dialog(self.root, "테두리")
        px, rad = tk.IntVar(value=30), tk.IntVar(value=0)
        col = {"c": "#ffffff"}
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x")
        label(row, "두께(px)", width=10).pack(side="left")
        slider(row, px, 2, 300, length=self.P(220)).pack(side="left")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x")
        label(row, "둥근 모서리", width=10).pack(side="left")
        slider(row, rad, 0, 200, length=self.P(220)).pack(side="left")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(6, 0))
        label(row, "색", width=10).pack(side="left")
        sw = {}
        for c in ("#ffffff", "#111111", "#f4efe6", "#12b886"):
            s = tk.Label(row, bg=c, width=3, cursor="hand2", relief="solid" if c == col["c"] else "flat", bd=1)
            s.pack(side="left", padx=2)
            sw[c] = s

            def pick(e, c=c):
                col["c"] = c
                for k, w in sw.items():
                    w.config(relief="solid" if k == c else "flat")
            s.bind("<Button-1>", pick)

        def ok():
            win.destroy()
            p, r_, c = px.get(), rad.get(), col["c"]
            self.apply(lambda im: V.border(im, p, c, r_), busy=True)
        FlatButton(f, text="넣기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(12, 0))

    # ------------------------------------------------------------------ 배경 지우기 (누끼)
    def cutout_dialog(self):
        im = self.cur_image()
        if im is None:
            return
        if getattr(self, "_cut_busy", False):
            self.flash("배경을 지우는 중이에요. 잠시만 기다려 주세요")
            return
        try:
            import cutengine  # noqa: F401
            import onnxruntime  # noqa: F401
        except Exception:  # noqa: BLE001
            messagebox.showinfo(APP, "이 버전에는 배경 지우기 부품이 들어 있지 않아요. 새 버전으로 업데이트해 주세요.",
                                parent=self.root)
            return
        win, f = dialog(self.root, "배경 지우기")
        label(f, "AI가 사람·물건을 찾아 배경을 지워요.", fg=C["text"], bold=True).pack(anchor="w")
        label(f, "사진은 PC 밖으로 보내지 않아요. 잘못되면 Ctrl+Z로 되돌릴 수 있어요.", fg=C["mute"], size=8).pack(anchor="w", pady=(2, 10))
        bg = tk.StringVar(value=self.settings.get("cut_bg", "transparent"))
        col = {"c": self.settings.get("cut_color", "#ffffff")}
        label(f, "배경").pack(anchor="w")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(2, 8))
        radio(row, "투명 (PNG로 저장)", bg, "transparent").pack(side="left")
        radio(row, "흰색", bg, "white").pack(side="left", padx=(10, 0))
        radio(row, "색", bg, "color").pack(side="left", padx=(10, 0))
        sw = tk.Label(row, bg=col["c"], width=2, cursor="hand2", relief="solid", bd=1)
        sw.pack(side="left", padx=(4, 0), ipady=1)

        def pick(e=None):
            c = colorchooser.askcolor(col["c"], parent=win)[1]
            if c:
                col["c"] = c
                sw.config(bg=c)
                bg.set("color")
        sw.bind("<Button-1>", pick)
        fit = tk.BooleanVar(value=self.settings.get("cut_fit", False))
        check(f, "피사체에 맞춰 자르기 (여백 조금 남김)", fit).pack(anchor="w")

        def ok():
            win.destroy()
            self.settings["cut_bg"], self.settings["cut_color"], self.settings["cut_fit"] = bg.get(), col["c"], fit.get()
            save_settings(self.settings)
            self.run_cutout(bg.get(), col["c"], "subject" if fit.get() else "none")
        FlatButton(f, text="배경 지우기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(14, 0))
        win.bind("<Return>", lambda e: ok())

    def run_cutout(self, bg, color, fit):
        import cutengine as K
        if not K.model_ready():
            if not messagebox.askyesno(APP, "배경 지우기를 처음 쓰려면 AI 부품(약 46MB)을 한 번 받아야 해요.\n"
                                            "받은 뒤에는 인터넷 없이도 되고, 사진은 PC 밖으로 보내지 않아요.\n\n지금 받을까요?",
                                       parent=self.root):
                return
            self._cut_busy = True

            def prog(got, total):
                self.q.put(("call", lambda: self.flash(f"배경 지우기 부품 받는 중…  {got / 1e6:.0f}MB")))

            def dl():
                try:
                    K.download_model(prog)
                except Exception as ex:  # noqa: BLE001
                    self.q.put(("call", lambda ex=ex: (setattr(self, "_cut_busy", False),
                                                       messagebox.showerror(APP, str(ex), parent=self.root))))
                    return
                self.q.put(("call", lambda: (setattr(self, "_cut_busy", False), self.run_cutout(bg, color, fit))))
            threading.Thread(target=dl, daemon=True).start()
            return
        src = self.cur_image()
        if src is None:
            return
        src = src.copy()
        self._cut_busy = True
        self.root.config(cursor="watch")
        self.flash("배경 지우는 중… 사진 크기에 따라 몇 초 걸려요")

        def work():
            try:
                from PIL import ImageChops
                m = K.refine(K.mask(src))
                rgba = src.convert("RGBA")
                rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), m))
                out = K.compose(rgba, bg=bg, color=color, fit=fit, margin=6)
                if out.mode == "RGB" and src.mode != "RGB":
                    out = out.convert("RGBA")
                self.q.put(("call", lambda: self._cutout_done(out, None)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("call", lambda ex=ex: self._cutout_done(None, ex)))
        threading.Thread(target=work, daemon=True).start()

    def _cutout_done(self, out, err):
        self._cut_busy = False
        self.root.config(cursor="")
        if err is not None:
            messagebox.showerror(APP, f"배경을 지우지 못했어요: {err}", parent=self.root)
            return
        if out.mode == "RGBA" and not out.getchannel("A").getbbox():
            self.flash("사람이나 물건을 찾지 못했어요. 피사체가 또렷한 사진으로 해 보세요")
            return
        self.apply(lambda im: out)
        self.flash("배경을 지웠어요 · 저장하면 원본 옆에 PNG로 남길 수 있어요")
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="view_cutout")

    @staticmethod
    def has_alpha(im):
        if im is None or im.mode not in ("RGBA", "LA", "P"):
            return False
        try:
            return im.convert("RGBA").getchannel("A").getextrema()[0] < 255
        except Exception:  # noqa: BLE001
            return False

    # ------------------------------------------------------------------ 저장
    def save_over(self):
        if not self.pic or self.work is None:
            return True
        path = self.pic.path
        if self.has_alpha(self.work) and V.SAVE_BY_EXT.get(V.ext_of(path)) in ("JPEG", "BMP"):
            messagebox.showinfo(APP, "투명한 배경은 JPG에 담을 수 없어서 PNG로 새로 저장할게요. 원본은 그대로 남아요.",
                                parent=self.root)
            return self.save_as(force_ext=".png")
        if V.ext_of(path) not in V.SAVE_BY_EXT or self.pic.pages > 1 or self.pic.animated:
            messagebox.showinfo(APP, f"{V.ext_of(path)} 파일은 그대로 덮어쓸 수 없어요. 다른 이름으로 저장할게요.", parent=self.root)
            return self.save_as()
        if self.settings.get("ask_overwrite", True) and not messagebox.askyesno(
                APP, f"원본에 덮어쓸까요?\n\n{os.path.basename(path)}\n\n원본을 남기려면 [아니요] 후 [다른 이름으로]를 누르세요.",
                parent=self.root):
            return False
        return self._save(path)

    def save_as(self, force_ext=None):
        if not self.pic:
            return False
        im = self.work if self.work is not None else self.pic.image
        base, e = os.path.splitext(self.pic.path)
        types = [(f"{n} (*{x})", "*" + x) for n, x, _ in V.SAVE_FMTS]
        if force_ext:
            e = force_ext
            types.sort(key=lambda x: x[1] != "*" + force_ext)
        elif self.has_alpha(im) and V.SAVE_BY_EXT.get(e.lower()) in ("JPEG", "BMP"):
            e = ".png"
        elif e.lower() not in V.SAVE_BY_EXT:
            e = ".png" if im.mode == "RGBA" else ".jpg"
        p = filedialog.asksaveasfilename(parent=self.root, title="다른 이름으로 저장", initialdir=os.path.dirname(base),
                                         initialfile=os.path.basename(V.unique_path(base + cc.tr("_고침") + e)),
                                         defaultextension=e, filetypes=types)
        if not p:
            return False
        if V.ext_of(p) not in V.SAVE_BY_EXT:
            p += ".jpg"
        ok = self._save(p, im)
        if ok and os.path.dirname(os.path.abspath(p)) == os.path.dirname(self.pic.path):
            self.files = V.sort_paths(self.files + [os.path.abspath(p)], self.settings["sort"], self.settings["desc"])
        return ok

    def _save(self, path, im=None):
        im = im if im is not None else self.work
        try:
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            V.save(im, path, self.pic.info if self.settings.get("keep_exif", True) else None, self.settings.get("quality", 92))
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, f"저장하지 못했어요: {ex}", parent=self.root)
            return False
        finally:
            self.root.config(cursor="")
        self.thumbs.forget(path)
        self.cache.pop(path, None)
        self.dirty = False
        self.undo, self.redo = [], []
        self.hide_pending()
        self.flash(f"저장했어요 · {os.path.basename(path)}")
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="view_save")
        if os.path.normcase(path) == os.path.normcase(self.pic.path):
            pic = V.open_pic(path)
            pic.full = True
            self.cache[path] = pic
            self.pic = pic
            if self.edit:
                self.work = pic.image.copy()
            else:
                self.work = None
            self._scaled = None
            self.render()
        self.update_status()
        return True

    # ------------------------------------------------------------------ 더보기
    def more_menu(self):
        m = menu(self.root)
        self.fill_file_menu(m, [self.files[self.idx]] if self.files and self.idx >= 0 else [])
        x, y = self.root.winfo_pointerxy()
        m.tk_popup(x, y)

    def context_menu(self, e):
        m = menu(self.root)
        m.add_command(label="고치기", command=self.enter_edit)
        m.add_command(label="인쇄…", command=self.print_dialog)
        m.add_separator()
        self.fill_file_menu(m, [self.files[self.idx]] if self.files and self.idx >= 0 else [])
        m.tk_popup(e.x_root, e.y_root)

    def fill_file_menu(self, m, paths):
        one = len(paths) == 1
        m.add_command(label="복사 (Ctrl+C)", command=lambda: self.copy(paths), state="normal" if paths else "disabled")
        m.add_command(label="다른 이름으로 저장 · 형식 바꾸기 (Ctrl+S)", command=self.save_as,
                      state="normal" if self.mode == "view" and self.pic else "disabled")
        m.add_command(label="이름 바꾸기 (F2)", command=lambda: self.rename(paths[0]), state="normal" if one else "disabled")
        m.add_command(label="바탕화면으로 지정", command=lambda: self.wallpaper(paths[0]), state="normal" if one else "disabled")
        m.add_command(label="파일 위치 열기", command=lambda: ui.reveal(paths[0]), state="normal" if paths else "disabled")
        m.add_separator()
        m.add_command(label="여러 장 한 번에 바꾸기(일괄 변환)…", command=lambda: self.batch_dialog(paths or self.br_files()))
        m.add_command(label="GIF 움짤 만들기…", command=lambda: self.gif_dialog(paths), state="normal" if len(paths) > 1 else "disabled")
        m.add_command(label="이어 붙이기…", command=lambda: self.join_dialog(paths), state="normal" if len(paths) > 1 else "disabled")
        m.add_separator()
        m.add_command(label="휴지통으로 (Delete)", command=lambda: self.trash(paths), state="normal" if paths else "disabled")

    def copy(self, paths):
        try:
            img = None
            if self.mode == "view" and self.pic and len(paths) == 1:
                img = (self.work if self.work is not None else self.pic.image).convert("RGB")
            if not self.demo:
                cc.copy_files(paths, image=img)
            self.flash(f"복사했어요 · 카톡·메일·탐색기에 Ctrl+V" if self.mode == "view" else "")
            if self.mode == "browse":
                self.status.config(text=f"{len(paths)}개를 복사했어요. 붙여넣을 곳에서 Ctrl+V")
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, f"복사하지 못했어요: {ex}", parent=self.root)

    def rename(self, path):
        base = os.path.basename(path)
        new = simpledialog.askstring(APP, "새 이름", initialvalue=os.path.splitext(base)[0], parent=self.root)
        if not new or new == os.path.splitext(base)[0]:
            return
        try:
            dst = V.rename(path, new)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, str(ex), parent=self.root)
            return
        self.cache.pop(path, None)
        self.files = [dst if f == path else f for f in self.files]
        if self.pic and self.pic.path == path:
            self.pic.path = dst
        self.br_items = [(k, dst if p == path else p) for k, p in self.br_items]
        self.br_sel = {dst if p == path else p for p in self.br_sel}
        self.update_status()
        if self.mode == "browse":
            self.br_draw()

    def wallpaper(self, path):
        try:
            pic = self.pic if self.pic and self.pic.path == path else V.open_pic(path)
            im = self.work if (self.work is not None and self.pic is pic) else pic.image
            V.set_wallpaper(im, os.path.dirname(settings_path()))
            self.flash("바탕화면으로 지정했어요")
            self.status.config(text="바탕화면으로 지정했어요")
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, f"지정하지 못했어요: {ex}", parent=self.root)

    def trash(self, paths):
        if not paths:
            return
        msg = cc.trf(f"'{os.path.basename(paths[0])}'" + " 휴지통으로 보낼까요?\n(휴지통에서 되살릴 수 있어요)" if len(paths) == 1 else f"{len(paths)}장을 휴지통으로 보낼까요?\n(휴지통에서 되살릴 수 있어요)")
        if not messagebox.askyesno(APP, msg, parent=self.root):
            return
        try:
            ok = V.to_trash(paths)
        except Exception as ex:  # noqa: BLE001
            ok = False
            messagebox.showerror(APP, str(ex), parent=self.root)
        if not ok:
            return
        gone = {os.path.normcase(p) for p in paths}
        for p in paths:
            self.cache.pop(p, None)
            self.thumbs.forget(p)
        if self.mode == "view":
            i = self.idx
            self.files = [f for f in self.files if os.path.normcase(f) not in gone]
            self.dirty = False
            if not self.files:
                self.show_browser()
            else:
                self.open_index(min(i, len(self.files) - 1))
        else:
            self.br_items = [(k, p) for k, p in self.br_items if os.path.normcase(p) not in gone]
            self.br_sel = set()
            self.br_layout()
            self.br_draw()
            self.update_status()

    # ------------------------------------------------------------------ 정보 창
    def toggle_info(self):
        self.settings["info"] = not self.settings.get("info")
        if self.settings["info"]:
            self.info.grid(row=0, column=1, sticky="ns")
            self.fill_info()
        else:
            self.info.grid_forget()
        self._scaled = None
        self.root.after(30, self.render)

    def fill_info(self):
        f = self.info
        for w in f.winfo_children():
            w.destroy()
        if not self.settings.get("info") or not self.pic:
            return
        if not f.winfo_ismapped():
            f.grid(row=0, column=1, sticky="ns")
        P = self.P
        tk.Label(f, text="사진 정보", bg=C["panel"], fg=C["text"], font=(FONT, 11, "bold")).pack(anchor="w", padx=P(14), pady=(P(12), P(6)))
        for k, v in V.details(self.pic):
            row = tk.Frame(f, bg=C["panel"])
            row.pack(fill="x", padx=P(14), pady=P(2))
            tk.Label(row, text=k, bg=C["panel"], fg=C["mute"], font=(FONT, 8), width=8, anchor="nw").pack(side="left", anchor="n")
            tk.Label(row, text=v, bg=C["panel"], fg=C["text"], font=(FONT, 9), anchor="w", justify="left",
                     wraplength=P(190)).pack(side="left", fill="x")
        g = V.gps_of(self.pic)
        if g:
            lk = tk.Label(f, text="지도에서 보기 ↗", bg=C["panel"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
            lk.pack(anchor="w", padx=P(14), pady=(P(8), 0))
            lk.bind("<Button-1>", lambda e: webbrowser.open("https://www.google.com/maps?q=" + g.replace(" ", "")))
            tk.Label(f, text="사진에 위치가 들어 있어요. 남에게 보낼 땐 [다른 이름으로] 저장에서\n설정 → '촬영 정보 남기기'를 끄면 지워져요.",
                     bg=C["panel"], fg=C["mute"], font=(FONT, 8), justify="left").pack(anchor="w", padx=P(14), pady=(P(4), 0))

    # ------------------------------------------------------------------ 전체 화면 · 슬라이드쇼
    def toggle_full(self, on=None):
        self.full = (not self.full) if on is None else on
        self.root.attributes("-fullscreen", self.full)
        for w, row in ((self.topbar, 0), (self.tbar, 1), (self.statusbar, 3), (self.foot, 4)):
            if self.full:
                w.grid_remove()
            else:
                w.grid()
        if self.full and self.settings.get("info"):
            self.info.grid_forget()
        elif self.settings.get("info") and self.mode == "view":
            self.info.grid(row=0, column=1, sticky="ns")
        self._scaled = None
        self.zoom = None
        self.root.after(60, self.render)
        if self.full:
            self.root.after(300, lambda: self.flash("Esc로 나가기 · ←/→ 넘기기"))

    def slideshow(self):
        if self.mode == "browse":
            sel = self.br_selected_files()
            files = self.br_files()
            if not files:
                return
            self.files = files
            self.open_index(files.index(sel[0]) if sel else 0)
        if not self.files:
            return
        self.toggle_full(True)
        self.slide_tick(first=True)

    def slide_tick(self, first=False):
        if not first:
            if self.settings.get("slide_random"):
                self.open_index(random.randrange(len(self.files)))
            else:
                self.open_index((self.idx + 1) % len(self.files))
        self.slide_job = self.root.after(int(self.settings.get("slide_sec", 3) * 1000), self.slide_tick)

    def stop_slideshow(self):
        if self.slide_job:
            self.root.after_cancel(self.slide_job)
            self.slide_job = None
            self.toggle_full(False)

    def on_escape(self):
        if self.slide_job:
            self.stop_slideshow()
        elif self.full:
            self.toggle_full(False)
        elif self.edit and self.sel:
            self.sel = None
            self.cv.delete("sel")
        elif self.edit:
            self.leave_edit()
        elif self.mode == "view":
            self.show_browser()

    # ------------------------------------------------------------------ 인쇄
    def print_dialog(self, paths=None):
        if paths is None:
            if self.mode == "browse":
                paths = self.br_selected_files()
            elif self.files and self.idx >= 0:
                paths = [self.files[self.idx]]
        if not paths:
            messagebox.showinfo(APP, "인쇄할 사진을 먼저 고르세요.", parent=self.root)
            return
        imgs = []
        for p in paths[:200]:
            if self.mode == "view" and self.pic and p == self.pic.path:
                imgs.append(self.work if self.work is not None else self.pic.image)
            else:
                try:
                    imgs.append(V.open_pic(p).image)
                except Exception:
                    continue
        if not imgs:
            return
        sizes = []
        for p, im in zip(paths, imgs):
            dpi = 300
            try:
                dpi = int((Image.open(p).info.get("dpi") or (300, 300))[0]) or 300
            except Exception:
                pass
            sizes.append((im.width, im.height, dpi))
        st = self.settings["print"]
        win = tk.Toplevel(self.root)
        win.title(f"인쇄 · {APP}")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        P = self.P
        body = tk.Frame(win, bg=C["bg"])
        body.pack(padx=P(18), pady=P(16), fill="both", expand=True)
        left = tk.Frame(body, bg=C["bg"])
        left.pack(side="left", fill="both")
        pc = tk.Canvas(left, width=P(380), height=P(520), bg=C["canvas"], highlightthickness=0)
        pc.pack()
        pg_lbl = label(left, "", size=9)
        pg_lbl.pack(anchor="w", pady=(6, 0))
        right = tk.Frame(body, bg=C["bg"])
        right.pack(side="left", fill="y", padx=(P(18), 0))
        lay = tk.StringVar(value=st.get("layout", "fit"))
        orient = tk.StringVar(value="auto")
        margin = tk.IntVar(value=int(st.get("margin", 5)))
        rot = tk.BooleanVar(value=st.get("rotate", True))
        cap = tk.BooleanVar(value=st.get("caption", False))
        label(right, f"사진 {len(imgs)}장", fg=C["text"], bold=True, size=10).pack(anchor="w")
        label(right, "배치", bold=True).pack(anchor="w", pady=(10, 2))
        for k, t, d in V.PRINT_LAYOUTS:
            radio(right, t + (f"  · {d}" if d and len(d) < 22 else ""), lay, k, command=lambda: draw()).pack(anchor="w")
        row = tk.Frame(right, bg=C["bg"])
        row.pack(anchor="w", pady=(10, 0))
        label(row, "미리보기 용지").pack(side="left")
        for k, t in (("auto", "자동"), ("portrait", "세로"), ("landscape", "가로")):
            radio(row, t, orient, k, command=lambda: draw()).pack(side="left", padx=(6, 0))
        row = tk.Frame(right, bg=C["bg"])
        row.pack(anchor="w", pady=(6, 0))
        label(row, "여백(mm)").pack(side="left")
        slider(row, margin, 0, 30, command=lambda *_: draw(), length=P(160)).pack(side="left", padx=6)
        check(right, "용지 방향에 맞춰 사진 돌리기", rot, command=lambda: draw()).pack(anchor="w", pady=(6, 0))
        check(right, "사진 아래 파일 이름 넣기", cap, command=lambda: draw()).pack(anchor="w")
        label(right, "프린터·매수·용지 크기·방향은 [인쇄…]를 누르면 나오는\nWindows 인쇄 창에서 고르세요. PDF로 저장하려면\n'Microsoft Print to PDF'를 고르면 돼요.",
              fg=C["mute"], size=8).pack(anchor="w", pady=(12, 0))
        names = [os.path.basename(p) for p in paths]
        state = {"page": 0}

        def page_dims():
            o = orient.get()
            land = o == "landscape" or (o == "auto" and lay.get() in ("fit", "fill", "actual") and imgs[0].width > imgs[0].height and not rot.get())
            return (3508, 2480) if land else (2480, 3508)  # A4 @300dpi 미리보기

        def draw():
            pw, ph = page_dims()
            pages = V.plan_pages(len(imgs), lay.get(), pw, ph, 300, margin.get(), sizes)
            state["pages"] = pages
            state["page"] = min(state["page"], len(pages) - 1)
            cw, ch = P(380), P(520)
            k = min((cw - 20) / pw, (ch - 20) / ph)
            im = V.render_page(imgs, pages[state["page"]], pw, ph, k, rot.get(), names if cap.get() else None)
            pc.delete("all")
            self._print_pv = ImageTk.PhotoImage(im)
            pc.create_image(cw // 2, ch // 2, image=self._print_pv)
            pg_lbl.config(text=f"미리보기 {state['page'] + 1} / {len(pages)}쪽 (A4 기준)  ·  ←/→로 쪽 넘기기")
        win.bind("<Left>", lambda e: (state.__setitem__("page", max(0, state["page"] - 1)), draw()))
        win.bind("<Right>", lambda e: (state.__setitem__("page", min(len(state["pages"]) - 1, state["page"] + 1)), draw()))
        draw()

        def go():
            st.update(layout=lay.get(), margin=margin.get(), rotate=rot.get(), caption=cap.get())
            save_settings(self.settings)
            if self.demo:
                win.destroy()
                return
            try:
                prn = V.choose_printer(int(win.winfo_id()))
            except V.PrintError as ex:
                messagebox.showerror(APP, str(ex), parent=win)
                return
            except Exception as ex:  # noqa: BLE001
                messagebox.showerror(APP, f"인쇄 창을 열지 못했어요: {ex}", parent=win)
                return
            if not prn:
                return
            pw, ph = prn["w"], prn["h"]
            pages = V.plan_pages(len(imgs), lay.get(), pw, ph, prn["dpi"], margin.get(), sizes)
            win.config(cursor="watch")
            win.update_idletasks()
            try:
                V.print_pages(prn, imgs, pages, title=names[0] if len(names) == 1 else f"사진 {len(names)}장",
                              auto_rotate=rot.get(), captions=names if cap.get() else None)
            except Exception as ex:  # noqa: BLE001
                win.config(cursor="")
                messagebox.showerror(APP, f"인쇄하지 못했어요: {ex}", parent=win)
                return
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="view_print")
            win.destroy()
            self.flash(f"{prn.get('name') or '프린터'}로 보냈어요 · {len(pages)}쪽")
        bb = tk.Frame(right, bg=C["bg"])
        bb.pack(side="bottom", fill="x", pady=(P(16), 0))
        FlatButton(bb, text="인쇄…", command=go, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 11, "bold"),
                   padx=26).pack(side="right")
        FlatButton(bb, text="닫기", command=win.destroy, font=(FONT, 9)).pack(side="right", padx=6)
        win.bind("<Escape>", lambda e: win.destroy())
        win.bind("<Return>", lambda e: go())
        win.after(10, lambda: center(win, self.root))

    # ------------------------------------------------------------------ 여러 장 작업
    def batch_dialog(self, paths):
        paths = [p for p in paths if os.path.isfile(p)]
        if not paths:
            messagebox.showinfo(APP, "바꿀 사진을 먼저 고르세요. (사진 목록에서 Ctrl·Shift로 여러 장)", parent=self.root)
            return
        win, f = dialog(self.root, "일괄 변환")
        label(f, f"사진 {len(paths)}장을 한 번에 바꿔요. 원본은 그대로 두고 새 폴더에 저장해요.", fg=C["text"]).pack(anchor="w")
        fmt = tk.StringVar(value="jpg")
        mode = tk.StringVar(value="none")
        val = tk.StringVar(value="1600")
        q = tk.IntVar(value=self.settings.get("quality", 92))
        rn = tk.BooleanVar(value=False)
        pat = tk.StringVar(value=cc.tok(cc.tr("사진_{번호}")))
        strip = tk.BooleanVar(value=False)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(10, 0))
        label(row, "형식", width=8).pack(side="left")
        for k, t in (("keep", "그대로"), ("jpg", "JPG"), ("png", "PNG"), ("webp", "WebP"), ("avif", "AVIF")):
            radio(row, t, fmt, k).pack(side="left", padx=(0, 6))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(6, 0))
        label(row, "크기", width=8).pack(side="left")
        for k, t in (("none", "그대로"), ("long", "긴 변"), ("width", "가로"), ("percent", "%")):
            radio(row, t, mode, k).pack(side="left", padx=(0, 6))
        entry(row, val, 6).pack(side="left")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(6, 0))
        label(row, "품질", width=8).pack(side="left")
        slider(row, q, 40, 100, length=self.P(200)).pack(side="left")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(6, 0))
        check(row, "이름 바꾸기", rn).pack(side="left")
        entry(row, pat, 16).pack(side="left", padx=6)
        label(row, cc.tok("{이름} {번호} {날짜}"), fg=C["mute"], size=8).pack(side="left")
        check(f, "위치·촬영 정보 지우기 (SNS·메일로 보낼 때)", strip).pack(anchor="w", pady=(6, 0))
        prog = label(f, "", fg=C["acc"])
        prog.pack(anchor="w", pady=(10, 0))

        def run():
            out_dir = os.path.join(os.path.dirname(paths[0]), "CaretView")
            os.makedirs(out_dir, exist_ok=True)
            opts = dict(fmt=fmt.get(), mode=mode.get(), val=safe_int(val.get(), 0), q=q.get(), rn=rn.get(), pat=pat.get(),
                        strip=strip.get())
            btn.set_enabled(False)

            def work():
                ok = 0
                errs = []
                for i, p in enumerate(paths):
                    try:
                        pic = V.open_pic(p)
                        im = pic.image
                        w, h = im.size
                        if opts["mode"] == "long" and opts["val"] and max(w, h) > opts["val"]:
                            k = opts["val"] / max(w, h)
                            im = V.resize(im, w * k, h * k)
                        elif opts["mode"] == "width" and opts["val"] and w > opts["val"]:
                            im = V.resize(im, opts["val"], h * opts["val"] / w)
                        elif opts["mode"] == "percent" and 0 < opts["val"] < 1000 and opts["val"] != 100:
                            im = V.resize(im, w * opts["val"] / 100, h * opts["val"] / 100)
                        e = V.ext_of(p) if opts["fmt"] == "keep" and V.ext_of(p) in V.SAVE_BY_EXT else \
                            ("." + opts["fmt"] if opts["fmt"] != "keep" else ".jpg")
                        stem = os.path.splitext(os.path.basename(p))[0]
                        if opts["rn"]:
                            stem = cc.untok(opts["pat"]).replace("{이름}", stem).replace("{번호}", f"{i + 1:0{max(2, len(str(len(paths))))}d}") \
                                .replace("{날짜}", time.strftime("%Y%m%d"))
                        dst = V.unique_path(os.path.join(out_dir, stem + e))
                        V.save(im, dst, None if opts["strip"] else pic.info, opts["q"], keep_exif=not opts["strip"])
                        ok += 1
                    except Exception as ex:  # noqa: BLE001
                        errs.append(f"{os.path.basename(p)}: {ex}")
                    self.q.put(("call", lambda i=i: prog.winfo_exists() and prog.config(text=f"바꾸는 중 {i + 1} / {len(paths)}")))
                self.q.put(("call", lambda: done(ok, errs, out_dir)))
            threading.Thread(target=work, daemon=True).start()

        def done(ok, errs, out_dir):
            if prog.winfo_exists():
                prog.config(text=cc.tr(f"다 됐어요 ✓ {ok}장") + (cc.tr(f" · 못 바꾼 {len(errs)}장") if errs else ""))
                btn.set_enabled(True)
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="view_batch")
            ui.open_path(out_dir)
        btn = FlatButton(f, text="바꾸기", command=run, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"), padx=20)
        btn.pack(anchor="e", pady=(10, 0))

    def gif_dialog(self, paths):
        paths = [p for p in paths if os.path.isfile(p)]
        if len(paths) < 2:
            return
        win, f = dialog(self.root, "GIF 만들기")
        label(f, f"사진 {len(paths)}장을 차례로 보여주는 움짤(GIF)을 만들어요.", fg=C["text"]).pack(anchor="w")
        delay = tk.IntVar(value=700)
        size = tk.IntVar(value=720)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(8, 0))
        label(row, "한 장 시간(ms)", width=12).pack(side="left")
        slider(row, delay, 100, 3000, length=self.P(200)).pack(side="left")
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w")
        label(row, "크기(긴 변)", width=12).pack(side="left")
        slider(row, size, 240, 1280, length=self.P(200)).pack(side="left")

        def ok():
            out = filedialog.asksaveasfilename(parent=win, title="GIF 저장", defaultextension=".gif",
                                               initialdir=os.path.dirname(paths[0]), initialfile="움짤.gif",
                                               filetypes=[("GIF", "*.gif"), ("WebP 움짤", "*.webp")])
            if not out:
                return
            try:
                win.config(cursor="watch")
                win.update_idletasks()
                V.make_gif(paths, out, size.get(), delay.get())
            except Exception as ex:  # noqa: BLE001
                messagebox.showerror(APP, f"만들지 못했어요: {ex}", parent=win)
                return
            win.destroy()
            self.handle_args([out])
        FlatButton(f, text="만들기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(10, 0))

    def join_dialog(self, paths):
        paths = [p for p in paths if os.path.isfile(p)]
        if len(paths) < 2:
            return
        win, f = dialog(self.root, "이어 붙이기")
        label(f, f"사진 {len(paths)}장을 한 장으로 이어 붙여요 (상세페이지·비교 사진).", fg=C["text"]).pack(anchor="w")
        d = tk.StringVar(value="v")
        gap = tk.IntVar(value=0)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(8, 0))
        radio(row, "세로로(위→아래)", d, "v").pack(side="left")
        radio(row, "가로로(왼쪽→오른쪽)", d, "h").pack(side="left", padx=10)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w")
        label(row, "사이 간격(px)", width=12).pack(side="left")
        slider(row, gap, 0, 80, length=self.P(200)).pack(side="left")

        def ok():
            out = filedialog.asksaveasfilename(parent=win, title="저장", defaultextension=".jpg",
                                               initialdir=os.path.dirname(paths[0]), initialfile="이어붙임.jpg",
                                               filetypes=[("JPG", "*.jpg"), ("PNG", "*.png"), ("WebP", "*.webp")])
            if not out:
                return
            try:
                win.config(cursor="watch")
                win.update_idletasks()
                V.join_images(paths, out, d.get(), gap.get())
            except Exception as ex:  # noqa: BLE001
                messagebox.showerror(APP, f"만들지 못했어요: {ex}", parent=win)
                return
            win.destroy()
            self.handle_args([out])
        FlatButton(f, text="만들기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=20).pack(anchor="e", pady=(10, 0))

    # ------------------------------------------------------------------ 사진 목록(썸네일)
    def build_browser(self):
        P = self.P
        b = self.browser
        b.grid_rowconfigure(0, weight=1)
        b.grid_columnconfigure(1, weight=1)
        side = tk.Frame(b, bg=C["panel"], width=P(190))
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)
        self.br_side = side
        self.bcv = tk.Canvas(b, bg=C["bg"], highlightthickness=0, bd=0)
        self.bcv.grid(row=0, column=1, sticky="nsew")
        self.bsb = ttk.Scrollbar(b, orient="vertical", command=self.br_scrollcmd)
        self.bsb.grid(row=0, column=2, sticky="ns")
        self.bcv.bind("<Configure>", lambda e: (self.br_layout(), self.br_draw()))
        self.bcv.bind("<MouseWheel>", lambda e: self.br_scroll(-e.delta / 120 * self.br_tile_h() * 0.8))
        self.bcv.bind("<Button-4>", lambda e: self.br_scroll(-self.br_tile_h() * 0.8))
        self.bcv.bind("<Button-5>", lambda e: self.br_scroll(self.br_tile_h() * 0.8))
        self.bcv.bind("<Button-1>", self.br_click)
        self.bcv.bind("<Double-Button-1>", self.br_dclick)
        self.bcv.bind("<Button-3>", self.br_rclick)
        self.br_total = 0
        self.br_cols = 1
        self.fill_side()

    def fill_side(self):
        f = self.br_side
        for w in f.winfo_children():
            w.destroy()
        P = self.P
        tk.Label(f, text="바로 가기", bg=C["panel"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w", padx=P(12), pady=(P(12), P(4)))
        home = os.path.expanduser("~")
        places = [("사진", default_pictures()), ("바탕화면", os.path.join(home, "Desktop")),
                  ("다운로드", os.path.join(home, "Downloads")), ("문서", os.path.join(home, "Documents"))]
        for t, p in places:
            if os.path.isdir(p):
                self._side_item(f, t, p)
        rec = [p for p in self.settings.get("recent", []) if os.path.isdir(p)][:6]
        if rec:
            tk.Label(f, text="최근 폴더", bg=C["panel"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w", padx=P(12), pady=(P(12), P(4)))
            for p in rec:
                self._side_item(f, os.path.basename(p) or p, p)

    def _side_item(self, f, text, path):
        on = os.path.normcase(path) == os.path.normcase(self.br_folder or "")
        lb = tk.Label(f, text=text, bg=C["surf2"] if on else C["panel"], fg=C["text"], font=(FONT, 9), anchor="w",
                      padx=self.P(12), pady=self.P(5), cursor="hand2")
        lb.pack(fill="x")
        lb.bind("<Button-1>", lambda e: self.set_folder(path))
        ui.tooltip(lb, path)

    def build_browse_toolbar(self):
        bar = self.tbar
        for w in bar.winfo_children():
            w.destroy()
        self._brand(bar)
        B = self._btn
        B(bar, "↑ 위 폴더", lambda: self.set_folder(os.path.dirname(self.br_folder.rstrip("\\/")) or self.br_folder), "Backspace")
        B(bar, "폴더 열기", self.pick_folder)
        B(bar, "사진 열기", self.open_dialog)
        self._sep(bar)
        B(bar, "보기", lambda: self.br_open_sel(), "고른 사진 크게 보기 (Enter)", accent=True)
        B(bar, "고치기", self.enter_edit)
        B(bar, "인쇄", self.print_dialog, "고른 사진 인쇄 (여러 장 가능)")
        B(bar, "슬라이드쇼", self.slideshow)
        B(bar, "일괄 변환", lambda: self.batch_dialog(self.br_selected_files() or self.br_files()), "형식·크기·이름 한 번에")
        B(bar, "⋯ 더보기", self.br_more)
        B(bar, "설정", self.open_settings, side="right")
        B(bar, "사용법", lambda: webbrowser.open(HELP_URL), side="right")
        sv = tk.StringVar(value=cc.tr({"name": "이름", "date": "날짜", "size": "크기", "type": "종류"}[self.settings["sort"]]))
        om = tk.OptionMenu(bar, sv, *[cc.tr(x) for x in ("이름", "날짜", "크기", "종류")], command=lambda v: self.set_sort(v))
        om.config(bg=C["surf"], fg=C["text"], activebackground=C["surf2"], activeforeground=C["text"], relief="flat",
                  highlightthickness=0, font=(FONT, 9), bd=0)
        om["menu"].config(bg=C["panel"], fg=C["text"], activebackground=C["acc"], font=(FONT, 9))
        om.pack(side="right", padx=self.P(6))
        label(bar, "정렬", size=8).pack(side="right")
        sc = ttk.Scale(bar, from_=90, to=260, orient="horizontal", length=self.P(110), style="CV.Horizontal.TScale",
                       value=self.settings.get("thumb", 150), command=lambda v: self.set_thumb(int(float(v))))
        sc.pack(side="right", padx=self.P(6))
        label(bar, "썸네일", size=8).pack(side="right")

    def set_sort(self, v):
        self.settings["sort"] = {cc.tr(k): x for k, x in {"이름": "name", "날짜": "date", "크기": "size", "종류": "type"}.items()}.get(v, "name")
        self.settings["desc"] = v in ("날짜", "크기")
        self.set_folder(self.br_folder)

    def set_thumb(self, v):
        if v == self.settings.get("thumb"):
            return
        self.settings["thumb"] = v
        self._photos = {}
        self.br_layout()
        self.br_draw()

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root, initialdir=self.br_folder or None, title="사진 폴더 고르기")
        if d:
            self.set_folder(os.path.abspath(d))

    def set_folder(self, folder, select=None):
        if not folder or not os.path.isdir(folder):
            folder = default_pictures()
        self.br_folder = folder
        dirs, files = V.list_folder(folder, self.settings["sort"], self.settings["desc"])
        self.br_items = [("dir", d) for d in dirs] + [("file", f) for f in files]
        self.br_sel = {select} if select else set()
        self.br_anchor = select
        self.br_top = 0
        self.remember_folder(folder)
        self.fill_side()
        self.br_layout()
        if select:
            for i, (k, p) in enumerate(self.br_items):
                if p == select:
                    r_ = i // self.br_cols
                    self.br_top = max(0, r_ * self.br_tile_h() - self.bcv.winfo_height() // 3)
        self.br_draw()
        self.update_status()

    def br_tile_w(self):
        return self.P(self.settings.get("thumb", 150)) + self.P(16)

    def br_tile_h(self):
        return self.P(self.settings.get("thumb", 150)) + self.P(40)

    def br_layout(self):
        cw = max(1, self.bcv.winfo_width())
        self.br_cols = max(1, (cw - self.P(16)) // self.br_tile_w())
        rows = (len(self.br_items) + self.br_cols - 1) // self.br_cols
        self.br_total = rows * self.br_tile_h() + self.P(20)

    def br_scroll(self, dy):
        ch = self.bcv.winfo_height()
        self.br_top = max(0, min(self.br_top + dy, max(0, self.br_total - ch)))
        self.br_draw()

    def br_scrollcmd(self, *a):
        ch = self.bcv.winfo_height()
        if a[0] == "moveto":
            self.br_top = max(0, min(float(a[1]) * self.br_total, max(0, self.br_total - ch)))
        elif a[0] == "scroll":
            n = int(a[1])
            self.br_scroll(n * (ch * 0.9 if a[2] == "pages" else self.br_tile_h() * 0.5))
            return
        self.br_draw()

    def br_draw(self):
        cv = self.bcv
        cv.delete("all")
        cw, ch = cv.winfo_width(), cv.winfo_height()
        if cw < 20:
            return
        T = self.P(self.settings.get("thumb", 150))
        tw, th = self.br_tile_w(), self.br_tile_h()
        cols = self.br_cols
        ox = (cw - cols * tw) // 2
        total = max(1, self.br_total)
        self.bsb.set(self.br_top / total, min(1.0, (self.br_top + ch) / total))
        if not self.br_items:
            cv.create_text(cw // 2, ch // 2 - 10, text="이 폴더에는 볼 수 있는 사진이 없어요", fill=C["sub"], font=(FONT, 12, "bold"))
            cv.create_text(cw // 2, ch // 2 + 18, text="[폴더 열기]로 다른 폴더를 고르거나, 사진을 창에 끌어다 놓으세요",
                           fill=C["mute"], font=(FONT, 9))
            cv.create_text(cw // 2, ch // 2 + 40, text=V.supported_note(), fill=C["mute"], font=(FONT, 8))
            return
        r0 = int(self.br_top // th)
        r1 = int((self.br_top + ch) // th) + 1
        self._photos_new = {}
        for r_ in range(r0, r1 + 1):
            for c in range(cols):
                i = r_ * cols + c
                if i >= len(self.br_items):
                    break
                kind, p = self.br_items[i]
                x = ox + c * tw
                y = r_ * th - self.br_top + self.P(8)
                sel = p in self.br_sel
                if sel:
                    cv.create_rectangle(x + 2, y - 4, x + tw - 2, y + th - 8, fill="#1d3a31", outline=C["acc"], width=2)
                cx = x + tw // 2
                if kind == "dir":
                    self._draw_folder(cv, cx, y + T // 2, T * 0.62)
                else:
                    im = self.thumbs.get(p)
                    if im is None:
                        cv.create_rectangle(cx - T * 0.4, y + T * 0.2, cx + T * 0.4, y + T * 0.8, fill=C["surf"], outline="")
                        self.thumbs.request(p, lambda path, img: self.q.put(("thumb", (path, img))))
                    else:
                        ph = self._photos.get((p, T)) or self._mk_thumb(im, T)
                        self._photos_new[(p, T)] = ph
                        cv.create_image(cx, y + T // 2, image=ph)
                name = os.path.basename(p)
                if len(name) > 22:
                    name = name[:13] + "…" + name[-8:]
                cv.create_text(cx, y + T + self.P(12), text=name, fill=C["text"] if sel else C["sub"], font=(FONT, 8),
                               width=tw - 8)
        self._photos = self._photos_new

    def _mk_thumb(self, im, T):
        t = im.copy()
        if max(t.size) > T:
            t.thumbnail((T, T), Image.BILINEAR)
        if t.mode == "RGBA":
            b = Image.new("RGB", t.size, (40, 42, 48))
            b.paste(t, mask=t.getchannel("A"))
            t = b
        return ImageTk.PhotoImage(t)

    def _draw_folder(self, cv, cx, cy, s):
        w, h = s, s * 0.72
        x0, y0 = cx - w / 2, cy - h / 2
        cv.create_polygon(x0, y0 + h * 0.12, x0 + w * 0.38, y0 + h * 0.12, x0 + w * 0.46, y0, x0 + w * 0.46, y0 + h * 0.2,
                          x0 + w, y0 + h * 0.2, x0 + w, y0 + h, x0, y0 + h, fill="#f0b23d", outline="")
        cv.create_rectangle(x0, y0 + h * 0.3, x0 + w, y0 + h, fill="#ffc94d", outline="")

    def br_hit(self, e):
        tw, th = self.br_tile_w(), self.br_tile_h()
        cw = self.bcv.winfo_width()
        ox = (cw - self.br_cols * tw) // 2
        c = (e.x - ox) // tw
        r_ = int((e.y + self.br_top - self.P(8)) // th)
        if c < 0 or c >= self.br_cols or r_ < 0:
            return None
        i = r_ * self.br_cols + c
        return i if i < len(self.br_items) else None

    def br_click(self, e):
        self.bcv.focus_set()
        i = self.br_hit(e)
        ctrl, shift = bool(e.state & 0x4), bool(e.state & 0x1)
        if i is None:
            if not ctrl:
                self.br_sel = set()
        else:
            p = self.br_items[i][1]
            if shift and self.br_anchor in [x[1] for x in self.br_items]:
                a = [x[1] for x in self.br_items].index(self.br_anchor)
                lo, hi = sorted((a, i))
                self.br_sel = {x[1] for x in self.br_items[lo:hi + 1]}
            elif ctrl:
                self.br_sel ^= {p}
                self.br_anchor = p
            else:
                self.br_sel = {p}
                self.br_anchor = p
        self.br_draw()
        self.update_status()

    def br_dclick(self, e):
        i = self.br_hit(e)
        if i is None:
            return
        kind, p = self.br_items[i]
        if kind == "dir":
            self.set_folder(p)
        else:
            self.files = self.br_files()
            self.open_index(self.files.index(p))

    def br_rclick(self, e):
        i = self.br_hit(e)
        if i is not None and self.br_items[i][1] not in self.br_sel:
            self.br_sel = {self.br_items[i][1]}
            self.br_anchor = self.br_items[i][1]
            self.br_draw()
            self.update_status()
        m = menu(self.root)
        sel = self.br_selected_files()
        m.add_command(label="보기", command=self.br_open_sel, state="normal" if sel else "disabled")
        m.add_command(label="고치기", command=self.enter_edit, state="normal" if len(sel) == 1 else "disabled")
        m.add_command(label=f"인쇄… ({len(sel)}장)", command=self.print_dialog, state="normal" if sel else "disabled")
        m.add_separator()
        self.fill_file_menu(m, sel)
        m.tk_popup(e.x_root, e.y_root)

    def br_more(self):
        m = menu(self.root)
        self.fill_file_menu(m, self.br_selected_files())
        x, y = self.root.winfo_pointerxy()
        m.tk_popup(x, y)

    def br_files(self):
        return [p for k, p in self.br_items if k == "file"]

    def br_selected_files(self):
        return [p for k, p in self.br_items if k == "file" and p in self.br_sel]

    def br_open_sel(self):
        sel = [p for k, p in self.br_items if p in self.br_sel]
        if not sel:
            return
        k = dict((p, k) for k, p in self.br_items)[sel[0]]
        if k == "dir":
            self.set_folder(sel[0])
            return
        self.files = self.br_files()
        self.open_index(self.files.index(sel[0]))

    def br_key(self, d):
        """방향키로 고르기"""
        if not self.br_items:
            return
        ps = [p for _, p in self.br_items]
        i = ps.index(self.br_anchor) if self.br_anchor in ps else -1
        i = max(0, min(len(ps) - 1, i + d))
        self.br_sel = {ps[i]}
        self.br_anchor = ps[i]
        th = self.br_tile_h()
        r_ = i // self.br_cols
        ch = self.bcv.winfo_height()
        if r_ * th < self.br_top:
            self.br_top = r_ * th
        elif (r_ + 1) * th > self.br_top + ch:
            self.br_top = (r_ + 1) * th - ch + self.P(16)
        self.br_draw()
        self.update_status()

    # ------------------------------------------------------------------ 키
    def bind_keys(self):
        r = self.root

        def k(seq, fn):
            r.bind(seq, lambda e: (None if isinstance(e.widget, (tk.Entry, tk.Text)) else fn()))

        def nav(d):
            if self.mode == "view" and not self.edit:
                if d in (-1, 1):
                    self.step(d)
            elif self.mode == "browse":
                self.br_key({-1: -1, 1: 1, -2: -self.br_cols, 2: self.br_cols}[d])
        k("<Left>", lambda: nav(-1))
        k("<Right>", lambda: nav(1))
        k("<Up>", lambda: nav(-2) if self.mode == "browse" else None)
        k("<Down>", lambda: nav(2) if self.mode == "browse" else None)
        k("<space>", lambda: nav(1) if self.mode == "view" else None)
        k("<BackSpace>", lambda: (nav(-1) if self.mode == "view" else self.set_folder(os.path.dirname(self.br_folder.rstrip("\\/")))))
        k("<Prior>", lambda: self.page_step(-1) or nav(-1))
        k("<Next>", lambda: self.page_step(1) or nav(1))
        k("<Home>", lambda: self.mode == "view" and self.open_index(0))
        k("<End>", lambda: self.mode == "view" and self.open_index(len(self.files) - 1))
        k("<Return>", lambda: self.apply_crop() if self.edit else (self.br_open_sel() if self.mode == "browse" else self.toggle_full()))
        k("<Escape>", self.on_escape)
        k("<F11>", self.toggle_full)
        k("<F5>", self.slideshow)
        k("<F2>", lambda: self.rename(self.files[self.idx]) if self.mode == "view" and self.files else
          (len(self.br_selected_files()) == 1 and self.rename(self.br_selected_files()[0])))
        k("<Delete>", lambda: self.trash([self.files[self.idx]] if self.mode == "view" and self.files else self.br_selected_files()))
        k("<plus>", lambda: self.zoom_step(1.25))
        k("<equal>", lambda: self.zoom_step(1.25))
        k("<KP_Add>", lambda: self.zoom_step(1.25))
        k("<minus>", lambda: self.zoom_step(1 / 1.25))
        k("<KP_Subtract>", lambda: self.zoom_step(1 / 1.25))
        k("0", self.zoom_fit)
        k("1", lambda: self.zoom_to(1.0))
        k("i", self.toggle_info)
        k("<Control-o>", self.open_dialog)
        k("<Control-t>", lambda: self.show_browser() if self.mode == "view" else (self.files and self.open_index(max(0, self.idx))))
        k("<Control-e>", self.enter_edit)
        k("<Control-p>", self.print_dialog)
        k("<Control-s>", self.save_as)
        k("<Control-c>", lambda: self.copy([self.files[self.idx]] if self.mode == "view" and self.files else self.br_selected_files()))
        k("<Control-z>", self.do_undo)
        k("<Control-y>", self.do_redo)
        k("<Control-r>", lambda: self.apply(lambda im: V.rotate(im, 90)) if self.edit else self.quick_rotate(90))
        k("<Control-l>", lambda: self.apply(lambda im: V.rotate(im, -90)) if self.edit else self.quick_rotate(-90))
        k("<Control-a>", lambda: self.mode == "browse" and (self.br_sel.update(self.br_files()), self.br_draw(), self.update_status()))

    # ------------------------------------------------------------------ 설정
    def open_settings(self):
        win, f = dialog(self.root, "설정")
        s = self.settings
        label(f, f"{APP} {VERSION}", fg=C["text"], bold=True, size=13).pack(anchor="w")
        label(f, "광고 없이 빠른 사진 뷰어 · 사진은 PC 밖으로 나가지 않아요.").pack(anchor="w", pady=(2, 12))
        wheel = tk.StringVar(value=s["wheel"])
        bg = tk.StringVar(value=s["bg"])
        fit = tk.StringVar(value=s["fit"])
        sec = tk.IntVar(value=s["slide_sec"])
        rnd = tk.BooleanVar(value=s.get("slide_random", False))
        q = tk.IntVar(value=s["quality"])
        ask = tk.BooleanVar(value=s["ask_overwrite"])
        keep = tk.BooleanVar(value=s.get("keep_exif", True))
        tel = tk.BooleanVar(value=s["telemetry"])
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w")
        label(row, "마우스 휠", width=12).pack(side="left")
        radio(row, "다음·이전 사진", wheel, "nav").pack(side="left")
        radio(row, "확대·축소", wheel, "zoom").pack(side="left", padx=8)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(4, 0))
        label(row, "배경", width=12).pack(side="left")
        for k_, t in (("dark", "검정"), ("gray", "회색"), ("white", "흰색"), ("check", "체크(투명)")):
            radio(row, t, bg, k_).pack(side="left", padx=(0, 6))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(4, 0))
        label(row, "창에 맞추기", width=12).pack(side="left")
        radio(row, "큰 사진만 줄이기", fit, "shrink").pack(side="left")
        radio(row, "작은 사진도 키우기", fit, "always").pack(side="left", padx=8)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(4, 0))
        label(row, "슬라이드 간격(초)", width=12).pack(side="left")
        slider(row, sec, 1, 20, length=self.P(160)).pack(side="left")
        check(row, "무작위", rnd).pack(side="left", padx=8)
        row = tk.Frame(f, bg=C["bg"])
        row.pack(anchor="w", pady=(4, 0))
        label(row, "JPG 저장 품질", width=12).pack(side="left")
        slider(row, q, 50, 100, length=self.P(160)).pack(side="left")
        check(f, "원본에 덮어쓰기 전에 묻기", ask).pack(anchor="w", pady=(6, 0))
        check(f, "저장할 때 촬영 정보(날짜·카메라·위치) 남기기", keep).pack(anchor="w")
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 사진 정보는 보내지 않아요)", tel).pack(anchor="w")
        cc.i18n.lang_row(f, bg=C["bg"], fg=C["text"], sub=C["sub"], font=(FONT, 10)).pack(anchor="w", pady=(8, 0))
        label(f, "기본 사진 앱으로 쓰려면: Windows 설정 → 앱 → 기본 앱 → CaretView", fg=C["mute"], size=8).pack(anchor="w", pady=(10, 0))
        lk = tk.Label(f, text="기본 앱 설정 열기 ↗", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(anchor="w")
        lk.bind("<Button-1>", lambda e: ui.open_path(f"ms-settings:defaultapps?registeredAppUser={APP}"))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(14, 0))
        lk = tk.Label(row, text="caretsoft.co.kr  ·  cs@caretbio.com", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(ui.HOME_URL))

        def ok():
            s.update(wheel=wheel.get(), bg=bg.get(), fit=fit.get(), slide_sec=sec.get(), slide_random=rnd.get(), quality=q.get(),
                     ask_overwrite=ask.get(), keep_exif=keep.get(), telemetry=tel.get())
            save_settings(s)
            self.cv.config(bg=BG_COLORS.get(s["bg"], C["canvas"]))
            self._scaled = None
            self.render()
            win.destroy()
        FlatButton(row, text="확인", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=22).pack(side="right")

    # ------------------------------------------------------------------ 메시지 루프
    def poll(self):
        try:
            for _ in range(60):
                kind, val = self.q.get_nowait()
                if kind == "pic":
                    self.got_pic(*val)
                elif kind == "picerr":
                    path, ex, show = val
                    if show and self.files and self.files[self.idx] == path:
                        self.pic = None
                        self.cv.delete("all")
                        self.cv.create_text(self.cv.winfo_width() // 2, self.cv.winfo_height() // 2,
                                            text=f"이 사진을 열지 못했어요\n{os.path.basename(path)}\n\n{str(ex)[:160]}",
                                            fill=C["sub"], font=(FONT, 10), justify="center")
                        self.update_status()
                elif kind == "thumb":
                    path, img = val
                    self.thumbs.put(path, img)
                    if self.mode == "browse":
                        if not getattr(self, "_thumb_job", None):
                            self._thumb_job = self.root.after(60, self._thumb_redraw)
                elif kind == "call":
                    val()
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(40, self.poll)

    def _thumb_redraw(self):
        self._thumb_job = None
        if self.mode == "browse":
            self.br_draw()

    def close(self):
        if self.dirty and not self.ask_discard():
            return
        save_settings(self.settings)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def safe_int(s, d=0):
    try:
        return int(str(s).strip())
    except ValueError:
        return d


def safe_size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def default_pictures():
    home = os.path.expanduser("~")
    for p in (os.path.join(home, "Pictures"), os.path.join(home, "사진"), home):
        if os.path.isdir(p):
            return p
    return home


def main():
    if "--selftest" in sys.argv:  # 빌드 서버에서 exe가 제대로 도는지 확인 (결과: %TEMP%\caretsoft_selftest.txt)
        import tempfile
        out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
        try:
            d = tempfile.mkdtemp(prefix="cv_selftest_")
            src = Image.new("RGB", (1200, 800), (18, 184, 134))
            for e in (".jpg", ".png", ".webp", ".avif", ".heic", ".jxl", ".tif", ".gif", ".bmp"):
                V.save(src, os.path.join(d, "t" + e), None, 85)
            with open(os.path.join(d, "t.svg"), "w", encoding="utf-8") as fh:
                fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#12b886"/></svg>')
            _, files = V.list_folder(d)
            assert len(files) == 10, files
            for p in files:
                pic = V.open_pic(p)
                assert pic.image.width > 0, p
                assert V.thumbnail(p, 128) is not None, p
            im = V.effect(V.adjust(src, 10, 10, 10, 10, 10, 10), "sepia")
            im = V.draw_text(V.mosaic(im, (0, 0, 200, 200)), (10, 10), "칼렛뷰", size=40)
            V.save(im, os.path.join(d, "o.jpg"), None, 90)
            import rawpy  # noqa: F401  (RAW 부품이 들어갔는지)
            import onnxruntime as _ort  # 배경 지우기(누끼) 부품이 들어갔는지
            import cutengine as _K
            assert "CPUExecutionProvider" in _ort.get_available_providers()
            _t = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            _t.paste((200, 30, 30, 255), (50, 20, 150, 80))
            assert _K.compose(_t, bg="white", fit="subject", margin=6).size[0] > 100
            assert V.plan_pages(3, "n4", 2480, 3508, 300)
            if V.IS_WIN:
                assert V.print_dialog_size_ok(), "PRINTDLGW 크기"
            assert ui.app_mark(ICON, 32).size == (32, 32)
            r = tk.Tk()
            r.withdraw()
            r.update()
            r.destroy()
            msg = "OK"
        except Exception as ex:  # noqa: BLE001
            import traceback
            msg = "FAIL " + repr(ex) + "\n" + traceback.format_exc()
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"{APP} {VERSION}: {msg}\n")
        sys.exit(0 if msg == "OK" else 1)
    args = sys.argv[1:]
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
        ui.send_to_running(APP, [a if a.startswith("--") else os.path.abspath(a) for a in args])
        return
    App(files=[a for a in args if a != "--demo"], demo="--demo" in sys.argv).run()


if __name__ == "__main__":
    main()
