# -*- coding: utf-8 -*-
"""
CaretRecord 1  -  by caretsoft
화면 녹화 윈도우 프로그램 (한글 이름 칼렛녹화)

  - 영역 · 창 · 전체 화면을 MP4로 (H.264, 카톡·유튜브에 바로 올릴 수 있게)
  - PC 소리 · 마이크를 같이 녹음 (둘 다 켜면 섞어서)
  - 일시정지 · 다시 시작, 단축키(Ctrl+Shift+R 시작/멈춤, Ctrl+Shift+P 일시정지)
  - 녹화 끝나면: 재생 · 폴더 · 앞뒤 자르기 · GIF 만들기 · 용량 줄이기
  - 녹화 표시 막대 · 테두리는 영상에 찍히지 않게 (Windows 10 2004 이후)
  - 영상은 PC 밖으로 전송하지 않음
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageGrab, ImageTk

import caretcore as cc
import caretui as ui
import recengine as R
from caretui import C, FONT, FlatButton

APP = "CaretRecord"
APP_KO = "칼렛녹화"
DEFAULT_MIC = cc.tr("기본 마이크")  # 마이크 목록의 기본값 (화면 언어로)
VERSION = "1.1.2"
ICON = "banners/caretrecord_icon.png"
HELP_URL = "https://caretsoft.co.kr/record"
SPEC = ui.AppSpec(APP, VERSION, "화면 녹화·소리 녹음·GIF", ICON,
                  tips=["Ctrl+Shift+R로 언제든 녹화를 시작하고 멈출 수 있어요.",
                        "PC 소리와 마이크를 같이 켜면 설명하면서 녹화할 수 있어요."],
                  privacy="녹화한 영상은 PC 밖으로 전송되지 않아요.")
IS_WIN = sys.platform == "win32"
if IS_WIN:
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
    user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]
    user32.GetParent.argtypes = [wt.HWND]
    user32.GetParent.restype = wt.HWND
    kernel32.GetCurrentThreadId.restype = wt.DWORD

QUALITY = [("high", "고화질"), ("normal", "보통"), ("small", "작게")]
FPS = [(15, "15"), (30, "30"), (60, "60")]
HOTKEYS = {"toggle": "Ctrl+Shift+R", "pause": "Ctrl+Shift+P"}


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
def default_dir():
    vids = os.path.join(os.path.expanduser("~"), "Videos")
    return os.path.join(vids if os.path.isdir(vids) else os.path.expanduser("~"), APP)


DEFAULTS = {"mode": "region", "system_audio": True, "mic": False, "mic_name": "", "quality": "normal", "fps": 30,
            "cursor": True, "countdown": True, "save_dir": "", "hide_main": True, "telemetry": True,
            "last_box": None}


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
    s["save_dir"] = s.get("save_dir") or default_dir()
    return s


def save_settings(s):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 화면 정보
# ---------------------------------------------------------------------------
def virtual_screen(root):
    if IS_WIN:
        g = user32.GetSystemMetrics
        return g(76), g(77), g(78), g(79)
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def monitor_at_cursor(root):
    """마우스가 있는 모니터 (l,t,r,b)"""
    if IS_WIN:
        class MI(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.MonitorFromPoint.restype = wt.HANDLE
        h = user32.MonitorFromPoint(pt, 2)
        mi = MI()
        mi.cbSize = ctypes.sizeof(MI)
        if user32.GetMonitorInfoW(h, ctypes.byref(mi)):
            r = mi.rcMonitor
            return r.left, r.top, r.right, r.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def exclude_from_capture(win):
    """녹화 표시(막대·테두리)가 영상에 찍히지 않게 (WDA_EXCLUDEFROMCAPTURE)"""
    if not IS_WIN:
        return
    try:
        win.update_idletasks()
        hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
        user32.SetWindowDisplayAffinity(hwnd, 0x11)
    except Exception:
        pass


def parse_hotkey(text):
    mods = {"CTRL": 0x2, "SHIFT": 0x4, "ALT": 0x1}
    m, vk = 0, None
    for p in text.upper().split("+"):
        if p in mods:
            m |= mods[p]
        elif len(p) == 1:
            vk = ord(p)
        elif p.startswith("F") and p[1:].isdigit():
            vk = 0x6F + int(p[1:])
    return (m, vk) if vk else None


class Hotkeys:
    def __init__(self, q):
        self.q, self.tid, self.failed = q, None, []

    def start(self):
        if IS_WIN:
            threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        self.tid = kernel32.GetCurrentThreadId()
        msg = wt.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        ids = {}
        for i, (name, text) in enumerate(HOTKEYS.items(), start=1):
            hk = parse_hotkey(text)
            if hk and user32.RegisterHotKey(None, i, hk[0] | 0x4000, hk[1]):
                ids[i] = name
            else:
                self.failed.append(text)
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam in ids:
                self.q.put(("hotkey", ids[msg.wParam]))


# ---------------------------------------------------------------------------
# 영역 고르기
# ---------------------------------------------------------------------------
class Selector:
    """어두워진 화면 위에서 드래그(영역) 또는 클릭(창). done((l,t,r,b) 화면 좌표 | None)"""

    def __init__(self, app, mode, done):
        self.app, self.mode, self.done = app, mode, done
        vx, vy, vw, vh = virtual_screen(app.root)
        self.ox, self.oy = vx, vy
        try:
            full = ImageGrab.grab(all_screens=True) if IS_WIN else ImageGrab.grab()
        except Exception:
            full = Image.new("RGB", (vw, vh), (30, 30, 30))
        self.full = full.convert("RGB")
        self.W, self.H = self.full.size
        self.windows = []
        for title, (l, t, r, b), hwnd in R.list_windows():
            self.windows.append(((l - vx, t - vy, r - vx, b - vy), title))
        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.geometry(f"{self.W}x{self.H}+{vx}+{vy}")
        dark = Image.blend(self.full, Image.new("RGB", self.full.size, (0, 0, 0)), 0.55)
        self._bg = ImageTk.PhotoImage(dark)
        self.c = tk.Canvas(self.top, width=self.W, height=self.H, highlightthickness=0, bd=0, cursor="crosshair")
        self.c.pack()
        self.c.create_image(0, 0, anchor="nw", image=self._bg)
        self._imgs = {}
        self.start = None
        self.box = None
        self.hover = None
        hint = cc.tr("녹화할 창을 클릭하세요" if mode == "window" else "녹화할 영역을 드래그하세요 · 창을 클릭하면 그 창 크기로") + cc.tr("  ·  Esc 취소")
        mx, my, mr, mb = monitor_at_cursor(app.root)
        t = self.c.create_text((mx + mr) // 2 - vx, my - vy + 44, text=hint, fill="white", font=(FONT, 12, "bold"), tags="hint")
        x0, y0, x1, y1 = self.c.bbox(t)
        self.c.create_rectangle(x0 - 18, y0 - 10, x1 + 18, y1 + 10, fill="#000000", outline="", tags="hint")
        self.c.tag_raise(t)
        self.c.bind("<Motion>", self.motion)
        self.c.bind("<ButtonPress-1>", self.press)
        self.c.bind("<B1-Motion>", self.drag)
        self.c.bind("<ButtonRelease-1>", self.release)
        self.c.bind("<ButtonPress-3>", lambda e: self.finish(None))
        self.top.bind("<Escape>", lambda e: self.finish(None))
        self.top.after(40, self._focus)

    def _focus(self):
        try:
            self.top.focus_force()
            self.top.grab_set()
        except tk.TclError:
            pass

    def window_at(self, x, y):
        for box, title in self.windows:  # 위에 있는 창부터
            if box[0] <= x < box[2] and box[1] <= y < box[3]:
                return box, title
        return None

    def show(self, box, label=None):
        self.c.delete("sel")
        x0, y0, x1, y1 = [int(v) for v in box]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.W, x1), min(self.H, y1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        self._imgs["sel"] = ImageTk.PhotoImage(self.full.crop((x0, y0, x1, y1)))
        self.c.create_image(x0, y0, anchor="nw", image=self._imgs["sel"], tags="sel")
        self.c.create_rectangle(x0, y0, x1 - 1, y1 - 1, outline="#ff4d4f", width=2, tags="sel")
        w, h = R.even_box((x0, y0, x1, y1))[2] - x0, R.even_box((x0, y0, x1, y1))[3] - y0
        tid = self.c.create_text(x0 + 8, y0 - 15 if y0 > 34 else y0 + 15, anchor="w", fill="white",
                                 text=(label + "  ·  " if label else "") + f"{w} × {h}", font=(FONT, 9, "bold"), tags="sel")
        bx = self.c.bbox(tid)
        rid = self.c.create_rectangle(bx[0] - 6, bx[1] - 3, bx[2] + 6, bx[3] + 3, fill="#e03131", outline="", tags="sel")
        self.c.tag_raise(tid, rid)
        self.c.tag_raise("hint")

    def motion(self, e):
        if self.start:
            return
        hit = self.window_at(e.x, e.y)
        if hit != self.hover:
            self.hover = hit
            if hit:
                self.show(hit[0], hit[1][:30])
            else:
                self.c.delete("sel")

    def press(self, e):
        self.start = (e.x, e.y)
        self.box = None

    def drag(self, e):
        if self.mode == "window" or not self.start:
            return
        x0, y0 = self.start
        if abs(e.x - x0) + abs(e.y - y0) < 6:
            return
        self.box = (min(x0, e.x), min(y0, e.y), max(x0, e.x) + 1, max(y0, e.y) + 1)
        self.show(self.box)

    def release(self, e):
        box = self.box
        if not box or box[2] - box[0] < 40 or box[3] - box[1] < 40:
            hit = self.window_at(e.x, e.y)
            box = hit[0] if hit else None
        self.start = None
        if box:
            l, t, r, b = box
            l, t, r, b = max(0, l), max(0, t), min(self.W, r), min(self.H, b)
            self.finish(R.even_box((l + self.ox, t + self.oy, r + self.ox, b + self.oy)))
        elif self.mode == "window":
            pass  # 창이 아닌 곳: 다시 고르기

    def finish(self, box):
        try:
            self.top.grab_release()
            self.top.destroy()
        except tk.TclError:
            pass
        self.done(box)


# ---------------------------------------------------------------------------
# 녹화 중 표시
# ---------------------------------------------------------------------------
class Border:
    def __init__(self, root, box, color="#ff4d4f", t=3):
        self.wins = []
        l, top, r, b = box
        for x, y, w, h in ((l - t, top - t, r - l + 2 * t, t), (l - t, b, r - l + 2 * t, t),
                           (l - t, top, t, b - top), (r, top, t, b - top)):
            w_ = tk.Toplevel(root)
            w_.overrideredirect(True)
            w_.attributes("-topmost", True)
            w_.configure(bg=color)
            w_.geometry(f"{max(1, w)}x{max(1, h)}+{x}+{y}")
            exclude_from_capture(w_)
            self.wins.append(w_)

    def color(self, c):
        for w in self.wins:
            try:
                w.configure(bg=c)
            except tk.TclError:
                pass

    def close(self):
        for w in self.wins:
            try:
                w.destroy()
            except tk.TclError:
                pass


class Hud(tk.Toplevel):
    """녹화 영역 바깥(공간이 없으면 안쪽 위)에 뜨는 막대: ● 00:12  일시정지  멈추고 저장  취소"""

    def __init__(self, app, box, full_screen=False):
        super().__init__(app.root)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["line"])
        body = tk.Frame(self, bg=C["panel"])
        body.pack(padx=1, pady=1)
        self.dot = tk.Canvas(body, width=14, height=14, bg=C["panel"], highlightthickness=0)
        self.dot.create_oval(2, 2, 12, 12, fill="#ff4d4f", outline="", tags="d")
        self.dot.pack(side="left", padx=(12, 4))
        self.lab = tk.Label(body, text="00:00", bg=C["panel"], fg=C["text"], font=(FONT, 11, "bold"), padx=4, width=7)
        self.lab.pack(side="left", pady=7)
        self.meter = tk.Canvas(body, width=40, height=14, bg=C["panel"], highlightthickness=0)
        self.meter.pack(side="left", padx=(0, 6))
        self.pause_btn = FlatButton(body, text="일시정지", command=app.toggle_pause, font=(FONT, 9), padx=10, pady=4)
        self.pause_btn.pack(side="left", padx=(0, 4))
        FlatButton(body, text="■ 멈추고 저장", bg=C["acc"], hover=C["acc_h"], fg="white", command=app.stop_record,
                   font=(FONT, 9, "bold"), padx=12, pady=4).pack(side="left", padx=(0, 4))
        FlatButton(body, text="취소", command=app.cancel_record, font=(FONT, 9), padx=8, pady=4).pack(side="left", padx=(0, 8))
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        vx, vy, vw, vh = virtual_screen(app.root)
        x = max(vx + 4, min(box[2] - w, vx + vw - w - 4))
        y = box[1] - h - 10
        if y < vy + 4:
            y = box[3] + 10
        if y + h > vy + vh - 4 or full_screen:
            y = box[1] + 10  # 안쪽 위 (Windows 10 2004 이후는 영상에 안 찍힘)
            x = box[2] - w - 16
        self.geometry(f"+{int(x)}+{int(y)}")
        exclude_from_capture(self)
        self._blink = True

    def tick(self, secs, paused, levels):
        try:
            self.lab.config(text=R.mmss(secs))
            self._blink = (not self._blink) if not paused else True
            self.dot.itemconfig("d", fill=("#ffd43b" if paused else ("#ff4d4f" if self._blink else "#7a1f20")))
            self.pause_btn.config(text="다시 시작" if paused else "일시정지")
            self.meter.delete("all")
            for i, k in enumerate(("system", "mic")):
                if k in levels:
                    v = min(1.0, levels[k] * 1.6)
                    self.meter.create_rectangle(0, 2 + i * 6, 40, 6 + i * 6, fill=C["surf2"], outline="")
                    self.meter.create_rectangle(0, 2 + i * 6, int(40 * v), 6 + i * 6,
                                                fill="#12b886" if k == "system" else "#339af0", outline="")
        except tk.TclError:
            pass


class Countdown(tk.Toplevel):
    def __init__(self, root, box, secs, done):
        super().__init__(root)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        try:
            self.attributes("-alpha", 0.85)
        except tk.TclError:
            pass
        self.configure(bg="#111111")
        s = 150
        self.c = tk.Canvas(self, width=s, height=s, bg="#111111", highlightthickness=0)
        self.c.pack()
        cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        self.geometry(f"{s}x{s}+{cx - s // 2}+{cy - s // 2}")
        exclude_from_capture(self)
        self.n, self.done = secs, done
        self.bind("<Escape>", lambda e: self.finish(False))
        self.step()

    def step(self):
        if self.n <= 0:
            self.finish(True)
            return
        self.c.delete("all")
        self.c.create_text(75, 66, text=str(self.n), fill="white", font=(FONT, 60, "bold"))
        self.c.create_text(75, 128, text="Esc 취소", fill="#aaaaaa", font=(FONT, 9))
        self.n -= 1
        self.after(1000, self.step)

    def finish(self, go):
        try:
            self.destroy()
        except tk.TclError:
            pass
        self.done(go)


# ---------------------------------------------------------------------------
# 작은 부품
# ---------------------------------------------------------------------------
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


def to_trash(path):
    if IS_WIN:
        class SHF(ctypes.Structure):
            _fields_ = [("hwnd", wt.HWND), ("wFunc", wt.UINT), ("pFrom", wt.LPCWSTR), ("pTo", wt.LPCWSTR),
                        ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wt.BOOL), ("hNameMappings", ctypes.c_void_p),
                        ("lpszProgressTitle", wt.LPCWSTR)]
        op = SHF(None, 3, os.path.abspath(path) + "\0", None, 0x40 | 0x10 | 0x4, False, None, None)
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0:
            return True
    try:
        os.remove(path)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------------
# 본 창
# ---------------------------------------------------------------------------
class App:
    def __init__(self, demo=False):
        self.root = r = tk.Tk()
        r.title(f"{APP}  ·  {ui.BRAND}")
        r.configure(bg=C["bg"])
        self.demo = demo
        self.k = ui.ui_scale(r)
        self.P = lambda n: max(1, int(round(n * self.k)))
        self.settings = load_settings()
        self.q = queue.Queue()
        self.rec = None
        self.hud = self.border = None
        self.busy = False
        self.thumbs = {}
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=ui.BUILTIN_BANNERS)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(ui.app_mark(ICON, 64)))
        except Exception:
            pass
        self._style()
        s = self.settings
        self.v_mode = tk.StringVar(value=s["mode"])
        self.v_sys = tk.BooleanVar(value=s["system_audio"])
        self.v_mic = tk.BooleanVar(value=s["mic"])
        self.v_mic_name = tk.StringVar(value=s["mic_name"] or DEFAULT_MIC)
        self.v_quality = tk.StringVar(value=s["quality"])
        self.v_fps = tk.StringVar(value=str(s["fps"]))
        self.v_cursor = tk.BooleanVar(value=s["cursor"])
        self.v_count = tk.BooleanVar(value=s["countdown"])
        self.v_hide = tk.BooleanVar(value=s["hide_main"])
        self.mics = []
        self.build()
        ui.fit_window(r, self.P(980), self.P(680), self.P(880), self.P(600))
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.after(100, self.poll)
        r.after(300, self.refresh_list)
        self.hotkeys = Hotkeys(self.q)
        if not demo:
            self.hotkeys.start()
            self.remote.start()
            cc.ping(APP, VERSION, s.get("telemetry", True))
            threading.Thread(target=self._probe, daemon=True).start()

    def _probe(self):
        ok_sys, mics = R.audio_devices()
        enc = R.encoder()[0] if R.ffmpeg_ok() else None
        self.q.put(("probe", (ok_sys, mics, enc)))

    def _style(self):
        P = self.P
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("R.Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                     bordercolor=C["panel"], borderwidth=0, rowheight=P(30), font=(FONT, 9))
        st.configure("R.Treeview.Heading", background=C["surf"], foreground=C["sub"], relief="flat", borderwidth=0,
                     font=(FONT, 9), padding=(P(6), P(5)))
        st.map("R.Treeview", background=[("selected", "#5c1f22")], foreground=[("selected", "white")])
        st.map("R.Treeview.Heading", background=[("active", C["surf2"])])
        st.layout("R.Treeview", [("R.Treeview.treearea", {"sticky": "nswe"})])
        st.configure("R.Vertical.TScrollbar", background=C["surf2"], troughcolor=C["panel"], borderwidth=0,
                     arrowcolor=C["sub"], relief="flat", lightcolor=C["surf2"], darkcolor=C["surf2"],
                     bordercolor=C["panel"], arrowsize=P(12))
        st.configure("R.Horizontal.TScale", background=C["acc"], troughcolor=C["surf2"], borderwidth=0,
                     lightcolor=C["acc"], darkcolor=C["acc"], bordercolor=C["surf2"], sliderthickness=P(14))
        st.configure("R.TCombobox", fieldbackground=C["surf"], background=C["surf2"], foreground=C["text"],
                     arrowcolor=C["text"], bordercolor=C["line"], lightcolor=C["surf"], darkcolor=C["surf"])
        st.map("R.TCombobox", fieldbackground=[("readonly", C["surf"])], foreground=[("readonly", C["text"])])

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
        tk.Label(tt, text=f"{APP_KO} · 화면을 소리까지 MP4로, 끝나면 자르기 · GIF까지", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w")
        FlatButton(head, text="설정", command=self.open_settings, font=(FONT, 9)).pack(side="right")
        FlatButton(head, text="사용법", command=lambda: webbrowser.open(HELP_URL), font=(FONT, 9)).pack(side="right", padx=P(6))

        self.topbar = tk.Frame(r, bg=C["bg"])
        self.topbar.grid(row=1, column=0, sticky="ew", padx=P(20))
        self.render_topbar()

        body = tk.Frame(r, bg=C["bg"])
        body.grid(row=2, column=0, sticky="nsew", padx=P(20), pady=(P(4), 0))
        body.grid_columnconfigure(0, weight=0, minsize=P(360))
        body.grid_columnconfigure(1, weight=1)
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
        L = tk.Frame(body, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        L.grid(row=0, column=0, sticky="nsew", padx=(0, P(14)))
        pad = dict(padx=P(16))
        label(L, "무엇을 녹화할까요?", fg=C["text"], size=10, bold=True).pack(anchor="w", pady=(P(14), P(8)), **pad)
        cards = tk.Frame(L, bg=C["panel"])
        cards.pack(fill="x", **pad)
        self.mode_btns = {}
        for i, (m, t, d) in enumerate((("region", "영역", "드래그로 고르기"), ("window", "창", "창 하나만"),
                                       ("full", "전체 화면", "마우스 있는 모니터"))):
            f = tk.Frame(cards, bg=C["surf"], cursor="hand2", highlightthickness=2, highlightbackground=C["surf"])
            f.grid(row=0, column=i, sticky="nsew", padx=(0, P(6)))
            cards.grid_columnconfigure(i, weight=1, uniform="m")
            a = tk.Label(f, text=t, bg=C["surf"], fg=C["text"], font=(FONT, 10, "bold"))
            a.pack(pady=(P(10), 0))
            b = tk.Label(f, text=d, bg=C["surf"], fg=C["sub"], font=(FONT, 8))
            b.pack(pady=(P(2), P(10)))
            for w in (f, a, b):
                w.bind("<Button-1>", lambda e, m=m: self.v_mode.set(m))
            self.mode_btns[m] = f
        self.v_mode.trace_add("write", lambda *a: self.paint_modes())
        self.paint_modes()
        self.again_btn = FlatButton(L, text="↺ 지난번 영역 그대로", command=lambda: self.begin(reuse=True), font=(FONT, 8), padx=8, pady=3)
        self.again_btn.pack(anchor="w", pady=(P(6), 0), **pad)

        label(L, "소리", fg=C["text"], bold=True).pack(anchor="w", pady=(P(14), P(4)), **pad)
        check(L, "PC 소리 (유튜브·회의 소리 등)", self.v_sys).pack(anchor="w", **pad)
        mrow = tk.Frame(L, bg=C["panel"])
        mrow.pack(fill="x", **pad)
        check(mrow, "마이크", self.v_mic).pack(side="left")
        self.mic_box = ttk.Combobox(mrow, textvariable=self.v_mic_name, state="readonly", style="R.TCombobox",
                                    values=[DEFAULT_MIC], font=(FONT, 9), width=22)
        self.mic_box.pack(side="left", padx=(P(8), 0), fill="x", expand=True)
        self.audio_note = label(L, "", fg=C["mute"], size=8)
        self.audio_note.pack(anchor="w", **pad)

        label(L, "화질 · 초당 장면 수", fg=C["text"], bold=True).pack(anchor="w", pady=(P(12), P(4)), **pad)
        Seg(L, QUALITY, self.v_quality).pack(fill="x", **pad)
        Seg(L, [(str(v), t + "fps") for v, t in FPS], self.v_fps).pack(fill="x", pady=(P(4), 0), **pad)
        o = tk.Frame(L, bg=C["panel"])
        o.pack(fill="x", pady=(P(8), 0), **pad)
        check(o, "마우스 포인터 보이기", self.v_cursor).pack(side="left")
        check(o, "3초 세고 시작", self.v_count).pack(side="left", padx=(P(10), 0))

        self.start_btn = FlatButton(L, text="●  녹화 시작", command=self.begin, bg="#e03131", hover="#f03e3e", fg="white",
                                    font=(FONT, 13, "bold"), pady=P(12))
        self.start_btn.pack(fill="x", pady=(P(16), P(4)), **pad)
        self.status = label(L, f"단축키 {HOTKEYS['toggle']} 시작·멈춤  ·  {HOTKEYS['pause']} 일시정지", fg=C["mute"], size=8)
        self.status.pack(anchor="w", pady=(0, P(12)), **pad)

    def paint_modes(self):
        cur = self.v_mode.get()
        for m, f in self.mode_btns.items():
            f.configure(highlightbackground="#e03131" if m == cur else C["surf"])

    def build_right(self, body):
        P = self.P
        Rt = tk.Frame(body, bg=C["bg"])
        Rt.grid(row=0, column=1, sticky="nsew")
        Rt.grid_columnconfigure(0, weight=1)
        Rt.grid_rowconfigure(1, weight=1)
        bar = tk.Frame(Rt, bg=C["bg"])
        bar.grid(row=0, column=0, sticky="ew", pady=(0, P(6)))
        label(bar, "녹화한 영상", fg=C["text"], bold=True, bg=C["bg"]).pack(side="left")
        FlatButton(bar, text="폴더 열기", command=lambda: ui.open_path(self.out_dir()), font=(FONT, 9)).pack(side="right")
        self.dir_lab = label(bar, "", fg=C["mute"], size=8, bg=C["bg"])
        self.dir_lab.pack(side="right", padx=P(8))

        box = tk.Frame(Rt, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        box.grid(row=1, column=0, sticky="nsew")
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(0, weight=1)
        self.tv = ttk.Treeview(box, style="R.Treeview", show="headings", selectmode="browse",
                               columns=("name", "len", "size", "when"))
        for c, t, w, a in (("name", "이름", 250, "w"), ("len", "길이", 70, "center"), ("size", "크기", 80, "e"),
                           ("when", "만든 때", 120, "center")):
            self.tv.heading(c, text=t, anchor=a)
            self.tv.column(c, width=P(w), anchor=a, stretch=c == "name")
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview, style="R.Vertical.TScrollbar")
        sb.grid(row=0, column=1, sticky="ns")
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.bind("<<TreeviewSelect>>", lambda e: self.show_preview())
        self.tv.bind("<Double-1>", lambda e: self.play())
        self.empty = tk.Label(box, text="아직 녹화한 영상이 없어요\n\n왼쪽에서 [● 녹화 시작]을 누르거나\nCtrl+Shift+R을 눌러 보세요",
                              bg=C["panel"], fg=C["sub"], font=(FONT, 11), justify="center")

        pv = tk.Frame(Rt, bg=C["bg"])
        pv.grid(row=2, column=0, sticky="ew", pady=(P(10), 0))
        self.pv_img = tk.Label(pv, bg=C["panel"], width=P(200), height=P(112))
        self.pv_img.pack(side="left")
        acts = tk.Frame(pv, bg=C["bg"])
        acts.pack(side="left", fill="both", expand=True, padx=(P(12), 0))
        self.pv_info = label(acts, "", fg=C["sub"], bg=C["bg"])
        self.pv_info.pack(anchor="w")
        row1 = tk.Frame(acts, bg=C["bg"])
        row1.pack(anchor="w", pady=(P(6), 0))
        row2 = tk.Frame(acts, bg=C["bg"])
        row2.pack(anchor="w", pady=(P(6), 0))
        self.act_btns = []
        for row, items in ((row1, (("▶ 재생", self.play, True), ("✂ 자르기 · GIF", self.open_trim, False),
                                    ("용량 줄이기", self.compress, False))),
                           (row2, (("파일 위치", self.reveal, False), ("이름 바꾸기", self.rename, False),
                                   ("휴지통으로", self.delete, False)))):
            for t, fn, prim in items:
                b = FlatButton(row, text=t, command=fn, font=(FONT, 9, "bold" if prim else "normal"),
                               bg=C["acc"] if prim else None, hover=C["acc_h"] if prim else None, fg="white" if prim else None,
                               padx=10, pady=4)
                b.pack(side="left", padx=(0, P(6)))
                self.act_btns.append(b)
        self.show_preview()

    # --- 목록 ---
    def out_dir(self):
        d = self.settings["save_dir"]
        os.makedirs(d, exist_ok=True)
        return d

    def refresh_list(self, select=None):
        d = self.out_dir()
        self.dir_lab.config(text=d if len(d) < 46 else "…" + d[-44:])
        self.tv.delete(*self.tv.get_children())
        items = R.list_recordings(d)
        for p in items:
            st = os.stat(p)
            when = time.strftime("%m-%d %H:%M", time.localtime(st.st_mtime))
            self.tv.insert("", "end", iid=p, values=(os.path.basename(p), "…", R.human(st.st_size), when))
        if items:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        sel = select if select in items else (items[0] if items else None)
        if sel:
            self.tv.selection_set(sel)
            self.tv.see(sel)
        threading.Thread(target=self._durations, args=(items,), daemon=True).start()

    def _durations(self, items):
        for p in items:
            dur = R.probe(p)[0]
            self.q.put(("dur", (p, dur)))

    def current(self):
        sel = self.tv.selection()
        return sel[0] if sel and os.path.exists(sel[0]) else None

    def show_preview(self):
        p = self.current()
        for b in self.act_btns:
            b.set_enabled(bool(p))
        if not p:
            self.pv_img.config(image="", text="")
            self.pv_info.config(text="영상을 고르면 여기서 재생·자르기·GIF를 할 수 있어요")
            return
        if p.lower().endswith(".gif"):
            try:
                with Image.open(p) as g:
                    w, h, aud = g.width, g.height, False
                    dur = getattr(g, "n_frames", 1) * (g.info.get("duration", 100) or 100) / 1000
            except Exception:
                dur = w = h = 0
                aud = False
        else:
            dur, w, h, aud = R.probe(p)
        self.pv_info.config(text=f"{os.path.basename(p)}\n{R.mmss(dur)}  ·  {w}×{h}  ·  {R.human(os.path.getsize(p))}"
                            + ("  ·  소리 있음" if aud else ""))
        if p in self.thumbs:
            self.pv_img.config(image=self.thumbs[p])
            return

        def work():
            try:
                if p.lower().endswith(".gif"):
                    im = Image.open(p).convert("RGB")
                else:
                    im = R.frame_at(p, min(1.0, dur / 2), width=400)
            except Exception:
                im = None
            self.q.put(("thumb", (p, im)))
        threading.Thread(target=work, daemon=True).start()

    # --- 녹화 ---
    def begin(self, reuse=False):
        if self.rec or self.busy:
            return
        if not R.ffmpeg_ok():
            messagebox.showerror(APP, "녹화 부품(ffmpeg)을 찾지 못했어요. 프로그램을 다시 설치해 주세요.", parent=self.root)
            return
        self.save_opts()
        mode = self.v_mode.get()
        last = self.settings.get("last_box")
        if reuse and last:
            self._hide_main()
            self.root.after(300, lambda: self.chose(tuple(last)))
            return
        self._hide_main()
        if mode == "full":
            self.root.after(250, lambda: self.chose(R.even_box(monitor_at_cursor(self.root)), full=True))
        else:
            self.root.after(250, lambda: Selector(self, mode, self.chose))

    def _hide_main(self):
        if self.v_hide.get():
            self.root.withdraw()

    def _show_main(self):
        self.root.deiconify()
        ui.bring_to_front(self.root)

    def chose(self, box, full=False):
        if not box:
            self._show_main()
            return
        self.box, self.full = box, full
        self.settings["last_box"] = list(box)
        if self.v_count.get():
            self.border = Border(self.root, box, "#ffd43b")
            Countdown(self.root, box, 3, self._go)
        else:
            self._go(True)

    def _go(self, go):
        if not go:
            if self.border:
                self.border.close()
                self.border = None
            self._show_main()
            return
        name = R.new_name(self.out_dir())
        mic_name = self.v_mic_name.get()
        self.rec = R.Recorder(self.box, name, fps=int(self.v_fps.get()), quality=self.v_quality.get(),
                              cursor=self.v_cursor.get(), system_audio=self.v_sys.get(), mic=self.v_mic.get(),
                              mic_name=None if mic_name == DEFAULT_MIC else mic_name)
        try:
            self.rec.start()
        except Exception as ex:  # noqa: BLE001
            self.rec = None
            if self.border:
                self.border.close()
                self.border = None
            self._show_main()
            messagebox.showerror(APP, str(ex)[:600], parent=self.root)
            return
        if not self.border:
            self.border = Border(self.root, self.box)
        else:
            self.border.color("#ff4d4f")
        if self.full:  # 전체 화면이면 테두리는 화면 밖이라 안 보임 → 숨김
            self.border.close()
            self.border = None
        self.hud = Hud(self, self.box, self.full)
        self.start_btn.config(text="■  멈추고 저장")
        self.start_btn.command = self.stop_record
        self._tick()
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="rec_start")

    def _tick(self):
        if not self.rec or not self.hud:
            return
        self.hud.tick(self.rec.seconds, self.rec.paused, self.rec.levels())
        self.root.after(500, self._tick)

    def toggle_pause(self):
        if not self.rec:
            return
        try:
            if self.rec.paused:
                self.rec.resume()
                if self.border:
                    self.border.color("#ff4d4f")
            else:
                self.rec.pause()
                if self.border:
                    self.border.color("#ffd43b")
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror(APP, str(ex)[:600])
        if self.hud:
            self.hud.tick(self.rec.seconds, self.rec.paused, {})

    def _end_ui(self):
        for w in (self.hud,):
            try:
                w and w.destroy()
            except tk.TclError:
                pass
        if self.border:
            self.border.close()
        self.hud = self.border = None
        self.start_btn.config(text="●  녹화 시작")
        self.start_btn.command = self.begin

    def stop_record(self):
        rec = self.rec
        if not rec or self.busy:
            return
        self.busy = True
        self._end_ui()
        self.rec = None
        self._show_main()
        self.status.config(text="저장하는 중이에요…", fg=C["text"])

        def work():
            try:
                out = rec.stop()
                self.q.put(("saved", (out, rec.seconds, rec.errors)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("save_err", str(ex)))
        threading.Thread(target=work, daemon=True).start()

    def cancel_record(self):
        rec = self.rec
        if not rec:
            return
        self._end_ui()
        self.rec = None
        threading.Thread(target=rec.cancel, daemon=True).start()
        self._show_main()
        self.status.config(text="녹화를 취소했어요", fg=C["sub"])

    # --- 녹화 뒤 ---
    def play(self):
        p = self.current()
        if p:
            ui.open_path(p)

    def reveal(self):
        p = self.current()
        if p:
            ui.reveal(p)

    def rename(self):
        p = self.current()
        if not p:
            return
        win = tk.Toplevel(self.root)
        win.title("이름 바꾸기")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        base, ext = os.path.splitext(os.path.basename(p))
        v = tk.StringVar(value=base)
        e = tk.Entry(win, textvariable=v, width=36, bg=C["surf"], fg=C["text"], insertbackground=C["text"], relief="flat",
                     font=(FONT, 10), highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["acc"])
        e.pack(padx=20, pady=(20, 10))
        e.select_range(0, "end")
        e.focus_set()

        def ok(_=None):
            nm = "".join(ch for ch in v.get().strip() if ch not in '\\/:*?"<>|')
            if nm and nm != base:
                dst = os.path.join(os.path.dirname(p), nm + ext)
                if os.path.exists(dst):
                    messagebox.showwarning(APP, "같은 이름의 파일이 있어요.", parent=win)
                    return
                os.replace(p, dst)
                self.thumbs.pop(p, None)
                self.refresh_list(select=dst)
            win.destroy()
        e.bind("<Return>", ok)
        FlatButton(win, text="바꾸기", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 9, "bold"),
                   padx=18).pack(pady=(0, 18))

    def delete(self):
        p = self.current()
        if p and messagebox.askyesno(APP, f"{os.path.basename(p)}\n\n휴지통으로 보낼까요?", parent=self.root):
            to_trash(p)
            self.thumbs.pop(p, None)
            self.refresh_list()

    def compress(self):
        p = self.current()
        if not p or not p.lower().endswith(".mp4") or self.busy:
            return
        out = os.path.splitext(p)[0] + cc.tr("_작게.mp4")
        self.run_job("용량 줄이는 중…", lambda: R.compress(p, out), "compress")

    def run_job(self, text, fn, event):
        self.busy = True
        self.status.config(text=text, fg=C["text"])

        def work():
            try:
                out = fn()
                self.q.put(("job_done", (out, event)))
            except Exception as ex:  # noqa: BLE001
                self.q.put(("save_err", str(ex)))
        threading.Thread(target=work, daemon=True).start()

    def open_trim(self):
        p = self.current()
        if p and p.lower().endswith(".mp4") and not self.busy:
            TrimDialog(self, p)

    # --- 설정 ---
    def save_opts(self):
        s = self.settings
        s.update(mode=self.v_mode.get(), system_audio=bool(self.v_sys.get()), mic=bool(self.v_mic.get()),
                 mic_name="" if self.v_mic_name.get() == DEFAULT_MIC else self.v_mic_name.get(),
                 quality=self.v_quality.get(), fps=int(self.v_fps.get()), cursor=bool(self.v_cursor.get()),
                 countdown=bool(self.v_count.get()), hide_main=bool(self.v_hide.get()))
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
        tk.Label(f, text="녹화한 영상은 PC 안에만 저장되고, 밖으로 보내지 않아요.", bg=C["bg"], fg=C["sub"],
                 font=(FONT, 9)).pack(anchor="w", pady=(2, 14))
        drow = tk.Frame(f, bg=C["bg"])
        drow.pack(fill="x")
        dv = tk.StringVar(value=self.settings["save_dir"])
        tk.Label(drow, text="저장 폴더", bg=C["bg"], fg=C["text"], font=(FONT, 9, "bold")).pack(side="left")
        tk.Label(drow, textvariable=dv, bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(side="left", padx=10)

        def pick():
            d = filedialog.askdirectory(parent=win, initialdir=dv.get())
            if d:
                dv.set(os.path.normpath(d))
        FlatButton(drow, text="바꾸기", command=pick, font=(FONT, 9)).pack(side="right")
        tel = tk.BooleanVar(value=self.settings.get("telemetry", True))
        check(f, "녹화를 시작하면 이 창 숨기기", self.v_hide, bg=C["bg"]).pack(anchor="w", pady=(12, 0))
        check(f, "익명 사용 통계 보내기 (버전·실행 횟수만, 영상 정보는 보내지 않아요)", tel, bg=C["bg"]).pack(anchor="w")
        cc.i18n.lang_row(f, bg=C["bg"], fg=C["text"], sub=C["sub"], font=(FONT, 10)).pack(anchor="w", pady=(8, 0))
        enc = R.encoder()[0] if R.ffmpeg_ok() else "없음"
        hk = "  ·  ".join(f"{t} {'시작·멈춤' if k == 'toggle' else '일시정지'}" for k, t in HOTKEYS.items())
        for t in (f"단축키: {hk}" + (f"  (다른 프로그램이 쓰는 중: {', '.join(self.hotkeys.failed)})" if self.hotkeys.failed else ""),
                  f"영상 인코더: {enc}  ·  녹화 부품: FFmpeg (LGPL)",
                  "녹화 막대·테두리는 영상에 찍히지 않아요 (Windows 10 2004 이후).",
                  "제거: Windows 설정 → 앱 → 설치된 앱 → CaretRecord → 제거"):
            tk.Label(f, text=t, bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(anchor="w", pady=(4, 0))
        row = tk.Frame(f, bg=C["bg"])
        row.pack(fill="x", pady=(16, 0))
        lk = tk.Label(row, text="caretsoft.co.kr  ·  cs@caretbio.com", bg=C["bg"], fg=C["acc"], font=(FONT, 9), cursor="hand2")
        lk.pack(side="left")
        lk.bind("<Button-1>", lambda e: webbrowser.open(ui.HOME_URL))

        def ok():
            self.settings["telemetry"] = bool(tel.get())
            self.settings["save_dir"] = dv.get()
            self.save_opts()
            self.refresh_list()
            win.destroy()
        FlatButton(row, text="확인", command=ok, bg=C["acc"], hover=C["acc_h"], fg="white", font=(FONT, 10, "bold"),
                   padx=22).pack(side="right")

    # --- 메시지 루프 ---
    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "hotkey":
                    if val == "toggle":
                        self.stop_record() if self.rec else self.begin()
                    elif val == "pause":
                        self.toggle_pause()
                elif kind == "probe":
                    ok_sys, mics, enc = val
                    self.mics = mics
                    self.mic_box.config(values=[DEFAULT_MIC] + mics)
                    notes = []
                    if not enc:
                        notes.append("녹화 부품을 찾지 못했어요")
                    if not ok_sys:
                        notes.append("PC 소리 장치를 찾지 못했어요")
                    if not mics:
                        notes.append("마이크가 연결되어 있지 않아요")
                    self.audio_note.config(text="  ·  ".join(notes))
                elif kind == "dur":
                    p, d = val
                    if self.tv.exists(p):
                        vals = list(self.tv.item(p, "values"))
                        vals[1] = R.mmss(d)
                        self.tv.item(p, values=vals)
                elif kind == "thumb":
                    p, im = val
                    if im is not None:
                        im.thumbnail((self.P(200), self.P(112)))
                        bg = Image.new("RGB", (self.P(200), self.P(112)), (17, 17, 17))
                        bg.paste(im, ((bg.width - im.width) // 2, (bg.height - im.height) // 2))
                        self.thumbs[p] = ImageTk.PhotoImage(bg)
                        if self.current() == p:
                            self.pv_img.config(image=self.thumbs[p])
                elif kind == "saved":
                    out, secs, errs = val
                    self.busy = False
                    self.refresh_list(select=out)
                    msg = f"저장했어요 ✓  {os.path.basename(out)}  ·  {R.mmss(secs)}"
                    if errs and any(e.startswith(("system", "mic")) for e in errs):
                        msg += cc.tr("\n소리 일부를 녹음하지 못했어요 (") + errs[-1][:80] + ")"
                    self.status.config(text=msg, fg=C["acc_h"])
                    cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="rec_save")
                elif kind == "job_done":
                    out, event = val
                    self.busy = False
                    self.refresh_list(select=out)
                    self.status.config(text=f"다 됐어요 ✓  {os.path.basename(out)}  ·  {R.human(os.path.getsize(out))}",
                                       fg=C["acc_h"])
                    cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="rec_" + event)
                elif kind == "save_err":
                    self.busy = False
                    self.status.config(text=cc.tr("문제가 생겼어요: ") + val[:160], fg=C["danger"])
                elif kind == "remote":
                    self.render_topbar()
                    self.banner.show(keep=True)
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def close(self):
        if self.rec:
            if not messagebox.askyesno(APP, "녹화 중이에요. 저장하지 않고 닫을까요?"):
                return
            self.rec.cancel()
        if self.busy and not messagebox.askyesno(APP, "저장하는 중이에요. 그래도 닫을까요?"):
            return
        self.save_opts()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# 자르기 · GIF
# ---------------------------------------------------------------------------
class TrimDialog:
    def __init__(self, app, path):
        self.app, self.path = app, path
        self.dur, self.w, self.h, _ = R.probe(path)
        P = app.P
        self.win = win = tk.Toplevel(app.root)
        win.title(f"자르기 · GIF  —  {os.path.basename(path)}")
        win.configure(bg=C["bg"])
        win.transient(app.root)
        win.resizable(False, False)
        self.pw, self.ph = P(560), P(315)
        self.img = tk.Label(win, bg="#111111", width=self.pw, height=self.ph)
        self.img.pack(padx=P(18), pady=(P(16), P(8)))
        self.v_s = tk.DoubleVar(value=0)
        self.v_e = tk.DoubleVar(value=self.dur)
        for txt, var in (("시작", self.v_s), ("끝", self.v_e)):
            row = tk.Frame(win, bg=C["bg"])
            row.pack(fill="x", padx=P(18), pady=P(2))
            tk.Label(row, text=txt, bg=C["bg"], fg=C["text"], font=(FONT, 9, "bold"), width=4, anchor="w").pack(side="left")
            sc = ttk.Scale(row, from_=0, to=max(0.1, self.dur), variable=var, style="R.Horizontal.TScale",
                           command=lambda v, which=txt: self.moved(which))
            sc.pack(side="left", fill="x", expand=True, padx=P(6))
            lab = tk.Label(row, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9), width=8)
            lab.pack(side="left")
            setattr(self, "lab_" + ("s" if txt == "시작" else "e"), lab)
        self.info = tk.Label(win, text="", bg=C["bg"], fg=C["sub"], font=(FONT, 9))
        self.info.pack(anchor="w", padx=P(18), pady=(P(4), 0))
        g = tk.Frame(win, bg=C["bg"])
        g.pack(fill="x", padx=P(18), pady=(P(10), 0))
        tk.Label(g, text="GIF 가로", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(side="left")
        self.v_gw = tk.StringVar(value="720")
        Seg(g, [("480", "480"), ("720", "720"), ("960", "960")], self.v_gw, bg=C["bg"]).pack(side="left", padx=P(6))
        tk.Label(g, text="부드럽게", bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(side="left", padx=(P(10), 0))
        self.v_gf = tk.StringVar(value="12")
        Seg(g, [("8", "8"), ("12", "12"), ("15", "15")], self.v_gf, bg=C["bg"]).pack(side="left", padx=P(6))
        btns = tk.Frame(win, bg=C["bg"])
        btns.pack(fill="x", padx=P(18), pady=(P(14), P(16)))
        FlatButton(btns, text="MP4로 저장", command=self.save_mp4, bg=C["acc"], hover=C["acc_h"], fg="white",
                   font=(FONT, 10, "bold"), padx=18).pack(side="right")
        FlatButton(btns, text="GIF로 저장", command=self.save_gif, font=(FONT, 10, "bold"), padx=18).pack(side="right", padx=P(8))
        tk.Label(btns, text="원본은 그대로 두고 새 파일로 저장해요", bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(side="left")
        self._job = None
        self._photo = None
        self.lastq = None
        self.moved("시작")
        self.poll()

    def moved(self, which):
        s, e = self.v_s.get(), self.v_e.get()
        if e - s < 0.5:
            if which == "시작":
                self.v_s.set(max(0, e - 0.5))
            else:
                self.v_e.set(min(self.dur, s + 0.5))
        s, e = self.v_s.get(), self.v_e.get()
        self.lab_s.config(text=R.mmss(s) + f".{int(s * 10) % 10}")
        self.lab_e.config(text=R.mmss(e) + f".{int(e * 10) % 10}")
        self.info.config(text=f"남는 길이 {R.mmss(e - s)}  ·  원본 {R.mmss(self.dur)}  ·  {self.w}×{self.h}")
        self.want = s if which == "시작" else max(0, e - 0.1)

    def poll(self):
        try:
            if not self.win.winfo_exists():
                return
        except tk.TclError:
            return
        if self.want != self.lastq and not self._job:
            t = self.want
            self.lastq = t

            def work():
                im = R.frame_at(self.path, t, width=self.pw)
                self._result = im
                self._job = None
            self._job = threading.Thread(target=work, daemon=True)
            self._job.start()
        r = getattr(self, "_result", None)
        if r is not None:
            self._result = None
            r.thumbnail((self.pw, self.ph))
            self._photo = ImageTk.PhotoImage(r)
            self.img.config(image=self._photo, width=self.pw, height=self.ph)
        self.win.after(120, self.poll)

    def save_mp4(self):
        s, e = self.v_s.get(), self.v_e.get()
        out = os.path.splitext(self.path)[0] + cc.tr("_자름.mp4")
        self.win.destroy()
        self.app.run_job("자르는 중…", lambda: R.trim(self.path, s, e, out), "trim")

    def save_gif(self):
        s, e = self.v_s.get(), self.v_e.get()
        if e - s > 60 and not messagebox.askyesno(APP, "1분이 넘는 GIF는 파일이 아주 커져요. 그래도 만들까요?", parent=self.win):
            return
        out = os.path.splitext(self.path)[0] + ".gif"
        w, fps = int(self.v_gw.get()), int(self.v_gf.get())
        self.win.destroy()
        self.app.run_job("GIF 만드는 중…", lambda: R.to_gif(self.path, out, fps=fps, width=w, start=s, end=e), "gif")


# ---------------------------------------------------------------------------
def selftest():
    import tempfile
    out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
    extra = ""
    try:
        assert R.ffmpeg_ok(), "ffmpeg 없음: " + R.ffmpeg_path()
        enc = R.encoder()[0]
        d = tempfile.mkdtemp(prefix="cr_selftest_")
        src = os.path.join(d, "src.mp4")
        r = R.run(["-f", "lavfi", "-i", "testsrc=size=640x360:rate=30", "-f", "lavfi", "-i", "sine=frequency=440",
                   "-t", "3"] + R.quality_opts(R.encoder()[1], "normal") + ["-c:a", "aac", "-shortest", src])
        assert r.returncode == 0, r.stderr[-300:]
        dur, w, h, aud = R.probe(src)
        assert w == 640 and aud and dur > 2.5, (dur, w, h, aud)
        R.trim(src, 0.5, 2.0, os.path.join(d, "t.mp4"))
        assert 1.2 < R.probe(os.path.join(d, "t.mp4"))[0] < 1.9
        R.to_gif(src, os.path.join(d, "g.gif"), width=320, end=1.5)
        assert os.path.getsize(os.path.join(d, "g.gif")) > 1000
        assert R.frame_at(src, 1.0).size[0] == 480
        import importlib.util  # 소리 부품(soundcard · WASAPI)이 함께 들어갔는지 (소리 장치 없는 서버라 불러오지는 않음)
        spec = importlib.util.find_spec("soundcard")
        assert spec and os.path.exists(os.path.join(os.path.dirname(spec.origin), "mediafoundation.py.h")), "soundcard 부품 없음"
        import numpy  # noqa: F401
        # 실제 화면 녹화 (빌드 서버에 화면이 없으면 건너뜀)
        try:
            rec = R.Recorder((0, 0, 320, 240), os.path.join(d, "rec.mp4"), fps=15, system_audio=False)
            rec.start()
            time.sleep(1.5)
            p = rec.stop()
            extra = f" · 화면녹화 {R.probe(p)[0]:.1f}s"
        except Exception as ex:  # noqa: BLE001
            extra = " · 화면녹화 건너뜀(" + str(ex).splitlines()[0][:40] + ")"
        assert ui.app_mark(ICON, 32).size == (32, 32)
        root = tk.Tk()
        root.withdraw()
        root.update()
        root.destroy()
        msg = f"OK ({enc}{extra})"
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
        ui.watch_inbox(app.root, APP, lambda paths: ui.bring_to_front(app.root))
    app.run()


if __name__ == "__main__":
    main()
