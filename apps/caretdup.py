# -*- coding: utf-8 -*-
"""
CaretDup 1  -  by caretsoft
중복 사진·파일 정리, 큰 파일 찾기, 다운로드 폴더 정리 윈도우 프로그램 (한글 이름 칼렛정리)

  - 중복 파일: 내용이 완전히 같은 파일 묶음 (이름이 달라도 찾음), 하나만 남기고 자동 선택
  - 비슷한 사진: 크기·화질·형식만 다른 같은 사진 (카톡으로 받은 사진, 보정 전후 등)
  - 큰 파일: 100MB 이상 등 공간을 많이 차지하는 파일
  - 다운로드 정리: 다 쓴 설치 파일, 이미 푼 압축 파일, 받다 만 파일, (1) 중복 다운로드
  - 지우기는 휴지통으로만(되돌릴 수 있음). 누를 때만 일하고 상주하지 않음. 파일은 PC 밖으로 보내지 않음
"""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

import caretcore as cc
import caretui as ui
import dupengine as D
from caretui import C, FONT, FlatButton

APP = "CaretDup"
APP_KO = "칼렛정리"
VERSION = "1.1.2"
ICON = "banners/caretdup_icon.png"
HELP_URL = "https://caretsoft.co.kr/dup"
SPEC = ui.AppSpec(APP, VERSION, "중복 사진·큰 파일 정리", ICON, sendto=False,
                  tips=["찾은 파일은 하나만 남기고 자동으로 골라 둬요. 지우기 전에 한 번 더 확인하세요.",
                        "지운 파일은 휴지통으로 가요. 잘못 지웠으면 휴지통에서 되살리면 돼요."],
                  privacy="파일은 PC 밖으로 전송되지 않아요.")
MODES = [("dup", "중복 파일"), ("similar", "비슷한 사진"), ("big", "큰 파일"), ("junk", "다운로드 정리")]
DEFAULTS = {"mode": "dup", "folders": [], "min_kb": 10, "big_mb": 100, "sim": 6, "telemetry": True}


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


class Seg(tk.Frame):
    def __init__(self, master, items, var, command=None, bg=None, font=9, pady=5):
        super().__init__(master, bg=bg or C["panel"])
        self.var, self.command, self.btns = var, command, {}
        for i, (val, lab) in enumerate(items):
            b = FlatButton(self, text=lab, font=(FONT, font), padx=10, pady=pady, command=lambda v=val: self.pick(v))
            b.grid(row=0, column=i, sticky="ew", padx=(0, 3))
            self.grid_columnconfigure(i, weight=1, uniform="s")
            self.btns[val] = b
        var.trace_add("write", lambda *a: self.paint())
        self.paint()

    def pick(self, v):
        self.var.set(v)
        if self.command:
            self.command()

    def paint(self):
        cur = str(self.var.get())
        for v, b in self.btns.items():
            on = str(v) == cur
            b.restyle(bg=C["acc"] if on else C["surf"], hover=C["acc_h"] if on else C["surf2"], fg="white" if on else C["text"])


def label(master, text, fg=None, size=9, bold=False, bg=None, **kw):
    return tk.Label(master, text=text, bg=bg or C["panel"], fg=fg or C["sub"], font=(FONT, size, "bold" if bold else "normal"),
                    anchor="w", justify="left", **kw)


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["panel"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["panel"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def when(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


class App:
    def __init__(self, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = s = load_settings()
        self.folders = [f for f in s.get("folders") or [] if os.path.isdir(f)] or D.default_folders()
        self.q = queue.Queue()
        self.running = False
        self.cancel = False
        self.items = {}            # iid → item
        self.picked = set()        # 고른 파일 (normcase 경로)
        self.result_mode = None
        self._thumb = None
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self.v = {"mode": tk.StringVar(value=s["mode"]), "big_mb": tk.StringVar(value=str(s["big_mb"])),
                  "min_kb": tk.StringVar(value=str(s["min_kb"])), "sim": tk.StringVar(value=str(s["sim"]))}
        self.v["mode"].trace_add("write", lambda *a: self.show_mode())
        self._style()
        self.build()
        ui.fit_window(r, self.P(1120), self.P(740), self.P(960), self.P(620))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.after(100, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.add_folders)
            self.remote.start()
            cc.ping(APP, VERSION, s.get("telemetry", True))

    def _style(self):
        P = self.P
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("D.Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                     bordercolor=C["panel"], borderwidth=0, rowheight=P(28), font=(FONT, 9))
        st.configure("D.Treeview.Heading", background=C["surf"], foreground=C["sub"], relief="flat", borderwidth=0,
                     font=(FONT, 9, "bold"), padding=(P(6), P(4)))
        st.map("D.Treeview", background=[("selected", "#1f5f4a")], foreground=[("selected", "white")])
        st.map("D.Treeview.Heading", background=[("active", C["surf2"])])
        st.configure("D.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0, arrowcolor=C["sub"],
                     relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"], bordercolor=C["panel"], arrowsize=P(12))
        st.configure("D.Horizontal.TProgressbar", background=C["acc"], troughcolor=C["surf"], bordercolor=C["surf"],
                     lightcolor=C["acc"], darkcolor=C["acc"])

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
        tk.Label(tt, text=APP, bg=C["bg"], fg=C["text"], font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(tt, text=f"{APP_KO} · 중복 사진·큰 파일·다운로드 찌꺼기를 찾아 휴지통으로", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w")
        FlatButton(head, text="설정", command=self.open_settings, font=(FONT, 9)).pack(side="right")
        FlatButton(head, text="사용법", command=lambda: webbrowser.open(HELP_URL), font=(FONT, 9)).pack(side="right", padx=P(6))
        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=1, column=0, sticky="ew", padx=P(20))
        self.render_topbar()

        body = tk.Frame(r, bg=C["bg"])
        body.grid(row=2, column=0, sticky="nsew", padx=P(20), pady=(P(4), 0))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=0, minsize=P(320))
        body.grid_rowconfigure(0, weight=1)
        self.build_left(body)
        self.build_right(body)
        foot = tk.Frame(r, bg=C["bg"])
        foot.grid(row=3, column=0, sticky="ew", padx=P(20), pady=(P(10), P(12)))
        self.banner = ui.BannerRow(foot, self.remote, height=P(52), gap=P(10))
        self.banner.pack(anchor="center")
        self.show_mode()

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
                w.bind("<Button-1>", lambda e, u=upd: ui.start_update(self.root, SPEC, u, lambda t: self.upd_label.config(text=t)))
        note = self.remote.notice()
        if note:
            nl = tk.Label(self.topbar, text=cc.tr("공지  ") + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT, 8), anchor="w")
            nl.pack(fill="x", pady=(0, self.P(6)))
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.config(cursor="hand2")
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

    def build_left(self, body):
        P = self.P
        L = tk.Frame(body, bg=C["bg"])
        L.grid(row=0, column=0, sticky="nsew", padx=(0, P(14)))
        L.grid_columnconfigure(0, weight=1)
        L.grid_rowconfigure(2, weight=1)
        bar = tk.Frame(L, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(8)))
        Seg(bar, MODES, self.v["mode"], bg=C["bg"], font=10, pady=P(6)).pack(side="left")
        # 찾을 폴더
        fb = tk.Frame(L, bg=C["bg"])
        fb.grid(row=1, column=0, sticky="ew", pady=(0, P(8)))
        self.folder_lab = label(fb, "", bg=C["bg"], fg=C["text"])
        self.folder_lab.pack(side="left", fill="x", expand=True)
        FlatButton(fb, text="＋ 폴더", command=self.pick_folder, font=(FONT, 9)).pack(side="right")
        FlatButton(fb, text="기본 폴더로", command=self.reset_folders, font=(FONT, 9)).pack(side="right", padx=(0, P(6)))
        box = tk.Frame(L, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.grid(row=2, column=0, sticky="nsew")
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        self.tv = ttk.Treeview(box, style="D.Treeview", show="tree headings", selectmode="browse",
                               columns=("chk", "size", "date", "info"))
        self.tv.heading("#0", text="파일", anchor="w")
        self.tv.column("#0", width=P(360), stretch=True)
        for c, t, w, a in (("chk", "지울까", 64, "center"), ("size", "크기", 90, "e"), ("date", "날짜", 96, "center"),
                           ("info", "", 220, "w")):
            self.tv.heading(c, text=t, anchor=a)
            self.tv.column(c, width=P(w), anchor=a, stretch=c == "info")
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview, style="D.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.tag_configure("grp", background=C["surf"], foreground=C["sub"])
        self.tv.tag_configure("on", foreground="#ff8f8f")
        self.tv.tag_configure("keep", foreground="#8ce99a")
        self.tv.bind("<Button-1>", self.on_click)
        self.tv.bind("<space>", lambda e: self.toggle(self.tv.focus()))
        self.tv.bind("<Double-1>", lambda e: self.open_sel())
        self.tv.bind("<<TreeviewSelect>>", lambda e: self.show_preview())
        self.empty = tk.Label(box, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 11), justify="center")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")

    def build_right(self, body):
        P = self.P
        Rt = tk.Frame(body, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        Rt.grid(row=0, column=1, sticky="nsew")
        top = tk.Frame(Rt, bg=C["panel"])
        top.pack(fill="x", padx=P(16), pady=(P(14), 0))
        self.desc = label(top, "", wraplength=P(290), fg=C["text"])
        self.desc.pack(anchor="w")
        self.opt = tk.Frame(top, bg=C["panel"])
        self.opt.pack(fill="x", pady=(P(10), 0))
        self.go = FlatButton(top, text="찾기", command=self.start, bg=C["acc"], hover=C["acc_h"], fg="white",
                             font=(FONT, 13, "bold"), pady=P(10))
        self.go.pack(fill="x", pady=(P(12), 0))
        self.pbar = ttk.Progressbar(top, mode="determinate", style="D.Horizontal.TProgressbar", maximum=1.0)
        self.status = label(top, "", wraplength=P(290))
        self.status.pack(anchor="w", pady=(P(8), 0))
        # 미리보기
        self.pv = tk.Label(Rt, bg=C["canvas"], fg=C["mute"], text="", font=(FONT, 9))
        self.pv.pack(fill="both", expand=True, padx=P(16), pady=(P(10), P(6)))
        self.pv_info = label(Rt, "", wraplength=P(290))
        self.pv_info.pack(fill="x", padx=P(16))
        row = tk.Frame(Rt, bg=C["panel"])
        row.pack(fill="x", padx=P(16), pady=(P(6), 0))
        FlatButton(row, text="열기", command=self.open_sel, font=(FONT, 9)).pack(side="left")
        FlatButton(row, text="폴더에서 보기", command=self.reveal_sel, font=(FONT, 9)).pack(side="left", padx=P(6))
        # 아래: 고른 것 · 지우기
        bottom = tk.Frame(Rt, bg=C["panel"])
        bottom.pack(fill="x", side="bottom", padx=P(16), pady=(P(10), P(14)))
        sel_row = tk.Frame(bottom, bg=C["panel"])
        sel_row.pack(fill="x", pady=(0, P(6)))
        self.auto_btn = FlatButton(sel_row, text="하나만 남기고 고르기", command=self.auto_select, font=(FONT, 9))
        self.auto_btn.pack(side="left")
        FlatButton(sel_row, text="모두 해제", command=self.select_none, font=(FONT, 9)).pack(side="left", padx=P(6))
        self.sum_lab = label(bottom, "", fg=C["text"], size=10, bold=True)
        self.sum_lab.pack(fill="x", pady=(0, P(8)))
        self.del_btn = FlatButton(bottom, text="고른 파일 휴지통으로", command=self.delete, bg=C["danger"], hover="#ff8787",
                                  fg="white", font=(FONT, 12, "bold"), pady=P(10))
        self.del_btn.pack(fill="x")
        self.refresh_sum()

    def show_mode(self):
        m = self.v["mode"].get()
        P = self.P
        for w in self.opt.winfo_children():
            w.destroy()
        desc = {"dup": "이름이 달라도 내용이 완전히 같은 파일을 찾아요. 묶음마다 원본 하나는 남겨요.",
                "similar": "크기·화질·형식만 다른 같은 사진을 찾아요 (카톡으로 받은 사진, 보정 전후, 연속 촬영). 가장 큰 사진을 남겨요.",
                "big": "공간을 많이 차지하는 큰 파일을 큰 순서로 보여 줘요. 지울지는 직접 골라 주세요.",
                "junk": "다운로드 폴더의 다 쓴 설치 파일, 이미 푼 압축 파일, 받다 만 파일, (1) 중복 다운로드를 찾아요."}[m]
        self.desc.config(text=desc)
        if m == "dup":
            r = tk.Frame(self.opt, bg=C["panel"])
            r.pack(fill="x")
            label(r, "이보다 작은 파일은 빼기").pack(anchor="w")
            Seg(r, [("1", "1KB"), ("10", "10KB"), ("100", "100KB"), ("1000", "1MB")], self.v["min_kb"]).pack(fill="x", pady=(P(4), 0))
        elif m == "similar":
            r = tk.Frame(self.opt, bg=C["panel"])
            r.pack(fill="x")
            label(r, "얼마나 비슷해야").pack(anchor="w")
            Seg(r, [("3", "거의 같음"), ("6", "보통"), ("8", "느슨하게")], self.v["sim"]).pack(fill="x", pady=(P(4), 0))
        elif m == "big":
            r = tk.Frame(self.opt, bg=C["panel"])
            r.pack(fill="x")
            label(r, "이 크기 이상").pack(anchor="w")
            Seg(r, [("50", "50MB"), ("100", "100MB"), ("500", "500MB"), ("1024", "1GB")], self.v["big_mb"]).pack(fill="x", pady=(P(4), 0))
        self.auto_btn.config(text="찾은 것 모두 고르기" if m == "junk" else "하나만 남기고 고르기")
        if m in ("big",):
            self.auto_btn.pack_forget()
        else:
            self.auto_btn.pack(side="left")
        self.refresh_folders()
        if self.result_mode != m:
            self.clear_results()

    def refresh_folders(self):
        m = self.v["mode"].get()
        if m == "junk":
            d = D.known_folder("Downloads")
            self.folder_lab.config(text=cc.tr("찾는 곳: ") + (d or cc.tr("다운로드 폴더 없음")))
            return
        names = [os.path.basename(f.rstrip("\\/")) or f for f in self.folders]
        self.folder_lab.config(text=cc.tr("찾는 곳: ") + (", ".join(names) if names else cc.tr("폴더를 추가해 주세요")))

    def clear_results(self):
        self.tv.delete(*self.tv.get_children())
        self.items, self.picked = {}, set()
        self.result_mode = None
        self.empty.config(text="오른쪽 '찾기'를 누르면 시작해요\n폴더를 창에 끌어다 놓아도 돼요")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.show_preview()
        self.refresh_sum()

    # --- 폴더 ---
    def add_folders(self, paths):
        added = False
        for p in paths:
            p = p if os.path.isdir(p) else os.path.dirname(p)
            if p and os.path.isdir(p) and os.path.normcase(p) not in {os.path.normcase(x) for x in self.folders}:
                self.folders.append(p)
                added = True
        if added:
            if self.v["mode"].get() == "junk":
                self.v["mode"].set("dup")
            self.save()
            self.refresh_folders()

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root, title="찾을 폴더 고르기")
        if d:
            if len(self.folders) == len(D.default_folders()) and set(map(os.path.normcase, self.folders)) == set(map(os.path.normcase, D.default_folders())):
                self.folders = []
            self.add_folders([d])

    def reset_folders(self):
        self.folders = D.default_folders()
        self.save()
        self.refresh_folders()

    # --- 찾기 ---
    def start(self):
        if self.running:
            self.cancel = True
            self.go.config(text="멈추는 중…")
            return
        m = self.v["mode"].get()
        if m != "junk" and not self.folders:
            messagebox.showinfo(APP, "찾을 폴더를 먼저 추가해 주세요.", parent=self.root)
            return
        self.save()
        self.clear_results()
        self.running, self.cancel = True, False
        self.go.config(text="멈추기")
        self.pbar.pack(fill="x", pady=(self.P(8), 0), before=self.status)
        self.pbar.config(mode="indeterminate")
        self.pbar.start(12)
        self.status.config(text="찾는 중이에요…", fg=C["text"])
        self.empty.config(text="찾는 중이에요…")
        folders = list(self.folders)
        v = {k: self.v[k].get() for k in self.v}

        def prog(frac, text):
            self.q.put(("prog", (frac, text)))

        def work():
            t0 = time.time()
            try:
                stop = lambda: self.cancel  # noqa: E731
                if m == "dup":
                    res = D.find_duplicates(folders, int(v["min_kb"]) * 1024, stop, prog)
                elif m == "similar":
                    res = D.find_similar(folders, int(v["sim"]), stop, prog)
                elif m == "big":
                    res = D.find_big(folders, int(v["big_mb"]), 300, stop, prog)
                else:
                    res = D.find_junk(None, cancel=stop, progress=prog)
                self.q.put(("done", (m, res, time.time() - t0)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("fail", str(ex)[:160]))
        threading.Thread(target=work, daemon=True).start()

    def fill(self, m, res):
        self.result_mode = m
        tv = self.tv
        tv.delete(*tv.get_children())
        self.items = {}
        n = 0
        if m in ("dup", "similar"):
            for gi, g in enumerate(res[:2000]):
                waste = sum(x["size"] for x in g[1:])
                gid = tv.insert("", "end", text=f"  {os.path.basename(g[0]['path'])}  외 {len(g) - 1}개",
                                values=("", D.human(waste), "", cc.tr("남는 공간") if m == "dup" else cc.tr(f"비슷한 사진 {len(g)}장")),
                                open=gi < 60, tags=("grp",))
                for i, it in enumerate(g):
                    it["group"] = gid
                    it["first"] = i == 0
                    iid = tv.insert(gid, "end", text="  " + os.path.basename(it["path"]),
                                    values=("", D.human(it["size"]), when(it["mtime"]), os.path.dirname(it["path"])))
                    self.items[iid] = it
                    n += 1
            self.picked = D.auto_pick(res)
        else:
            for it in res:
                iid = tv.insert("", "end", text="  " + os.path.basename(it["path"]),
                                values=("", D.human(it["size"]), when(it["mtime"]), it.get("reason") or os.path.dirname(it["path"])))
                self.items[iid] = it
                n += 1
            self.picked = {os.path.normcase(x["path"]) for x in res} if m == "junk" else set()
        self.paint_checks()
        if n:
            self.empty.place_forget()
        else:
            self.empty.config(text={"dup": "중복 파일이 없어요 👍", "similar": "비슷한 사진이 없어요 👍",
                                    "big": "그 크기 이상인 파일이 없어요", "junk": "정리할 파일이 없어요 👍"}[m])
        return n

    # --- 고르기 ---
    def paint_checks(self):
        for iid, it in self.items.items():
            on = os.path.normcase(it["path"]) in self.picked
            tags = ("on",) if on else (("keep",) if it.get("first") else ())
            self.tv.item(iid, values=("☑" if on else "☐",) + tuple(self.tv.item(iid, "values"))[1:], tags=tags)
        self.refresh_sum()

    def on_click(self, e):
        iid = self.tv.identify_row(e.y)
        if iid and self.tv.identify_column(e.x) == "#1" and iid in self.items:
            self.toggle(iid)
            return "break"

    def toggle(self, iid):
        it = self.items.get(iid)
        if not it:
            return
        k = os.path.normcase(it["path"])
        if k in self.picked:
            self.picked.discard(k)
        else:
            self.picked.add(k)
            g = it.get("group")
            if g and all(os.path.normcase(self.items[c]["path"]) in self.picked for c in self.tv.get_children(g)):
                self.picked.discard(k)
                messagebox.showinfo(APP, "한 묶음의 파일을 모두 지울 수는 없어요. 하나는 남겨 주세요.", parent=self.root)
        self.paint_checks()

    def auto_select(self):
        if self.result_mode in ("dup", "similar"):
            self.picked = set()
            for g in self.tv.get_children(""):
                kids = self.tv.get_children(g)
                for c in kids[1:]:
                    self.picked.add(os.path.normcase(self.items[c]["path"]))
        elif self.result_mode == "junk":
            self.picked = {os.path.normcase(x["path"]) for x in self.items.values()}
        self.paint_checks()

    def select_none(self):
        self.picked = set()
        self.paint_checks()

    def refresh_sum(self):
        sel = [x for x in self.items.values() if os.path.normcase(x["path"]) in self.picked]
        size = sum(x["size"] for x in sel)
        self.sum_lab.config(text=f"{len(sel):,}개 고름 · {D.human(size)} 비워져요" if sel else "지울 파일을 고르세요 (☐ 누르기)")
        self.del_btn.set_enabled(bool(sel) and not self.running)

    # --- 미리보기 ---
    def cur_item(self):
        return self.items.get(self.tv.focus())

    def show_preview(self):
        it = self.cur_item()
        self._thumb = None
        if not it:
            self.pv.config(image="", text="파일을 누르면 여기에 보여요")
            self.pv_info.config(text="")
            return
        p = it["path"]
        self.pv_info.config(text=f"{os.path.basename(p)}\n{D.human(it['size'])} · {when(it['mtime'])}\n{os.path.dirname(p)}")
        if os.path.splitext(p)[1].lower() in D.IMG_EXT:
            try:
                with Image.open(p) as im:
                    im.draft("RGB", (800, 800))
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    w = max(100, self.pv.winfo_width() - 8)
                    h = max(100, min(self.pv.winfo_height() - 8, self.P(170)))  # 아래 단추가 밀려나지 않게
                    im.thumbnail((w, h))
                    self._thumb = ImageTk.PhotoImage(im)
                self.pv.config(image=self._thumb, text="")
                return
            except Exception:  # noqa: BLE001
                pass
        self.pv.config(image="", text=os.path.splitext(p)[1].upper().lstrip(".") or "파일")

    def open_sel(self):
        it = self.cur_item()
        if it and os.path.exists(it["path"]):
            ui.open_path(it["path"])

    def reveal_sel(self):
        it = self.cur_item()
        if it and os.path.exists(it["path"]):
            ui.reveal(it["path"])

    # --- 지우기 ---
    def delete(self):
        sel = [x for x in self.items.values() if os.path.normcase(x["path"]) in self.picked]
        if not sel:
            return
        size = sum(x["size"] for x in sel)
        if not messagebox.askyesno(APP, f"고른 파일 {len(sel):,}개({D.human(size)})를 휴지통으로 보낼까요?\n\n"
                                        "휴지통에서 언제든 되살릴 수 있어요.", parent=self.root):
            return
        self.del_btn.set_enabled(False)
        self.status.config(text="휴지통으로 보내는 중…", fg=C["text"])

        def work():
            failed = D.to_recycle_bin([x["path"] for x in sel])
            self.q.put(("deleted", (sel, failed)))
        threading.Thread(target=work, daemon=True).start()

    def after_delete(self, sel, failed):
        failed = {os.path.normcase(p) for p in failed}
        gone = [x for x in sel if os.path.normcase(x["path"]) not in failed]
        for iid, it in list(self.items.items()):
            if it in gone:
                self.tv.delete(iid)
                del self.items[iid]
        for g in self.tv.get_children(""):
            if self.tv.get_children(g) == () and self.result_mode in ("dup", "similar"):
                self.tv.delete(g)
            elif self.result_mode in ("dup", "similar") and len(self.tv.get_children(g)) == 1:
                self.tv.delete(g)
                for iid in [i for i, x in self.items.items() if x.get("group") == g]:
                    del self.items[iid]
        self.picked -= {os.path.normcase(x["path"]) for x in gone}
        self.refresh_sum()
        freed = sum(x["size"] for x in gone)
        msg = f"{len(gone):,}개 · {D.human(freed)}를 휴지통으로 보냈어요 ✓"
        if failed:
            msg += f"  (열려 있는 파일 {len(failed)}개는 못 지웠어요)"
        self.status.config(text=msg, fg=C["acc_h"])
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="dup_clean_" + (self.result_mode or ""))

    # --- 기타 ---
    def save(self):
        s = self.settings
        s["mode"] = self.v["mode"].get()
        s["folders"] = self.folders
        for k in ("min_kb", "big_mb", "sim"):
            try:
                s[k] = int(self.v[k].get())
            except ValueError:
                pass
        save_settings(s)

    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title(f"{APP} 설정")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        f = tk.Frame(win, bg=C["bg"])
        f.pack(padx=26, pady=22)
        tk.Label(f, text=f"{APP} {VERSION}", bg=C["bg"], fg=C["text"], font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(f, text="누를 때만 찾고, 지운 파일은 휴지통으로 가요. 파일은 PC 밖으로 보내지 않아요.", bg=C["bg"],
                 fg=C["sub"], font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 파일 정보는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        cc.i18n.lang_row(f, bg=C["bg"], fg=C["text"], sub=C["sub"], font=(FONT, 10)).pack(anchor="w", pady=(8, 0))
        for t in ("Windows·Program Files·AppData 같은 시스템 폴더와 숨김 파일은 찾지 않아요.",
                  "OneDrive 등 클라우드에만 있는 파일은 내려받지 않도록 건너뛰어요.",
                  "제거: Windows 설정 → 앱 → 설치된 앱 → CaretDup → 제거"):
            tk.Label(f, text=t, bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w", pady=(4, 0))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(16, 0))
        lk = tk.Label(row, text="caretsoft.co.kr  ·  cs@caretbio.com", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(ui.HOME_URL))

        def ok():
            self.settings["telemetry"] = bool(tel.get())
            save_settings(self.settings)
            win.destroy()
        FlatButton(row, text="확인", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"), padx=22).pack(side="right")

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "prog":
                    frac, text = val
                    if frac is not None:
                        if str(self.pbar.cget("mode")) != "determinate":
                            self.pbar.stop()
                            self.pbar.config(mode="determinate")
                        self.pbar["value"] = frac
                    self.status.config(text=text)
                elif kind in ("done", "fail"):
                    self.running = False
                    self.pbar.stop()
                    self.pbar.pack_forget()
                    self.go.config(text="다시 찾기")
                    if kind == "done":
                        m, res, sec = val
                        n = self.fill(m, res)
                        waste = sum(sum(x["size"] for x in g[1:]) for g in res) if m in ("dup", "similar") else sum(x["size"] for x in res)
                        what = {"dup": f"중복 묶음 {len(res):,}개", "similar": f"비슷한 사진 묶음 {len(res):,}개",
                                "big": f"큰 파일 {n:,}개", "junk": f"정리 후보 {n:,}개"}[m]
                        self.status.config(text=cc.tr(what) + " · " + (cc.tr(f"{D.human(waste)} 비울 수 있어요") if m != 'big' else D.human(waste))
                                            + (cc.tr(" (멈춤)") if self.cancel else "") + " · " + cc.tr(f"{sec:.0f}초"), fg=C["acc_h"] if n else C["sub"])
                        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="dup_scan_" + m)
                    else:
                        self.status.config(text=cc.tr("문제가 생겼어요: ") + val, fg=C["danger"])
                    self.refresh_sum()
                elif kind == "deleted":
                    self.after_delete(*val)
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def close(self):
        self.cancel = True
        self.save()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def selftest():
    import shutil
    import tempfile
    out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
    try:
        from PIL import ImageDraw
        d = tempfile.mkdtemp(prefix="cs_selftest_")
        os.makedirs(os.path.join(d, "a", "b"))
        data = os.urandom(200000)
        for p in ("a/x.bin", "a/b/x (1).bin"):
            with open(os.path.join(d, p), "wb") as f:
                f.write(data)
        with open(os.path.join(d, "a", "y.bin"), "wb") as f:
            f.write(os.urandom(200000))
        im = Image.new("RGB", (900, 600), "white")
        dr = ImageDraw.Draw(im)
        for i in range(24):
            dr.ellipse((i * 30, i * 18, i * 30 + 140, i * 18 + 100), fill=(i * 10, 120, 230 - i * 8))
        im = Image.blend(im, Image.effect_noise((900, 600), 40).convert("RGB"), 0.15)
        im.save(os.path.join(d, "a", "p.jpg"), quality=95)
        im.resize((450, 300)).save(os.path.join(d, "a", "b", "p_kakao.jpg"), quality=70)
        g = D.find_duplicates([d])
        assert len(g) == 1 and os.path.basename(g[0][0]["path"]) == "x.bin", g
        s = D.find_similar([d])
        assert len(s) == 1 and len(s[0]) == 2, s
        assert {os.path.basename(x["path"]) for x in D.find_big([d], 0.1)} >= {"x.bin", "x (1).bin", "y.bin"}
        assert D.to_recycle_bin([g[0][1]["path"]]) == [] and not os.path.exists(g[0][1]["path"])
        assert ui.app_mark(ICON, 32).size == (32, 32)
        shutil.rmtree(d, ignore_errors=True)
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
        ui.send_to_running(APP, [])
        return
    App(demo="--demo" in sys.argv).run()


if __name__ == "__main__":
    main()
