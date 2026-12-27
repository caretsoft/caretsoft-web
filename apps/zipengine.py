# -*- coding: utf-8 -*-
"""
CaretZip 엔진 — 압축 풀기 · 압축하기
  - ZIP: 파이썬 zipfile로 직접 읽어 한글 파일명(CP949·UTF-8·맥 NFD)을 자동으로 바로잡는다
  - 7Z · RAR · TAR · GZ · ISO 등: 함께 설치되는 7-Zip 엔진(7z.exe)으로 처리
  - 압축하기: ZIP(기본, UTF-8 이름) · 7Z, 비밀번호(AES-256)는 7-Zip 엔진
  - 원본은 절대 바꾸지 않고, 같은 이름이 있으면 '(2)'를 붙여 새로 만든다
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile

IS_WIN = sys.platform == "win32"
NO_WINDOW = 0x08000000 if IS_WIN else 0

ARCHIVE_EXTS = {".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".tbz2", ".xz", ".txz", ".zst",
                ".cab", ".iso", ".lzh", ".lha", ".arj", ".z", ".wim", ".jar", ".apk", ".zipx"}
UNSUPPORTED = {".alz": "알집(ALZ)", ".egg": "알집(EGG)"}
JUNK = re.compile(r"(^|/)(__MACOSX/|\._[^/]*$|\.DS_Store$|Thumbs\.db$|desktop\.ini$)", re.I)


class NeedPassword(Exception):
    pass


class EngineError(Exception):
    pass


def is_archive(path):
    p = path.lower()
    if p.endswith((".tar.gz", ".tar.bz2", ".tar.xz")):
        return True
    ext = os.path.splitext(p)[1]
    if re.search(r"\.(7z|zip|rar)\.0*1$|\.part0*1\.rar$|\.z01$", p):
        return True
    return ext in ARCHIVE_EXTS or ext in UNSUPPORTED


def kind_of(path):
    p = path.lower()
    for k in ("tar.gz", "tar.bz2", "tar.xz"):
        if p.endswith("." + k):
            return k.upper()
    ext = os.path.splitext(p)[1].lstrip(".")
    return ext.upper() or "?"


# ---------------------------------------------------------------------------
# 7-Zip 엔진 찾기
# ---------------------------------------------------------------------------
def seven_zip():
    here = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    cands = [os.path.join(here, "7z", "7z.exe"), os.path.join(here, "_internal", "7z", "7z.exe"),
             os.path.join(getattr(sys, "_MEIPASS", here), "7z", "7z.exe"),
             os.path.join(here, "vendor", "7z", "7z.exe")]
    for c in cands:
        if os.path.exists(c):
            return c
    for name in ("7z", "7zz", "7za"):
        p = shutil.which(name)
        if p:
            return p
    if IS_WIN:
        for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
            p = os.path.join(base, "7-Zip", "7z.exe")
            if base and os.path.exists(p):
                return p
    return None


def _run7(args, password=None, progress=None, cancel=None, quiet=True):
    exe = seven_zip()
    if not exe:
        raise EngineError("압축 엔진(7-Zip)을 찾지 못했어요. CaretZip을 다시 설치해 주세요.")
    pw = ["-p" + password] if password else (["-p"] if args[0] in ("x", "l", "t") else [])  # 빈 -p: 암호 묻지 않고 실패
    cmd = [exe] + args + ["-bsp1", "-bse1", "-y"] + pw + (["-bso0"] if quiet else [])
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    out, buf = [], b""
    while True:
        ch = p.stdout.read(1)
        if not ch:
            break
        if ch in (b"\r", b"\n", b"\x08"):
            line = buf.decode("utf-8", "replace").strip()
            buf = b""
            if line:
                m = re.match(r"^(\d{1,3})%", line)
                if m and progress:
                    progress(int(m.group(1)) / 100)
                elif not m:
                    out.append(line)
            if cancel and cancel():
                p.kill()
                raise EngineError("취소했어요.")
            continue
        buf += ch
    code = p.wait()
    text = "\n".join(out)
    if code != 0 and re.search(r"Wrong password|encrypted archive|password", text, re.I):
        raise NeedPassword()
    if code not in (0, 1):  # 1 = 경고(일부 파일 건너뜀)
        msg = next((l for l in out if l.startswith("ERROR")), out[-1] if out else f"코드 {code}")
        raise EngineError(msg.replace("ERROR: ", ""))
    return text


# ---------------------------------------------------------------------------
# ZIP 한글 이름 바로잡기
# ---------------------------------------------------------------------------
def fix_name(info):
    """zipfile.ZipInfo의 이름을 사람이 읽는 이름으로. 반환: (이름, 고쳤는지)"""
    name = info.filename
    if not (info.flag_bits & 0x800):
        try:
            raw = name.encode("cp437")
        except UnicodeEncodeError:
            raw = None
        if raw is not None and any(b >= 0x80 for b in raw):
            try:
                from i18n import LANG as _L
            except Exception:
                _L = "ko"
            # 일본어 Windows에서는 일본어(cp932)로 만든 압축이 많아 먼저 본다
            encs = ("utf-8", "cp932", "cp949", "gb18030") if _L == "ja" else ("utf-8", "cp949", "shift_jis", "gb18030")
            for enc in encs:
                try:
                    fixed = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                fixed = raw.decode("cp949", "replace")
            name = fixed
    nfc = unicodedata.normalize("NFC", name)
    return nfc.replace("\\", "/"), nfc != info.filename.replace("\\", "/")


def _safe_rel(name):
    parts = []
    for part in name.replace("\\", "/").split("/"):
        if part in ("", ".", ".."):
            continue
        part = re.sub(r'[<>:"|?*\x00-\x1f]', "_", part).rstrip(" .") or "_"
        if part.upper() in ("CON", "PRN", "AUX", "NUL") or re.fullmatch(r"(COM|LPT)\d", part.upper()):
            part = "_" + part
        parts.append(part)
    return "/".join(parts)


def _zip_needs_7z(zf):
    return any(i.compress_type not in (0, 8, 12, 14) for i in zf.infolist())  # 99 = AES 등


# ---------------------------------------------------------------------------
# 목록 보기
# ---------------------------------------------------------------------------
def list_archive(path, password=None):
    """반환: {"entries": [{"name","size","dir","fixed","mtime"}], "encrypted", "fixed", "kind"}"""
    if path.lower().endswith(tuple(UNSUPPORTED)):
        raise EngineError(f"{UNSUPPORTED[os.path.splitext(path.lower())[1]]} 형식은 아직 풀 수 없어요. 알집에서 ZIP으로 바꿔 주세요.")
    if zipfile.is_zipfile(path) and path.lower().endswith((".zip", ".jar", ".apk", ".zipx")) or _is_plain_zip(path):
        with zipfile.ZipFile(path) as zf:
            ents, nfix, enc = [], 0, False
            for i in zf.infolist():
                n, f = fix_name(i)
                if JUNK.search(n):
                    continue
                nfix += f
                enc = enc or bool(i.flag_bits & 0x1)
                ents.append({"name": n.rstrip("/"), "size": i.file_size, "dir": i.is_dir(), "fixed": f,
                             "mtime": "%04d-%02d-%02d %02d:%02d" % i.date_time[:5]})
            return {"entries": ents, "encrypted": enc, "fixed": nfix, "kind": "ZIP"}
    text = _run7(["l", "-slt", "-sccUTF-8", path], password=password, quiet=False)
    ents, cur, enc = [], {}, False
    for line in text.splitlines() + [""]:
        if not line.strip():
            if cur.get("Path") and "Size" in cur:
                n = unicodedata.normalize("NFC", cur["Path"].replace("\\", "/"))
                if not JUNK.search(n):
                    ents.append({"name": n, "size": int(cur.get("Size") or 0), "dir": "D" in cur.get("Attributes", "")
                                 or cur.get("Folder") == "+", "fixed": False, "mtime": cur.get("Modified", "")[:16]})
                enc = enc or cur.get("Encrypted") == "+"
            cur = {}
            continue
        k, _, v = line.partition(" = ")
        cur[k.strip()] = v
    return {"entries": ents, "encrypted": enc, "fixed": 0, "kind": kind_of(path)}


def _is_plain_zip(path):
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"PK\x03\x04" and zipfile.is_zipfile(path)
    except OSError:
        return False


# ---------------------------------------------------------------------------
# 풀기
# ---------------------------------------------------------------------------
def unique_path(p):
    if not os.path.exists(p):
        return p
    base, ext = os.path.splitext(p)
    if os.path.isdir(p):
        base, ext = p, ""
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


def archive_stem(path):
    name = os.path.basename(path)
    for suf in (".tar.gz", ".tar.bz2", ".tar.xz"):
        if name.lower().endswith(suf):
            return name[: -len(suf)]
    name = re.sub(r"\.(part0*1\.rar|7z\.0*1|zip\.0*1)$", "", name, flags=re.I)
    return os.path.splitext(name)[0] or name


def single_top(entries):
    """모든 항목이 폴더 하나 안에 있으면 그 폴더 이름"""
    tops = {e["name"].split("/")[0] for e in entries if e["name"]}
    if len(tops) == 1:
        t = next(iter(tops))
        if any(e["name"].startswith(t + "/") for e in entries) or any(e["dir"] and e["name"] == t for e in entries):
            return t
    return None


def extract(path, dest_root, mode="smart", password=None, progress=None, cancel=None, only=None, moved_out=None):
    """mode: smart(폴더 하나면 그대로, 여러 개면 '압축파일 이름' 폴더) · folder(항상 이름 폴더) · here(바로)
    only: 안에 든 파일 중 고른 것만 풀기 (list_archive의 이름, 폴더를 고르면 그 안 전부)
    moved_out: 넘기면 풀려 나온 맨 위 항목 경로를 채워 준다
    반환: 결과 폴더(또는 dest_root)"""
    info = list_archive(path, password)
    only = [o.strip("/") for o in (only or []) if o and o.strip("/")]
    if only:
        # 고른 것만: 하나면 그 자리에 바로, 여러 개면 smart·folder는 '압축파일 이름' 폴더에
        target = dest_root if (mode == "here" or len(only) == 1) else unique_path(os.path.join(dest_root, archive_stem(path)))
    elif mode == "here":
        target = dest_root
    else:
        top = single_top(info["entries"]) if mode == "smart" else None
        target = dest_root if top else unique_path(os.path.join(dest_root, archive_stem(path)))
    made = not os.path.exists(target)
    os.makedirs(target, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".caretzip-", dir=target)
    try:
        if info["kind"] == "ZIP" and not _needs_7z_path(path):
            _extract_zip(path, tmp, password, progress, cancel, only=only)
        else:
            _run7(["x", path, "-o" + tmp, "-sccUTF-8"], password=password, progress=progress, cancel=cancel)
            inner = os.listdir(tmp)
            if len(inner) == 1 and inner[0].lower().endswith(".tar") and re.search(r"\.(t?gz|tbz2?|txz|bz2|xz|zst|z)$", path, re.I):
                tar = os.path.join(tmp, inner[0])  # .tar.gz 같은 두 겹 압축은 한 번 더 푼다
                _run7(["x", tar, "-o" + tmp, "-sccUTF-8"], progress=progress, cancel=cancel)
                os.remove(tar)
            _normalize_tree(tmp)
        moved = []
        if only:
            for o in only:
                src = os.path.join(tmp, *[_ for _ in o.split("/") if _])
                if not os.path.exists(src):
                    nf = unicodedata.normalize("NFC", src)
                    if not os.path.exists(nf):
                        continue
                    src = nf
                dst = unique_path(os.path.join(target, os.path.basename(src)))
                shutil.move(src, dst)
                moved.append(dst)
            if not moved:
                raise EngineError("고른 파일을 찾지 못했어요.")
        else:
            for name in os.listdir(tmp):
                if JUNK.search(name + ("/" if os.path.isdir(os.path.join(tmp, name)) else "")):
                    continue
                dst = unique_path(os.path.join(target, name))
                shutil.move(os.path.join(tmp, name), dst)
                moved.append(dst)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        if made:
            try:
                os.rmdir(target)  # 실패하면 방금 만든 빈 폴더는 지운다
            except OSError:
                pass
        raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if moved_out is not None:
        moved_out.extend(moved)
    if only:
        return target
    if mode == "smart" and len(moved) == 1 and os.path.isdir(moved[0]):
        return moved[0]
    return target


def _needs_7z_path(path):
    with zipfile.ZipFile(path) as zf:
        return _zip_needs_7z(zf)


def _extract_zip(path, out, password, progress, cancel, only=None):
    with zipfile.ZipFile(path) as zf:
        items = [i for i in zf.infolist() if not JUNK.search(fix_name(i)[0])]
        if only:
            def picked(n):
                n = n.strip("/")
                return any(n == o or n.startswith(o + "/") for o in only)
            items = [i for i in items if picked(fix_name(i)[0])]
        total = sum(i.file_size for i in items) or 1
        done = 0
        pw = password.encode("utf-8") if password else None
        for i in items:
            if cancel and cancel():
                raise EngineError("취소했어요.")
            rel = _safe_rel(fix_name(i)[0])
            if not rel:
                continue
            dst = os.path.join(out, *rel.split("/"))
            if i.is_dir():
                os.makedirs(dst, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                src = zf.open(i, pwd=pw)
            except RuntimeError as ex:  # 암호 필요 · 틀림
                if "password" in str(ex).lower() or "encrypted" in str(ex).lower():
                    raise NeedPassword()
                raise
            try:
                with src, open(dst, "wb") as f:
                    while True:
                        b = src.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        done += len(b)
                        if progress:
                            progress(min(1.0, done / total))
            except (RuntimeError, zipfile.BadZipFile) as ex:
                if "password" in str(ex).lower() or "Bad CRC" in str(ex) and pw:
                    raise NeedPassword()
                raise
            try:
                t = time.mktime(i.date_time + (0, 0, -1))
                os.utime(dst, (t, t))
            except (OverflowError, ValueError, OSError):
                pass


def _normalize_tree(root):
    """맥 NFD 이름을 NFC로"""
    for d, dirs, files in os.walk(root, topdown=False):
        for n in dirs + files:
            nn = unicodedata.normalize("NFC", n)
            if nn != n:
                try:
                    os.rename(os.path.join(d, n), unique_path(os.path.join(d, nn)))
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# 압축하기
# ---------------------------------------------------------------------------
LEVELS = {"fast": 1, "normal": 5, "small": 9}


def default_name(paths):
    if len(paths) == 1:
        p = paths[0].rstrip("\\/")
        return os.path.splitext(os.path.basename(p))[0] if os.path.isfile(p) else os.path.basename(p)
    parent = os.path.basename(os.path.dirname(os.path.abspath(paths[0])).rstrip("\\/"))
    return parent or "압축"


def _walk(paths):
    """(실제 경로, 압축 안 이름) 목록"""
    out = []
    for p in paths:
        p = os.path.abspath(p).rstrip("\\/")
        base = os.path.dirname(p)
        if os.path.isdir(p):
            any_ = False
            for d, dirs, files in os.walk(p):
                dirs.sort()
                rel_d = os.path.relpath(d, base).replace("\\", "/")
                if not files and not dirs:
                    out.append((d, rel_d + "/"))
                for f in sorted(files):
                    full = os.path.join(d, f)
                    out.append((full, os.path.relpath(full, base).replace("\\", "/")))
                    any_ = True
            if not any_ and not out:
                out.append((p, os.path.basename(p) + "/"))
        elif os.path.isfile(p):
            out.append((p, os.path.basename(p)))
    return out


def compress(paths, dest, fmt="zip", level="normal", password=None, progress=None, cancel=None):
    """dest: 만들 파일 경로(확장자 포함). 반환: 실제로 만든 경로"""
    dest = unique_path(dest)
    tmp = dest + ".part"
    try:
        if fmt == "zip" and not password:
            items = _walk(paths)
            total = sum(os.path.getsize(f) for f, n in items if not n.endswith("/")) or 1
            done = 0
            lv = LEVELS.get(level, 5)
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=lv, allowZip64=True) as zf:
                for full, name in items:
                    if cancel and cancel():
                        raise EngineError("취소했어요.")
                    if name.endswith("/"):
                        zf.writestr(zipfile.ZipInfo(name), b"")
                        continue
                    zi = zipfile.ZipInfo.from_file(full, name)
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    with open(full, "rb") as src, zf.open(zi, "w", force_zip64=os.path.getsize(full) > 2 ** 31) as dst:
                        while True:
                            b = src.read(1 << 20)
                            if not b:
                                break
                            dst.write(b)
                            done += len(b)
                            if progress:
                                progress(min(1.0, done / total))
        else:
            args = ["a", "-t" + ("7z" if fmt == "7z" else "zip"), f"-mx={LEVELS.get(level, 5)}", "-sccUTF-8", tmp]
            if password:
                args.insert(3, "-mhe=on" if fmt == "7z" else "-mem=AES256")
            cwd_groups = {}
            for p in paths:
                p = os.path.abspath(p).rstrip("\\/")
                cwd_groups.setdefault(os.path.dirname(p), []).append(os.path.basename(p))
            for cwd, names in cwd_groups.items():
                _run7_in(cwd, args + names, password=password, progress=progress, cancel=cancel)
        os.replace(tmp, dest)
        return dest
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _run7_in(cwd, args, **kw):
    old = os.getcwd()
    os.chdir(cwd)
    try:
        return _run7(args, **kw)
    finally:
        os.chdir(old)


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f}{u}" if u in ("B", "KB") else f"{n:.1f}{u}"
        n /= 1024
