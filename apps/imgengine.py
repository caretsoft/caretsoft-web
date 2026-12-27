# -*- coding: utf-8 -*-
"""
CaretImage 처리 엔진 (화면과 분리 · 테스트 가능)

옵션(dict) 한 벌로 이미지 한 장을 처리한다.
  resize   : {"mode": none|long|width|height|percent|square, "value": int, "square": pad|crop,
              "no_upscale": bool, "bg": "#ffffff"}
  format   : keep|jpg|png|webp
  quality  : 1~100
  target_kb: 0(사용 안 함) 또는 목표 용량(KB)
  strip    : 위치·촬영 정보(EXIF) 지우기
  watermark: {"on": bool, "kind": text|image, "text": str, "image": path, "size": % of width,
              "opacity": 0~100, "pos": tl|tc|tr|ml|mc|mr|bl|bc|br|tile, "color": "#ffffff"}
  rename   : {"on": bool, "pattern": "{이름}_{번호}", "start": 1, "digits": 2}
  output   : {"mode": sub|folder, "sub": "CaretImage", "folder": path}
"""
import datetime
import io
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

try:  # 아이폰 사진(HEIC)
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIF = True
except Exception:  # pragma: no cover
    HEIF = False

Image.MAX_IMAGE_PIXELS = 300_000_000  # 파노라마 등 큰 사진 허용 (약 3억 화소)

READ_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".jfif"}
if HEIF:
    READ_EXT |= {".heic", ".heif"}
OUT_EXT = {"jpg": ".jpg", "png": ".png", "webp": ".webp"}
OUT_EXT_SET = {"jpg": (".jpg", ".jpeg", ".jfif"), "png": (".png",), "webp": (".webp",)}
PIL_FMT = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}

DEFAULT_OPTS = {
    "resize": {"mode": "long", "value": 1600, "square": "pad", "no_upscale": True, "bg": "#ffffff"},
    "format": "jpg", "quality": 85, "target_kb": 0, "strip": True,
    "watermark": {"on": False, "kind": "text", "text": "© caretsoft", "image": "", "size": 4,
                  "opacity": 60, "pos": "br", "color": "#ffffff"},
    "rename": {"on": False, "pattern": "{이름}_{번호}", "start": 1, "digits": 2},
    "output": {"mode": "sub", "sub": "CaretImage", "folder": ""},
    "cutout": {"on": False, "bg": "transparent", "color": "#ffffff", "fit": "none", "margin": 8, "shadow": False},
}

# 많이 쓰는 용도별 추천값 (공식 규격이 아니라 실무에서 무난한 값)
PRESETS = [
    {"id": "detail", "name": "상세페이지", "desc": "가로 860px · JPG",
     "opts": {"resize": {"mode": "width", "value": 860}, "format": "jpg", "quality": 88, "target_kb": 0}},
    {"id": "thumb", "name": "대표 이미지", "desc": "1000px 정사각 · 흰 여백",
     "opts": {"resize": {"mode": "square", "value": 1000, "square": "pad"}, "format": "jpg", "quality": 90, "target_kb": 0}},
    {"id": "blog", "name": "블로그", "desc": "긴 변 1200px · JPG",
     "opts": {"resize": {"mode": "long", "value": 1200}, "format": "jpg", "quality": 85, "target_kb": 0}},
    {"id": "mail", "name": "메일 첨부", "desc": "1600px · 500KB 이하",
     "opts": {"resize": {"mode": "long", "value": 1600}, "format": "jpg", "quality": 85, "target_kb": 500}},
    {"id": "kakao", "name": "카톡 전송", "desc": "긴 변 1280px · JPG",
     "opts": {"resize": {"mode": "long", "value": 1280}, "format": "jpg", "quality": 85, "target_kb": 0}},
    {"id": "cutout", "name": "누끼 대표 이미지", "desc": "배경 지우고 흰 정사각 1000px",
     "opts": {"resize": {"mode": "square", "value": 1000, "square": "pad"}, "format": "jpg", "quality": 92, "target_kb": 0,
              "cutout": {"on": True, "bg": "white", "fit": "square", "shadow": False}}},
    {"id": "web", "name": "웹 최적화", "desc": "긴 변 1600px · WebP",
     "opts": {"resize": {"mode": "long", "value": 1600}, "format": "webp", "quality": 80, "target_kb": 0}},
]


def merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def is_image(path):
    return os.path.splitext(path)[1].lower() in READ_EXT


def collect(paths, recursive=True):
    """파일·폴더 목록에서 이미지 파일만 골라 중복 없이."""
    out, seen = [], set()

    def add(p):
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and is_image(p):
            seen.add(k)
            out.append(os.path.abspath(p))

    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d != "CaretImage"] if recursive else []
                for f in sorted(files):
                    add(os.path.join(root, f))
        elif os.path.isfile(p):
            add(p)
    return out


def human(n):
    if n is None:
        return "-"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit in ("B", "KB") else f"{n:.1f}{unit}"
        n /= 1024.0


def hex_rgb(h):
    h = (h or "#ffffff").lstrip("#")
    if len(h) != 6:
        return (255, 255, 255)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------------------
# 열기
# ---------------------------------------------------------------------------
def open_image(path):
    im = Image.open(path)
    try:
        im.seek(0)  # 움직이는 GIF·WebP는 첫 장
    except Exception:
        pass
    info = {"icc": im.info.get("icc_profile"), "exif": im.info.get("exif"), "src_fmt": (im.format or "").upper()}
    im = ImageOps.exif_transpose(im)  # 휴대폰 사진 회전 바로잡기
    im.load()
    info["size"] = im.size
    return im, info


def probe(path):
    """목록 표시용: (가로, 세로, 용량)"""
    try:
        size = os.path.getsize(path)
        with Image.open(path) as im:
            w, h = im.size
            try:
                o = im.getexif().get(0x0112, 1)
                if o in (5, 6, 7, 8):
                    w, h = h, w
            except Exception:
                pass
        return w, h, size
    except Exception:
        return None, None, None


# ---------------------------------------------------------------------------
# 크기
# ---------------------------------------------------------------------------
def target_size(w, h, r):
    mode, v = r.get("mode", "none"), int(r.get("value") or 0)
    if mode == "none" or v <= 0:
        return w, h
    if mode == "long":
        s = v / max(w, h)
    elif mode == "width":
        s = v / w
    elif mode == "height":
        s = v / h
    elif mode == "percent":
        s = v / 100.0
    elif mode == "square":
        s = v / max(w, h) if r.get("square", "pad") == "pad" else v / min(w, h)
    else:
        return w, h
    if r.get("no_upscale", True) and s > 1 and mode != "percent":
        s = 1.0
    return max(1, round(w * s)), max(1, round(h * s))


def do_resize(im, r):
    w, h = im.size
    nw, nh = target_size(w, h, r)
    if (nw, nh) != (w, h):
        im = im.resize((nw, nh), Image.LANCZOS, reducing_gap=3.0)
    if r.get("mode") == "square" and int(r.get("value") or 0) > 0:
        side = int(r["value"])
        if r.get("no_upscale", True):
            side = min(side, max(im.size)) if r.get("square", "pad") == "pad" else min(side, min(im.size))
        if r.get("square", "pad") == "crop":
            l, t = (im.width - side) // 2, (im.height - side) // 2
            im = im.crop((max(0, l), max(0, t), max(0, l) + min(side, im.width), max(0, t) + min(side, im.height)))
        else:
            bg = hex_rgb(r.get("bg"))
            mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
            canvas = Image.new(mode, (side, side), bg + (((0,) if r.get("_clear") else (255,)) if mode == "RGBA" else ()))
            canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im if im.mode == "RGBA" else None)
            im = canvas
    return im


# ---------------------------------------------------------------------------
# 워터마크
# ---------------------------------------------------------------------------
_FONT_CACHE = {}


def wm_font(px):
    if px in _FONT_CACHE:
        return _FONT_CACHE[px]
    names = ["malgunbd.ttf", "malgun.ttf", "NanumGothicBold.ttf", "NanumGothic.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
    dirs = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"), "/usr/share/fonts/truetype/nanum",
            "/usr/share/fonts/truetype/dejavu"]
    f = None
    for d in dirs:
        for n in names:
            try:
                f = ImageFont.truetype(os.path.join(d, n), px)
                break
            except Exception:
                continue
        if f:
            break
    if f is None:
        try:
            f = ImageFont.load_default(px)
        except TypeError:
            f = ImageFont.load_default()
    _FONT_CACHE[px] = f
    return f


def _mark_layer(im, wm, logo_cache=None):
    """워터마크 한 개(RGBA)를 만든다."""
    W = im.width
    alpha = max(0, min(100, int(wm.get("opacity", 60)))) / 100.0
    if wm.get("kind") == "image" and wm.get("image"):
        logo = (logo_cache or {}).get(wm["image"])
        if logo is None:
            logo = Image.open(wm["image"]).convert("RGBA")
            if logo_cache is not None:
                logo_cache[wm["image"]] = logo
        tw = max(8, int(W * max(1, int(wm.get("size", 15))) / 100.0))
        mark = logo.resize((tw, max(1, round(logo.height * tw / logo.width))), Image.LANCZOS)
    else:
        text = (wm.get("text") or "").strip() or "©"
        px = max(10, int(W * max(1, int(wm.get("size", 4))) / 100.0))
        f = wm_font(px)
        box = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=f, stroke_width=max(1, px // 18))
        pad = max(2, px // 10)
        mark = Image.new("RGBA", (box[2] - box[0] + pad * 2, box[3] - box[1] + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(mark)
        rgb = hex_rgb(wm.get("color", "#ffffff"))
        shade = (0, 0, 0) if sum(rgb) > 380 else (255, 255, 255)
        d.text((pad - box[0], pad - box[1]), text, font=f, fill=rgb + (255,),
               stroke_width=max(1, px // 18), stroke_fill=shade + (110,))
    if alpha < 1:
        a = mark.getchannel("A").point(lambda v: int(v * alpha))
        mark.putalpha(a)
    return mark


def do_watermark(im, wm, logo_cache=None):
    if not wm or not wm.get("on"):
        return im
    if wm.get("kind") == "image" and not (wm.get("image") and os.path.exists(wm["image"])):
        return im
    mark = _mark_layer(im, wm, logo_cache)
    base = im.convert("RGBA")
    W, H = base.size
    mw, mh = mark.size
    m = max(4, int(min(W, H) * 0.03))
    pos = wm.get("pos", "br")
    if pos == "tile":
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        rot = mark.rotate(30, expand=True, resample=Image.BICUBIC)
        sx, sy = rot.width + max(40, W // 10), rot.height + max(40, H // 8)
        for yy, y in enumerate(range(-rot.height // 2, H, sy)):
            off = (sx // 2) if yy % 2 else 0
            for x in range(-rot.width // 2 + off, W, sx):
                layer.paste(rot, (x, y), rot)
        out = Image.alpha_composite(base, layer)
    else:
        col = {"l": m, "c": (W - mw) // 2, "r": W - mw - m}[pos[1]]
        row = {"t": m, "m": (H - mh) // 2, "b": H - mh - m}[pos[0]]
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        layer.paste(mark, (col, row), mark)
        out = Image.alpha_composite(base, layer)
    return out if im.mode == "RGBA" else out.convert(im.mode if im.mode in ("RGB", "L") else "RGB")


# ---------------------------------------------------------------------------
# 저장
# ---------------------------------------------------------------------------
def out_format(path, fmt):
    if fmt != "keep":
        return fmt
    ext = os.path.splitext(path)[1].lower()
    return {".png": "png", ".webp": "webp", ".gif": "png", ".bmp": "png", ".tif": "png", ".tiff": "png"}.get(ext, "jpg")


def flatten(im, fmt, bg="#ffffff"):
    if fmt == "jpg":
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, hex_rgb(bg))
            canvas.paste(rgba, mask=rgba.getchannel("A"))
            return canvas
        return im.convert("RGB") if im.mode not in ("RGB", "L") else im
    if im.mode == "CMYK" or im.mode.startswith("I") or im.mode == "F":
        return im.convert("RGB")
    if im.mode == "P":
        return im.convert("RGBA")
    return im


def encode(im, fmt, quality, info, strip=True):
    buf = io.BytesIO()
    kw = {}
    if info.get("icc"):
        kw["icc_profile"] = info["icc"]
    if not strip and info.get("exif") and fmt in ("jpg", "webp"):
        try:
            ex = Image.Exif()
            ex.load(info["exif"])
            ex[0x0112] = 1  # 이미 회전을 반영했으니 방향 정보는 기본값으로
            kw["exif"] = ex.tobytes()
        except Exception:
            pass
    if fmt == "jpg":
        im.save(buf, "JPEG", quality=int(quality), optimize=True, progressive=True,
                subsampling=0 if quality >= 92 else 2, **kw)
    elif fmt == "webp":
        im.save(buf, "WEBP", quality=int(quality), method=4, **kw)
    else:
        im.save(buf, "PNG", optimize=True, **kw)
    return buf.getvalue()


def fit_target(im, fmt, quality, target, info, strip):
    """목표 용량(바이트) 이하가 되도록 품질 → 크기 순서로 낮춘다. (data, 최종 품질, 줄였는지, 최종 이미지)"""
    data = encode(im, fmt, quality, info, strip)
    if len(data) <= target:
        return data, quality, False, im
    cur, shrunk = im, False
    if fmt == "png":
        cur = im.convert("RGBA").quantize(256, method=Image.FASTOCTREE) if im.mode in ("RGBA", "LA") \
            else im.convert("RGB").quantize(256)
    for _ in range(6):
        if fmt in ("jpg", "webp"):
            lo, hi, best = 40, int(quality), None
            while lo <= hi:
                mid = (lo + hi) // 2
                d = encode(cur, fmt, mid, info, strip)
                if len(d) <= target:
                    best, lo = (d, mid), mid + 1
                else:
                    hi = mid - 1
                    data = d if mid == 40 else data
            if best:
                return best[0], best[1], shrunk, cur
            q, last = 40, len(data)
        else:
            d = encode(cur, fmt, quality, info, strip)
            if len(d) <= target:
                return d, quality, shrunk, cur
            q, last = quality, len(d)
        # 용량은 대략 면적에 비례: 필요한 만큼 한 번에 줄인다
        k = max(0.3, min(0.92, (target / max(1, last)) ** 0.5 * 0.95))
        cur = cur.resize((max(1, int(cur.width * k)), max(1, int(cur.height * k))),
                         Image.LANCZOS if cur.mode != "P" else Image.NEAREST)
        shrunk = True
    return encode(cur, fmt, q, info, strip), q, shrunk, cur


def render(path, opts, logo_cache=None):
    """처리된 이미지와 인코딩 결과. 반환: (Image, bytes, fmt, note)"""
    o = merge(DEFAULT_OPTS, opts)
    im, info = open_image(path)
    cut = o.get("cutout") or {}
    note = ""
    if cut.get("on"):  # 누끼: 배경 지우기 → 배경 · 자르기 (크기 바꾸기 전에)
        import cutengine as K
        if not K.model_ready():
            raise RuntimeError("배경 지우기 부품이 아직 없어요")
        im = K.compose(K.cutout_cached(path, im), bg=cut.get("bg", "transparent"), color=cut.get("color", "#ffffff"),
                       fit=cut.get("fit", "none"), margin=int(cut.get("margin", 8)), shadow=bool(cut.get("shadow")))
    rs = dict(o["resize"])
    if cut.get("on"):  # 정사각 여백도 누끼 배경과 같게
        if cut.get("bg", "transparent") == "transparent":
            rs["_clear"] = True
        elif cut.get("bg") == "color":
            rs["bg"] = cut.get("color", "#ffffff")
    im = do_resize(im, rs)
    im = do_watermark(im, o["watermark"], logo_cache)
    fmt = out_format(path, o["format"])
    if cut.get("on") and cut.get("bg", "transparent") == "transparent" and fmt == "jpg":
        fmt = "png"  # JPG는 투명을 못 담음
        note = "투명 배경이라 PNG로 저장했어요"
    im = flatten(im, fmt, o["resize"].get("bg", "#ffffff"))
    q = max(1, min(100, int(o.get("quality", 85))))
    if int(o.get("target_kb") or 0) > 0:
        data, q2, shrunk, im = fit_target(im, fmt, q, int(o["target_kb"]) * 1024, info, o.get("strip", True))
        if shrunk:
            note = "용량에 맞추려고 크기도 줄였어요"
        elif q2 < q:
            note = f"품질 {q2}로 맞췄어요"
        if len(data) > int(o["target_kb"]) * 1024:
            note = "목표 용량까지 줄이지 못했어요"
    else:
        data = encode(im, fmt, q, info, o.get("strip", True))
    # 형식·크기·워터마크가 그대로인데 결과가 더 크면 원본을 그대로 쓴다
    same_fmt = out_format(path, "keep") == fmt and os.path.splitext(path)[1].lower() in OUT_EXT_SET[fmt]
    if same_fmt and not cut.get("on") and im.size == info["size"] and not o["watermark"].get("on") and (o.get("strip", True) is False or not info.get("exif")):
        try:
            if os.path.getsize(path) <= len(data):
                with open(path, "rb") as f:
                    data = f.read()
                note = "원본이 더 작아서 그대로 뒀어요"
        except OSError:
            pass
    return im, data, fmt, note


# ---------------------------------------------------------------------------
# 이름 · 저장 위치
# ---------------------------------------------------------------------------
BAD = '<>:"/\\|?*'


def make_name(path, idx, opts, size):
    o = merge(DEFAULT_OPTS, opts)
    stem = os.path.splitext(os.path.basename(path))[0]
    rn = o["rename"]
    if not rn.get("on"):
        return stem
    n = int(rn.get("start", 1)) + idx
    num = str(n).zfill(max(1, int(rn.get("digits", 2))))
    name = (rn.get("pattern") or "{이름}")
    try:
        from i18n import untok
        name = untok(name)
    except Exception:
        pass
    for k, v in (("{이름}", stem), ("{번호}", num), ("{날짜}", datetime.date.today().strftime("%Y%m%d")),
                 ("{가로}", str(size[0])), ("{세로}", str(size[1]))):
        name = name.replace(k, v)
    name = "".join("_" if c in BAD else c for c in name).strip(" .") or stem
    return name


def out_dir(path, opts):
    o = merge(DEFAULT_OPTS, opts)["output"]
    if o.get("mode") == "folder" and o.get("folder"):
        return o["folder"]
    return os.path.join(os.path.dirname(path), o.get("sub") or "CaretImage")


def unique(path, taken):
    base, ext = os.path.splitext(path)
    cand, i = path, 1
    while os.path.exists(cand) or os.path.normcase(cand) in taken:
        cand = f"{base} ({i}){ext}"
        i += 1
    taken.add(os.path.normcase(cand))
    return cand


def process(path, idx, opts, taken, logo_cache=None):
    """한 장 처리 후 저장. 반환 dict: src, dst, before, after, w, h, note"""
    before = os.path.getsize(path)
    im, data, fmt, note = render(path, opts, logo_cache)
    folder = out_dir(path, opts)
    os.makedirs(folder, exist_ok=True)
    dst = unique(os.path.join(folder, make_name(path, idx, opts, im.size) + OUT_EXT[fmt]), taken)
    if os.path.normcase(os.path.abspath(dst)) == os.path.normcase(os.path.abspath(path)):
        dst = unique(dst, taken)  # 원본은 절대 덮어쓰지 않음
    with open(dst, "wb") as f:
        f.write(data)
    return {"src": path, "dst": dst, "before": before, "after": len(data), "w": im.width, "h": im.height, "note": note}
