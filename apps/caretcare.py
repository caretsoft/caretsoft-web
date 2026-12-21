# -*- coding: utf-8 -*-
"""
CaretCare 1  -  by caretsoft
PC 보안 점검 + 최적화를 한 번에, 가볍게

  - 한 번에 점검: 보안 상태 · 정리할 용량 · 시작 프로그램 · 디스크를 한 화면 점수로
  - 보안: Microsoft Defender · 방화벽 · Windows 업데이트 · 계정 컨트롤 상태, 빠른 검사 맡기기
  - 정리: 임시 파일 · 브라우저 캐시 · 오류 보고서 · 휴지통 (무엇을 지울지 먼저 보여 줌)
  - 시작 프로그램: 켜기·끄기, 서명 없는 프로그램 표시
  - 큰 파일: 크기순, 지우면 휴지통으로
  - 실행 중: 메모리·CPU를 많이 쓰는 프로그램, 닫기
  - 자체 백신 엔진·레지스트리 청소·메모리 부스터는 넣지 않음
"""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from PIL import ImageTk

import careengine as E
import caretcore as cc
import caretui as ui
from caretui import C, FONT, FlatButton

APP = "CaretCare"
APP_KO = "칼렛케어"
VERSION = "1.1.4"
ICON = "banners/caretcare_icon.png"
HELP_URL = "https://caretsoft.co.kr/care"
SPEC = ui.AppSpec(APP, VERSION, "PC 보안 점검·최적화", ICON,
                  tips=["[한 번에 점검]을 누르면 보안 상태와 정리할 용량을 1분 안에 보여 줘요.",
                        "지우기 전에는 항상 무엇을 지울지 먼저 보여 줘요."],
                  privacy="점검 결과는 PC 밖으로 전송되지 않아요.")
GOOD, BAD, MID = "#16cf97", "#ff6b6b", "#ffd43b"


def settings_path():
    p = os.path.join(cc.data_dir(), APP)
    os.makedirs(p, exist_ok=True)
    return os.path.join(p, "settings.json")


def load_settings():
    s = {"telemetry": True, "big_mb": 100, "clean": {}}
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


def label(master, text, fg=None, size=9, bold=False, bg=None, **kw):
    return tk.Label(master, text=text, bg=bg or C["panel"], fg=fg or C["sub"],
                    font=(FONT, size, "bold" if bold else "normal"), anchor="w", justify="left", **kw)


def check(master, text, var, command=None, bg=None):
    return tk.Checkbutton(master, text=text, variable=var, command=command, bg=bg or C["panel"], fg=C["text"],
                          selectcolor=C["surf"], activebackground=bg or C["panel"], activeforeground=C["text"],
                          font=(FONT, 9), bd=0, highlightthickness=0, anchor="w")


# ---------------------------------------------------------------------------
# 예시 데이터 (화면 미리보기·스크린샷용)
# ---------------------------------------------------------------------------
DEMO = {
    "sec": {"score": 86, "items": [
        {"key": "av", "title": "백신 (Microsoft Defender)", "ok": True, "detail": "실시간 보호 켜짐", "fix": None},
        {"key": "sig", "title": "백신 최신 정보", "ok": True, "detail": "2026-12-20 업데이트", "fix": None},
        {"key": "scan", "title": "최근 검사", "ok": False, "detail": "12일 전", "fix": "scan"},
        {"key": "fw", "title": "방화벽", "ok": True, "detail": "모두 켜짐", "fix": None},
        {"key": "upd", "title": "Windows 업데이트", "ok": True, "detail": "마지막 설치 2026-12-10", "fix": None},
        {"key": "uac", "title": "사용자 계정 컨트롤", "ok": True, "detail": "켜짐", "fix": None},
        {"key": "cfa", "title": "랜섬웨어 보호 (폴더 보호)", "ok": None, "detail": "꺼짐 · 켜면 문서·사진 폴더를 몰래 바꾸지 못해요 (선택)", "fix": "x"},
        {"key": "threat", "title": "발견된 위협", "ok": True, "detail": "없음", "fix": None}]},
    "clean": [
        {"key": "temp", "title": "임시 파일", "desc": "프로그램이 쓰고 남긴 파일 (하루 지난 것만)", "size": 1_840_000_000, "count": 4210, "on": True, "paths": []},
        {"key": "browser", "title": "브라우저 캐시", "desc": "크롬·엣지·웨일·파이어폭스가 저장해 둔 웹페이지 조각 (로그인은 그대로)", "size": 2_310_000_000, "count": 9120, "on": True, "paths": [], "note": "브라우저를 닫고 정리하면 더 많이 지워져요"},
        {"key": "thumbs", "title": "미리보기 그림 캐시", "desc": "탐색기 썸네일 (필요하면 다시 만들어져요)", "size": 310_000_000, "count": 12, "on": False, "paths": []},
        {"key": "wer", "title": "오류 보고서 · 충돌 기록", "desc": "프로그램이 멈췄을 때 남은 보고서", "size": 420_000_000, "count": 38, "on": True, "paths": []},
        {"key": "recycle", "title": "휴지통", "desc": "휴지통에 들어 있는 파일 (비우면 되돌릴 수 없어요)", "size": 960_000_000, "count": 77, "on": False, "paths": []}],
    "startup": [
        {"name": "KakaoTalk", "exe": r"C:\Program Files (x86)\Kakao\KakaoTalk\KakaoTalk.exe", "scope": "user", "enabled": True, "can_toggle": True, "signed": True, "publisher": "Kakao Corp."},
        {"name": "OneDrive", "exe": r"C:\Users\sam\AppData\Local\Microsoft\OneDrive\OneDrive.exe", "scope": "user", "enabled": True, "can_toggle": True, "signed": True, "publisher": "Microsoft Corporation"},
        {"name": "Steam", "exe": r"C:\Program Files (x86)\Steam\steam.exe", "scope": "user", "enabled": True, "can_toggle": True, "signed": True, "publisher": "Valve Corp."},
        {"name": "UpdateHelper", "exe": r"C:\Users\sam\AppData\Roaming\uhelper\uh.exe", "scope": "user", "enabled": True, "can_toggle": True, "signed": False, "publisher": ""},
        {"name": "AhnLab Safe Transaction", "exe": r"C:\Program Files\AhnLab\Safe Transaction\asdsvc.exe", "scope": "machine", "enabled": True, "can_toggle": False, "signed": True, "publisher": "AhnLab, Inc."},
        {"name": "CaretCapture", "exe": r"C:\Users\sam\AppData\Local\caretsoft\CaretCapture\CaretCapture.exe", "scope": "user", "enabled": False, "can_toggle": True, "signed": True, "publisher": "Caretbio Inc."}],
    "disk": {"drive": "C:\\", "total": 512e9, "free": 61e9, "used": 451e9},
    "ads": [{"hwnd": 1, "title": "오늘의 특가", "cls": "AdWnd", "pid": 4120, "exe": r"C:\Program Files (x86)\FreeTool\ADmodule.exe",
             "name": "ADmodule.exe", "corner": "오른쪽 아래", "w": 360, "h": 260, "topmost": True, "signed": False, "publisher": ""},
            {"hwnd": 2, "title": "", "cls": "Chrome_WidgetWin_1", "pid": 5520, "exe": r"C:\Users\sam\AppData\Local\NewsPop\newspop.exe",
             "name": "newspop.exe", "corner": "오른쪽 아래", "w": 400, "h": 300, "topmost": True, "signed": True, "publisher": "NewsPop Co."}],
    "tasks": [{"path": "\\", "name": "FreeToolAdUpdate", "state": "Ready", "enabled": True, "exe": r"C:\Program Files (x86)\FreeTool\ADmodule.exe", "args": "/show", "author": "", "signed": False, "publisher": ""},
              {"path": "\\", "name": "GoogleUpdateTaskMachineUA", "state": "Ready", "enabled": True, "exe": r"C:\Program Files (x86)\Google\Update\GoogleUpdate.exe", "args": "/ua", "author": "", "signed": True, "publisher": "Google LLC"}],
}


# ---------------------------------------------------------------------------
# 본 창
# ---------------------------------------------------------------------------
class App:
    PAGES = [("home", "한 번에 점검"), ("sec", "보안"), ("clean", "용량 정리"), ("startup", "시작 프로그램"),
             ("ad", "광고 없애기"), ("big", "큰 파일"), ("proc", "실행 중")]

    def __init__(self, demo=False, page="home"):
        self.root = r = tk.Tk()
        r.title(f"{APP}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = load_settings()
        self.q = queue.Queue()
        self.data = {"sec": None, "clean": None, "startup": None, "big": None, "proc": None, "disk": None,
                     "ads": None, "tasks": None, "winads": None}
        self.ad_tab = "win"
        self.ad_watch_until = 0
        self.ad_seen = set()
        self.ad_msg = ""
        self.busy = set()
        self.page = tk.StringVar(value=page)
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        self.build()
        ui.fit_window(r, self.P(1080), self.P(700), self.P(960), self.P(620))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.after(100, self.poll)
        if demo:
            self.data.update(sec=DEMO["sec"], clean=DEMO["clean"], startup=DEMO["startup"], disk=DEMO["disk"])
        else:
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
            self.data["disk"] = E.disk_usage()
        self.show()

    def _style(self):
        P = self.P
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("Z.Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                     bordercolor=C["panel"], borderwidth=0, rowheight=P(30), font=(FONT, 9))
        st.configure("Z.Treeview.Heading", background=C["surf"], foreground=C["sub"], relief="flat",
                     borderwidth=0, font=(FONT, 9), padding=(P(6), P(5)))
        st.map("Z.Treeview", background=[("selected", C["surf2"])], foreground=[("selected", C["text"])])
        st.map("Z.Treeview.Heading", background=[("active", C["surf2"])])
        st.layout("Z.Treeview", [("Z.Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Z.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0,
                     arrowcolor=C["sub"], relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"],
                     bordercolor=C["panel"], arrowsize=P(12))
        st.configure("Z.Horizontal.TProgressbar", background=C["acc"], troughcolor=C["surf"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["surf"], thickness=P(6))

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
        tk.Label(tt, text=f"{APP_KO} · PC 보안 점검 · 용량 정리 · 시작 프로그램, 가볍게 한 번에", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w")
        FlatButton(head, text="설정", command=self.open_settings, font=(FONT, 9)).pack(side="right")
        FlatButton(head, text="사용법", command=lambda: webbrowser.open(HELP_URL), font=(FONT, 9)).pack(side="right", padx=P(6))
        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=1, column=0, sticky="ew", padx=P(20))
        self.render_topbar()
        body = tk.Frame(r, bg=C["bg"])
        body.grid(row=2, column=0, sticky="nsew", padx=P(20), pady=(P(6), 0))
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        nav = tk.Frame(body, bg=C["bg"], width=P(150))
        nav.grid(row=0, column=0, sticky="ns", padx=(0, P(14)))
        self.nav_btns = {}
        for key, text in self.PAGES:
            b = FlatButton(nav, text=text, command=lambda k=key: (self.page.set(k), self.show()), font=(FONT, 10),
                           anchor="w", padx=P(14), pady=P(9))
            b.pack(fill="x", pady=(0, P(4)))
            self.nav_btns[key] = b
        self.content = tk.Frame(body, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        self.content.grid(row=0, column=1, sticky="nsew")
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
            self.upd_label = tk.Label(ub, text=f"새 버전 {upd['latest']}이 나왔어요" + (f"  ·  {upd['notes']}" if upd.get("notes") else ""),
                                      bg="#1d3a31", fg="#bdf5df", font=(FONT, 9), anchor="w", padx=12, pady=7)
            self.upd_label.pack(side="left", fill="x", expand=True)
            b = tk.Label(ub, text="업데이트", bg=C["acc"], fg="white", font=(FONT, 9, "bold"), padx=12, pady=3)
            b.pack(side="right", padx=8)
            for w in (ub, self.upd_label, b):
                w.bind("<Button-1>", lambda e, u=upd: ui.start_update(self.root, SPEC, u, lambda t: self.upd_label.config(text=t)))
        note = self.remote.notice()
        if note:
            nl = tk.Label(self.topbar, text="공지  " + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT, 8), anchor="w")
            nl.pack(fill="x", pady=(0, self.P(6)))
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.config(cursor="hand2")
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

    # --- 작업 ---
    def work(self, key, fn, *args):
        if key in self.busy:
            return
        self.busy.add(key)

        def run():
            try:
                res = fn(*args)
            except Exception as ex:  # noqa: BLE001
                res = ex
            self.q.put(("data", (key, res)))
        threading.Thread(target=run, daemon=True).start()
        self.show()

    def check_all(self):
        self.work("sec", E.security_check)
        self.work("clean", E.scan_clean)
        self.work("startup", E.startup_items)
        self.data["disk"] = E.disk_usage() if not self.demo else self.data["disk"]
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="check")

    # --- 화면 ---
    def show(self):
        P = self.P
        cur = self.page.get()
        for k, b in self.nav_btns.items():
            on = k == cur
            b.restyle(bg=C["surf2"] if on else C["bg"], hover=C["surf2"], fg=C["text"] if on else C["sub"])
        for w in self.content.winfo_children():
            w.destroy()
        f = tk.Frame(self.content, bg=C["panel"])
        f.pack(fill="both", expand=True, padx=P(22), pady=P(18))
        getattr(self, "page_" + cur)(f)

    def _title(self, f, title, sub, btn=None, cmd=None, key=None):
        row = tk.Frame(f, bg=C["panel"])
        row.pack(fill="x")
        left = tk.Frame(row, bg=C["panel"])
        left.pack(side="left", fill="x", expand=True)
        label(left, title, fg=C["text"], size=14, bold=True).pack(fill="x")
        label(left, sub, size=9).pack(fill="x", pady=(self.P(2), 0))
        if btn:
            busy = key in self.busy
            FlatButton(row, text="확인하는 중…" if busy else btn, command=None if busy else cmd, bg=C["acc"] if not busy else C["surf2"],
                       hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"), padx=self.P(18), pady=self.P(8)).pack(side="right")

    def _tree(self, f, cols, height=None):
        box = tk.Frame(f, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.pack(fill="both", expand=True, pady=(self.P(14), 0))
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        tv = ttk.Treeview(box, style="Z.Treeview", show="headings", columns=[c[0] for c in cols], selectmode="extended")
        for c, t, w, a in cols:
            tv.heading(c, text=t, anchor=a)
            tv.column(c, width=self.P(w), anchor=a, stretch=a == "w")
        tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=tv.yview, style="Z.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        tv.tag_configure("bad", foreground=BAD)
        tv.tag_configure("off", foreground=C["mute"])
        tv.tag_configure("warn", foreground=MID)
        return tv

    # 점검 홈
    def page_home(self, f):
        P, d = self.P, self.data
        running = bool(self.busy & {"sec", "clean", "startup"})
        top = tk.Frame(f, bg=C["panel"])
        top.pack(fill="x")
        sec, clean, st, disk = d["sec"], d["clean"], d["startup"], d["disk"]
        score = self.total_score()
        cv = tk.Canvas(top, width=P(130), height=P(130), bg=C["panel"], highlightthickness=0)
        cv.pack(side="left")
        col = GOOD if (score or 0) >= 80 else MID if (score or 0) >= 60 else BAD
        cv.create_oval(P(8), P(8), P(122), P(122), outline=C["surf2"], width=P(10))
        if score is not None:
            cv.create_arc(P(8), P(8), P(122), P(122), start=90, extent=-3.6 * score, style="arc", outline=col, width=P(10))
        cv.create_text(P(65), P(58), text="–" if score is None else str(score), fill=C["text"], font=(FONT, 26, "bold"))
        cv.create_text(P(65), P(88), text="점" if score is not None else "점검 전", fill=C["sub"], font=(FONT, 9))
        info = tk.Frame(top, bg=C["panel"])
        info.pack(side="left", fill="x", expand=True, padx=(P(20), 0))
        if running:
            head = "점검하는 중이에요… 보통 30초~1분 걸려요"
        elif score is None:
            head = "버튼 하나로 PC 상태를 확인해요"
        else:
            head = "좋아요! 지금 상태를 유지하세요" if score >= 80 else "몇 가지만 손보면 더 안전하고 가벼워져요"
        label(info, head, fg=C["text"], size=14, bold=True).pack(fill="x")
        label(info, "보안 상태 · 정리할 용량 · 시작 프로그램 · 디스크 공간을 살펴봐요. 아무것도 자동으로 지우지 않아요.",
              wraplength=P(520)).pack(fill="x", pady=(P(4), P(12)))
        FlatButton(info, text="점검하는 중…" if running else ("다시 점검" if score is not None else "한 번에 점검"),
                   command=None if running else self.check_all, bg=C["surf2"] if running else C["acc"], hover=C["acc_h"],
                   fg="white", font=(FONT, 12, "bold"), padx=P(28), pady=P(10)).pack(anchor="w")
        grid = tk.Frame(f, bg=C["panel"])
        grid.pack(fill="both", expand=True, pady=(P(20), 0))
        for i in range(2):
            grid.grid_columnconfigure(i, weight=1, uniform="c")
        cards = []
        if sec and not isinstance(sec, Exception):
            bad = [x for x in sec["items"] if x["ok"] is False]
            cards.append(("보안", f"보안 점수 {sec['score']}점", "손볼 곳 없음" if not bad else "· " + "\n· ".join(x["title"] for x in bad[:3]),
                          GOOD if not bad else BAD, "sec", "보안 보기"))
        else:
            cards.append(("보안", "확인 전" if "sec" not in self.busy else "확인하는 중…", "백신 · 방화벽 · 업데이트", C["mute"], "sec", "보안 보기"))
        if clean and not isinstance(clean, Exception):
            tot = sum(t["size"] for t in clean if t.get("on"))
            cards.append(("용량 정리", f"{E.human(tot)} 정리할 수 있어요", "임시 파일 · 브라우저 캐시 · 오류 보고서", MID if tot > 500e6 else GOOD, "clean", "정리하러 가기"))
        else:
            cards.append(("용량 정리", "확인 전" if "clean" not in self.busy else "계산하는 중…", "임시 파일 · 캐시 · 휴지통", C["mute"], "clean", "정리하러 가기"))
        if st and not isinstance(st, Exception):
            on = [x for x in st if x["enabled"]]
            uns = [x for x in on if x.get("signed") is False]
            cards.append(("시작 프로그램", f"켤 때 함께 켜지는 프로그램 {len(on)}개",
                          (f"서명 없는 프로그램 {len(uns)}개 확인 필요" if uns else "모르는 프로그램이 있으면 끄세요"),
                          BAD if uns else (MID if len(on) > 8 else GOOD), "startup", "확인하기"))
        else:
            cards.append(("시작 프로그램", "확인 전", "PC를 켤 때 함께 켜지는 프로그램", C["mute"], "startup", "확인하기"))
        if disk:
            pct = 100 * disk["used"] / disk["total"] if disk["total"] else 0
            cards.append(("디스크 공간", f"{disk['drive']} 남은 공간 {E.human(disk['free'])}", f"{pct:.0f}% 사용 중",
                          BAD if pct > 90 else MID if pct > 80 else GOOD, "big", "큰 파일 찾기"))
        for i, (t, big, small, color, page, btn) in enumerate(cards):
            c = tk.Frame(grid, bg=C["surf"])
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0 if i % 2 == 0 else P(6), P(6) if i % 2 == 0 else 0), pady=(0, P(10)))
            tk.Frame(c, bg=color, width=P(4)).pack(side="left", fill="y")
            ci = tk.Frame(c, bg=C["surf"])
            ci.pack(side="left", fill="both", expand=True, padx=P(14), pady=P(12))
            label(ci, t, bg=C["surf"], size=9).pack(fill="x")
            label(ci, big, bg=C["surf"], fg=C["text"], size=12, bold=True).pack(fill="x", pady=(P(2), P(2)))
            label(ci, small, bg=C["surf"], size=9).pack(fill="x")
            FlatButton(ci, text=btn + " →", command=lambda p=page: (self.page.set(p), self.show()), bg=C["surf2"],
                       font=(FONT, 9), padx=P(10), pady=P(4)).pack(anchor="w", pady=(P(8), 0))

    def total_score(self):
        sec, clean, st, disk = (self.data[k] for k in ("sec", "clean", "startup", "disk"))
        if not sec or isinstance(sec, Exception):
            return None
        s = sec["score"] * 0.6
        tot = sum(t["size"] for t in clean if t.get("on")) if clean and not isinstance(clean, Exception) else 0
        s += 15 if tot < 500e6 else 10 if tot < 2e9 else 5
        on = [x for x in st if x["enabled"]] if st and not isinstance(st, Exception) else []
        s += 0 if any(x.get("signed") is False for x in on) else 5
        s += 10 if len(on) <= 8 else 5
        if disk:
            pct = disk["used"] / disk["total"] if disk["total"] else 0
            s += 10 if pct < 0.8 else 5 if pct < 0.9 else 0
        return int(round(min(100, s)))

    # 보안
    def page_sec(self, f):
        P = self.P
        sec = self.data["sec"]
        self._title(f, "보안 상태", "Windows에 들어 있는 백신(Microsoft Defender)과 보안 설정을 읽어서 보여 줘요. 검사는 Defender가 해요.",
                    "다시 확인", lambda: self.work("sec", E.security_check), "sec")
        if isinstance(sec, Exception) or not sec:
            label(f, "아직 확인하지 않았어요. [다시 확인]을 눌러 주세요." if not sec else f"읽지 못했어요: {sec}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        lst = tk.Frame(f, bg=C["panel"])
        lst.pack(fill="x", pady=(P(14), 0))
        for it in sec["items"]:
            row = tk.Frame(lst, bg=C["surf"])
            row.pack(fill="x", pady=(0, P(6)))
            mark, col = ("✓", GOOD) if it["ok"] else ("!", BAD) if it["ok"] is False else ("○", C["mute"])
            tk.Label(row, text=mark, bg=C["surf"], fg=col, font=(FONT, 13, "bold"), width=2).pack(side="left", padx=(P(10), 0), pady=P(8))
            label(row, it["title"], bg=C["surf"], fg=C["text"], size=10, bold=True, width=22).pack(side="left")
            label(row, it["detail"], bg=C["surf"]).pack(side="left", fill="x", expand=True)
            if it.get("fix"):
                txt = "빠른 검사" if it["fix"] == "scan" else "고치러 가기"
                FlatButton(row, text=txt, command=lambda x=it["fix"]: self.fix(x), bg=C["surf2"], font=(FONT, 9),
                           padx=P(10), pady=P(4)).pack(side="right", padx=P(10))
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(fill="x", pady=(P(10), 0))
        FlatButton(bar, text="검사 중…" if "scan" in self.busy else "Defender 빠른 검사", command=lambda: self.fix("scan"),
                   font=(FONT, 9, "bold"), bg=C["surf2"]).pack(side="left")
        FlatButton(bar, text="Windows 보안 열기", command=lambda: E.open_uri("windowsdefender://threat/"), font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, "CaretCare는 자체 백신 엔진이 없어요. 검사·치료는 Windows 기본 백신이 해요.", size=8, fg=C["mute"]).pack(side="right")

    def fix(self, what):
        if what == "scan":
            if self.demo:
                return
            self.work("scan", E.quick_scan)
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="scan")
        elif what.endswith(".exe"):
            try:
                os.startfile(what)  # noqa
            except Exception:
                pass
        else:
            E.open_uri(what)

    # 용량 정리
    def page_clean(self, f):
        P = self.P
        clean = self.data["clean"]
        self._title(f, "용량 정리", "지워도 되는 파일만 골라요. 무엇을 지울지 먼저 보여 주고, 쓰는 중인 파일은 건너뛰어요.",
                    "다시 계산", lambda: self.work("clean", E.scan_clean), "clean")
        if isinstance(clean, Exception) or not clean:
            label(f, "아직 계산하지 않았어요. [다시 계산]을 눌러 주세요." if not clean else f"계산하지 못했어요: {clean}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        self.clean_vars = {}
        lst = tk.Frame(f, bg=C["panel"])
        lst.pack(fill="x", pady=(P(14), 0))
        saved = self.settings.get("clean", {})
        for t in clean:
            v = tk.BooleanVar(value=saved.get(t["key"], t.get("on", True)))
            self.clean_vars[t["key"]] = v
            row = tk.Frame(lst, bg=C["surf"])
            row.pack(fill="x", pady=(0, P(6)))
            check(row, "", v, command=self._clean_sum, bg=C["surf"]).pack(side="left", padx=(P(10), 0))
            box = tk.Frame(row, bg=C["surf"])
            box.pack(side="left", fill="x", expand=True, pady=P(8))
            label(box, t["title"], bg=C["surf"], fg=C["text"], size=10, bold=True).pack(fill="x")
            label(box, t["desc"] + (f"  ·  {t['note']}" if t.get("note") else ""), bg=C["surf"], size=8).pack(fill="x")
            label(row, E.human(t["size"]), bg=C["surf"], fg=C["text"], size=11, bold=True).pack(side="right", padx=P(14))
        self.clean_bar = tk.Frame(f, bg=C["panel"])
        self.clean_bar.pack(fill="x", pady=(P(10), 0))
        self._clean_sum()

    def _clean_sum(self):
        for w in self.clean_bar.winfo_children():
            w.destroy()
        P = self.P
        sel = [t for t in self.data["clean"] if self.clean_vars[t["key"]].get()]
        tot = sum(t["size"] for t in sel)
        label(self.clean_bar, f"고른 항목 {len(sel)}개 · {E.human(tot)} 확보", fg=C["text"], size=11, bold=True).pack(side="left")
        busy = "do_clean" in self.busy
        FlatButton(self.clean_bar, text="정리하는 중…" if busy else "정리하기", command=None if busy else self.do_clean,
                   bg=C["surf2"] if busy or not sel else C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 11, "bold"),
                   padx=P(24), pady=P(8)).pack(side="right")
        if getattr(self, "clean_msg", ""):
            label(self.clean_bar, self.clean_msg, fg=GOOD).pack(side="right", padx=P(12))

    def do_clean(self):
        sel = [t for t in self.data["clean"] if self.clean_vars[t["key"]].get()]
        if not sel:
            return
        self.settings["clean"] = {k: v.get() for k, v in self.clean_vars.items()}
        save_settings(self.settings)
        if any(t["key"] == "recycle" for t in sel) and not messagebox.askyesno(APP, "휴지통을 비우면 되돌릴 수 없어요. 그래도 정리할까요?", parent=self.root):
            return
        if self.demo:
            return
        self.clean_msg = ""
        self.work("do_clean", E.run_clean, sel)

    # 시작 프로그램
    def page_startup(self, f):
        P = self.P
        st = self.data["startup"]
        self._title(f, "시작 프로그램", "PC를 켤 때 함께 켜지는 프로그램이에요. 끄면 켜는 속도가 빨라지고, 지우지는 않아서 언제든 다시 켤 수 있어요.",
                    "다시 확인", lambda: self.work("startup", E.startup_items), "startup")
        if isinstance(st, Exception) or st is None:
            label(f, "아직 확인하지 않았어요. [다시 확인]을 눌러 주세요." if st is None else f"읽지 못했어요: {st}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        tv = self._tree(f, [("name", "프로그램", 200, "w"), ("state", "상태", 70, "center"), ("pub", "만든 곳 (디지털 서명)", 220, "w"),
                            ("where", "위치", 280, "w")])
        for i, it in enumerate(st):
            pub = it.get("publisher") or ("서명 없음 · 확인 필요" if it.get("signed") is False else "-")
            tag = "bad" if it.get("signed") is False and it["enabled"] else ("off" if not it["enabled"] else "")
            tv.insert("", "end", iid=str(i), values=(it["name"], "켜짐" if it["enabled"] else "꺼짐", pub, it["exe"]), tags=(tag,))
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(fill="x", pady=(P(10), 0))

        def toggle(on):
            ok = 0
            for i in tv.selection():
                it = st[int(i)]
                if it["can_toggle"] and not self.demo:
                    ok += E.set_startup(it, on)
            if any(not st[int(i)]["can_toggle"] for i in tv.selection()):
                messagebox.showinfo(APP, "모든 사용자용 항목은 관리자 권한이 필요해요. 작업 관리자 → 시작 앱에서 바꿀 수 있어요.", parent=self.root)
            if ok:
                cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="startup")
            self.show()
        FlatButton(bar, text="고른 항목 끄기", command=lambda: toggle(False), bg=C["acc"], hover=C["acc_h"], fg="white",
                   font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bar, text="켜기", command=lambda: toggle(True), font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="파일 위치 열기", command=lambda: [ui.reveal(st[int(i)]["exe"]) for i in tv.selection()[:1]],
                   font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, "빨간 글씨는 디지털 서명이 없는 프로그램이에요. 모르는 프로그램이면 꺼 두세요.", size=8, fg=C["mute"]).pack(side="right")

    # 광고 없애기
    AD_TABS = [("win", "Windows 광고"), ("pop", "구석 광고 창"), ("task", "예약 작업"), ("web", "브라우저 알림 광고")]

    def page_ad(self, f):
        P = self.P
        self._title(f, "광고 없애기", "화면 구석에 뜨는 광고 창, 광고를 띄우는 예약 작업, Windows 자체 광고·추천, 사이트 알림 광고를 끄는 곳이에요.")
        seg = tk.Frame(f, bg=C["panel"])
        seg.pack(fill="x", pady=(P(12), 0))
        for k, t in self.AD_TABS:
            on = self.ad_tab == k
            FlatButton(seg, text=t, command=lambda k=k: (setattr(self, "ad_tab", k), self.show()), font=(FONT, 9, "bold" if on else "normal"),
                       bg=C["acc"] if on else C["surf"], hover=C["acc_h"] if on else C["surf2"], fg="white" if on else C["sub"],
                       padx=P(14), pady=P(6)).pack(side="left", padx=(0, P(6)))
        if self.ad_msg:
            label(f, self.ad_msg, size=9, fg=GOOD).pack(fill="x", pady=(P(8), 0))
        getattr(self, "_ad_" + self.ad_tab)(f)

    def _ad_win(self, f):
        P = self.P
        st = self.data["winads"]
        if st is None:
            st = self.data["winads"] = (E.win_ads_state() if not self.demo else [{"label": a[0], "on": i % 3 != 0} for i, a in enumerate(E.WIN_ADS)])
        on = sum(1 for x in st if x["on"])
        label(f, f"Windows가 시작 메뉴·잠금 화면·설정·탐색기에 보여 주는 광고와 추천이에요. 지금 {on}개가 켜져 있어요." if on else
              "✓ Windows 광고·추천이 모두 꺼져 있어요. 다시 보고 싶은 항목만 골라 켤 수 있어요.", size=10, fg=C["text"] if on else GOOD).pack(fill="x", pady=(P(12), 0))
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(side="bottom", fill="x", pady=(P(10), 0))
        tv = self._tree(f, [("label", "항목", 360, "w"), ("state", "상태", 140, "center")])
        for i, x in enumerate(st):
            tv.insert("", "end", iid=str(i), values=(x["label"], "켜짐 (광고 보임)" if x["on"] else "꺼짐"), tags=("warn" if x["on"] else "off",))

        def apply(off, picked):
            only = [int(i) for i in tv.selection()] if picked else None
            if picked and not only:
                messagebox.showinfo(APP, "목록에서 바꿀 항목을 골라 주세요. Ctrl이나 Shift를 누르고 누르면 여러 개를 고를 수 있어요.", parent=self.root)
                return
            if self.demo:
                for i in (only if only is not None else range(len(st))):
                    st[i]["on"] = not off
                n = len(only) if only is not None else len(st)
            else:
                n = E.set_win_ads(off, only)
                self.data["winads"] = None
            what = f"고른 {n}개" if picked else f"{n}개"
            self.ad_msg = (f"✓ Windows 광고·추천 {what}를 껐어요. 일부는 로그아웃하거나 PC를 다시 켜면 적용돼요." if off else f"✓ {what}를 원래대로(켜짐) 돌렸어요.")
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="ad_win" if off else "ad_win_undo")
            self.show()
        tv.configure(selectmode="extended")
        tv.bind("<Double-1>", lambda e: (lambda it: it and apply(st[int(it)]["on"], True))(tv.identify_row(e.y)))
        FlatButton(bar, text="고른 것 끄기", command=lambda: apply(True, True), bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bar, text="고른 것 켜기", command=lambda: apply(False, True), font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="모두 끄기", command=lambda: apply(True, False), font=(FONT, 9)).pack(side="left", padx=(P(14), 0))
        FlatButton(bar, text="모두 되돌리기", command=lambda: apply(False, False), font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, "줄을 두 번 누르면 그 항목만 켜고 꺼요. 관리자 권한이 필요 없어요.", size=8, fg=C["mute"]).pack(side="right")

    def _ad_pop(self, f):
        P = self.P
        ads = self.data["ads"]
        watching = time.time() < self.ad_watch_until
        row = tk.Frame(f, bg=C["panel"])
        row.pack(fill="x", pady=(P(12), 0))
        label(row, "무료 프로그램이 화면 구석이나 프로그램 창 안 구석에 띄우는 광고를 찾아요. 광고가 떠 있을 때 [지금 찾기], 못 찾으면 [마우스로 잡기], 언제 뜰지 모르면 [기다렸다 잡기].",
              size=9).pack(side="left", fill="x", expand=True)
        bb = tk.Frame(f, bg=C["panel"])
        bb.pack(fill="x", pady=(P(8), 0))
        FlatButton(bb, text="찾는 중…" if "ads" in self.busy else "지금 찾기", command=lambda: self.work("ads", E.all_ads),
                   bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bb, text=(f"기다리는 중 · {int((self.ad_watch_until - time.time()) // 60) + 1}분 남음 (멈추기)" if watching else "기다렸다 잡기 (30분)"),
                   command=self.toggle_ad_watch, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        pk = getattr(self, "_pick_left", 0)
        FlatButton(bb, text=(f"광고 위에 마우스를 올려 두세요 · {pk}" if pk else "마우스로 잡기"), command=self.pick_ad,
                   font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bb, "CaretCare 창이 켜져 있는 동안만 지켜봐요.", size=8, fg=C["mute"]).pack(side="right")
        if ads is None or isinstance(ads, Exception):
            label(f, "아직 찾지 않았어요." if ads is None else f"찾지 못했어요: {ads}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        if not ads:
            label(f, "지금 화면 구석에 떠 있는 광고 창이 없어요." + (" 광고가 뜨면 바로 알려 드릴게요." if watching else ""), size=10).pack(fill="x", pady=(P(20), 0))
            return
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(side="bottom", fill="x", pady=(P(10), 0))
        tv = self._tree(f, [("name", "프로그램", 150, "w"), ("pub", "만든 곳", 150, "w"), ("where", "위치·크기", 190, "center"), ("title", "창 제목", 130, "w"), ("exe", "파일", 260, "w")])
        for i, a in enumerate(ads):
            pub = a.get("publisher") or ("서명 없음" if a.get("signed") is False else "-")
            tv.insert("", "end", iid=str(i), values=(a["name"], pub, f'{a["corner"]} · {a["w"]}×{a["h"]}', a["title"] or "-", a["exe"]),
                      tags=("bad" if a.get("signed") is False else "",))
        if ads:
            tv.selection_set("0")

        def sel():
            return [ads[int(i)] for i in tv.selection()]

        def close_only():
            s = sel()
            for a in s:
                if not self.demo:
                    (E.hide_window if a.get("kind") == "inapp" else E.close_window)(a["hwnd"])
            self.data["ads"] = [a for a in ads if a not in s]
            self.ad_msg = ("광고를 숨겼어요. 다시 뜨면 [다시 안 뜨게]를 눌러 주세요." if any(a.get("kind") != "inapp" for a in s)
                           else "프로그램 안 광고 칸을 숨겼어요. 그 프로그램을 다시 켜면 다시 보일 수 있어요.")
            self.show()

        def block():
            s = sel()
            if not s:
                return
            inapp = [a for a in s if a.get("kind") == "inapp"]
            if inapp:  # 프로그램 안 광고는 그 프로그램(예: PDF 뷰어)을 끄면 안 되니 칸만 숨긴다
                for a in inapp:
                    if not self.demo:
                        E.hide_window(a["hwnd"])
                s = [a for a in s if a not in inapp]
                self.data["ads"] = [a for a in ads if a not in inapp]
                names = ", ".join(sorted({a["name"] for a in inapp}))
                self.ad_msg = (f"{names} 창 안의 광고 칸을 숨겼어요. 프로그램은 끄지 않았어요. "
                               "다시 켜면 또 보일 수 있으니, 광고 없는 다른 프로그램(예: CaretPDF)으로 바꾸는 것도 방법이에요.")
                if not s:
                    self.show()
                    return
            names = ", ".join(sorted({a["name"] for a in s}))
            if not messagebox.askyesno(APP, f"{names}\\n\\n이 프로그램을 끄고, PC를 켤 때나 예약 작업으로 다시 켜지지 않게 할까요?\\n"
                                            "프로그램은 지우지 않아요. 그 프로그램의 자동 업데이트가 같이 멈출 수 있어요.\\n"
                                            "되돌리려면 [시작 프로그램]·[예약 작업]에서 다시 켜면 돼요.", parent=self.root):
                return
            msgs = []
            for exe in sorted({a["exe"] for a in s if a["exe"]}):
                r = {"killed": True, "startup": [os.path.basename(exe)], "tasks": [], "need_admin": []} if self.demo else E.block_ad_source(exe)
                part = os.path.basename(exe) + ": " + ("껐어요" if r["killed"] else "이미 꺼져 있어요")
                if r["startup"] or r["tasks"]:
                    part += f" · 자동 실행 {len(r['startup']) + len(r['tasks'])}곳 막음"
                if r["need_admin"]:
                    part += f" · 관리자 권한이 필요한 {len(r['need_admin'])}곳은 못 막음"
                msgs.append(part)
                bl = self.settings.setdefault("blocked", [])
                if exe not in bl:
                    bl.append(exe)
            save_settings(self.settings)
            self.data["ads"] = [a for a in ads if a not in s]
            self.data["startup"] = None
            self.data["tasks"] = None
            self.ad_msg = "✓ " + " / ".join(msgs)
            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="ad_block")
            self.show()
        FlatButton(bar, text="다시 안 뜨게", command=block, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bar, text="창만 닫기", command=close_only, font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        FlatButton(bar, text="파일 위치 열기", command=lambda: [ui.reveal(a["exe"]) for a in sel()[:1] if a["exe"]], font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, "광고가 아닌 창(메신저 알림 등)이면 그냥 두세요.", size=8, fg=C["mute"]).pack(side="right")

    def pick_ad(self):
        """3초 동안 광고 위에 마우스를 올려 두면 그 창을 잡는다(클릭하면 광고가 열리니 누르지 않게)."""
        if getattr(self, "_pick_left", 0):
            return
        self._pick_left = 3
        self.show()

        def step():
            self._pick_left -= 1
            if self._pick_left > 0:
                self.show() if self.page.get() == "ad" else None
                self.root.after(1000, step)
                return
            self._pick_left = 0
            a = None if self.demo else E.window_at_cursor()
            if not a or a.get("error"):
                why = (a or {}).get("error")
                self.ad_msg = {"self": "CaretCare 창 위에 있었어요. 버튼을 누른 뒤 3초 안에 광고 위로 마우스를 옮겨 주세요.",
                               "system": "Windows 화면이라 잡지 않았어요.",
                               "big": f"{(a or {}).get('name') or '그 프로그램'} 본 화면이라 광고 칸을 구분하지 못했어요. 광고 그림 한가운데에 올려 주세요."}.get(
                    why, "마우스 아래에서 창을 찾지 못했어요.")
            else:
                cur = self.data["ads"] if isinstance(self.data["ads"], list) else []
                self.data["ads"] = [a] + [c for c in cur if c["hwnd"] != a["hwnd"]]
                self.ad_msg = f"{a['name']}의 창을 잡았어요. 광고가 맞으면 [다시 안 뜨게]나 [창만 닫기]를 누르세요."
            self.ad_tab = "pop"
            ui.bring_to_front(self.root)
            self.show()
        self.root.after(1000, step)

    def toggle_ad_watch(self):
        if time.time() < self.ad_watch_until:
            self.ad_watch_until = 0
        else:
            self.ad_watch_until = time.time() + 30 * 60
            self.ad_seen = {a["hwnd"] for a in (self.data["ads"] or []) if isinstance(self.data["ads"], list)}
            self.root.after(2000, self._ad_tick)
        self.show()

    def _ad_tick(self):
        if time.time() >= self.ad_watch_until:
            self.ad_watch_until = 0
            if self.page.get() == "ad":
                self.show()
            return

        if getattr(self, "_ad_running", False):
            self.root.after(3000, self._ad_tick)
            return
        self._ad_running = True

        def run():
            try:
                found = E.all_ads(signers=False) if not self.demo else []
                new = [a for a in found if a["hwnd"] not in self.ad_seen]
                if new:
                    E._add_signers(new)
                self.q.put(("adwatch", new))
            finally:
                self._ad_running = False
        threading.Thread(target=run, daemon=True).start()
        self.root.after(3000, self._ad_tick)

    def _ad_task(self, f):
        P = self.P
        ts = self.data["tasks"]
        row = tk.Frame(f, bg=C["panel"])
        row.pack(fill="x", pady=(P(12), 0))
        label(row, "정해진 시간마다 프로그램을 켜는 예약 작업이에요(Microsoft 것은 뺐어요). 광고 모듈이 여기에 숨어 있는 경우가 많아요.", size=9).pack(side="left", fill="x", expand=True)
        FlatButton(row, text="읽는 중…" if "tasks" in self.busy else "다시 읽기", command=lambda: self.work("tasks", E.scheduled_tasks), font=(FONT, 9)).pack(side="right")
        if ts is None:
            if "tasks" not in self.busy:
                self.root.after(10, lambda: self.work("tasks", E.scheduled_tasks))
            label(f, "읽는 중…", size=10).pack(fill="x", pady=(P(20), 0))
            return
        if isinstance(ts, Exception):
            label(f, f"읽지 못했어요: {ts}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(side="bottom", fill="x", pady=(P(10), 0))
        tv = self._tree(f, [("name", "작업 이름", 210, "w"), ("state", "상태", 70, "center"), ("pub", "만든 곳 (디지털 서명)", 190, "w"), ("exe", "실행하는 파일", 330, "w")])
        for i, t in enumerate(ts):
            pub = t.get("publisher") or ("서명 없음 · 확인 필요" if t.get("signed") is False else "-")
            tag = "bad" if t.get("signed") is False and t["enabled"] else ("off" if not t["enabled"] else "")
            tv.insert("", "end", iid=str(i), values=(t["name"], "켜짐" if t["enabled"] else "꺼짐", pub, (t["exe"] + " " + t["args"]).strip()), tags=(tag,))

        def toggle(on):
            fail = 0
            for i in tv.selection():
                t = ts[int(i)]
                if not self.demo and not E.set_task(t, on):
                    fail += 1
                elif self.demo:
                    t["enabled"] = on
            if fail:
                messagebox.showinfo(APP, f"{fail}개는 관리자 권한이 필요해요. 작업 스케줄러(시작 → '작업 스케줄러')에서 바꿀 수 있어요.", parent=self.root)
            self.show()
        FlatButton(bar, text="고른 작업 끄기", command=lambda: toggle(False), bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bar, text="켜기", command=lambda: toggle(True), font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, "업데이트 작업(Google·Adobe 등)은 켜 두는 게 안전해요. 모르는 이름·서명 없는 것만 끄세요.", size=8, fg=C["mute"]).pack(side="right")

    def _ad_web(self, f):
        P = self.P
        label(f, "인터넷 창을 닫아도 화면 오른쪽 아래에 '당첨·바이러스 감염·특가' 같은 알림이 뜨면, 예전에 어떤 사이트에서 [알림 허용]을 누른 경우예요. "
                 "아래 버튼으로 브라우저 알림 설정을 열고, 모르는 사이트를 [허용] 목록에서 지우세요.", size=10).pack(fill="x", pady=(P(14), 0))
        pages = E.browser_notify_pages() if not self.demo else [("크롬", "", ""), ("엣지", "", "")]
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(fill="x", pady=(P(14), 0))
        for name, exe, url in pages:
            FlatButton(bar, text=f"{name} 알림 설정 열기", command=lambda e=exe, u=url: (E.open_browser_page(e, u), cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="ad_web")),
                       bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left", padx=(0, P(6)))
        if not pages:
            label(bar, "크롬·엣지·웨일을 찾지 못했어요. 브라우저 설정 → 개인정보 및 보안 → 사이트 설정 → 알림에서 지우세요.", size=9).pack(side="left")
        label(f, "열린 화면에서 '사이트에서 알림을 보내도록 허용됨' 목록의 모르는 사이트 옆 ⋮ → [삭제]. 앞으로 묻지 않게 하려면 '사이트에서 알림 전송을 요청할 수 없음'을 고르세요.",
              size=9, fg=C["mute"]).pack(fill="x", pady=(P(12), 0))

    # 큰 파일
    def page_big(self, f):
        P = self.P
        big = self.data["big"]
        mb = self.settings.get("big_mb", 100)
        self._title(f, "큰 파일 찾기", f"바탕화면 · 문서 · 다운로드 · 동영상 · 사진 폴더에서 {mb}MB 넘는 파일을 크기순으로 찾아요. 지우면 휴지통으로 가요.",
                    "찾기", lambda: self.work("big", E.big_files, mb), "big")
        if isinstance(big, Exception) or big is None:
            label(f, "[찾기]를 누르면 찾아요." if big is None else f"찾지 못했어요: {big}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        tv = self._tree(f, [("name", "파일", 300, "w"), ("size", "크기", 90, "e"), ("date", "마지막 수정", 110, "center"), ("dir", "폴더", 260, "w")])
        for i, it in enumerate(big):
            tv.insert("", "end", iid=str(i), values=(os.path.basename(it["path"]), E.human(it["size"]),
                                                     time.strftime("%Y-%m-%d", time.localtime(it["mtime"])), os.path.dirname(it["path"])))
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(fill="x", pady=(P(10), 0))

        def trash():
            sel = [big[int(i)] for i in tv.selection()]
            if not sel:
                return
            tot = sum(x["size"] for x in sel)
            if not messagebox.askyesno(APP, f"{len(sel)}개 ({E.human(tot)})를 휴지통으로 보낼까요?\n휴지통에서 되살릴 수 있어요.", parent=self.root):
                return
            if not self.demo and E.to_recycle_bin([x["path"] for x in sel]):
                self.data["big"] = [x for x in big if x not in sel]
                cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="big_delete")
            self.show()
        FlatButton(bar, text="휴지통으로", command=trash, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold")).pack(side="left")
        FlatButton(bar, text="파일 위치 열기", command=lambda: [ui.reveal(big[int(i)]["path"]) for i in tv.selection()[:1]],
                   font=(FONT, 9)).pack(side="left", padx=(P(6), 0))
        label(bar, f"{len(big)}개 · 합계 {E.human(sum(x['size'] for x in big))}", size=9).pack(side="right")

    # 실행 중
    def page_proc(self, f):
        P = self.P
        pr = self.data["proc"]
        self._title(f, "지금 실행 중인 프로그램", "메모리와 CPU를 많이 쓰는 순서예요. 느려졌을 때 범인을 찾는 데 써요.",
                    "새로 고침", lambda: self.work("proc", E.heavy_processes), "proc")
        if isinstance(pr, Exception) or pr is None:
            label(f, "[새로 고침]을 누르면 보여 줘요." if pr is None else f"읽지 못했어요: {pr}", size=10).pack(fill="x", pady=(P(20), 0))
            return
        rows, total = pr
        if total:
            label(f, f"메모리 {total['pct']:.0f}% 사용 ({E.human(total['used'])} / {E.human(total['total'])})  ·  CPU {total['cpu']:.0f}%",
                  fg=C["text"], size=10, bold=True).pack(fill="x", pady=(P(10), 0))
        tv = self._tree(f, [("name", "프로그램", 260, "w"), ("mem", "메모리", 100, "e"), ("cpu", "CPU", 70, "e"), ("n", "창·작업 수", 90, "e")])
        for i, r in enumerate(rows):
            tv.insert("", "end", iid=str(i), values=(r["name"], E.human(r["mem"]), f"{r['cpu']:.0f}%", len(r["pids"])),
                      tags=("" if r["mine"] else "off",))
        bar = tk.Frame(f, bg=C["panel"])
        bar.pack(fill="x", pady=(P(10), 0))

        def kill():
            sel = [rows[int(i)] for i in tv.selection()]
            if not sel:
                return
            if not messagebox.askyesno(APP, "고른 프로그램을 닫을까요? 저장하지 않은 내용은 사라질 수 있어요.\n" + ", ".join(r["name"] for r in sel), parent=self.root):
                return
            for r in sel:
                if r["mine"]:
                    E.end_process(r["pids"])
            self.work("proc", E.heavy_processes)
        FlatButton(bar, text="고른 프로그램 닫기", command=kill, font=(FONT, 9)).pack(side="left")
        label(bar, "회색은 Windows 등 다른 계정의 프로그램이라 닫지 않아요.", size=8, fg=C["mute"]).pack(side="right")

    # 설정
    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title(f"{APP} 설정")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        f = tk.Frame(win, bg=C["bg"])
        f.pack(padx=26, pady=22)
        tk.Label(f, text=f"{APP} {VERSION}", bg=C["bg"], fg=C["text"], font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(f, text="점검 결과는 PC 밖으로 보내지 않아요.", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 점검 결과는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        row0 = tk.Frame(f, bg=C["bg"])
        row0.pack(fill="x", pady=(10, 0))
        tk.Label(row0, text="큰 파일 기준", bg=C["bg"], fg=C["text"], font=(FONT, 9)).pack(side="left")
        mb = tk.StringVar(value=str(self.settings.get("big_mb", 100)))
        ttk.Combobox(row0, textvariable=mb, values=["50", "100", "300", "500", "1000"], width=6, state="readonly").pack(side="left", padx=6)
        tk.Label(row0, text="MB 이상", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        tk.Label(f, text="제거: Windows 설정 → 앱 → 설치된 앱 → CaretCare → 제거", bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w", pady=(14, 0))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(16, 0))
        lk = tk.Label(row, text="caretsoft.co.kr  ·  cs@caretbio.com", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(ui.HOME_URL))

        def ok():
            self.settings["telemetry"] = bool(tel.get())
            self.settings["big_mb"] = int(mb.get())
            save_settings(self.settings)
            win.destroy()
            self.show()
        FlatButton(row, text="확인", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"), padx=22).pack(side="right")

    # 메시지 루프
    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "data":
                    key, res = val
                    self.busy.discard(key)
                    if key == "do_clean":
                        if isinstance(res, Exception):
                            self.clean_msg = f"정리하지 못했어요: {res}"
                        else:
                            freed, n, skipped = res
                            self.clean_msg = f"✓ {E.human(freed)} 확보" + (f" · 쓰는 중이라 {skipped}개 건너뜀" if skipped else "")
                            cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="clean")
                        self.busy.add("clean")
                        threading.Thread(target=lambda: self.q.put(("data", ("clean", E.scan_clean()))), daemon=True).start()
                    elif key == "scan":
                        if res == "opened":
                            messagebox.showinfo(APP, "Windows 보안 화면을 열었어요. [빠른 검사]를 눌러 주세요.\n(이 PC는 다른 프로그램이 검사를 시작하지 못하게 되어 있어요)", parent=self.root)
                        elif res == "done":
                            self.work("sec", E.security_check)
                    else:
                        self.data[key] = res
                    self.show()
                elif kind == "adwatch":
                    new = [a for a in val if a["hwnd"] not in self.ad_seen]
                    if new:
                        self.ad_seen |= {a["hwnd"] for a in new}
                        cur = self.data["ads"] if isinstance(self.data["ads"], list) else []
                        self.data["ads"] = cur + [a for a in new if a["hwnd"] not in {c["hwnd"] for c in cur}]
                        self.ad_tab, self.ad_msg = "pop", f"광고 창 {len(new)}개를 찾았어요. [다시 안 뜨게]를 누르면 앞으로 안 떠요."
                        self.page.set("ad")
                        ui.bring_to_front(self.root)
                    self.show() if self.page.get() == "ad" and new else None
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
                    self.banner2.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def close(self):
        save_settings(self.settings)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def selftest():
    import tempfile
    out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
    try:
        sec = E.security_check()
        assert "items" in sec and 0 <= sec["score"] <= 100
        res = E.scan_clean()
        assert len(res) == 5 and all("size" in t for t in res)
        d = tempfile.mkdtemp(prefix="cc_selftest_")
        p = os.path.join(d, "old.tmp")
        open(p, "wb").write(b"x" * 1000)
        os.utime(p, (time.time() - 3 * 86400,) * 2)
        freed, n, _ = E.run_clean([{"key": "t", "paths": [d], "min_age": 86400}])
        assert freed == 1000 and not os.path.exists(p), (freed, n)
        assert isinstance(E.startup_items(), list)
        big = os.path.join(d, "big.bin")
        with open(big, "wb") as f:
            f.truncate(2 * 1024 * 1024)
        assert E.big_files(1, folders=[d])[0]["path"] == big
        rows, tot = E.heavy_processes(5)
        assert rows and tot["total"] > 0
        assert isinstance(E.recent_installs(), list)
        assert isinstance(E.ad_windows(), list) and isinstance(E.scheduled_tasks(), list)
        assert isinstance(E.all_ads(), list) and isinstance(E.inapp_ads(), list) and callable(E.window_at_cursor) and callable(E.hide_window)
        assert len(E.win_ads_state()) == len(E.WIN_ADS)
        assert ui.app_mark(ICON, 32).size == (32, 32)
        r = tk.Tk()
        r.withdraw()
        r.update()
        r.destroy()
        msg = "OK" + (f" (보안 점수 {sec['score']}, 항목 {len(sec['items'])}개)")
    except Exception as ex:  # noqa: BLE001
        import traceback
        msg = "FAIL " + repr(ex) + "\n" + traceback.format_exc()
    with open(out, "a", encoding="utf-8") as f:
        f.write(f"{APP} {VERSION}: {msg}\n")
    sys.exit(0 if msg.startswith("OK") else 1)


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
    app = App(demo="--demo" in sys.argv)
    if not app.demo:
        ui.watch_inbox(app.root, APP, lambda p: ui.bring_to_front(app.root))
    app.run()


if __name__ == "__main__":
    main()
