# -*- coding: utf-8 -*-
"""
caretsoft 프로그램 언어 (한국어 · English · 日本語)

  - 언어 고르기: 환경 변수 CARET_LANG > 설정 파일(lang.txt) > Windows 표시 언어
    (한국어 → ko, 일본어 → ja, 그 밖 → en)
  - 번역: 소스의 한국어 문구를 그대로 열쇠로 쓴다 (i18n_strings.py).
    f-문자열은 {0} {1} 자리 틀로 맞춰 바꾼다.
  - 화면에 글자가 그려지는 길목(tkinter 옵션 text·label·title·message 등과 창 제목)에서
    사전에 있는 문구만 바꾼다. 파일 이름처럼 사전에 없는 글자는 그대로 둔다.
"""
import ctypes
import os
import re
import sys

IS_WIN = sys.platform == "win32"
LANGS = ("ko", "en", "ja")
HAN = re.compile("[가-힣]")
_LANG_FILE = os.path.join(os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config"),
                          "caretsoft", "lang.txt")


def _system_lang():
    if IS_WIN:
        try:
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            return {0x12: "ko", 0x11: "ja"}.get(lid, "en")
        except Exception:
            pass
    loc = (os.environ.get("LANG") or "").lower()
    return "ko" if loc.startswith("ko") else "ja" if loc.startswith("ja") else "en"


def saved_lang():
    try:
        with open(_LANG_FILE, encoding="utf-8") as f:
            v = f.read().strip()
            return v if v in LANGS else ""
    except Exception:
        return ""


def save_lang(lang):
    """설정 화면에서 언어를 바꿀 때. 'auto'면 지운다. 다음 실행부터 적용."""
    try:
        os.makedirs(os.path.dirname(_LANG_FILE), exist_ok=True)
        if lang in LANGS:
            with open(_LANG_FILE, "w", encoding="utf-8") as f:
                f.write(lang)
        elif os.path.exists(_LANG_FILE):
            os.remove(_LANG_FILE)
    except Exception:
        pass


# 아직 번역하지 않은 프로그램은 한국어로 둔다 (화면이 섞이지 않게)
KO_ONLY = ("caretcare", "caretsheet")


def _pick():
    me = os.path.basename(sys.argv[0] if sys.argv and sys.argv[0] else sys.executable or "").lower()
    if any(me.startswith(x) for x in KO_ONLY):
        return "ko"
    env = (os.environ.get("CARET_LANG") or "").strip().lower()
    return env if env in LANGS else (saved_lang() or _system_lang())


LANG = _pick()
_EXACT = {}
_PATTERNS = []   # (정규식, 번역 틀, 리터럴 길이)


def _load():
    if LANG == "ko":
        return
    try:
        from i18n_strings import S
    except Exception:
        return
    idx = LANGS.index(LANG) - 1
    for ko, tr in S.items():
        t = tr[idx] if isinstance(tr, (list, tuple)) and len(tr) > idx else None
        if t is None:
            continue
        if ko.startswith("F:"):
            src = ko[2:]
            parts = re.split(r"(\{\d+\})", src)
            rx = "".join("(.*?)" if re.fullmatch(r"\{\d+\}", p) else re.escape(p.replace("{{", "{").replace("}}", "}"))
                         for p in parts)
            order = [int(p[1:-1]) for p in parts if re.fullmatch(r"\{\d+\}", p)]
            lit = sum(len(p) for p in parts if not re.fullmatch(r"\{\d+\}", p))
            if lit:
                _PATTERNS.append((re.compile("^" + rx + "$", re.S), t, order, lit))
                if src.strip() != src:  # 앞뒤 공백 없이도 맞게
                    a, b = len(src) - len(src.lstrip()), len(src.rstrip())
                    rx2 = "".join("(.*?)" if re.fullmatch(r"\{\d+\}", q) else re.escape(q.replace("{{", "{").replace("}}", "}"))
                                  for q in re.split(r"(\{\d+\})", src.strip()))
                    _PATTERNS.append((re.compile("^" + rx2 + "$", re.S), t.strip(), order, lit))
        else:
            _EXACT[ko] = t
            if ko.strip() != ko and ko.strip() not in S:
                _EXACT.setdefault(ko.strip(), t.strip())
    _PATTERNS.sort(key=lambda x: -x[3])


_load()
FONT_UI = {"en": "Segoe UI", "ja": "Yu Gothic UI"}.get(LANG)


def tr(s, _depth=0, sub=True):
    """한국어 문구를 고른 언어로. 사전에 없으면 그대로.
    sub=False: 틀의 빈자리(파일 이름 등)는 번역하지 않는다."""
    if LANG == "ko" or not isinstance(s, str) or not HAN.search(s) or _depth > 3:
        return s
    if s in _EXACT:
        return _EXACT[s]
    core = s.strip()
    if core != s and core:  # 앞뒤 공백만 다른 경우: 공백은 그대로 두고 알맹이만
        t = tr(core, _depth + 1, sub)
        if t != core:
            i = s.index(core)
            return s[:i] + t + s[i + len(core):]
    for rx, t, order, _ in _PATTERNS:
        m = rx.match(s)
        if m:
            vals = {i: (tr(g, _depth + 1) if sub else g) for i, g in zip(order, m.groups())}
            try:
                return t.format(*[vals.get(i, "") for i in range(max(order) + 1)]) if order else t
            except Exception:
                return t
    if "\n" in s:  # 여러 줄은 줄마다
        lines = s.split("\n")
        out = [tr(x, _depth + 1, sub) for x in lines]
        if out != lines:
            return "\n".join(out)
    # 조각으로 이어 붙인 문장: '·'·두 칸 공백·괄호 앞에서 나눠 조각마다
    parts = _SPLIT.split(s)
    if len(parts) > 1:
        out = [p if (i % 2 or not p or (" " not in p.strip() and p.strip() in _EXACT)) else tr(p, _depth + 1, sub)
               for i, p in enumerate(parts)]
        if out != parts:
            return "".join(out)
    return s


_SPLIT = re.compile(r"(\s*·\s*|\s{2,}(?=\())")


T = tr
_SHORT = {}


def trs(s):
    """좁은 자리용 짧은 번역(i18n_strings.SHORT에 있으면), 없으면 tr."""
    if LANG == "ko":
        return s
    if not _SHORT:
        try:
            from i18n_strings import SHORT
            i = LANGS.index(LANG) - 1
            _SHORT.update({k: v[i] for k, v in SHORT.items()})
        except Exception:
            _SHORT[None] = None
    return _SHORT.get(s) or tr(s)

# 이름 바꾸기 자리 표시 ({이름} 등): 화면에는 그 언어로, 처리할 때는 한국어 원래 표시로 되돌린다
TOKENS = {"{이름}": ("{name}", "{名前}"), "{번호}": ("{num}", "{番号}"), "{날짜}": ("{date}", "{日付}"),
          "{가로}": ("{width}", "{幅}"), "{세로}": ("{height}", "{高さ}")}


def tok(s):
    """한국어 자리 표시를 지금 언어로 (화면용)."""
    if LANG == "ko" or not isinstance(s, str):
        return s
    i = LANGS.index(LANG) - 1
    for k, v in TOKENS.items():
        s = s.replace(k, v[i])
    return s


def untok(s):
    """어느 언어로 적힌 자리 표시든 한국어 원래 표시로 (처리용)."""
    if not isinstance(s, str):
        return s
    for k, v in TOKENS.items():
        for x in v:
            s = s.replace(x, k)
    return s


def trf(s):
    """파일 이름용: 틀만 바꾸고 빈자리(사용자 파일 이름)는 그대로."""
    return tr(s, sub=False)
_KEYS = ("text", "label", "title", "message", "detail", "initialfile")
_KO_FONTS = ("Malgun Gothic", "맑은 고딕", "NanumGothic")


def _fix_font(v):
    if not FONT_UI:
        return v
    if isinstance(v, (tuple, list)) and v and v[0] in _KO_FONTS:
        return (FONT_UI,) + tuple(v[1:])
    if isinstance(v, str) and v in _KO_FONTS:
        return FONT_UI
    return v


def install():
    """tkinter 길목에 번역을 건다. 한국어면 아무것도 안 한다."""
    if LANG == "ko":
        return
    try:
        import tkinter
    except Exception:  # 화면 없는 환경(빌드 점검 등)
        return
    if getattr(tkinter.Misc, "_caret_i18n", False):
        return
    orig_options = tkinter.Misc._options

    def _options(self, cnf, kw=None):
        def fix(d):
            if not d or not isinstance(d, dict):
                return d
            d = dict(d)
            for k in _KEYS:
                if k in d:
                    d[k] = tr(d[k])
            if "font" in d:
                d["font"] = _fix_font(d["font"])
            return d
        return orig_options(self, fix(cnf), fix(kw))
    tkinter.Misc._options = _options

    orig_title = tkinter.Wm.wm_title

    def wm_title(self, string=None):
        return orig_title(self, tr(string) if string is not None else None)
    tkinter.Wm.wm_title = tkinter.Wm.title = wm_title

    # 폰트 객체 (tkinter.font.Font(family="Malgun Gothic"))
    try:
        import tkinter.font as tkfont
        orig_font_init = tkfont.Font.__init__

        def font_init(self, *a, **k):
            if "family" in k:
                k["family"] = _fix_font(k["family"])
            if "font" in k:
                k["font"] = _fix_font(k["font"])
            return orig_font_init(self, *a, **k)
        tkfont.Font.__init__ = font_init
    except Exception:
        pass
    # ttk: 표 머리글·탭 이름 (Treeview.heading, Notebook.tab 등은 ttk._format_optdict를 거친다)
    try:
        from tkinter import ttk
        orig_fmt = ttk._format_optdict

        def _format_optdict(optdict, script=False, ignore=None):
            if isinstance(optdict, dict) and ("text" in optdict or "font" in optdict):
                optdict = dict(optdict)
                if "text" in optdict:
                    optdict["text"] = tr(optdict["text"])
                if "font" in optdict:  # ttk 스타일 글꼴(표·머리글)도 그 언어 글꼴로 (한국어 글꼴은 \ 를 ₩ 로 그린다)
                    optdict["font"] = _fix_font(optdict["font"])
            return orig_fmt(optdict, script, ignore)
        ttk._format_optdict = _format_optdict
    except Exception:
        pass
    tkinter.Misc._caret_i18n = True


install()


def lang_row(parent, bg="#131418", fg="#eceef2", sub="#9aa0ac", font=None):
    """설정 창의 '언어 · Language' 한 줄. 고르면 저장하고 다음 실행부터 적용."""
    import tkinter as tk
    font = font or ((FONT_UI or "Malgun Gothic"), 10)
    names = [("auto", {"ko": "자동 (Windows 언어)", "en": "Auto (Windows language)", "ja": "自動（Windows の言語）"}[LANG]),
             ("ko", "한국어"), ("en", "English"), ("ja", "日本語")]
    cur = saved_lang() or "auto"
    row = tk.Frame(parent, bg=bg)
    tk.Label(row, text="언어 · Language" if LANG == "ko" else ("Language" if LANG == "en" else "言語 · Language"),
             bg=bg, fg=fg, font=font).pack(side="left")
    var = tk.StringVar(value=dict(names)[cur])
    note = tk.Label(row, text="", bg=bg, fg=sub, font=(font[0], max(8, font[1] - 1)))

    def pick(label):
        code = next(k for k, v in names if v == label)
        save_lang(code)
        note.config(text={"ko": "다시 실행하면 바뀌어요", "en": "Applies after restart",
                          "ja": "再起動後に反映されます"}[LANG])
    om = tk.OptionMenu(row, var, *[v for _, v in names], command=pick)
    om.config(bg=bg, fg=fg, activebackground=bg, activeforeground=fg, highlightthickness=0, bd=0, font=font)
    om["menu"].config(font=font)
    om.pack(side="left", padx=8)
    note.pack(side="left")
    return row
