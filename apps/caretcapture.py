# -*- coding: utf-8 -*-
"""
CaretCapture 3  -  by caretsoft
가볍고 빠른 윈도우 화면 캡처 프로그램 (단일 파일)

주요 기능
  - 영역/창 캡처 (돋보기·픽셀 색상 표시, 창 자동 인식), 전체 화면, 활성 창, 지연 캡처, 마지막 영역 반복
  - 선택 직후 도구 막대: 복사 · 저장 · 편집 · 화면 고정(핀)
  - 탭 편집기: 펜, 형광펜, 사각형, 원, 화살표, 텍스트, 번호 스탬프, 모자이크, 블러, 자르기, 실행 취소/다시 실행
  - 화면 고정(핀): 캡처한 이미지를 항상 위에 띄워 두고 참고
  - 트레이 상주, 전역 단축키 직접 설정, 캡처 완료 알림, 최근 캡처 목록
  - v3: 화면 글자 복사(OCR), 스크롤 캡처(긴 페이지 한 장으로), GIF 화면 녹화
  - 캡처 이미지는 PC 밖으로 전송하지 않음

필요: Windows 10/11, Python 3.8+, Pillow  (선택: pystray - 트레이 아이콘)
"""
import ctypes
import datetime
import io
import json
import math
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageGrab, ImageStat, ImageTk

import caretcore as cc

try:
    import pystray  # 선택 사항
except Exception:  # pragma: no cover
    pystray = None

APP = "CaretCapture"
APP_KO = "칼렛캡처"
BRAND = "caretsoft"
VERSION = "3.1.1"
IS_WIN = sys.platform == "win32"
HOME_URL = "https://caretsoft.co.kr"

# ---------------------------------------------------------------------------
# 디자인 토큰
# ---------------------------------------------------------------------------
C = {
    "bg": "#131418", "panel": "#1b1d23", "surf": "#24272f", "surf2": "#2e323c",
    "line": "#343844", "text": "#eceef2", "sub": "#9aa0ac", "mute": "#6b7180",
    "acc": "#12b886", "acc_h": "#16cf97", "acc_d": "#0c8f68", "danger": "#ff6b6b",
    "canvas": "#0e0f12", "sel": "#12b886",
}
FONT_FAMILY = "Malgun Gothic" if IS_WIN else "NanumGothic"
SWATCHES = ["#ff4d4f", "#ff9f1a", "#ffd43b", "#12b886", "#339af0", "#ffffff", "#111111"]
SIZES = {"S": 3, "M": 5, "L": 9}

# ---------------------------------------------------------------------------
# Win32
# ---------------------------------------------------------------------------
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
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
        dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long
    except OSError:
        dwmapi = None

    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetForegroundWindow.restype = wt.HWND
    user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    user32.IsWindowVisible.argtypes = [wt.HWND]
    user32.IsIconic.argtypes = [wt.HWND]
    user32.GetWindowTextLengthW.argtypes = [wt.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    user32.GetWindowThreadProcessId.restype = wt.DWORD
    user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
    user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
    user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
    user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.OpenClipboard.argtypes = [wt.HWND]
    user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user32.SetClipboardData.restype = wt.HANDLE
    user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
    kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wt.HGLOBAL
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wt.HGLOBAL]
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    kernel32.CreateMutexW.restype = wt.HANDLE
    kernel32.GetCurrentThreadId.restype = wt.DWORD

WM_HOTKEY, WM_APP = 0x0312, 0x8000


def virtual_screen(root=None):
    """모든 모니터를 합친 가상 화면 (left, top, width, height)."""
    if IS_WIN:
        return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
                user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def work_area(root):
    if IS_WIN:
        r = wt.RECT()
        if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
            return r.left, r.top, r.right, r.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def grab_screen():
    return ImageGrab.grab(all_screens=True) if IS_WIN else ImageGrab.grab()


def window_rect(hwnd):
    r = wt.RECT()
    if dwmapi and dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0:
        pass
    elif not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right, r.bottom


def list_windows():
    """보이는 최상위 창 영역 목록 (위쪽 창 먼저)."""
    if not IS_WIN:
        return []
    found, my_pid = [], os.getpid()

    def cb(hwnd, _lp):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            if user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            if dwmapi:
                cloaked = ctypes.c_int(0)
                dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
                if cloaked.value:
                    return True
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == my_pid:
                return True
            rect = window_rect(hwnd)
            if rect and rect[2] - rect[0] > 20 and rect[3] - rect[1] > 20:
                found.append(rect)
        except Exception:
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


def copy_to_clipboard(img):
    if not IS_WIN:
        raise OSError("Windows에서만 지원")
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "BMP")
    data = buf.getvalue()[14:]
    hmem = kernel32.GlobalAlloc(0x0002, len(data))
    if not hmem:
        raise OSError("메모리 할당 실패")
    ptr = kernel32.GlobalLock(hmem)
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(hmem)
    for _ in range(10):
        if user32.OpenClipboard(None):
            break
        kernel32.Sleep(30)
    else:
        kernel32.GlobalFree(hmem)
        raise OSError("클립보드를 열 수 없습니다")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(8, hmem):
            kernel32.GlobalFree(hmem)
            raise OSError("클립보드 복사 실패")
    finally:
        user32.CloseClipboard()


def single_instance():
    if not IS_WIN:
        return True
    kernel32.CreateMutexW(None, False, "caretsoft.CaretCapture.v2")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def set_autostart(enable):
    if not IS_WIN:
        return
    import winreg
    key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
        if enable:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" --tray'
            else:
                exe = sys.executable.replace("python.exe", "pythonw.exe")
                cmd = f'"{exe}" "{os.path.abspath(__file__)}" --tray'
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass


def open_path(p):
    if IS_WIN:
        os.startfile(p)
    else:
        subprocess.Popen(["xdg-open", p])


# ---------------------------------------------------------------------------
# 단축키
# ---------------------------------------------------------------------------
VK_NAMES = {0x2C: "PrtSc", 0x20: "Space"}
VK_NAMES.update({0x70 + i: f"F{i + 1}" for i in range(12)})
NAME_VK = {v.upper(): k for k, v in VK_NAMES.items()}
MODS = {"CTRL": 0x2, "SHIFT": 0x4, "ALT": 0x1, "WIN": 0x8}


def parse_hotkey(text):
    if not text:
        return None
    parts = [p.strip().upper() for p in text.split("+") if p.strip()]
    mods, vk = 0, None
    for p in parts:
        if p in MODS:
            mods |= MODS[p]
        elif p in NAME_VK:
            vk = NAME_VK[p]
        elif len(p) == 1 and (p.isalpha() or p.isdigit()):
            vk = ord(p)
    return (mods, vk) if vk else None


def _win_hotkey_from_event(e):
    """Windows: 실제 눌린 키(가상 키코드)와 수정키 상태로 판단. NumLock·한글 입력 상태에 영향받지 않음."""
    vk = e.keycode
    if vk in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x15, 0x19):
        return None
    down = lambda k: bool(user32.GetAsyncKeyState(k) & 0x8000)
    mods = []
    if down(0x11):
        mods.append("Ctrl")
    if down(0x10):
        mods.append("Shift")
    if down(0x12):
        mods.append("Alt")
    if down(0x5B) or down(0x5C):
        mods.append("Win")
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        name = chr(vk)
    elif 0x70 <= vk <= 0x87:
        name = f"F{vk - 0x6F}"
    elif vk in VK_NAMES:
        name = VK_NAMES[vk]
    else:
        return None
    if not mods and name != "PrtSc" and not name.startswith("F"):
        return None
    return "+".join(mods + [name])


def hotkey_from_event(e):
    if IS_WIN:
        try:
            return _win_hotkey_from_event(e)
        except Exception:
            pass
    ks = e.keysym
    if ks in ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R", "Win_L", "Win_R", "Super_L", "Super_R"):
        return None
    st = e.state
    mods = []
    if st & 0x4:
        mods.append("Ctrl")
    if st & 0x1:
        mods.append("Shift")
    if st & 0x20000 or (not IS_WIN and st & 0x8):   # Windows에서 0x8은 NumLock
        mods.append("Alt")
    name = None
    if len(ks) == 1 and ks.isalnum():
        name = ks.upper()
    elif ks.upper() in NAME_VK:
        name = ks.upper().capitalize() if ks.upper() != "PRTSC" else "PrtSc"
    elif ks == "Print":
        name = "PrtSc"
    elif ks.startswith("F") and ks[1:].isdigit():
        name = ks
    if not name:
        return None
    if not mods and name != "PrtSc" and not name.startswith("F"):
        return None  # 단일 글자는 허용하지 않음
    return "+".join(mods + [name])


class HotkeyManager:
    def __init__(self, q):
        self.q = q
        self.tid = None
        self.bindings = {}
        self.failed = []

    def start(self, bindings):
        self.bindings = dict(bindings)
        if IS_WIN:
            threading.Thread(target=self._run, daemon=True).start()

    def pause(self):
        self._saved = dict(self.bindings)
        self.update({}, notify=False)

    def resume(self):
        if getattr(self, "_saved", None) is not None:
            self.update(self._saved, notify=False)
            self._saved = None

    def update(self, bindings, notify=True):
        self._notify = notify
        self.bindings = dict(bindings)
        if IS_WIN and self.tid:
            user32.PostThreadMessageW(self.tid, WM_APP + 1, 0, 0)

    def _register(self):
        for i in range(1, 10):
            user32.UnregisterHotKey(None, i)
        self.ids, self.failed = {}, []
        for i, (mode, text) in enumerate(self.bindings.items(), start=1):
            hk = parse_hotkey(text)
            if not hk:
                continue
            if user32.RegisterHotKey(None, i, hk[0] | 0x4000, hk[1]):
                self.ids[i] = mode
            else:
                self.failed.append(text)
        if getattr(self, "_notify", True):
            self.q.put(("hotkey_status", list(self.failed)))
        self._notify = True

    def _run(self):
        self.tid = kernel32.GetCurrentThreadId()
        msg = wt.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # 메시지 큐 생성
        self._register()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in self.ids:
                self.q.put(("capture", self.ids[msg.wParam]))
            elif msg.message == WM_APP + 1:
                self._register()


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
def settings_path():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, BRAND, APP, "settings.json")


def default_dir():
    pics = os.path.join(os.path.expanduser("~"), "Pictures")
    return os.path.join(pics if os.path.isdir(pics) else os.path.expanduser("~"), APP)


DEFAULTS = {
    "hotkeys": {"region": "Ctrl+Shift+A", "full": "Ctrl+Alt+F", "active": "Ctrl+Alt+W", "repeat": "Ctrl+Alt+R",
                "ocr": "Ctrl+Alt+T", "scroll": "Ctrl+Alt+S", "gif": "Ctrl+Alt+G"},
    "after_action": "editor",   # 전체/활성 창 캡처 후: editor | copy | copy_save
    "always_save": True,        # 모든 캡처를 폴더에 기록
    "save_dir": None, "format": "png", "autostart": False,
    "color": "#ff4d4f", "size": "M", "first_close_notice": True,
    "telemetry": True,          # 익명 사용 통계 (설치 수 · 버전만)
    "gif_fps": 10, "gif_max_sec": 30,
}


def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        hk = data.pop("hotkeys", {})
        s.update(data)
        s["hotkeys"].update(hk)
    except Exception:
        pass
    s["save_dir"] = s.get("save_dir") or default_dir()
    return s


def save_settings(s):
    try:
        os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 이미지 처리
# ---------------------------------------------------------------------------
_fonts = {}


def get_font(size, bold=True):
    key = (size, bold)
    if key in _fonts:
        return _fonts[key]
    cands = (["malgunbd.ttf", "malgun.ttf"] if bold else ["malgun.ttf"]) + ["gulim.ttc", "arial.ttf"]
    dirs = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
            "/usr/share/fonts/truetype/nanum"]
    cands += ["NanumGothicBold.ttf" if bold else "NanumGothic.ttf"]
    font = None
    for d in dirs:
        for n in cands:
            try:
                font = ImageFont.truetype(os.path.join(d, n), size)
                break
            except Exception:
                continue
        if font:
            break
    if font is None:
        try:
            font = ImageFont.load_default(size)
        except TypeError:
            font = ImageFont.load_default()
    _fonts[key] = font
    return font


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def norm_box(a, b, w, h):
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    clamp = lambda v, m: max(0, min(m, int(round(v))))
    return clamp(x0, w), clamp(y0, h), clamp(x1, w), clamp(y1, h)


def draw_arrow(img, s, e, color, width):
    d = ImageDraw.Draw(img)
    dx, dy = e[0] - s[0], e[1] - s[1]
    ln = math.hypot(dx, dy)
    if ln < 2:
        return
    ux, uy = dx / ln, dy / ln
    head = max(14, width * 4.2)
    spread = math.radians(25)
    shaft = (e[0] - ux * head * 0.75, e[1] - uy * head * 0.75)
    d.line([s, shaft], fill=color, width=width)
    r = width / 2
    d.ellipse([s[0] - r, s[1] - r, s[0] + r, s[1] + r], fill=color)
    ang = math.atan2(dy, dx)
    p1 = (e[0] - head * math.cos(ang - spread), e[1] - head * math.sin(ang - spread))
    p2 = (e[0] - head * math.cos(ang + spread), e[1] - head * math.sin(ang + spread))
    d.polygon([e, p1, p2], fill=color)


def pixelate(img, box, block):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    if bw < 2 or bh < 2:
        return
    region = img.crop(box)
    small = region.resize((max(1, bw // block), max(1, bh // block)), Image.BILINEAR)
    img.paste(small.resize((bw, bh), Image.NEAREST), (x0, y0))


def blur(img, box, radius):
    if box[2] - box[0] < 2 or box[3] - box[1] < 2:
        return
    img.paste(img.crop(box).filter(ImageFilter.GaussianBlur(radius)), box[:2])


def highlight(img, pts, color, width):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    rgba = hex_rgb(color) + (95,)
    if len(pts) == 1:
        x, y = pts[0]
        od.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=rgba)
    else:
        od.line(pts, fill=rgba, width=width, joint="curve")
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def stamp(img, center, n, color, radius):
    d = ImageDraw.Draw(img)
    x, y = center
    d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color, outline="#ffffff",
              width=max(2, int(radius / 7)))
    f = get_font(int(radius * 1.15))
    txt = str(n)
    l, t, r, b = d.textbbox((0, 0), txt, font=f)
    fg = "#111111" if color.lower() in ("#ffffff", "#ffd43b") else "#ffffff"
    d.text((x - (r - l) / 2 - l, y - (b - t) / 2 - t), txt, font=f, fill=fg)


_ICON_SRC = None


def brand_mark(size):
    """CaretCapture 앱 아이콘 (banners/app_icon.png). 없으면 직접 그린다."""
    global _ICON_SRC
    try:
        if _ICON_SRC is None:
            _ICON_SRC = Image.open(cc.resource("banners/app_icon.png")).convert("RGBA")
        return _ICON_SRC.resize((size, size), Image.LANCZOS)
    except Exception:
        pass
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.26), fill=C["acc"])
    w = int(s * 0.12)
    d.line([(s * 0.27, s * 0.64), (s * 0.5, s * 0.34), (s * 0.73, s * 0.64)], fill="white", width=w, joint="curve")
    for p in [(s * 0.27, s * 0.64), (s * 0.73, s * 0.64), (s * 0.5, s * 0.34)]:
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill="white")
    return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------------------
# 아이콘 (PIL로 그려서 선명하게)
# ---------------------------------------------------------------------------
def draw_icon(name, size, color):
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(4, int(s * 0.085))
    c = color
    m = s * 0.16
    L, T, R, B = m, m, s - m, s - m
    if name == "region":
        k = s * 0.22
        for (x, y, dx, dy) in [(L, T, 1, 1), (R, T, -1, 1), (L, B, 1, -1), (R, B, -1, -1)]:
            d.line([(x, y + dy * k), (x, y), (x + dx * k, y)], fill=c, width=w, joint="curve")
        d.line([(s / 2, s * 0.4), (s / 2, s * 0.6)], fill=c, width=w)
        d.line([(s * 0.4, s / 2), (s * 0.6, s / 2)], fill=c, width=w)
    elif name == "full":
        d.rounded_rectangle([L, T + s * 0.04, R, s * 0.68], radius=s * 0.06, outline=c, width=w)
        d.line([(s * 0.36, B), (s * 0.64, B)], fill=c, width=w)
        d.line([(s / 2, s * 0.68), (s / 2, B)], fill=c, width=w)
    elif name == "window":
        d.rounded_rectangle([L, T + s * 0.05, R, B - s * 0.05], radius=s * 0.07, outline=c, width=w)
        d.line([(L, s * 0.38), (R, s * 0.38)], fill=c, width=w)
        d.ellipse([L + s * 0.07, s * 0.26 - w / 2, L + s * 0.07 + w, s * 0.26 + w / 2], fill=c)
    elif name == "timer":
        d.ellipse([L, T + s * 0.04, R, B + s * 0.04], outline=c, width=w)
        d.line([(s / 2, s * 0.56), (s / 2, s * 0.36)], fill=c, width=w)
        d.line([(s / 2, s * 0.56), (s * 0.64, s * 0.62)], fill=c, width=w)
        d.line([(s * 0.42, T - s * 0.04), (s * 0.58, T - s * 0.04)], fill=c, width=w)
    elif name in ("repeat", "undo", "redo"):
        box = [L + s * 0.04, T + s * 0.04, R - s * 0.04, B - s * 0.04]
        if name == "repeat":
            d.arc(box, 40, 330, fill=c, width=w)
            tip = (s * 0.74, s * 0.28)
            d.polygon([tip, (tip[0] + s * 0.12, tip[1] + s * 0.02), (tip[0] - s * 0.01, tip[1] + s * 0.14)], fill=c)
        else:
            d.arc([L, s * 0.32, R, s * 0.86], 180, 360, fill=c, width=w)
            if name == "undo":
                d.polygon([(L - s * 0.06, s * 0.52), (L + s * 0.16, s * 0.52), (L + s * 0.05, s * 0.72)], fill=c)
            else:
                d.polygon([(R + s * 0.06, s * 0.52), (R - s * 0.16, s * 0.52), (R - s * 0.05, s * 0.72)], fill=c)
            im = im.transpose(Image.FLIP_TOP_BOTTOM).transpose(Image.FLIP_TOP_BOTTOM)
    elif name in ("pen", "edit"):
        d.line([(s * 0.26, s * 0.74), (s * 0.74, s * 0.26)], fill=c, width=int(w * 1.8))
        d.polygon([(s * 0.2, s * 0.8), (s * 0.22, s * 0.66), (s * 0.34, s * 0.78)], fill=c)
    elif name == "hl":
        d.line([(s * 0.22, s * 0.7), (s * 0.78, s * 0.3)], fill=c, width=int(s * 0.22))
        d.line([(s * 0.16, s * 0.86), (s * 0.84, s * 0.86)], fill=c, width=w)
    elif name == "rect":
        d.rounded_rectangle([L, T + s * 0.06, R, B - s * 0.06], radius=s * 0.04, outline=c, width=w)
    elif name == "ellipse":
        d.ellipse([L, T + s * 0.04, R, B - s * 0.04], outline=c, width=w)
    elif name == "arrow":
        d.line([(L + s * 0.02, B - s * 0.02), (R - s * 0.08, T + s * 0.08)], fill=c, width=w)
        d.polygon([(R + s * 0.02, T - s * 0.02), (R - s * 0.3, T + s * 0.02), (R - s * 0.02, T + s * 0.3)], fill=c)
    elif name == "text":
        d.line([(L + s * 0.04, T + s * 0.06), (R - s * 0.04, T + s * 0.06)], fill=c, width=int(w * 1.2))
        d.line([(s / 2, T + s * 0.06), (s / 2, B)], fill=c, width=int(w * 1.2))
    elif name == "number":
        d.ellipse([L, T, R, B], outline=c, width=w)
        d.line([(s / 2, s * 0.32), (s / 2, s * 0.68)], fill=c, width=w)
        d.line([(s * 0.42, s * 0.38), (s / 2, s * 0.32)], fill=c, width=w)
    elif name == "mosaic":
        n, cell = 3, (R - L) / 3
        for i in range(n):
            for j in range(n):
                if (i + j) % 2 == 0:
                    d.rectangle([L + i * cell, T + j * cell, L + (i + 1) * cell, T + (j + 1) * cell], fill=c)
        d.rectangle([L, T, R, B], outline=c, width=max(2, w // 2))
    elif name == "blur":
        for k, a in [(0, 255), (0.1, 150), (0.2, 80)]:
            d.ellipse([L + s * k, T + s * k, R - s * k, B - s * k], outline=c[:7] if False else c, width=max(2, w // 2))
        d.ellipse([s * 0.42, s * 0.42, s * 0.58, s * 0.58], fill=c)
    elif name == "crop":
        d.line([(s * 0.3, T - s * 0.04), (s * 0.3, s * 0.7), (R + s * 0.04, s * 0.7)], fill=c, width=w, joint="curve")
        d.line([(L - s * 0.04, s * 0.3), (s * 0.7, s * 0.3), (s * 0.7, B + s * 0.04)], fill=c, width=w, joint="curve")
    elif name == "copy":
        d.rounded_rectangle([s * 0.34, s * 0.3, R, B], radius=s * 0.06, outline=c, width=w)
        d.line([(L, s * 0.62), (L, T), (s * 0.62, T)], fill=c, width=w, joint="curve")
    elif name == "save":
        d.line([(s / 2, T), (s / 2, s * 0.62)], fill=c, width=w)
        d.line([(s * 0.32, s * 0.45), (s / 2, s * 0.63), (s * 0.68, s * 0.45)], fill=c, width=w, joint="curve")
        d.line([(L, s * 0.66), (L, B), (R, B), (R, s * 0.66)], fill=c, width=w, joint="curve")
    elif name == "pin":
        d.polygon([(s * 0.36, T), (s * 0.64, T), (s * 0.6, s * 0.44), (s * 0.74, s * 0.58),
                   (s * 0.26, s * 0.58), (s * 0.4, s * 0.44)], fill=c)
        d.line([(s / 2, s * 0.58), (s / 2, B + s * 0.04)], fill=c, width=w)
    elif name == "folder":
        d.polygon([(L, T + s * 0.1), (s * 0.42, T + s * 0.1), (s * 0.5, T + s * 0.2), (R, T + s * 0.2),
                   (R, B - s * 0.04), (L, B - s * 0.04)], outline=c, width=w)
    elif name == "gear":
        cx = cy = s / 2
        ro, ri = s * 0.36, s * 0.27
        pts = []
        for i in range(16):
            a = math.pi * 2 * i / 16
            r = ro if i % 2 == 0 else ri
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=c)
        d.ellipse([cx - s * 0.12, cy - s * 0.12, cx + s * 0.12, cy + s * 0.12], fill=(0, 0, 0, 0))
        hole = Image.new("L", (s, s), 0)
        ImageDraw.Draw(hole).ellipse([cx - s * 0.12, cy - s * 0.12, cx + s * 0.12, cy + s * 0.12], fill=255)
        im.putalpha(Image.composite(Image.new("L", (s, s), 0), im.getchannel("A"), hole))
    elif name == "close":
        d.line([(L + s * 0.08, T + s * 0.08), (R - s * 0.08, B - s * 0.08)], fill=c, width=w)
        d.line([(R - s * 0.08, T + s * 0.08), (L + s * 0.08, B - s * 0.08)], fill=c, width=w)
    elif name == "keyboard":
        d.rounded_rectangle([L, s * 0.28, R, s * 0.74], radius=s * 0.08, outline=c, width=w)
        for yy in (0.42, 0.56):
            for xx in (0.32, 0.44, 0.56, 0.68):
                r_ = s * 0.035
                d.ellipse([s * xx - r_, s * yy - r_, s * xx + r_, s * yy + r_], fill=c)
        d.line([(s * 0.36, s * 0.66), (s * 0.64, s * 0.66)], fill=c, width=max(2, w // 2))
    elif name == "ocr":
        k = s * 0.2
        for (x, y, dx, dy) in [(L, T, 1, 1), (R, T, -1, 1), (L, B, 1, -1), (R, B, -1, -1)]:
            d.line([(x, y + dy * k), (x, y), (x + dx * k, y)], fill=c, width=w, joint="curve")
        d.line([(s * 0.34, s * 0.34), (s * 0.66, s * 0.34)], fill=c, width=w)
        d.line([(s / 2, s * 0.34), (s / 2, s * 0.68)], fill=c, width=w)
    elif name == "scroll":
        d.rounded_rectangle([s * 0.24, T, s * 0.76, B - s * 0.12], radius=s * 0.06, outline=c, width=w)
        d.line([(s * 0.36, s * 0.34), (s * 0.64, s * 0.34)], fill=c, width=max(2, w // 2))
        d.line([(s * 0.36, s * 0.48), (s * 0.64, s * 0.48)], fill=c, width=max(2, w // 2))
        d.polygon([(s * 0.36, B - s * 0.06), (s * 0.64, B - s * 0.06), (s / 2, B + s * 0.1)], fill=c)
    elif name == "gif":
        d.rounded_rectangle([L, T + s * 0.1, R, B - s * 0.1], radius=s * 0.08, outline=c, width=w)
        r_ = s * 0.12
        d.ellipse([s / 2 - r_, s / 2 - r_, s / 2 + r_, s / 2 + r_], fill=c)
    elif name == "check":
        d.line([(L, s * 0.52), (s * 0.42, s * 0.74), (R, s * 0.3)], fill=c, width=w, joint="curve")
    return im.resize((size, size), Image.LANCZOS)


class Icons:
    def __init__(self):
        self.cache = {}

    def get(self, name, size, color):
        key = (name, size, color)
        if key not in self.cache:
            self.cache[key] = ImageTk.PhotoImage(draw_icon(name, size, color))
        return self.cache[key]


# ---------------------------------------------------------------------------
# 공용 위젯
# ---------------------------------------------------------------------------
class FlatButton(tk.Label):
    """아이콘·텍스트 평면 버튼 (hover, active 상태)."""

    def __init__(self, master, text="", icon=None, command=None, bg=None, hover=None, fg=None,
                 active_bg=None, font=None, padx=10, pady=6, compound=None, **kw):
        self._bg = bg or C["surf"]
        self._hover = hover or C["surf2"]
        self._active_bg = active_bg or C["acc"]
        self._fg = fg or C["text"]
        self.active = False
        self.command = command
        super().__init__(master, text=text, image=icon, compound=compound or ("left" if text and icon else "center"),
                         bg=self._bg, fg=self._fg, font=font or (FONT_FAMILY, 10), padx=padx, pady=pady,
                         cursor="hand2", bd=0, **kw)
        self.bind("<Enter>", lambda e: self._paint(True))
        self.bind("<Leave>", lambda e: self._paint(False))
        self.bind("<Button-1>", self._click)

    def _paint(self, hover=False):
        if self.active:
            self.config(bg=self._active_bg)
        else:
            self.config(bg=self._hover if hover else self._bg)

    def set_active(self, on):
        self.active = on
        self._paint(False)

    def _click(self, _e):
        if self.command:
            self.command()


def ui_scale(widget):
    """Windows 디스플레이 배율(100%·125%·150%…)에 맞춘 배수."""
    try:
        return max(1.0, min(2.5, widget.winfo_fpixels("1i") / 96.0))
    except Exception:
        return 1.0


def tooltip(widget, text):
    tip = {"w": None}

    def show(_e):
        if tip["w"]:
            return
        t = tk.Toplevel(widget)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=text, bg="#000000", fg="#ffffff", font=(FONT_FAMILY, 9), padx=8, pady=4).pack()
        x = widget.winfo_rootx() + widget.winfo_width() // 2 - 20
        y = widget.winfo_rooty() + widget.winfo_height() + 6
        t.geometry(f"+{x}+{y}")
        tip["w"] = t

    def hide(_e):
        if tip["w"]:
            tip["w"].destroy()
            tip["w"] = None

    widget.bind("<Enter>", show, add="+")
    widget.bind("<Leave>", hide, add="+")
    widget.bind("<Button-1>", hide, add="+")


# ---------------------------------------------------------------------------
# 영역 선택 오버레이
# ---------------------------------------------------------------------------
class Selector:
    LOUPE_SRC, LOUPE_ZOOM = 15, 8

    HINTS = {"ocr": "글자를 읽을 영역을 드래그하세요", "scroll": "스크롤할 영역을 드래그하거나 창을 클릭하세요",
             "gif": "녹화할 영역을 드래그하거나 창을 클릭하세요"}

    def __init__(self, app, full, origin, windows, done, purpose=None):
        self.app, self.full, self.done, self.purpose = app, full, done, purpose
        self.ox, self.oy = origin
        self.W, self.H = full.size
        self.windows = []
        for l, t, r, b in windows:
            box = (max(0, l - self.ox), max(0, t - self.oy), min(self.W, r - self.ox), min(self.H, b - self.oy))
            if box[2] - box[0] > 10 and box[3] - box[1] > 10:
                self.windows.append(box)

        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)
        self.top.geometry(f"{self.W}x{self.H}+{self.ox}+{self.oy}")
        self.top.attributes("-topmost", True)
        self.top.configure(bg="black")

        dark = Image.blend(full.convert("RGB"), Image.new("RGB", full.size, (0, 0, 0)), 0.5)
        self.bg = ImageTk.PhotoImage(dark)
        self.c = tk.Canvas(self.top, width=self.W, height=self.H, highlightthickness=0, bd=0, cursor="crosshair")
        self.c.pack()
        self.c.create_image(0, 0, anchor="nw", image=self.bg)

        self.start = None
        self.dragging = False
        self.hover = None
        self.box = None
        self.toolbar = None
        self._imgs = {}

        self.c.bind("<Motion>", self.on_motion)
        self.c.bind("<ButtonPress-1>", self.on_press)
        self.c.bind("<B1-Motion>", self.on_drag)
        self.c.bind("<ButtonRelease-1>", self.on_release)
        self.c.bind("<Double-Button-1>", self.on_double)
        self.c.bind("<ButtonPress-3>", self.on_right)
        self.top.bind("<Escape>", lambda e: self.finish(None))
        self.top.bind("<Return>", lambda e: self.box and self.finish("copy"))
        self.top.bind("<Control-c>", lambda e: self.box and self.finish("copy"))
        self.top.bind("<Control-s>", lambda e: self.box and self.finish("save"))
        self.top.after(30, self._focus)

        self._hint()

    def _focus(self):
        try:
            self.top.focus_force()
            self.top.grab_set()
        except tk.TclError:
            pass

    def _hint(self):
        px = -self.ox + self.app.root.winfo_screenwidth() // 2
        t = self.c.create_text(px, -self.oy + 40, text=(cc.tr(self.HINTS[self.purpose]) + cc.tr("  ·  Esc 취소")) if self.purpose in self.HINTS else "드래그로 영역 선택  ·  클릭으로 창 선택  ·  Esc 취소",
                               fill="white", font=(FONT_FAMILY, 11, "bold"), tags="hint")
        x0, y0, x1, y1 = self.c.bbox(t)
        self.c.create_rectangle(x0 - 16, y0 - 9, x1 + 16, y1 + 9, fill="#000000", outline="", tags="hint")
        self.c.tag_raise(t)

    # --- 그리기 ---
    def show_box(self, box, label=None):
        self.c.delete("sel")
        x0, y0, x1, y1 = box
        if x1 - x0 < 1 or y1 - y0 < 1:
            return
        self._imgs["sel"] = ImageTk.PhotoImage(self.full.crop(box))
        self.c.create_image(x0, y0, anchor="nw", image=self._imgs["sel"], tags="sel")
        self.c.create_rectangle(x0, y0, x1 - 1, y1 - 1, outline=C["sel"], width=2, tags="sel")
        for hx, hy in [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]:
            self.c.create_rectangle(hx - 3, hy - 3, hx + 3, hy + 3, fill=C["sel"], outline="white", tags="sel")
        text = label or f"{x1 - x0} × {y1 - y0}"
        ty = y0 - 16 if y0 > 34 else y0 + 16
        tid = self.c.create_text(x0 + 8, ty, anchor="w", text=text, fill="white",
                                 font=(FONT_FAMILY, 9, "bold"), tags="sel")
        bx = self.c.bbox(tid)
        rid = self.c.create_rectangle(bx[0] - 6, bx[1] - 3, bx[2] + 6, bx[3] + 3, fill=C["acc"], outline="", tags="sel")
        self.c.tag_raise(tid, rid)
        self.c.tag_raise("hint")

    def show_loupe(self, x, y):
        self.c.delete("loupe")
        n, z = self.LOUPE_SRC, self.LOUPE_ZOOM
        half = n // 2
        src = Image.new("RGB", (n, n), (0, 0, 0))
        crop = self.full.crop((x - half, y - half, x + half + 1, y + half + 1))
        src.paste(crop, (0, 0))
        big = src.resize((n * z, n * z), Image.NEAREST)
        size = n * z
        lx, ly = x + 24, y + 24
        if lx + size + 10 > self.W:
            lx = x - size - 24
        if ly + size + 52 > self.H:
            ly = y - size - 76
        self._imgs["loupe"] = ImageTk.PhotoImage(big)
        self.c.create_rectangle(lx - 2, ly - 2, lx + size + 2, ly + size + 46, fill="#111111", outline=C["acc"], width=2, tags="loupe")
        self.c.create_image(lx, ly, anchor="nw", image=self._imgs["loupe"], tags="loupe")
        cx0, cy0 = lx + half * z, ly + half * z
        self.c.create_rectangle(cx0, cy0, cx0 + z, cy0 + z, outline="white", tags="loupe")
        self.c.create_line(lx, cy0 + z / 2, cx0, cy0 + z / 2, fill=C["acc"], tags="loupe")
        self.c.create_line(cx0 + z, cy0 + z / 2, lx + size, cy0 + z / 2, fill=C["acc"], tags="loupe")
        self.c.create_line(cx0 + z / 2, ly, cx0 + z / 2, cy0, fill=C["acc"], tags="loupe")
        self.c.create_line(cx0 + z / 2, cy0 + z, cx0 + z / 2, ly + size, fill=C["acc"], tags="loupe")
        try:
            r, g, b = self.full.getpixel((min(self.W - 1, max(0, x)), min(self.H - 1, max(0, y))))[:3]
        except Exception:
            r = g = b = 0
        hexc = f"#{r:02X}{g:02X}{b:02X}"
        self.c.create_rectangle(lx + 8, ly + size + 10, lx + 24, ly + size + 26, fill=hexc, outline="white", tags="loupe")
        self.c.create_text(lx + 32, ly + size + 11, anchor="nw", text=hexc, fill="white",
                           font=("Consolas" if IS_WIN else "DejaVu Sans Mono", 9, "bold"), tags="loupe")
        self.c.create_text(lx + 32, ly + size + 27, anchor="nw", text=f"X {x + self.ox}  Y {y + self.oy}",
                           fill=C["sub"], font=(FONT_FAMILY, 8), tags="loupe")

    def show_toolbar(self):
        self.hide_toolbar()
        icons = self.app.icons
        bar = tk.Frame(self.c, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        items = [("ocr", "글자", "ocr"), ("edit", "편집", "edit"), ("pin", "고정", "pin"), ("save", "저장", "save"),
                 ("close", "", "cancel")]
        for icon, label, act in items:
            b = FlatButton(bar, text=label, icon=icons.get(icon, 16, C["text"]), bg=C["panel"], hover=C["surf2"],
                           command=lambda a=act: self.finish(None) if a == "cancel" else self.finish(a),
                           font=(FONT_FAMILY, 9), padx=8, pady=5)
            b.pack(side="left", padx=1, pady=2)
            tooltip(b, {"ocr": "글자 복사 (OCR)", "edit": "편집기로 열기", "pin": "화면에 고정", "save": "파일로 저장 (Ctrl+S)",
                        "cancel": "취소 (Esc)"}[act])
        cp = FlatButton(bar, text="복사", icon=icons.get("copy", 16, "#ffffff"), bg=C["acc"], hover=C["acc_h"],
                        command=lambda: self.finish("copy"), font=(FONT_FAMILY, 9, "bold"), padx=10, pady=5)
        cp.pack(side="left", padx=(4, 2), pady=2)
        tooltip(cp, "클립보드에 복사 (Enter)")
        bar.update_idletasks()
        bw, bh = bar.winfo_reqwidth(), bar.winfo_reqheight()
        x0, y0, x1, y1 = self.box
        x = max(4, min(self.W - bw - 4, x1 - bw))
        y = y1 + 8 if y1 + bh + 12 < self.H else max(4, y0 - bh - 8)
        if y0 - bh - 8 < 0 and y1 + bh + 12 >= self.H:
            y = y1 - bh - 8
        self.toolbar = self.c.create_window(x, y, anchor="nw", window=bar)
        self._bar = bar

    def hide_toolbar(self):
        if self.toolbar:
            self.c.delete(self.toolbar)
            self._bar.destroy()
            self.toolbar = None

    def window_at(self, x, y):
        for b in self.windows:
            if b[0] <= x < b[2] and b[1] <= y < b[3]:
                return b
        return None

    # --- 이벤트 ---
    def on_motion(self, e):
        if self.box:
            return
        self.show_loupe(e.x, e.y)
        if self.start:
            return
        b = self.window_at(e.x, e.y)
        if b != self.hover:
            self.hover = b
            if b:
                self.show_box(b, f"창  {b[2] - b[0]} × {b[3] - b[1]}")
            else:
                self.c.delete("sel")

    def on_press(self, e):
        if self.box:
            x0, y0, x1, y1 = self.box
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                self.start = None
                return
            self.box = None
            self.hide_toolbar()
            self.c.delete("sel")
        self.start = (e.x, e.y)
        self.dragging = False

    def on_drag(self, e):
        if not self.start:
            return
        if not self.dragging and abs(e.x - self.start[0]) + abs(e.y - self.start[1]) < 5:
            return
        self.dragging = True
        self.show_box(norm_box(self.start, (e.x, e.y), self.W, self.H))
        self.show_loupe(e.x, e.y)

    def on_release(self, e):
        if not self.start:
            return
        if self.dragging:
            box = norm_box(self.start, (e.x, e.y), self.W, self.H)
            if box[2] - box[0] >= 3 and box[3] - box[1] >= 3:
                self.select(box)
        else:
            b = self.window_at(e.x, e.y)
            if b:
                self.select(b)
        self.start = None

    def select(self, box):
        self.box = box
        if self.purpose:
            self.finish(self.purpose)
            return
        self.c.delete("loupe")
        self.show_box(box)
        self.show_toolbar()
        self.c.config(cursor="arrow")

    def on_double(self, e):
        if self.box:
            self.finish("copy")

    def on_right(self, e):
        if self.box:
            self.box = None
            self.hide_toolbar()
            self.c.delete("sel")
            self.c.config(cursor="crosshair")
        else:
            self.finish(None)

    def finish(self, action):
        box = self.box
        try:
            self.top.grab_release()
        except tk.TclError:
            pass
        self.top.destroy()
        if action and box:
            abs_box = (box[0] + self.ox, box[1] + self.oy, box[2] + self.ox, box[3] + self.oy)
            self.done(self.full.crop(box), action, abs_box)
        else:
            self.done(None, None, None)


# ---------------------------------------------------------------------------
# 화면 고정(핀)
# ---------------------------------------------------------------------------
class PinWindow(tk.Toplevel):
    def __init__(self, app, img, pos=None):
        super().__init__(app.root)
        self.app, self.img = app, img
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["acc"])
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.zoom = min(1.0, sw * 0.6 / img.width, sh * 0.6 / img.height)
        self.alpha = 1.0
        self.lbl = tk.Label(self, bd=0, bg=C["acc"], cursor="fleur")
        self.lbl.pack(padx=1, pady=1)
        self.render()
        x, y = pos if pos else ((sw - self.disp_w) // 2, (sh - self.disp_h) // 3)
        self.geometry(f"+{int(x)}+{int(y)}")
        self._drag = None
        for w in (self, self.lbl):
            w.bind("<ButtonPress-1>", self._press)
            w.bind("<B1-Motion>", self._move)
            w.bind("<Double-Button-1>", lambda e: self.close())
            w.bind("<Button-3>", self._menu)
            w.bind("<MouseWheel>", self._wheel)
            w.bind("<Button-4>", lambda e: self._zoom(1.1))
            w.bind("<Button-5>", lambda e: self._zoom(1 / 1.1))
        self.bind("<Escape>", lambda e: self.close())
        app.pins.append(self)

    def render(self):
        w, h = max(20, int(self.img.width * self.zoom)), max(20, int(self.img.height * self.zoom))
        self.disp_w, self.disp_h = w, h
        disp = self.img if (w, h) == self.img.size else self.img.resize((w, h), Image.LANCZOS)
        self.tkimg = ImageTk.PhotoImage(disp)
        self.lbl.config(image=self.tkimg)

    def _press(self, e):
        self._drag = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())
        self.focus_force()

    def _move(self, e):
        if self._drag:
            self.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    def _wheel(self, e):
        self._zoom(1.1 if e.delta > 0 else 1 / 1.1)

    def _zoom(self, f):
        self.zoom = max(0.1, min(4.0, self.zoom * f))
        self.render()

    def _menu(self, e):
        m = tk.Menu(self, tearoff=0, bg=C["panel"], fg=C["text"], activebackground=C["acc"],
                    activeforeground="white", bd=0, font=(FONT_FAMILY, 10))
        m.add_command(label="복사", command=lambda: self.app.copy(self.img))
        m.add_command(label="저장", command=lambda: self.app.save_image(self.img, notify=True))
        m.add_command(label="편집기로 열기", command=lambda: self.app.open_editor(self.img))
        m.add_separator()
        for a in (1.0, 0.8, 0.6, 0.4):
            m.add_command(label=f"불투명도 {int(a * 100)}%", command=lambda a=a: self.attributes("-alpha", a))
        m.add_command(label="원래 크기", command=lambda: (setattr(self, "zoom", 1.0), self.render()))
        m.add_separator()
        m.add_command(label="닫기 (더블클릭)", command=self.close)
        m.tk_popup(e.x_root, e.y_root)

    def close(self):
        if self in self.app.pins:
            self.app.pins.remove(self)
        self.destroy()


# ---------------------------------------------------------------------------
# 알림(토스트)
# ---------------------------------------------------------------------------
class Toast(tk.Toplevel):
    def __init__(self, app, title, sub="", img=None, path=None, ms=3800):
        super().__init__(app.root)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["line"])
        body = tk.Frame(self, bg=C["panel"])
        body.pack(padx=1, pady=1)
        row = tk.Frame(body, bg=C["panel"])
        row.pack(padx=14, pady=(12, 8), fill="x")
        if img is not None:
            th = img.copy()
            th.thumbnail((96, 64))
            self.thumb = ImageTk.PhotoImage(th)
            tk.Label(row, image=self.thumb, bg=C["surf"], bd=0).pack(side="left", padx=(0, 12))
        txt = tk.Frame(row, bg=C["panel"])
        txt.pack(side="left", fill="both")
        head = tk.Frame(txt, bg=C["panel"])
        head.pack(anchor="w")
        tk.Label(head, image=app.icons.get("check", 14, C["acc"]), bg=C["panel"]).pack(side="left", padx=(0, 6))
        tk.Label(head, text=title, bg=C["panel"], fg=C["text"], font=(FONT_FAMILY, 10, "bold")).pack(side="left")
        if sub:
            tk.Label(txt, text=sub, bg=C["panel"], fg=C["sub"], font=(FONT_FAMILY, 9), justify="left",
                     wraplength=230).pack(anchor="w", pady=(3, 0))
        acts = tk.Frame(body, bg=C["panel"])
        acts.pack(fill="x", padx=14, pady=(0, 12))
        if img is not None:
            FlatButton(acts, text="편집", command=lambda: (app.open_editor(img, path), self.close()),
                       font=(FONT_FAMILY, 9), padx=10, pady=3).pack(side="left")
            FlatButton(acts, text="고정", command=lambda: (PinWindow(app, img), self.close()),
                       font=(FONT_FAMILY, 9), padx=10, pady=3).pack(side="left", padx=4)
        if path:
            FlatButton(acts, text="폴더 열기", command=lambda: (open_path(os.path.dirname(path)), self.close()),
                       font=(FONT_FAMILY, 9), padx=10, pady=3).pack(side="left")
        self.update_idletasks()
        l, t, r, b = work_area(app.root)
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{r - w - 18}+{b - h - 18}")
        self._timer = self.after(ms, self.close)
        self.bind("<Enter>", lambda e: self.after_cancel(self._timer))
        self.bind("<Leave>", lambda e: setattr(self, "_timer", self.after(1500, self.close)))
        if app.toast and app.toast.winfo_exists():
            app.toast.destroy()
        app.toast = self

    def close(self):
        try:
            self.destroy()
        except tk.TclError:
            pass


# ---------------------------------------------------------------------------
# 편집기 (탭)
# ---------------------------------------------------------------------------
class Doc:
    def __init__(self, img, path=None):
        self.img = img.convert("RGB")
        self.path = path
        self.history, self.redo = [], []
        self.dirty = False
        self.counter = 1
        self.name = os.path.basename(path) if path else datetime.datetime.now().strftime(cc.tr("캡처 %H:%M:%S"))


class Editor(tk.Toplevel):
    TOOLS = [("pen", "펜", "P"), ("hl", "형광펜", "H"), ("rect", "사각형", "R"), ("ellipse", "원", "E"),
             ("arrow", "화살표", "A"), ("text", "텍스트", "T"), ("number", "번호", "N"),
             ("mosaic", "모자이크", "M"), ("blur", "블러", "B"), ("crop", "자르기", "C")]

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.docs, self.cur = [], None
        self.tool = "arrow"
        self.color = app.settings.get("color", SWATCHES[0])
        self.size = app.settings.get("size", "M")
        self.scale, self.offx, self.offy = 1.0, 0, 0
        self.points, self.start, self.entry = [], None, None
        self.title(f"{APP} 편집기")
        self.configure(bg=C["bg"])
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = int(min(1360, max(1100, sw * 0.8))), int(min(860, sh * 0.82))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")
        self.minsize(int(760 * ui_scale(self)), int(480 * ui_scale(self)))
        try:
            self.iconphoto(False, ImageTk.PhotoImage(brand_mark(32)))
        except Exception:
            pass
        self._build()
        self._bind_keys()
        self.protocol("WM_DELETE_WINDOW", self.close_window)

    # --- UI ---
    def _build(self):
        ic = self.app.icons
        ui = self.ui = ui_scale(self)
        I = lambda n: max(12, int(round(n * ui)))
        top = self.top_bar = tk.Frame(self, bg=C["panel"])
        top.pack(fill="x")
        top.grid_columnconfigure(1, weight=1)
        left = self.tb_left = tk.Frame(top, bg=C["panel"])
        left.grid(row=0, column=0, sticky="w", padx=10, pady=6)
        small = (FONT_FAMILY, 8)
        self.tool_btns = {}
        for key, label, sc in self.TOOLS:
            b = FlatButton(left, text=label, icon=ic.get(key, I(26), C["text"]), bg=C["panel"], hover=C["surf2"],
                           active_bg=C["acc_d"], command=lambda k=key: self.set_tool(k), padx=8, pady=5,
                           compound="top", font=small)
            b.pack(side="left", padx=1)
            tooltip(b, f"{label}  ·  단축키 {sc}")
            self.tool_btns[key] = b
        tk.Frame(left, bg=C["line"], width=1, height=48).pack(side="left", padx=10)
        colors = tk.Frame(left, bg=C["panel"])
        colors.pack(side="left")
        tk.Label(colors, text="색", bg=C["panel"], fg=C["mute"], font=small).grid(row=1, column=0, columnspan=4)
        grid = tk.Frame(colors, bg=C["panel"])
        grid.grid(row=0, column=0)
        self.sw_btns = {}
        for i, col in enumerate(SWATCHES):
            f = tk.Frame(grid, bg=C["panel"], padx=2, pady=2, cursor="hand2")
            f.grid(row=i // 4, column=i % 4)
            dot = tk.Frame(f, bg=col, width=I(20), height=I(20), cursor="hand2", highlightthickness=1,
                           highlightbackground=C["line"])
            dot.pack()
            for w in (f, dot):
                w.bind("<Button-1>", lambda e, c=col: self.set_color(c))
            self.sw_btns[col] = f
        tk.Frame(left, bg=C["line"], width=1, height=48).pack(side="left", padx=10)
        sizes = tk.Frame(left, bg=C["panel"])
        sizes.pack(side="left")
        self.size_btns = {}
        for i, (key, px, lab) in enumerate((("S", 6, "가늘게"), ("M", 11, "보통"), ("L", 17, "굵게"))):
            cw, ch, px = I(40), I(34), px * ui
            cv = tk.Canvas(sizes, width=cw, height=ch, bg=C["panel"], highlightthickness=0, cursor="hand2")
            cv.create_oval(cw / 2 - px / 2, ch / 2 - px / 2, cw / 2 + px / 2, ch / 2 + px / 2, fill=C["text"], outline="")
            cv.grid(row=0, column=i, padx=1)
            cv.bind("<Button-1>", lambda e, k=key: self.set_size(k))
            tk.Label(sizes, text=lab, bg=C["panel"], fg=C["mute"], font=small).grid(row=1, column=i)
            tooltip(cv, lab)
            self.size_btns[key] = cv

        right = self.tb_right = tk.Frame(top, bg=C["panel"])
        right.grid(row=0, column=1, sticky="e", padx=10, pady=6)
        self._tb_wrapped = False
        top.bind("<Configure>", self._fit_toolbar)
        for icon, text, tip, cmd in (("undo", "취소" if cc.LANG == "ko" else cc.tr("되돌리기"), "실행 취소 (Ctrl+Z)", self.undo), ("redo", "다시", "다시 실행 (Ctrl+Y)", self.redo_)):
            b = FlatButton(right, text=text, icon=ic.get(icon, I(24), C["text"]), bg=C["panel"], command=cmd, padx=8, pady=5,
                           compound="top", font=small)
            b.pack(side="left")
            tooltip(b, tip)
        tk.Frame(right, bg=C["line"], width=1, height=48).pack(side="left", padx=8)
        for icon, text, tip, cmd in (("ocr", "글자 복사", "이미지 속 글자를 텍스트로 복사 (OCR)", self.ocr),
                                     ("pin", "화면 고정", "화면 맨 위에 띄워 두기", self.pin), ("save", "저장", "파일로 저장 (Ctrl+S)", self.save)):
            b = FlatButton(right, text=text, icon=ic.get(icon, I(24), C["text"]), command=cmd, padx=10, pady=5,
                           compound="top", font=small)
            b.pack(side="left", padx=2)
            tooltip(b, tip)
        b = FlatButton(right, text="복사하기", icon=ic.get("copy", I(24), "#ffffff"), bg=C["acc"], hover=C["acc_h"],
                       command=self.copy, padx=14, pady=5, font=(FONT_FAMILY, 9, "bold"), compound="top")
        b.pack(side="left", padx=(6, 0))
        tooltip(b, "클립보드에 복사 (Ctrl+C) → 카톡·메일에 Ctrl+V")

        self.tabbar = tk.Frame(self, bg=C["bg"], height=36)
        self.tabbar.pack(fill="x")
        self.canvas = tk.Canvas(self, bg=C["canvas"], highlightthickness=0, bd=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.status = tk.Frame(self, bg=C["panel"], height=28)
        self.status.pack(fill="x")
        self.st_left = tk.Label(self.status, bg=C["panel"], fg=C["sub"], font=(FONT_FAMILY, 9), anchor="w")
        self.st_left.pack(side="left", padx=12, pady=4)
        self.st_right = tk.Label(self.status, bg=C["panel"], fg=C["mute"], font=(FONT_FAMILY, 9), anchor="e")
        self.st_right.pack(side="right", padx=12)

        self.canvas.bind("<Configure>", lambda e: self.render())
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.set_tool(self.tool)
        self.set_color(self.color, remember=False)
        self.set_size(self.size, remember=False)

    def _bind_keys(self):
        def guard(fn):
            def h(e):
                if isinstance(self.focus_get(), tk.Entry):
                    return
                fn()
            return h
        for key, _l, sc in self.TOOLS:
            self.bind(f"<KeyPress-{sc.lower()}>", guard(lambda k=key: self.set_tool(k)))
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo_())
        self.bind("<Control-c>", lambda e: self.copy())
        self.bind("<Control-s>", lambda e: self.save())
        self.bind("<Control-S>", lambda e: self.save_as())
        self.bind("<Control-w>", lambda e: self.close_tab(self.cur))
        self.bind("<Control-Tab>", lambda e: self.next_tab())

    def tab_names(self):
        return [d.name + (" •" if d.dirty else "") for d in self.docs]

    def draw_tabs(self):
        for w in self.tabbar.winfo_children():
            w.destroy()
        for i, d in enumerate(self.docs):
            active = d is self.cur
            bg = C["canvas"] if active else C["bg"]
            f = tk.Frame(self.tabbar, bg=bg, cursor="hand2")
            f.pack(side="left", padx=(8 if i == 0 else 0, 0), pady=(6, 0))
            if active:
                tk.Frame(f, bg=C["acc"], height=2).pack(fill="x", side="top")
            inner = tk.Frame(f, bg=bg)
            inner.pack(padx=10, pady=5)
            th = d.img.copy()
            th.thumbnail((22, 16))
            d._tabthumb = ImageTk.PhotoImage(th)
            tk.Label(inner, image=d._tabthumb, bg=bg).pack(side="left", padx=(0, 6))
            lb = tk.Label(inner, text=d.name + (" •" if d.dirty else ""), bg=bg,
                          fg=C["text"] if active else C["sub"], font=(FONT_FAMILY, 9))
            lb.pack(side="left")
            x = tk.Label(inner, image=self.app.icons.get("close", 10, C["mute"]), bg=bg, cursor="hand2", padx=4)
            x.pack(side="left", padx=(8, 0))
            x.bind("<Button-1>", lambda e, dd=d: self.close_tab(dd))
            for w in (f, inner, lb):
                w.bind("<Button-1>", lambda e, dd=d: self.switch(dd))

    # --- 문서 ---
    def add(self, img, path=None):
        d = Doc(img, path)
        self.docs.append(d)
        self.switch(d)
        self.deiconify()
        self.lift()
        self.focus_force()
        return d

    def switch(self, d):
        self.commit_text()
        self.cur = d
        self.draw_tabs()
        self.render()

    def next_tab(self):
        if len(self.docs) > 1:
            self.switch(self.docs[(self.docs.index(self.cur) + 1) % len(self.docs)])

    def close_tab(self, d):
        if not d:
            return
        if d.dirty and not messagebox.askyesno(APP, f"'{d.name}' 편집 내용이 저장되지 않았습니다. 닫을까요?", parent=self):
            return
        i = self.docs.index(d)
        self.docs.remove(d)
        if not self.docs:
            self.cur = None
            self.withdraw()
            return
        self.switch(self.docs[min(i, len(self.docs) - 1)])

    def close_window(self):
        dirty = [d for d in self.docs if d.dirty]
        if dirty and not messagebox.askyesno(APP, f"저장하지 않은 탭이 {len(dirty)}개 있습니다. 모두 닫을까요?", parent=self):
            return
        self.docs, self.cur = [], None
        self.withdraw()

    # --- 표시 ---
    def render(self):
        self.canvas.delete("all")
        d = self.cur
        if not d:
            return
        cw, ch = max(50, self.canvas.winfo_width()), max(50, self.canvas.winfo_height())
        w, h = d.img.size
        self.scale = min(1.0, (cw - 48) / w, (ch - 48) / h)
        dw, dh = max(1, int(w * self.scale)), max(1, int(h * self.scale))
        disp = d.img if self.scale == 1.0 else d.img.resize((dw, dh), Image.LANCZOS)
        self.offx, self.offy = (cw - dw) // 2, (ch - dh) // 2
        self.tkimg = ImageTk.PhotoImage(disp)
        self.canvas.create_rectangle(self.offx + 3, self.offy + 4, self.offx + dw + 3, self.offy + dh + 4,
                                     fill="#000000", outline="")
        self.canvas.create_image(self.offx, self.offy, anchor="nw", image=self.tkimg)
        self.update_status()

    def update_status(self, msg=None):
        d = self.cur
        if not d:
            return
        info = f"{d.img.width} × {d.img.height}px   ·   {int(self.scale * 100)}%"
        if d.path:
            info += f"   ·   {os.path.basename(d.path)}"
        self.st_left.config(text=msg or info)
        hints = {"pen": "드래그해서 자유롭게 그리기", "hl": "강조할 부분을 드래그", "rect": "드래그해서 사각형",
                 "ellipse": "드래그해서 원", "arrow": "시작점에서 끝점으로 드래그", "text": "클릭한 위치에 글자 입력, Enter로 완료",
                 "number": f"클릭할 때마다 번호 스탬프 ({d.counter}번 차례)", "mosaic": "가릴 부분을 드래그",
                 "blur": "흐리게 할 부분을 드래그", "crop": "남길 영역을 드래그"}
        self.st_right.config(text=hints.get(self.tool, ""))

    # --- 상태 ---
    def set_tool(self, k):
        self.commit_text()
        self.tool = k
        for key, b in self.tool_btns.items():
            b.set_active(key == k)
        self.update_status()

    def set_color(self, col, remember=True):
        self.color = col
        for c, f in self.sw_btns.items():
            f.config(bg=C["text"] if c == col else C["panel"])
        if remember:
            self.app.settings["color"] = col
            save_settings(self.app.settings)

    def set_size(self, k, remember=True):
        self.size = k
        for key, cv in self.size_btns.items():
            cv.config(bg=C["surf2"] if key == k else C["panel"])
        if remember:
            self.app.settings["size"] = k
            save_settings(self.app.settings)

    def iw(self, mult=1.0):
        return max(1, int(round(SIZES[self.size] * mult / self.scale)))

    def to_img(self, x, y):
        return (x - self.offx) / self.scale, (y - self.offy) / self.scale

    def push(self):
        d = self.cur
        d.history.append((d.img.copy(), d.counter))
        if len(d.history) > 40:
            d.history.pop(0)
        d.redo.clear()
        if not d.dirty:
            d.dirty = True
            self.draw_tabs()

    # --- 그리기 이벤트 ---
    def on_press(self, e):
        if not self.cur:
            return
        self.commit_text()
        self.start = (e.x, e.y)
        self.points = [(e.x, e.y)]
        if self.tool == "text":
            self.begin_text(e.x, e.y)
            self.start = None
        elif self.tool == "number":
            self.push()
            r = (11 + SIZES[self.size] * 2.2) / self.scale
            stamp(self.cur.img, self.to_img(e.x, e.y), self.cur.counter, self.color, r)
            self.cur.counter += 1
            self.start = None
            self.render()

    def on_drag(self, e):
        if not self.start:
            return
        t, cw = self.tool, SIZES[self.size]
        if t in ("pen", "hl"):
            lx, ly = self.points[-1]
            self.points.append((e.x, e.y))
            kw = dict(fill=self.color, width=cw if t == "pen" else cw * 4, capstyle="round", tags="pv")
            if t == "hl":
                kw["stipple"] = "gray50"
            self.canvas.create_line(lx, ly, e.x, e.y, **kw)
            return
        self.canvas.delete("pv")
        x0, y0 = self.start
        if t == "rect":
            self.canvas.create_rectangle(x0, y0, e.x, e.y, outline=self.color, width=cw, tags="pv")
        elif t == "ellipse":
            self.canvas.create_oval(x0, y0, e.x, e.y, outline=self.color, width=cw, tags="pv")
        elif t == "arrow":
            self.canvas.create_line(x0, y0, e.x, e.y, fill=self.color, width=cw, arrow="last",
                                    arrowshape=(max(14, cw * 4), max(14, cw * 4), max(6, cw * 2)), tags="pv")
        elif t in ("mosaic", "blur"):
            self.canvas.create_rectangle(x0, y0, e.x, e.y, outline="#ffffff", dash=(4, 3), tags="pv")
        elif t == "crop":
            self.canvas.create_rectangle(x0, y0, e.x, e.y, outline=C["acc"], dash=(6, 3), width=2, tags="pv")

    def on_release(self, e):
        if not self.start or not self.cur:
            return
        d, t = self.cur, self.tool
        s, en = self.to_img(*self.start), self.to_img(e.x, e.y)
        W, H = d.img.size
        self.canvas.delete("pv")
        self.start = None
        moved = abs(en[0] - s[0]) + abs(en[1] - s[1]) > 3 / self.scale
        if t in ("pen", "hl"):
            pts = [self.to_img(*p) for p in self.points]
            self.push()
            if t == "pen":
                w = self.iw()
                dr = ImageDraw.Draw(d.img)
                if len(pts) > 1:
                    dr.line(pts, fill=self.color, width=w, joint="curve")
                for x, y in (pts[0], pts[-1]):
                    dr.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=self.color)
            else:
                d.img = highlight(d.img, pts, self.color, self.iw(4))
        elif not moved:
            return
        elif t in ("rect", "ellipse"):
            self.push()
            dr = ImageDraw.Draw(d.img)
            box = norm_box(s, en, W, H)
            (dr.rectangle if t == "rect" else dr.ellipse)(box, outline=self.color, width=self.iw())
        elif t == "arrow":
            self.push()
            draw_arrow(d.img, s, en, self.color, self.iw())
        elif t == "mosaic":
            self.push()
            pixelate(d.img, norm_box(s, en, W, H), max(8, self.iw(2.5)))
        elif t == "blur":
            self.push()
            blur(d.img, norm_box(s, en, W, H), max(6, self.iw(2)))
        elif t == "crop":
            box = norm_box(s, en, W, H)
            if box[2] - box[0] < 5 or box[3] - box[1] < 5:
                return
            self.push()
            d.img = d.img.crop(box)
        self.render()

    # --- 텍스트 (그 자리에서 입력) ---
    def begin_text(self, x, y):
        size = int(14 + SIZES[self.size] * 2.6)
        fg = self.color
        self.entry = tk.Entry(self.canvas, font=(FONT_FAMILY, size, "bold"), fg=fg, bg="#1e2026",
                              insertbackground=fg, bd=0, highlightthickness=1, highlightcolor=C["acc"],
                              highlightbackground=C["acc"], width=16)
        self._entry_win = self.canvas.create_window(x, y, anchor="nw", window=self.entry)
        self._entry_pos = (x, y, size)
        self.entry.focus_set()
        self.entry.bind("<Return>", lambda e: self.commit_text())
        self.entry.bind("<Escape>", lambda e: self.commit_text(cancel=True))

    def commit_text(self, cancel=False):
        if not self.entry:
            return
        text = self.entry.get().strip()
        x, y, size = self._entry_pos
        self.canvas.delete(self._entry_win)
        self.entry.destroy()
        self.entry = None
        self.focus_set()
        if cancel or not text or not self.cur:
            return
        self.push()
        px = max(10, int(round(size * 1.33 / self.scale)))
        ix, iy = self.to_img(x + 2, y + 2)
        dr = ImageDraw.Draw(self.cur.img)
        outline = "#ffffff" if self.color.lower() == "#111111" else "#111111"
        dr.text((ix, iy), text, fill=self.color, font=get_font(px), stroke_width=max(1, px // 14),
                stroke_fill=outline)
        self.render()

    # --- 동작 ---
    def undo(self):
        d = self.cur
        if not d or not d.history:
            return
        d.redo.append((d.img.copy(), d.counter))
        d.img, d.counter = d.history.pop()
        d.dirty = True
        self.draw_tabs()
        self.render()

    def redo_(self):
        d = self.cur
        if not d or not d.redo:
            return
        d.history.append((d.img.copy(), d.counter))
        d.img, d.counter = d.redo.pop()
        self.render()

    def copy(self):
        if self.cur:
            self.commit_text()
            self.app.copy(self.cur.img)
            self.update_status("클립보드에 복사했습니다 — Ctrl+V로 붙여넣으세요")

    def _fit_toolbar(self, _e=None):
        """창이 좁거나 화면 배율이 크면 오른쪽 버튼 묶음을 둘째 줄로 내린다 (겹침 방지)."""
        try:
            need = self.tb_left.winfo_reqwidth() + self.tb_right.winfo_reqwidth() + 48
            wrap = self.top_bar.winfo_width() < need
        except tk.TclError:
            return
        if wrap == self._tb_wrapped:
            return
        self._tb_wrapped = wrap
        if wrap:
            self.tb_right.grid_configure(row=1, column=0, columnspan=2, sticky="e", pady=(0, 6))
        else:
            self.tb_right.grid_configure(row=0, column=1, columnspan=1, sticky="e", pady=6)

    def ocr(self):
        if self.cur:
            self.commit_text()
            self.app.do_ocr(self.cur.img.copy())

    def pin(self):
        if self.cur:
            self.commit_text()
            PinWindow(self.app, self.cur.img.copy())

    def save(self):
        d = self.cur
        if not d:
            return
        self.commit_text()
        if not d.path:
            d.path = self.app.new_path()
        self._write(d, d.path)

    def save_as(self):
        d = self.cur
        if not d:
            return
        p = filedialog.asksaveasfilename(parent=self, defaultextension=".png",
                                         initialdir=self.app.settings["save_dir"],
                                         initialfile=os.path.basename(d.path) if d.path else self.app.new_filename(),
                                         filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg;*.jpeg")])
        if p:
            d.path = p
            self._write(d, p)

    def _write(self, d, p):
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            d.img.save(p, quality=92) if p.lower().endswith((".jpg", ".jpeg")) else d.img.save(p)
            d.dirty = False
            d.name = os.path.basename(p)
            self.draw_tabs()
            self.update_status(f"저장했습니다 — {p}")
            self.app.refresh_recent()
        except Exception as ex:
            messagebox.showerror(APP, f"저장 실패: {ex}", parent=self)


# ---------------------------------------------------------------------------
# 설정 창
# ---------------------------------------------------------------------------
class HotkeyField(tk.Label):
    def __init__(self, master, value):
        super().__init__(master, text=value or "없음", bg=C["surf"], fg=C["text"], font=(FONT_FAMILY, 10),
                         width=18, padx=10, pady=6, cursor="hand2", anchor="w")
        self.value = value
        self.bind("<Button-1>", self.listen)

    def listen(self, _e=None):
        try:
            self.winfo_toplevel().app.hotkeys.pause()   # 녹화 중에는 기존 단축키가 키를 가로채지 않게
        except Exception:
            pass
        self.config(text="키 조합을 누르세요…", fg=C["acc"], bg=C["surf2"])
        self.focus_set()
        self.bind("<KeyPress>", self.on_key)
        self.bind("<FocusOut>", lambda e: self.stop())

    def on_key(self, e):
        if e.keysym == "Escape":
            self.stop()
            return "break"
        if e.keysym in ("BackSpace", "Delete"):
            self.value = ""
            self.stop()
            return "break"
        hk = hotkey_from_event(e)
        if hk:
            self.value = hk
            self.stop()
        return "break"

    def clear(self):
        self.value = ""
        self.stop()

    def stop(self):
        try:
            self.winfo_toplevel().app.hotkeys.resume()
        except Exception:
            pass
        self.unbind("<KeyPress>")
        self.config(text=self.value or "없음", fg=C["text"], bg=C["surf"])


class SettingsWindow(tk.Toplevel):
    LABELS = {"region": "영역 / 창 캡처", "full": "전체 화면", "active": "활성 창", "repeat": "마지막 영역 다시",
              "ocr": "글자 복사 (OCR)", "scroll": "스크롤 캡처", "gif": "GIF 녹화"}

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        s = app.settings
        self.title(f"{APP} 설정")
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        self.transient(app.root)
        pad = dict(padx=24)

        def section(t):
            tk.Label(self, text=t, bg=C["bg"], fg=C["sub"], font=(FONT_FAMILY, 9, "bold")).pack(anchor="w", pady=(18, 6), **pad)

        tk.Label(self, text="설정", bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 15, "bold")).pack(anchor="w", pady=(20, 0), **pad)
        section("단축키  ·  칸을 클릭한 뒤 원하는 키 조합을 누르세요")
        grid = tk.Frame(self, bg=C["bg"])
        grid.pack(fill="x", **pad)
        self.fields = {}
        for i, (k, lab) in enumerate(self.LABELS.items()):
            tk.Label(grid, text=lab, bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 10), width=16, anchor="w").grid(row=i, column=0, sticky="w", pady=3)
            f = HotkeyField(grid, s["hotkeys"].get(k, ""))
            f.grid(row=i, column=1, sticky="w", pady=3)
            off = FlatButton(grid, text="끄기", command=lambda f=f: f.clear(), font=(FONT_FAMILY, 9), padx=10, pady=4)
            off.grid(row=i, column=2, sticky="w", padx=(6, 0))
            self.fields[k] = f
        hint = tk.Frame(self, bg=C["bg"])
        hint.pack(fill="x", pady=(6, 0), **pad)
        tk.Label(hint, text="예) Ctrl+Shift+A, Ctrl+Alt+S, PrtSc, F9  ·  크롬·카톡 단축키와 겹치지 않게 고르면 좋아요",
                 bg=C["bg"], fg=C["mute"], font=(FONT_FAMILY, 8)).pack(side="left")
        FlatButton(hint, text="기본값으로", command=self.reset_hotkeys, font=(FONT_FAMILY, 8), padx=8, pady=3).pack(side="right")

        section("전체 화면 · 활성 창 캡처 후")
        self.after_var = tk.StringVar(value=s.get("after_action", "editor"))
        for val, lab in (("editor", "편집기 열기"), ("copy", "클립보드에 복사만"), ("copy_save", "복사하고 파일로 저장")):
            tk.Radiobutton(self, text=lab, value=val, variable=self.after_var, bg=C["bg"], fg=C["text"],
                           selectcolor=C["surf"], activebackground=C["bg"], activeforeground=C["text"],
                           font=(FONT_FAMILY, 10), bd=0, highlightthickness=0).pack(anchor="w", **pad)

        section("저장")
        self.always = tk.BooleanVar(value=s.get("always_save", True))
        tk.Checkbutton(self, text="모든 캡처를 폴더에 자동 기록 (최근 캡처 목록에 표시)", variable=self.always,
                       bg=C["bg"], fg=C["text"], selectcolor=C["surf"], activebackground=C["bg"],
                       activeforeground=C["text"], font=(FONT_FAMILY, 10), bd=0, highlightthickness=0).pack(anchor="w", **pad)
        row = tk.Frame(self, bg=C["bg"])
        row.pack(fill="x", pady=(6, 0), **pad)
        self.dir_var = tk.StringVar(value=s["save_dir"])
        tk.Label(row, textvariable=self.dir_var, bg=C["surf"], fg=C["sub"], font=(FONT_FAMILY, 9), width=44,
                 anchor="w", padx=10, pady=6).pack(side="left")
        FlatButton(row, text="변경", command=self.pick_dir, font=(FONT_FAMILY, 9), padx=12).pack(side="left", padx=6)
        fmt = tk.Frame(self, bg=C["bg"])
        fmt.pack(fill="x", pady=(8, 0), **pad)
        tk.Label(fmt, text="파일 형식", bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 10)).pack(side="left", padx=(0, 12))
        self.fmt = tk.StringVar(value=s.get("format", "png"))
        for v in ("png", "jpg"):
            tk.Radiobutton(fmt, text=v.upper(), value=v, variable=self.fmt, bg=C["bg"], fg=C["text"],
                           selectcolor=C["surf"], activebackground=C["bg"], font=(FONT_FAMILY, 10), bd=0,
                           highlightthickness=0).pack(side="left", padx=(0, 10))

        section("기타")
        self.auto = tk.BooleanVar(value=s.get("autostart", False))
        tk.Checkbutton(self, text="Windows 시작 시 자동 실행 (트레이에서 대기)", variable=self.auto, bg=C["bg"],
                       fg=C["text"], selectcolor=C["surf"], activebackground=C["bg"], activeforeground=C["text"],
                       font=(FONT_FAMILY, 10), bd=0, highlightthickness=0).pack(anchor="w", **pad)
        self.tele = tk.BooleanVar(value=s.get("telemetry", True))
        tk.Checkbutton(self, text="익명 사용 통계 보내기 (설치 수 · 버전만, 이미지나 글자는 보내지 않음)", variable=self.tele,
                       bg=C["bg"], fg=C["text"], selectcolor=C["surf"], activebackground=C["bg"], activeforeground=C["text"],
                       font=(FONT_FAMILY, 10), bd=0, highlightthickness=0).pack(anchor="w", **pad)
        cc.i18n.lang_row(self, bg=C["bg"], fg=C["text"], sub=C["sub"], font=(FONT_FAMILY, 10)).pack(anchor="w", pady=(8, 0), **pad)
        tk.Label(self, text="캡처한 이미지는 이 PC 밖으로 전송되지 않습니다.", bg=C["bg"], fg=C["mute"],
                 font=(FONT_FAMILY, 9)).pack(anchor="w", pady=(10, 0), **pad)

        btns = tk.Frame(self, bg=C["bg"])
        btns.pack(fill="x", pady=22, **pad)
        FlatButton(btns, text="저장", bg=C["acc"], hover=C["acc_h"], command=self.apply,
                   font=(FONT_FAMILY, 10, "bold"), padx=22, pady=7).pack(side="right")
        FlatButton(btns, text="취소", command=self.destroy, font=(FONT_FAMILY, 10), padx=18, pady=7).pack(side="right", padx=8)
        tk.Label(btns, text=f"{APP} {VERSION}  ·  {BRAND}", bg=C["bg"], fg=C["mute"], font=(FONT_FAMILY, 8)).pack(side="left")
        self.update_idletasks()
        x = app.root.winfo_rootx() + 30
        y = app.root.winfo_rooty() + 30
        self.geometry(f"+{x}+{y}")

    def reset_hotkeys(self):
        for k, f in self.fields.items():
            f.value = DEFAULTS["hotkeys"].get(k, "")
            f.stop()

    def pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.dir_var.get(), parent=self)
        if d:
            self.dir_var.set(os.path.normpath(d))

    def apply(self):
        s = self.app.settings
        hks = {k: f.value for k, f in self.fields.items()}
        seen = {}
        for k, v in hks.items():
            if v and v in seen:
                messagebox.showwarning(APP, f"'{v}' 단축키가 '{self.LABELS[seen[v]]}'와 '{self.LABELS[k]}'에 겹쳐요.\n하나를 다른 키로 바꿔 주세요.", parent=self)
                return
            if v:
                seen[v] = k
        s["hotkeys"] = hks
        s["after_action"] = self.after_var.get()
        s["always_save"] = bool(self.always.get())
        s["save_dir"] = self.dir_var.get()
        s["format"] = self.fmt.get()
        s["telemetry"] = bool(self.tele.get())
        if bool(self.auto.get()) != s.get("autostart"):
            try:
                set_autostart(bool(self.auto.get()))
                s["autostart"] = bool(self.auto.get())
            except Exception as ex:
                messagebox.showerror(APP, f"자동 실행 설정 실패: {ex}", parent=self)
        save_settings(s)
        self.app.hotkeys.update(s["hotkeys"])
        self.app.refresh_home()
        self.destroy()


# ---------------------------------------------------------------------------
# v3 도구: 기본 배너 · 글자 복사 창 · 스크롤 캡처 · GIF 녹화
# ---------------------------------------------------------------------------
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

    {"id": "mymyme", "slot": "side", "title": "나를 알아가는 지도, 마이마이미",
     "sub": "사주 × 성향 무료 테스트 · 손금 · 관상 · 신년운세", "image": "banners/mymyme.png",
     "url": "https://mymyme.app/", "weight": 1},

    {"id": "calm", "slot": "third", "title": "혼자 멍 때리는 시간, 칼렛멍",
     "sub": "불멍·싱잉볼·목탁·파도·우주 · 무료 웹", "image": "banners/calm.png",
     "url": "https://caretsoft.co.kr/calm?from=app", "weight": 1},
    {"id": "phone", "slot": "third", "title": "내 휴대폰 3분 점검, 칼렛소프트",
     "sub": "보안·개인정보·용량 정리 · 무료", "image": "banners/phone.png",
     "url": "https://caretsoft.co.kr/phone?from=app", "weight": 1},
]


def grab_box(box):
    """화면 절대 좌표 box 를 캡처"""
    if IS_WIN:
        return ImageGrab.grab(bbox=box, all_screens=True).convert("RGB")
    return ImageGrab.grab(bbox=box).convert("RGB")


def esc_pressed():
    return bool(IS_WIN and (user32.GetAsyncKeyState(0x1B) & 0x8000))


class OcrWindow(tk.Toplevel):
    """읽은 글자를 보여 주고 고칠 수 있는 작은 창 (이미 클립보드에 복사된 상태)"""

    def __init__(self, app, img, text):
        super().__init__(app.root)
        self.app = app
        self.title("글자 복사")
        self.configure(bg=C["bg"])
        self.attributes("-topmost", True)
        try:
            self.iconphoto(False, ImageTk.PhotoImage(brand_mark(32)))
        except Exception:
            pass
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(head, image=app.icons.get("check", 14, C["acc"]), bg=C["bg"]).pack(side="left")
        n = len(text.splitlines())
        tk.Label(head, text=f"글자 {n}줄을 복사했어요", bg=C["bg"], fg=C["text"],
                 font=(FONT_FAMILY, 11, "bold")).pack(side="left", padx=6)
        tk.Label(head, text="고친 뒤 다시 복사할 수 있어요", bg=C["bg"], fg=C["mute"],
                 font=(FONT_FAMILY, 8)).pack(side="right")
        body = tk.Frame(self, bg=C["line"])
        body.pack(fill="both", expand=True, padx=16)
        self.txt = tk.Text(body, width=54, height=min(16, max(5, n + 1)), bg=C["surf"], fg=C["text"],
                           insertbackground=C["text"], relief="flat", font=(FONT_FAMILY, 10), wrap="word",
                           padx=10, pady=8, selectbackground=C["acc_d"])
        self.txt.pack(fill="both", expand=True, padx=1, pady=1)
        self.txt.insert("1.0", text)
        btns = tk.Frame(self, bg=C["bg"])
        btns.pack(fill="x", padx=16, pady=12)
        self.one = tk.BooleanVar(value=False)
        tk.Checkbutton(btns, text="한 줄로 합치기", variable=self.one, command=self.join_lines, bg=C["bg"],
                       fg=C["sub"], selectcolor=C["surf"], activebackground=C["bg"], activeforeground=C["text"],
                       font=(FONT_FAMILY, 9), bd=0, highlightthickness=0).pack(side="left")
        FlatButton(btns, text="다시 복사", bg=C["acc"], hover=C["acc_h"], command=self.copy,
                   font=(FONT_FAMILY, 9, "bold"), padx=14, pady=5).pack(side="right")
        FlatButton(btns, text="닫기", command=self.destroy, font=(FONT_FAMILY, 9), padx=12,
                   pady=5).pack(side="right", padx=6)
        self._orig = text
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        l, t, r, b = work_area(app.root)
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{r - w - 18}+{b - h - 18}")
        self.lift()
        self.focus_force()

    def join_lines(self):
        cur = self.txt.get("1.0", "end-1c")
        new = " ".join(x.strip() for x in cur.splitlines() if x.strip()) if self.one.get() else self._orig
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", new)
        self.copy(quiet=True)

    def copy(self, quiet=False):
        try:
            cc.copy_text(self.txt.get("1.0", "end-1c"))
            if not quiet:
                self.title("글자 복사 — 복사했어요")
                self.after(1500, lambda: self.winfo_exists() and self.title("글자 복사"))
        except Exception as ex:
            messagebox.showerror(APP, f"복사 실패: {ex}", parent=self)


def _small_gray(img, w):
    s = w / img.width
    return img.convert("L").resize((w, max(1, round(img.height * s))), Image.BILINEAR), s


def find_overlap(prev, new):
    """prev(이전 화면) 아래쪽과 new(새 화면) 위쪽이 겹치는 줄 수(원본 픽셀)를 찾는다.
    움직임이 없으면 new.height, 겹치는 부분을 못 찾으면 0."""
    h = min(prev.height, new.height)
    if ImageStat.Stat(ImageChops.difference(prev.convert("L"), new.convert("L"))).mean[0] < 0.6:
        return new.height
    sw = min(prev.width, 320)
    a, sc = _small_gray(prev, sw)
    b, _ = _small_gray(new, sw)
    cut = max(1, int(sw * 0.04))           # 오른쪽 스크롤바 · 왼쪽 가장자리 제외
    aw = sw - cut
    H = min(a.height, b.height)
    best, best_ov = None, 0
    lo = max(4, int(H * 0.08))
    for ov in range(H - 1, lo - 1, -1):     # 큰 겹침부터 (작게 스크롤된 경우 우선)
        pa = a.crop((cut, a.height - ov, aw, a.height))
        pb = b.crop((cut, 0, aw, ov))
        d = ImageStat.Stat(ImageChops.difference(pa, pb)).mean[0]
        if best is None or d < best - 0.05:
            best, best_ov = d, ov
    if best is None or best > 12:
        return 0
    # 원본 크기에서 ±오차 보정
    guess = round(best_ov / sc)
    span = int(2 / sc) + 3
    ga, gb = prev.convert("L"), new.convert("L")
    x0, x1 = int(prev.width * 0.04), int(prev.width * 0.96)
    best2, ov2 = None, guess
    for ov in range(max(1, guess - span), min(h - 1, guess + span) + 1):
        band = min(ov, 120)
        pa = ga.crop((x0, prev.height - ov, x1, prev.height - ov + band))
        pb = gb.crop((x0, 0, x1, band))
        d = ImageStat.Stat(ImageChops.difference(pa, pb)).mean[0]
        if best2 is None or d < best2:
            best2, ov2 = d, ov
    return ov2


def stitch(frames):
    """세로로 스크롤한 화면들을 한 장으로 잇는다."""
    out = frames[0]
    pieces = [frames[0]]
    total = frames[0].height
    for prev, new in zip(frames, frames[1:]):
        ov = find_overlap(prev, new)
        if ov >= new.height:
            continue
        piece = new.crop((0, ov, new.width, new.height))
        pieces.append(piece)
        total += piece.height
    out = Image.new("RGB", (frames[0].width, total), "white")
    y = 0
    for p in pieces:
        out.paste(p, (0, y))
        y += p.height
    return out


class _Hud(tk.Toplevel):
    """녹화 · 스크롤 중 영역 바깥에 뜨는 작은 막대"""

    def __init__(self, app, box, text, on_stop, on_cancel=None, rec=False):
        super().__init__(app.root)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["line"])
        body = tk.Frame(self, bg=C["panel"])
        body.pack(padx=1, pady=1)
        if rec:
            self.dot = tk.Canvas(body, width=14, height=14, bg=C["panel"], highlightthickness=0)
            self.dot.create_oval(2, 2, 12, 12, fill="#ff4d4f", outline="", tags="d")
            self.dot.pack(side="left", padx=(12, 0))
        self.lab = tk.Label(body, text=text, bg=C["panel"], fg=C["text"], font=(FONT_FAMILY, 10, "bold"), padx=10)
        self.lab.pack(side="left", pady=8)
        FlatButton(body, text="멈추고 저장" if rec else "여기까지", bg=C["acc"], hover=C["acc_h"], command=on_stop,
                   font=(FONT_FAMILY, 9, "bold"), padx=12, pady=4).pack(side="left", padx=(0, 4))
        if on_cancel:
            FlatButton(body, text="취소", command=on_cancel, font=(FONT_FAMILY, 9), padx=10, pady=4).pack(side="left", padx=(0, 8))
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        vx, vy, vw, vh = virtual_screen(app.root)
        x = max(vx + 4, min(box[2] - w, vx + vw - w - 4))
        y = box[1] - h - 10
        if y < vy + 4:
            y = box[3] + 10
        if y + h > vy + vh - 4:   # 위 · 아래 모두 공간이 없으면 영역 안 오른쪽 위 (녹화에 찍힐 수 있음)
            y = box[1] + 8
        self.geometry(f"+{int(x)}+{int(y)}")

    def set(self, text):
        try:
            self.lab.config(text=text)
        except tk.TclError:
            pass


class _Frame:
    """영역 둘레 표시 (영역 바깥에 그려서 캡처에 찍히지 않음)"""

    def __init__(self, app, box, color):
        self.wins = []
        l, t, r, b = box
        t_ = 3
        for x, y, w, h in ((l - t_, t - t_, r - l + 2 * t_, t_), (l - t_, b, r - l + 2 * t_, t_),
                           (l - t_, t, t_, b - t), (r, t, t_, b - t)):
            w_ = tk.Toplevel(app.root)
            w_.overrideredirect(True)
            w_.attributes("-topmost", True)
            w_.configure(bg=color)
            w_.geometry(f"{max(1, w)}x{max(1, h)}+{x}+{y}")
            self.wins.append(w_)

    def close(self):
        for w in self.wins:
            try:
                w.destroy()
            except tk.TclError:
                pass


class ScrollCapture:
    """영역 가운데에서 마우스 휠을 자동으로 굴리며 찍고, 겹치는 부분을 찾아 한 장으로 잇는다."""
    MAX_FRAMES, MAX_H, WAIT = 60, 30000, 380

    def __init__(self, app, box, done):
        self.app, self.box, self.done = app, box, done
        self.frames, self.stopped, self.same = [], False, 0
        self.height = 0
        self.hud = _Hud(app, box, "스크롤 캡처 준비 중…", self.stop, self.cancel)
        self.frame = _Frame(app, box, C["acc"])
        self.cancelled = False
        cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        if IS_WIN:
            user32.SetCursorPos(cx, cy)
        app.root.after(450, self.step)

    def step(self):
        if self.stopped:
            return
        if esc_pressed():
            self.stop()
            return
        try:
            img = grab_box(self.box)
        except Exception:
            self.stop()
            return
        if self.frames:
            ov = find_overlap(self.frames[-1], img)
            if ov >= img.height:
                self.same += 1
                if self.same >= 2:   # 더 내려가지 않음 → 끝
                    self.stop()
                    return
            else:
                self.same = 0
                self.frames.append(img)
                self.height += img.height - ov
        else:
            self.frames.append(img)
            self.height = img.height
        self.hud.set(f"스크롤 캡처 중  ·  {len(self.frames)}장 · {self.height:,}px   (Esc 멈춤)")
        if len(self.frames) >= self.MAX_FRAMES or self.height >= self.MAX_H:
            self.stop()
            return
        if IS_WIN:
            cx, cy = (self.box[0] + self.box[2]) // 2, (self.box[1] + self.box[3]) // 2
            user32.SetCursorPos(cx, cy)
            notches = max(1, min(5, (self.box[3] - self.box[1]) // 260))
            user32.mouse_event(0x0800, 0, 0, -120 * notches, 0)
        self.app.root.after(self.WAIT, self.step)

    def cancel(self):
        self.cancelled = True
        self.stop()

    def stop(self):
        if self.stopped:
            return
        self.stopped = True
        self.hud.destroy()
        self.frame.close()
        self.done()
        if self.cancelled or not self.frames:
            return
        img = stitch(self.frames) if len(self.frames) > 1 else self.frames[0]
        self.app.handle(img, "editor")
        Toast(self.app, "스크롤 캡처 완료", f"{img.width} × {img.height}  ·  {len(self.frames)}장을 이었어요", img)
        cc.ping(APP, VERSION, self.app.settings.get("telemetry", True), event="scroll")


class GifRecorder:
    """영역을 초당 N장 찍어 GIF로 저장. 바뀌지 않은 장면은 합쳐 용량을 줄인다."""

    def __init__(self, app, box, done):
        self.app, self.box, self.done = app, box, done
        st = app.settings
        self.fps = max(4, min(20, int(st.get("gif_fps", 10))))
        self.max_sec = max(5, min(120, int(st.get("gif_max_sec", 30))))
        w, h = box[2] - box[0], box[3] - box[1]
        self.scale = min(1.0, 960 / max(1, w))   # 너무 크면 줄여서 저장
        self.frames, self.durations = [], []
        self.stopped = self.cancelled = False
        self.last_bytes, self.last_t = None, None
        self.countdown = 3
        self.hud = _Hud(app, box, "3초 뒤 녹화 시작", self.stop, self.cancel, rec=True)
        self.frame = _Frame(app, box, "#ff4d4f")
        self.app.root.after(1000, self.tick_countdown)

    def tick_countdown(self):
        if self.stopped:
            return
        self.countdown -= 1
        if self.countdown > 0:
            self.hud.set(f"{self.countdown}초 뒤 녹화 시작")
            self.app.root.after(1000, self.tick_countdown)
            return
        import time
        self.t0 = time.time()
        self.next_t = self.t0
        self.capture()

    def capture(self):
        import time
        if self.stopped:
            return
        if esc_pressed():
            self.stop()
            return
        now = time.time()
        try:
            img = grab_box(self.box)
            if self.scale < 1:
                img = img.resize((max(1, int(img.width * self.scale)), max(1, int(img.height * self.scale))), Image.BILINEAR)
            p = img.quantize(colors=256, method=Image.Quantize.FASTOCTREE if hasattr(Image, "Quantize") else 2)
            raw = p.tobytes()
            if self.frames and raw == self.last_bytes:
                pass  # 같은 장면: 직전 장면 시간만 늘린다
            else:
                if self.frames:
                    self.durations.append(max(20, int((now - self.last_t) * 1000)))
                self.frames.append(p)
                self.last_bytes, self.last_t = raw, now
        except Exception:
            self.stop()
            return
        el = now - self.t0
        self.hud.set(f"녹화 중  {int(el) // 60:02d}:{int(el) % 60:02d}  ·  최대 {self.max_sec}초  (Esc 멈춤)")
        try:
            self.hud.dot.itemconfig("d", state="normal" if int(el * 2) % 2 == 0 else "hidden")
        except Exception:
            pass
        if el >= self.max_sec:
            self.stop()
            return
        self.next_t += 1.0 / self.fps
        delay = max(1, int((self.next_t - time.time()) * 1000))
        self.app.root.after(delay, self.capture)

    def cancel(self):
        self.cancelled = True
        self.stop()

    def stop(self):
        import time
        if self.stopped:
            return
        self.stopped = True
        if self.frames:
            self.durations.append(max(20, int((time.time() - self.last_t) * 1000)))
        self.hud.destroy()
        self.frame.close()
        self.done()
        if self.cancelled or not self.frames:
            return
        Toast(self.app, "GIF 만드는 중…", f"{len(self.frames)}장면", ms=60000)
        frames, durs = self.frames, self.durations
        app = self.app

        def work():
            try:
                os.makedirs(app.settings["save_dir"], exist_ok=True)
                name = datetime.datetime.now().strftime(cc.tr("녹화_%Y%m%d_%H%M%S.gif"))
                path = os.path.join(app.settings["save_dir"], name)
                frames[0].save(path, save_all=True, append_images=frames[1:], duration=durs, loop=0,
                               optimize=False, disposal=1)
                app.q.put(("gif_done", (path, None)))
            except Exception as ex:
                app.q.put(("gif_done", (None, str(ex))))
        threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------------------
# 메인 (홈)
# ---------------------------------------------------------------------------
class App:
    def __init__(self, start_hidden=False, demo=False):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP)
        self.root.configure(bg=C["bg"])
        self.root.resizable(False, False)
        self.settings = load_settings()
        self.icons = Icons()
        self.q = queue.Queue()
        self.editor = None
        self.pins, self.toast, self.tray = [], None, None
        self.busy, self.hidden, self.last_box = False, [], None
        self.demo = demo
        self.remote = cc.Remote(APP, VERSION, on_change=lambda: self.q.put(("remote", None)),
                                builtin_banners=BUILTIN_BANNERS)
        self.banner = None
        try:
            self.root.iconphoto(True, ImageTk.PhotoImage(brand_mark(64)))
        except Exception:
            pass
        self.build_home()
        self.hotkeys = HotkeyManager(self.q)
        if not demo:
            self.hotkeys.start(self.settings["hotkeys"])
            self.start_tray()
            self.remote.start()
            cc.ping(APP, VERSION, self.settings.get("telemetry", True))
        self.root.protocol("WM_DELETE_WINDOW", self.hide_home)
        self.root.after(100, self.poll)
        if not start_hidden:
            self.show_home()

    # --- 홈 화면 ---
    def build_home(self):
        r, ic = self.root, self.icons
        for w in r.winfo_children():
            w.destroy()
        wrap = tk.Frame(r, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=20, pady=18)

        head = tk.Frame(wrap, bg=C["bg"])
        head.pack(fill="x")
        self._mark = ImageTk.PhotoImage(brand_mark(30))
        tk.Label(head, image=self._mark, bg=C["bg"]).pack(side="left")
        tt = tk.Frame(head, bg=C["bg"])
        tt.pack(side="left", padx=10)
        nm = tk.Frame(tt, bg=C["bg"])  # 영문 이름 + 한글 이름
        nm.pack(anchor="w")
        tk.Label(nm, text=APP, bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 13, "bold")).pack(side="left")
        tk.Label(tt, text=f"{APP_KO if cc.LANG == 'ko' else 'Screen capture' if cc.LANG == 'en' else '画面キャプチャ'} · by {BRAND}", bg=C["bg"], fg=C["sub"], font=(FONT_FAMILY, 9)).pack(anchor="w")
        g = FlatButton(head, icon=ic.get("gear", 18, C["sub"]), bg=C["bg"], hover=C["surf"],
                       command=lambda: SettingsWindow(self), padx=6, pady=6)
        g.pack(side="right")
        tooltip(g, "설정")
        kb = FlatButton(head, text=cc.trs("단축키 바꾸기"), icon=ic.get("keyboard", 16, C["sub"]), bg=C["bg"], hover=C["surf"],
                        fg=C["sub"], command=lambda: SettingsWindow(self), padx=8, pady=6, font=(FONT_FAMILY, 9))
        kb.pack(side="right", padx=(0, 4))
        tooltip(kb, "모든 단축키를 원하는 키로 바꿀 수 있어요")

        hk = self.settings["hotkeys"]
        big = tk.Frame(wrap, bg=C["acc"], cursor="hand2")
        big.pack(fill="x", pady=(18, 8))
        inner = tk.Frame(big, bg=C["acc"])
        inner.pack(fill="x", padx=16, pady=14)
        a = tk.Label(inner, image=ic.get("region", 26, "#ffffff"), bg=C["acc"])
        a.pack(side="left")
        tx = tk.Frame(inner, bg=C["acc"])
        tx.pack(side="left", padx=12)
        l1 = tk.Label(tx, text=cc.trs("영역 · 창 캡처"), bg=C["acc"], fg="white", font=(FONT_FAMILY, 12, "bold"))
        l1.pack(anchor="w")
        l2 = tk.Label(tx, text=cc.trs("드래그로 영역, 클릭으로 창"), bg=C["acc"], fg="#d9fff1", font=(FONT_FAMILY, 9))
        l2.pack(anchor="w")
        l3 = tk.Label(inner, text=hk.get("region", ""), bg=C["acc_d"], fg="white", font=(FONT_FAMILY, 9, "bold"),
                      padx=8, pady=3)
        l3.pack(side="right")
        for w in (big, inner, a, tx, l1, l2, l3):
            w.bind("<Button-1>", lambda e: self.start_capture("region"))
            w.bind("<Enter>", lambda e: [x.config(bg=C["acc_h"]) for x in (big, inner, a, tx, l1, l2)])
            w.bind("<Leave>", lambda e: [x.config(bg=C["acc"]) for x in (big, inner, a, tx, l1, l2)])

        row = tk.Frame(wrap, bg=C["bg"])
        row.pack(fill="x")
        cards = [("full", "전체 화면", hk.get("full", ""), lambda: self.start_capture("full")),
                 ("window", "활성 창", "3초 안에 클릭", lambda: self.delayed("active", 3)),
                 ("timer", "3초 후", "메뉴 캡처용", lambda: self.delayed("region", 3)),
                 ("repeat", "다시 캡처", hk.get("repeat", ""), lambda: self.start_capture("repeat"))]
        for i, (icon, title, sub, cmd) in enumerate(cards):
            card = tk.Frame(row, bg=C["surf"], cursor="hand2")
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            row.grid_columnconfigure(i, weight=1, uniform="c")
            parts = [card]
            ii = tk.Label(card, image=ic.get(icon, 22, C["text"]), bg=C["surf"])
            ii.pack(pady=(12, 4))
            t1 = tk.Label(card, text=cc.trs(title), bg=C["surf"], fg=C["text"], font=(FONT_FAMILY, 9, "bold"))
            t1.pack()
            t2 = tk.Label(card, text=cc.trs(sub), bg=C["surf"], fg=C["mute"], font=(FONT_FAMILY, 7))
            t2.pack(pady=(1, 10))
            parts += [ii, t1, t2]
            for w in parts:
                w.bind("<Button-1>", lambda e, c=cmd: c())
                w.bind("<Enter>", lambda e, p=parts: [x.config(bg=C["surf2"]) for x in p])
                w.bind("<Leave>", lambda e, p=parts: [x.config(bg=C["surf"]) for x in p])

        row2 = tk.Frame(wrap, bg=C["bg"])
        row2.pack(fill="x", pady=(6, 0))
        tools = [("ocr", "글자 복사", hk.get("ocr") or "화면 속 글자 → 텍스트", lambda: self.start_capture("ocr")),
                 ("scroll", "스크롤 캡처", hk.get("scroll") or "긴 페이지를 한 장으로", lambda: self.start_capture("scroll")),
                 ("gif", "GIF 녹화", hk.get("gif") or "움직이는 사용법", lambda: self.start_capture("gif"))]
        for i, (icon, title, sub, cmd) in enumerate(tools):
            card = tk.Frame(row2, bg=C["surf"], cursor="hand2")
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            row2.grid_columnconfigure(i, weight=1, uniform="t")
            inner2 = tk.Frame(card, bg=C["surf"])
            inner2.pack(fill="x", padx=10, pady=9)
            ii = tk.Label(inner2, image=ic.get(icon, 20, C["acc"]), bg=C["surf"])
            ii.pack(side="left")
            tx2 = tk.Frame(inner2, bg=C["surf"])
            tx2.pack(side="left", padx=(8, 0))
            t1 = tk.Label(tx2, text=cc.trs(title), bg=C["surf"], fg=C["text"], font=(FONT_FAMILY, 9, "bold"))
            t1.pack(anchor="w")
            t2 = tk.Label(tx2, text=cc.trs(sub), bg=C["surf"], fg=C["mute"], font=(FONT_FAMILY, 7))
            t2.pack(anchor="w")
            parts = [card, inner2, ii, tx2, t1, t2]
            for w in parts:
                w.bind("<Button-1>", lambda e, c=cmd: c())
                w.bind("<Enter>", lambda e, p=parts: [x.config(bg=C["surf2"]) for x in p])
                w.bind("<Leave>", lambda e, p=parts: [x.config(bg=C["surf"]) for x in p])

        upd = self.remote.update_info()
        if upd:
            ub = tk.Frame(wrap, bg="#1d3a31", cursor="hand2")
            ub.pack(fill="x", pady=(14, 0))
            ul = tk.Label(ub, text=cc.tr(f"새 버전 {upd['latest']}이 나왔어요") + (f"  ·  {upd['notes']}" if upd.get('notes') else ""),
                          bg="#1d3a31", fg="#bdf5df", font=(FONT_FAMILY, 9), anchor="w", padx=12, pady=8)
            ul.pack(side="left", fill="x", expand=True)
            self.upd_btn = tk.Label(ub, text="업데이트", bg=C["acc"], fg="white", font=(FONT_FAMILY, 9, "bold"),
                                    padx=12, pady=4, cursor="hand2")
            self.upd_btn.pack(side="right", padx=8)
            for w in (ub, ul, self.upd_btn):
                w.bind("<Button-1>", lambda e, u=upd: self.start_update(u))
        note = self.remote.notice()
        if note:
            nl = tk.Label(wrap, text=cc.tr("공지  ") + note["text"], bg=C["bg"], fg=C["sub"], font=(FONT_FAMILY, 8),
                          anchor="w", cursor="hand2" if note.get("url") else "")
            nl.pack(fill="x", pady=(10, 0))
            if note.get("url") and cc.host_allowed(note["url"]):
                nl.bind("<Button-1>", lambda e, u=note["url"]: webbrowser.open(u))

        rh = tk.Frame(wrap, bg=C["bg"])
        rh.pack(fill="x", pady=(20, 8))
        tk.Label(rh, text="최근 캡처", bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 10, "bold")).pack(side="left")
        lk = tk.Label(rh, text="폴더 열기", bg=C["bg"], fg=C["acc"], font=(FONT_FAMILY, 9), cursor="hand2")
        lk.pack(side="right")
        lk.bind("<Button-1>", lambda e: self.open_folder())
        self.recent = tk.Frame(wrap, bg=C["bg"])
        self.recent.pack(fill="x")
        self.refresh_recent()

        # 칼렛 배너 (원격 설정으로 교체 · 기간 · 비율 조정)
        self.banner_box = tk.Frame(wrap, bg=C["bg"])
        self.banner_box.pack(fill="x", pady=(18, 0))
        self.show_banner()

        self.home_status = tk.Label(wrap, text="", bg=C["bg"], fg=C["mute"], font=(FONT_FAMILY, 8), anchor="w")
        self.home_status.pack(fill="x", pady=(12, 0))
        self.set_home_status()

    def show_banner(self, rotate=False):
        box = getattr(self, "banner_box", None)
        if not box or not box.winfo_exists():
            return
        for w in box.winfo_children():
            w.destroy()
        if cc.LANG != "ko":  # 해외 언어: 한국 광고 대신 칼렛소프트 해당 언어 홈 한 줄
            url = f"https://caretsoft.co.kr/{cc.LANG}/?from=app"
            lb = tk.Label(box, text={"en": "caretsoft · More free Windows tools  →", "ja": "caretsoft · 無料Windowsソフト  →"}[cc.LANG],
                          bg=C["bg"], fg=C["sub"], cursor="hand2", font=(FONT_FAMILY, 9))
            lb.pack(anchor="w")
            lb.bind("<Button-1>", lambda e: webbrowser.open(url))
            return
        # 홈 화면이 좁아(약 400px) 세 칸을 나란히 두면 글씨가 안 보인다. 한 자리에서 기본 → 옆 → 세 번째 자리를 차례로 돌린다
        self._bturn = (getattr(self, "_bturn", -1) + 1) if rotate or getattr(self, "_bturn", None) is None else self._bturn
        slot = ("main", "side", "third")[self._bturn % 3]
        b = self.remote.pick_banner(exclude=(self.banner or {}).get("id") if rotate else None, slot=slot) or self.remote.pick_banner()
        self.banner = b
        if not b:
            return
        url = self.remote.banner_url(b)
        open_ = lambda e: webbrowser.open(url)
        path = self.remote.banner_image(b)
        if path:
            try:
                im = Image.open(path).convert("RGB")
                box.master.update_idletasks()
                w = max(320, box.master.winfo_reqwidth())
                im = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
                self._banner_img = ImageTk.PhotoImage(im)
                lb = tk.Label(box, image=self._banner_img, bg=C["bg"], bd=0, cursor="hand2")
                lb.pack()
                lb.bind("<Button-1>", open_)
                tooltip(lb, b.get("title", ""))
                self._schedule_banner()
                return
            except Exception:
                pass
        ad = tk.Frame(box, bg=C["panel"], cursor="hand2", highlightthickness=1, highlightbackground=C["line"])
        ad.pack(fill="x")
        ai = tk.Frame(ad, bg=C["panel"])
        ai.pack(fill="x", padx=12, pady=10)
        tag = tk.Label(ai, text="광고", bg=C["surf2"], fg=C["sub"], font=(FONT_FAMILY, 7), padx=4)
        tag.pack(side="left", anchor="n")
        at = tk.Frame(ai, bg=C["panel"])
        at.pack(side="left", padx=8)
        b1 = tk.Label(at, text=b.get("title", ""), bg=C["panel"], fg=C["text"], font=(FONT_FAMILY, 9, "bold"))
        b1.pack(anchor="w")
        b2 = tk.Label(at, text=b.get("sub", ""), bg=C["panel"], fg=C["sub"], font=(FONT_FAMILY, 8))
        b2.pack(anchor="w")
        for w in (ad, ai, at, b1, b2, tag):
            w.bind("<Button-1>", open_)
        self._schedule_banner()

    def _schedule_banner(self):
        if getattr(self, "_banner_job", None):
            try:
                self.root.after_cancel(self._banner_job)
            except Exception:
                pass
        self._banner_job = self.root.after(20000, lambda: self.show_banner(rotate=True))

    # --- 업데이트 ---
    def start_update(self, upd):
        url = upd.get("download") or ""
        if not cc.host_allowed(url):
            webbrowser.open(HOME_URL)
            return
        if not messagebox.askyesno(APP, f"{APP} {upd['latest']}로 업데이트할까요?\n받은 뒤 설치 창이 열리고, 설정과 캡처 기록은 그대로 유지돼요."):
            return
        Toast(self, "새 버전을 받는 중…", "0%", ms=120000)

        def work():
            try:
                f = cc.download_update(url, progress=lambda r: self.q.put(("update_progress", r)))
                self.q.put(("update_progress", f))
            except Exception as ex:
                self.q.put(("update_progress", ex))
        threading.Thread(target=work, daemon=True).start()

    def update_progress(self, val):
        if isinstance(val, float):
            return
        if self.toast and self.toast.winfo_exists():
            self.toast.destroy()
        if isinstance(val, Exception):
            Toast(self, "업데이트를 받지 못했어요", str(val)[:120], ms=6000)
            return
        try:
            subprocess.Popen([val], close_fds=True)
            self.quit(force=True)
        except Exception as ex:
            Toast(self, "설치 파일을 열지 못했어요", str(ex)[:120], ms=6000)

    def set_home_status(self, failed=None):
        if failed:
            self.home_status.config(text=cc.tr("사용 중이라 등록하지 못한 단축키: ") + ", ".join(failed) + cc.tr("  ·  설정에서 바꿔 주세요"),
                                    fg=C["danger"])
        else:
            tail = "창을 닫아도 트레이에서 계속 실행돼요" if pystray else "창을 닫으면 작업 표시줄로 최소화돼요"
            self.home_status.config(text=f"단축키 대기 중  ·  {tail}", fg=C["mute"])

    def refresh_home(self):
        self.build_home()

    def recent_files(self, n=6):
        d = self.settings["save_dir"]
        try:
            fs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))]
        except Exception:
            return []
        return sorted(fs, key=os.path.getmtime, reverse=True)[:n]

    def refresh_recent(self):
        if not hasattr(self, "recent") or not self.recent.winfo_exists():
            return
        for w in self.recent.winfo_children():
            w.destroy()
        files = self.recent_files()
        self._thumbs = []
        if not files:
            tk.Label(self.recent, text=cc.trs("아직 캡처가 없어요. 위 버튼이나 단축키로 시작해 보세요."), bg=C["surf"],
                     fg=C["mute"], font=(FONT_FAMILY, 9), pady=26).pack(fill="x")
            return
        for i, p in enumerate(files):
            try:
                im = Image.open(p)
                im.load()
            except Exception:
                continue
            th = im.copy()
            th = th.resize((112, 70), Image.LANCZOS) if False else th
            th.thumbnail((112, 70))
            bgim = Image.new("RGB", (112, 70), hex_rgb(C["surf"]))
            bgim.paste(th, ((112 - th.width) // 2, (70 - th.height) // 2))
            tkim = ImageTk.PhotoImage(bgim)
            self._thumbs.append(tkim)
            lb = tk.Label(self.recent, image=tkim, bg=C["surf"], cursor="hand2", bd=0, highlightthickness=1,
                          highlightbackground=C["line"])
            lb.grid(row=i // 3, column=i % 3, padx=(0 if i % 3 == 0 else 6, 0), pady=(0, 6))
            lb.bind("<Button-1>", lambda e, pp=p: self.open_file(pp))
            lb.bind("<Enter>", lambda e, w=lb: w.config(highlightbackground=C["acc"]))
            lb.bind("<Leave>", lambda e, w=lb: w.config(highlightbackground=C["line"]))
            tooltip(lb, os.path.basename(p))

    def show_home(self):
        self.root.deiconify()
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        if not getattr(self, "_placed", False):
            self.root.geometry(f"+{(sw - w) // 2}+{(sh - h) // 3}")
            self._placed = True
        self.root.lift()
        self.root.focus_force()

    def hide_home(self):
        if self.tray:
            self.root.withdraw()
            if self.settings.get("first_close_notice", True):
                Toast(self, "트레이에서 계속 실행 중", "단축키로 언제든 캡처할 수 있어요. 완전히 끄려면 트레이 아이콘 → 종료")
                self.settings["first_close_notice"] = False
                save_settings(self.settings)
        else:
            self.root.iconify()

    # --- 트레이 ---
    def start_tray(self):
        if not pystray:
            return
        cmd = lambda name: (lambda icon, item: self.q.put(("cmd", name)))
        menu = pystray.Menu(
            pystray.MenuItem(cc.tr("열기"), cmd("home"), default=True),
            pystray.MenuItem(cc.tr("영역 · 창 캡처"), cmd("region")),
            pystray.MenuItem(cc.tr("전체 화면 캡처"), cmd("full")),
            pystray.MenuItem(cc.tr("3초 후 영역 캡처"), cmd("delay")),
            pystray.MenuItem(cc.tr("글자 복사 (OCR)"), cmd("ocr")),
            pystray.MenuItem(cc.tr("스크롤 캡처"), cmd("scroll")),
            pystray.MenuItem(cc.tr("GIF 녹화"), cmd("gif")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(cc.tr("저장 폴더 열기"), cmd("folder")),
            pystray.MenuItem(cc.tr("설정"), cmd("settings")),
            pystray.MenuItem(cc.tr("종료"), cmd("quit")),
        )
        try:
            self.tray = pystray.Icon(APP, brand_mark(64), f"{APP} — {self.settings['hotkeys'].get('region', '')}", menu)
            self.tray.run_detached()
        except Exception:
            self.tray = None

    # --- 메시지 처리 ---
    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "capture":
                    self.start_capture(val)
                elif kind == "gif_done":
                    self.gif_done(*val)
                elif kind == "ocr_done":
                    self.ocr_done(*val)
                elif kind == "remote":
                    self.refresh_home()
                elif kind == "update_progress":
                    self.update_progress(val)
                elif kind == "hotkey_status":
                    self.set_home_status(val)
                    if val:
                        Toast(self, "쓸 수 없는 단축키가 있어요", ", ".join(val) + cc.tr(" — 다른 프로그램이 쓰는 중이에요. 다른 키로 바꿔 주세요"), ms=7000)
                elif kind == "cmd":
                    {"home": self.show_home, "region": lambda: self.start_capture("region"),
                     "full": lambda: self.start_capture("full"), "delay": lambda: self.delayed("region", 3),
                     "ocr": lambda: self.start_capture("ocr"), "scroll": lambda: self.start_capture("scroll"),
                     "gif": lambda: self.start_capture("gif"),
                     "folder": self.open_folder, "settings": lambda: SettingsWindow(self),
                     "quit": self.quit}[val]()
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    # --- 캡처 ---
    def delayed(self, mode, sec):
        Toast(self, f"{sec}초 후 캡처합니다", "캡처할 화면이나 메뉴를 띄워 두세요", ms=sec * 1000 - 200)
        if self.root.state() == "normal":
            self.root.withdraw()
            self._restore_home = True
        self.root.after(sec * 1000, lambda: self.start_capture(mode))

    def start_capture(self, mode):
        if self.busy:
            return
        if mode == "repeat":
            if not self.last_box:
                mode = "region"
            else:
                full = grab_screen()
                vx, vy, _, _ = virtual_screen(self.root)
                b = self.last_box
                box = norm_box((b[0] - vx, b[1] - vy), (b[2] - vx, b[3] - vy), *full.size)
                self.handle(full.crop(box), self.settings.get("after_action", "editor"))
                return
        if mode == "active":
            hwnd = user32.GetForegroundWindow() if IS_WIN else None
            rect = window_rect(hwnd) if hwnd else None
            if not rect:
                Toast(self, "활성 창을 찾지 못했어요", "캡처할 창을 클릭한 뒤 다시 시도해 주세요")
                return
            full = grab_screen()
            vx, vy, _, _ = virtual_screen(self.root)
            box = norm_box((rect[0] - vx, rect[1] - vy), (rect[2] - vx, rect[3] - vy), *full.size)
            if box[2] - box[0] > 2 and box[3] - box[1] > 2:
                self.handle(full.crop(box), self.settings.get("after_action", "editor"))
            self._restore()
            return
        self.busy = True
        self._purpose = mode if mode in ("ocr", "scroll", "gif") else None
        wins = [self.root] + ([self.editor] if self.editor else [])
        self.hidden = [w for w in wins if w.winfo_exists() and w.state() in ("normal", "zoomed")]
        for w in self.hidden:
            w.withdraw()
        if self.toast and self.toast.winfo_exists():
            self.toast.destroy()
        self.root.update()
        self.root.after(220, lambda: self._grab(mode))

    def _grab(self, mode):
        try:
            vx, vy, _, _ = virtual_screen(self.root)
            full = grab_screen()
            if mode == "full":
                self._done(full, self.settings.get("after_action", "editor"), None)
            else:
                Selector(self, full, (vx, vy), list_windows(), self._done, purpose=self._purpose)
        except Exception as ex:
            self._done(None, None, None)
            messagebox.showerror(APP, f"캡처 실패: {ex}")

    def _restore(self):
        if getattr(self, "_restore_home", False):
            self._restore_home = False
            self.root.deiconify()

    def _done(self, img, action, box):
        if img is not None and action in ("scroll", "gif"):
            # 녹화 · 스크롤 중에는 창을 숨긴 채로 두고, 끝나면 _done(None…) 으로 복구
            tool = ScrollCapture if action == "scroll" else GifRecorder
            tool(self, box, lambda: self._done(None, None, None))
            return
        for w in self.hidden:
            try:
                w.deiconify()
            except tk.TclError:
                pass
        self.hidden = []
        self.busy = False
        self._restore()
        if img is None:
            return
        if box:
            self.last_box = box
        self.handle(img, action)

    def handle(self, img, action):
        path = None
        if self.settings.get("always_save", True) or action in ("save", "copy_save"):
            path = self.save_image(img)
        if action in ("copy", "copy_save"):
            ok = self.copy(img, quiet=True)
            Toast(self, "클립보드에 복사했어요" if ok else "캡처했어요",
                  f"{img.width} × {img.height}  ·  Ctrl+V로 붙여넣기" if ok else "복사에 실패했어요", img, path)
        elif action == "save":
            Toast(self, "저장했어요", os.path.basename(path) if path else "저장 실패", img, path)
        elif action == "pin":
            PinWindow(self, img)
        elif action == "ocr":
            self.do_ocr(img)
            return
        else:  # editor
            self.open_editor(img, path)
        self.refresh_recent()

    # --- 글자 복사 (OCR) ---
    def do_ocr(self, img):
        Toast(self, "글자를 읽는 중…", "잠깐만요. 이미지는 PC 안에서만 처리해요", ms=15000)

        def work():
            try:
                text = cc.ocr_image(img)
                self.q.put(("ocr_done", (img, text, None)))
            except Exception as ex:
                self.q.put(("ocr_done", (img, "", str(ex))))
        threading.Thread(target=work, daemon=True).start()

    def ocr_done(self, img, text, err):
        if self.toast and self.toast.winfo_exists():
            self.toast.destroy()
        if err:
            Toast(self, "글자를 읽지 못했어요", err, ms=6000)
            return
        if not text:
            Toast(self, "읽을 수 있는 글자가 없어요", "글자가 또렷한 영역을 다시 골라 보세요")
            return
        try:
            cc.copy_text(text)
        except Exception:
            pass
        OcrWindow(self, img, text)
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="ocr")

    def gif_done(self, path, err):
        if self.toast and self.toast.winfo_exists():
            self.toast.destroy()
        if err or not path:
            Toast(self, "GIF를 저장하지 못했어요", err or "", ms=6000)
            return
        first = None
        try:
            first = Image.open(path).convert("RGB")
        except Exception:
            pass
        copied = False
        try:
            cc.copy_files([path])
            copied = True
        except Exception:
            pass
        mb = os.path.getsize(path) / 1048576
        Toast(self, "GIF를 저장했어요", f"{mb:.1f}MB" + ("  ·  파일을 복사했어요. 카톡·메일에 Ctrl+V" if copied else ""),
              None, path, ms=7000)
        self.refresh_recent()
        cc.ping(APP, VERSION, self.settings.get("telemetry", True), event="gif")

    # --- 공용 동작 ---
    def open_editor(self, img, path=None):
        if not self.editor or not self.editor.winfo_exists():
            self.editor = Editor(self)
        self.editor.add(img, path)

    def open_file(self, p):
        if p.lower().endswith(".gif"):
            open_path(p)
            return
        try:
            im = Image.open(p)
            im.load()
            self.open_editor(im.convert("RGB"), p)
        except Exception as ex:
            messagebox.showerror(APP, f"열 수 없습니다: {ex}")

    def copy(self, img, quiet=False):
        try:
            copy_to_clipboard(img)
            if not quiet:
                Toast(self, "클립보드에 복사했어요", "Ctrl+V로 붙여넣기", img)
            return True
        except Exception as ex:
            if not quiet:
                Toast(self, "복사에 실패했어요", str(ex))
            return False

    def new_filename(self):
        ext = "jpg" if self.settings.get("format") == "jpg" else "png"
        return datetime.datetime.now().strftime(cc.trf(f"캡처_%Y%m%d_%H%M%S.{ext}"))

    def new_path(self):
        base = os.path.join(self.settings["save_dir"], self.new_filename())
        root, ext = os.path.splitext(base)
        p, n = base, 2
        while os.path.exists(p):
            p, n = f"{root}_{n}{ext}", n + 1
        return p

    def save_image(self, img, notify=False):
        try:
            p = self.new_path()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            img.convert("RGB").save(p, quality=92) if p.endswith(".jpg") else img.save(p)
            if notify:
                Toast(self, "저장했어요", os.path.basename(p), img, p)
            return p
        except Exception as ex:
            Toast(self, "저장에 실패했어요", str(ex))
            return None

    def open_folder(self):
        os.makedirs(self.settings["save_dir"], exist_ok=True)
        open_path(self.settings["save_dir"])

    def quit(self, force=False):
        if not force and self.editor and any(d.dirty for d in self.editor.docs):
            self.show_home()
            if not messagebox.askyesno(APP, "저장하지 않은 편집 내용이 있습니다. 종료할까요?"):
                return
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ---------------------------------------------------------------------------
# 설치 · 제거 (exe 하나로 배포: 처음 실행하면 설치 창이 뜸)
# ---------------------------------------------------------------------------
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\caretsoft.CaretCapture"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def install_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, BRAND, APP)


def installed_exe():
    return os.path.join(install_dir(), f"{APP}.exe")


def needs_install():
    """배포용 exe를 설치 폴더 밖에서 실행했을 때만 설치 창을 띄움 (소스 실행·포터블 모드는 제외)."""
    if not (IS_WIN and getattr(sys, "frozen", False)) or "--portable" in sys.argv:
        return False
    here = os.path.normcase(os.path.abspath(sys.executable))
    return here != os.path.normcase(os.path.abspath(installed_exe()))


def installed_version():
    if not IS_WIN:
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            return winreg.QueryValueEx(k, "DisplayVersion")[0]
    except OSError:
        return None


def powershell(script):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                   creationflags=NO_WINDOW, check=False, timeout=60)


def ps_quote(s):
    return "'" + s.replace("'", "''") + "'"


def stop_installed_copy():
    """설치된 CaretCapture가 실행 중이면 종료 (업데이트 덮어쓰기용). 지금 실행 중인 설치 파일은 건드리지 않음."""
    powershell("Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq %s } | Stop-Process -Force"
               % ps_quote(installed_exe()))


def make_shortcuts(desktop, startmenu):
    exe, wd = installed_exe(), install_dir()
    lines = ["$w = New-Object -ComObject WScript.Shell"]
    targets = []
    if desktop:
        targets.append("[Environment]::GetFolderPath('Desktop')")
    if startmenu:
        targets.append("[Environment]::GetFolderPath('Programs')")
    for t in targets:
        lines.append(f"$s = $w.CreateShortcut((Join-Path {t} '{APP}.lnk'))")
        lines.append(f"$s.TargetPath = {ps_quote(exe)}; $s.WorkingDirectory = {ps_quote(wd)}")
        lines.append(f"$s.IconLocation = {ps_quote(exe + ',0')}; $s.Description = '{cc.tr("가볍고 빠른 화면 캡처")} — {BRAND}'")
        lines.append("$s.Save()")
    if targets:
        powershell("; ".join(lines))


def remove_shortcuts():
    powershell("foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) "
               "{ Remove-Item -LiteralPath (Join-Path $d '%s.lnk') -ErrorAction SilentlyContinue }" % APP)


def register_uninstall():
    import winreg
    exe = installed_exe()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        vals = {"DisplayName": APP, "DisplayVersion": VERSION, "Publisher": BRAND, "DisplayIcon": exe,
                "InstallLocation": install_dir(), "UninstallString": f'"{exe}" --uninstall', "URLInfoAbout": HOME_URL}
        for n, v in vals.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        try:
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, os.path.getsize(exe) // 1024)
        except OSError:
            pass


def do_install(opts, step):
    import shutil
    import time
    step("실행 중인 이전 버전 정리")
    stop_installed_copy()
    time.sleep(0.5)
    step("프로그램 복사")
    os.makedirs(install_dir(), exist_ok=True)
    for _ in range(10):
        try:
            shutil.copy2(sys.executable, installed_exe())
            break
        except PermissionError:
            time.sleep(0.5)
    else:
        raise OSError("이전 버전이 아직 실행 중이라 덮어쓸 수 없어요. 트레이 아이콘에서 종료한 뒤 다시 실행해 주세요.")
    step("바로가기 만들기")
    remove_shortcuts()
    make_shortcuts(opts["desktop"], opts["startmenu"])
    step("앱 목록에 등록")
    register_uninstall()
    s = load_settings()
    s["autostart"] = bool(opts["autostart"])
    save_settings(s)
    set_autostart_path(opts["autostart"])


def set_autostart_path(enable):
    import winreg
    key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
        if enable:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{installed_exe()}" --tray')
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass


class InstallerWindow:
    def __init__(self, simulate=False):
        self.simulate = simulate
        self.root = tk.Tk()
        r = self.root
        old = installed_version()
        self.update_mode = bool(old)
        r.title(f"{APP} {'업데이트' if old else '설치'}")
        r.configure(bg=C["bg"])
        r.resizable(False, False)
        self.icons = Icons()
        try:
            r.iconphoto(True, ImageTk.PhotoImage(brand_mark(64)))
        except Exception:
            pass
        wrap = tk.Frame(r, bg=C["bg"])
        wrap.pack(padx=32, pady=28)
        head = tk.Frame(wrap, bg=C["bg"])
        head.pack(fill="x")
        self._mark = ImageTk.PhotoImage(brand_mark(48))
        tk.Label(head, image=self._mark, bg=C["bg"]).pack(side="left")
        ht = tk.Frame(head, bg=C["bg"])
        ht.pack(side="left", padx=14)
        title = f"{APP} {VERSION}로 업데이트" if old else f"{APP} {VERSION} 설치"
        tk.Label(ht, text=title, bg=C["bg"], fg=C["text"], font=(FONT_FAMILY, 15, "bold")).pack(anchor="w")
        sub = f"현재 버전 {old} · 설정과 캡처 기록은 그대로 유지돼요" if old else "가볍고 빠른 화면 캡처 · 개인 · 기업 모두 무료"
        tk.Label(ht, text=sub, bg=C["bg"], fg=C["sub"], font=(FONT_FAMILY, 9)).pack(anchor="w", pady=(2, 0))

        self.opts_frame = tk.Frame(wrap, bg=C["panel"])
        self.opts_frame.pack(fill="x", pady=(22, 0))
        inner = tk.Frame(self.opts_frame, bg=C["panel"])
        inner.pack(fill="x", padx=18, pady=14)
        self.vars = {}
        prev = load_settings()
        for key, label, default in (("desktop", "바탕화면에 바로가기 만들기", True),
                                    ("startmenu", "시작 메뉴에 등록 (검색으로 바로 실행)", True),
                                    ("autostart", "Windows 시작 시 자동 실행 (트레이에서 대기)", bool(prev.get("autostart"))),
                                    ("launch", "설치가 끝나면 바로 실행", True)):
            v = tk.BooleanVar(value=default)
            self.vars[key] = v
            tk.Checkbutton(inner, text=label, variable=v, bg=C["panel"], fg=C["text"], selectcolor=C["surf"],
                           activebackground=C["panel"], activeforeground=C["text"], font=(FONT_FAMILY, 10),
                           bd=0, highlightthickness=0, anchor="w").pack(fill="x", pady=3)
        tk.Label(wrap, text=f"설치 위치  {install_dir()}\n관리자 권한이 필요 없고, 캡처 이미지는 PC 밖으로 전송되지 않아요.",
                 bg=C["bg"], fg=C["mute"], font=(FONT_FAMILY, 8), justify="left", anchor="w",
                 wraplength=440).pack(fill="x", pady=(12, 0))

        self.status = tk.Label(wrap, text="", bg=C["bg"], fg=C["acc"], font=(FONT_FAMILY, 9), anchor="w")
        self.status.pack(fill="x", pady=(14, 0))
        self.bar_bg = tk.Frame(wrap, bg=C["surf"], height=4)
        self.bar_bg.pack(fill="x", pady=(6, 0))
        self.bar = tk.Frame(self.bar_bg, bg=C["acc"], height=4, width=0)
        self.bar.place(x=0, y=0, relheight=1, relwidth=0.0)

        btns = tk.Frame(wrap, bg=C["bg"])
        btns.pack(fill="x", pady=(18, 0))
        self.go = FlatButton(btns, text="업데이트" if old else "설치", bg=C["acc"], hover=C["acc_h"],
                             command=self.run_install, font=(FONT_FAMILY, 11, "bold"), padx=30, pady=9)
        self.go.pack(side="right")
        self.cancel = FlatButton(btns, text="취소", command=r.destroy, font=(FONT_FAMILY, 10), padx=20, pady=9)
        self.cancel.pack(side="right", padx=8)
        tk.Label(btns, text=f"© {BRAND}", bg=C["bg"], fg=C["mute"], font=(FONT_FAMILY, 8)).pack(side="left")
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
                do_install(opts, lambda t: self.step(t, next(steps, 0.95)))
        except Exception as ex:
            self.status.config(text=f"설치하지 못했어요: {ex}", fg=C["danger"])
            self._running = False
            self.go.command = self.run_install
            self.cancel.command = self.root.destroy
            return
        self.step("완료", 1.0)
        self.finish(opts)

    def finish(self, opts):
        for w in self.opts_frame.winfo_children():
            w.destroy()
        box = tk.Frame(self.opts_frame, bg=C["panel"])
        box.pack(fill="x", padx=18, pady=16)
        row = tk.Frame(box, bg=C["panel"])
        row.pack(anchor="w")
        tk.Label(row, image=self.icons.get("check", 18, C["acc"]), bg=C["panel"]).pack(side="left", padx=(0, 8))
        tk.Label(row, text="업데이트를 마쳤어요" if self.update_mode else "설치를 마쳤어요", bg=C["panel"],
                 fg=C["text"], font=(FONT_FAMILY, 12, "bold")).pack(side="left")
        hk = load_settings()["hotkeys"].get("region", "Ctrl+Shift+A")
        tips = [f"{hk}를 누르면 언제든 캡처할 수 있어요."]
        if opts.get("desktop"):
            tips.append("바탕화면의 CaretCapture 아이콘으로 실행할 수 있어요.")
        tips.append("작업 표시줄에 두려면 실행 후 작업 표시줄 아이콘을 우클릭 → '작업 표시줄에 고정'.")
        tk.Label(box, text="\n".join("·  " + t for t in tips), bg=C["panel"], fg=C["sub"], font=(FONT_FAMILY, 9),
                 justify="left", wraplength=420).pack(anchor="w", pady=(10, 0))
        self.status.config(text="")
        self.go.config(text="시작하기" if opts.get("launch") else "닫기")
        self.go.command = lambda: self.close(opts)
        self.cancel.pack_forget()
        self.root.bind("<Return>", lambda e: self.close(opts))

    def close(self, opts):
        if opts.get("launch") and not self.simulate:
            subprocess.Popen([installed_exe()], cwd=install_dir(), close_fds=True)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def uninstall():
    r = tk.Tk()
    r.withdraw()
    if not messagebox.askyesno(f"{APP} 제거", f"{APP}를 이 PC에서 제거할까요?\n\n저장된 캡처 이미지와 설정은 지우지 않아요."):
        return
    import winreg
    remove_shortcuts()
    try:
        set_autostart_path(False)
    except OSError:
        pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass
    # 실행 중인 자신은 지울 수 없으므로, 종료 후 잠시 기다렸다가 폴더 삭제
    subprocess.Popen(f'cmd /c timeout /t 3 /nobreak >nul & rmdir /s /q "{install_dir()}"',
                     creationflags=NO_WINDOW, close_fds=True)
    messagebox.showinfo(f"{APP} 제거", "제거를 마쳤어요. 이용해 주셔서 감사합니다.")


def main():
    if "--selftest" in sys.argv:  # 빌드 서버에서 exe가 제대로 도는지 확인 (결과: %TEMP%\caretsoft_selftest.txt)
        import tempfile
        out = os.path.join(tempfile.gettempdir(), "caretsoft_selftest.txt")
        try:
            import pystray  # noqa: F401
            from PIL import ImageGrab
            ImageGrab.grab(bbox=(0, 0, 10, 10))
            r = tk.Tk(); r.withdraw(); r.update(); r.destroy()
            msg = "OK"
        except Exception as ex:  # noqa: BLE001
            import traceback
            msg = "FAIL " + repr(ex) + "\n" + traceback.format_exc()
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"{APP} {VERSION}: {msg}\n")
        sys.exit(0 if msg == "OK" else 1)
    if not IS_WIN:
        print("CaretCapture는 Windows 전용입니다.")
        sys.exit(1)
    if "--uninstall" in sys.argv:
        uninstall()
        return
    if needs_install():
        InstallerWindow().run()
        return
    if not single_instance():
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(APP, "CaretCapture가 이미 실행 중입니다.\n작업 표시줄 오른쪽 트레이 아이콘을 확인하세요.")
        return
    App(start_hidden="--tray" in sys.argv).run()


if __name__ == "__main__":
    main()
