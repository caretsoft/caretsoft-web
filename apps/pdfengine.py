# -*- coding: utf-8 -*-
"""
CaretPDF 처리 엔진 (화면과 분리 · 테스트 가능)

  Page   : 결과 PDF의 한 장 = (원본 파일, 원본 안의 쪽 번호, 추가 회전, 도장 목록)
  load() : PDF · 이미지 · AI(PDF 호환) · PSD 파일을 Page 목록으로
  save_pdf()     : 여러 Page를 PDF 하나로 (합치기 · 순서 · 회전 · 삭제 · 도장 반영, 필요하면 압축)
  split()        : 쪽마다 / 범위별 / N쪽씩 나누기
  to_images()    : PDF 쪽을 JPG · PNG로
  compress_file(): PDF 용량 줄이기

PDF 읽기·쓰기는 pypdf(BSD), 화면 그리기는 pypdfium2(Apache·BSD, 구글 PDFium), 이미지 → PDF는 img2pdf(무손실).
"""
import io
import os
import re
import tempfile
import threading

import pypdf
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf.generic import (DecodedStreamObject, DictionaryObject, NameObject, NumberObject,
                           RectangleObject)

try:
    import img2pdf
except Exception:  # pragma: no cover
    img2pdf = None

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIF = True
except Exception:  # pragma: no cover
    HEIF = False

Image.MAX_IMAGE_PIXELS = 300_000_000
RENDER_LOCK = threading.Lock()  # PDFium은 동시에 여러 곳에서 그리면 안 됨

PDF_EXT = {".pdf"}
AI_EXT = {".ai"}
PSD_EXT = {".psd", ".psb"}
IMG_EXT = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
if HEIF:
    IMG_EXT |= {".heic", ".heif"}
ALL_EXT = PDF_EXT | AI_EXT | PSD_EXT | IMG_EXT
A4 = (595.276, 841.89)


class NeedPassword(Exception):
    """암호가 걸린 PDF"""


class LoadError(Exception):
    """열 수 없는 파일 (사용자에게 그대로 보여줄 한국어 문장)"""


def human(n):
    if n is None:
        return "-"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit in ("B", "KB") else f"{n:.1f}{unit}"
        n /= 1024.0


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in PDF_EXT:
        return "pdf"
    if ext in AI_EXT:
        return "ai"
    if ext in PSD_EXT:
        return "psd"
    if ext in IMG_EXT:
        return "image"
    return None


def collect(paths):
    out, seen = [], set()

    def add(p):
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and kind_of(p):
            seen.add(k)
            out.append(os.path.abspath(p))

    for p in paths:
        if os.path.isdir(p):
            for f in sorted(os.listdir(p)):
                fp = os.path.join(p, f)
                if os.path.isfile(fp):
                    add(fp)
        elif os.path.isfile(p):
            add(p)
    return out


# ---------------------------------------------------------------------------
# 원본 보관소 (같은 파일을 여러 번 열지 않도록)
# ---------------------------------------------------------------------------
class Source:
    def __init__(self, path, kind, password=None):
        self.path, self.kind, self.password = path, kind, password
        self.reader = None      # pypdf (PDF · AI)
        self.doc = None         # pdfium (그리기용)
        self.image_path = None  # 이미지 · PSD → 그대로 또는 변환한 PNG
        self.size = os.path.getsize(path)

    def close(self):
        try:
            if self.doc is not None:
                self.doc.close()
        except Exception:
            pass


class Library:
    def __init__(self):
        self.sources = {}
        self.tmp = tempfile.mkdtemp(prefix="caretpdf_")

    def get(self, path):
        return self.sources[os.path.normcase(os.path.abspath(path))]

    def close(self):
        for s in self.sources.values():
            s.close()


class Page:
    __slots__ = ("src", "index", "rot", "stamps", "uid")
    _n = 0

    def __init__(self, src, index=0, rot=0):
        Page._n += 1
        self.src, self.index, self.rot, self.stamps, self.uid = src, index, rot % 360, [], Page._n

    def copy(self):
        p = Page(self.src, self.index, self.rot)
        p.stamps = [dict(s) for s in self.stamps]
        return p


def _open_pdf(src, password):
    try:
        r = pypdf.PdfReader(src.path, strict=False)
    except Exception as ex:
        raise LoadError("PDF를 열 수 없어요. 파일이 손상됐을 수 있어요.") from ex
    if r.is_encrypted:
        ok = False
        for pw in ([password] if password else []) + [""]:
            try:
                if r.decrypt(pw):
                    ok, src.password = True, pw
                    break
            except Exception:
                pass
        if not ok:
            raise NeedPassword(os.path.basename(src.path))
    src.reader = r
    try:
        src.doc = pdfium.PdfDocument(src.path, password=src.password or None)
    except Exception:
        src.doc = None
    return len(r.pages)


def load(lib, path, password=None):
    """파일 하나를 열어 Page 목록을 돌려준다."""
    path = os.path.abspath(path)
    kind = kind_of(path)
    if not kind:
        raise LoadError("지원하지 않는 파일이에요.")
    key = os.path.normcase(path)
    src = lib.sources.get(key)
    if src is None:
        src = Source(path, kind, password)
        if kind in ("pdf", "ai"):
            if kind == "ai":
                with open(path, "rb") as f:
                    head = f.read(1024)
                if b"%PDF" not in head:
                    raise LoadError("PDF 호환으로 저장되지 않은 AI 파일이에요. 일러스트레이터에서 "
                                    "'PDF 호환 파일 만들기'를 켜고 다시 저장해 주세요.")
            n = _open_pdf(src, password)
            if n == 0:
                raise LoadError("쪽이 없는 PDF예요.")
        elif kind == "psd":
            try:
                im = Image.open(path)
                im.load()
            except Exception as ex:
                raise LoadError("PSD를 열 수 없어요. 포토샵에서 '호환성 최대화'를 켜고 저장했는지 확인해 주세요.") from ex
            out = os.path.join(lib.tmp, f"psd_{len(lib.sources)}.png")
            if im.mode == "CMYK":
                im = im.convert("RGB")
            elif im.mode not in ("RGB", "RGBA", "L"):
                im = im.convert("RGBA")
            im.save(out)
            src.image_path = out
        else:
            try:
                with Image.open(path) as im:
                    im.verify()
            except Exception as ex:
                raise LoadError("이미지를 열 수 없어요. 파일이 손상됐을 수 있어요.") from ex
            src.image_path = path
        lib.sources[key] = src
    if src.reader is not None:
        return [Page(src, i) for i in range(len(src.reader.pages))]
    return [Page(src, 0)]


# ---------------------------------------------------------------------------
# 그리기 (썸네일 · 미리보기 · PDF → 이미지)
# ---------------------------------------------------------------------------
def page_size(page):
    """보이는 방향 기준 (가로pt, 세로pt)"""
    s = page.src
    if s.reader is not None:
        p = s.reader.pages[page.index]
        w, h = float(p.mediabox.width), float(p.mediabox.height)
        r = (int(p.get("/Rotate", 0) or 0) + page.rot) % 360
    else:
        with Image.open(s.image_path) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
        r = page.rot
    return (h, w) if r in (90, 270) else (w, h)


def render(page, max_px=None, dpi=None):
    """보이는 그대로(회전 반영) PIL 이미지. 도장은 미리보기에 같이 그린다."""
    s = page.src
    if s.reader is not None and s.doc is not None:
        with RENDER_LOCK:
            pg = s.doc[page.index]
            w, h = pg.get_size()
            scale = dpi / 72.0 if dpi else (max_px or 300) / max(w, h)
            bm = pg.render(scale=scale, rotation=page.rot, may_draw_forms=True)
            im = bm.to_pil().convert("RGB")
            pg.close()
    elif s.reader is not None:
        im = Image.new("RGB", (int((max_px or 300) * 0.7), max_px or 300), "white")
    else:
        im = Image.open(s.image_path)
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, "white")
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
        if page.rot:
            im = im.rotate(-page.rot, expand=True)
        if max_px:
            im.thumbnail((max_px, max_px), Image.LANCZOS)
    for st in page.stamps:
        try:
            mark = Image.open(st["path"]).convert("RGBA")
            sw = max(1, int(im.width * st["w"]))
            sh = max(1, round(mark.height * sw / mark.width))
            mark = mark.resize((sw, sh), Image.LANCZOS)
            im.paste(mark, (int(im.width * st["x"]), int(im.height * st["y"])), mark)
        except Exception:
            pass
    return im


# ---------------------------------------------------------------------------
# 보기 (뷰어): 글자 찾기 · 글자 꺼내기 · 인쇄
# ---------------------------------------------------------------------------
def has_text_layer(page):
    return page.src.doc is not None


def page_text(page):
    """쪽의 글자 (스캔본처럼 글자 정보가 없으면 빈 문자열)"""
    s = page.src
    if s.doc is None:
        return ""
    with RENDER_LOCK:
        pg = s.doc[page.index]
        tp = pg.get_textpage()
        try:
            return tp.get_text_range() or ""
        finally:
            tp.close()
            pg.close()


def search_page(page, query, match_case=False):
    """쪽에서 query를 찾아, 보이는 그림(회전 반영) 기준 0~1 비율 사각형 목록을 돌려준다.
    한 번 찾은 결과는 여러 줄에 걸칠 수 있어 [[(x0,y0,x1,y1), ...], ...] 꼴."""
    s = page.src
    if s.doc is None or not query:
        return []
    import ctypes
    import pypdfium2.raw as R
    hits = []
    with RENDER_LOCK:
        pg = s.doc[page.index]
        tp = pg.get_textpage()
        try:
            w, h = pg.get_size()
            rot = (page.rot // 90) % 4
            W, H = (int(h * 4), int(w * 4)) if rot % 2 else (int(w * 4), int(h * 4))
            dx, dy = ctypes.c_int(), ctypes.c_int()

            def dev(x, y):
                R.FPDF_PageToDevice(pg.raw, 0, 0, W, H, rot, x, y, ctypes.byref(dx), ctypes.byref(dy))
                return dx.value / W, dy.value / H
            sr = tp.search(query, match_case=match_case)
            while len(hits) < 500:
                r = sr.get_next()
                if not r:
                    break
                rects = []
                for k in range(tp.count_rects(r[0], r[1])):
                    l, b, rr, tt = tp.get_rect(k)
                    (ax, ay), (bx, by) = dev(l, tt), dev(rr, b)
                    rects.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)))
                if rects:
                    hits.append(rects)
            try:
                sr.close()
            except Exception:
                pass
        finally:
            tp.close()
            pg.close()
    return hits


class _LazyPages:
    """인쇄할 때 쪽 그림을 하나씩 그려 넘긴다 (메모리 아끼기)."""
    def __init__(self, pages, dpi):
        self.pages, self.dpi = pages, dpi

    def __len__(self):
        return len(self.pages)

    def __getitem__(self, i):
        return render(self.pages[i], dpi=self.dpi)


def print_document(pages, owner_hwnd=0, title="CaretPDF", progress=None):
    """Windows 인쇄 창을 띄우고 쪽마다 한 장씩 인쇄한다. 취소하면 False."""
    import viewengine as V
    prn = V.choose_printer(owner_hwnd)
    if not prn:
        return False
    dpi = max(100, min(int(prn.get("dpi") or 300), 240))
    box = (0, 0, prn["w"], prn["h"])
    layout = [[(i, box, False)] for i in range(len(pages))]
    V.print_pages(prn, _LazyPages(pages, dpi), layout, title=title, auto_rotate=True, progress=progress)
    return True


# ---------------------------------------------------------------------------
# 저장
# ---------------------------------------------------------------------------
def _image_pdf_bytes(path, fit_a4):
    """이미지 한 장 → 한 쪽짜리 PDF 바이트. JPG는 다시 압축하지 않음."""
    im = Image.open(path)
    orient = 1
    try:
        orient = im.getexif().get(0x0112, 1)
    except Exception:
        pass
    passthrough = (im.format == "JPEG" and orient in (0, 1) and im.mode in ("RGB", "L", "CMYK"))
    if passthrough:
        with open(path, "rb") as f:
            data = f.read()
    else:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, "white")
            bg.paste(rgba, mask=rgba.getchannel("A"))
            im = bg
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        if im.width * im.height > 4_000_000 or (im.format or "").upper() in ("JPEG", "HEIF", "WEBP"):
            im.save(buf, "JPEG", quality=92)
        else:
            im.save(buf, "PNG")
        data = buf.getvalue()
    if img2pdf is not None:
        if fit_a4:
            lay = img2pdf.get_layout_fun(A4, fit=img2pdf.FitMode.into, auto_orient=True)
            return img2pdf.convert(data, layout_fun=lay, rotation=img2pdf.Rotation.ifvalid, engine=img2pdf.Engine.internal)
        return img2pdf.convert(data, rotation=img2pdf.Rotation.ifvalid, engine=img2pdf.Engine.internal)
    buf = io.BytesIO()  # 대체 경로: Pillow
    Image.open(io.BytesIO(data)).convert("RGB").save(buf, "PDF", resolution=150)
    return buf.getvalue()


def _stamp_xobjects(writer, path):
    im = Image.open(path).convert("RGBA")
    if max(im.size) > 1600:
        im.thumbnail((1600, 1600), Image.LANCZOS)
    rgb = im.convert("RGB").tobytes()
    alpha = im.getchannel("A").tobytes()
    smask = DecodedStreamObject()
    smask.set_data(alpha)
    smask.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                  NameObject("/Width"): NumberObject(im.width), NameObject("/Height"): NumberObject(im.height),
                  NameObject("/ColorSpace"): NameObject("/DeviceGray"), NameObject("/BitsPerComponent"): NumberObject(8)})
    smask = smask.flate_encode()
    img = DecodedStreamObject()
    img.set_data(rgb)
    img.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                NameObject("/Width"): NumberObject(im.width), NameObject("/Height"): NumberObject(im.height),
                NameObject("/ColorSpace"): NameObject("/DeviceRGB"), NameObject("/BitsPerComponent"): NumberObject(8)})
    img = img.flate_encode()
    img[NameObject("/SMask")] = writer._add_object(smask)
    return writer._add_object(img), im.width, im.height


def _place(r, box, px, py):
    """보이는 화면의 점(pt, 왼쪽 위 기준) → PDF 사용자 좌표"""
    x0, y0, x1, y1 = box
    return {0: (x0 + px, y1 - py), 90: (x0 + py, y0 + px), 180: (x1 - px, y0 + py), 270: (x1 - py, y1 - px)}[r]


def _vec(r, dx, dy):
    return {0: (dx, -dy), 90: (dy, dx), 180: (-dx, dy), 270: (-dy, -dx)}[r]


def _apply_stamps(writer, wp, stamps, cache):
    if not stamps:
        return
    mb = wp.mediabox
    box = (float(mb.left), float(mb.bottom), float(mb.right), float(mb.top))
    W, H = box[2] - box[0], box[3] - box[1]
    r = int(wp.get("/Rotate", 0) or 0) % 360
    VW, VH = (H, W) if r in (90, 270) else (W, H)
    ops, xobjs = [], DictionaryObject()
    for i, st in enumerate(stamps):
        if st["path"] not in cache:
            cache[st["path"]] = _stamp_xobjects(writer, st["path"])
        ref, iw, ih = cache[st["path"]]
        sw = VW * st["w"]
        sh = sw * ih / iw
        px, py = VW * st["x"], VH * st["y"]
        e, f = _place(r, box, px, py + sh)       # 도장의 보이는 왼쪽 아래
        a, b = _vec(r, sw, 0)                    # 오른쪽 방향
        c, d = _vec(r, 0, -sh)                   # 위쪽 방향
        name = f"/CaretStamp{i}"
        xobjs[NameObject(name)] = ref
        ops.append(f"q {a:.4f} {b:.4f} {c:.4f} {d:.4f} {e:.4f} {f:.4f} cm {name} Do Q")
    over = pypdf.PageObject.create_blank_page(writer, width=W, height=H)
    over.mediabox = RectangleObject(box)
    content = DecodedStreamObject()
    content.set_data("\n".join(ops).encode("ascii"))
    over[NameObject("/Contents")] = writer._add_object(content)
    over[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): xobjs})
    wp.merge_page(over)


def build_writer(pages, fit_a4=True, progress=None):
    w = pypdf.PdfWriter()
    img_cache, stamp_cache = {}, {}
    for i, pg in enumerate(pages):
        s = pg.src
        if s.reader is not None:
            wp = w.add_page(s.reader.pages[pg.index])
        else:
            key = (s.image_path, fit_a4)
            if key not in img_cache:
                img_cache[key] = pypdf.PdfReader(io.BytesIO(_image_pdf_bytes(s.image_path, fit_a4)))
            wp = w.add_page(img_cache[key].pages[0])
        if pg.rot:
            wp.rotate(pg.rot)
        _apply_stamps(w, wp, pg.stamps, stamp_cache)
        if progress:
            progress(i + 1, len(pages))
    return w


def compress_writer(w, level="normal", progress=None):
    """그림을 줄이고 다시 압축. level: light(200dpi·85) / normal(150dpi·75) / strong(100dpi·60)"""
    dpi, q = {"light": (200, 85), "normal": (150, 75), "strong": (100, 60)}[level]
    done = 0
    pages = list(w.pages)
    for n, page in enumerate(pages):
        pw_in = float(page.mediabox.width) / 72.0
        ph_in = float(page.mediabox.height) / 72.0
        cap = max(pw_in, ph_in) * dpi
        try:
            imgs = list(page.images)
        except Exception:
            imgs = []
        for img in imgs:
            try:
                obj = img.indirect_reference.get_object() if img.indirect_reference else None
                if obj is None or "/SMask" in obj or "/Mask" in obj or obj.get("/ImageMask"):
                    continue
                if int(obj.get("/BitsPerComponent", 8)) != 8:
                    continue
                pil = img.image
                if pil.mode not in ("RGB", "L") or min(pil.size) < 64:
                    continue
                before = len(obj.get_data()) if hasattr(obj, "get_data") else 0
                big = max(pil.size)
                if big > cap * 1.15:
                    k = cap / big
                    pil = pil.resize((max(1, int(pil.width * k)), max(1, int(pil.height * k))), Image.LANCZOS)
                elif obj.get("/Filter") == "/DCTDecode" and before < pil.width * pil.height * 0.25:
                    continue  # 이미 잘 압축된 JPG
                buf = io.BytesIO()
                pil.save(buf, "JPEG", quality=q, optimize=True)
                if before and len(buf.getvalue()) >= before:
                    continue
                img.replace(pil, quality=q)
                done += 1
            except Exception:
                continue
        try:
            page.compress_content_streams()
        except Exception:
            pass
        if progress:
            progress(n + 1, len(pages))
    try:
        w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
    except Exception:
        pass
    return done


def write(w, out_path):
    tmp = out_path + ".part"
    with open(tmp, "wb") as f:
        w.write(f)
    os.replace(tmp, out_path)
    return os.path.getsize(out_path)


def save_pdf(pages, out_path, fit_a4=True, compress=None, progress=None):
    w = build_writer(pages, fit_a4, progress)
    if compress:
        compress_writer(w, compress)
    return write(w, out_path)


def unique(path):
    base, ext = os.path.splitext(path)
    cand, i = path, 1
    while os.path.exists(cand):
        cand = f"{base} ({i}){ext}"
        i += 1
    return cand


# ---------------------------------------------------------------------------
# 나누기
# ---------------------------------------------------------------------------
def parse_ranges(text, n):
    """'1-3, 5, 8-' → [(0,2),(4,4),(7,n-1)]  (0부터). 잘못되면 ValueError(한국어)"""
    out = []
    t = (text or "").replace(" ", "").replace("~", "-").replace("，", ",")
    if not t:
        raise ValueError("쪽 범위를 적어 주세요. 예) 1-3, 5, 8-10")
    for part in t.split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)|(\d+)", part)
        if not m:
            raise ValueError(f"'{part}'를 이해하지 못했어요. 예) 1-3, 5, 8-10")
        if m.group(3):
            a = b = int(m.group(3))
        else:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else n
        if a > b:
            raise ValueError(f"'{part}': 앞 숫자가 뒤 숫자보다 커요. 예) {b}-{a}")
        if a < 1 or b > n:
            raise ValueError(f"'{part}'는 1~{n}쪽 안에서 적어 주세요.")
        out.append((a - 1, b - 1))
    return out


def split(pages, out_dir, stem, mode, value="", progress=None):
    """mode: each | ranges | every. 만든 파일 경로 목록"""
    n = len(pages)
    if mode == "each":
        groups = [(i, i) for i in range(n)]
    elif mode == "every":
        k = max(1, int(value or 1))
        groups = [(i, min(n, i + k) - 1) for i in range(0, n, k)]
    else:
        groups = parse_ranges(value, n)
    os.makedirs(out_dir, exist_ok=True)
    digits = len(str(n))
    files = []
    for gi, (a, b) in enumerate(groups):
        tag = f"{a + 1:0{digits}d}" if a == b else f"{a + 1:0{digits}d}-{b + 1:0{digits}d}"
        p = unique(os.path.join(out_dir, f"{stem}_{tag}.pdf"))
        save_pdf(pages[a:b + 1], p)
        files.append(p)
        if progress:
            progress(gi + 1, len(groups))
    return files


# ---------------------------------------------------------------------------
# PDF → 이미지
# ---------------------------------------------------------------------------
def to_images(pages, out_dir, stem, fmt="jpg", dpi=150, progress=None):
    os.makedirs(out_dir, exist_ok=True)
    digits = max(2, len(str(len(pages))))
    files = []
    for i, pg in enumerate(pages):
        im = render(pg, dpi=dpi)
        p = unique(os.path.join(out_dir, f"{stem}_{i + 1:0{digits}d}.{fmt}"))
        if fmt == "jpg":
            im.save(p, "JPEG", quality=90, optimize=True, dpi=(dpi, dpi))
        else:
            im.save(p, "PNG", optimize=False, dpi=(dpi, dpi))
        files.append(p)
        if progress:
            progress(i + 1, len(pages))
    return files


def compress_file(path, out_path, level="normal", password=None):
    lib = Library()
    try:
        pages = load(lib, path, password)
        size = save_pdf(pages, out_path, compress=level)
        return os.path.getsize(path), size
    finally:
        lib.close()

