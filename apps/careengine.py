# -*- coding: utf-8 -*-
"""
CaretCare 엔진 — PC 보안 점검 + 최적화 (가볍게)
  - 보안: Microsoft Defender · 다른 백신 · 방화벽 · Windows 업데이트 · 사용자 계정 컨트롤을 PowerShell 한 번으로 읽는다
  - 검사: Defender 빠른 검사를 맡기고(권한이 없으면 Windows 보안 화면을 연다)
  - 정리: 임시 파일 · 브라우저 캐시 · 오류 보고서 · 휴지통 (os.scandir로 빠르게, 쓰는 중인 파일은 건너뜀)
  - 시작 프로그램: 내 계정 항목은 켜기·끄기(작업 관리자와 같은 방식), 서명 없는 항목 표시
  - 큰 파일: 바탕화면·문서·다운로드·동영상에서 큰 파일, 지울 땐 휴지통으로
  - 실행 중: 메모리·CPU를 많이 쓰는 프로그램
  - 레지스트리 청소 · 메모리 부스터 같은 효과 없는 기능은 넣지 않는다
"""
import json
import os
import subprocess
import sys
import time

IS_WIN = sys.platform == "win32"
NO_WINDOW = 0x08000000 if IS_WIN else 0
HOME = os.path.expanduser("~")
LOCAL = os.environ.get("LOCALAPPDATA") or os.path.join(HOME, "AppData", "Local")
ROAMING = os.environ.get("APPDATA") or os.path.join(HOME, "AppData", "Roaming")


def ps(script, timeout=40):
    if not IS_WIN:
        return 1, "", "not windows"
    import base64
    enc = base64.b64encode(("[Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + script).encode("utf-16-le")).decode()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
                           capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except Exception as ex:  # noqa: BLE001
        return 1, "", str(ex)


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f}{u}" if u in ("B", "KB") else f"{n:.1f}{u}"
        n /= 1024


# ---------------------------------------------------------------------------
# 보안 점검 (PowerShell 한 번)
# ---------------------------------------------------------------------------
_SEC_PS = r"""
$ErrorActionPreference='SilentlyContinue'
$o=@{}
$m=Get-MpComputerStatus
if($m){$o.def=@{on=[bool]$m.AntivirusEnabled; rt=[bool]$m.RealTimeProtectionEnabled; svc=[bool]$m.AMServiceEnabled;
  sigAge=[int]$m.AntivirusSignatureAge; quickAge=[int]$m.QuickScanAge; tamper=[bool]$m.IsTamperProtected;
  sigDate=("{0:yyyy-MM-dd}" -f $m.AntivirusSignatureLastUpdated)}}
$p=Get-MpPreference
if($p){$o.cfa=[int]$p.EnableControlledFolderAccess}
$o.av=@(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntivirusProduct | ForEach-Object{@{name=$_.displayName; state=[int]$_.productState}})
$o.fw=@(Get-NetFirewallProfile | ForEach-Object{@{name=[string]$_.Name; on=[bool]$_.Enabled}})
$h=Get-HotFix | Where-Object InstalledOn | Sort-Object InstalledOn -Descending | Select-Object -First 1
if($h){$o.upd=("{0:yyyy-MM-dd}" -f $h.InstalledOn)}
$o.uac=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System').EnableLUA
$t=Get-MpThreatDetection | Sort-Object InitialDetectionTime -Descending | Select-Object -First 5
$o.threats=@($t | ForEach-Object{@{id=[string]$_.ThreatID; when=("{0:yyyy-MM-dd}" -f $_.InitialDetectionTime); res=[string]$_.Resources}})
$o | ConvertTo-Json -Depth 4 -Compress
"""


def security_check():
    """반환: {"items": [{"key","title","ok": True/False/None,"detail","fix"}], "score": 0~100, "raw"}"""
    code, out, err = ps(_SEC_PS, timeout=45)
    try:
        d = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    except Exception:
        d = {}
    items = []
    av_other = [a for a in (d.get("av") or []) if a.get("name") and "defender" not in a["name"].lower()]
    other_on = [a["name"] for a in av_other if (a.get("state", 0) >> 12) & 0xF == 1]
    de = d.get("def")
    if other_on:
        items.append({"key": "av", "title": "백신", "ok": True, "detail": f"{', '.join(other_on)} 사용 중", "fix": None})
    elif de:
        ok = de.get("on") and de.get("rt")
        items.append({"key": "av", "title": "백신 (Microsoft Defender)", "ok": bool(ok),
                      "detail": "실시간 보호 켜짐" if ok else "실시간 보호가 꺼져 있어요", "fix": None if ok else "windowsdefender://threatsettings/"})
        age = de.get("sigAge", 0)
        items.append({"key": "sig", "title": "백신 최신 정보", "ok": age <= 3,
                      "detail": f"{de.get('sigDate', '')} 업데이트" + ("" if age <= 3 else f" · {age}일 지남"), "fix": None if age <= 3 else "windowsdefender://threat/"})
        qa = de.get("quickAge", 999)
        items.append({"key": "scan", "title": "최근 검사", "ok": qa <= 7,
                      "detail": "검사 기록 없음" if qa > 3650 else f"{qa}일 전", "fix": "scan" if qa > 7 else None})
    else:
        items.append({"key": "av", "title": "백신", "ok": None if not IS_WIN else False,
                      "detail": "백신 상태를 읽지 못했어요", "fix": "windowsdefender://threat/"})
    fw = d.get("fw") or []
    if fw:
        off = [f["name"] for f in fw if not f.get("on")]
        names = {"Domain": "도메인", "Private": "개인", "Public": "공용"}
        items.append({"key": "fw", "title": "방화벽", "ok": not off,
                      "detail": "모두 켜짐" if not off else "꺼진 네트워크: " + ", ".join(names.get(x, x) for x in off),
                      "fix": None if not off else "windowsdefender://network/"})
    if d.get("upd"):
        try:
            days = int((time.time() - time.mktime(time.strptime(d["upd"], "%Y-%m-%d"))) // 86400)
        except ValueError:
            days = 0
        items.append({"key": "upd", "title": "Windows 업데이트", "ok": days <= 45,
                      "detail": f"마지막 설치 {d['upd']}" + ("" if days <= 45 else f" · {days}일 지남"),
                      "fix": None if days <= 45 else "ms-settings:windowsupdate"})
    if "uac" in d:
        items.append({"key": "uac", "title": "사용자 계정 컨트롤", "ok": d["uac"] == 1,
                      "detail": "켜짐" if d["uac"] == 1 else "꺼져 있어요 (프로그램이 몰래 관리자 권한을 얻기 쉬워요)",
                      "fix": None if d["uac"] == 1 else "UserAccountControlSettings.exe"})
    if "cfa" in d:
        items.append({"key": "cfa", "title": "랜섬웨어 보호 (폴더 보호)", "ok": d["cfa"] == 1 or None,
                      "detail": "켜짐" if d["cfa"] == 1 else "꺼짐 · 켜면 문서·사진 폴더를 몰래 바꾸지 못해요 (선택)",
                      "fix": None if d["cfa"] == 1 else "windowsdefender://ransomwareprotection/"})
    th = [t for t in (d.get("threats") or []) if t.get("id")]
    if de is not None:
        items.append({"key": "threat", "title": "발견된 위협", "ok": not th,
                      "detail": "없음" if not th else f"최근 {len(th)}건 (마지막 {th[0].get('when', '')})",
                      "fix": None if not th else "windowsdefender://history/"})
    graded = [i for i in items if i["ok"] is not None]
    score = round(100 * sum(1 for i in graded if i["ok"]) / len(graded)) if graded else 0
    return {"items": items, "score": score}


def quick_scan():
    """Defender 빠른 검사. 반환: "done" · "opened"(권한이 없어 Windows 보안 화면을 엶) · 오류 글"""
    if not IS_WIN:
        return "Windows에서만 할 수 있어요."
    code, out, err = ps("Start-MpScan -ScanType QuickScan; 'OK'", timeout=3600)
    if code == 0 and "OK" in out:
        return "done"
    open_uri("windowsdefender://threat/")
    return "opened"


def open_uri(u):
    try:
        if IS_WIN:
            os.startfile(u)
        else:
            subprocess.Popen(["xdg-open", u])
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 용량 정리
# ---------------------------------------------------------------------------
def _browser_caches():
    out = []
    for name, base in (("Chrome", os.path.join(LOCAL, "Google", "Chrome", "User Data")),
                       ("Edge", os.path.join(LOCAL, "Microsoft", "Edge", "User Data")),
                       ("Whale", os.path.join(LOCAL, "Naver", "Naver Whale", "User Data"))):
        if not os.path.isdir(base):
            continue
        for prof in os.listdir(base):
            if prof == "Default" or prof.startswith("Profile "):
                for sub in (("Cache", "Cache_Data"), ("Code Cache",), ("GPUCache",), ("Service Worker", "CacheStorage")):
                    p = os.path.join(base, prof, *sub)
                    if os.path.isdir(p):
                        out.append(p)
    ff = os.path.join(LOCAL, "Mozilla", "Firefox", "Profiles")
    if os.path.isdir(ff):
        for prof in os.listdir(ff):
            p = os.path.join(ff, prof, "cache2")
            if os.path.isdir(p):
                out.append(p)
    return out


def clean_targets():
    tmp = os.environ.get("TEMP") or os.path.join(LOCAL, "Temp")
    return [
        {"key": "temp", "title": "임시 파일", "desc": "프로그램이 쓰고 남긴 파일 (하루 지난 것만)", "paths": [tmp], "min_age": 86400, "on": True},
        {"key": "browser", "title": "브라우저 캐시", "desc": "크롬·엣지·웨일·파이어폭스가 저장해 둔 웹페이지 조각 (로그인은 그대로)",
         "paths": _browser_caches(), "min_age": 0, "on": True, "note": "브라우저를 닫고 정리하면 더 많이 지워져요"},
        {"key": "thumbs", "title": "미리보기 그림 캐시", "desc": "탐색기 썸네일 (필요하면 다시 만들어져요)",
         "paths": [os.path.join(LOCAL, "Microsoft", "Windows", "Explorer")], "pattern": ("thumbcache_", "iconcache_"), "min_age": 0, "on": False},
        {"key": "wer", "title": "오류 보고서 · 충돌 기록", "desc": "프로그램이 멈췄을 때 남은 보고서",
         "paths": [os.path.join(LOCAL, "Microsoft", "Windows", "WER"), os.path.join(LOCAL, "CrashDumps")], "min_age": 0, "on": True},
        {"key": "recycle", "title": "휴지통", "desc": "휴지통에 들어 있는 파일 (비우면 되돌릴 수 없어요)", "paths": [], "min_age": 0, "on": False},
    ]


def _walk_size(path, min_age=0, pattern=None, collect=None, cancel=None):
    """os.scandir로 크기 합계. collect가 리스트면 지울 파일 경로를 모은다."""
    total, n, now = 0, 0, time.time()
    stack = [path]
    while stack:
        if cancel and cancel():
            break
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if not pattern:
                                stack.append(e.path)
                            continue
                        if pattern and not e.name.lower().startswith(pattern):
                            continue
                        st = e.stat(follow_symlinks=False)
                        if min_age and now - st.st_mtime < min_age:
                            continue
                        total += st.st_size
                        n += 1
                        if collect is not None:
                            collect.append((e.path, st.st_size))
                    except OSError:
                        continue
        except OSError:
            continue
    return total, n


def recycle_info():
    if not IS_WIN:
        return 0, 0
    import ctypes
    import ctypes.wintypes as wt

    class Q(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]
    q = Q()
    q.cbSize = ctypes.sizeof(Q)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(q)) == 0:
        return q.i64Size, q.i64NumItems
    return 0, 0


def scan_clean(progress=None, cancel=None):
    res = []
    targets = clean_targets()
    for i, t in enumerate(targets):
        if t["key"] == "recycle":
            size, n = recycle_info()
        else:
            size = n = 0
            for p in t["paths"]:
                s, c = _walk_size(p, t.get("min_age", 0), t.get("pattern"), cancel=cancel)
                size, n = size + s, n + c
        t = dict(t, size=size, count=n)
        res.append(t)
        if progress:
            progress((i + 1) / len(targets))
    return res


def run_clean(targets, progress=None, cancel=None):
    """반환: (지운 크기, 지운 개수, 건너뛴 개수)"""
    freed = deleted = skipped = 0
    for i, t in enumerate(targets):
        if cancel and cancel():
            break
        if t["key"] == "recycle":
            size, n = recycle_info()
            if IS_WIN and n:
                import ctypes
                if ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7) == 0:  # 확인창·진행창·소리 없이
                    freed, deleted = freed + size, deleted + n
            continue
        files = []
        for p in t["paths"]:
            _walk_size(p, t.get("min_age", 0), t.get("pattern"), collect=files, cancel=cancel)
        for path, size in files:
            try:
                os.remove(path)
                freed += size
                deleted += 1
            except OSError:
                skipped += 1  # 쓰는 중인 파일
        if not t.get("pattern"):
            for p in t["paths"]:
                _remove_empty_dirs(p)
        if progress:
            progress((i + 1) / len(targets))
    return freed, deleted, skipped


def _remove_empty_dirs(root):
    for d, dirs, files in os.walk(root, topdown=False):
        if d == root:
            continue
        try:
            os.rmdir(d)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# 시작 프로그램
# ---------------------------------------------------------------------------
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"


def _exe_of(cmd):
    cmd = os.path.expandvars(cmd or "").strip()
    if cmd.startswith('"'):
        return cmd[1:].split('"', 1)[0]
    low = cmd.lower()
    for ext in (".exe", ".bat", ".cmd", ".lnk"):
        i = low.find(ext)
        if i > 0:
            return cmd[: i + len(ext)]
    return cmd.split(" ")[0]


def startup_items():
    """반환: [{"name","cmd","exe","scope":"user"/"machine"/"folder","enabled","can_toggle","signed"}]"""
    if not IS_WIN:
        return []
    import winreg
    items = []

    def approved(root, sub, name):
        try:
            with winreg.OpenKey(root, APPROVED + "\\" + sub) as k:
                v, _ = winreg.QueryValueEx(k, name)
                return not (len(v) and v[0] & 1)  # 홀수(03 등)면 꺼짐
        except OSError:
            return True
    for root, scope in ((winreg.HKEY_CURRENT_USER, "user"), (winreg.HKEY_LOCAL_MACHINE, "machine")):
        for view in ((0,) if scope == "user" else (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY)):
            try:
                k = winreg.OpenKey(root, RUN, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with k:
                i = 0
                while True:
                    try:
                        name, cmd, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    i += 1
                    if any(x["name"] == name and x["scope"] == scope for x in items):
                        continue
                    sub = "Run" if (scope == "user" or view == winreg.KEY_WOW64_64KEY) else "Run32"
                    items.append({"name": name, "cmd": str(cmd), "exe": _exe_of(str(cmd)), "scope": scope,
                                  "enabled": approved(root, sub, name), "can_toggle": scope == "user", "sub": sub})
    folder = os.path.join(ROAMING, r"Microsoft\Windows\Start Menu\Programs\Startup")
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            if f.lower() == "desktop.ini":
                continue
            items.append({"name": os.path.splitext(f)[0], "cmd": os.path.join(folder, f), "exe": os.path.join(folder, f),
                          "scope": "folder", "enabled": approved(winreg.HKEY_CURRENT_USER, "StartupFolder", f),
                          "can_toggle": True, "sub": "StartupFolder", "file": f})
    _add_signers(items)
    return items


def _add_signers(items):
    """실행 파일의 디지털 서명(만든 회사)을 한 번에 읽는다."""
    exes = [i["exe"] for i in items if i["exe"].lower().endswith(".exe") and os.path.exists(i["exe"])]
    if not exes:
        return
    lst = ",".join("'" + e.replace("'", "''") + "'" for e in exes)
    code, out, _ = ps("$r=@{}; foreach($f in @(" + lst + ")){ $s=Get-AuthenticodeSignature -LiteralPath $f;"
                      " $n=''; if($s.SignerCertificate){$n=($s.SignerCertificate.Subject -split ',')[0] -replace '^CN=','' -replace '\"',''};"
                      " $r[$f]=@{ok=($s.Status -eq 'Valid'); by=$n} }; $r | ConvertTo-Json -Compress", timeout=40)
    try:
        d = json.loads(out.strip().splitlines()[-1])
    except Exception:
        return
    for i in items:
        s = d.get(i["exe"])
        if s is not None:
            i["signed"], i["publisher"] = bool(s.get("ok")), s.get("by", "")


def set_startup(item, on):
    """내 계정 항목만: 작업 관리자와 같은 StartupApproved 값으로 켜기·끄기 (항목은 지우지 않음)"""
    if not IS_WIN or not item.get("can_toggle"):
        return False
    import struct
    import winreg
    val = item["file"] if item["scope"] == "folder" else item["name"]
    data = (b"\x02" if on else b"\x03") + b"\x00" * 3 + (b"\x00" * 8 if on else struct.pack("<Q", int((time.time() + 11644473600) * 1e7)))
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APPROVED + "\\" + item["sub"]) as k:
        winreg.SetValueEx(k, val, 0, winreg.REG_BINARY, data)
    item["enabled"] = on
    return True


# ---------------------------------------------------------------------------
# 큰 파일
# ---------------------------------------------------------------------------
def user_folders():
    out = []
    for name in ("Desktop", "Documents", "Downloads", "Videos", "Pictures", "Music"):
        p = os.path.join(HOME, name)
        if os.path.isdir(p):
            out.append(p)
    od = os.path.join(HOME, "OneDrive")
    for name in ("바탕 화면", "문서", "Desktop", "Documents"):
        p = os.path.join(od, name)
        if os.path.isdir(p):
            out.append(p)
    return out


def big_files(min_mb=100, limit=60, cancel=None, progress=None, folders=None):
    min_b = min_mb * 1024 * 1024
    found = []
    roots = folders or user_folders()
    for i, root in enumerate(roots):
        stack = [root]
        while stack:
            if cancel and cancel():
                break
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.name.startswith(".") or e.is_symlink():
                                continue
                            if e.is_dir(follow_symlinks=False):
                                if e.name not in ("node_modules", "AppData"):
                                    stack.append(e.path)
                                continue
                            st = e.stat(follow_symlinks=False)
                            if st.st_size >= min_b:
                                if getattr(st, "st_file_attributes", 0) & 0x400000:  # 클라우드에만 있는 파일
                                    continue
                                found.append({"path": e.path, "size": st.st_size, "mtime": st.st_mtime})
                        except OSError:
                            continue
            except OSError:
                continue
        if progress:
            progress((i + 1) / len(roots))
    found.sort(key=lambda x: -x["size"])
    return found[:limit]


def to_recycle_bin(paths):
    """휴지통으로 보내기 (되돌릴 수 있음)"""
    if not IS_WIN:
        for p in paths:
            os.remove(p)
        return True
    import ctypes
    import ctypes.wintypes as wt

    class SHF(ctypes.Structure):
        _fields_ = [("hwnd", wt.HWND), ("wFunc", wt.UINT), ("pFrom", wt.LPCWSTR), ("pTo", wt.LPCWSTR),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wt.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wt.LPCWSTR)]
    op = SHF(None, 3, "\0".join(paths) + "\0\0", None, 0x40 | 0x10 | 0x400 | 0x4, False, None, None)  # 휴지통·확인창 없음
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0


# ---------------------------------------------------------------------------
# 실행 중인 프로그램 · 최근 설치
# ---------------------------------------------------------------------------
def heavy_processes(limit=15):
    try:
        import psutil
    except ImportError:
        return [], {}
    procs = {}
    for p in psutil.process_iter(["name", "memory_info", "username"]):
        try:
            p.cpu_percent(None)
            procs[p.pid] = p
        except (psutil.Error, OSError):
            pass
    time.sleep(0.6)
    rows = {}
    me = os.environ.get("USERNAME", "").lower()
    for pid, p in procs.items():
        try:
            name = p.info["name"] or "?"
            if pid in (0, 4) or name.lower() in ("system idle process", "system", "registry", "memory compression"):
                continue
            mem = p.info["memory_info"].rss if p.info["memory_info"] else 0
            cpu = p.cpu_percent(None) / (psutil.cpu_count() or 1)
            mine = bool(p.info.get("username")) and me in (p.info["username"] or "").lower()
            r = rows.setdefault(name.lower(), {"name": name, "mem": 0, "cpu": 0.0, "pids": [], "mine": mine})
            r["mem"] += mem
            r["cpu"] += cpu
            r["pids"].append(pid)
            r["mine"] = r["mine"] or mine
        except (psutil.Error, OSError):
            continue
    vm = psutil.virtual_memory()
    out = sorted(rows.values(), key=lambda r: -(r["mem"] + r["cpu"] * 50e6))[:limit]
    return out, {"total": vm.total, "used": vm.total - vm.available, "pct": vm.percent,
                 "cpu": psutil.cpu_percent(None)}


def end_process(pids):
    try:
        import psutil
        for pid in pids:
            psutil.Process(pid).terminate()
        return True
    except Exception:
        return False


def recent_installs(days=30):
    if not IS_WIN:
        return []
    import winreg
    out, seen = [], set()
    cutoff = time.strftime("%Y%m%d", time.localtime(time.time() - days * 86400))
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                k = winreg.OpenKey(root, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                            def g(n):
                                try:
                                    return str(winreg.QueryValueEx(s, n)[0])
                                except OSError:
                                    return ""
                            name, date = g("DisplayName"), g("InstallDate")
                            if not name or g("SystemComponent") == "1" or not date or date < cutoff or name in seen:
                                continue
                            seen.add(name)
                            out.append({"name": name, "date": f"{date[:4]}-{date[4:6]}-{date[6:8]}",
                                        "publisher": g("Publisher")})
                    except OSError:
                        continue
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def disk_usage():
    import shutil
    root = os.environ.get("SystemDrive", "C:") + "\\" if IS_WIN else "/"
    u = shutil.disk_usage(root)
    return {"drive": root, "total": u.total, "free": u.free, "used": u.total - u.free}


# ---------------------------------------------------------------------------
# 광고 없애기
#   1) 화면 구석에 뜨는 광고 창 찾기·닫기 (누를 때 또는 '기다렸다 잡기' 동안만, 상주 감시 없음)
#   2) 그 광고를 띄운 프로그램: 끄고, 시작 프로그램·예약 작업에서 다시 안 켜지게
#   3) 예약 작업 목록 (Microsoft 것 제외) 켜기·끄기
#   4) Windows 자체 광고·추천 끄기 (HKCU 값만, 되돌리기 가능)
# ---------------------------------------------------------------------------
SAFE_PROCS = {"explorer.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe", "searchhost.exe", "searchapp.exe",
              "textinputhost.exe", "lockapp.exe", "applicationframehost.exe", "systemsettings.exe", "dwm.exe",
              "caretcare.exe", "caretcapture.exe", "caretimage.exe", "caretpdf.exe", "caretzip.exe", "python.exe", "pythonw.exe",
              "taskmgr.exe", "securityhealthsystray.exe", "ctfmon.exe", "widgets.exe", "phoneexperiencehost.exe"}
SAFE_CLASSES = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow", "Windows.UI.Core.CoreWindow",
                "Progman", "WorkerW", "tooltips_class32", "TopLevelWindowForOverflowXamlIsland", "XamlExplorerHostIslandWindow"}


def ad_windows(signers=True):
    """화면 아래 구석에 떠 있는 작은 창(광고 팝업)을 찾는다. 반환: [{hwnd,title,cls,pid,exe,name,corner,w,h}]"""
    if not IS_WIN:
        return []
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    try:
        import psutil
    except ImportError:
        psutil = None

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
    work = RECT()
    u32.SystemParametersInfoW(0x30, 0, ctypes.byref(work), 0)  # SPI_GETWORKAREA (주 모니터)
    vw = u32.GetSystemMetrics(78) or (work.r - work.l)  # 가상 화면 전체 너비
    out = []
    me = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        try:
            if not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
                return True
            rc = RECT()
            u32.GetWindowRect(hwnd, ctypes.byref(rc))
            w, h = rc.r - rc.l, rc.b - rc.t
            if not (120 <= w <= AD_MAX_W and 60 <= h <= AD_MAX_H):
                return True
            near_bottom = rc.b >= work.b - 140 and rc.b <= work.b + 60
            right = rc.r >= work.r - 90 or (vw and rc.r >= vw - 90)
            left = rc.l <= work.l + 90 or rc.l <= u32.GetSystemMetrics(76) + 90  # SM_XVIRTUALSCREEN
            if not near_bottom or not (right or left):
                return True
            buf = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, buf, 256)
            cls = buf.value
            if cls in SAFE_CLASSES:
                return True
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == me:
                return True
            exe = name = ""
            if psutil:
                try:
                    p = psutil.Process(pid.value)
                    name, exe = p.name(), p.exe()
                except (psutil.Error, OSError):
                    pass
            if name.lower() in SAFE_PROCS or exe.lower().startswith(os.environ.get("WINDIR", r"C:\Windows").lower()):
                return True
            tbuf = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, tbuf, 256)
            ex = u32.GetWindowLongW(hwnd, -20)
            out.append({"hwnd": int(hwnd), "title": tbuf.value, "cls": cls, "pid": pid.value, "exe": exe,
                        "name": name or "?", "corner": "오른쪽 아래" if right else "왼쪽 아래", "w": w, "h": h,
                        "topmost": bool(ex & 0x8)})
        except Exception:
            pass
        return True
    u32.EnumWindows(cb, 0)
    if signers:
        _add_signers(out)
    return out


WEB_CLASSES = ("Internet Explorer_Server", "Shell Embedding", "Shell DocObject View", "Chrome_WidgetWin", "Chrome_RenderWidgetHostHWND",
               "CefBrowserWindow", "WebViewHost", "Intermediate D3D Window", "AtlAxWin", "MozillaWindowClass")
AD_MAX_W, AD_MAX_H = 1100, 900


def _win_api():
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

    def rect(h):
        rc = RECT()
        u32.GetWindowRect(h, ctypes.byref(rc))
        return rc.l, rc.t, rc.r, rc.b

    def cls(h):
        buf = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(h, buf, 256)
        return buf.value

    def text(h):
        buf = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(h, buf, 256)
        return buf.value

    def pid(h):
        d = wintypes.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(d))
        return d.value
    return ctypes, wintypes, u32, rect, cls, text, pid


def _proc(pid_):
    try:
        import psutil
        p = psutil.Process(pid_)
        return p.name(), p.exe()
    except Exception:
        return "", ""


def _is_web(c):
    import re
    return (any(c.startswith(w) for w in WEB_CLASSES) or bool(re.search(r"(?i)advert|banner", c))
            or bool(re.search(r"Ad[A-Z0-9_]|Ad$|AD[A-Z_]|(^|[_\W])ad([_\W\d]|$)", c)))


def inapp_ads(signers=True):
    """다른 프로그램 창 안쪽 아래 구석에 붙은 광고 칸(웹 화면으로 띄우는 것)을 찾는다.
    프로그램을 끄지 않고 그 칸만 숨길 수 있다. 반환 항목에 kind="inapp", root(바깥 창)."""
    if not IS_WIN:
        return []
    ctypes, wintypes, u32, rect, cls, text, pid = _win_api()
    me = os.getpid()
    windir = os.environ.get("WINDIR", r"C:\Windows").lower()
    out = []
    roots = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def top(h, _):
        try:
            if u32.IsWindowVisible(h) and not u32.IsIconic(h):
                l, t, r, b = rect(h)
                if (r - l) > AD_MAX_W or (b - t) > AD_MAX_H:  # 큰 창(프로그램 본 창)만
                    roots.append(int(h))
        except Exception:
            pass
        return True
    u32.EnumWindows(top, 0)
    for root in roots:
        try:
            if cls(root) in SAFE_CLASSES or pid(root) == me:
                continue
            name, exe = _proc(pid(root))
            if name.lower() in SAFE_PROCS or exe.lower().startswith(windir):
                continue
            rl, rt, rr, rb = rect(root)
            found = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def child(h, _):
                try:
                    if not u32.IsWindowVisible(h):
                        return True
                    l, t, r, b = rect(h)
                    w, hh = r - l, b - t
                    if not (150 <= w <= AD_MAX_W * 0.6 and 90 <= hh <= AD_MAX_H * 0.8):
                        return True
                    if w > (rr - rl) * 0.5:  # 창 너비의 절반을 넘으면 본문일 가능성
                        return True
                    if not _is_web(cls(h)):
                        return True
                    near_b = b >= rb - 160
                    left, right = l <= rl + 60, r >= rr - 60
                    if near_b and (left or right):
                        found.append((int(h), l, t, r, b, "왼쪽 아래" if left else "오른쪽 아래"))
                except Exception:
                    pass
                return True
            u32.EnumChildWindows(root, child, 0)
            # 안쪽에 겹친 것은 바깥 것 하나만
            found.sort(key=lambda x: -((x[3] - x[1]) * (x[4] - x[2])))
            kept = []
            for f in found:
                if any(k[1] <= f[1] and k[2] <= f[2] and k[3] >= f[3] and k[4] >= f[4] for k in kept):
                    continue
                kept.append(f)
            for h, l, t, r, b, corner in kept:
                out.append({"hwnd": h, "root": root, "kind": "inapp", "title": text(root), "cls": cls(h), "pid": pid(root),
                            "exe": exe, "name": name or "?", "corner": "창 안 " + corner, "w": r - l, "h": b - t, "topmost": False})
        except Exception:
            continue
    if signers:
        _add_signers(out)
    return out


def all_ads(signers=True):
    """구석에 떠 있는 광고 창 + 프로그램 안 광고 칸."""
    a = ad_windows(signers=False)
    try:
        a += inapp_ads(signers=False)
    except Exception:
        pass
    if signers:
        _add_signers(a)
    return a


def window_at_cursor():
    """마우스가 올라가 있는 창을 광고 후보로 돌려준다(클릭하지 않는다).
    작은 바깥 창이면 그 창(닫기 가능), 큰 프로그램 창 안이면 광고 크기의 가장 바깥 칸(숨기기)."""
    if not IS_WIN:
        return None
    ctypes, wintypes, u32, rect, cls, text, pid = _win_api()

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    pt = POINT()
    u32.GetCursorPos(ctypes.byref(pt))
    u32.WindowFromPoint.argtypes = [POINT]
    u32.WindowFromPoint.restype = wintypes.HWND
    u32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
    u32.GetAncestor.restype = wintypes.HWND
    u32.GetParent.argtypes = [wintypes.HWND]
    u32.GetParent.restype = wintypes.HWND
    h = u32.WindowFromPoint(pt)
    if not h:
        return None
    root = u32.GetAncestor(h, 2)  # GA_ROOT
    if not root:
        return None
    if pid(root) == os.getpid() or cls(root) in SAFE_CLASSES:
        return {"error": "self"}
    name, exe = _proc(pid(root))
    windir = os.environ.get("WINDIR", r"C:\Windows").lower()
    if name.lower() in SAFE_PROCS or exe.lower().startswith(windir):
        return {"error": "system", "name": name}
    l, t, r, b = rect(root)
    if (r - l) <= AD_MAX_W and (b - t) <= AD_MAX_H:
        res = {"hwnd": int(root), "kind": "popup", "corner": "직접 고름", "w": r - l, "h": b - t,
               "title": text(root), "cls": cls(root), "pid": pid(root), "exe": exe, "name": name or "?", "topmost": False}
    else:
        best = None
        cur = h
        while cur and int(cur) != int(root):
            cl, ct, cr, cb = rect(cur)
            if (cr - cl) <= AD_MAX_W * 0.6 and (cb - ct) <= AD_MAX_H * 0.8 and (cr - cl) <= (r - l) * 0.5:
                best = cur
            else:
                break
            cur = u32.GetParent(cur)
        if not best:
            return {"error": "big", "name": name}
        cl, ct, cr, cb = rect(best)
        res = {"hwnd": int(best), "root": int(root), "kind": "inapp", "corner": "직접 고름(창 안)", "w": cr - cl, "h": cb - ct,
               "title": text(root), "cls": cls(best), "pid": pid(root), "exe": exe, "name": name or "?", "topmost": False}
    _add_signers([res])
    return res


def hide_window(hwnd):
    """다른 프로그램 안의 광고 칸을 숨긴다(파일은 건드리지 않음, 프로그램을 다시 켜면 다시 보일 수 있음)."""
    if not IS_WIN:
        return False
    import ctypes
    ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    return True


def close_window(hwnd):
    if not IS_WIN:
        return False
    import ctypes
    return bool(ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0))  # WM_CLOSE


def scheduled_tasks():
    """Microsoft 것이 아닌 예약 작업. 반환: [{path,name,state,exe,args,author}]"""
    code, out, _ = ps(
        "Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\\Microsoft\\*' } | ForEach-Object {"
        " $a=$_.Actions | Select-Object -First 1;"
        " [pscustomobject]@{path=$_.TaskPath; name=$_.TaskName; state=[string]$_.State; exe=[string]$a.Execute; args=[string]$a.Arguments; author=[string]$_.Author} }"
        " | ConvertTo-Json -Compress", timeout=40)
    try:
        d = json.loads(out.strip().splitlines()[-1]) if out.strip() else []
    except Exception:
        return []
    if isinstance(d, dict):
        d = [d]
    rows = []
    for t in d:
        exe = os.path.expandvars((t.get("exe") or "").strip('"'))
        rows.append({"path": t.get("path") or "\\", "name": t.get("name") or "", "state": t.get("state") or "",
                     "enabled": (t.get("state") or "").lower() != "disabled", "exe": exe, "args": t.get("args") or "",
                     "author": t.get("author") or ""})
    _add_signers(rows)
    return rows


def set_task(task, on):
    """예약 작업 켜기·끄기. 내 계정으로 만든 작업은 바로, 모든 사용자용은 관리자 권한이 필요할 수 있다."""
    verb = "Enable-ScheduledTask" if on else "Disable-ScheduledTask"
    p = task["path"].replace("'", "''")
    n = task["name"].replace("'", "''")
    code, out, err = ps(f"{verb} -TaskPath '{p}' -TaskName '{n}' -ErrorAction Stop | Out-Null; 'ok'", timeout=30)
    ok = "ok" in out
    if ok:
        task["enabled"] = on
    return ok


def block_ad_source(exe, pid=None):
    """광고를 띄운 프로그램을 끄고, 같은 실행 파일을 켜는 시작 프로그램·예약 작업을 끈다.
    반환: {"killed":bool, "startup":[이름], "tasks":[이름], "need_admin":[이름]}"""
    res = {"killed": False, "startup": [], "tasks": [], "need_admin": []}
    if not exe:
        return res
    low = os.path.normcase(exe)
    try:
        import psutil
        for p in psutil.process_iter(["exe"]):
            try:
                if p.info["exe"] and os.path.normcase(p.info["exe"]) == low:
                    p.terminate()
                    res["killed"] = True
            except (psutil.Error, OSError):
                pass
    except ImportError:
        if pid:
            res["killed"] = end_process([pid])
    for it in startup_items():
        if os.path.normcase(it.get("exe", "")) == low and it["enabled"]:
            if it["can_toggle"] and set_startup(it, False):
                res["startup"].append(it["name"])
            elif not it["can_toggle"]:
                res["need_admin"].append(it["name"])
    for t in scheduled_tasks():
        if os.path.normcase(t["exe"]) == low and t["enabled"]:
            (res["tasks"] if set_task(t, False) else res["need_admin"]).append(t["name"])
    return res


# Windows 자체 광고·추천 (값 이름, 끈 상태 값). 모두 내 계정(HKCU) 설정이라 관리자 권한이 필요 없다.
CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
WIN_ADS = [
    ("시작 메뉴 추천 앱", CDM, "SubscribedContent-338388Enabled", 0),
    ("팁과 요령 알림", CDM, "SubscribedContent-338389Enabled", 0),
    ("업데이트 뒤 '새 기능' 화면", CDM, "SubscribedContent-310093Enabled", 0),
    ("설정 앱 속 추천", CDM, "SubscribedContent-338393Enabled", 0),
    ("설정 앱 속 추천 (2)", CDM, "SubscribedContent-353694Enabled", 0),
    ("설정 앱 속 추천 (3)", CDM, "SubscribedContent-353696Enabled", 0),
    ("앱 자동 설치 추천", CDM, "SilentInstalledAppsEnabled", 0),
    ("시작 메뉴 제안", CDM, "SystemPaneSuggestionsEnabled", 0),
    ("잠금 화면 광고·재미있는 정보", CDM, "RotatingLockScreenOverlayEnabled", 0),
    ("파일 탐색기 속 광고(동기화 알림)", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ShowSyncProviderNotifications", 0),
    ("시작 메뉴 '추천' 항목 (Windows 11)", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "Start_IrisRecommendations", 0),
    ("'설정 마무리' 권유 화면", r"Software\Microsoft\Windows\CurrentVersion\UserProfileEngagement", "ScoobeSystemSettingEnabled", 0),
    ("맞춤 광고용 광고 ID", r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", 0),
]


def win_ads_state():
    """반환: [{"label","on"}]  on=True면 광고가 켜져 있음(값이 없으면 Windows 기본값=켜짐)"""
    if not IS_WIN:
        return [{"label": a[0], "on": True} for a in WIN_ADS]
    import winreg
    rows = []
    for lab, key, name, off in WIN_ADS:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                v, _ = winreg.QueryValueEx(k, name)
                rows.append({"label": lab, "on": v != off})
        except OSError:
            rows.append({"label": lab, "on": True})
    return rows


def set_win_ads(off=True, only=None):
    """Windows 광고·추천 끄기/되돌리기. only: WIN_ADS 번호 목록(없으면 전부).
    끄기 전 값을 항목별로 저장해 두었다가 되돌리기에 쓴다."""
    if not IS_WIN:
        return 0
    import winreg
    bk = os.path.join(LOCAL, "caretsoft", "CaretCare", "winads_backup.json")
    try:
        backup = json.load(open(bk, encoding="utf-8"))
    except Exception:
        backup = {}
    idx = range(len(WIN_ADS)) if only is None else [i for i in only if 0 <= i < len(WIN_ADS)]
    n = 0
    for i in idx:
        lab, key, name, val = WIN_ADS[i]
        bkey = key + "|" + name
        if off:
            if bkey not in backup:
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                        backup[bkey] = winreg.QueryValueEx(k, name)[0]
                except OSError:
                    backup[bkey] = None
            try:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
                    winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
                n += 1
            except OSError:
                pass
        else:
            old = backup.pop(bkey, None)
            try:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
                    if old is None or old == val:
                        # 원래 값이 없었거나 이미 꺼져 있었으면 Windows 기본값(켜짐)으로
                        try:
                            winreg.DeleteValue(k, name)
                        except OSError:
                            pass
                        if old == val:
                            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, 1)
                    else:
                        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(old))
                n += 1
            except OSError:
                pass
    try:
        os.makedirs(os.path.dirname(bk), exist_ok=True)
        if backup:
            json.dump(backup, open(bk, "w", encoding="utf-8"))
        elif os.path.exists(bk):
            os.remove(bk)
    except OSError:
        pass
    return n


def browser_notify_pages():
    """사이트 '알림 허용'으로 오른쪽 아래에 뜨는 광고를 끄는 브라우저 설정 화면. 반환: [(이름, exe, 주소)]"""
    if not IS_WIN:
        return []
    import winreg
    out = []
    for name, exe_name, url in (("크롬", "chrome.exe", "chrome://settings/content/notifications"),
                                ("엣지", "msedge.exe", "edge://settings/content/notifications"),
                                ("웨일", "whale.exe", "whale://settings/content/notifications")):
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(root, r"Software\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + exe_name) as k:
                    exe = winreg.QueryValueEx(k, "")[0]
                    if os.path.exists(exe):
                        out.append((name, exe, url))
                        break
            except OSError:
                continue
    return out


def open_browser_page(exe, url):
    try:
        subprocess.Popen([exe, url], creationflags=NO_WINDOW)
        return True
    except Exception:
        return False
