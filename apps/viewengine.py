# -*- coding: utf-8 -*-
"""
CaretView 엔진 (화면과 분리 · 테스트 가능)

  - 열기: JPG·PNG·GIF(움짤)·WebP(움짤)·BMP·TIFF(여러 장)·ICO·AVIF·HEIC·JXL·PSD(합친 모습)·SVG·TGA·DDS·QOI·JP2
          카메라 RAW(CR2·CR3·NEF·ARW·DNG 등, 들어 있는 미리보기 → 없으면 현상)
  - 폴더 안 사진 목록(탐색기와 같은 숫자 순서), 촬영 정보(EXIF)
  - 편집: 회전·뒤집기·자르기·크기·색 보정·효과·모자이크·흐림·적목·글자·화살표·네모·펜·테두리
  - 저장: 형식 바꾸기, 촬영 정보 유지(회전 정보는 바로잡음)
  - 인쇄: Windows 인쇄 창(프린터·매수·용지 방향) + 맞춤·채움·실제 크기·인화 크기·한 장에 여러 장
  - 휴지통으로 지우기, 바탕화면 지정, GIF 만들기, 이어 붙이기
무거운 부품(RAW·JXL·SVG·HEIC)은 그 파일을 열 때만 불러 실행을 빠르게 한다.
"""
import ctypes
import datetime
import io
import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageSequence

IS_WIN = sys.platform == "win32"
Image.MAX_IMAGE_PIXELS = 400_000_000  # 파노라마 등 큰 사진 허용

PIL_EXT = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".gif", ".webp", ".bmp", ".dib", ".tif", ".tiff", ".ico", ".cur",
           ".avif", ".psd", ".tga", ".dds", ".pcx", ".ppm", ".pgm", ".pbm", ".pnm", ".jp2", ".j2k", ".jpx", ".qoi",
           ".icns", ".xbm", ".xpm", ".sgi", ".rgb", ".blp"}
if IS_WIN:
    PIL_EXT |= {".emf", ".wmf"}
HEIF_EXT = {".heic", ".heif", ".hif"}
JXL_EXT = {".jxl"}
SVG_EXT = {".svg", ".svgz"}
RAW_EXT = {".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".dng", ".orf", ".rw2", ".raf", ".srw", ".pef",
           ".3fr", ".rwl", ".erf", ".kdc", ".mrw", ".x3f", ".iiq", ".mos", ".dcr"}
ALL_EXT = PIL_EXT | HEIF_EXT | JXL_EXT | SVG_EXT | RAW_EXT
SAVE_FMTS = [("JPG", ".jpg", "JPEG"), ("PNG", ".png", "PNG"), ("WebP", ".webp", "WEBP"), ("AVIF", ".avif", "AVIF"),
             ("BMP", ".bmp", "BMP"), ("TIFF", ".tif", "TIFF"), ("GIF", ".gif", "GIF"), ("ICO", ".ico", "ICO")]
SAVE_BY_EXT = {".jpg": "JPEG", ".jpeg": "JPEG", ".jpe": "JPEG", ".jfif": "JPEG", ".png": "PNG", ".webp": "WEBP",
               ".avif": "AVIF", ".bmp": "BMP", ".dib": "BMP", ".tif": "TIFF", ".tiff": "TIFF", ".gif": "GIF", ".ico": "ICO",
               ".heic": "HEIF", ".heif": "HEIF", ".jxl": "JXL", ".tga": "TGA", ".qoi": "QOI", ".jp2": "JPEG2000"}

_loaded = set()


def _need(kind):
    """그 형식을 열 때만 부품을 불러온다."""
    if kind in _loaded:
        return True
    try:
        if kind == "heif":
            from pillow_heif import register_heif_opener
            register_heif_opener()
        elif kind == "jxl":
            import pillow_jxl  # noqa: F401  (불러오기만 하면 Pillow에 등록됨)
        _loaded.add(kind)
        return True
    except Exception:
        return False


def ext_of(path):
    return os.path.splitext(path)[1].lower()


def is_image(path):
    return ext_of(path) in ALL_EXT


def supported_note():
    return "JPG · PNG · GIF · WebP · BMP · TIFF · ICO · AVIF · HEIC · JXL · PSD · SVG · TGA · DDS · QOI · JP2 · 카메라 RAW"


# ---------------------------------------------------------------------------
# 폴더 안 사진 목록
# ---------------------------------------------------------------------------
def _natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


if IS_WIN:
    try:
        _cmp = ctypes.windll.shlwapi.StrCmpLogicalW
        _cmp.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        import functools
        _sort_name = functools.cmp_to_key(lambda a, b: _cmp(os.path.basename(a), os.path.basename(b)))
    except Exception:  # pragma: no cover
        _sort_name = lambda p: _natural(os.path.basename(p))  # noqa: E731
else:
    _sort_name = lambda p: _natural(os.path.basename(p))  # noqa: E731


def sort_paths(paths, by="name", desc=False):
    if by == "date":
        key = lambda p: _safe(os.path.getmtime, p)  # noqa: E731
    elif by == "size":
        key = lambda p: _safe(os.path.getsize, p)  # noqa: E731
    elif by == "type":
        key = lambda p: (ext_of(p), _natural(os.path.basename(p)))  # noqa: E731
    else:
        key = _sort_name
    return sorted(paths, key=key, reverse=desc)


def _safe(fn, p):
    try:
        return fn(p)
    except OSError:
        return 0


def list_folder(folder, by="name", desc=False):
    """(하위 폴더 목록, 사진 목록)"""
    dirs, files = [], []
    try:
        with os.scandir(folder) as it:
            for e in it:
                try:
                    if e.name.startswith((".", "$")):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        dirs.append(e.path)
                    elif is_image(e.name):
                        files.append(e.path)
                except OSError:
                    continue
    except OSError:
        pass
    return sort_paths(dirs, "name"), sort_paths(files, by, desc)


# ---------------------------------------------------------------------------
# 열기
# ---------------------------------------------------------------------------
class Pic:
    """열린 사진. frames: [(RGBA/RGB 이미지, 보여줄 ms)] — 한 장짜리는 frames 1개."""

    def __init__(self, path, frames, fmt, orig_size, info=None, pages=1, note=""):
        self.path, self.frames, self.fmt, self.orig_size = path, frames, fmt, orig_size
        self.info = info or {}
        self.pages, self.note = pages, note

    @property
    def image(self):
        return self.frames[0][0]

    @property
    def animated(self):
        return len(self.frames) > 1 and self.pages == 1


def _norm_mode(im):
    if im.mode in ("RGB", "RGBA"):
        return im
    if im.mode in ("P", "PA", "LA", "La", "RGBa") or "transparency" in im.info:
        return im.convert("RGBA")
    if im.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        return ImageOps.autocontrast(im.convert("I").point(lambda v: v * (1 / 256)).convert("L")).convert("RGB")
    if im.mode == "CMYK":
        return im.convert("RGB")
    return im.convert("RGB")


def open_pic(path, max_frames=600, draft=None, page=0):
    """사진을 연다. draft=(가로, 세로)를 주면 큰 JPG를 화면 크기 근처로 빠르게 읽는다(보기용)."""
    e = ext_of(path)
    if e in RAW_EXT:
        return _open_raw(path)
    if e in SVG_EXT:
        return _open_svg(path)
    if e in HEIF_EXT:
        _need("heif")
    if e in JXL_EXT:
        _need("jxl")
    im = Image.open(path)
    fmt = (im.format or e.strip(".")).upper()
    orig = im.size
    info = {"exif": im.info.get("exif"), "icc": im.info.get("icc_profile"), "dpi": im.info.get("dpi")}
    try:
        exif = im.getexif()
    except Exception:
        exif = None
    orient = (exif or {}).get(0x0112, 1) if exif else 1
    if orient in (5, 6, 7, 8):
        orig = (orig[1], orig[0])
    n = getattr(im, "n_frames", 1) or 1
    if fmt == "MPO":
        n = 1  # 3D·다중 사진 JPG는 첫 장만
    frames = []
    if n > 1 and fmt in ("GIF", "WEBP", "PNG", "AVIF", "JXL"):
        for i, fr in enumerate(ImageSequence.Iterator(im)):
            if i >= max_frames:
                break
            d = fr.info.get("duration", 100) or 100
            frames.append((_norm_mode(fr.copy().convert("RGBA")), max(20, int(d))))
        pages = 1
    else:
        pages = n
        if page:
            try:
                im.seek(min(page, n - 1))
            except Exception:
                pass
        if draft and fmt == "JPEG":
            try:
                im.draft("RGB", draft)
            except Exception:
                pass
        if fmt == "ICO":
            try:  # 가장 큰 아이콘
                im.size = max(im.info.get("sizes") or [im.size])
            except Exception:
                pass
        im.load()
        frames.append((_norm_mode(ImageOps.exif_transpose(im) if orient != 1 else im), 0))
    info["exif_obj"] = exif
    return Pic(path, frames, fmt, orig, info, pages)


def _open_raw(path):
    import rawpy
    with rawpy.imread(path) as raw:
        note = ""
        im = None
        try:
            th = raw.extract_thumb()
            if th.format == rawpy.ThumbFormat.JPEG:
                im = Image.open(io.BytesIO(th.data))
                im = ImageOps.exif_transpose(im)
                im.load()
                note = "카메라가 넣어 둔 미리보기"
            elif th.format == rawpy.ThumbFormat.BITMAP:
                im = Image.fromarray(th.data)
                note = "카메라가 넣어 둔 미리보기"
        except Exception:
            im = None
        if im is None or max(im.size) < 1600:
            rgb = raw.postprocess(use_camera_wb=True, half_size=True, no_auto_bright=False, output_bps=8)
            im = Image.fromarray(rgb)
            note = "RAW 현상(절반 크기)"
        size = (raw.sizes.width, raw.sizes.height) if hasattr(raw, "sizes") else im.size
    exif = None
    try:
        exif = Image.open(path).getexif()  # 일부 RAW(TIFF 기반)는 촬영 정보를 읽을 수 있다
    except Exception:
        pass
    return Pic(path, [(_norm_mode(im), 0)], "RAW", size, {"exif_obj": exif}, 1, note)


def _open_svg(path, width=None):
    import resvg_py
    kw = {"svg_path": path}
    if width:
        kw["width"] = int(width)
    data = resvg_py.svg_to_bytes(**kw)
    im = Image.open(io.BytesIO(bytes(data)))
    im.load()
    if not width and max(im.size) < 1200:  # 작게 그려진 SVG는 선명하게 다시
        k = 1200 / max(im.size)
        kw["width"] = int(im.width * k)
        im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(**kw))))
        im.load()
    return Pic(path, [(im.convert("RGBA"), 0)], "SVG", im.size, {}, 1, "벡터 그림을 화면용으로 그림")


def thumbnail(path, size=256):
    """썸네일(빠르게). 실패하면 None"""
    e = ext_of(path)
    try:
        if e in RAW_EXT or e in SVG_EXT:
            im = open_pic(path).image
        else:
            if e in HEIF_EXT:
                _need("heif")
            if e in JXL_EXT:
                _need("jxl")
            im = Image.open(path)
            if (im.format or "") == "JPEG":
                im.draft("RGB", (size * 2, size * 2))
            try:
                o = im.getexif().get(0x0112, 1)
            except Exception:
                o = 1
            im.load()
            if o != 1:
                im = ImageOps.exif_transpose(im)
            im = _norm_mode(im)
        im = im.copy()
        im.thumbnail((size, size), Image.BILINEAR)
        return im
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 촬영 정보
# ---------------------------------------------------------------------------
def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f}{u}" if u in ("B", "KB") else f"{n:.1f}{u}"
        n /= 1024


def _rat(v):
    try:
        return float(v)
    except Exception:
        try:
            return v[0] / v[1]
        except Exception:
            return None


def details(pic):
    """정보 창에 보일 [(이름, 값)]"""
    p = pic.path
    rows = [("파일", os.path.basename(p)), ("폴더", os.path.dirname(p))]
    try:
        st = os.stat(p)
        rows.append(("용량", human(st.st_size)))
        rows.append(("수정한 날", datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")))
    except OSError:
        pass
    w, h = pic.orig_size
    rows.append(("크기", f"{w} × {h} 픽셀  ({w * h / 1e6:.1f}MP)"))
    rows.append(("형식", pic.fmt + (f" · {len(pic.frames)}장 움직임" if pic.animated else "") +
                 (f" · {pic.pages}쪽" if pic.pages > 1 else "")))
    if pic.note:
        rows.append(("참고", pic.note))
    ex = pic.info.get("exif_obj")
    if ex:
        try:
            sub = ex.get_ifd(0x8769)
        except Exception:
            sub = {}
        g = lambda k: sub.get(k) if k in sub else ex.get(k)  # noqa: E731
        dt = g(0x9003) or ex.get(0x0132)
        if dt:
            rows.append(("찍은 날", str(dt).replace(":", "-", 2)))
        cam = " ".join(x for x in (str(ex.get(0x010F) or "").strip(), str(ex.get(0x0110) or "").strip()) if x)
        if cam:
            rows.append(("카메라", cam))
        lens = g(0xA434)
        if lens:
            rows.append(("렌즈", str(lens)))
        parts = []
        et = _rat(g(0x829A))
        if et:
            parts.append(f"1/{round(1 / et)}초" if et < 1 else f"{et:g}초")
        fn = _rat(g(0x829D))
        if fn:
            parts.append(f"F{fn:.1f}")
        iso = g(0x8827)
        if iso:
            parts.append(f"ISO {iso}")
        fl = _rat(g(0x920A))
        if fl:
            parts.append(f"{fl:.0f}mm")
        if parts:
            rows.append(("촬영", " · ".join(parts)))
        try:
            gps = ex.get_ifd(0x8825)
            if gps and 2 in gps and 4 in gps:
                def deg(v, ref):
                    d = _rat(v[0]) + _rat(v[1]) / 60 + _rat(v[2]) / 3600
                    return -d if ref in ("S", "W") else d
                lat, lon = deg(gps[2], gps.get(1, "N")), deg(gps[4], gps.get(3, "E"))
                rows.append(("위치", f"{lat:.5f}, {lon:.5f}"))
        except Exception:
            pass
    return rows


def gps_of(pic):
    for k, v in details(pic):
        if k == "위치":
            return v
    return None


# ---------------------------------------------------------------------------
# 편집
# ---------------------------------------------------------------------------
def rotate(im, deg):
    return im.transpose({90: Image.ROTATE_270, -90: Image.ROTATE_90, 270: Image.ROTATE_90, 180: Image.ROTATE_180}[deg])


def flip(im, horizontal=True):
    return ImageOps.mirror(im) if horizontal else ImageOps.flip(im)


def crop(im, box):
    l, t, r, b = [int(round(v)) for v in box]
    l, t = max(0, min(l, r)), max(0, min(t, b))
    r, b = min(im.width, max(l + 1, r)), min(im.height, max(t + 1, b))
    return im.crop((l, t, r, b))


def resize(im, w, h, quality=True):
    return im.resize((max(1, int(w)), max(1, int(h))), Image.LANCZOS if quality else Image.BILINEAR)


def adjust(im, bright=0, contrast=0, saturation=0, sharp=0, gamma=0, warmth=0):
    """값은 -100~100 (0 = 그대로)"""
    a = im.getchannel("A") if im.mode == "RGBA" else None
    out = im.convert("RGB")
    if bright:
        out = ImageEnhance.Brightness(out).enhance(1 + bright / 100)
    if contrast:
        out = ImageEnhance.Contrast(out).enhance(1 + contrast / 100)
    if saturation:
        out = ImageEnhance.Color(out).enhance(1 + saturation / 100)
    if sharp:
        out = ImageEnhance.Sharpness(out).enhance(1 + sharp / 50)
    if gamma:
        gm = 1 / (1 + gamma / 100) if gamma > 0 else 1 + (-gamma) / 100
        lut = [min(255, int(255 * ((i / 255) ** gm) + 0.5)) for i in range(256)]
        out = out.point(lut * 3)
    if warmth:
        r, g, b = out.split()
        k = warmth / 100 * 0.12
        r = r.point(lambda v: min(255, int(v * (1 + k))))
        b = b.point(lambda v: min(255, int(v * (1 - k))))
        out = Image.merge("RGB", (r, g, b))
    if a is not None:
        out.putalpha(a)
    return out


EFFECTS = [("auto", "자동 보정"), ("gray", "흑백"), ("sepia", "세피아"), ("sharpen", "선명하게"), ("soften", "부드럽게"),
           ("invert", "반전"), ("vivid", "선명한 색"), ("vintage", "빈티지")]


def effect(im, kind):
    a = im.getchannel("A") if im.mode == "RGBA" else None
    rgb = im.convert("RGB")
    if kind == "auto":
        out = ImageOps.autocontrast(rgb, cutoff=0.5, preserve_tone=True)
    elif kind == "gray":
        out = ImageOps.grayscale(rgb).convert("RGB")
    elif kind == "sepia":
        g = ImageOps.grayscale(rgb)
        out = ImageOps.colorize(g, (40, 26, 13), (255, 240, 205), mid=(160, 120, 80))
    elif kind == "sharpen":
        out = rgb.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=2))
    elif kind == "soften":
        out = rgb.filter(ImageFilter.GaussianBlur(1.2))
    elif kind == "invert":
        out = ImageOps.invert(rgb)
    elif kind == "vivid":
        out = ImageEnhance.Contrast(ImageEnhance.Color(rgb).enhance(1.35)).enhance(1.08)
    elif kind == "vintage":
        out = adjust(ImageEnhance.Color(rgb).enhance(0.7), contrast=-12, warmth=40, bright=4)
    else:
        out = rgb
    if a is not None:
        out = out.convert("RGB")
        out.putalpha(a)
    return out


def mosaic(im, box, block=None):
    box = _clip(im, box)
    if not box:
        return im
    reg = im.crop(box)
    k = block or max(6, int(min(reg.size) / 12))
    small = reg.resize((max(1, reg.width // k), max(1, reg.height // k)), Image.BILINEAR)
    out = im.copy()
    out.paste(small.resize(reg.size, Image.NEAREST), box[:2])
    return out


def blur_region(im, box, radius=None):
    box = _clip(im, box)
    if not box:
        return im
    reg = im.crop(box)
    out = im.copy()
    out.paste(reg.filter(ImageFilter.GaussianBlur(radius or max(6, min(reg.size) / 14))), box[:2])
    return out


def redeye(im, box):
    box = _clip(im, box)
    if not box:
        return im
    out = im.copy()
    reg = out.crop(box).convert("RGB")
    r, g, b = reg.split()
    mean_gb = ImageChops.add(g, b, scale=2)
    mask = Image.eval(ImageChops.subtract(r, mean_gb), lambda v: 255 if v > 40 else 0).filter(ImageFilter.GaussianBlur(1))
    fixed = Image.merge("RGB", (mean_gb, g, b))
    reg.paste(fixed, (0, 0), mask)
    if out.mode == "RGBA":
        reg = reg.convert("RGBA")
    out.paste(reg, box[:2])
    return out


def _clip(im, box):
    l, t, r, b = [int(round(v)) for v in box]
    l, r = sorted((l, r))
    t, b = sorted((t, b))
    l, t, r, b = max(0, l), max(0, t), min(im.width, r), min(im.height, b)
    if r - l < 2 or b - t < 2:
        return None
    return (l, t, r, b)


def font(px, bold=True):
    names = (["malgunbd.ttf", "malgun.ttf"] if bold else ["malgun.ttf"]) + ["NanumGothicBold.ttf", "NotoSansCJK-Bold.ttc",
                                                                            "DejaVuSans-Bold.ttf", "arial.ttf"]
    dirs = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"), "/usr/share/fonts/truetype/nanum",
            "/usr/share/fonts/opentype/noto", "/usr/share/fonts/truetype/dejavu"]
    for n in names:
        for d in dirs:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, max(6, int(px)))
                except Exception:
                    continue
    return ImageFont.load_default()


def _rgba(color, alpha=255):
    c = color.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def draw_text(im, xy, text, color="#ffffff", size=40, outline=True, bg=False):
    out = im.convert("RGBA")
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(size)
    x, y = xy
    if bg:
        bb = d.multiline_textbbox((x, y), text, font=f, spacing=int(size * 0.25))
        pad = size * 0.3
        d.rounded_rectangle((bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad), radius=pad, fill=(0, 0, 0, 150))
    sw = max(1, int(size / 14)) if outline and not bg else 0
    d.multiline_text((x, y), text, font=f, fill=_rgba(color), spacing=int(size * 0.25),
                     stroke_width=sw, stroke_fill=(0, 0, 0, 200) if color.lower() not in ("#000000", "#111111") else (255, 255, 255, 200))
    return _keep_mode(Image.alpha_composite(out, layer), im)


def _keep_mode(out, src):
    return out if src.mode == "RGBA" else out.convert("RGB")


def draw_shape(im, kind, pts, color="#ff3b30", width=6):
    out = im.convert("RGBA")
    d = ImageDraw.Draw(out)
    c = _rgba(color)
    if kind == "rect" and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        d.rectangle((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), outline=c, width=width)
    elif kind == "ellipse" and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        d.ellipse((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), outline=c, width=width)
    elif kind == "arrow" and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        ang = math.atan2(y1 - y0, x1 - x0)
        head = max(width * 4, 14)
        bx, by = x1 - head * 0.8 * math.cos(ang), y1 - head * 0.8 * math.sin(ang)
        d.line((x0, y0, bx, by), fill=c, width=width)
        left = (x1 - head * math.cos(ang - 0.45), y1 - head * math.sin(ang - 0.45))
        right = (x1 - head * math.cos(ang + 0.45), y1 - head * math.sin(ang + 0.45))
        d.polygon([(x1, y1), left, right], fill=c)
    elif kind == "line" and len(pts) >= 2:
        d.line([pts[0], pts[-1]], fill=c, width=width)
    elif kind == "pen" and len(pts) >= 2:
        d.line(pts, fill=c, width=width, joint="curve")
        r = width / 2
        for x, y in (pts[0], pts[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    elif kind == "highlight" and len(pts) >= 2:
        layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).line(pts, fill=c[:3] + (110,), width=width * 3, joint="curve")
        out = Image.alpha_composite(out, layer)
    return _keep_mode(out, im)


def border(im, px=20, color="#ffffff", radius=0):
    rgb = im.convert("RGBA")
    out = Image.new("RGBA", (im.width + px * 2, im.height + px * 2), _rgba(color))
    if radius:
        m = Image.new("L", rgb.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, rgb.width - 1, rgb.height - 1), radius=radius, fill=255)
        out.paste(rgb, (px, px), m)
    else:
        out.paste(rgb, (px, px), rgb)
    return _keep_mode(out, im)


# ---------------------------------------------------------------------------
# 저장
# ---------------------------------------------------------------------------
def _clean_exif(info):
    """회전 정보는 이미 반영했으니 1로 바꿔 저장한다(다른 프로그램에서 두 번 돌지 않게)."""
    ex = info.get("exif_obj") if info else None
    if ex is None:
        return None
    try:
        ex = Image.Exif()
        ex.load(info.get("exif") or b"")
        ex[0x0112] = 1
        return ex.tobytes()
    except Exception:
        return None


def save(im, path, info=None, quality=92, keep_exif=True):
    """확장자로 형식을 정해 저장. 투명 배경을 못 쓰는 형식은 흰 바탕으로."""
    e = ext_of(path)
    fmt = SAVE_BY_EXT.get(e)
    if not fmt:
        raise ValueError(f"{e} 형식으로는 저장할 수 없어요")
    if fmt == "HEIF":
        _need("heif")
    if fmt == "JXL":
        _need("jxl")
    out = im
    if fmt in ("JPEG", "BMP") and out.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", out.size, (255, 255, 255))
        bg.paste(out.convert("RGBA"), mask=out.convert("RGBA").getchannel("A"))
        out = bg
    kw = {}
    if fmt in ("JPEG", "WEBP", "AVIF", "HEIF", "JXL"):
        kw["quality"] = int(quality)
    if fmt == "JPEG":
        kw.update(optimize=True, subsampling=0 if quality >= 90 else 2)
    if fmt == "PNG":
        kw["optimize"] = False
    if fmt == "ICO":
        s = min(256, max(out.size))
        out = ImageOps.contain(out.convert("RGBA"), (s, s))
        kw["sizes"] = [(x, x) for x in (16, 24, 32, 48, 64, 128, 256) if x <= s]
    if fmt == "GIF" and out.mode == "RGBA":
        out = out.convert("RGBA").quantize(255, method=Image.Quantize.FASTOCTREE)
    if keep_exif and info and fmt in ("JPEG", "WEBP", "PNG", "TIFF", "AVIF", "HEIF", "JXL"):
        ex = _clean_exif(info)
        if ex:
            kw["exif"] = ex
        if info.get("icc"):
            kw["icc_profile"] = info["icc"]
    tmp = path + ".caretview.tmp"
    out.save(tmp, fmt, **kw)
    os.replace(tmp, path)
    return path


def save_animation(frames, path, loop=0):
    ims = [f.convert("RGBA") for f, _ in frames]
    durs = [d or 100 for _, d in frames]
    fmt = SAVE_BY_EXT.get(ext_of(path), "GIF")
    ims[0].save(path, fmt, save_all=True, append_images=ims[1:], duration=durs, loop=loop, disposal=2)
    return path


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, e = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base} ({i}){e}"):
        i += 1
    return f"{base} ({i}){e}"


def make_gif(paths, out, size=720, delay=700, progress=None):
    frames = []
    for i, p in enumerate(paths):
        im = open_pic(p).image.convert("RGBA")
        im.thumbnail((size, size), Image.LANCZOS)
        frames.append(im)
        if progress:
            progress(i + 1, len(paths))
    W, H = max(f.width for f in frames), max(f.height for f in frames)
    canvas = []
    for f in frames:
        c = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        c.paste(f, ((W - f.width) // 2, (H - f.height) // 2), f)
        canvas.append((c, delay))
    return save_animation(canvas, out)


def join_images(paths, out, direction="h", gap=0, bg="#ffffff", match=True):
    ims = [open_pic(p).image.convert("RGBA") for p in paths]
    if match:
        if direction == "h":
            h = min(i.height for i in ims)
            ims = [i.resize((max(1, round(i.width * h / i.height)), h), Image.LANCZOS) for i in ims]
        else:
            w = min(i.width for i in ims)
            ims = [i.resize((w, max(1, round(i.height * w / i.width))), Image.LANCZOS) for i in ims]
    if direction == "h":
        W, H = sum(i.width for i in ims) + gap * (len(ims) - 1), max(i.height for i in ims)
    else:
        W, H = max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)
    c = Image.new("RGBA", (W, H), _rgba(bg))
    x = y = 0
    for i in ims:
        c.paste(i, (x, y), i)
        if direction == "h":
            x += i.width + gap
        else:
            y += i.height + gap
    save(c, out, None, 92)
    return out


# ---------------------------------------------------------------------------
# 파일 작업
# ---------------------------------------------------------------------------
def to_trash(paths):
    """휴지통으로 보낸다(되살릴 수 있음). 성공하면 True"""
    if not IS_WIN:
        for p in paths:
            os.remove(p)
        return True
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    op = SHFILEOPSTRUCTW()
    op.wFunc = 3  # FO_DELETE
    op.pFrom = "".join(os.path.abspath(p) + "\0" for p in paths) + "\0"
    op.fFlags = 0x0040 | 0x0010 | 0x0400 | 0x0004  # ALLOWUNDO | NOCONFIRMATION | NOERRORUI | SILENT
    r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return r == 0 and not op.fAnyOperationsAborted


def set_wallpaper(im, data_dir, style="fill"):
    p = os.path.join(data_dir, "caretview_wallpaper.jpg")
    rgb = im.convert("RGB")
    rgb.save(p, "JPEG", quality=95)
    if not IS_WIN:
        return p
    import winreg
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE)
    styles = {"fill": ("10", "0"), "fit": ("6", "0"), "center": ("0", "0"), "stretch": ("2", "0"), "tile": ("0", "1")}
    ws, tile = styles.get(style, styles["fill"])
    winreg.SetValueEx(k, "WallpaperStyle", 0, winreg.REG_SZ, ws)
    winreg.SetValueEx(k, "TileWallpaper", 0, winreg.REG_SZ, tile)
    winreg.CloseKey(k)
    ctypes.windll.user32.SystemParametersInfoW(20, 0, p, 3)  # SPI_SETDESKWALLPAPER, 저장·알림
    return p


def rename(path, new_name):
    new_name = new_name.strip()
    if not new_name or any(c in new_name for c in '\\/:*?"<>|'):
        raise ValueError("이름에 쓸 수 없는 글자가 있어요 (\\ / : * ? \" < > |)")
    if not os.path.splitext(new_name)[1]:
        new_name += ext_of(path)
    dst = os.path.join(os.path.dirname(path), new_name)
    if os.path.exists(dst) and os.path.normcase(dst) != os.path.normcase(path):
        raise FileExistsError("같은 이름의 파일이 있어요")
    os.replace(path, dst)
    return dst


# ---------------------------------------------------------------------------
# 인쇄
# ---------------------------------------------------------------------------
PRINT_LAYOUTS = [
    ("fit", "한 장에 맞추기", "사진 전체가 보이게 용지에 맞춰요"),
    ("fill", "용지 꽉 채우기", "여백 없이 채우고 넘치는 부분은 잘라요"),
    ("actual", "실제 크기", "사진에 적힌 DPI 그대로(없으면 300DPI)"),
    ("p4x6", "사진 인화 10×15cm", "4×6인치 인화 크기, 남는 자리에 여러 장"),
    ("p5x7", "사진 인화 13×18cm", "5×7인치 인화 크기"),
    ("id", "증명사진 3×4cm", "한 장에 여러 장 채워요"),
    ("passport", "여권사진 3.5×4.5cm", "한 장에 여러 장 채워요"),
    ("n2", "한 장에 2장", "여러 사진을 고르면 차례로, 한 장이면 반복"),
    ("n4", "한 장에 4장", ""),
    ("n6", "한 장에 6장", ""),
    ("n9", "한 장에 9장", ""),
    ("n16", "한 장에 16장(밀착)", "사진 목록 인쇄용"),
]
_CELL_MM = {"p4x6": (101.6, 152.4), "p5x7": (127, 177.8), "id": (30, 40), "passport": (35, 45)}
_GRID = {"n2": (1, 2), "n4": (2, 2), "n6": (2, 3), "n9": (3, 3), "n16": (4, 4)}


def plan_pages(n_images, layout, page_w, page_h, dpi, margin_mm=5, img_sizes=None, repeat=True, gap_mm=3):
    """용지(px)에 사진을 어디 넣을지 계산. 반환: [[(사진 번호, (x, y, w, h), 채움여부), ...] per page]"""
    mm = dpi / 25.4
    m = margin_mm * mm
    gap = gap_mm * mm
    aw, ah = page_w - 2 * m, page_h - 2 * m
    pages = []
    if layout in ("fit", "fill", "actual"):
        for i in range(n_images):
            if layout == "actual" and img_sizes:
                iw, ih, idpi = img_sizes[i]
                w, h = iw / (idpi or 300) * dpi, ih / (idpi or 300) * dpi
                if w > aw or h > ah:
                    k = min(aw / w, ah / h)
                    w, h = w * k, h * k
                pages.append([(i, (m + (aw - w) / 2, m + (ah - h) / 2, w, h), False)])
            else:
                pages.append([(i, (m, m, aw, ah), layout == "fill")])
        return pages
    if layout in _CELL_MM:
        cw, ch = (v * mm for v in _CELL_MM[layout])
        if layout in ("p4x6", "p5x7") and page_w > page_h:
            cw, ch = ch, cw
        cols = max(1, int((aw + gap) // (cw + gap)))
        rows = max(1, int((ah + gap) // (ch + gap)))
        fill = True
    else:
        cols, rows = _GRID.get(layout, (2, 2))
        if page_w > page_h:
            cols, rows = rows, cols
        cw, ch = (aw - gap * (cols - 1)) / cols, (ah - gap * (rows - 1)) / rows
        fill = False
    per = cols * rows
    ox = m + (aw - (cols * cw + gap * (cols - 1))) / 2
    oy = m + (ah - (rows * ch + gap * (rows - 1))) / 2
    seq = list(range(n_images))
    if repeat and n_images == 1:
        seq = [0] * per
    for start in range(0, len(seq), per):
        pg = []
        for k, idx in enumerate(seq[start:start + per]):
            r, c = divmod(k, cols)
            pg.append((idx, (ox + c * (cw + gap), oy + r * (ch + gap), cw, ch), fill))
        pages.append(pg)
    return pages


def place(im, box, fill, auto_rotate=True):
    """사진을 칸(box)에 맞춘 (이미지, x, y, w, h)"""
    x, y, w, h = box
    if auto_rotate and (im.width > im.height) != (w > h) and abs(im.width - im.height) > 0.05 * max(im.size):
        im = im.transpose(Image.ROTATE_90)
    if fill:
        k = max(w / im.width, h / im.height)
        cw, ch = w / k, h / k
        l, t = (im.width - cw) / 2, (im.height - ch) / 2
        im = im.crop((int(l), int(t), int(l + cw), int(t + ch)))
        return im, x, y, w, h
    k = min(w / im.width, h / im.height)
    nw, nh = im.width * k, im.height * k
    return im, x + (w - nw) / 2, y + (h - nh) / 2, nw, nh


def render_page(images, page, page_w, page_h, scale=1.0, auto_rotate=True, captions=None, bg=(255, 255, 255)):
    """미리보기용 용지 그림 (scale: 용지 px → 미리보기 px)"""
    W, H = max(1, int(page_w * scale)), max(1, int(page_h * scale))
    canvas = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(canvas)
    for idx, box, fill in page:
        im = images[idx].convert("RGB")
        im2, x, y, w, h = place(im, box, fill, auto_rotate)
        tw, th = max(1, int(w * scale)), max(1, int(h * scale))
        t = im2.copy()
        t.thumbnail((tw * 2, th * 2))
        canvas.paste(t.resize((tw, th), Image.BILINEAR), (int(x * scale), int(y * scale)))
        if captions:
            d.text((int(x * scale), int((y + h) * scale) + 1), captions[idx][:40], fill=(90, 90, 90), font=font(max(8, 9 * scale * 4), False))
    return canvas


class PrintError(Exception):
    pass


def print_dialog_size_ok():
    """빌드 점검용: PRINTDLGW 구조체 크기가 Windows와 맞는지"""
    return ctypes.sizeof(_printdlg_struct()) in (66, 120)


def _printdlg_struct():
    from ctypes import wintypes

    class PRINTDLGW(ctypes.Structure):
        _fields_ = [("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND), ("hDevMode", wintypes.HGLOBAL),
                    ("hDevNames", wintypes.HGLOBAL), ("hDC", wintypes.HDC), ("Flags", wintypes.DWORD),
                    ("nFromPage", wintypes.WORD), ("nToPage", wintypes.WORD), ("nMinPage", wintypes.WORD),
                    ("nMaxPage", wintypes.WORD), ("nCopies", wintypes.WORD), ("hInstance", wintypes.HINSTANCE),
                    ("lCustData", wintypes.LPARAM), ("lpfnPrintHook", ctypes.c_void_p), ("lpfnSetupHook", ctypes.c_void_p),
                    ("lpPrintTemplateName", wintypes.LPCWSTR), ("lpSetupTemplateName", wintypes.LPCWSTR),
                    ("hPrintTemplate", wintypes.HGLOBAL), ("hSetupTemplate", wintypes.HGLOBAL)]
    return PRINTDLGW


def choose_printer(owner_hwnd=0):
    """Windows 인쇄 창을 띄운다. 반환: dict(hdc, w, h, dpi, name) 또는 None(취소)"""
    if not IS_WIN:
        raise PrintError("Windows에서만 인쇄할 수 있어요")
    from ctypes import wintypes
    PD = _printdlg_struct()
    pd = PD()
    pd.lStructSize = ctypes.sizeof(PD)
    pd.hwndOwner = owner_hwnd or None
    pd.Flags = 0x00000100 | 0x00000004 | 0x00000008 | 0x00040000  # RETURNDC | NOPAGENUMS | NOSELECTION | USEDEVMODECOPIESANDCOLLATE
    pd.nCopies = 1
    cd = ctypes.windll.comdlg32
    cd.PrintDlgW.argtypes = [ctypes.POINTER(PD)]
    if not cd.PrintDlgW(ctypes.byref(pd)):
        err = cd.CommDlgExtendedError()
        if err:
            raise PrintError(f"인쇄 창을 열지 못했어요 (오류 {err}). 설치된 프린터가 있는지 확인해 주세요.")
        return None
    g = ctypes.windll.gdi32
    hdc = pd.hDC
    name = ""
    try:
        k32 = ctypes.windll.kernel32
        k32.GlobalLock.restype = ctypes.c_void_p
        k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        if pd.hDevNames:
            p = k32.GlobalLock(pd.hDevNames)
            dev_off = ctypes.c_ushort.from_address(p + 2).value
            name = ctypes.wstring_at(p + dev_off * 2)
            k32.GlobalUnlock(pd.hDevNames)
    except Exception:
        pass
    for h in (pd.hDevMode, pd.hDevNames):
        if h:
            ctypes.windll.kernel32.GlobalFree(h)
    if not hdc:
        raise PrintError("프린터를 준비하지 못했어요")
    return {"hdc": hdc, "w": g.GetDeviceCaps(hdc, 8), "h": g.GetDeviceCaps(hdc, 10),  # HORZRES, VERTRES
            "dpi": g.GetDeviceCaps(hdc, 88) or 300, "name": name}


def print_pages(prn, images, pages, title="CaretView", auto_rotate=True, captions=None, progress=None):
    """choose_printer() 결과로 인쇄한다. images: PIL 목록."""
    from ctypes import wintypes
    g = ctypes.windll.gdi32
    hdc = prn["hdc"]

    class DOCINFOW(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_int), ("lpszDocName", wintypes.LPCWSTR), ("lpszOutput", wintypes.LPCWSTR),
                    ("lpszDatatype", wintypes.LPCWSTR), ("fwType", wintypes.DWORD)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
    g.StretchDIBits.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                wintypes.UINT, wintypes.DWORD]
    di = DOCINFOW()
    di.cbSize = ctypes.sizeof(DOCINFOW)
    di.lpszDocName = title[:120]
    if g.StartDocW(hdc, ctypes.byref(di)) <= 0:
        g.DeleteDC(hdc)
        raise PrintError("인쇄를 시작하지 못했어요 (프린터가 꺼져 있거나 다른 작업 중일 수 있어요)")
    try:
        g.SetStretchBltMode(hdc, 4)  # HALFTONE
        g.SetBrushOrgEx(hdc, 0, 0, None)
        for pi, page in enumerate(pages):
            g.StartPage(hdc)
            for idx, box, fill in page:
                im, x, y, w, h = place(images[idx].convert("RGB"), box, fill, auto_rotate)
                tw, th = max(1, int(round(w))), max(1, int(round(h)))
                if im.width > tw * 1.5 or im.height > th * 1.5:  # 프린터 해상도보다 큰 건 미리 줄여 보낸다
                    im = im.resize((tw, th), Image.LANCZOS)
                stride = (im.width * 3 + 3) // 4 * 4
                bits = im.tobytes("raw", "BGR", stride, -1)
                bmi = BITMAPINFOHEADER()
                bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = im.width, im.height, 1, 24
                buf = ctypes.create_string_buffer(bits)
                g.StretchDIBits(hdc, int(x), int(y), tw, th, 0, 0, im.width, im.height, buf, ctypes.byref(bmi), 0, 0x00CC0020)
                if captions:
                    _gdi_text(hdc, int(x), int(y + h) + 4, captions[idx][:60], prn["dpi"])
            g.EndPage(hdc)
            if progress:
                progress(pi + 1, len(pages))
        g.EndDoc(hdc)
    except Exception:
        g.AbortDoc(hdc)
        raise
    finally:
        g.DeleteDC(hdc)


def _gdi_text(hdc, x, y, text, dpi):
    g = ctypes.windll.gdi32
    h = -int(dpi * 8 / 72)  # 8pt
    f = g.CreateFontW(h, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0, "Malgun Gothic")
    old = g.SelectObject(hdc, f)
    g.SetBkMode(hdc, 1)
    g.SetTextColor(hdc, 0x555555)
    g.TextOutW(hdc, x, y, text, len(text))
    g.SelectObject(hdc, old)
    g.DeleteObject(f)
