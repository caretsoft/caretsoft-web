# -*- coding: utf-8 -*-
"""
CaretPDF 1  -  by caretsoft
계약서 · 견적서를 인터넷에 올리지 않고 내 PC에서 정리하는 PDF 도구

  - PDF · 사진 · AI(일러스트레이터) · PSD(포토샵)를 끌어다 놓으면 쪽 단위로 펼쳐짐
  - 끌어서 순서 바꾸기, 회전, 삭제, 되돌리기(Ctrl+Z)
  - PDF로 저장(합치기) · 나누기(쪽마다/N쪽씩/범위) · 용량 줄이기 · 이미지로(JPG/PNG)
  - 도장 · 서명 이미지 넣기 (원하는 위치를 눌러서)
  - 암호 걸린 PDF 열기, 파일은 PC 밖으로 전송하지 않음
"""
import json
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageDraw, ImageTk

import caretcore as cc
import caretui as ui
import pdfengine as E
from caretui import C, FONT, FlatButton

APP = "CaretPDF"
APP_KO = "칼렛PDF"
VERSION = "1.0.3"
ICON = "banners/caretpdf_icon.png"
HELP_URL = "https://caretsoft.co.kr/pdf"
QUOTE_URL = ("https://www.caretstore.co.kr/customizing/customizing-products/new/?first=M0001&code=M0004"
             "&utm_source=caretsoft&utm_medium=app&utm_campaign=caretpdf_design")
SPEC = ui.AppSpec(APP, VERSION, "PDF 합치기·나누기·줄이기", ICON, sendto=True,
                  tips=["PDF나 사진을 창에 끌어다 놓으면 쪽마다 펼쳐져요.",
                        "쪽을 끌어서 순서를 바꾸고, [PDF로 저장]을 누르면 한 파일로 합쳐져요."],
                  privacy="문서는 PC 밖으로 전송되지 않아요.")
THUMB = 150


def settings_path():
    p = os.path.join(cc.data_dir(), APP)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "settings.json")


def load_settings():
    s = {"fit_a4": True, "level": "normal", "img_fmt": "jpg", "dpi": 150, "split_mode": "each", "split_val": "",
         "stamp": "", "stamp_w": 0.15, "telemetry": True, "task": "save"}
    try:
        with open(settings_path(), encoding="utf-8") as f:
            s.update(json.load(f))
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
    def __init__(self, master, items, var, command=None, cols=None, font=9, pady=5):
        super().__init__(master, bg=master["bg"])
        self.var, self.command, self.btns = var, command, {}
        cols = cols or len(items)
        for i, (val, label) in enumerate(items):
            b = FlatButton(self, text=label, font=(FONT, font), padx=6, pady=pady, command=lambda v=val: self.pick(v))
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
        cur = str(self.var.get())
        for v, b in self.btns.items():
            on = str(v) == cur
            b.restyle(bg=C["acc"] if on else C["surf"], hover=C["acc_h"] if on else C["surf2"],
                      fg="white" if on else C["text"])


def check(master, text, var, command=None):
    bg = master["bg"]
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg, fg=C["text"], selectcolor=C["surf"],
                          activebackground=bg, activeforeground=C["text"], font=(FONT, 9), bd=0, highlightthickness=0,
                          anchor="w", justify="left")


def entry(master, var, width=20):
    return tk.Entry(master, textvariable=var, width=width, bg=C["surf"], fg=C["text"], insertbackground=C["text"],
                    relief="flat", font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"],
                    highlightcolor=C["acc"])


def label(master, text, fg=None, size=9, bold=False, **kw):
    return tk.Label(master, text=text, bg=master["bg"], fg=fg or C["sub"], font=(FONT, size, "bold" if bold else ""),
                    anchor="w", justify="left", **kw)


# ---------------------------------------------------------------------------
# 메인 창
# ---------------------------------------------------------------------------
class App:
    def __init__(self, files=None, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP} {APP_KO}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = load_settings()
        self.lib = E.Library()
        self.pages, self.sel, self.undo_stack = [], set(), []
        self.thumbs, self.photo = {}, {}
        self.q = queue.Queue()
        self.running = False
        self.result_msg = ""
        self.anchor = None
        self.drag = None
        self.render_q = queue.Queue()
        threading.Thread(target=self._render_loop, daemon=True).start()
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        self.build()
        ui.fit_window(r, self.P(1180), self.P(760), self.P(1040), self.P(680))
        r.protocol("WM_DELETE_WINDOW", self.close)
        for seq, fn in (("<Delete>", self.delete_sel), ("<Control-z>", self.undo), ("<Control-a>", self.select_all),
                        ("<Control-o>", self.pick_files)):
            r.bind(seq, lambda e, f=fn: None if isinstance(e.widget, tk.Entry) else f())
        r.after(100, self.poll)
        if not demo:
            ui.enable_file_drop(r, self.add_paths)
            ui.watch_inbox(r, APP, lambda p: (self.add_paths(p), ui.bring_to_front(r)))
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
        if files:
            r.after(200, lambda: self.add_paths(files))

    def _style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("CP.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0,
                     arrowcolor=C["sub"], relief="flat", gripcount=0, lightcolor=C["surf2"], darkcolor=C["surf2"],
                     bordercolor=C["panel"], arrowsize=self.P(12))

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
        nm = tk.Frame(tt, bg=C["bg"])  # 영문 이름 + 한글 이름
        nm.pack(anchor="w")
        tk.Label(nm, text=APP, bg=C["bg"], fg=C["text"], font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(nm, text=APP_KO, bg=C["bg"], fg=C["sub"], font=(FONT, 15, "bold")).pack(side="left", padx=(6, 0))
        tk.Label(tt, text="PDF 합치기 · 나누기 · 줄이기 · 도장 넣기, 인터넷에 올리지 않고 내 PC에서", bg=C["bg"],
                 fg=C["sub"], font=(FONT, 9)).pack(anchor="w")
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
        left.grid_rowconfigure(1, weight=1)
        bar = tk.Frame(left, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(8)))
        FlatButton(bar, text="＋ 파일 추가", command=self.pick_files, bg=C["surf2"], font=(FONT, 10, "bold")).pack(side="left")
        self.tool_btns = []
        for text, cmd, tip in (("↺ 왼쪽으로", lambda: self.rotate(-90), "고른 쪽을 왼쪽으로 돌리기"),
                               ("↻ 오른쪽으로", lambda: self.rotate(90), "고른 쪽을 오른쪽으로 돌리기"),
                               ("삭제", self.delete_sel, "고른 쪽 빼기 (Delete)"),
                               ("도장·서명", self.open_stamp, "고른 쪽에 도장·서명 이미지 넣기"),
                               ("되돌리기", self.undo, "방금 한 일 취소 (Ctrl+Z)")):
            b = FlatButton(bar, text=text, command=cmd, font=(FONT, 9))
            b.pack(side="left", padx=(P(6), 0))
            ui.tooltip(b, tip)
            self.tool_btns.append(b)
        self.count = tk.Label(bar, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9))
        self.count.pack(side="right")

        box = tk.Frame(left, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.grid(row=1, column=0, sticky="nsew")
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        self.cv = tk.Canvas(box, bg=C["panel"], highlightthickness=0)
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.sb = ttk.Scrollbar(box, orient="vertical", command=self.cv.yview, style="CP.Vertical.TScrollbar")
        self.sb.grid(row=0, column=1, sticky="ns")
        self.cv.configure(yscrollcommand=self.sb.set)
        self.cv.bind("<Configure>", lambda e: self.layout())
        self.cv.bind("<Button-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_motion)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Double-Button-1>", self.on_double)
        self.cv.bind("<Enter>", lambda e: self._wheel(True))
        self.cv.bind("<Leave>", lambda e: self._wheel(False))
        hint = tk.Label(left, text="쪽을 눌러 고르고(Ctrl·Shift로 여러 개), 끌어서 순서를 바꿔요. 두 번 누르면 크게 보기",
                        bg=C["bg"], fg=C["mute"], font=(FONT, 8), anchor="w")
        hint.grid(row=2, column=0, sticky="ew", pady=(P(6), 0))

    def _wheel(self, on):
        if on:
            f = lambda e: self.cv.yview_scroll(int(-e.delta / 120) if e.delta else (1 if e.num == 5 else -1), "units")
            self.root.bind_all("<MouseWheel>", f)
            self.root.bind_all("<Button-4>", f)
            self.root.bind_all("<Button-5>", f)
        else:
            for s in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.root.unbind_all(s)

    # 오른쪽 작업 패널
    def build_right(self, body):
        P = self.P
        W = P(360)
        right = tk.Frame(body, bg=C["panel"], width=W, highlightthickness=1, highlightbackground=C["line"])
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        top = tk.Frame(right, bg=C["panel"])
        top.grid(row=0, column=0, sticky="ew", padx=P(16), pady=(P(14), 0))
        label(top, "무엇을 할까요?", fg=C["text"], size=10, bold=True).pack(fill="x", pady=(0, P(8)))
        self.task = tk.StringVar(value=self.settings.get("task", "save"))
        Seg(top, [("save", "PDF로 저장"), ("split", "나누기"), ("compress", "용량 줄이기"), ("images", "이미지로")],
            self.task, command=self.show_task, cols=2, font=10, pady=P(8)).pack(fill="x")
        self.task_box = tk.Frame(right, bg=C["panel"])
        self.task_box.grid(row=1, column=0, sticky="nsew", padx=P(16), pady=(P(12), 0))

        self.v = {
            "fit_a4": tk.BooleanVar(value=self.settings["fit_a4"]),
            "shrink": tk.BooleanVar(value=False),
            "level": tk.StringVar(value=self.settings["level"]),
            "img_fmt": tk.StringVar(value=self.settings["img_fmt"]),
            "dpi": tk.StringVar(value=str(self.settings["dpi"])),
            "split_mode": tk.StringVar(value=self.settings["split_mode"]),
            "split_val": tk.StringVar(value=self.settings["split_val"]),
            "each_file": tk.BooleanVar(value=True),
        }
        for k in ("split_mode",):
            self.v[k].trace_add("write", lambda *a: self.show_task())
        self.v["split_val"].trace_add("write", lambda *a: (setattr(self, "result_msg", ""), self.refresh_action()))

        act = tk.Frame(right, bg=C["panel"])
        act.grid(row=2, column=0, sticky="ew")
        tk.Frame(act, bg=C["line"], height=1).pack(fill="x")
        ai = tk.Frame(act, bg=C["panel"])
        ai.pack(fill="x", padx=P(16), pady=P(12))
        self.summary = label(ai, "", wraplength=W - P(40))
        self.summary.pack(fill="x", pady=(0, P(8)))
        self.go = FlatButton(ai, text="", command=self.run_task, bg=C["acc"], hover=C["acc_h"], fg="white",
                             font=(FONT, 12, "bold"), pady=P(11))
        self.go.pack(fill="x")
        self.after_row = tk.Frame(ai, bg=C["panel"])
        self.after_row.pack(fill="x", pady=(P(8), 0))
        self.show_task()

    def show_task(self):
        P, v = self.P, self.v
        self.result_msg = ""
        for w in self.task_box.winfo_children():
            w.destroy()
        b = self.task_box
        t = self.task.get()
        if t == "save":
            label(b, "지금 보이는 순서대로 PDF 한 파일로 저장해요. 여러 파일을 합칠 때도 여기서.", wraplength=P(320)).pack(fill="x")
            check(b, "사진은 A4 크기에 맞추기", v["fit_a4"]).pack(fill="x", pady=(P(10), 0))
            check(b, "저장하면서 용량도 줄이기 (사진·스캔이 많을 때)", v["shrink"]).pack(fill="x", pady=(P(2), 0))
            tip = tk.Frame(b, bg=C["surf"])
            tip.pack(fill="x", pady=(P(14), 0))
            label(tip, "쪽을 끌어서 순서를 바꾸고, 필요 없는 쪽은 고른 뒤 Delete.\n도장·서명은 쪽을 고르고 위의 [도장·서명].",
                  fg=C["sub"], size=8).pack(fill="x", padx=P(10), pady=P(8))
        elif t == "split":
            label(b, "PDF를 여러 파일로 나눠요. 결과는 원본 옆 새 폴더에 저장돼요.", wraplength=P(320)).pack(fill="x")
            Seg(b, [("each", "한 쪽씩"), ("every", "N쪽씩"), ("ranges", "범위로")], v["split_mode"]).pack(fill="x", pady=(P(10), 0))
            row = tk.Frame(b, bg=C["panel"])
            row.pack(fill="x", pady=(P(8), 0))
            m = v["split_mode"].get()
            if m == "every":
                entry(row, v["split_val"], 5).pack(side="left", ipady=P(3))
                label(row, "  쪽마다 한 파일").pack(side="left")
                if not v["split_val"].get().isdigit():
                    v["split_val"].set("2")
            elif m == "ranges":
                entry(row, v["split_val"], 26).pack(fill="x", ipady=P(3))
                label(b, "예)  1-3, 5, 8-  → 1~3쪽 / 5쪽 / 8쪽부터 끝까지", size=8, fg=C["mute"]).pack(fill="x", pady=(P(4), 0))
                if v["split_val"].get().isdigit():
                    v["split_val"].set("")
            else:
                label(row, "모든 쪽을 한 장씩 따로 저장해요.").pack(side="left")
        elif t == "compress":
            label(b, "스캔본·사진이 많은 PDF의 용량을 줄여요. 글자는 그대로 선명해요.", wraplength=P(320)).pack(fill="x")
            Seg(b, [("light", "조금"), ("normal", "보통"), ("strong", "많이")], v["level"]).pack(fill="x", pady=(P(10), 0))
            desc = tk.Frame(b, bg=C["panel"])
            desc.pack(fill="x", pady=(P(6), 0))
            label(desc, "조금: 인쇄용 화질 유지 · 보통: 메일·카톡 전송에 알맞음 · 많이: 화면으로만 볼 때",
                  size=8, fg=C["mute"], wraplength=P(320)).pack(fill="x")
            check(b, "파일마다 따로 저장 (여러 PDF를 넣었을 때)", v["each_file"]).pack(fill="x", pady=(P(10), 0))
        elif t == "images":
            label(b, "쪽을 사진 파일로 바꿔요. 카톡·블로그에 올릴 때 편해요. 고른 쪽만 바꿀 수도 있어요.",
                  wraplength=P(320)).pack(fill="x")
            label(b, "형식", size=8).pack(fill="x", pady=(P(10), P(2)))
            Seg(b, [("jpg", "JPG"), ("png", "PNG")], v["img_fmt"]).pack(fill="x")
            label(b, "선명도", size=8).pack(fill="x", pady=(P(8), P(2)))
            Seg(b, [("100", "작게"), ("150", "보통"), ("200", "선명"), ("300", "인쇄")], v["dpi"]).pack(fill="x")
        self.refresh_action()

    def refresh_action(self):
        if not hasattr(self, "go") or self.running:
            return
        n, t = len(self.pages), self.task.get()
        files = len({id(p.src) for p in self.pages})
        nsel = len(self.sel)
        text = {"save": f"PDF로 저장  ·  {n}쪽", "split": "나누기", "compress": "용량 줄이기",
                "images": f"이미지로 바꾸기  ·  {nsel if nsel else n}장"}[t]
        self.go.config(text=text)
        ok, msg = n > 0, ""
        if not n:
            msg = "PDF나 사진을 넣으면 시작할 수 있어요."
        elif t == "split":
            m = self.v["split_mode"].get()
            try:
                if m == "ranges":
                    g = E.parse_ranges(self.v["split_val"].get(), n)
                    msg = f"{len(g)}개 파일로 나눠요."
                elif m == "every":
                    k = max(1, int(self.v["split_val"].get() or 1))
                    msg = f"{-(-n // k)}개 파일로 나눠요."
                else:
                    msg = f"{n}개 파일로 나눠요."
            except ValueError as ex:
                ok, msg = False, str(ex)
        elif t == "save":
            msg = f"{files}개 파일 · {n}쪽을 한 파일로" if files > 1 else f"{n}쪽"
        elif t == "compress":
            total = sum(p.src.size for p in {id(p.src): p for p in self.pages}.values())
            msg = f"지금 {E.human(total)}"
        elif t == "images":
            msg = "고른 쪽만 바꿔요." if nsel else "모든 쪽을 바꿔요."
        if self.result_msg and ok:
            self.summary.config(text=self.result_msg, fg=C["acc_h"])
        else:
            self.summary.config(text=msg, fg=C["sub"] if ok else C["warn"])
        self.go.set_enabled(ok)

    # --- 쪽 격자 ---
    def cell(self):
        P = self.P
        return P(THUMB + 22), P(THUMB + 62)

    def cols(self):
        cw, _ = self.cell()
        return max(1, (self.cv.winfo_width() - self.P(16)) // cw)

    def pos(self, i):
        cw, ch = self.cell()
        c = self.cols()
        return self.P(12) + (i % c) * cw, self.P(12) + (i // c) * ch

    def layout(self):
        cv, P = self.cv, self.P
        cv.delete("all")
        n = len(self.pages)
        if not n:
            self.draw_empty()
            self.refresh_counts()
            return
        cw, ch = self.cell()
        T = P(THUMB)
        for i, pg in enumerate(self.pages):
            x, y = self.pos(i)
            sel = pg.uid in self.sel
            cv.create_rectangle(x, y, x + cw - P(10), y + ch - P(8), fill="#1d3a31" if sel else C["panel"],
                                outline=C["acc"] if sel else C["panel"], width=2, tags=("cell", f"p{pg.uid}"))
            ph = self.photo.get((pg.uid, pg.rot, len(pg.stamps)))
            cx = x + (cw - P(10)) // 2
            if ph:
                cv.create_image(cx, y + P(8) + T // 2, image=ph, tags=(f"p{pg.uid}",))
            else:
                cv.create_rectangle(cx - T // 3, y + P(14), cx + T // 3, y + T, fill=C["surf"], outline="")
                cv.create_text(cx, y + T // 2, text="불러오는 중", fill=C["mute"], font=(FONT, 8))
                self.request_thumb(pg)
            cv.create_text(cx, y + T + P(22), text=str(i + 1), fill=C["text"], font=(FONT, 10, "bold"))
            name = os.path.basename(pg.src.path)
            if len(name) > 20:
                name = name[:9] + "…" + name[-9:]
            sub = name + (f" · {pg.index + 1}쪽" if pg.src.reader is not None and len(pg.src.reader.pages) > 1 else "")
            cv.create_text(cx, y + T + P(40), text=sub, fill=C["mute"], font=(FONT, 7))
            if pg.stamps:
                cv.create_text(x + P(10), y + P(10), text="도장", anchor="nw", fill="white", font=(FONT, 7, "bold"))
        rows = (n - 1) // self.cols() + 1
        cv.configure(scrollregion=(0, 0, cv.winfo_width(), self.P(12) + rows * ch + P(10)))
        self.refresh_counts()

    def draw_empty(self):
        cv, P = self.cv, self.P
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 50:
            return
        m = P(18)
        cv.create_rectangle(m, m, w - m, h - m, outline=C["line"], dash=(6, 5), width=2)
        cx, cy = w // 2, h // 2
        if not hasattr(self, "_drop_icon"):
            self._drop_icon = ImageTk.PhotoImage(ui.app_mark(ICON, P(56)))
        cv.create_image(cx, cy - P(52), image=self._drop_icon)
        cv.create_text(cx, cy + P(4), text="여기에 PDF나 사진을 끌어다 놓으세요", fill=C["text"], font=(FONT, 14, "bold"))
        cv.create_text(cx, cy + P(34), text="또는 눌러서 파일 고르기  ·  PDF · JPG · PNG · AI(일러스트) · PSD(포토샵)",
                       fill=C["sub"], font=(FONT, 9))
        cv.create_text(cx, cy + P(58), text="파일은 인터넷에 올라가지 않고, 원본은 그대로 남아요", fill=C["mute"], font=(FONT, 9))
        cv.configure(scrollregion=(0, 0, w, h))

    def refresh_counts(self):
        n = len(self.pages)
        files = len({id(p.src) for p in self.pages})
        self.count.config(text=(f"{files}개 파일 · {n}쪽" + (f" · {len(self.sel)}쪽 고름" if self.sel else "")) if n else "")
        has_sel = bool(self.sel) and not self.running
        for b in self.tool_btns[:4]:
            b.set_enabled(has_sel)
        self.tool_btns[4].set_enabled(bool(self.undo_stack) and not self.running)
        self.refresh_action()

    def index_at(self, x, y):
        cw, ch = self.cell()
        c = self.cols()
        col, row = int((x - self.P(12)) // cw), int((y - self.P(12)) // ch)
        if col < 0 or col >= c or row < 0:
            return None
        i = row * c + col
        return i if i < len(self.pages) else None

    def insert_at(self, x, y):
        cw, ch = self.cell()
        c = self.cols()
        col = max(0, min(c, round((x - self.P(12)) / cw)))
        row = max(0, int((y - self.P(12)) // ch))
        return max(0, min(len(self.pages), row * c + col))

    def on_press(self, e):
        if not self.pages:
            self.pick_files()
            return
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        i = self.index_at(x, y)
        self.drag = {"start": (e.x, e.y), "i": i, "moving": False}
        if i is None:
            if not (e.state & 0x5):
                self.sel.clear()
                self.layout()
            return
        uid = self.pages[i].uid
        if e.state & 0x1 and self.anchor is not None:  # Shift
            a = next((k for k, p in enumerate(self.pages) if p.uid == self.anchor), i)
            lo, hi = sorted((a, i))
            self.sel = {p.uid for p in self.pages[lo:hi + 1]}
        elif e.state & 0x4:  # Ctrl
            self.sel ^= {uid}
            self.anchor = uid
        elif uid not in self.sel:
            self.sel = {uid}
            self.anchor = uid
        self.layout()

    def on_motion(self, e):
        d = self.drag
        if not d or d["i"] is None or self.running:
            return
        if not d["moving"] and abs(e.x - d["start"][0]) + abs(e.y - d["start"][1]) < self.P(8):
            return
        d["moving"] = True
        h = self.cv.winfo_height()
        if e.y < self.P(30):
            self.cv.yview_scroll(-1, "units")
        elif e.y > h - self.P(30):
            self.cv.yview_scroll(1, "units")
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        k = self.insert_at(x, y)
        self.cv.delete("marker")
        cw, ch = self.cell()
        if k < len(self.pages):
            mx, my = self.pos(k)
        else:
            mx, my = self.pos(len(self.pages) - 1)
            mx += cw
        self.cv.create_rectangle(mx - self.P(7), my, mx - self.P(3), my + ch - self.P(10), fill=C["acc"], outline="",
                                 tags="marker")
        self.cv.delete("ghost")
        self.cv.create_text(x + 14, y + 14, text=f"{len(self.sel)}쪽 옮기기", anchor="nw", fill="white",
                            font=(FONT, 9, "bold"), tags="ghost")
        d["k"] = k

    def on_release(self, e):
        d, self.drag = self.drag, None
        self.cv.delete("marker")
        self.cv.delete("ghost")
        if not d:
            return
        if d.get("moving") and "k" in d:
            self.move_sel_to(d["k"])
        elif d["i"] is not None and not (e.state & 0x5):
            uid = self.pages[d["i"]].uid
            if self.sel != {uid}:
                self.sel = {uid}
                self.anchor = uid
                self.layout()

    def on_double(self, e):
        i = self.index_at(self.cv.canvasx(e.x), self.cv.canvasy(e.y))
        if i is not None:
            self.sel = {self.pages[i].uid}
            self.open_stamp(view_only=True)

    # --- 쪽 편집 ---
    def snapshot(self):
        self.result_msg = ""
        self.undo_stack.append([self._clone(p) for p in self.pages])
        self.undo_stack = self.undo_stack[-30:]

    @staticmethod
    def _clone(p):
        q = E.Page.__new__(E.Page)
        q.src, q.index, q.rot, q.uid = p.src, p.index, p.rot, p.uid
        q.stamps = [dict(s) for s in p.stamps]
        return q

    def undo(self):
        if self.running or not self.undo_stack:
            return
        self.pages = self.undo_stack.pop()
        self.sel &= {p.uid for p in self.pages}
        self.layout()

    def select_all(self):
        self.sel = {p.uid for p in self.pages}
        self.layout()

    def move_sel_to(self, k):
        if not self.sel:
            return
        self.snapshot()
        moving = [p for p in self.pages if p.uid in self.sel]
        before = sum(1 for p in self.pages[:k] if p.uid in self.sel)
        rest = [p for p in self.pages if p.uid not in self.sel]
        k -= before
        self.pages = rest[:k] + moving + rest[k:]
        self.layout()

    def rotate(self, deg):
        if not self.sel or self.running:
            return
        self.snapshot()
        for p in self.pages:
            if p.uid in self.sel:
                p.rot = (p.rot + deg) % 360
        self.layout()

    def delete_sel(self):
        if not self.sel or self.running:
            return
        self.snapshot()
        self.pages = [p for p in self.pages if p.uid not in self.sel]
        self.sel.clear()
        self.layout()

    def selected_pages(self):
        return [p for p in self.pages if p.uid in self.sel]

    # --- 파일 넣기 ---
    def pick_files(self):
        if self.running:
            return
        exts = " ".join(f"*{e}" for e in sorted(E.ALL_EXT))
        fs = filedialog.askopenfilenames(title="파일 고르기", filetypes=[("PDF · 사진 · AI · PSD", exts), ("모든 파일", "*.*")])
        if fs:
            self.add_paths(list(fs))

    def add_paths(self, paths):
        if self.running:
            return
        files = E.collect(paths)
        if paths and not files:
            self.flash("PDF · 사진 · AI · PSD 파일만 넣을 수 있어요.")
            return
        added, errors, design = [], [], False
        for f in files:
            pw = None
            while True:
                try:
                    ps = E.load(self.lib, f, pw)
                    added += ps
                    design = design or E.kind_of(f) in ("ai", "psd")
                    break
                except E.NeedPassword:
                    pw = simpledialog.askstring(APP, f"'{os.path.basename(f)}'에 암호가 걸려 있어요.\n암호를 입력하세요.",
                                                show="•", parent=self.root)
                    if not pw:
                        errors.append(f"{os.path.basename(f)}: 암호를 입력하지 않았어요")
                        break
                except E.LoadError as ex:
                    errors.append(f"{os.path.basename(f)}: {ex}")
                    break
                except Exception as ex:
                    errors.append(f"{os.path.basename(f)}: 열 수 없어요 ({str(ex)[:40]})")
                    break
        if added:
            self.snapshot()
            self.pages += added
            self.sel = set()
        self.layout()
        if errors:
            messagebox.showwarning(APP, "열지 못한 파일이 있어요.\n\n" + "\n".join(errors[:8]), parent=self.root)
        if design:
            self.show_design_hint()

    def show_design_hint(self):
        """AI·PSD 도안을 넣었을 때: 칼렛스토어 맞춤 제작 안내 (한 번만)"""
        if getattr(self, "_design_hint", False):
            return
        self._design_hint = True
        for w in self.after_row.winfo_children():
            w.destroy()
        lk = tk.Label(self.after_row, text="이 도안으로 박스 · 봉투 제작 견적 받기 →", bg=C["panel"], fg=C["acc"],
                      font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(QUOTE_URL))

    def flash(self, text):
        self.summary.config(text=text, fg=C["warn"])
        self.root.after(3500, self.refresh_action)

    # --- 썸네일 (한 줄로 차례차례) ---
    def request_thumb(self, pg):
        key = (pg.uid, pg.rot, len(pg.stamps))
        if key in self.thumbs:
            return
        self.thumbs[key] = None
        self.render_q.put((key, pg))

    def _render_loop(self):
        while True:
            key, pg = self.render_q.get()
            try:
                im = E.render(pg, max_px=self.P(THUMB))
                frame = Image.new("RGB", (im.width + 2, im.height + 2), "#3a3f4a")
                frame.paste(im, (1, 1))
                self.q.put(("thumb", (key, frame)))
            except Exception:
                bad = Image.new("RGB", (self.P(100), self.P(140)), C["surf"])
                ImageDraw.Draw(bad).text((10, 60), "?", fill="white")
                self.q.put(("thumb", (key, bad)))

    # --- 작업 실행 ---
    def default_dir(self):
        return os.path.dirname(self.pages[0].src.path) if self.pages else os.path.expanduser("~")

    def default_stem(self):
        return os.path.splitext(os.path.basename(self.pages[0].src.path))[0] if self.pages else "문서"

    def run_task(self):
        if self.running or not self.pages or not self.go.enabled:
            return
        t, v = self.task.get(), self.v
        pages = list(self.pages)
        stem, folder = self.default_stem(), self.default_dir()
        files = len({id(p.src) for p in pages})
        fit = bool(v["fit_a4"].get())   # 작업 스레드에서는 화면 값을 읽지 않는다
        job = None
        if t == "save":
            name = f"{stem}_합본.pdf" if files > 1 else f"{stem}_편집.pdf"
            out = filedialog.asksaveasfilename(title="PDF로 저장", initialdir=folder, initialfile=name,
                                               defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
            if not out:
                return
            if any(os.path.normcase(os.path.abspath(out)) == os.path.normcase(p.src.path) for p in pages):
                messagebox.showinfo(APP, "원본과 같은 이름에는 저장할 수 없어요. 다른 이름을 골라 주세요.")
                return
            lvl = v["level"].get() if v["shrink"].get() else None
            job = lambda prog: [E.save_pdf(pages, out, fit_a4=fit, compress=lvl, progress=prog) and out]
        elif t == "split":
            out_dir = E.unique(os.path.join(folder, f"{stem}_나눔"))
            mode, val = v["split_mode"].get(), v["split_val"].get()
            job = lambda prog: E.split(pages, out_dir, stem, mode, val, progress=prog)
        elif t == "compress":
            lvl = v["level"].get()
            if v["each_file"].get() and files > 1:
                groups = []
                for p in pages:
                    if not groups or groups[-1][0] is not p.src:
                        groups.append((p.src, []))
                    groups[-1][1].append(p)

                def job(prog):
                    outs = []
                    for gi, (src, ps) in enumerate(groups):
                        o = E.unique(os.path.join(os.path.dirname(src.path),
                                                  os.path.splitext(os.path.basename(src.path))[0] + "_압축.pdf"))
                        E.save_pdf(ps, o, fit_a4=fit, compress=lvl)
                        outs.append(o)
                        prog(gi + 1, len(groups))
                    return outs
            else:
                o = E.unique(os.path.join(folder, f"{stem}_압축.pdf"))
                job = lambda prog: [E.save_pdf(pages, o, fit_a4=fit, compress=lvl, progress=prog) and o]
        elif t == "images":
            src_pages = self.selected_pages() or pages
            out_dir = E.unique(os.path.join(folder, f"{stem}_이미지"))
            fmt, dpi = v["img_fmt"].get(), int(v["dpi"].get())
            job = lambda prog: E.to_images(src_pages, out_dir, stem, fmt, dpi, progress=prog)
        before = sum(s.size for s in {id(p.src): p.src for p in pages}.values())
        self.settings.update({"fit_a4": v["fit_a4"].get(), "level": v["level"].get(), "img_fmt": v["img_fmt"].get(),
                              "dpi": int(v["dpi"].get()), "split_mode": v["split_mode"].get(),
                              "split_val": v["split_val"].get(), "task": t})
        save_settings(self.settings)
        self.running = True
        self.go.config(text="처리 중…")
        self.go.set_enabled(False)
        self.refresh_counts()
        for w in self.after_row.winfo_children():
            w.destroy()

        def work():
            try:
                outs = job(lambda a, b: self.q.put(("progress", (a, b))))
                self.q.put(("done", (t, outs, before)))
            except ValueError as ex:
                self.q.put(("fail", str(ex)))
            except PermissionError:
                self.q.put(("fail", "저장할 수 없어요. 같은 이름의 파일이 다른 프로그램에서 열려 있는지 확인해 주세요."))
            except Exception as ex:
                self.q.put(("fail", f"처리하지 못했어요: {str(ex)[:80]}"))
        threading.Thread(target=work, daemon=True).start()
        if not self.demo:
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event=t)

    def finish(self, t, outs, before):
        self.running = False
        self.go.set_enabled(True)
        self.refresh_counts()
        outs = [o for o in outs if o]
        if not outs:
            self.summary.config(text="만든 파일이 없어요.", fg=C["warn"])
            return
        after = sum(os.path.getsize(o) for o in outs if os.path.exists(o))
        if t == "save":
            msg = f"저장했어요  ·  {os.path.basename(outs[0])}  ({E.human(after)})"
        elif t == "split":
            msg = f"{len(outs)}개 파일로 나눴어요."
        elif t == "compress":
            pct = (1 - after / before) * 100 if before else 0
            msg = (f"{E.human(before)} → {E.human(after)}  ({pct:.0f}% 줄었어요)" if pct >= 1
                   else "이미 충분히 작은 파일이라 더 줄이지 못했어요.")
        else:
            msg = f"이미지 {len(outs)}장을 만들었어요."
        self.result_msg = msg
        self.summary.config(text=msg, fg=C["acc_h"])
        for w in self.after_row.winfo_children():
            w.destroy()
        single = len(outs) == 1
        lk = tk.Label(self.after_row, text="결과 열기" if single else "결과 폴더 열기",
                      bg=C["panel"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: ui.open_path(outs[0]) if single else ui.reveal(outs[0]))
        if single:
            l2 = tk.Label(self.after_row, text="폴더에서 보기", bg=C["panel"], fg=C["sub"], font=(FONT, 9), cursor="hand2")
            l2.pack(side="left", padx=self.P(12))
            l2.bind("<Button-1>", lambda e: ui.reveal(outs[0]))

    # --- 도장 · 서명 / 크게 보기 ---
    def open_stamp(self, view_only=False):
        sel = self.selected_pages()
        if not sel:
            return
        StampWindow(self, sel, view_only)

    def apply_stamp(self, pages, stamp):
        self.snapshot()
        for p in pages:
            p.stamps = [s for s in p.stamps if s.get("path") != stamp["path"]] + [dict(stamp)]
        self.layout()

    def clear_stamps(self, pages):
        self.snapshot()
        for p in pages:
            p.stamps = []
        self.layout()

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
        tk.Label(f, text="문서는 PC 안에서만 처리하고, 원본은 덮어쓰지 않아요.", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 문서 정보는 보내지 않아요)", tel).pack(anchor="w")
        tk.Label(f, text="제거: Windows 설정 → 앱 → 설치된 앱 → CaretPDF → 제거", bg=C["bg"], fg=C["mute"],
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
        dirty = False
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "thumb":
                    key, im = val
                    self.photo[key] = ImageTk.PhotoImage(im)
                    self.thumbs[key] = True
                    dirty = True
                elif kind == "progress":
                    a, b = val
                    self.summary.config(text=f"처리 중  {a} / {b}", fg=C["text"])
                elif kind == "done":
                    self.finish(*val)
                elif kind == "fail":
                    self.running = False
                    self.go.set_enabled(True)
                    self.refresh_counts()
                    self.summary.config(text=val, fg=C["danger"])
                elif kind == "remote":
                    self.render_topbar()
        except queue.Empty:
            pass
        if dirty and not self.drag:
            self.layout()
        self.root.after(80, self.poll)

    def close(self):
        if self.running and not messagebox.askyesno(APP, "작업 중이에요. 그래도 닫을까요?"):
            return
        self.settings["task"] = self.task.get()
        save_settings(self.settings)
        self.lib.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


class StampWindow(tk.Toplevel):
    """쪽 크게 보기 + 도장·서명 넣기. 눌러서 위치, 끌어서 옮기기."""

    def __init__(self, app, pages, view_only=False):
        super().__init__(app.root)
        self.app, self.pages, self.P = app, pages, app.P
        self.page = pages[0]
        P = self.P
        self.title("도장 · 서명 넣기" if not view_only else "크게 보기")
        self.configure(bg=C["bg"])
        self.transient(app.root)
        self.stamp_path = tk.StringVar(value=app.settings.get("stamp") or "")
        self.wv = tk.DoubleVar(value=float(app.settings.get("stamp_w", 0.15)) * 100)
        self.all_pages = tk.BooleanVar(value=False)
        self.pos = None
        exist = [s for s in self.page.stamps]
        if exist:
            s = exist[-1]
            self.stamp_path.set(s["path"])
            self.wv.set(s["w"] * 100)
            self.pos = (s["x"], s["y"])
        sh = self.winfo_screenheight()
        self.maxh = min(int(sh * 0.78), P(820))
        base = E.render(self._bare(), max_px=self.maxh)
        self.base = base
        body = tk.Frame(self, bg=C["bg"])
        body.pack(padx=P(18), pady=P(16))
        self.cv = tk.Canvas(body, width=base.width, height=base.height, bg=C["canvas"], highlightthickness=0,
                            cursor="crosshair")
        self.cv.pack(side="left")
        self._bg = ImageTk.PhotoImage(base)
        self.cv.create_image(0, 0, image=self._bg, anchor="nw")
        side = tk.Frame(body, bg=C["bg"], width=P(270))
        side.pack(side="left", fill="y", padx=(P(16), 0))
        if view_only:
            label(side, f"{app.pages.index(self.page) + 1}쪽", fg=C["text"], size=12, bold=True).pack(fill="x")
            label(side, os.path.basename(self.page.src.path), size=8, wraplength=P(250)).pack(fill="x", pady=(P(4), 0))
            FlatButton(side, text="이 쪽에 도장·서명 넣기", command=lambda: (self.destroy(), app.open_stamp()),
                       bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold")).pack(fill="x", pady=(P(16), 0))
            FlatButton(side, text="닫기", command=self.destroy).pack(fill="x", pady=(P(6), 0))
            self.bind("<Escape>", lambda e: self.destroy())
            self._center()
            return
        label(side, "① 도장·서명 이미지", fg=C["text"], bold=True).pack(fill="x")
        label(side, "배경이 투명한 PNG가 가장 깔끔해요.", size=8, fg=C["mute"]).pack(fill="x")
        FlatButton(side, text="이미지 고르기", command=self.pick).pack(fill="x", pady=(P(6), 0))
        self.name = label(side, "", size=8, wraplength=P(250))
        self.name.pack(fill="x", pady=(P(4), 0))
        label(side, "② 넣을 곳을 왼쪽 쪽 그림에서 누르세요", fg=C["text"], bold=True).pack(fill="x", pady=(P(16), 0))
        label(side, "누른 뒤 끌어서 옮길 수 있어요.", size=8, fg=C["mute"]).pack(fill="x")
        label(side, "③ 크기", fg=C["text"], bold=True).pack(fill="x", pady=(P(16), P(4)))
        st = ttk.Style(self)
        st.configure("CP.Horizontal.TScale", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["bg"])
        ttk.Scale(side, from_=4, to=60, variable=self.wv, orient="horizontal", style="CP.Horizontal.TScale",
                  command=lambda v: self.draw()).pack(fill="x")
        if len(app.pages) > 1:
            check(side, f"모든 쪽({len(app.pages)}쪽)에 같은 자리로 넣기", self.all_pages).pack(fill="x", pady=(P(14), 0))
        if len(pages) > 1:
            label(side, f"고른 {len(pages)}쪽에 같은 자리로 들어가요.", size=8, fg=C["sub"]).pack(fill="x", pady=(P(6), 0))
        FlatButton(side, text="넣기", command=self.apply, bg=C["acc"], hover=C["acc_h"], fg="white",
                   font=(FONT, 11, "bold"), pady=P(9)).pack(fill="x", pady=(P(18), 0))
        FlatButton(side, text="이 쪽의 도장 지우기", command=self.clear).pack(fill="x", pady=(P(6), 0))
        FlatButton(side, text="닫기", command=self.destroy).pack(fill="x", pady=(P(6), 0))
        self.hint = label(side, "", size=8, fg=C["warn"], wraplength=P(250))
        self.hint.pack(fill="x", pady=(P(10), 0))
        self.cv.bind("<Button-1>", self.click)
        self.cv.bind("<B1-Motion>", self.click)
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self.apply())
        self.mark_src = None
        self.load_mark()
        self.draw()
        self._center()

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{max(0, (self.winfo_screenwidth() - w) // 2)}+{max(0, (self.winfo_screenheight() - h) // 3)}")
        self.grab_set()

    def _bare(self):
        q = App._clone(self.page)
        q.stamps = []
        return q

    def pick(self):
        f = filedialog.askopenfilename(parent=self, title="도장·서명 이미지 고르기",
                                       filetypes=[("이미지", "*.png *.jpg *.jpeg *.webp")])
        if f:
            self.stamp_path.set(f)
            self.load_mark()
            self.draw()

    def load_mark(self):
        p = self.stamp_path.get()
        self.mark_src = None
        if p and os.path.exists(p):
            try:
                self.mark_src = Image.open(p).convert("RGBA")
            except Exception:
                self.mark_src = None
        self.name.config(text=os.path.basename(p) if self.mark_src else "아직 고르지 않았어요")

    def click(self, e):
        if not self.mark_src:
            self.hint.config(text="먼저 도장·서명 이미지를 골라 주세요.")
            return
        W, H = self.base.size
        sw = W * self.wv.get() / 100
        sh = sw * self.mark_src.height / self.mark_src.width
        x = min(max(0, e.x - sw / 2), W - sw) / W
        y = min(max(0, e.y - sh / 2), H - sh) / H
        self.pos = (x, y)
        self.hint.config(text="")
        self.draw()

    def draw(self):
        self.cv.delete("mark")
        if not self.mark_src or not self.pos:
            return
        W, H = self.base.size
        sw = max(4, int(W * self.wv.get() / 100))
        sh = max(4, round(self.mark_src.height * sw / self.mark_src.width))
        self._mk = ImageTk.PhotoImage(self.mark_src.resize((sw, sh), Image.LANCZOS))
        x, y = self.pos[0] * W, self.pos[1] * H
        self.cv.create_image(x, y, image=self._mk, anchor="nw", tags="mark")
        self.cv.create_rectangle(x, y, x + sw, y + sh, outline=C["acc"], dash=(4, 3), tags="mark")

    def apply(self):
        if not self.mark_src:
            self.hint.config(text="먼저 도장·서명 이미지를 골라 주세요.")
            return
        if not self.pos:
            self.hint.config(text="넣을 곳을 왼쪽 그림에서 눌러 주세요.")
            return
        stamp = {"path": self.stamp_path.get(), "x": self.pos[0], "y": self.pos[1], "w": self.wv.get() / 100}
        targets = self.app.pages if self.all_pages.get() else self.pages
        self.app.apply_stamp(targets, stamp)
        self.app.settings["stamp"] = stamp["path"]
        self.app.settings["stamp_w"] = stamp["w"]
        save_settings(self.app.settings)
        self.destroy()

    def clear(self):
        self.app.clear_stamps(self.pages)
        self.destroy()


def main():

    if "--selftest" in sys.argv:  # 빌드 서버에서 exe가 제대로 도는지 확인 (결과: %TEMP%\caretsoft_selftest.txt)
        import tempfile
        out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
        try:
            from PIL import Image as _I
            src = os.path.join(tempfile.gettempdir(), "cp_selftest.png")
            _I.new("RGB", (800, 1100), "white").save(src)
            lib = E.Library()
            pages = E.load(lib, src)
            dst = os.path.join(tempfile.gettempdir(), "cp_selftest.pdf")
            E.save_pdf(pages, dst)
            again = E.load(lib, dst)
            assert E.render(again[0], max_px=120).size[1] > 0
            lib.close()
            assert ui.app_mark(ICON, 32).size == (32, 32)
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
