# -*- coding: utf-8 -*-
"""
CaretSheet 1  -  by caretsoft
엑셀 합치기 · 나누기 윈도우 프로그램 (한글 이름 칼렛시트)

  - 합치기: 엑셀(XLSX·XLS)·CSV 여러 개를 한 시트로 (제목 줄은 한 번만, 열 순서가 달라도 제목끼리 맞춤,
            원본 파일 이름 열) 또는 파일마다 한 시트씩 한 파일로
  - 나누기: 열 값마다(지역·거래처·담당자) · N줄씩 · 시트마다 → 파일 여러 개 또는 한 파일 안 시트 여러 개
  - CSV 한글 깨짐(CP949) 자동 처리, 결과는 엑셀에서 바로 열리는 XLSX (CSV도 가능)
  - 원본은 바꾸지 않고, 파일은 PC 밖으로 전송하지 않음
"""
import json
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

import caretcore as cc
import caretui as ui
import sheetengine as S
from caretui import C, FONT, FlatButton

APP = "CaretSheet"
APP_KO = "칼렛시트"
VERSION = "1.0.0"
ICON = "banners/caretsheet_icon.png"
HELP_URL = "https://caretsoft.co.kr/sheet"
SPEC = ui.AppSpec(APP, VERSION, "엑셀 합치기·나누기", ICON, sendto=True,
                  tips=["엑셀 파일이나 폴더를 창에 끌어다 놓으면 바로 목록에 들어가요.",
                        "열 순서가 달라도 제목이 같으면 알아서 맞춰 합쳐요."],
                  privacy="파일은 PC 밖으로 전송되지 않아요.")

DEFAULTS = {"mode": "merge", "m_how": "one", "m_sheets": "all", "header": 1, "source": True, "match": True,
            "s_how": "column", "s_count": 1000, "s_target": "files", "fmt": "xlsx", "open_after": True, "telemetry": True}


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
            b = FlatButton(self, text=lab, font=(FONT, font), padx=8, pady=pady, command=lambda v=val: self.pick(v))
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


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["panel"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["panel"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


def label(master, text, fg=None, size=9, bold=False, bg=None, **kw):
    return tk.Label(master, text=text, bg=bg or C["panel"], fg=fg or C["sub"], font=(FONT, size, "bold" if bold else "normal"),
                    anchor="w", justify="left", **kw)


def friendly(ex):
    t = str(ex)
    if isinstance(ex, PermissionError) or "Permission denied" in t:
        return "파일이 엑셀에서 열려 있어요. 엑셀을 닫고 다시 해 주세요."
    if "zip" in t.lower() or "not a zip" in t.lower():
        return "엑셀 파일이 아니거나 손상됐어요 (암호 걸린 파일은 암호를 풀고 넣어 주세요)."
    return t[:160]


class App:
    def __init__(self, files=None, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = s = load_settings()
        self.q = queue.Queue()
        self.files = []            # [{path, sheets:[(name, nrows, ncols)], err}]
        self.cache = {}            # path → [Sheet]
        self.running = False
        self.last_out = None
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        V, B = (lambda v: tk.StringVar(value=str(v))), (lambda v: tk.BooleanVar(value=bool(v)))
        self.v = {"mode": V(s["mode"]), "m_how": V(s["m_how"]), "m_sheets": V(s["m_sheets"]), "header": V(s["header"]),
                  "source": B(s["source"]), "match": B(s["match"]), "s_how": V(s["s_how"]), "s_count": V(s["s_count"]),
                  "s_target": V(s["s_target"]), "fmt": V(s["fmt"]), "open_after": B(s["open_after"]),
                  "s_sheet": V(""), "s_col": V("")}
        for k, var in self.v.items():
            var.trace_add("write", lambda *a, k=k: self.changed(k))
        self.build()
        ui.fit_window(r, self.P(1100), self.P(720), self.P(960), self.P(620))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.after(100, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.add_paths)
            ui.watch_inbox(r, APP, lambda p: (self.add_paths(p), ui.bring_to_front(r)))
            self.remote.start()
            cc.ping(APP, VERSION, s.get("telemetry", True))
        if files:
            r.after(200, lambda: self.add_paths(files))

    def _style(self):
        P = self.P
        st = ttk.Style(self.root)
        st.theme_use("clam")
        for nm, rh in (("S.Treeview", 28), ("G.Treeview", 24)):
            st.configure(nm, background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                         bordercolor=C["panel"], borderwidth=0, rowheight=P(rh), font=(FONT, 9))
            st.configure(nm + ".Heading", background=C["surf"], foreground=C["sub"], relief="flat", borderwidth=0,
                         font=(FONT, 9, "bold"), padding=(P(6), P(4)))
            st.map(nm, background=[("selected", "#1f5f4a")], foreground=[("selected", "white")])
            st.map(nm + ".Heading", background=[("active", C["surf2"])])
            st.layout(nm, [(nm + ".treearea", {"sticky": "nswe"})])
        for o in ("Vertical", "Horizontal"):
            st.configure(f"S.{o}.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0, arrowcolor=C["sub"],
                         relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"], bordercolor=C["panel"], arrowsize=P(12))
        st.configure("S.TCombobox", fieldbackground=C["surf"], background=C["surf2"], foreground=C["text"],
                     arrowcolor=C["text"], bordercolor=C["line"], lightcolor=C["surf"], darkcolor=C["surf"])
        st.map("S.TCombobox", fieldbackground=[("readonly", C["surf"])], foreground=[("readonly", C["text"])])
        self.root.option_add("*TCombobox*Listbox.font", (FONT, 10))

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
        tk.Label(tt, text=f"{APP_KO} · 엑셀·CSV 여러 개를 한 번에 합치고, 지역·거래처별로 나눠요", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w")
        FlatButton(head, text="설정", command=self.open_settings, font=(FONT, 9)).pack(side="right")
        FlatButton(head, text="사용법", command=lambda: webbrowser.open(HELP_URL), font=(FONT, 9)).pack(side="right", padx=P(6))
        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=1, column=0, sticky="ew", padx=P(20))
        self.render_topbar()

        body = tk.Frame(r, bg=C["bg"])
        body.grid(row=2, column=0, sticky="nsew", padx=P(20), pady=(P(4), 0))
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=0, minsize=P(340))
        body.grid_rowconfigure(0, weight=1)
        self.build_left(body)
        self.build_right(body)
        foot = tk.Frame(r, bg=C["bg"])
        foot.grid(row=3, column=0, sticky="ew", padx=P(20), pady=(P(10), P(12)))
        self.banner = ui.BannerRow(foot, self.remote, height=P(52), gap=P(10))
        self.banner.pack(anchor="center")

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
        L.grid_rowconfigure(1, weight=2)
        L.grid_rowconfigure(3, weight=3)
        bar = tk.Frame(L, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(8)))
        Seg(bar, [("merge", "합치기"), ("split", "나누기")], self.v["mode"], bg=C["bg"], font=10, pady=P(6)).pack(side="left")
        FlatButton(bar, text="＋ 파일 추가", command=self.pick_files, bg=C["surf2"], font=(FONT, 9, "bold")).pack(side="left", padx=(P(10), 0))
        FlatButton(bar, text="＋ 폴더", command=self.pick_folder, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="빼기", command=self.remove_sel, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="▲", command=lambda: self.move(-1), font=(FONT, 8), padx=7).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="▼", command=lambda: self.move(1), font=(FONT, 8), padx=7).pack(side="left", padx=(P(2), 0))
        FlatButton(bar, text="모두 비우기", command=self.clear, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        self.count = label(bar, "", bg=C["bg"])
        self.count.pack(side="right")

        box = tk.Frame(L, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.grid(row=1, column=0, sticky="nsew")
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        self.tv = ttk.Treeview(box, style="S.Treeview", show="headings", selectmode="extended",
                               columns=("name", "sheets", "rows", "info"))
        for c, t, w, a in (("name", "파일", 280, "w"), ("sheets", "시트", 60, "center"), ("rows", "줄 수", 80, "e"),
                           ("info", "", 200, "w")):
            self.tv.heading(c, text=t, anchor=a)
            self.tv.column(c, width=P(w), anchor=a, stretch=c in ("name", "info"))
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview, style="S.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.tag_configure("bad", foreground=C["danger"])
        self.tv.bind("<<TreeviewSelect>>", lambda e: self.v["mode"].get() == "split" and self.load_split_target())
        self.empty = tk.Label(box, text="", bg=C["panel"], fg=C["sub"], font=(FONT, 11), justify="center", cursor="hand2")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.empty.bind("<Button-1>", lambda e: self.pick_files())

        self.pv_title = label(L, "미리보기", bg=C["bg"])
        self.pv_title.grid(row=2, column=0, sticky="ew", pady=(P(10), P(4)))
        pbox = tk.Frame(L, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        pbox.grid(row=3, column=0, sticky="nsew")
        pbox.grid_columnconfigure(0, weight=1)
        pbox.grid_rowconfigure(0, weight=1)
        self.grid = ttk.Treeview(pbox, style="G.Treeview", show="headings", selectmode="none")
        self.grid.grid(row=0, column=0, sticky="nsew")
        gy = ttk.Scrollbar(pbox, orient="vertical", command=self.grid.yview, style="S.Vertical.TScrollbar")
        gy.grid(row=0, column=1, sticky="ns")
        gx = ttk.Scrollbar(pbox, orient="horizontal", command=self.grid.xview, style="S.Horizontal.TScrollbar")
        gx.grid(row=1, column=0, sticky="ew")
        self.grid.configure(yscrollcommand=gy.set, xscrollcommand=gx.set)

    def build_right(self, body):
        P = self.P
        Rt = tk.Frame(body, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        Rt.grid(row=0, column=1, sticky="nsew")
        self.opt = tk.Frame(Rt, bg=C["panel"])
        self.opt.pack(fill="both", expand=True, padx=P(16), pady=(P(12), 0))
        v = self.v
        # 합치기
        self.m_box = tk.Frame(self.opt, bg=C["panel"])
        label(self.m_box, "어떻게 합칠까요?", fg=C["text"], bold=True).pack(anchor="w")
        Seg(self.m_box, [("one", "한 시트로 이어 붙이기"), ("each", "파일마다 시트로")], v["m_how"]).pack(fill="x", pady=(P(6), 0))
        label(self.m_box, "시트", fg=C["text"], bold=True).pack(anchor="w", pady=(P(12), P(4)))
        Seg(self.m_box, [("all", "모든 시트"), ("first", "첫 시트만")], v["m_sheets"]).pack(fill="x")
        self.m_one = tk.Frame(self.m_box, bg=C["panel"])
        self.m_one.pack(fill="x")
        check(self.m_one, "열 순서가 달라도 제목이 같은 열끼리 맞추기", v["match"]).pack(anchor="w", pady=(P(10), 0))
        check(self.m_one, "맨 앞에 '원본' 열 넣기 (어느 파일·시트에서 왔는지)", v["source"]).pack(anchor="w")
        # 나누기
        self.s_box = tk.Frame(self.opt, bg=C["panel"])
        label(self.s_box, "나눌 시트", fg=C["text"], bold=True).pack(anchor="w")
        self.s_sheet_box = ttk.Combobox(self.s_box, textvariable=v["s_sheet"], state="readonly", style="S.TCombobox", font=(FONT, 10))
        self.s_sheet_box.pack(fill="x", pady=(P(4), 0))
        label(self.s_box, "어떻게 나눌까요?", fg=C["text"], bold=True).pack(anchor="w", pady=(P(12), P(4)))
        Seg(self.s_box, [("column", "열 값마다"), ("count", "N줄씩"), ("sheets", "시트마다 파일로")], v["s_how"]).pack(fill="x")
        self.s_col_row = tk.Frame(self.s_box, bg=C["panel"])
        label(self.s_col_row, "기준 열").pack(side="left")
        self.s_col_box = ttk.Combobox(self.s_col_row, textvariable=v["s_col"], state="readonly", style="S.TCombobox", font=(FONT, 10))
        self.s_col_box.pack(side="left", fill="x", expand=True, padx=(P(8), 0))
        self.s_cnt_row = tk.Frame(self.s_box, bg=C["panel"])
        tk.Entry(self.s_cnt_row, textvariable=v["s_count"], width=8, bg=C["surf"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"],
                 highlightcolor=C["acc"]).pack(side="left", ipady=P(3))
        label(self.s_cnt_row, "줄씩 (제목 줄 빼고)").pack(side="left", padx=P(6))
        self.s_target_lab = label(self.s_box, "결과", fg=C["text"], bold=True)
        self.s_target_lab.pack(anchor="w", pady=(P(12), P(4)))
        self.s_target_seg = Seg(self.s_box, [("files", "파일 여러 개"), ("sheets", "한 파일 안 시트로")], v["s_target"])
        self.s_target_seg.pack(fill="x")
        self.groups_lab = label(self.s_box, "", fg=C["acc_h"], wraplength=P(300))
        self.groups_lab.pack(anchor="w", pady=(P(8), 0))
        # 공통
        self.common = tk.Frame(self.opt, bg=C["panel"])
        label(self.common, "제목 줄", fg=C["text"], bold=True).pack(anchor="w", pady=(P(12), P(4)))
        Seg(self.common, [("0", "없음"), ("1", "1줄"), ("2", "2줄"), ("3", "3줄")], v["header"]).pack(fill="x")
        label(self.common, "저장 형식", fg=C["text"], bold=True).pack(anchor="w", pady=(P(12), P(4)))
        Seg(self.common, [("xlsx", "엑셀 (XLSX)"), ("csv", "CSV")], v["fmt"]).pack(fill="x")
        check(self.common, "다 되면 결과 열기", v["open_after"]).pack(anchor="w", pady=(P(10), 0))

        bottom = tk.Frame(Rt, bg=C["panel"])
        bottom.pack(fill="x", side="bottom", padx=P(16), pady=(0, P(14)))
        self.summary = label(bottom, "", wraplength=P(300))
        self.summary.pack(fill="x", pady=(0, P(8)))
        self.pbar = ttk.Progressbar(bottom, mode="indeterminate")
        self.go = FlatButton(bottom, text="합치기", command=self.start, bg=C["acc"], hover=C["acc_h"], fg="white",
                             font=(FONT, 13, "bold"), pady=P(11))
        self.go.pack(fill="x")
        self.open_btn = FlatButton(bottom, text="결과 열기", command=self.open_result, font=(FONT, 9))
        self.show_mode()

    # --- 상태 ---
    def changed(self, key):
        if key == "mode":
            self.show_mode()
            return
        if key == "s_sheet":
            self.load_split_target(keep_sheet=True)
            return
        self.refresh_options()
        self.schedule_preview()

    def show_mode(self):
        merge = self.v["mode"].get() == "merge"
        for w in (self.m_box, self.s_box, self.common):
            w.pack_forget()
        (self.m_box if merge else self.s_box).pack(fill="x")
        self.common.pack(fill="x")
        self.go.config(text="합치기" if merge else "나누기")
        self.empty.config(text=("합칠 엑셀·CSV 파일을 끌어다 놓거나\n눌러서 고르세요 (폴더째도 돼요)" if merge
                                else "나눌 엑셀·CSV 파일 하나를 끌어다 놓거나\n눌러서 고르세요"))
        self.open_btn.pack_forget()
        if not merge:
            self.load_split_target()
        self.refresh_options()
        self.schedule_preview()

    def refresh_options(self):
        v = self.v
        if v["m_how"].get() == "one":
            self.m_one.pack(fill="x")
        else:
            self.m_one.pack_forget()
        how = v["s_how"].get()
        for w in (self.s_col_row, self.s_cnt_row):
            w.pack_forget()
        if how == "column":
            self.s_col_row.pack(fill="x", pady=self.P(8), after=self.s_box.winfo_children()[3])
        elif how == "count":
            self.s_cnt_row.pack(fill="x", pady=self.P(8), after=self.s_box.winfo_children()[3])
        if how == "sheets":
            self.s_target_lab.pack_forget()
            self.s_target_seg.pack_forget()
        else:
            self.s_target_lab.pack(anchor="w", pady=(self.P(12), self.P(4)), before=self.groups_lab)
            self.s_target_seg.pack(fill="x", before=self.groups_lab)
        self.refresh_summary()

    def refresh_summary(self):
        n = len([f for f in self.files if not f.get("err")])
        rows = sum(sum(s[1] for s in f["sheets"]) for f in self.files if not f.get("err"))
        self.count.config(text=f"{n}개 파일 · {rows:,}줄" if self.files else "")
        if self.files:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        merge = self.v["mode"].get() == "merge"
        ok = (n >= 1) if not merge else (n >= 1)
        if merge and n == 1 and len(self.files[0]["sheets"]) < 2:
            self.summary.config(text="파일을 2개 이상 넣거나, 시트가 여러 개인 파일을 넣어 주세요", fg=C["warn"])
            ok = False
        elif not self.running:
            self.summary.config(text="원본은 그대로 두고 새 파일로 저장해요" if n else "", fg=C["sub"])
        self.go.set_enabled(ok and not self.running)

    # --- 파일 ---
    def pick_files(self):
        fs = filedialog.askopenfilenames(parent=self.root, title="엑셀·CSV 파일 고르기",
                                         filetypes=[("엑셀·CSV", "*.xlsx *.xlsm *.xls *.csv *.tsv *.txt"), ("모든 파일", "*.*")])
        if fs:
            self.add_paths(list(fs))

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.root)
        if d:
            self.add_paths([d])

    def add_paths(self, paths):
        new = [p for p in S.collect(paths) if os.path.normcase(p) not in {os.path.normcase(f["path"]) for f in self.files}]
        if not new:
            return
        for p in new:
            f = {"path": p, "sheets": [], "err": None}
            self.files.append(f)
            self.tv.insert("", "end", iid=p, values=(os.path.basename(p), "…", "…", "읽는 중"))
        self.refresh_summary()
        threading.Thread(target=self._scan, args=(new,), daemon=True).start()

    def _scan(self, paths):
        for p in paths:
            try:
                sheets = S.read_book(p)
                self.q.put(("scanned", (p, sheets, None)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("scanned", (p, [], friendly(ex))))
        self.q.put(("scan_done", None))

    def remove_sel(self):
        for iid in self.tv.selection():
            self.files = [f for f in self.files if f["path"] != iid]
            self.cache.pop(iid, None)
            self.tv.delete(iid)
        self.refresh_summary()
        self.schedule_preview()

    def clear(self):
        self.files, self.cache = [], {}
        self.tv.delete(*self.tv.get_children())
        self.refresh_summary()
        self.schedule_preview()

    def move(self, d):
        sel = self.tv.selection()
        if len(sel) != 1:
            return
        i = self.tv.index(sel[0])
        j = max(0, min(len(self.files) - 1, i + d))
        self.tv.move(sel[0], "", j)
        f = self.files.pop(i)
        self.files.insert(j, f)
        self.schedule_preview()

    # --- 고른 시트 · 미리보기 ---
    def chosen_sheets(self):
        out = []
        for f in self.files:
            sh = self.cache.get(f["path"]) or []
            if self.v["m_sheets"].get() == "first":
                sh = sh[:1]
            out += [s for s in sh if s.rows]
        return out

    def split_file(self):
        sel = self.tv.selection()
        for f in self.files:
            if (not sel or f["path"] == sel[0]) and not f.get("err") and self.cache.get(f["path"]):
                return f
        return None

    def split_sheet(self):
        f = self.split_file()
        if not f:
            return None
        sh = self.cache[f["path"]]
        name = self.v["s_sheet"].get()
        for s in sh:
            if (s.name or "(시트 하나)") == name:
                return s
        return sh[0]

    def load_split_target(self, keep_sheet=False):
        f = self.split_file()
        if not f:
            self.s_sheet_box.config(values=[])
            self.s_col_box.config(values=[])
            self.schedule_preview()
            return
        names = [s.name or "(시트 하나)" for s in self.cache[f["path"]]]
        self.s_sheet_box.config(values=names)
        if self.v["s_sheet"].get() not in names:
            self.v["s_sheet"].set(names[0])
            return
        s = self.split_sheet()
        h = int(self.v["header"].get())
        hdr = s.rows[h - 1] if h and len(s.rows) >= h else (s.rows[0] if s.rows else [])
        cols = [f"{chr(65 + i) if i < 26 else i + 1}열 · {S.cell_text(v) or '(제목 없음)'}" for i, v in enumerate(hdr)]
        self.s_col_box.config(values=cols)
        if self.v["s_col"].get() not in cols and cols:
            self.v["s_col"].set(cols[min(1, len(cols) - 1)] if len(cols) > 1 else cols[0])
        self.schedule_preview()

    def split_groups(self):
        s = self.split_sheet()
        if not s:
            return None, None
        h = int(self.v["header"].get())
        how = self.v["s_how"].get()
        if how == "column":
            vals = list(self.s_col_box.cget("values") or [])
            col = vals.index(self.v["s_col"].get()) if self.v["s_col"].get() in vals else 0
            return s, S.groups_by_column(s, col, h)
        if how == "count":
            try:
                n = max(1, int(str(self.v["s_count"].get()).replace(",", "")))
            except ValueError:
                n = 1000
            return s, S.groups_by_count(s, n, h)
        return s, None

    def schedule_preview(self):
        if getattr(self, "_pv", None):
            self.root.after_cancel(self._pv)
        self._pv = self.root.after(200, self.preview)

    def preview(self):
        self._pv = None
        merge = self.v["mode"].get() == "merge"
        h = int(self.v["header"].get())
        rows, title = [], "미리보기"
        if merge:
            sheets = self.chosen_sheets()
            if sheets:
                if self.v["m_how"].get() == "one":
                    rows, info = S.merge_rows([S.Sheet(s.path, s.name, s.rows[:h + 60]) for s in sheets], h,
                                              self.v["source"].get(), self.v["match"].get())
                    total = sum(max(0, len(s.rows) - h) for s in sheets)
                    title = f"합친 결과 미리보기 · {len(sheets)}개 시트 → {total:,}줄 · {info['cols']}열"
                    if info.get("new_cols"):
                        title += f"  · 새로 생긴 열: {', '.join(info['new_cols'][:4])}"
                else:
                    rows = sheets[0].rows[:60]
                    title = f"파일마다 시트로 · 시트 {len(sheets)}개가 생겨요 (첫 시트 미리보기)"
        else:
            s, groups = self.split_groups()
            if s:
                rows = s.rows[:h + 60]
                if self.v["s_how"].get() == "sheets":
                    n = len(self.cache[self.split_file()["path"]])
                    msg = f"시트 {n}개 → 파일 {n}개"
                elif groups is not None:
                    unit = "파일" if self.v["s_target"].get() == "files" else "시트"
                    names = list(groups)
                    msg = f"{len(groups)}개 {unit}로 나눠요: " + ", ".join(f"{k}({len(groups[k])})" for k in names[:6]) + \
                          (f" 외 {len(names) - 6}개" if len(names) > 6 else "")
                    if len(groups) > 300:
                        msg += "\n※ 너무 많아요. 기준 열을 다시 확인해 주세요"
                else:
                    msg = ""
                self.groups_lab.config(text=msg)
                title = f"{os.path.basename(s.path)}{' · ' + s.name if s.name else ''} · {max(0, len(s.rows) - h):,}줄"
            else:
                self.groups_lab.config(text="")
        self.pv_title.config(text=title)
        self.fill_grid(rows, h)

    def fill_grid(self, rows, h):
        g = self.grid
        g.delete(*g.get_children())
        ncol = min(40, max((len(r) for r in rows), default=0))
        cols = [f"c{i}" for i in range(ncol)]
        g.configure(columns=cols)
        hdr = rows[h - 1] if h and len(rows) >= h else []
        body = rows[h:h + 60] if h else rows[:60]
        for i, c in enumerate(cols):
            t = S.cell_text(hdr[i]) if i < len(hdr) else ""
            w = max([S._width(t)] + [S._width(S.cell_text(r[i])) for r in body[:40] if i < len(r)])
            g.heading(c, text=t or (chr(65 + i) if i < 26 else str(i + 1)), anchor="w")
            g.column(c, width=self.P(max(60, min(260, 18 + 8 * w))), stretch=False, anchor="w")
        for r in body:
            g.insert("", "end", values=[S.cell_text(v) for v in r[:ncol]])

    # --- 실행 ---
    def start(self):
        if self.running or not self.go.enabled:
            return
        self.save_opts()
        v = self.v
        h = int(v["header"].get())
        fmt = v["fmt"].get()
        merge = v["mode"].get() == "merge"
        if merge:
            sheets = self.chosen_sheets()
            if not sheets:
                return
            if fmt == "csv" and v["m_how"].get() == "each":
                messagebox.showinfo(APP, "'파일마다 시트로'는 엑셀(XLSX)로만 저장할 수 있어요.", parent=self.root)
                fmt = "xlsx"
            first = self.files[0]["path"]
            out = filedialog.asksaveasfilename(parent=self.root, title="합친 파일 저장", initialdir=os.path.dirname(first),
                                               initialfile=f"합친파일_{len(sheets)}개.{fmt}", defaultextension="." + fmt,
                                               filetypes=[("엑셀", "*.xlsx")] if fmt == "xlsx" else [("CSV", "*.csv")])
            if not out:
                return

            def job():
                o, info = S.merge(sheets, out, v["m_how"].get(), h, v["source"].get(), v["match"].get())
                return o, f"합쳤어요 ✓  {os.path.basename(o)}  ·  {info.get('rows', 0):,}줄"
            ev = "sheet_merge"
        else:
            s, groups = self.split_groups()
            if not s:
                return
            f = self.split_file()
            base = os.path.splitext(os.path.basename(f["path"]))[0]
            out_dir = os.path.join(os.path.dirname(f["path"]), base + "_나눔")
            how = v["s_how"].get()
            if groups is not None and len(groups) > 300 and not messagebox.askyesno(
                    APP, f"{len(groups)}개로 나뉘어요. 그래도 할까요?", parent=self.root):
                return

            def job():
                if how == "sheets":
                    made = S.split_sheets(f["path"], out_dir, fmt, h)
                else:
                    tgt = v["s_target"].get()
                    if tgt == "sheets":
                        made = S.split(s, groups, os.path.dirname(f["path"]), base, "sheets", "xlsx", h)
                    else:
                        made = S.split(s, groups, out_dir, base, "files", fmt, h)
                one = len(made) == 1
                return (made[0] if one else os.path.dirname(made[0])), f"나눴어요 ✓  {'파일 ' + str(len(made)) + '개' if not one else os.path.basename(made[0])}"
            ev = "sheet_split"
        self.running = True
        self.go.set_enabled(False)
        self.open_btn.pack_forget()
        self.summary.config(text="작업 중이에요…", fg=C["text"])
        self.pbar.pack(fill="x", pady=(0, self.P(8)), before=self.go)
        self.pbar.start(12)

        def work():
            try:
                out, msg = job()
                self.q.put(("done", (out, msg, ev)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("fail", friendly(ex)))
        threading.Thread(target=work, daemon=True).start()

    def open_result(self):
        if self.last_out and os.path.exists(self.last_out):
            ui.open_path(self.last_out)

    def save_opts(self):
        v, s = self.v, self.settings
        for k in ("mode", "m_how", "m_sheets", "s_how", "s_target", "fmt"):
            s[k] = v[k].get()
        s["header"] = int(v["header"].get())
        s["source"], s["match"], s["open_after"] = bool(v["source"].get()), bool(v["match"].get()), bool(v["open_after"].get())
        try:
            s["s_count"] = int(str(v["s_count"].get()).replace(",", ""))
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
        tk.Label(f, text="파일은 PC 안에서만 처리하고, 원본은 바꾸지 않아요.", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 파일 정보는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        for t in ("읽기: XLSX · XLSM · XLS · CSV · TSV (CSV 한글은 UTF-8·CP949 자동)",
                  "수식은 계산된 값으로 옮겨요. 셀 색·병합 같은 서식은 옮기지 않아요.",
                  "제거: Windows 설정 → 앱 → 설치된 앱 → CaretSheet → 제거"):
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
                if kind == "scanned":
                    p, sheets, err = val
                    for f in self.files:
                        if f["path"] == p:
                            f["err"] = err
                            f["sheets"] = [(s.name, max(0, len(s.rows) - 1), len(s.rows[0]) if s.rows else 0) for s in sheets]
                    if sheets:
                        self.cache[p] = sheets
                    if self.tv.exists(p):
                        if err:
                            self.tv.item(p, values=(os.path.basename(p), "-", "-", err), tags=("bad",))
                        else:
                            rows = sum(max(0, len(s.rows) - 1) for s in sheets)
                            names = ", ".join(s.name for s in sheets if s.name)[:60]
                            self.tv.item(p, values=(os.path.basename(p), len(sheets), f"{rows:,}", names))
                elif kind == "scan_done":
                    self.refresh_summary()
                    if self.v["mode"].get() == "split":
                        self.load_split_target()
                    else:
                        self.schedule_preview()
                elif kind == "done":
                    out, msg, ev = val
                    self.running = False
                    self.pbar.stop()
                    self.pbar.pack_forget()
                    self.last_out = out
                    self.summary.config(text=msg, fg=C["acc_h"])
                    self.go.set_enabled(True)
                    self.open_btn.pack(fill="x", pady=(self.P(6), 0))
                    if self.v["open_after"].get() and not self.demo:
                        ui.open_path(out) if os.path.isfile(out) else ui.open_path(out)
                    cc.ping(APP, VERSION, self.settings.get("telemetry", True), event=ev)
                elif kind == "fail":
                    self.running = False
                    self.pbar.stop()
                    self.pbar.pack_forget()
                    self.go.set_enabled(True)
                    self.summary.config(text=cc.tr("문제가 생겼어요: ") + val, fg=C["danger"])
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def close(self):
        if self.running and not messagebox.askyesno(APP, "작업 중이에요. 그래도 닫을까요?"):
            return
        self.save_opts()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def selftest():
    import datetime
    import tempfile
    out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
    try:
        import openpyxl
        d = tempfile.mkdtemp(prefix="cs_selftest_")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "1월"
        ws.append(["날짜", "지역", "금액"])
        ws.append([datetime.date(2026, 1, 3), "서울", 1000])
        ws.append([datetime.date(2026, 1, 4), "부산", 2000])
        ws2 = wb.create_sheet("2월")
        ws2.append(["지역", "날짜", "금액", "비고"])
        ws2.append(["서울", datetime.date(2026, 2, 1), 3000, "급"])
        a = os.path.join(d, "매출.xlsx")
        wb.save(a)
        b = os.path.join(d, "추가.csv")
        with open(b, "w", encoding="cp949") as f:
            f.write("날짜,지역,금액\n2026-03-01,대구,\"1,500\"\n")
        sheets = S.read_book(a) + S.read_book(b)
        assert sheets[2].rows[1][2] == 1500, sheets[2].rows
        o, info = S.merge(sheets, os.path.join(d, "합침.xlsx"))
        assert info["rows"] == 4 and info["new_cols"] == ["비고"], info
        m = S.read_book(o)[0]
        assert m.rows[0] == ["원본", "날짜", "지역", "금액", "비고"] and m.rows[3][2] == "서울", m.rows
        g = S.groups_by_column(m, 2)
        assert list(g) == ["서울", "부산", "대구"] and len(g["서울"]) == 2, g
        made = S.split(m, g, os.path.join(d, "나눔"), "합침")
        assert len(made) == 3 and all(os.path.exists(p) for p in made)
        import xlrd  # noqa: F401  (옛 XLS 읽기 부품)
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
    if not ui.single_instance(APP):
        ui.send_to_running(APP, [os.path.abspath(a) for a in args])
        return
    App(files=[os.path.abspath(a) for a in args], demo="--demo" in sys.argv).run()


if __name__ == "__main__":
    main()
