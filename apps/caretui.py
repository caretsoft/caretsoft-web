# -*- coding: utf-8 -*-
"""
caretsoft 공용 화면 부품 (CaretImage · CaretPDF 공용)
  - 디자인 토큰, 평면 버튼, 툴팁, 배율
  - 하우스 배너 상자 (원격 설정 · 20초 회전)
  - 파일 끌어다 놓기 (Win32 WM_DROPFILES, 추가 설치 없이)
  - 한 번만 실행 + 이미 실행 중이면 파일 넘겨주기
  - 설치 · 업데이트 · 제거 (exe 하나 배포)
"""
import ctypes
import glob
import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import uuid
import webbrowser
from tkinter import messagebox

from PIL import Image, ImageDraw, ImageTk

import caretcore as cc

BRAND = "caretsoft"
HOME_URL = "https://caretsoft.co.kr"
IS_WIN = sys.platform == "win32"
NO_WINDOW = 0x08000000

C = {
    "bg": "#131418", "panel": "#1b1d23", "surf": "#24272f", "surf2": "#2e323c",
    "line": "#343844", "text": "#eceef2", "sub": "#9aa0ac", "mute": "#6b7180",
    "acc": "#12b886", "acc_h": "#16cf97", "acc_d": "#0c8f68", "danger": "#ff6b6b",
    "warn": "#ffd43b", "canvas": "#0e0f12",
}
FONT = "Malgun Gothic" if IS_WIN else "NanumGothic"

BUILTIN_BANNERS = [
    {"id": "caretstore", "title": "국내 1위 친환경 패키지 솔루션, 칼렛스토어",
     "sub": "박스·봉투·테이프·완충재부터 소량 맞춤 제작까지", "image": "banners/caretstore.png",
     "url": "https://www.caretstore.co.kr/", "weight": 2},
    {"id": "repulp", "title": "국내 1위 100% 재활용 가능한 리펄프테이프",
     "sub": "떼지 않고 박스째 종이 재활용 · 환경표지 인증", "image": "banners/repulp.png",
     "url": "https://www.caretstore.co.kr/search/?garo=&sero=&high=&erange=&search=%EB%A6%AC%ED%8E%84%ED%94%84%ED%85%8C%EC%9D%B4%ED%94%84", "weight": 1},
    {"id": "stepfornetzero", "title": "탄소중립을 위한 발자국, 스텝포넷제로",
     "sub": "오늘의 포장 하나로 친환경 한걸음", "image": "banners/stepfornetzero.png",
     "url": "https://www.caretstore.co.kr/search/?garo=&sero=&high=&erange=&search=%EC%8A%A4%ED%85%9D%ED%8F%AC%EB%84%B7%EC%A0%9C%EB%A1%9C", "weight": 1},

    {"id": "calm", "slot": "third", "title": "혼자 멍 때리는 시간, 칼렛멍",
     "sub": "불멍·싱잉볼·목탁·파도·우주 · 무료 웹", "image": "banners/calm.png",
     "url": "https://caretsoft.co.kr/calm?from=app", "weight": 1},
    {"id": "phone", "slot": "third", "title": "내 휴대폰 3분 점검, 칼렛소프트",
     "sub": "보안·개인정보·용량 정리 · 무료", "image": "banners/phone.png",
     "url": "https://caretsoft.co.kr/phone?from=app", "weight": 1},

    {"id": "mymyme", "slot": "side", "title": "나를 알아가는 지도, 마이마이미",
     "sub": "사주 × 성향 무료 테스트 · 손금 · 관상 · 신년운세", "image": "banners/mymyme.png",
     "url": "https://mymyme.app/", "weight": 1},
]

if IS_WIN:
    import ctypes.wintypes as wt
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32")
    LONG_PTR = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LONG_PTR, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
    user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
    user32.GetAncestor.restype = wt.HWND
    user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, LONG_PTR]
    user32.SetWindowLongPtrW.restype = LONG_PTR
    user32.CallWindowProcW.argtypes = [LONG_PTR, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.CallWindowProcW.restype = LONG_PTR
    user32.ChangeWindowMessageFilterEx.argtypes = [wt.HWND, wt.UINT, wt.DWORD, ctypes.c_void_p]
    shell32.DragAcceptFiles.argtypes = [wt.HWND, wt.BOOL]
    shell32.DragQueryFileW.argtypes = [wt.HANDLE, wt.UINT, wt.LPWSTR, wt.UINT]
    shell32.DragQueryFileW.restype = wt.UINT
    shell32.DragFinish.argtypes = [wt.HANDLE]
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    kernel32.CreateMutexW.restype = wt.HANDLE


# ---------------------------------------------------------------------------
# 기본 부품
# ---------------------------------------------------------------------------
def ui_scale(widget):
    try:
        return max(1.0, min(2.5, widget.winfo_fpixels("1i") / 96.0))
    except Exception:
        return 1.0


def open_path(p):
    if IS_WIN:
        os.startfile(p)
    else:
        subprocess.Popen(["xdg-open", p])


def reveal(path):
    """탐색기에서 파일 선택해 보여주기"""
    if IS_WIN:
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else:
        open_path(os.path.dirname(path))


class FlatButton(tk.Label):
    def __init__(self, master, text="", icon=None, command=None, bg=None, hover=None, fg=None,
                 font=None, padx=12, pady=7, compound=None, **kw):
        self._bg, self._hover = bg or C["surf"], hover or C["surf2"]
        self._fg = fg or C["text"]
        self.command, self.enabled = command, True
        super().__init__(master, text=text, image=icon, compound=compound or ("left" if text and icon else "center"),
                         bg=self._bg, fg=self._fg, font=font or (FONT, 10), padx=padx, pady=pady,
                         cursor="hand2", bd=0, **kw)
        self.bind("<Enter>", lambda e: self.enabled and self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: self.enabled and self.command and self.command())

    def set_enabled(self, on):
        self.enabled = on
        self.config(fg=self._fg if on else C["mute"], cursor="hand2" if on else "arrow")

    def restyle(self, bg=None, hover=None, fg=None):
        self._bg, self._hover, self._fg = bg or self._bg, hover or self._hover, fg or self._fg
        self.config(bg=self._bg, fg=self._fg)


def tooltip(widget, text):
    tip = {"w": None}

    def show(_e):
        if tip["w"] or not text:
            return
        t = tk.Toplevel(widget)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=text, bg="#000000", fg="#ffffff", font=(FONT, 9), padx=8, pady=4, justify="left").pack()
        t.geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 6}")
        tip["w"] = t

    def hide(_e):
        if tip["w"]:
            tip["w"].destroy()
            tip["w"] = None

    widget.bind("<Enter>", show, add="+")
    widget.bind("<Leave>", hide, add="+")
    widget.bind("<Button-1>", hide, add="+")


_MARKS = {}


def app_mark(png, size, fallback_color=None):
    """앱 아이콘 png(banners/…)를 size로. 없으면 기본 마크."""
    try:
        if png not in _MARKS:
            _MARKS[png] = Image.open(cc.resource(png)).convert("RGBA")
        return _MARKS[png].resize((size, size), Image.LANCZOS)
    except Exception:
        s = size * 4
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.26), fill=fallback_color or C["acc"])
        w = int(s * 0.12)
        d.line([(s * 0.27, s * 0.64), (s * 0.5, s * 0.34), (s * 0.73, s * 0.64)], fill="white", width=w, joint="curve")
        return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------------------
# 하우스 배너
# ---------------------------------------------------------------------------
class BannerBox(tk.Frame):
    """칼렛 하우스 배너. 원격 설정(apps.json)의 배너를 쓰고, 없으면 기본 배너. 20초마다 바뀜."""

    def __init__(self, master, remote, height=None, slot="main", min_parent=0, ref=None, row=None, idx=0, **kw):
        super().__init__(master, bg=kw.pop("bg", C["bg"]), **kw)
        self.row, self.idx = row, idx  # BannerRow 안이면 줄이 너비·보일 칸 수를 정한다
        self.ref = ref or master  # 너비를 잴 기준 (가운데 정렬용 안쪽 틀에 넣을 때는 바깥 틀)
        self.remote, self.cur, self._job, self._img, self.height = remote, None, None, None, height
        self.slot, self.min_parent = slot, min_parent  # min_parent: 창이 이보다 좁으면 이 자리는 숨김
        self.ref.bind("<Configure>", self._on_size, add="+")
        self._last_w = 0
        self.after(50, self.show)

    def _on_size(self, e):
        if abs(e.width - self._last_w) > 40:
            self._last_w = e.width
            self.after_idle(lambda: self.show(keep=True))

    def show(self, rotate=False, keep=False):
        if not self.winfo_exists():
            return
        for w in self.winfo_children():
            w.destroy()
        if self.min_parent and (self.ref.winfo_width() or 0) < self.min_parent:
            self._schedule()
            return
        fixed_w = None
        if self.row:
            n, fixed_w = self.row.geom()
            if self.idx >= n:
                self.grid_remove()
                self._schedule()
                return
            self.grid()
        if not keep or not self.cur:
            self.cur = self.remote.pick_banner(exclude=(self.cur or {}).get("id") if rotate else None, slot=self.slot)
        b = self.cur
        if not b:
            return
        url = self.remote.banner_url(b)
        go = lambda e: webbrowser.open(url)
        path = self.remote.banner_image(b)
        w = fixed_w or max(240, self.ref.winfo_width() or 600)
        if path:
            try:
                im = Image.open(path).convert("RGB")
                h = max(1, round(im.height * w / im.width))
                if self.height and h > self.height:
                    h = self.height
                    w = max(1, round(im.width * h / im.height))
                self._img = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
                lb = tk.Label(self, image=self._img, bg=self["bg"], bd=0, cursor="hand2")
                lb.pack()
                lb.bind("<Button-1>", go)
                tooltip(lb, b.get("title", ""))
                self._schedule()
                return
            except Exception:
                pass
        ad = tk.Frame(self, bg=C["panel"], cursor="hand2", width=fixed_w or 0, height=self.height or 0)
        ad.pack(fill="x")
        if fixed_w:
            ad.pack_propagate(False)
        t = tk.Label(ad, text="광고", bg=C["surf2"], fg=C["sub"], font=(FONT, 7), padx=4)
        t.pack(side="left", padx=(10, 6), pady=10)
        a = tk.Label(ad, text=b.get("title", ""), bg=C["panel"], fg=C["text"], font=(FONT, 9, "bold"))
        a.pack(side="left")
        s = tk.Label(ad, text="  " + b.get("sub", ""), bg=C["panel"], fg=C["sub"], font=(FONT, 8))
        s.pack(side="left")
        for x in (ad, t, a, s):
            x.bind("<Button-1>", go)
        self._schedule()

    def _schedule(self):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(20000, lambda: self.show(rotate=True))


BANNER_SLOTS = ("main", "side", "third")  # 기본(칼렛스토어) · 옆(마이마이미) · 세 번째(칼렛소프트 서비스 등)


class BannerRow(tk.Frame):
    """하단 배너 3칸을 가운데에 나란히. 창이 좁으면 2칸·1칸으로 줄인다. 각 칸은 5:1 비율, 높이는 height 이하."""

    def __init__(self, master, remote, height=56, gap=10, slots=BANNER_SLOTS, **kw):
        super().__init__(master, bg=kw.pop("bg", master["bg"]), **kw)
        self.ref, self.height, self.gap = master, height, gap
        self.boxes = []
        if cc.LANG != "ko":  # 해외 언어: 한국 광고 대신 칼렛소프트 해당 언어 홈 한 줄
            url = f"{HOME_URL}/{cc.LANG}/?from=app"
            txt = {"en": "caretsoft · More free Windows tools for everyday PC work  →",
                   "ja": "caretsoft · 毎日のPC作業に使える無料Windowsソフト  →"}[cc.LANG]
            lb = tk.Label(self, text=txt, bg=self["bg"], fg=C["sub"], cursor="hand2",
                          font=(FONT, 10))
            lb.grid(row=0, column=0, pady=(4, 2))
            lb.bind("<Button-1>", lambda e: webbrowser.open(url))
            lb.bind("<Enter>", lambda e: lb.config(fg=C["acc"]))
            lb.bind("<Leave>", lambda e: lb.config(fg=C["sub"]))
            return
        for i, s in enumerate(slots):
            bx = BannerBox(self, remote, height=height, slot=s, ref=master, row=self, idx=i, bg=self["bg"])
            bx.grid(row=0, column=i, padx=(gap if i else 0, 0))
            self.boxes.append(bx)

    def geom(self):
        """(보일 칸 수, 칸 너비)"""
        W = max(240, (self.ref.winfo_width() or 0) - 2 * self.gap)
        cell = round(self.height * 5)  # 배너 원본 720×144 = 5:1
        n = len(self.boxes)
        if not n:
            return 0, 160
        while n > 1 and (W - (n - 1) * self.gap) / n < cell * 0.62:
            n -= 1
        w = min(cell, int((W - (n - 1) * self.gap) / n))
        return n, max(160, w)

    def show(self, keep=True, rotate=False):
        for b in self.boxes:
            b.show(keep=keep, rotate=rotate)


# ---------------------------------------------------------------------------
# 파일 끌어다 놓기
# ---------------------------------------------------------------------------
_DROP_KEEP = []


def enable_file_drop(toplevel, callback):
    """창 전체에 파일을 끌어다 놓으면 callback(paths)을 Tk 메인 스레드에서 부른다."""
    if not IS_WIN:
        return False
    try:
        toplevel.update_idletasks()
        hwnd = user32.GetAncestor(toplevel.winfo_id(), 2) or int(toplevel.wm_frame(), 16)  # GA_ROOT
        pending = []

        def proc(h, msg, wp, lp):
            if msg == 0x0233:  # WM_DROPFILES
                n = shell32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
                files = []
                for i in range(n):
                    ln = shell32.DragQueryFileW(wp, i, None, 0)
                    buf = ctypes.create_unicode_buffer(ln + 1)
                    shell32.DragQueryFileW(wp, i, buf, ln + 1)
                    files.append(buf.value)
                shell32.DragFinish(wp)
                pending.append(files)
                return 0
            return user32.CallWindowProcW(old, h, msg, wp, lp)

        cb = WNDPROC(proc)
        old = user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(cb, ctypes.c_void_p).value)  # GWLP_WNDPROC
        shell32.DragAcceptFiles(hwnd, True)
        for m in (0x0233, 0x004A, 0x0049):  # 관리자 권한 창에서도 받도록
            try:
                user32.ChangeWindowMessageFilterEx(hwnd, m, 1, None)
            except Exception:
                pass
        _DROP_KEEP.append(cb)

        def poll():
            while pending:
                try:
                    callback(pending.pop(0))
                except Exception:
                    pass
            toplevel.after(120, poll)
        toplevel.after(120, poll)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 한 번만 실행 · 파일 넘기기 (보내기 메뉴로 여러 번 실행돼도 한 창에 모음)
# ---------------------------------------------------------------------------
def inbox_dir(app):
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".cache")
    p = os.path.join(base, BRAND, app, "inbox")
    os.makedirs(p, exist_ok=True)
    return p


def single_instance(app):
    if not IS_WIN:
        return True
    kernel32.CreateMutexW(None, False, f"caretsoft.{app}.v1")
    return ctypes.get_last_error() != 183


def send_to_running(app, paths):
    p = os.path.join(inbox_dir(app), f"{time.time():.6f}-{uuid.uuid4().hex[:6]}.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"paths": paths, "show": True}, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def watch_inbox(root, app, callback):
    d = inbox_dir(app)
    for f in glob.glob(os.path.join(d, "*.json")):  # 지난 실행의 찌꺼기
        try:
            if time.time() - os.path.getmtime(f) > 30:
                os.remove(f)
        except OSError:
            pass

    def poll():
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            try:
                with open(f, encoding="utf-8") as fh:
                    data = json.load(fh)
                os.remove(f)
                callback(data.get("paths") or [])
            except Exception:
                try:
                    os.remove(f)
                except OSError:
                    pass
        root.after(400, poll)
    root.after(400, poll)


def bring_to_front(root):
    try:
        root.deiconify()
        root.lift()
        root.attributes("-topmost", True)
        root.after(200, lambda: root.attributes("-topmost", False))
        root.focus_force()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 설치 · 제거
# ---------------------------------------------------------------------------
class AppSpec:
    def __init__(self, app, version, desc, icon_png, tips=(), sendto=False, privacy="파일은 PC 밖으로 전송되지 않아요."):
        self.app, self.version, self.desc, self.icon_png = app, version, desc, icon_png
        self.tips, self.sendto, self.privacy = list(tips), sendto, privacy

    @property
    def uninstall_key(self):
        return rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\caretsoft.{self.app}"

    def install_dir(self):
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, BRAND, self.app)

    def exe(self):
        return os.path.join(self.install_dir(), f"{self.app}.exe")


def needs_install(spec):
    if not (IS_WIN and getattr(sys, "frozen", False)) or "--portable" in sys.argv:
        return False
    if os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(os.path.abspath(spec.exe())):
        return False
    # 다운로드 폴더의 같은 버전 설치 파일을 다시 눌렀을 때: 설치 창 없이 설치된 프로그램을 연다
    if installed_version(spec) == spec.version and os.path.exists(spec.exe()):
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        subprocess.Popen([spec.exe()] + [os.path.abspath(a) for a in args], cwd=spec.install_dir(), close_fds=True)
        return "launched"
    return True


def installed_version(spec):
    if not IS_WIN:
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, spec.uninstall_key) as k:
            return winreg.QueryValueEx(k, "DisplayVersion")[0]
    except OSError:
        return None


def _ps(script):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                   creationflags=NO_WINDOW, check=False, timeout=60)


def _q(s):
    return "'" + s.replace("'", "''") + "'"


SHORTCUT_DIRS = {"desktop": "[Environment]::GetFolderPath('Desktop')",
                 "startmenu": "[Environment]::GetFolderPath('Programs')",
                 "sendto": "[Environment]::GetFolderPath('SendTo')"}


def make_shortcuts(spec, which):
    exe, wd = spec.exe(), spec.install_dir()
    lines = ["$w = New-Object -ComObject WScript.Shell"]
    for key in which:
        lines.append(f"$s = $w.CreateShortcut((Join-Path {SHORTCUT_DIRS[key]} '{spec.app}.lnk'))")
        lines.append(f"$s.TargetPath = {_q(exe)}; $s.WorkingDirectory = {_q(wd)}")
        lines.append(f"$s.IconLocation = {_q(exe + ',0')}; $s.Description = {_q(spec.desc + ' — ' + BRAND)}")
        lines.append("$s.Save()")
    if which:
        _ps("; ".join(lines))


def remove_shortcuts(spec):
    _ps("foreach ($d in @(%s)) { Remove-Item -LiteralPath (Join-Path $d '%s.lnk') -ErrorAction SilentlyContinue }"
        % (", ".join(SHORTCUT_DIRS.values()), spec.app))


def register_uninstall(spec):
    import winreg
    exe = spec.exe()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, spec.uninstall_key) as k:
        for n, v in {"DisplayName": spec.app, "DisplayVersion": spec.version, "Publisher": BRAND, "DisplayIcon": exe,
                     "InstallLocation": spec.install_dir(), "UninstallString": f'"{exe}" --uninstall',
                     "URLInfoAbout": HOME_URL}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        try:
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, os.path.getsize(exe) // 1024)
        except OSError:
            pass


def do_install(spec, opts, step):
    import shutil
    step("실행 중인 이전 버전 정리")
    _ps("Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq %s } | Stop-Process -Force" % _q(spec.exe()))
    time.sleep(0.5)
    step("프로그램 복사")
    os.makedirs(spec.install_dir(), exist_ok=True)
    for _ in range(10):
        try:
            shutil.copy2(sys.executable, spec.exe())
            break
        except PermissionError:
            time.sleep(0.5)
    else:
        raise OSError("이전 버전이 아직 실행 중이라 덮어쓸 수 없어요. 프로그램을 닫은 뒤 다시 실행해 주세요.")
    step("바로가기 만들기")
    remove_shortcuts(spec)
    make_shortcuts(spec, [k for k in ("desktop", "startmenu", "sendto") if opts.get(k)])
    step("앱 목록에 등록")
    register_uninstall(spec)


class InstallerWindow:
    def __init__(self, spec, simulate=False):
        self.spec, self.simulate = spec, simulate
        self.root = r = tk.Tk()
        old = installed_version(spec)
        self.update_mode = bool(old)
        r.title(f"{spec.app} {'업데이트' if old else '설치'}")
        r.configure(bg=C["bg"])
        r.resizable(False, False)
        try:
            r.iconphoto(True, ImageTk.PhotoImage(app_mark(spec.icon_png, 64)))
        except Exception:
            pass
        wrap = tk.Frame(r, bg=C["bg"])
        wrap.pack(padx=32, pady=28)
        head = tk.Frame(wrap, bg=C["bg"])
        head.pack(fill="x")
        self._mark = ImageTk.PhotoImage(app_mark(spec.icon_png, 48))
        tk.Label(head, image=self._mark, bg=C["bg"]).pack(side="left")
        ht = tk.Frame(head, bg=C["bg"])
        ht.pack(side="left", padx=14)
        tk.Label(ht, text=cc.tr(f"{spec.app} {spec.version}로 업데이트" if old else f"{spec.app} {spec.version} 설치", sub=False), bg=C["bg"], fg=C["text"],
                 font=(FONT, 15, "bold")).pack(anchor="w")
        sub = f"현재 버전 {old} · 설정은 그대로 유지돼요" if old else f"{spec.desc} · 개인 · 기업 모두 무료"
        tk.Label(ht, text=sub, bg=C["bg"], fg=C["sub"], font=(FONT, 9)).pack(anchor="w", pady=(2, 0))
        self.opts_frame = tk.Frame(wrap, bg=C["panel"])
        self.opts_frame.pack(fill="x", pady=(22, 0))
        inner = tk.Frame(self.opts_frame, bg=C["panel"])
        inner.pack(fill="x", padx=18, pady=14)
        self.vars = {}
        items = [("desktop", "바탕화면에 바로가기 만들기", True), ("startmenu", "시작 메뉴에 등록 (검색으로 바로 실행)", True)]
        if spec.sendto:
            items.append(("sendto", f"파일 오른쪽 클릭 → [보내기]에 {spec.app} 넣기", True))
        items.append(("launch", "설치가 끝나면 바로 실행", True))
        for key, label, default in items:
            v = tk.BooleanVar(value=default)
            self.vars[key] = v
            tk.Checkbutton(inner, text=label, variable=v, bg=C["panel"], fg=C["text"], selectcolor=C["surf"],
                           activebackground=C["panel"], activeforeground=C["text"], font=(FONT, 10),
                           bd=0, highlightthickness=0, anchor="w").pack(fill="x", pady=3)
        tk.Label(wrap, text=f"설치 위치  {spec.install_dir()}\n관리자 권한이 필요 없고, {spec.privacy}",
                 bg=C["bg"], fg=C["mute"], font=(FONT, 8), justify="left", anchor="w", wraplength=440).pack(fill="x", pady=(12, 0))
        self.status = tk.Label(wrap, text="", bg=C["bg"], fg=C["acc"], font=(FONT, 9), anchor="w")
        self.status.pack(fill="x", pady=(14, 0))
        bar_bg = tk.Frame(wrap, bg=C["surf"], height=4)
        bar_bg.pack(fill="x", pady=(6, 0))
        self.bar = tk.Frame(bar_bg, bg=C["acc"], height=4)
        self.bar.place(x=0, y=0, relheight=1, relwidth=0.0)
        btns = tk.Frame(wrap, bg=C["bg"])
        btns.pack(fill="x", pady=(18, 0))
        self.go = FlatButton(btns, text="업데이트" if old else "설치", bg=C["acc"], hover=C["acc_h"], fg="white",
                             command=self.run_install, font=(FONT, 11, "bold"), padx=30, pady=9)
        self.go.pack(side="right")
        self.cancel = FlatButton(btns, text="취소", command=r.destroy, padx=20, pady=9)
        self.cancel.pack(side="right", padx=8)
        tk.Label(btns, text=f"© {BRAND}", bg=C["bg"], fg=C["mute"], font=(FONT, 8)).pack(side="left")
        r.update_idletasks()
        w, h = r.winfo_reqwidth(), r.winfo_reqheight()
        r.geometry(f"+{(r.winfo_screenwidth() - w) // 2}+{(r.winfo_screenheight() - h) // 3}")
        r.bind("<Return>", lambda e: self.run_install())
        r.bind("<Escape>", lambda e: r.destroy())

    def step(self, text, frac=None):
        self.status.config(text=text + "…")
        if frac is not None:
            self.bar.place_configure(relwidth=frac)
        self.root.update()

    def run_install(self):
        if getattr(self, "_running", False):
            return
        self._running = True
        self.go.command = self.cancel.command = None
        opts = {k: v.get() for k, v in self.vars.items()}
        steps = iter([0.15, 0.45, 0.7, 0.9])
        try:
            if self.simulate:
                for t in ("실행 중인 이전 버전 정리", "프로그램 복사", "바로가기 만들기", "앱 목록에 등록"):
                    self.step(t, next(steps))
            else:
                do_install(self.spec, opts, lambda t: self.step(t, next(steps, 0.95)))
        except Exception as ex:
            self.status.config(text=f"설치하지 못했어요: {ex}", fg=C["danger"])
            self._running = False
            self.go.command, self.cancel.command = self.run_install, self.root.destroy
            return
        self.step("완료", 1.0)
        for w in self.opts_frame.winfo_children():
            w.destroy()
        box = tk.Frame(self.opts_frame, bg=C["panel"])
        box.pack(fill="x", padx=18, pady=16)
        tk.Label(box, text="✓  " + ("업데이트를 마쳤어요" if self.update_mode else "설치를 마쳤어요"), bg=C["panel"],
                 fg=C["text"], font=(FONT, 12, "bold")).pack(anchor="w")
        tips = list(self.spec.tips)
        if opts.get("sendto"):
            tips.append(f"사진을 고르고 오른쪽 클릭 → [보내기] → {self.spec.app}로 바로 열 수 있어요.")
        if opts.get("desktop"):
            tips.append(f"바탕화면의 {self.spec.app} 아이콘으로 실행할 수 있어요.")
        tk.Label(box, text="\n".join("·  " + t for t in tips), bg=C["panel"], fg=C["sub"], font=(FONT, 9),
                 justify="left", wraplength=420).pack(anchor="w", pady=(10, 0))
        self.status.config(text="")
        self.go.config(text="시작하기" if opts.get("launch") else "닫기")
        self.go.command = lambda: self.close(opts)
        self.cancel.pack_forget()
        self.root.bind("<Return>", lambda e: self.close(opts))

    def close(self, opts):
        if opts.get("launch") and not self.simulate:
            subprocess.Popen([self.spec.exe()], cwd=self.spec.install_dir(), close_fds=True)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def uninstall(spec):
    r = tk.Tk()
    r.withdraw()
    if not messagebox.askyesno(f"{spec.app} 제거", f"{spec.app}를 이 PC에서 제거할까요?\n\n만든 파일과 설정은 지우지 않아요."):
        return
    import winreg
    remove_shortcuts(spec)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, spec.uninstall_key)
    except OSError:
        pass
    subprocess.Popen(f'cmd /c timeout /t 3 /nobreak >nul & rmdir /s /q "{spec.install_dir()}"',
                     creationflags=NO_WINDOW, close_fds=True)
    messagebox.showinfo(f"{spec.app} 제거", "제거를 마쳤어요. 이용해 주셔서 감사합니다.")


def start_update(root, spec, upd, on_progress):
    """업데이트 받기 → 설치 파일 실행. on_progress(text)는 메인 스레드에서 호출되지 않을 수 있으니 after로 감싼다."""
    url = upd.get("download") or ""
    if not cc.host_allowed(url):
        webbrowser.open(HOME_URL)
        return
    if not messagebox.askyesno(spec.app, f"{spec.app} {upd['latest']}로 업데이트할까요?\n받은 뒤 설치 창이 열리고, 설정은 그대로 유지돼요."):
        return

    def work():
        try:
            f = cc.download_update(url, progress=lambda r: root.after(0, on_progress, f"받는 중 {int(r * 100)}%"))
            root.after(0, lambda: (subprocess.Popen([f], close_fds=True), root.destroy()))
        except Exception as ex:
            root.after(0, on_progress, f"업데이트를 받지 못했어요: {str(ex)[:80]}")
    threading.Thread(target=work, daemon=True).start()


def fit_window(win, w, h, minw, minh):
    """창 크기를 화면에 맞춘다. 고해상도·배율 큰 화면에서 창이 화면보다 커져
    '이전 크기로'를 눌러도 줄지 않던 문제를 막는다: 크기는 작업 영역의 90%, 최소 크기는 60%를 넘지 않게."""
    win.update_idletasks()
    sw, sh, x0, y0 = win.winfo_screenwidth(), win.winfo_screenheight(), 0, 0
    if sys.platform == "win32":
        try:
            import ctypes

            class R(ctypes.Structure):
                _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
            rc = R()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0):  # 작업 표시줄 뺀 영역
                x0, y0, sw, sh = rc.l, rc.t, rc.r - rc.l, rc.b - rc.t
        except Exception:
            pass
    w, h = min(w, int(sw * 0.9)), min(h, int(sh * 0.9))
    win.minsize(min(minw, int(sw * 0.6)), min(minh, int(sh * 0.6)))
    win.geometry(f"{w}x{h}+{x0 + (sw - w) // 2}+{y0 + max(0, (sh - h) // 3)}")
