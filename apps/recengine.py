# -*- coding: utf-8 -*-
"""
CaretRecord 엔진 (화면과 분리 · 테스트 가능)

  - 화면 녹화: ffmpeg(LGPL 빌드, 프로그램에 함께 들어감)로 영역을 MP4로. Windows는 gdigrab, 개발용 Linux는 x11grab
  - 소리: soundcard(WASAPI)로 PC 소리(루프백)·마이크를 WAV로 따로 녹음 → 끝나면 영상과 합친다
    · 소리가 안 나는 동안엔 Windows가 루프백 데이터를 안 주므로, 시간에 맞춰 무음을 채워 넣어 싱크를 맞춘다
  - 일시정지: 구간(segment)을 끊어 녹화하고 마지막에 이어 붙인다
  - 앞뒤 자르기, GIF 만들기, 미리보기 그림
  - 인코더: h264_mf(Windows 내장 H.264) → libopenh264 → libx264(개발 PC) → mpeg4 순서로 되는 것을 쓴다
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

from i18n import tr as _tr

IS_WIN = sys.platform == "win32"
NOWIN = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW


def app_dir():
    return os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))


def ffmpeg_path():
    for p in (os.path.join(app_dir(), "vendor", "ffmpeg", "ffmpeg.exe"), os.path.join(app_dir(), "ffmpeg", "ffmpeg.exe"),
              os.path.join(getattr(sys, "_MEIPASS", ""), "vendor", "ffmpeg", "ffmpeg.exe")):
        if os.path.isfile(p):
            return p
    return shutil.which("ffmpeg") or "ffmpeg"


def run(args, timeout=600):
    return subprocess.run([ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"] + args, capture_output=True,
                          timeout=timeout, creationflags=NOWIN)


def ffmpeg_ok():
    try:
        r = subprocess.run([ffmpeg_path(), "-hide_banner", "-version"], capture_output=True, timeout=20, creationflags=NOWIN)
        return r.returncode == 0
    except Exception:
        return False


_ENC = None


def encoder():
    """이 PC에서 실제로 되는 H.264(또는 대체) 인코더 이름과 옵션"""
    global _ENC
    if _ENC:
        return _ENC
    cands = [("h264_mf", ["-c:v", "h264_mf", "-pix_fmt", "nv12", "-rate_control", "quality", "-quality", "60"]),
             ("libopenh264", ["-c:v", "libopenh264", "-pix_fmt", "yuv420p", "-b:v", "6M"]),
             ("libx264", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "23"]),
             ("mpeg4", ["-c:v", "mpeg4", "-pix_fmt", "yuv420p", "-q:v", "4"])]
    tmp = os.path.join(tempfile.gettempdir(), "caretrecord_probe.mp4")
    for name, opts in cands:
        try:
            r = run(["-f", "lavfi", "-i", "testsrc=size=320x240:rate=10", "-frames:v", "5"] + opts + [tmp], timeout=40)
            if r.returncode == 0 and os.path.getsize(tmp) > 0:
                _ENC = (name, opts)
                break
        except Exception:
            continue
    try:
        os.remove(tmp)
    except OSError:
        pass
    _ENC = _ENC or ("mpeg4", cands[-1][1])
    return _ENC


def quality_opts(opts, quality):
    """quality: 'high' | 'normal' | 'small'"""
    o = list(opts)
    name = o[1]
    if name == "h264_mf":
        o[o.index("-quality") + 1] = {"high": "80", "normal": "60", "small": "40"}[quality]
    elif name == "libopenh264":
        o[o.index("-b:v") + 1] = {"high": "10M", "normal": "6M", "small": "2500k"}[quality]
    elif name == "libx264":
        o[o.index("-crf") + 1] = {"high": "19", "normal": "23", "small": "28"}[quality]
    elif name == "mpeg4":
        o[o.index("-q:v") + 1] = {"high": "2", "normal": "4", "small": "7"}[quality]
    return o


def even_box(box):
    l, t, r, b = [int(v) for v in box]
    w, h = max(16, r - l), max(16, b - t)
    return l, t, l + w - (w % 2), t + h - (h % 2)


def grab_args(box, fps, cursor=True):
    l, t, r, b = even_box(box)
    w, h = r - l, b - t
    if IS_WIN:
        return ["-f", "gdigrab", "-framerate", str(fps), "-draw_mouse", "1" if cursor else "0",
                "-offset_x", str(l), "-offset_y", str(t), "-video_size", f"{w}x{h}", "-i", "desktop"]
    disp = os.environ.get("DISPLAY", ":0")
    return ["-f", "x11grab", "-framerate", str(fps), "-draw_mouse", "1" if cursor else "0",
            "-video_size", f"{w}x{h}", "-i", f"{disp}+{l},{t}"]


# ---------------------------------------------------------------------------
# 소리 (soundcard · WASAPI)
# ---------------------------------------------------------------------------
def audio_devices():
    """(PC 소리 가능 여부, [마이크 이름])"""
    try:
        import soundcard as sc
        mics = [m.name for m in sc.all_microphones(include_loopback=False)]
        spk = sc.default_speaker()
        return bool(spk), mics
    except Exception:
        return False, []


class AudioTrack:
    """한 소리원(PC 소리 또는 마이크)을 WAV로. 시간이 비면 무음으로 채워 영상과 길이를 맞춘다."""
    RATE, CH, BLOCK = 48000, 2, 2400  # 50ms

    def __init__(self, path, kind, mic_name=None):
        self.path, self.kind, self.mic_name = path, kind, mic_name
        self.stop_ev = threading.Event()
        self.lock = threading.Lock()
        self.written = 0
        self.t0 = None
        self.error = None
        self.peak = 0.0
        self.wf = None

    def start(self):
        self.wf = wave.open(self.path, "wb")
        self.wf.setnchannels(self.CH)
        self.wf.setsampwidth(2)
        self.wf.setframerate(self.RATE)
        self.t0 = time.perf_counter()
        threading.Thread(target=self._rec, daemon=True).start()
        threading.Thread(target=self._pad, daemon=True).start()

    def _device(self):
        import soundcard as sc
        if self.kind == "system":
            spk = sc.default_speaker()
            return sc.get_microphone(id=str(spk.name), include_loopback=True)
        if self.mic_name:
            for m in sc.all_microphones(include_loopback=False):
                if m.name == self.mic_name:
                    return m
        return sc.default_microphone()

    def _write(self, data):
        import numpy as np
        a = np.clip(data, -1, 1)
        if a.ndim == 1:
            a = a[:, None]
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        a = a[:, :2]
        self.peak = float(np.abs(a).max()) if len(a) else 0.0
        self.wf.writeframes((a * 32767).astype("<i2").tobytes())
        self.written += len(a)

    def _zeros(self, n):
        if n > 0:
            self.wf.writeframes(b"\x00\x00" * self.CH * int(n))
            self.written += int(n)

    def _target(self, lag=0.15):
        return int((time.perf_counter() - self.t0 - lag) * self.RATE)

    def _rec(self):
        try:
            if IS_WIN:
                import ctypes
                ctypes.windll.ole32.CoInitializeEx(None, 0)  # 이 스레드에서 COM(WASAPI) 사용
            dev = self._device()
            with dev.recorder(samplerate=self.RATE, channels=self.CH, blocksize=self.BLOCK) as r:
                while not self.stop_ev.is_set():
                    data = r.record(numframes=self.BLOCK)
                    with self.lock:
                        if self.stop_ev.is_set():
                            break
                        gap = self._target(0.05) - self.written - len(data)
                        if gap > self.RATE * 0.1:      # 조용했던 동안 비어 있던 시간을 무음으로
                            self._zeros(gap)
                        self._write(data)
        except Exception as ex:  # noqa: BLE001
            self.error = str(ex)

    def _pad(self):
        while not self.stop_ev.wait(0.25):
            with self.lock:
                if self.stop_ev.is_set():
                    break
                gap = self._target(0.3) - self.written
                if gap > 0:
                    self._zeros(gap)

    def stop(self):
        self.stop_ev.set()
        time.sleep(0.12)
        with self.lock:
            gap = self._target(0) - self.written
            if gap > 0:
                self._zeros(gap)
            try:
                self.wf.close()
            except Exception:
                pass
        return self.path


# ---------------------------------------------------------------------------
# 녹화
# ---------------------------------------------------------------------------
class Recorder:
    """box=(l,t,r,b) 화면 좌표. start() → pause()/resume() → stop() → 최종 mp4 경로"""

    def __init__(self, box, out_path, fps=30, quality="normal", cursor=True, system_audio=True, mic=False,
                 mic_name=None, on_error=None):
        self.box, self.out_path, self.fps, self.quality = even_box(box), out_path, fps, quality
        self.cursor, self.system_audio, self.mic, self.mic_name = cursor, system_audio, mic, mic_name
        self.on_error = on_error
        self.work = tempfile.mkdtemp(prefix="caretrecord_")
        self.segments = []  # [(video, [wav...])]
        self.proc = None
        self.tracks = []
        self.paused = False
        self.elapsed = 0.0
        self._seg_t0 = None
        self.errors = []

    @property
    def seconds(self):
        return self.elapsed + ((time.perf_counter() - self._seg_t0) if self._seg_t0 and not self.paused else 0)

    def start(self):
        self._start_segment()

    def _start_segment(self):
        n = len(self.segments)
        vid = os.path.join(self.work, f"seg{n:03d}.mkv")
        name, opts = encoder()
        args = [ffmpeg_path(), "-hide_banner", "-y", "-thread_queue_size", "512"] + grab_args(self.box, self.fps, self.cursor) + \
            quality_opts(opts, self.quality) + ["-g", str(self.fps * 2), vid]
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     creationflags=NOWIN)
        ready = threading.Event()
        log = []

        def read_err():
            for raw in iter(self.proc.stderr.readline, b""):
                line = raw.decode("utf-8", "replace")
                log.append(line)
                if "Press [q]" in line or "frame=" in line:
                    ready.set()
            ready.set()
        threading.Thread(target=read_err, daemon=True).start()
        ready.wait(8)
        if self.proc.poll() is not None:
            msg = "".join(log[-8:])
            self.errors.append(msg)
            raise RuntimeError("녹화를 시작하지 못했어요.\n" + msg[-400:])
        wavs = []
        self.tracks = []
        if self.system_audio:
            t = AudioTrack(os.path.join(self.work, f"seg{n:03d}_sys.wav"), "system")
            t.start()
            self.tracks.append(t)
        if self.mic:
            t = AudioTrack(os.path.join(self.work, f"seg{n:03d}_mic.wav"), "mic", self.mic_name)
            t.start()
            self.tracks.append(t)
        wavs = [t.path for t in self.tracks]
        self.segments.append((vid, wavs))
        self._seg_t0 = time.perf_counter()
        self._log = log

    def _stop_segment(self):
        for t in self.tracks:
            t.stop()
            if t.error:
                self.errors.append(f"{t.kind}: {t.error}")
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"q")
                self.proc.stdin.flush()
            except Exception:
                pass
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self._seg_t0:
            self.elapsed += time.perf_counter() - self._seg_t0
        self._seg_t0 = None

    def pause(self):
        if not self.paused:
            self._stop_segment()
            self.paused = True

    def resume(self):
        if self.paused:
            self.paused = False
            self._start_segment()

    def levels(self):
        return {t.kind: t.peak for t in self.tracks}

    def stop(self, progress=None):
        if not self.paused:
            self._stop_segment()
        parts = []
        for i, (vid, wavs) in enumerate(self.segments):
            if not os.path.exists(vid) or os.path.getsize(vid) < 1000:
                continue
            out = os.path.join(self.work, f"part{i:03d}.mp4")
            wavs = [w for w in wavs if os.path.exists(w) and os.path.getsize(w) > 100]
            args = ["-i", vid]
            # 영상은 ffmpeg가 준비되는 동안(약 0.3~0.6초) 먼저 찍히기 시작한다 → 소리를 그만큼 늦춰 싱크를 맞춘다
            off = 0.0
            if wavs:
                try:
                    with wave.open(wavs[0]) as wf:
                        adur = wf.getnframes() / float(wf.getframerate())
                    off = max(0.0, min(2.0, probe(vid)[0] - adur))
                except Exception:
                    off = 0.0
            for w in wavs:
                args += (["-itsoffset", f"{off:.3f}"] if off > 0.04 else []) + ["-i", w]
            if len(wavs) == 2:
                args += ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
            elif len(wavs) == 1:
                args += ["-map", "0:v", "-map", "1:a"]
            args += ["-c:v", "copy"]
            if wavs:
                args += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
            r = run(args + [out])
            if r.returncode != 0:  # 소리 합치기가 안 되면 영상만이라도
                r = run(["-i", vid, "-c:v", "copy", out])
            if r.returncode == 0:
                parts.append(out)
            if progress:
                progress(i + 1, len(self.segments))
        if not parts:
            raise RuntimeError("녹화된 영상이 없어요." + ("\n" + self.errors[-1][-300:] if self.errors else ""))
        os.makedirs(os.path.dirname(self.out_path), exist_ok=True)
        if len(parts) == 1:
            r = run(["-i", parts[0], "-c", "copy", "-movflags", "+faststart", self.out_path])
        else:
            lst = os.path.join(self.work, "list.txt")
            with open(lst, "w", encoding="utf-8") as f:
                for p in parts:
                    f.write("file '" + p.replace("\\", "/").replace("'", "'\\''") + "'\n")
            r = run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", self.out_path])
        if r.returncode != 0:
            shutil.copyfile(parts[0], self.out_path)
        shutil.rmtree(self.work, ignore_errors=True)
        return self.out_path

    def cancel(self):
        if not self.paused:
            self._stop_segment()
        shutil.rmtree(self.work, ignore_errors=True)


# ---------------------------------------------------------------------------
# 녹화 뒤 작업
# ---------------------------------------------------------------------------
def probe(path):
    """(길이 초, 가로, 세로, 소리 있음)"""
    try:
        r = subprocess.run([ffmpeg_path(), "-hide_banner", "-i", path], capture_output=True, timeout=30, creationflags=NOWIN)
        s = r.stderr.decode("utf-8", "replace")
    except Exception:
        return 0, 0, 0, False
    import re
    dur = 0.0
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    w = h = 0
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", s)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
    return dur, w, h, "Audio:" in s


def frame_at(path, t, width=480):
    """t초 장면을 PIL 이미지로"""
    from PIL import Image
    tmp = os.path.join(tempfile.gettempdir(), f"caretrecord_frame_{os.getpid()}.jpg")
    r = run(["-ss", f"{max(0, t):.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "4", tmp], timeout=30)
    if r.returncode != 0 or not os.path.exists(tmp):
        return None
    im = Image.open(tmp)
    im.load()
    try:
        os.remove(tmp)
    except OSError:
        pass
    return im


def trim(path, start, end, out):
    name, opts = encoder()
    args = ["-ss", f"{start:.2f}", "-i", path, "-t", f"{max(0.1, end - start):.2f}"]  # 입력 앞 탐색 + 다시 인코딩 = 빠르고 정확
    r = run(args + quality_opts(opts, "high") + ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out], timeout=3600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return out


def to_gif(path, out, fps=12, width=720, start=0, end=None):
    pal = os.path.join(tempfile.gettempdir(), f"caretrecord_pal_{os.getpid()}.png")
    rng = ["-ss", f"{start:.2f}"] + (["-to", f"{end:.2f}"] if end else [])
    flt = f"fps={fps},scale='min({width},iw)':-2:flags=lanczos"
    r = run(rng + ["-i", path, "-vf", flt + ",palettegen=stats_mode=diff", pal], timeout=1200)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    r = run(rng + ["-i", path, "-i", pal, "-lavfi", flt + "[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", out], timeout=1800)
    try:
        os.remove(pal)
    except OSError:
        pass
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return out


def compress(path, out, quality="small", max_w=1280):
    name, opts = encoder()
    r = run(["-i", path, "-vf", f"scale='min({max_w},iw)':-2"] + quality_opts(opts, quality) +
            ["-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out], timeout=3600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return out


def new_name(folder, ext=".mp4"):
    base = _tr("녹화_") + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    p = os.path.join(folder, base + ext)
    i = 2
    while os.path.exists(p):
        p = os.path.join(folder, f"{base}_{i}{ext}")
        i += 1
    return p


def list_recordings(folder, limit=30):
    try:
        items = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith((".mp4", ".gif"))]
    except OSError:
        return []
    items.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return items[:limit]


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f}{u}" if u in ("B", "KB") else f"{n:.1f}{u}"
        n /= 1024


def mmss(s):
    s = int(max(0, s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


# ---------------------------------------------------------------------------
# 창 목록 (창 녹화용)
# ---------------------------------------------------------------------------
def list_windows():
    """[(제목, (l,t,r,b))] 보이는 창, 그림자 뺀 실제 테두리"""
    if not IS_WIN:
        return []
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    dwm = ctypes.windll.dwmapi
    out = []
    me = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        try:
            if not u32.IsWindowVisible(h) or u32.IsIconic(h):
                return True
            n = u32.GetWindowTextLengthW(h)
            if n == 0:
                return True
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == me:
                return True
            cloaked = ctypes.c_int(0)
            dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)  # DWMWA_CLOAKED
            if cloaked.value:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(h, buf, n + 1)
            rc = wintypes.RECT()
            if dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(rc), ctypes.sizeof(rc)) != 0:  # EXTENDED_FRAME_BOUNDS
                u32.GetWindowRect(h, ctypes.byref(rc))
            if rc.right - rc.left < 120 or rc.bottom - rc.top < 80:
                return True
            if buf.value in ("Program Manager", "Windows 입력 환경", "Windows Input Experience"):
                return True
            out.append((buf.value, (rc.left, rc.top, rc.right, rc.bottom), int(h)))
        except Exception:
            pass
        return True
    u32.EnumWindows(cb, 0)
    return out


def bring_front(hwnd):
    if IS_WIN:
        import ctypes
        try:
            ctypes.windll.user32.ShowWindow(hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
