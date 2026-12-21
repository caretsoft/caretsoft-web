# -*- coding: utf-8 -*-
"""
CaretZip 1  -  by caretsoft
압축 풀기 · 압축하기 윈도우 프로그램

  - 풀기: ZIP · 7Z · RAR · TAR · GZ · ISO 등 (7-Zip 엔진), 암호 걸린 파일
  - 한글 파일명 깨짐 자동 해결 (CP949 · 맥 NFD), 맥 찌꺼기 파일(__MACOSX) 빼기
  - 알아서 풀기: 폴더 하나면 그대로, 여러 개면 '압축파일 이름' 폴더에
  - 압축하기: ZIP · 7Z, 압축 정도, 비밀번호(AES-256)
  - 탐색기 오른쪽 클릭: 여기에 풀기 · 폴더로 풀기 · 압축하기
  - 원본은 바꾸지 않고, 파일은 PC 밖으로 전송하지 않음
"""
import json
import os
import queue
import sys
import subprocess
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import ImageTk

import caretcore as cc
import caretui as ui
import zipengine as Z
from caretui import C, FONT, FlatButton

APP = "CaretZip"
APP_KO = "칼렛압축"
VERSION = "1.0.4"
ICON = "banners/caretzip_icon.png"
HELP_URL = "https://caretsoft.co.kr/zip"
SPEC = ui.AppSpec(APP, VERSION, "압축 풀기·압축하기", ICON, sendto=True,
                  tips=["압축파일을 창에 끌어다 놓으면 바로 풀 준비가 돼요.",
                        "파일 오른쪽 클릭 → '칼렛압축: 여기에 풀기'로 창 없이 바로 풀 수도 있어요."],
                  privacy="파일은 PC 밖으로 전송되지 않아요.")


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
DEFAULTS = {"x_where": "beside", "x_mode": "smart", "x_open": True, "c_fmt": "zip", "c_level": "normal",
            "c_where": "beside", "c_open": True, "last_dir": "", "telemetry": True}


def settings_path():
    p = os.path.join(cc.data_dir(), APP)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "settings.json")


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(settings_path(), encoding="utf-8") as f:
            s.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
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
    def __init__(self, master, items, var, command=None, bg=None, cols=None, font=9, pady=5):
        super().__init__(master, bg=bg or C["panel"])
        self.var, self.command, self.btns = var, command, {}
        cols = cols or len(items)
        for i, (val, lab) in enumerate(items):
            b = FlatButton(self, text=lab, font=(FONT, font), padx=6, pady=pady, command=lambda v=val: self.pick(v))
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


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["panel"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["panel"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def entry(master, var, width=20, show=None):
    return tk.Entry(master, textvariable=var, width=width, show=show, bg=C["surf"], fg=C["text"],
                    insertbackground=C["text"], relief="flat", font=(FONT, 10), highlightthickness=1,
                    highlightbackground=C["line"], highlightcolor=C["acc"])


def label(master, text, fg=None, size=9, bold=False, **kw):
    return tk.Label(master, text=text, bg=kw.pop("bg", C["panel"]), fg=fg or C["sub"],
                    font=(FONT, size, "bold" if bold else "normal"), anchor="w", justify="left", **kw)


def ask_password(parent, name, wrong=False):
    msg = ("암호가 맞지 않아요. 다시 넣어 주세요." if wrong else "암호가 걸린 압축파일이에요. 암호를 넣어 주세요.") + f"\n\n{name}"
    return simpledialog.askstring(APP, msg, show="•", parent=parent)


def done_message(n_ok, n_fix):
    t = f"다 됐어요 ✓  {n_ok}개"
    if n_fix:
        t += f"  ·  깨진 한글 이름 {n_fix}개를 바로잡았어요"
    return t


# ---------------------------------------------------------------------------
# 본 창
# ---------------------------------------------------------------------------
class App:
    def __init__(self, files=None, mode=None, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP} {APP_KO}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = load_settings()
        self.archives, self.items = [], []   # 풀 압축파일 · 압축할 파일
        self.infos = {}                       # 압축파일 → 목록 정보
        self.passwords = {}
        self.q = queue.Queue()
        self.running = False
        self.cancel_flag = False
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        self.mode = tk.StringVar(value=mode or "extract")
        self.build()
        ui.fit_window(r, self.P(1060), self.P(700), self.P(940), self.P(600))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.bind("<Delete>", lambda e: None if isinstance(e.widget, tk.Entry) else self.remove_sel())
        r.bind("<Control-o>", lambda e: self.pick_files())
        r.after(100, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.add_paths)
            ui.watch_inbox(r, APP, self._inbox)
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
        if files:
            r.after(200, lambda: self.add_paths(files, force_mode=mode))

    def _inbox(self, paths):
        mode = None
        if paths and paths[0] == "--compress":
            mode, paths = "compress", paths[1:]
        self.add_paths(paths, force_mode=mode)
        ui.bring_to_front(self.root)

    def _style(self):
        P = self.P
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("Z.Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                     bordercolor=C["panel"], borderwidth=0, rowheight=P(28), font=(FONT, 9))
        st.configure("Z.Treeview.Heading", background=C["surf"], foreground=C["sub"], relief="flat",
                     borderwidth=0, font=(FONT, 9), padding=(P(6), P(5)))
        st.map("Z.Treeview", background=[("selected", "#1f5f4a")], foreground=[("selected", "white")])
        st.map("Z.Treeview.Heading", background=[("active", C["surf2"])])
        st.layout("Z.Treeview", [("Z.Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Z.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0,
                     arrowcolor=C["sub"], relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"],
                     bordercolor=C["panel"], arrowsize=P(12))
        st.configure("Z.Horizontal.TProgressbar", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["surf"], thickness=P(6))

    # --- 화면 ---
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
        nm = tk.Frame(tt, bg=C["bg"])
        nm.pack(anchor="w")
        tk.Label(nm, text=APP, bg=C["bg"], fg=C["text"], font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(nm, text=APP_KO, bg=C["bg"], fg=C["sub"], font=(FONT, 15, "bold")).pack(side="left", padx=(6, 0))
        tk.Label(tt, text="압축 풀기 · 압축하기, 한글 파일명 깨짐은 알아서 바로잡아요", bg=C["bg"], fg=C["sub"],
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
        mid = tk.Frame(foot, bg=foot["bg"])  # 배너 두 개를 가운데로
        mid.pack(anchor="center")
        self.banner = ui.BannerBox(mid, self.remote, height=P(76), ref=foot)
        self.banner.pack(side="left")
        self.banner2 = ui.BannerBox(mid, self.remote, height=P(76), slot="side", min_parent=P(820), ref=foot)
        self.banner2.pack(side="left", padx=(P(12), 0))

    def render_topbar(self):
        for w in self.topbar.winfo_children():
            w.destroy()
        upd = self.remote.update_info()
        if upd:
            ub = tk.Frame(self.topbar, bg="#1d3a31", cursor="hand2")
            ub.pack(fill="x", pady=(0, self.P(8)))
            self.upd_label = tk.Label(ub, text=f"새 버전 {upd['latest']}이 나왔어요" +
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
            nl = tk.Label(self.topbar, text="공지  " + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT, 8), anchor="w")
            nl.pack(fill="x", pady=(0, self.P(6)))
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.config(cursor="hand2")
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

    def build_left(self, body):
        P = self.P
        left = tk.Frame(body, bg=C["bg"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, P(14)))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=3)
        left.grid_rowconfigure(3, weight=2)
        bar = tk.Frame(left, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(8)))
        Seg(bar, [("extract", "압축 풀기"), ("compress", "압축하기")], self.mode, command=self.show_mode,
            bg=C["bg"], font=10, pady=P(6)).pack(side="left")
        FlatButton(bar, text="＋ 파일 추가", command=self.pick_files, bg=C["surf2"], font=(FONT, 9, "bold")).pack(side="left", padx=(P(10), 0))
        self.add_folder_btn = FlatButton(bar, text="＋ 폴더 추가", command=self.pick_folder, font=(FONT, 9))
        self.add_folder_btn.pack(side="left", padx=(P(6), 0))
        self.remove_btn = FlatButton(bar, text="빼기", command=self.remove_sel, font=(FONT, 9))
        self.remove_btn.pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="모두 비우기", command=self.clear_all, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        self.count = tk.Label(bar, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9))
        self.count.pack(side="right")

        box = tk.Frame(left, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.grid(row=1, column=0, sticky="nsew")
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        self.tv = ttk.Treeview(box, style="Z.Treeview", show="headings", selectmode="extended",
                               columns=("name", "kind", "size", "info"))
        for c, t, w, a in (("name", "이름", 330, "w"), ("kind", "형식", 70, "center"), ("size", "크기", 80, "e"),
                           ("info", "", 200, "w")):
            self.tv.heading(c, text=t, anchor=a)
            self.tv.column(c, width=P(w), anchor=a, stretch=c in ("name", "info"))
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview, style="Z.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.bind("<<TreeviewSelect>>", lambda e: self.show_preview())
        self.tv.tag_configure("bad", foreground=C["danger"])
        self.tv.tag_configure("done", foreground=C["acc_h"])
        self.empty = tk.Label(box, bg=C["panel"], fg=C["sub"], font=(FONT, 11), justify="center")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.empty.bind("<Button-1>", lambda e: self.pick_files())

        self.pv_title = tk.Label(left, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9), anchor="w")
        self.pv_title.grid(row=2, column=0, sticky="ew", pady=(P(10), P(4)))
        pbox = tk.Frame(left, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        pbox.grid(row=3, column=0, sticky="nsew")
        pbox.grid_columnconfigure(0, weight=1)
        pbox.grid_rowconfigure(0, weight=1)
        self.pv = ttk.Treeview(pbox, style="Z.Treeview", show="tree headings", columns=("size", "date"), selectmode="extended")
        self.pv.heading("#0", text="안에 든 파일", anchor="w")
        self.pv.heading("size", text="크기", anchor="e")
        self.pv.heading("date", text="날짜", anchor="w")
        self.pv.column("#0", width=P(360), stretch=True)
        self.pv.column("size", width=P(80), anchor="e", stretch=False)
        self.pv.column("date", width=P(130), stretch=False)
        self.pv.tag_configure("fixed", foreground=C["warn"])
        self.pv.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(pbox, orient="vertical", command=self.pv.yview, style="Z.Vertical.TScrollbar")
        sb2.grid(row=0, column=1, sticky="ns")
        self.pv.configure(yscrollcommand=sb2.set)
        self.pv.bind("<<TreeviewSelect>>", lambda e: self.refresh_action())
        self.pv.bind("<Double-1>", self.open_inner)
        self.pv_names, self.pv_arch = {}, None
        self.pv_box = pbox

    def build_right(self, body):
        P = self.P
        W = P(340)
        right = tk.Frame(body, bg=C["panel"], width=W, highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1)
        self.opts = tk.Frame(right, bg=C["panel"])
        self.opts.grid(row=0, column=0, sticky="nsew", padx=P(16), pady=(P(14), 0))
        s = self.settings
        self.v = {
            "x_where": tk.StringVar(value=s["x_where"]), "x_mode": tk.StringVar(value=s["x_mode"]),
            "x_open": tk.BooleanVar(value=s["x_open"]), "x_dir": tk.StringVar(value=s["last_dir"]),
            "c_fmt": tk.StringVar(value=s["c_fmt"]), "c_level": tk.StringVar(value=s["c_level"]),
            "c_where": tk.StringVar(value=s["c_where"]), "c_open": tk.BooleanVar(value=s["c_open"]),
            "c_dir": tk.StringVar(value=s["last_dir"]), "c_name": tk.StringVar(value=""),
            "c_pw": tk.StringVar(value=""), "c_show": tk.BooleanVar(value=False),
        }
        for k in ("x_where", "c_where", "c_fmt"):
            self.v[k].trace_add("write", lambda *a: self.show_mode())
        act = tk.Frame(right, bg=C["panel"])
        act.grid(row=1, column=0, sticky="ew")
        tk.Frame(act, bg=C["line"], height=1).pack(fill="x")
        ai = tk.Frame(act, bg=C["panel"])
        ai.pack(fill="x", padx=P(16), pady=P(12))
        self.summary = label(ai, "", wraplength=W - P(40))
        self.summary.pack(fill="x", pady=(0, P(8)))
        self.pbar = ttk.Progressbar(ai, style="Z.Horizontal.TProgressbar", maximum=1000)
        self.go = FlatButton(ai, text="", command=self.run_task, bg=C["acc"], hover=C["acc_h"], fg="white",
                             font=(FONT, 12, "bold"), pady=P(11))
        self.go.pack(fill="x")
        self.after_row = tk.Frame(ai, bg=C["panel"])
        self.after_row.pack(fill="x", pady=(P(8), 0))
        self.result_msg, self.last_out = "", None
        self.show_mode()

    def show_mode(self):
        P, v = self.P, self.v
        for w in self.opts.winfo_children():
            w.destroy()
        b = self.opts
        if self.mode.get() == "extract":
            self.add_folder_btn.pack_forget()
            label(b, "어디에 풀까요?", fg=C["text"], size=10, bold=True).pack(fill="x")
            Seg(b, [("beside", "압축파일 옆에"), ("pick", "다른 폴더에")], v["x_where"]).pack(fill="x", pady=(P(6), 0))
            if v["x_where"].get() == "pick":
                row = tk.Frame(b, bg=C["panel"])
                row.pack(fill="x", pady=(P(4), 0))
                label(row, v["x_dir"].get() or "(폴더를 골라 주세요)", wraplength=P(220)).pack(side="left", fill="x", expand=True)
                FlatButton(row, text="바꾸기", command=lambda: self.pick_dir("x_dir"), font=(FONT, 9)).pack(side="right")
            label(b, "폴더는 어떻게 만들까요?", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(16), 0))
            Seg(b, [("smart", "알아서"), ("folder", "이름 폴더에"), ("here", "그대로")], v["x_mode"]).pack(fill="x", pady=(P(6), 0))
            label(b, "알아서: 안에 폴더가 하나뿐이면 그대로, 여러 개면 압축파일 이름으로 폴더를 만들어 그 안에 풀어요.",
                  wraplength=P(300), fg=C["mute"], size=8).pack(fill="x", pady=(P(4), 0))
            check(b, "다 풀면 폴더 열기", v["x_open"]).pack(fill="x", pady=(P(14), 0))
            tip = tk.Frame(b, bg=C["surf"])
            tip.pack(fill="x", pady=(P(16), 0))
            label(tip, "깨진 한글 이름(윈도우·맥에서 만든 압축)은 자동으로 바로잡고, __MACOSX 같은 찌꺼기 파일은 빼고 풀어요.",
                  bg=C["surf"], wraplength=P(290), size=8).pack(fill="x", padx=P(10), pady=P(8))
        else:
            self.add_folder_btn.pack(side="left", padx=(P(6), 0), before=self.remove_btn)
            label(b, "어떤 형식으로?", fg=C["text"], size=10, bold=True).pack(fill="x")
            Seg(b, [("zip", "ZIP (어디서나 열림)"), ("7z", "7Z (더 작게)")], v["c_fmt"]).pack(fill="x", pady=(P(6), 0))
            label(b, "파일 이름", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(10), 0))
            row = tk.Frame(b, bg=C["panel"])
            row.pack(fill="x", pady=(P(6), 0))
            entry(row, v["c_name"], width=22).pack(side="left", fill="x", expand=True, ipady=P(4))
            label(row, "." + v["c_fmt"].get(), fg=C["sub"]).pack(side="left", padx=(P(4), 0))
            label(b, "어디에 저장할까요?", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(10), 0))
            Seg(b, [("beside", "원본 옆에"), ("pick", "다른 폴더에")], v["c_where"]).pack(fill="x", pady=(P(6), 0))
            if v["c_where"].get() == "pick":
                row = tk.Frame(b, bg=C["panel"])
                row.pack(fill="x", pady=(P(4), 0))
                label(row, v["c_dir"].get() or "(폴더를 골라 주세요)", wraplength=P(220)).pack(side="left", fill="x", expand=True)
                FlatButton(row, text="바꾸기", command=lambda: self.pick_dir("c_dir"), font=(FONT, 9)).pack(side="right")
            label(b, "압축 정도", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(10), 0))
            Seg(b, [("fast", "빠르게"), ("normal", "보통"), ("small", "작게")], v["c_level"]).pack(fill="x", pady=(P(6), 0))
            label(b, "비밀번호 (선택)", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(10), 0))
            row = tk.Frame(b, bg=C["panel"])
            row.pack(fill="x", pady=(P(6), 0))
            self.pw_entry = entry(row, v["c_pw"], width=18, show="" if v["c_show"].get() else "•")
            self.pw_entry.pack(side="left", fill="x", expand=True, ipady=P(4))
            check(row, "보기", v["c_show"], command=lambda: self.pw_entry.config(show="" if v["c_show"].get() else "•")).pack(side="left", padx=(P(6), 0))
            check(b, "다 되면 폴더 열기", v["c_open"]).pack(fill="x", pady=(P(8), 0))
        self.refresh()

    # --- 목록 ---
    def add_paths(self, paths, force_mode=None):
        paths = [os.path.abspath(p) for p in paths if p and os.path.exists(p)]
        if not paths:
            return
        arch = [p for p in paths if os.path.isfile(p) and Z.is_archive(p)]
        mode = force_mode or ("extract" if arch and len(arch) == len(paths) else "compress")
        self.result_msg = ""
        if mode == "extract":
            for p in arch:
                if p not in self.archives:
                    self.archives.append(p)
                    threading.Thread(target=self._load_info, args=(p,), daemon=True).start()
        else:
            for p in paths:
                if p not in self.items:
                    self.items.append(p)
            if not self.v["c_name"].get():
                self.v["c_name"].set(Z.default_name(self.items))
        if self.mode.get() != mode:
            self.mode.set(mode)
            self.show_mode()
        else:
            self.refresh()

    def _load_info(self, p):
        try:
            info = Z.list_archive(p, self.passwords.get(p))
        except Z.NeedPassword:
            info = {"need_pw": True, "entries": [], "fixed": 0, "kind": Z.kind_of(p)}
        except Exception as ex:  # noqa: BLE001
            info = {"error": str(ex) or "열 수 없는 파일이에요", "entries": [], "fixed": 0, "kind": Z.kind_of(p)}
        self.q.put(("info", (p, info)))

    def pick_files(self):
        if self.running:
            return
        if self.mode.get() == "extract":
            fs = filedialog.askopenfilenames(parent=self.root, title="풀 압축파일 고르기", filetypes=[
                ("압축파일", "*.zip *.7z *.rar *.tar *.gz *.tgz *.bz2 *.xz *.cab *.iso *.zipx *.001"), ("모든 파일", "*.*")])
            if fs:
                self.add_paths(list(fs), force_mode="extract")
        else:
            fs = filedialog.askopenfilenames(parent=self.root, title="압축할 파일 고르기")
            if fs:
                self.add_paths(list(fs), force_mode="compress")

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root, title="압축할 폴더 고르기")
        if d:
            self.add_paths([d], force_mode="compress")

    def pick_dir(self, key):
        d = filedialog.askdirectory(parent=self.root, title="저장할 폴더 고르기", initialdir=self.v[key].get() or None)
        if d:
            self.v[key].set(d)
            self.settings["last_dir"] = d
            self.show_mode()

    def remove_sel(self):
        if self.running:
            return
        sel = set(self.tv.selection())
        lst = self.archives if self.mode.get() == "extract" else self.items
        lst[:] = [p for p in lst if p not in sel]
        self.result_msg = ""
        self.refresh()

    def clear_all(self):
        if self.running:
            return
        if self.mode.get() == "extract":
            self.archives.clear()
        else:
            self.items.clear()
            self.v["c_name"].set("")
        self.result_msg = ""
        self.refresh()

    def refresh(self):
        ext = self.mode.get() == "extract"
        lst = self.archives if ext else self.items
        keep = set(self.tv.selection())
        self.tv.delete(*self.tv.get_children())
        self.tv.heading("info", text="상태" if ext else "위치")
        for p in lst:
            if ext:
                info = self.infos.get(p)
                size = Z.human(os.path.getsize(p)) if os.path.exists(p) else "-"
                if info is None:
                    st, tag = "살펴보는 중…", ""
                elif info.get("error"):
                    st, tag = info["error"], "bad"
                elif info.get("need_pw"):
                    st, tag = "🔒 암호 필요 (풀 때 물어봐요)", ""
                elif info.get("done"):
                    st, tag = "✓ " + info["done"], "done"
                else:
                    n = len([e for e in info["entries"] if not e["dir"]])
                    st = f"파일 {n:,}개" + (f" · 한글 이름 {info['fixed']}개 바로잡음" if info["fixed"] else "") + \
                        (" · 🔒" if info.get("encrypted") else "")
                    tag = ""
                self.tv.insert("", "end", iid=p, values=(os.path.basename(p), Z.kind_of(p), size, st), tags=(tag,))
            else:
                isdir = os.path.isdir(p)
                size = "폴더" if isdir else Z.human(os.path.getsize(p)) if os.path.exists(p) else "-"
                self.tv.insert("", "end", iid=p, values=(os.path.basename(p) or p, "폴더" if isdir else (os.path.splitext(p)[1].lstrip(".").upper() or "파일"),
                                                          "" if isdir else size, os.path.dirname(p)))
        for i in keep & set(lst):
            self.tv.selection_add(i)
        if not lst:
            self.empty.config(text=("압축파일을 여기에 끌어다 놓으세요\nZIP · 7Z · RAR · TAR · GZ · ISO …\n\n또는 눌러서 고르기" if ext
                                    else "압축할 파일·폴더를 여기에 끌어다 놓으세요\n\n또는 눌러서 고르기"))
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.empty.place_forget()
        self.count.config(text=f"{len(lst)}개" if lst else "")
        self.show_preview()
        self.refresh_action()

    def picked_inner(self):
        """미리보기에서 고른 파일(압축 안 이름). 고른 게 없으면 빈 목록"""
        if self.mode.get() != "extract" or not self.pv_arch:
            return []
        names = [self.pv_names[i] for i in self.pv.selection() if i in self.pv_names]
        # 폴더와 그 안 파일을 같이 골랐으면 폴더만
        return [n for n in names if not any(n != o and n.startswith(o + "/") for o in names)]

    def open_inner(self, e):
        """안에 든 파일을 두 번 누르면 임시 폴더에 풀어 바로 연다"""
        iid = self.pv.identify_row(e.y)
        name = self.pv_names.get(iid)
        p = self.pv_arch
        if not name or not p or (self.infos.get(p) or {}).get("need_pw") and not self.passwords.get(p):
            return
        ent = next((x for x in (self.infos.get(p) or {}).get("entries", []) if x["name"] == name), None)
        if ent and ent["dir"]:
            return
        import tempfile
        tmp = tempfile.mkdtemp(prefix="CaretZip-")

        def work():
            try:
                got = []
                Z.extract(p, tmp, "here", self.passwords.get(p), only=[name], moved_out=got)
                if got:
                    self.root.after(0, lambda: ui.open_path(got[0]))
            except Exception as ex:  # noqa: BLE001
                msg = f"열지 못했어요: {ex}"
                self.root.after(0, lambda: messagebox.showwarning(APP, msg, parent=self.root))
        threading.Thread(target=work, daemon=True).start()

    def show_preview(self):
        ext = self.mode.get() == "extract"
        self.pv.delete(*self.pv.get_children())
        self.pv_names, self.pv_arch = {}, None
        lf = self.pv_box.master
        if not ext:
            self.pv_title.config(text="")
            self.pv_box.grid_remove()
            lf.grid_rowconfigure(3, weight=0)
            return
        self.pv_box.grid()
        lf.grid_rowconfigure(3, weight=2)
        sel = self.tv.selection()
        p = sel[0] if sel else (self.archives[0] if self.archives else None)
        info = self.infos.get(p) if p else None
        if not p:
            self.pv_title.config(text="압축파일을 고르면 안에 든 파일을 미리 보여 줘요")
            return
        if not info or info.get("error") or info.get("need_pw"):
            self.pv_title.config(text=f"{os.path.basename(p)}  ·  " + ("암호를 넣어야 안을 볼 수 있어요" if info and info.get("need_pw") else "안을 볼 수 없어요" if info else "살펴보는 중…"))
            return
        ents = info["entries"]
        self.pv_arch = p
        self.pv_title.config(text=f"{os.path.basename(p)} 안의 파일  ·  {len([e for e in ents if not e['dir']]):,}개"
                                  + ("  ·  노란색은 깨진 한글을 바로잡은 이름" if info["fixed"] else "")
                                  + "  ·  골라서 일부만 풀 수 있어요 (Ctrl·Shift로 여러 개, 두 번 누르면 열기)")
        nodes = {"": ""}
        for e in sorted(ents, key=lambda x: x["name"].lower())[:3000]:
            parts = e["name"].split("/")
            for i in range(1, len(parts)):
                key = "/".join(parts[:i])
                if key not in nodes:
                    nodes[key] = self.pv.insert(nodes["/".join(parts[:i - 1])], "end", text="📁 " + parts[i - 1], open=len(ents) < 200)
                    self.pv_names[nodes[key]] = key
            key = e["name"]
            if key in nodes:
                continue
            parent = nodes.get("/".join(parts[:-1]), "")
            nodes[key] = self.pv.insert(parent, "end", text=("📁 " if e["dir"] else "") + parts[-1],
                                        values=("" if e["dir"] else Z.human(e["size"]), e["mtime"]),
                                        tags=("fixed",) if e.get("fixed") else (), open=len(ents) < 200)
            self.pv_names[nodes[key]] = key

    def refresh_action(self):
        for w in self.after_row.winfo_children():
            w.destroy()
        ext = self.mode.get() == "extract"
        lst = self.archives if ext else self.items
        if self.running:
            return
        if self.result_msg:
            self.summary.config(text=self.result_msg, fg=C["acc_h"])
            if self.last_out and os.path.exists(self.last_out):
                FlatButton(self.after_row, text="결과 폴더 열기", font=(FONT, 9),
                           command=lambda: ui.open_path(self.last_out if os.path.isdir(self.last_out) else os.path.dirname(self.last_out))).pack(side="left")
        elif not lst:
            self.summary.config(text="왼쪽에 " + ("압축파일을" if ext else "파일·폴더를") + " 끌어다 놓으세요.", fg=C["sub"])
        elif ext and self.picked_inner():
            k = len(self.picked_inner())
            self.summary.config(text=f"{os.path.basename(self.pv_arch)} 안에서 고른 {k}개만 " + ("옆에" if self.v["x_where"].get() == "beside" else "고른 폴더에") + " 풀어요.", fg=C["sub"])
        elif ext:
            n = len(lst)
            self.summary.config(text=f"압축파일 {n}개를 " + ("각각 옆에" if self.v["x_where"].get() == "beside" else "고른 폴더에") + " 풀어요.", fg=C["sub"])
        else:
            tot = 0
            for p in lst:
                if os.path.isfile(p):
                    tot += os.path.getsize(p)
            self.summary.config(text=f"{len(lst)}개를 {self.v['c_name'].get() or '압축'}.{self.v['c_fmt'].get()} 하나로 묶어요."
                                + (f"  (파일 {Z.human(tot)})" if tot else ""), fg=C["sub"])
        picked = self.picked_inner() if ext and not self.result_msg else []
        self.go.config(text=(f"고른 {len(picked)}개만 풀기" if picked else ("풀기" if ext else "압축하기") + (f"  ({len(lst)})" if ext and lst else "")))
        self.go.set_enabled(bool(lst))
        self.go.restyle(bg=C["acc"] if lst else C["surf"], hover=C["acc_h"] if lst else C["surf"],
                        fg="white" if lst else C["mute"])

    # --- 실행 ---
    def run_task(self):
        if self.running:
            self.cancel_flag = True
            return
        ext = self.mode.get() == "extract"
        if ext and not self.archives or not ext and not self.items:
            return
        v = self.v
        if ext and v["x_where"].get() == "pick" and not v["x_dir"].get():
            self.pick_dir("x_dir")
            if not v["x_dir"].get():
                return
        if not ext:
            name = v["c_name"].get().strip().rstrip(".") or Z.default_name(self.items)
            if any(c in name for c in '\\/:*?"<>|'):
                messagebox.showwarning(APP, '파일 이름에는 \\ / : * ? " < > | 를 쓸 수 없어요.', parent=self.root)
                return
            if v["c_where"].get() == "pick" and not v["c_dir"].get():
                self.pick_dir("c_dir")
                if not v["c_dir"].get():
                    return
        self.save_opts()
        self.running, self.cancel_flag, self.result_msg = True, False, ""
        self.go.config(text="취소")
        self.go.restyle(bg=C["surf2"], hover=C["danger"], fg=C["text"])
        self.pbar.pack(fill="x", before=self.go, pady=(0, self.P(8)))
        self.pbar["value"] = 0
        if ext:
            only = self.picked_inner()
            threading.Thread(target=self._do_extract, args=(only, self.pv_arch if only else None), daemon=True).start()
        else:
            threading.Thread(target=self._do_compress, args=(name,), daemon=True).start()

    def _ask_pw_sync(self, p, wrong):
        ev, box = threading.Event(), {}

        def ask():
            box["pw"] = ask_password(self.root, os.path.basename(p), wrong)
            ev.set()
        self.root.after(0, ask)
        ev.wait()
        return box.get("pw")

    def _do_extract(self, only=None, only_arch=None):
        v = self.v
        ok, fixed, last, errors = 0, 0, None, []
        lst = [only_arch] if only_arch else list(self.archives)
        for i, p in enumerate(lst):
            if self.cancel_flag:
                break
            dest = os.path.dirname(p) if v["x_where"].get() == "beside" else v["x_dir"].get()
            self.q.put(("status", f"푸는 중  {i + 1} / {len(lst)}  ·  {os.path.basename(p)}"))
            wrong = False
            while True:
                try:
                    out = Z.extract(p, dest, v["x_mode"].get(), self.passwords.get(p),
                                    progress=lambda f, i=i: self.q.put(("pct", (i + f) / len(lst))),
                                    cancel=lambda: self.cancel_flag, only=only or None)
                    info = self.infos.get(p) or {}
                    fixed += info.get("fixed", 0)
                    ok += 1
                    last = out
                    self.q.put(("done_item", (p, "다 풀었어요 → " + os.path.basename(out))))
                    break
                except Z.NeedPassword:
                    pw = self._ask_pw_sync(p, wrong)
                    if not pw:
                        errors.append(f"{os.path.basename(p)}: 암호를 넣지 않아 건너뛰었어요")
                        break
                    self.passwords[p], wrong = pw, True
                except Exception as ex:  # noqa: BLE001
                    errors.append(f"{os.path.basename(p)}: {ex}")
                    break
        if ok:
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="extract")
            if fixed:
                cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="fix_name")
        self.q.put(("finish", (done_message(ok, fixed) if ok else "", last, errors, v["x_open"].get())))

    def _do_compress(self, name):
        v = self.v
        fmt = v["c_fmt"].get()
        dest_dir = os.path.dirname(self.items[0]) if v["c_where"].get() == "beside" else v["c_dir"].get()
        dest = os.path.join(dest_dir, f"{name}.{fmt}")
        self.q.put(("status", f"압축하는 중  ·  {os.path.basename(dest)}"))
        try:
            out = Z.compress(list(self.items), dest, fmt, v["c_level"].get(), v["c_pw"].get() or None,
                             progress=lambda f: self.q.put(("pct", f)), cancel=lambda: self.cancel_flag)
            size = Z.human(os.path.getsize(out))
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="compress")
            self.q.put(("finish", (f"다 됐어요 ✓  {os.path.basename(out)}  ({size})", out, [], v["c_open"].get())))
        except Exception as ex:  # noqa: BLE001
            self.q.put(("finish", ("", None, [str(ex)], False)))

    def save_opts(self):
        for k in ("x_where", "x_mode", "x_open", "c_fmt", "c_level", "c_where", "c_open"):
            self.settings[k] = self.v[k].get()
        save_settings(self.settings)

    # --- 설정 ---
    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title(f"{APP} {APP_KO} 설정")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        f = tk.Frame(win, bg=C["bg"])
        f.pack(padx=26, pady=22)
        tk.Label(f, text=f"{APP} {VERSION}", bg=C["bg"], fg=C["text"], font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(f, text="파일은 PC 안에서만 처리하고, 원본은 바꾸지 않아요.", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 파일 정보는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        eng = Z.seven_zip()
        tk.Label(f, text="압축 엔진: 7-Zip" + ("" if eng else " (찾지 못함 · ZIP만 가능)"), bg=C["bg"], fg=C["mute"],
                 font=(FONT, 8)).pack(anchor="w", pady=(14, 0))
        tk.Label(f, text="오른쪽 클릭 메뉴는 설치할 때 켜고 끌 수 있어요. Windows 11은 '더 많은 옵션 표시' 안에 있어요.",
                 bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w")
        tk.Label(f, text="제거: Windows 설정 → 앱 → 설치된 앱 → CaretZip → 제거", bg=C["bg"], fg=C["mute"],
                 font=(FONT, 8)).pack(anchor="w")
        drow = tk.Frame(f, bg=C["bg"])
        drow.pack(fill="x", pady=(14, 0))
        is_def = default_handler(".zip")
        tk.Label(drow, text=("✔ ZIP 파일을 칼렛압축으로 열고 있어요" if is_def else "압축 파일을 두 번 누르면 칼렛압축으로 열리게 하기"),
                 bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        if not is_def:
            FlatButton(drow, text="기본 압축 프로그램으로 설정", command=open_default_apps, font=(FONT, 9)).pack(side="right")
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
                if kind == "info":
                    p, info = val
                    self.infos[p] = info
                    self.refresh()
                elif kind == "status":
                    self.summary.config(text=val, fg=C["text"])
                elif kind == "pct":
                    self.pbar["value"] = int(val * 1000)
                elif kind == "done_item":
                    p, msg = val
                    if p in self.infos:
                        self.infos[p]["done"] = msg
                    if self.tv.exists(p):
                        vals = list(self.tv.item(p, "values"))
                        vals[3] = "✓ " + msg
                        self.tv.item(p, values=vals, tags=("done",))
                elif kind == "finish":
                    msg, out, errors, open_after = val
                    self.running = False
                    self.pbar.pack_forget()
                    self.result_msg, self.last_out = msg, out
                    self.refresh()
                    if errors:
                        self.summary.config(text=(msg + "\n" if msg else "") + "\n".join(errors[:4]), fg=C["danger"] if not msg else C["warn"])
                    if out and open_after and not self.demo:
                        try:
                            open_new_window(out) if os.path.isdir(out) else ui.reveal(out)
                        except Exception:
                            pass
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
                    self.banner2.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def close(self):
        if self.running and not messagebox.askyesno(APP, "작업 중이에요. 그래도 닫을까요?"):
            return
        self.cancel_flag = True
        self.save_opts()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# 오른쪽 클릭 '여기에 풀기' — 작은 진행 창만 띄우고 끝나면 닫힌다
# ---------------------------------------------------------------------------
def quick_extract(path, mode):
    root = tk.Tk()
    root.title(f"{APP} {APP_KO}")
    root.configure(bg=C["bg"])
    root.resizable(False, False)
    k = ui.ui_scale(root)
    P = lambda n: max(1, int(round(n * k)))  # noqa: E731
    try:
        root.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
    except Exception:
        pass
    root.geometry(f"{P(420)}x{P(130)}+{(root.winfo_screenwidth() - P(420)) // 2}+{(root.winfo_screenheight() - P(130)) // 3}")
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    f = tk.Frame(root, bg=C["bg"])
    f.pack(fill="both", expand=True, padx=P(18), pady=P(16))
    t1 = tk.Label(f, text=f"푸는 중 · {os.path.basename(path)}", bg=C["bg"], fg=C["text"], font=(FONT, 10, "bold"), anchor="w")
    t1.pack(fill="x")
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure("Z.Horizontal.TProgressbar", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                 lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["surf"], thickness=P(6))
    bar = ttk.Progressbar(f, style="Z.Horizontal.TProgressbar", maximum=1000)
    bar.pack(fill="x", pady=(P(12), P(8)))
    t2 = tk.Label(f, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9), anchor="w")
    t2.pack(fill="x")
    q = queue.Queue()
    state = {"cancel": False}
    root.protocol("WM_DELETE_WINDOW", lambda: state.update(cancel=True) or root.destroy())
    s = load_settings()

    def work():
        pw, wrong = None, False
        while True:
            try:
                info = Z.list_archive(path, pw)
                got = []
                out = Z.extract(path, os.path.dirname(path), mode, pw, progress=lambda x: q.put(("pct", x)),
                                cancel=lambda: state["cancel"], moved_out=got)
                cc.ping(APP, VERSION, s.get("telemetry", True), event="extract")
                q.put(("ok", (out, info.get("fixed", 0), got)))
                return
            except Z.NeedPassword:
                ev, box = threading.Event(), {}
                root.after(0, lambda: (box.update(pw=ask_password(root, os.path.basename(path), wrong)), ev.set()))
                ev.wait()
                if not box.get("pw"):
                    q.put(("err", "암호를 넣지 않아 풀지 않았어요."))
                    return
                pw, wrong = box["pw"], True
            except Exception as ex:  # noqa: BLE001
                q.put(("err", str(ex)))
                return

    def poll():
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "pct":
                    bar["value"] = int(val * 1000)
                elif kind == "ok":
                    out, fixed, got = val
                    bar["value"] = 1000
                    t1.config(text="다 풀었어요 ✓  새 창으로 열어 드려요")
                    t2.config(text=os.path.basename(out) + (f"  ·  깨진 한글 이름 {fixed}개 바로잡음" if fixed else ""))
                    # 오른쪽 클릭으로 풀면 결과가 눈에 보이도록 항상 새 탐색기 창으로 연다.
                    # '여기에 풀기'처럼 지금 폴더에 풀었으면 풀린 항목을 골라 둔 채로 연다.
                    open_new_window(out, select=got[0] if got and os.path.normcase(out) == os.path.normcase(os.path.dirname(path)) else None)
                    root.after(1800, root.destroy)
                elif kind == "err":
                    t1.config(text="풀지 못했어요", fg=C["danger"])
                    t2.config(text=val, wraplength=P(380))
                    FlatButton(f, text="닫기", command=root.destroy, font=(FONT, 9)).pack(anchor="e", pady=(P(6), 0))
                    root.geometry("")
        except queue.Empty:
            pass
        root.after(80, poll)

    threading.Thread(target=work, daemon=True).start()
    root.after(80, poll)
    root.mainloop()


def open_new_window(folder, select=None):
    """탐색기 새 창으로 연다. select가 있으면 그 항목을 골라 둔 채로."""
    if sys.platform != "win32":
        return ui.open_path(folder)
    try:
        if select and os.path.exists(select):
            subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(select)])
        else:
            subprocess.Popen(["explorer.exe", os.path.normpath(folder)])
    except Exception:
        ui.open_path(folder)


def default_handler(ext=".zip"):
    """Windows가 이 확장자를 CaretZip으로 여는지 (사용자 선택 기준)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\{ext}\UserChoice")
        return str(winreg.QueryValueEx(k, "ProgId")[0]).startswith("CaretZip")
    except OSError:
        return False


def open_default_apps():
    """Windows는 프로그램이 기본 앱을 몰래 바꾸지 못하게 막아 두었다. 설정 화면을 열어 사용자가 고르게 한다."""
    if sys.platform != "win32":
        return
    for uri in ("ms-settings:defaultapps?registeredAppUser=CaretZip", "ms-settings:defaultapps"):
        try:
            os.startfile(uri)
            break
        except OSError:
            continue
    messagebox.showinfo(APP, "Windows 설정이 열려요.\n\nWindows 11: 칼렛압축 화면에서 .zip · .7z · .rar 등을 눌러 칼렛압축을 고르세요.\n"
                             "Windows 10: '파일 형식별 기본 앱 선택'에서 .zip 등을 칼렛압축으로 바꾸세요.\n\n"
                             "또는 압축 파일을 오른쪽 클릭 → 연결 프로그램 → 다른 앱 선택 → 칼렛압축 → '항상'을 눌러도 돼요.")


def selftest():
    import tempfile
    import zipfile
    out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
    try:
        d = tempfile.mkdtemp(prefix="cz_selftest_")
        src = os.path.join(d, "원본 폴더")
        os.makedirs(os.path.join(src, "하위"))
        with open(os.path.join(src, "하위", "문서.txt"), "w", encoding="utf-8") as f:
            f.write("가나다" * 500)
        # 1) 윈도우 옛 방식(CP949) 이름의 ZIP → 한글 바로잡기
        legacy = os.path.join(d, "legacy.zip")
        raw = "견적서/계약서.txt".encode("cp949")
        ph = "A" * len(raw)
        with zipfile.ZipFile(legacy, "w") as zf:
            zf.writestr(ph, b"hello")
        b = open(legacy, "rb").read().replace(ph.encode(), raw)
        open(legacy, "wb").write(b)
        info = Z.list_archive(legacy)
        assert info["fixed"] == 1 and info["entries"][0]["name"] == "견적서/계약서.txt", info
        res = Z.extract(legacy, os.path.join(d, "x1"))
        assert os.path.exists(os.path.join(res, "계약서.txt")), res
        # 2) ZIP 만들기 → 풀기
        z = Z.compress([src], os.path.join(d, "결과.zip"))
        assert Z.list_archive(z)["entries"]
        got = []
        part = os.path.join(d, "part")
        os.makedirs(part, exist_ok=True)
        Z.extract(z, part, "smart", only=[Z.list_archive(z)["entries"][-1]["name"]], moved_out=got)
        assert len(got) == 1 and os.path.exists(got[0]), got  # 고른 파일만 풀기
        # 3) 7-Zip 엔진: 7Z 만들기 → 풀기, 암호
        assert Z.seven_zip(), "7-Zip 엔진 없음"
        s7 = Z.compress([src], os.path.join(d, "결과.7z"), fmt="7z", password="1234")
        try:
            Z.extract(s7, os.path.join(d, "x2"))
            raise AssertionError("암호 없이 풀림")
        except Z.NeedPassword:
            pass
        r2 = Z.extract(s7, os.path.join(d, "x2"), password="1234")
        assert os.path.exists(os.path.join(r2, "하위", "문서.txt")), r2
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


def main():
    if "--selftest" in sys.argv:
        selftest()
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
    for flag, mode in (("--extract-here", "here"), ("--extract-smart", "smart"), ("--extract-folder", "folder")):
        if flag in sys.argv and args:
            quick_extract(os.path.abspath(args[0]), mode)
            return
    mode = "compress" if "--compress" in sys.argv else None
    if not ui.single_instance(APP):
        ui.send_to_running(APP, (["--compress"] if mode else []) + [os.path.abspath(a) for a in args])
        return
    App(files=args, mode=mode, demo="--demo" in sys.argv).run()


if __name__ == "__main__":
    main()
