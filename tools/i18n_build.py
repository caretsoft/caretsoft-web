#!/usr/bin/env python3
"""영어(/en/)·일본어(/ja/) 사이트 페이지 만들기: python3 tools/i18n_build.py
- 문구는 tools/i18n_content.py. 홈 1장 + 프로그램 사용법 7장씩.
- 한국어 원문 쪽(index.html·capture.html…)에는 hreflang 링크를 넣는다(lang.js가 언어 선택 버튼을 만든다)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from i18n_content import APPS, NAME, IMGS, C
import i18n_legal as LG
LEGAL = ("terms", "privacy", "licenses")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://caretsoft.co.kr"
LANGS = ["en", "ja"]

def guide_css():
    s = open(os.path.join(ROOT, "sheet.html"), encoding="utf-8").read()
    return s[s.index("<style>") + 7:s.index("</style>")]

EXTRA = """
.legal h1{font-size:30px;margin:8px 0 6px}.legal h2{font-size:20px;margin:28px 0 8px}.legal p,.legal li{line-height:1.75;color:#2b3038}.legal .note{background:#f4f6f8;border-radius:10px;padding:10px 14px;font-size:14px}.legal .eff{color:#6b7280;font-size:14px}.legal .glance{background:#effaf5;border-radius:12px;padding:14px 18px;margin:16px 0}.legal .tw{overflow-x:auto}.legal table{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0}.legal th,.legal td{border:1px solid #e3e6ea;padding:8px 10px;text-align:left;vertical-align:top}.legal th{background:#f7f8fa}
.solo{max-width:860px;margin:0 auto;padding:0 22px 40px}
.uinote{background:#fff8e6;border:1px solid #ffe3a3;border-radius:12px;padding:12px 16px;font-size:14px;line-height:1.6;margin:14px 0}
.feat{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;padding:0;list-style:none;margin:16px 0}
.feat li{background:#fff;border:1px solid var(--line,#e3e5e0);border-radius:12px;padding:12px 14px;font-weight:600;font-size:15px}
.feat li:before{content:"✓ ";color:var(--mint,#12b886)}
.langsw{display:inline-flex;gap:4px;align-items:center;font-size:14px}
header nav .langsw a,.langsw a{display:inline-block!important;padding:6px 9px;border-radius:8px;color:var(--sub,#4a5059);text-decoration:none}
.langsw a.on{background:#121417;color:#fff}
.hd{display:flex;align-items:center;justify-content:space-between;max-width:1100px;margin:0 auto;padding:14px 22px;gap:12px;flex-wrap:wrap}
.hd nav{display:flex;gap:14px;align-items:center;flex-wrap:wrap}@media(max-width:720px){.hd{flex-wrap:nowrap;padding:12px 16px;gap:8px}.hd>a img{height:30px;width:auto}.hd nav{flex-wrap:nowrap;gap:2px}.hd .langsw a{padding:5px 7px!important;font-size:13px;white-space:nowrap}}.hd nav a{color:var(--sub,#4a5059);text-decoration:none;font-size:15px}
.grid7{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px;margin:20px 0}
.card7{background:#fff;border:1px solid var(--line,#e3e5e0);border-radius:18px;padding:20px;display:flex;flex-direction:column;gap:8px}
.card7 img{width:52px;height:52px}.card7 h3{margin:4px 0 0;font-size:20px}.card7 .k{color:var(--mute,#6b7079);font-size:13px}
.card7 p{margin:4px 0 8px;color:var(--sub,#4a5059);line-height:1.55}.card7 .row{margin-top:auto;display:flex;gap:8px;flex-wrap:wrap}
.b{display:inline-flex;align-items:center;justify-content:center;padding:10px 14px;border-radius:10px;font-weight:700;font-size:14px;text-decoration:none}
.b.p{background:var(--mint,#12b886);color:#fff}.b.g{background:#f1f3f0;color:#121417}
.hero7{padding:40px 0 10px}.hero7 h1{font-size:44px;line-height:1.2;letter-spacing:-1px;margin:0 0 14px}.hero7 p{font-size:18px;color:var(--sub,#4a5059);line-height:1.7;max-width:720px}
@media(max-width:700px){.hero7 h1{font-size:32px}}
footer.f7{border-top:1px solid #e3e5e0;color:#6b7079;font-size:13px;line-height:1.8;padding:26px 20px;text-align:center;margin-top:40px}
footer.f7 a{color:#3f454e}
/* MyMyMe 배너 (영어·일본어 페이지 전용) */
.mymb{display:block;margin-top:26px;border-radius:18px;overflow:hidden;border:1px solid #eadff6;box-shadow:0 12px 30px rgba(108,92,231,.14);line-height:0;text-decoration:none;transition:transform .15s,box-shadow .15s}
.mymb:hover{transform:translateY(-2px);box-shadow:0 16px 34px rgba(108,92,231,.22)}
.mymb:focus-visible{outline:3px solid #6C5CE7;outline-offset:3px}
.mymb img{display:block;width:100%;height:auto;aspect-ratio:1440/288}
.mymb.guide{margin-top:56px}
@media(max-width:640px){.mymb,.mymb.guide{margin-top:22px;border-radius:14px}.mymb img{aspect-ratio:720/340}}
@media(prefers-reduced-motion:reduce){.mymb{transition:none}.mymb:hover{transform:none}}
"""

def mymyme_banner(L, guide=False):
    """영어·일본어 페이지 하단/홈의 MyMyMe 배너. 도착 언어는 ?lang=en·?lang=ja (mymyme.app이 바로 그 언어로 열림)."""
    # 문구에 따옴표가 들어가도 안전하도록 html escape
    from html import escape
    lang = L["lang"]
    url = L["mymyme_url"].replace("&", "&amp;")
    cls = "mymb guide" if guide else "mymb home"
    laz = ' loading="lazy"' if guide else ""  # 홈 배너는 첫 화면이라 바로 불러온다
    return (f'<a class="{cls}" href="{url}" target="_blank" rel="noopener noreferrer" aria-label="{escape(L["mymyme_aria"], quote=True)}">'
            f'<picture><source media="(max-width:640px)" srcset="/banners/mymyme-{lang}-mobile.png">'
            f'<img src="/banners/mymyme-{lang}.png" alt="{escape(L["mymyme_alt"], quote=True)}" width="1440" height="288"{laz}></picture></a>')

def alts(path):
    """path: '' (home) or 'capture'"""
    ko = f"{SITE}/{path}" if path else f"{SITE}/"
    out = [("ko", ko)] + [(l, f"{SITE}/{l}/{path}" if path else f"{SITE}/{l}/") for l in LANGS] + [("x-default", ko)]
    return "\n".join(f'<link rel="alternate" hreflang="{h}" href="{u}">' for h, u in out)

def langsw(cur, path):
    items = [("ko", "한국어", "/" + path), ("en", "EN", f"/en/{path}"), ("ja", "日本語", f"/ja/{path}")]
    return '<span class="langsw">' + "".join(f'<a href="{u}" hreflang="{k}" lang="{k}"{" class=\"on\"" if k == cur else ""}>{n}</a>' for k, n, u in items) + "</span>"

# impact.com 제휴 사이트 확인 태그 (홈에만, PR #58·#60)
IMPACT = "<meta name='impact-site-verification' value='9d8af555-fb54-49f3-8b94-b4e299f1f756'>\n"


def head(L, title, desc, url, og, path, ld):
    return f"""<!doctype html>
<html lang="{L['lang']}">
<head>
{IMPACT if not path else ""}<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="caretsoft">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{SITE}/{og}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{'en_US' if L['lang']=='en' else 'ja_JP'}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/brand/caretsoft_180.png">
<link rel="canonical" href="{url}">
{alts(path)}
<link rel="alternate" type="application/rss+xml" title="caretsoft" href="{SITE}/{L['lang']}/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+{'JP' if L['lang']=='ja' else 'KR'}:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>{guide_css()}{EXTRA}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<header><div class="hd"><a href="/{L['lang']}/"><img src="/brand/caretsoft_wordmark.svg" alt="caretsoft" height="38"></a>
<nav><a href="/{L['lang']}/#tools">{L['programs']}</a><a href="/{L['lang']}/blog/">{L['blog']}</a>{langsw(L['lang'], path)}</nav></div></header>
"""

def foot(L):
    return f"""<footer class="f7">{L['foot']}<br><a href="/{L['lang']}/terms">{L['terms']}</a> · <a href="/{L['lang']}/privacy">{L['privacy']}</a> · <a href="/{L['lang']}/licenses">{L['licenses']}</a></footer>
<script>
/* 휴대폰에서는 설치 파일 대신 'PC로 링크 보내기' */
(function(){{var m=/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.maxTouchPoints>1&&/Mac/.test(navigator.platform));if(!m)return;
document.querySelectorAll('a[href^="/download/"]').forEach(function(a){{a.textContent={json.dumps(L['mobile_btn'])};a.addEventListener('click',function(e){{e.preventDefault();var u=location.origin+location.pathname+'?from=share';
if(navigator.share)navigator.share({{title:document.title,text:{json.dumps(L['mobile'])},url:u}}).catch(function(){{}});else if(navigator.clipboard)navigator.clipboard.writeText(u).then(function(){{alert({json.dumps(L['mobile'])})}});}});}});}})();
</script>
<script src="/hit.js" defer></script>
<script src="/share.js" defer></script>
</body>
</html>
"""

def img_src(lang, im):
    """그 언어로 찍은 캡처가 있으면 /img/<lang>/, 없으면 한국어 원본"""
    return f"/img/{lang}/{im}.webp" if os.path.exists(os.path.join(ROOT, "img", lang, f"{im}.webp")) else f"/img/{im}.webp"

def legal_block(b):
    if isinstance(b, str):
        return f"<p>{b}</p>"
    kind, data = b
    if kind == "ul":
        return "<ul>" + "".join(f"<li>{x}</li>" for x in data) + "</ul>"
    h, rows = data[0], data[1:]
    th = "" if not any(h) else "<thead><tr>" + "".join(f"<th>{x}</th>" for x in h) + "</tr></thead>"
    return '<div class="tw"><table>' + th + "<tbody>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</tbody></table></div>"

def legal(lang, kind):
    L = C[lang]
    D = {"terms": LG.TERMS, "privacy": LG.PRIVACY, "licenses": LG.LICENSES}[kind][lang]
    url = f"{SITE}/{lang}/{kind}"
    links = {"lic": f"/{lang}/licenses", "priv": f"/{lang}/privacy"}
    fill = lambda t: t.replace("{lic}", links["lic"]).replace("{priv}", links["priv"])
    lab = LG.LABEL[lang]
    parts = [f'<p class="note">{LG.NOTE[lang].format(ko="/" + kind)}</p>',
             f'<p class="eff">{lab["asof"] if kind == "licenses" else lab["eff"]} {D["date"]}</p>']
    if D.get("intro"):
        parts.append(f"<p>{fill(D['intro'])}</p>")
    if D.get("glance"):
        parts.append(f'<div class="glance"><b>{lab["glance"]}</b><ul>' + "".join(f"<li>{fill(x)}</li>" for x in D["glance"]) + "</ul></div>")
    if kind == "licenses":
        parts.append(legal_block(("table", LG.lic_rows(lang))))
    for h, blocks in D["sec"]:
        parts.append(f"<h2>{h}</h2>" + "".join(fill(legal_block(b)) for b in blocks))
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": D["title"], "url": url, "inLanguage": lang}
    body = f"""<main class="solo legal"><h1>{D['title']}</h1>
{''.join(parts)}
</main>
"""
    return head(L, f"{D['title']} · caretsoft", D["title"] + " — caretsoft", url, "og_main.jpg", kind, ld) + body + foot(L)

def guide(lang, app):
    L, A = C[lang], C[lang]["apps"][app]
    url = f"{SITE}/{lang}/{app}"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "SoftwareApplication", "name": NAME[app], "operatingSystem": "Windows 10, Windows 11", "applicationCategory": "UtilitiesApplication",
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "description": A["desc"], "url": url, "inLanguage": lang,
         "downloadUrl": f"{SITE}/download/{app}", "publisher": {"@type": "Organization", "name": "caretsoft (Caretbio Inc.)"}},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in A["faq"]]}]}
    figs = "".join(f'<figure><img src="{img_src(lang, im)}" alt="{NAME[app]} — {A["caps"][i]}" loading="lazy"><figcaption>{A["caps"][i]}</figcaption></figure>' for im, i in IMGS[app])
    dl = f"/download/{app}?from={lang}_guide"
    body = f"""<main class="solo">
<div class="hero"><img src="/brand/caret{app}.svg" alt="{NAME[app]}"><div><h1>{NAME[app]}</h1><div style="color:var(--mute);font-size:15px">{A['kind']} · Windows</div></div></div>
<p class="lead">{A['lead']}</p>
<div class="chips"><span>{L['dl_sub'].split(' · ')[1]}</span><span>{L['dl_sub'].split(' · ')[2]}</span><span>Windows 10 · 11</span></div>
<div class="dl" id="download"><div><b style="font-size:18px">{NAME[app]} · Windows 10/11</b><br><small>{L['dl_sub']}</small></div><a class="btn" href="{dl}">↓ {L['dl_win']}</a></div>
<div class="uinote">{L['ui_note']}</div>
<ul class="feat">{''.join(f'<li>{f}</li>' for f in A['feat'])}</ul>
{figs}
<h2>{L['how']}</h2>
<ol class="steps">{''.join(f'<li>{s}</li>' for s in A['steps'])}</ol>
<div class="tip">{L['smartscreen']}</div>
<h2 id="faq">{L['faq']}</h2>
{''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q, a in A['faq'])}
<div class="dl" style="margin-top:28px"><div><b>{NAME[app]}</b><br><small>{L['all_free']}</small></div><a class="btn" href="{dl}">↓ {L['dl']}</a></div>
{mymyme_banner(L, guide=True)}
</main>
"""
    return head(L, A["title"], A["desc"], url, "og_main.jpg", app, ld) + body + foot(L)

def home(lang):
    L = C[lang]
    url = f"{SITE}/{lang}/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "caretsoft", "url": url, "inLanguage": lang},
        {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": {"@type": "SoftwareApplication", "name": NAME[a],
          "url": f"{SITE}/{lang}/{a}", "operatingSystem": "Windows 10, Windows 11", "applicationCategory": "UtilitiesApplication",
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "description": L["apps"][a]["short"]}} for i, a in enumerate(APPS)]}]}
    cards = "".join(f"""<article class="card7"><img src="/brand/caret{a}.svg" alt=""><h3>{NAME[a]}</h3><div class="k">{L['apps'][a]['kind']} · Windows</div>
<p>{L['apps'][a]['short']}</p><div class="row"><a class="b p" href="/{lang}/{a}?from={lang}_home#download">↓ {L['dl']}</a><a class="b g" href="/{lang}/{a}">{L['see_guide']}</a></div></article>""" for a in APPS)
    body = f"""<main class="solo" style="max-width:1100px">
<section class="hero7"><h1>{L['home_h1']}</h1><p>{L['home_lead']}</p>
<div class="uinote">{L['ui_note']}</div></section>
{mymyme_banner(L)}
<h2 id="tools">{L['home_tools']}</h2>
<div class="grid7">{cards}</div>
<h2 id="web">{L['web_tools']}</h2>
<div class="grid7"><article class="card7"><img src="/brand/caretcalm.svg" alt=""><h3>CaretCalm</h3><div class="k">{L['calm_kind']}</div>
<p>{L['calm_short']}</p><div class="row"><a class="b p" href="/{lang}/calm?from={lang}_home">{L['calm_go']} →</a></div></article></div>
<p style="margin-top:26px"><a class="b g" href="/{lang}/blog/">{L['blog_cta']}</a></p>
</main>
"""
    return head(L, L["home_title"], L["home_desc"], url, "og_main.jpg", "", ld) + body + foot(L)

def add_hreflang_ko():
    for path, f in [("", "index.html")] + [(a, f"{a}.html") for a in APPS] + [(k, f"{k}.html") for k in LEGAL]:
        p = os.path.join(ROOT, f); s = open(p, encoding="utf-8").read()
        s = re.sub(r'\n?<link rel="alternate" hreflang="[^"]+" href="[^"]+">', "", s)
        s = s.replace('<link rel="canonical"', alts(path) + '\n<link rel="canonical"', 1)
        if "/lang.js" not in s:
            s = s.replace("</body>", '<script src="/lang.js" defer></script>\n</body>', 1)
        open(p, "w", encoding="utf-8").write(s)

if __name__ == "__main__":
    for lang in LANGS:
        os.makedirs(os.path.join(ROOT, lang), exist_ok=True)
        open(os.path.join(ROOT, lang, "index.html"), "w", encoding="utf-8").write(home(lang))
        for a in APPS:
            open(os.path.join(ROOT, lang, f"{a}.html"), "w", encoding="utf-8").write(guide(lang, a))
        for k in LEGAL:
            open(os.path.join(ROOT, lang, f"{k}.html"), "w", encoding="utf-8").write(legal(lang, k))
    add_hreflang_ko()
    import i18n_calm
    if i18n_calm.main():
        sys.exit(1)
    print("ok")
