# -*- coding: utf-8 -*-
"""
누끼(배경 지우기) 엔진 — CaretImage에서 사용

  - 모델: IS-Net(DIS, Apache-2.0)을 8비트로 줄인 ONNX 파일. 처음 쓸 때 한 번만 받아 PC에 저장한다
    (받는 곳: caretsoft GitHub 릴리스 'models'. 사진은 PC 밖으로 보내지 않음)
  - onnxruntime(CPU)로 실행, 1024×1024로 줄여 마스크를 구한 뒤 원본 크기로 되돌린다
  - 결과: 투명 배경 RGBA. 흰 배경·색 배경·피사체만 잘라 여백 두기는 compose()에서
"""
import hashlib
import os
import threading
import urllib.request

from PIL import Image, ImageFilter

MODEL_NAME = "isnet-general-q8.onnx"
MODEL_URLS = ["https://github.com/caretsoft/caretsoft-web/releases/download/models/" + MODEL_NAME,
              # 예비: 원본(8비트로 줄이기 전, 약 180MB) — 우리 릴리스를 못 받을 때만
              "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"]
MODEL_SHA256 = ""          # 빌드 때 채움 (비어 있으면 크기만 확인)
MODEL_MIN_BYTES = 30_000_000
SIZE = 1024
_sess = None
_lock = threading.Lock()


def model_dir():
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".cache")
    d = os.path.join(base, "caretsoft", "models")
    os.makedirs(d, exist_ok=True)
    return d


def model_path():
    return os.path.join(model_dir(), MODEL_NAME)


def model_ready():
    p = model_path()
    return os.path.isfile(p) and os.path.getsize(p) >= MODEL_MIN_BYTES


def download_model(progress=None, cancel=None):
    """progress(받은 바이트, 전체 바이트). 끝나면 경로"""
    if model_ready():
        return model_path()
    last = None
    for url in MODEL_URLS:
        try:
            return _download(url, progress, cancel)
        except Exception as ex:  # noqa: BLE001
            if "취소" in str(ex):
                raise
            last = ex
    raise RuntimeError("배경 지우기 부품을 받지 못했어요. 인터넷 연결을 확인해 주세요. (" + str(last)[:80] + ")")


def _download(url, progress, cancel):
    tmp = model_path() + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "caretsoft-CaretImage"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            if cancel and cancel():
                raise RuntimeError("받기를 취소했어요")
            chunk = r.read(1 << 18)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            if progress:
                progress(got, total)
    if os.path.getsize(tmp) < MODEL_MIN_BYTES or (MODEL_SHA256 and h.hexdigest() != MODEL_SHA256):
        os.remove(tmp)
        raise RuntimeError("배경 지우기 부품을 제대로 받지 못했어요. 잠시 뒤 다시 해 주세요.")
    os.replace(tmp, model_path())
    return model_path()


def session(path=None):
    global _sess
    with _lock:
        if _sess is None:
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            so.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2)))
            _sess = ort.InferenceSession(path or model_path(), sess_options=so, providers=["CPUExecutionProvider"])
        return _sess


def mask(im, path=None):
    """원본 크기의 L 마스크 (255=남길 부분)"""
    import numpy as np
    s = session(path)
    rgb = im.convert("RGB")
    x = np.asarray(rgb.resize((SIZE, SIZE), Image.BILINEAR), dtype=np.float32) / 255.0
    x = (x - 0.5) / 1.0                     # IS-Net 학습 때 정규화 (mean .5, std 1)
    x = x.transpose(2, 0, 1)[None]
    out = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
    lo, hi = float(out.min()), float(out.max())
    out = (out - lo) / (hi - lo + 1e-6)
    m = Image.fromarray((out * 255).astype("uint8"), "L").resize(rgb.size, Image.BILINEAR)
    return m


def refine(m, strength=1.0):
    """경계를 조금 또렷하게: 아주 옅은 부분은 지우고, 진한 부분은 꽉 채운다"""
    lo, hi = 18, 235
    lut = [0 if v <= lo else 255 if v >= hi else int((v - lo) * 255 / (hi - lo)) for v in range(256)]
    return m.point(lut).filter(ImageFilter.GaussianBlur(0.6 * strength))


def cutout(im, path=None):
    """투명 배경 RGBA"""
    from PIL import ImageOps
    im = ImageOps.exif_transpose(im)
    m = refine(mask(im, path))
    rgba = im.convert("RGBA")
    a = rgba.getchannel("A")
    from PIL import ImageChops
    rgba.putalpha(ImageChops.multiply(a, m))
    return rgba


_cache = {}


def cutout_cached(path, im):
    """같은 사진을 미리보기에서 여러 번 처리할 때 다시 계산하지 않게 (최근 4장)"""
    try:
        key = (os.path.abspath(path), os.path.getmtime(path))
    except OSError:
        key = None
    if key and key in _cache:
        return _cache[key].copy()
    out = cutout(im)
    if key:
        if len(_cache) >= 4:
            _cache.pop(next(iter(_cache)))
        _cache[key] = out
    return out.copy()


def compose(rgba, bg="transparent", color="#ffffff", fit="none", margin=8, shadow=False):
    """bg: transparent | white | color   fit: none(원래 크기) | subject(피사체에 맞춰 자르기) | square(정사각 가운데)"""
    box = rgba.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    out = rgba
    if box and fit in ("subject", "square"):
        sub = rgba.crop(box)
        w, h = sub.size
        pad = int(max(w, h) * margin / 100)
        if fit == "square":
            side = max(w, h) + pad * 2
            canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            canvas.paste(sub, ((side - w) // 2, (side - h) // 2))
        else:
            canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
            canvas.paste(sub, (pad, pad))
        out = canvas
    if shadow:
        a = out.getchannel("A")
        sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
        dark = Image.new("RGBA", out.size, (0, 0, 0, 90))
        off = max(2, out.width // 120)
        sh.paste(dark, (off, off * 2), a)
        sh = sh.filter(ImageFilter.GaussianBlur(max(3, out.width // 80)))
        sh.alpha_composite(out)
        out = sh
    if bg == "transparent":
        return out
    col = color if bg == "color" else "#ffffff"
    base = Image.new("RGBA", out.size, col)
    base.alpha_composite(out)
    return base.convert("RGB")
