# -*- coding: utf-8 -*-
"""
CaretDup 엔진 - 중복 파일 · 비슷한 사진 · 큰 파일 · 다운로드 찌꺼기 찾기

  - 중복 파일: 크기 → 앞뒤 일부 해시 → 전체 해시(BLAKE2b) 순으로 좁혀 내용이 똑같은 파일만 묶음
  - 비슷한 사진: 64비트 차이 해시(dHash)로 크기·화질·형식만 다른 사진을 묶음 (8조각 중 하나가 같은 것끼리만 비교)
  - 큰 파일: 정한 크기 이상인 파일을 큰 순서로
  - 다운로드 정리: 다 받은 설치 파일, 이미 푼 압축 파일, 받다 만 파일, '(1)' 같은 중복 다운로드
  - 지우기는 휴지통으로만 (되돌릴 수 있음). 클라우드에만 있는 파일(OneDrive 등)은 내려받지 않도록 건너뜀
"""
import hashlib
import os
import re
import sys
import time

IS_WIN = sys.platform == "win32"
HOME = os.path.expanduser("~")
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".heif"}
SKIP_DIRS = {"node_modules", "AppData", "$Recycle.Bin", "System Volume Information", "Windows", "Program Files",
             "Program Files (x86)", "ProgramData", ".git", "__pycache__", "Recovery", "$WinREAgent"}
# 클라우드에만 있는 파일(읽으면 내려받기가 시작됨)·오프라인·시스템 파일
ATTR_SKIP = 0x400000 | 0x40000 | 0x1000 | 0x4


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f}{u}" if u in ("B", "KB") else f"{n:.1f}{u}"
        n /= 1024


def known_folder(name):
    """Windows 알려진 폴더(다운로드·사진 등) 실제 위치. 바꿔 둔 위치(D:\\사진 등)도 따라감"""
    guid = {"Downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "Pictures": "My Pictures", "Documents": "Personal",
            "Desktop": "Desktop", "Videos": "My Video", "Music": "My Music"}.get(name)
    if IS_WIN and guid:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                v, _ = winreg.QueryValueEx(k, guid)
                p = os.path.expandvars(v)
                if os.path.isdir(p):
                    return p
        except OSError:
            pass
    p = os.path.join(HOME, name)
    return p if os.path.isdir(p) else None


def default_folders():
    out = []
    for n in ("Pictures", "Downloads", "Desktop", "Documents"):
        p = known_folder(n)
        if p and os.path.normcase(p) not in {os.path.normcase(x) for x in out}:
            out.append(p)
    return out


def walk(roots, cancel=None, progress=None, min_size=1, exts=None):
    """파일 목록 [{path,size,mtime}] — 숨김·시스템·클라우드 전용 파일과 시스템 폴더는 건너뜀"""
    seen, out = set(), []
    t0 = time.time()
    for root in roots:
        stack = [root]
        while stack:
            if cancel and cancel():
                return out
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.name.startswith(".") or e.is_symlink():
                                continue
                            if e.is_dir(follow_symlinks=False):
                                if e.name not in SKIP_DIRS:
                                    stack.append(e.path)
                                continue
                            st = e.stat(follow_symlinks=False)
                            if getattr(st, "st_file_attributes", 0) & ATTR_SKIP or st.st_size < min_size:
                                continue
                            if exts and os.path.splitext(e.name)[1].lower() not in exts:
                                continue
                            key = os.path.normcase(e.path)
                            if key in seen:
                                continue
                            seen.add(key)
                            out.append({"path": e.path, "size": st.st_size, "mtime": st.st_mtime})
                        except OSError:
                            continue
            except OSError:
                continue
            if progress and time.time() - t0 > 0.25:
                t0 = time.time()
                progress(None, f"파일 살펴보는 중… {len(out):,}개")
    return out


def _hash(path, part=None):
    h = hashlib.blake2b(digest_size=20)
    with open(path, "rb") as f:
        if part:
            h.update(f.read(part))
            try:
                f.seek(-part, 2)
            except OSError:
                pass
            h.update(f.read(part))
        else:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                h.update(b)
    return h.hexdigest()


def keep_score(it):
    """남길 파일 고르기: '(1)·복사본·copy'가 없고, 경로가 짧고, 오래된 것(원본일 가능성) 순"""
    name = os.path.basename(it["path"])
    copyish = bool(re.search(r"\(\d+\)|복사본|사본|copy|- 복사", name, re.I))
    return (copyish, len(it["path"]), it["mtime"])


def find_duplicates(roots, min_size=10 * 1024, cancel=None, progress=None):
    """내용이 똑같은 파일 묶음 [[item,...]] (낭비 큰 순)"""
    files = walk(roots, cancel, progress, min_size)
    by_size = {}
    for f in files:
        by_size.setdefault(f["size"], []).append(f)
    cands = [g for g in by_size.values() if len(g) > 1]
    total = sum(len(g) for g in cands) or 1
    done, groups, t0 = 0, [], time.time()
    for g in cands:
        if cancel and cancel():
            break
        quick = {}
        for f in g:
            try:
                quick.setdefault(_hash(f["path"], 65536), []).append(f)
            except OSError:
                pass
            done += 1
        for q in quick.values():
            if len(q) < 2:
                continue
            full = {}
            for f in q:
                if cancel and cancel():
                    break
                try:
                    full.setdefault(_hash(f["path"]) if f["size"] > 131072 else "s", []).append(f)
                except OSError:
                    pass
            groups += [sorted(x, key=keep_score) for x in full.values() if len(x) > 1]
        if progress and time.time() - t0 > 0.2:
            t0 = time.time()
            progress(done / total, f"내용 비교 중… {done:,}/{total:,}")
    groups.sort(key=lambda g: -g[0]["size"] * (len(g) - 1))
    return groups


def dhash(path, size=8):
    from PIL import Image, ImageOps
    if os.path.splitext(path)[1].lower() in (".heic", ".heif"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except Exception:  # noqa: BLE001
            return None
    with Image.open(path) as im:
        im.draft("L", (size * 16, size * 16))
        im = ImageOps.exif_transpose(im).convert("L").resize((size + 1, size), Image.LANCZOS)
        px = list(im.getdata())
    v = 0
    for r in range(size):
        for c in range(size):
            v = (v << 1) | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return v


def find_similar(roots, threshold=6, cancel=None, progress=None):
    """비슷한 사진 묶음 — 해밍 거리 threshold(≤7) 이하. 8조각 중 하나는 반드시 같으므로 그것끼리만 비교"""
    files = walk(roots, cancel, progress, 8 * 1024, IMG_EXT)
    hs, t0 = [], time.time()
    for i, f in enumerate(files):
        if cancel and cancel():
            break
        try:
            h = dhash(f["path"])
            if h is not None and h not in (0, (1 << 64) - 1):
                f["hash"] = h
                hs.append(f)
        except Exception:  # noqa: BLE001
            pass
        if progress and time.time() - t0 > 0.2:
            t0 = time.time()
            progress((i + 1) / max(1, len(files)), f"사진 비교 중… {i + 1:,}/{len(files):,}")
    parent = list(range(len(hs)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for band in range(8):
        buckets = {}
        for i, f in enumerate(hs):
            buckets.setdefault((f["hash"] >> (band * 8)) & 0xFF, []).append(i)
        for idx in buckets.values():
            if len(idx) < 2 or len(idx) > 4000:
                continue
            for a in range(len(idx)):
                ha = hs[idx[a]]["hash"]
                for b in range(a + 1, len(idx)):
                    if bin(ha ^ hs[idx[b]]["hash"]).count("1") <= threshold:
                        ra, rb = find(idx[a]), find(idx[b])
                        if ra != rb:
                            parent[ra] = rb
    groups = {}
    for i in range(len(hs)):
        groups.setdefault(find(i), []).append(hs[i])
    out = []
    for g in groups.values():
        if len(g) > 1:
            # 남길 사진: 해상도(파일 크기)가 큰 것
            out.append(sorted(g, key=lambda x: (-x["size"], keep_score(x))))
    out.sort(key=lambda g: -sum(x["size"] for x in g[1:]))
    return out


def find_big(roots, min_mb=100, limit=300, cancel=None, progress=None):
    files = walk(roots, cancel, progress, int(min_mb * 1024 * 1024))
    files.sort(key=lambda x: -x["size"])
    return files[:limit]


JUNK_PART = {".crdownload", ".part", ".partial", ".download", ".tmp", ".opdownload"}
JUNK_SETUP = {".exe", ".msi", ".msix", ".appx", ".dmg"}
JUNK_ARCH = {".zip", ".7z", ".rar", ".alz", ".egg", ".tar", ".gz"}


def find_junk(folder=None, setup_days=30, arch_days=90, cancel=None, progress=None):
    """다운로드 폴더 정리 후보 [{path,size,mtime,reason}]"""
    folder = folder or known_folder("Downloads")
    if not folder:
        return []
    now = time.time()
    items = walk([folder], cancel, progress, 1)
    names = {os.path.normcase(os.path.basename(x["path"])) for x in items}
    dirs = set()
    try:
        dirs = {os.path.normcase(e.name) for e in os.scandir(folder) if e.is_dir()}
    except OSError:
        pass
    out = []
    for it in items:
        p = it["path"]
        base = os.path.basename(p)
        stem, ext = os.path.splitext(base)
        ext = ext.lower()
        age = (now - it["mtime"]) / 86400
        reason = None
        if ext in JUNK_PART and age > 1:
            reason = "받다 만 파일"
        elif ext in JUNK_SETUP and age > setup_days:
            reason = f"설치 파일 · {int(age)}일 전"
        elif ext in JUNK_ARCH and os.path.normcase(stem) in dirs:
            reason = "이미 푼 압축 파일"
        elif ext in JUNK_ARCH and age > arch_days:
            reason = f"압축 파일 · {int(age)}일 전"
        else:
            m = re.match(r"^(.*?)\s?\((\d{1,2})\)$", stem)
            if m and os.path.normcase(m.group(1) + ext) in names:
                reason = "같은 이름으로 또 받은 파일"
        if reason:
            it["reason"] = reason
            out.append(it)
    out.sort(key=lambda x: -x["size"])
    return out


def auto_pick(groups):
    """묶음마다 첫 번째(남길 것)만 빼고 모두 고르기"""
    return {os.path.normcase(x["path"]) for g in groups for x in g[1:]}


def to_recycle_bin(paths):
    """휴지통으로 보내기 (되돌릴 수 있음). 실패한 파일 목록을 돌려줌"""
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        return []
    if not IS_WIN:
        failed = []
        for p in paths:
            try:
                os.remove(p)
            except OSError:
                failed.append(p)
        return failed
    import ctypes
    import ctypes.wintypes as wt

    class SHF(ctypes.Structure):
        _fields_ = [("hwnd", wt.HWND), ("wFunc", wt.UINT), ("pFrom", wt.LPCWSTR), ("pTo", wt.LPCWSTR),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wt.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wt.LPCWSTR)]
    for i in range(0, len(paths), 200):
        chunk = paths[i:i + 200]
        op = SHF(None, 3, "\0".join(chunk) + "\0\0", None, 0x40 | 0x10 | 0x400 | 0x4, False, None, None)  # 휴지통·확인창 없음
        ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return [p for p in paths if os.path.exists(p)]
