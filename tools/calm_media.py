# -*- coding: utf-8 -*-
"""칼렛멍 실제 영상 만들기 (GitHub Actions에서 실행)
 - calm/media/sources.json 의 preview 후보: 받아서 프레임 6장 미리보기(calm/media/preview/<장면>_<id>.jpg)
 - use 항목: 받아서 자르고(start, dur) 끝과 처음을 겹쳐 이어지는 반복 영상으로
     <장면>.mp4 (가로 1920), <장면>-v.mp4 (세로 720x1280), <장면>.jpg (첫 화면 사진)  → manifest.json 갱신
"""
import json, os, re, subprocess, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "calm", "media")
RAW = os.path.join(ROOT, "_raw")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def sh(*a):
    r = subprocess.run(list(a), capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1500:])
        raise RuntimeError("명령 실패: " + " ".join(a[:3]))
    return r.stdout


def fetch(src):
    kind, vid = src.split(":")
    os.makedirs(RAW, exist_ok=True)
    out = os.path.join(RAW, f"{kind}_{vid}.mp4")
    if os.path.exists(out) and os.path.getsize(out) > 100000:
        return out
    urls = []
    if kind == "pexels":
        # API 키가 있으면 가장 알맞은 파일(1920 이상 HD)을 고르고, 없으면 내려받기 주소
        key = os.environ.get("PEXELS_API_KEY")
        if key:
            try:
                req = urllib.request.Request(f"https://api.pexels.com/videos/videos/{vid}", headers={"Authorization": key, "User-Agent": UA})
                d = json.load(urllib.request.urlopen(req, timeout=30))
                files = sorted([f for f in d["video_files"] if f.get("width") and f["file_type"] == "video/mp4"], key=lambda f: abs(f["width"] - 1920))
                urls += [f["link"] for f in files[:3]]
            except Exception as ex:
                print("API 실패", vid, ex)
        urls.append(f"https://www.pexels.com/download/video/{vid}/")
    elif kind == "mixkit":
        urls += [f"https://assets.mixkit.co/videos/{vid}/{vid}-1080.mp4", f"https://assets.mixkit.co/videos/{vid}/{vid}-720.mp4"]
    last = None
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": "https://www.pexels.com/"})
            with urllib.request.urlopen(req, timeout=120) as r, open(out, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            if os.path.getsize(out) > 100000:
                print("받음", src, u[:80], os.path.getsize(out) // 1024, "KB")
                return out
        except Exception as ex:
            last = ex
            print("실패", u[:80], ex)
    raise RuntimeError(f"{src} 받기 실패: {last}")


def probe(p):
    j = json.loads(sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:format=duration", "-of", "json", p))
    s = j["streams"][0]
    n, d = s["r_frame_rate"].split("/")
    return float(j["format"]["duration"]), s["width"], s["height"], float(n) / float(d)


def preview(scene, src):
    p = fetch(src)
    dur, w, h, fps = probe(p)
    out = os.path.join(MEDIA, "preview", f"{scene}_{src.replace(':', '_')}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    step = max(0.5, dur / 6)
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", p, "-vf",
       f"fps=1/{step:.2f},scale=480:-2,drawtext=text='%{{pts\\:hms}}':x=8:y=8:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.5,tile=3x2",
       "-frames:v", "1", "-q:v", "4", out)
    # 움직임 보기: 0.5초 간격 두 장면의 차이(밝을수록 움직임) — 떨어지는 낙엽·빗방울이 점·줄로 보임
    mo = out.replace(".jpg", "_motion.jpg")
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", p, "-t", "3.2", "-vf",
       "fps=2,scale=480:-2,tblend=all_mode=difference,eq=contrast=3:brightness=0.05,tile=3x2", "-frames:v", "1", "-q:v", "4", mo)
    return {"src": src, "dur": round(dur, 1), "size": f"{w}x{h}", "fps": round(fps, 2), "preview": os.path.relpath(out, MEDIA)}


def make_loop(scene, tag, src, start, dur, xfade, pre):
    p = fetch(src)
    total, w, h, fps = probe(p)
    s, X = float(start), float(xfade)
    D = min(float(dur or 20), total - s - X - 0.1)
    if D < 6:
        raise RuntimeError(f"{scene}: 원본이 너무 짧아요 ({total:.1f}s)")
    pre = (pre + ",") if pre else ""
    # 처음 X초를 끝에 겹쳐서(알파 페이드) 반복할 때 끊김이 없게
    fc = (f"[0:v]trim={s + X:.3f}:{s + X + D:.3f},setpts=PTS-STARTPTS,{pre}format=yuv420p[m];"
          f"[0:v]trim={s:.3f}:{s + X:.3f},setpts=PTS-STARTPTS,{pre}format=yuva420p,fade=t=in:st=0:d={X:.3f}:alpha=1,setpts=PTS+{D - X:.3f}/TB[h];"
          f"[m][h]overlay=eof_action=pass,format=yuv420p[o]")
    loop = os.path.join(RAW, f"{scene}_{tag}_loop.mov")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", p, "-filter_complex", fc, "-map", "[o]", "-an", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", loop)
    return loop, D, (min(30, round(fps)) if fps > 0 else 30)


def build(scene, cfg):
    pre = ",".join(x for x in (cfg.get("crop", ""), cfg.get("grade", "")) if x)
    X = cfg.get("xfade", 1.5)
    loop, D, fr = make_loop(scene, "h", cfg["src"], cfg.get("start", 0), cfg.get("dur"), X, pre)
    crf = int(cfg.get("crf", 27))
    land = os.path.join(MEDIA, f"{scene}.mp4")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", loop, "-vf", f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps={fr}",
       "-an", "-c:v", "libx264", "-crf", str(crf), "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", land)
    vert = os.path.join(MEDIA, f"{scene}-v.mp4")
    if cfg.get("src_v"):  # 세로 원본이 따로 있으면 그걸로
        vpre = ",".join(x for x in (cfg.get("crop_v", ""), cfg.get("grade", "")) if x)
        vloop, vD, vfr = make_loop(scene, "v", cfg["src_v"], cfg.get("start_v", 0), cfg.get("dur_v"), X, vpre)
        vf = f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps={vfr}"
    else:
        vloop, cx = loop, cfg.get("vcenter", 0.5)
        vf = f"scale=-2:1280,crop=720:1280:(iw-720)*{cx}:0,fps={fr}"
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", vloop, "-vf", vf,
       "-an", "-c:v", "libx264", "-crf", str(crf + 1), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", vert)
    photo = os.path.join(MEDIA, f"{scene}.jpg")
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", land, "-frames:v", "1", "-q:v", "3", photo)
    chk = os.path.join(MEDIA, "preview", f"{scene}_check.jpg")
    os.makedirs(os.path.dirname(chk), exist_ok=True)
    # 확인용: 영상 끝 직전 · 처음(이음새) · 가운데 + 세로판 한 장
    sh("ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.08", "-i", land, "-frames:v", "1", "-vf", "scale=640:-2", os.path.join(RAW, "c1.png"))
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", land, "-frames:v", "1", "-vf", "scale=640:-2", os.path.join(RAW, "c2.png"))
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", f"{D / 2:.2f}", "-i", land, "-frames:v", "1", "-vf", "scale=640:-2", os.path.join(RAW, "c3.png"))
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", vert, "-frames:v", "1", "-vf", "scale=-2:360", os.path.join(RAW, "c4.png"))
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(RAW, "c1.png"), "-i", os.path.join(RAW, "c2.png"), "-i", os.path.join(RAW, "c3.png"),
       "-i", os.path.join(RAW, "c4.png"), "-filter_complex", "[0][1][2][3]hstack=inputs=4", "-q:v", "4", chk)
    info = {k: os.path.getsize(os.path.join(MEDIA, v)) // 1024 for k, v in (("video_kb", f"{scene}.mp4"), ("video_v_kb", f"{scene}-v.mp4"), ("photo_kb", f"{scene}.jpg"))}
    print(scene, info, "loop", round(D, 1), "s")
    return {"video": f"{scene}.mp4", "video_v": f"{scene}-v.mp4", "photo": f"{scene}.jpg", "credit": cfg.get("credit", "Pexels"), "source": cfg.get("page", "")}


def main():
    cfg = json.load(open(os.path.join(MEDIA, "sources.json"), encoding="utf-8"))
    report = {}
    for scene, cands in (cfg.get("preview") or {}).items():
        for c in cands:
            try:
                report.setdefault(scene, []).append(preview(scene, c))
            except Exception as ex:
                report.setdefault(scene, []).append({"src": c, "error": str(ex)[:200]})
    if report:
        json.dump(report, open(os.path.join(MEDIA, "preview", "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    mpath = os.path.join(MEDIA, "manifest.json")
    man = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {}
    for scene, c in (cfg.get("use") or {}).items():
        if c.get("skip"):
            continue
        man[scene] = build(scene, c)
    if cfg.get("use"):
        json.dump(man, open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
