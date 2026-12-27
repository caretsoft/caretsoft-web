# -*- coding: utf-8 -*-
"""
caretcore — caretsoft 프로그램 공통 모듈

  - 원격 설정(apps.json): 배너 · 최신 버전 · 공지  (6시간마다 갱신, 실패하면 캐시/기본값)
  - 배너 고르기(기간 · 대상 앱 · 가중치) 와 배너 이미지 캐시
  - 업데이트 확인 · 내려받기 (허용된 주소에서만)
  - 익명 사용 통계 (하루 한 번: 앱 · 버전 · 무작위 설치 ID · OS 버전)  — 설정에서 끌 수 있음
  - 화면 글자 인식(OCR): Windows 내장 OCR 사용, 추가 설치 없음
  - 클립보드: 텍스트 · 파일(카톡 등에 Ctrl+V로 파일 붙여넣기)

캡처 이미지나 파일 내용은 어디에도 전송하지 않는다.
"""
import base64
import ctypes
import datetime
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
import uuid

import i18n  # 화면 문구 언어 (한국어·English·日本語), 불러오면 tkinter에 번역이 걸린다

tr, trf, trs, LANG, tok, untok = i18n.tr, i18n.trf, i18n.trs, i18n.LANG, i18n.tok, i18n.untok
BRAND = "caretsoft"
IS_WIN = sys.platform == "win32"
CONFIG_URL = os.environ.get("CARETSOFT_CONFIG_URL", "https://caretsoft.co.kr/api/apps.json")
PING_URL = os.environ.get("CARETSOFT_PING_URL", "https://caretsoft.co.kr/api/ping")
ALLOWED_HOSTS = ("caretsoft.co.kr", "www.caretsoft.co.kr", "github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com")
REFRESH_SEC = 6 * 3600
NO_WINDOW = 0x08000000
UA = "caretsoft-app"


# ---------------------------------------------------------------------------
# 경로
# ---------------------------------------------------------------------------
def data_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    p = os.path.join(base, BRAND)
    os.makedirs(p, exist_ok=True)
    return p


def cache_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".cache")
    p = os.path.join(base, BRAND, "cache")
    os.makedirs(p, exist_ok=True)
    return p


def resource(name):
    """PyInstaller로 묶은 파일 경로 (개발 중에는 이 파일 옆)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def _read_json(p, default):
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(p, data):
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
    except Exception:
        pass


def install_id():
    p = os.path.join(data_dir(), "install.json")
    d = _read_json(p, {})
    if not d.get("id"):
        d = {"id": uuid.uuid4().hex, "since": datetime.date.today().isoformat()}
        _write_json(p, d)
    return d["id"]


# ---------------------------------------------------------------------------
# 버전
# ---------------------------------------------------------------------------
def vtuple(v):
    out = []
    for part in str(v or "0").split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num or 0))
    return tuple(out + [0] * (3 - len(out)))


def newer(a, b):
    """a 가 b 보다 새 버전이면 True"""
    return vtuple(a) > vtuple(b)


# ---------------------------------------------------------------------------
# 네트워크
# ---------------------------------------------------------------------------
def host_allowed(url):
    try:
        u = urllib.parse.urlparse(url)
        return u.scheme == "https" and (u.hostname or "").lower() in ALLOWED_HOSTS
    except Exception:
        return False


def http_get(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_post_json(url, data, timeout=6):
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"User-Agent": UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


# ---------------------------------------------------------------------------
# 원격 설정
# ---------------------------------------------------------------------------
class Remote:
    """apps.json 을 받아 배너 · 업데이트 · 공지를 알려준다. 모든 네트워크 작업은 백그라운드."""

    def __init__(self, app, version, on_change=None, builtin_banners=None):
        self.app, self.version, self.on_change = app, version, on_change
        self.builtin = builtin_banners or []
        self.cache_path = os.path.join(cache_dir(), "apps.json")
        self.cfg = _read_json(self.cache_path, {})
        self._lock = threading.Lock()

    # --- 갱신 ---
    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        import time
        while True:
            self.refresh()
            time.sleep(REFRESH_SEC)

    def refresh(self):
        try:
            data = json.loads(http_get(CONFIG_URL).decode("utf-8"))
            if not isinstance(data, dict):
                return False
            with self._lock:
                self.cfg = data
            _write_json(self.cache_path, data)
            for b in self.banners() + self.banners("side"):
                self.banner_image(b)  # 미리 받아 두기
            if self.on_change:
                self.on_change()
            return True
        except Exception:
            return False

    # --- 배너 ---
    def banners(self, slot="main"):
        """slot: "main"(칼렛스토어 등 기본 자리) · "side"(옆 자리, 마이마이미). 원격 배너에 slot이 없으면 main."""
        today = datetime.date.today().isoformat()
        out = []
        for b in (self.cfg.get("banners") or []):
            if not isinstance(b, dict) or not b.get("url") or not b.get("title"):
                continue
            if (b.get("slot") or "main") != slot or b.get("enabled") is False:
                continue
            apps = b.get("apps") or ["*"]
            if "*" not in apps and self.app not in apps:
                continue
            if b.get("start") and today < b["start"]:
                continue
            if b.get("end") and today > b["end"]:
                continue
            out.append(b)
        return out or [b for b in self.builtin if (b.get("slot") or "main") == slot]

    def pick_banner(self, exclude=None, slot="main"):
        bs = self.banners(slot)
        if exclude and len(bs) > 1:
            bs = [b for b in bs if b.get("id") != exclude] or bs
        if not bs:
            return None
        weights = [max(0.0, float(b.get("weight", 1) or 1)) for b in bs]
        return random.choices(bs, weights=weights, k=1)[0]

    def banner_image(self, b):
        """배너 이미지 로컬 경로. 기본 배너는 프로그램 안 파일, 원격 배너는 캐시. 없으면 None"""
        img = b.get("image") or ""
        if not img:
            return None
        if not img.startswith("http"):
            p = resource(img)
            return p if os.path.exists(p) else None
        if not host_allowed(img):
            return None
        name = hashlib.sha1(img.encode()).hexdigest()[:16] + os.path.splitext(urllib.parse.urlparse(img).path)[1][:5]
        p = os.path.join(cache_dir(), name)
        if os.path.exists(p):
            return p
        try:
            data = http_get(img, timeout=10)
            if len(data) > 2_000_000:
                return None
            with open(p, "wb") as f:
                f.write(data)
            return p
        except Exception:
            return None

    def banner_url(self, b):
        url = b.get("url", "")
        if "utm_source=" not in url:
            sep = "&" if "?" in url else "?"
            url += f"{sep}utm_source=caretsoft&utm_medium=app_banner&utm_campaign={urllib.parse.quote(b.get('id', ''))}"
        if "utm_content=" not in url:
            url += f"&utm_content={urllib.parse.quote(self.app)}"
        return url

    # --- 업데이트 · 공지 ---
    def update_info(self):
        a = (self.cfg.get("apps") or {}).get(self.app) or {}
        latest = a.get("latest")
        if not latest or not newer(latest, self.version):
            return None
        force = bool(a.get("force_below")) and newer(a.get("force_below"), self.version)
        return {"latest": latest, "download": a.get("download", ""), "notes": a.get("notes", "") if LANG == "ko" else a.get("notes_" + LANG, ""), "force": force}

    def notice(self):
        n = self.cfg.get("notice") or {}
        if LANG != "ko":  # 해외 언어: text_en·text_ja가 있을 때만 (한국어 공지는 띄우지 않음)
            t = n.get("text_" + LANG)
            return dict(n, text=t) if t else None
        return n if n.get("text") else None


def download_update(url, progress=None):
    """설치 파일을 임시 폴더로 받는다. 허용된 주소만. 받은 파일 경로를 돌려준다."""
    if not host_allowed(url):
        raise ValueError("허용되지 않은 다운로드 주소예요")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    name = os.path.basename(urllib.parse.urlparse(url).path) or "update.exe"
    if not name.lower().endswith(".exe"):
        name += ".exe"
    dest = os.path.join(tempfile.gettempdir(), f"caretsoft_{name}")
    with urllib.request.urlopen(req, timeout=20) as r:
        if not host_allowed(r.geturl()):
            raise ValueError("허용되지 않은 주소로 연결됐어요")
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        with open(dest, "wb") as f:
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if progress and total:
                    progress(got / total)
    return dest


# ---------------------------------------------------------------------------
# 익명 사용 통계
# ---------------------------------------------------------------------------
def ping(app, version, enabled=True, event="open"):
    """하루 한 번만 보낸다. 앱 이름 · 버전 · 무작위 설치 ID · OS 버전만 담는다."""
    if not enabled:
        return

    def run():
        p = os.path.join(data_dir(), "ping.json")
        d = _read_json(p, {})
        key = f"{app}:{event}"
        today = datetime.date.today().isoformat()
        if d.get(key) == today:
            return
        try:
            import platform
            http_post_json(PING_URL, {"app": app, "v": version, "id": install_id(), "ev": event,
                                      "os": platform.release(), "lang": LANG})
            d[key] = today
            _write_json(p, d)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


def _lang():
    try:
        import locale
        return (locale.getdefaultlocale()[0] or "")[:5]
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# PowerShell
# ---------------------------------------------------------------------------
def powershell(script, env=None, timeout=60):
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    e = dict(os.environ)
    if env:
        e.update(env)
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-EncodedCommand", enc], capture_output=True, timeout=timeout, env=e,
                       creationflags=NO_WINDOW if IS_WIN else 0)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


# ---------------------------------------------------------------------------
# 글자 인식 (Windows 내장 OCR)
# ---------------------------------------------------------------------------
_OCR_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$null = [Windows.Foundation.IAsyncOperation`1, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.RandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:CARET_OCR_FILE)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = $null
if ($env:CARET_OCR_LANG) {
  $lang = New-Object Windows.Globalization.Language($env:CARET_OCR_LANG)
  if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($lang)) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang) }
}
if ($engine -eq $null) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($engine -eq $null) { Write-Output '##NOENGINE##'; exit 3 }
$res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
foreach ($line in $res.Lines) { Write-Output $line.Text }
$stream.Dispose()
"""


class OcrError(Exception):
    pass


def ocr_image(img, lang=None):
    """PIL 이미지의 글자를 줄 단위 문자열로 돌려준다. 이미지는 임시 파일로만 쓰고 바로 지운다."""
    if not IS_WIN:
        raise OcrError("Windows에서만 쓸 수 있어요")
    from PIL import Image
    im = img.convert("RGB")
    # 작은 글자는 키우면 인식이 잘 된다 (OCR 최대 크기 안에서)
    scale = 1
    if max(im.size) < 1200:
        scale = 3 if max(im.size) < 500 else 2
    if scale > 1:
        im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    if max(im.size) > 9000:
        im.thumbnail((9000, 9000))
    fd, path = tempfile.mkstemp(suffix=".png", prefix="caret_ocr_")
    os.close(fd)
    try:
        im.save(path)
        env = {"CARET_OCR_FILE": path}
        if lang:
            env["CARET_OCR_LANG"] = lang
        code, out, err = powershell(_OCR_PS, env=env, timeout=40)
    finally:
        try:
            os.remove(path)
        except Exception:
            pass
    if "##NOENGINE##" in out:
        raise OcrError("Windows에 글자 인식 언어가 설치돼 있지 않아요 (설정 → 시간 및 언어 → 언어에서 한국어 추가)")
    if code != 0:
        raise OcrError((err.strip().splitlines() or ["글자 인식에 실패했어요"])[-1][:200])
    return "\n".join(line.rstrip() for line in out.splitlines()).strip()


# ---------------------------------------------------------------------------
# 클립보드 (텍스트 · 파일)
# ---------------------------------------------------------------------------
if IS_WIN:
    import ctypes.wintypes as wt
    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _u32.OpenClipboard.argtypes = [wt.HWND]
    _u32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    _u32.SetClipboardData.restype = wt.HANDLE
    _k32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    _k32.GlobalAlloc.restype = wt.HGLOBAL
    _k32.GlobalLock.argtypes = [wt.HGLOBAL]
    _k32.GlobalLock.restype = ctypes.c_void_p
    _k32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    _k32.GlobalFree.argtypes = [wt.HGLOBAL]


def _set_clip(fmt_data):
    """[(포맷, bytes)] 를 한 번에 클립보드에 넣는다."""
    import time
    for _ in range(10):
        if _u32.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        raise OSError("클립보드를 열 수 없어요")
    try:
        _u32.EmptyClipboard()
        for fmt, data in fmt_data:
            h = _k32.GlobalAlloc(0x0042, len(data))
            p = _k32.GlobalLock(h)
            ctypes.memmove(p, data, len(data))
            _k32.GlobalUnlock(h)
            if not _u32.SetClipboardData(fmt, h):
                _k32.GlobalFree(h)
    finally:
        _u32.CloseClipboard()


def copy_text(text):
    if not IS_WIN:
        raise OSError("Windows에서만 지원")
    _set_clip([(13, (text + "\0").encode("utf-16-le"))])  # CF_UNICODETEXT


def copy_files(paths, image=None):
    """파일을 클립보드에 넣는다 (탐색기 · 카톡 · 메일에 Ctrl+V). image 를 주면 이미지도 함께."""
    if not IS_WIN:
        raise OSError("Windows에서만 지원")
    import struct
    files = "".join(os.path.abspath(p) + "\0" for p in paths) + "\0"
    dropfiles = struct.pack("<IiiII", 20, 0, 0, 0, 1) + files.encode("utf-16-le")  # DROPFILES, fWide=1
    items = [(15, dropfiles)]  # CF_HDROP
    effect = _u32.RegisterClipboardFormatW("Preferred DropEffect")
    if effect:
        items.append((effect, struct.pack("<I", 1)))  # DROPEFFECT_COPY
    if image is not None:
        import io
        buf = io.BytesIO()
        image.convert("RGB").save(buf, "BMP")
        items.append((8, buf.getvalue()[14:]))  # CF_DIB
    _set_clip(items)
