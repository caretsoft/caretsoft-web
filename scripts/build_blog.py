#!/usr/bin/env python3
"""caretsoft 블로그 빌드: blog/posts/*.md → blog/<slug>/index.html, blog/index.html
그리고 rss.xml · sitemap.xml · 홈 '사용 팁' 카드(최신 3편)를 함께 고친다.

사용법 (저장소 맨 위에서):  python3 scripts/build_blog.py
필요: pip install markdown   (자세한 규칙은 docs/pickle-blog.md)
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys

try:
    import markdown
except ImportError:
    sys.exit("markdown 패키지가 필요해요: pip install markdown")

ROOT = pathlib.Path(__file__).resolve().parent.parent
POSTS = ROOT / "blog" / "posts"
OUT = ROOT / "blog"
SITE = "https://caretsoft.co.kr"
KST = dt.timezone(dt.timedelta(hours=9))

CATS = {  # front matter category → 화면 이름
    "capture": "캡처", "image": "이미지", "pdf": "PDF", "box": "택배·포장",
    "tip": "업무 팁", "news": "칼렛소프트 소식",
}
APPS = {  # [[download:앱]] 버튼
    "capture": ("CaretCapture", "무료 화면 캡처"),
    "image": ("CaretImage", "사진 크기·용량 한 번에"),
    "pdf": ("CaretPDF", "내 PC에서 PDF 편집"),
}
REQUIRED = ["title", "description", "date", "category", "slug"]
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_LINK_HOSTS = ("caretsoft.co.kr", "caretstore.co.kr", "www.caretstore.co.kr")


def esc(s):
    return html.escape(str(s), quote=True)


def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"{path.name}: 맨 위에 --- 로 감싼 정보(front matter)가 없어요")
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip().strip('"').strip("'")
    for k in REQUIRED:
        if not meta.get(k):
            raise ValueError(f"{path.name}: '{k}' 값이 비었어요")
    if meta["category"] not in CATS:
        raise ValueError(f"{path.name}: category는 {', '.join(CATS)} 중 하나예요")
    if not SLUG_RE.match(meta["slug"]):
        raise ValueError(f"{path.name}: slug는 영어 소문자·숫자·하이픈만 써요 (예: pdf-merge-free)")
    try:
        meta["_date"] = dt.date.fromisoformat(meta["date"])
    except ValueError:
        raise ValueError(f"{path.name}: date는 2026-12-21 형식이에요")
    if len(meta["title"]) > 60:
        raise ValueError(f"{path.name}: 제목이 60자를 넘어요")
    meta["draft"] = meta.get("draft", "false").lower() == "true"
    meta["_body"] = m.group(2)
    return meta


def download_box(app):
    name, sub = APPS[app]
    return (f'<div class="dl"><div><b>{name}</b> · {sub}<br><small>윈도우 10·11 · 개인·기업 모두 무료 · 회원가입 없음</small></div>'
            f'<a class="btn" href="/download/{app}?from=blog">무료 다운로드</a></div>')


def shortcodes(text):
    def rep(m):
        kind, _, arg = m.group(1).partition(":")
        if kind == "download" and arg in APPS:
            return download_box(arg)
        if kind == "guide" and arg in APPS:
            return f'<p class="more"><a href="/{arg}">{APPS[arg][0]} 자세한 사용법 보기 →</a></p>'
        if kind == "box":
            return ('<div class="dl"><div><b>CaretBox 택배박스 계산기</b><br><small>상품 크기만 넣으면 딱 맞는 박스를 찾아드려요 · 설치 없음</small></div>'
                    '<a class="btn" href="/box?from=blog">박스 찾기</a></div>')
        if kind in ("tip", "warn"):
            return f'<div class="{kind}" markdown="1">{arg}</div>'
        raise ValueError(f"모르는 단축 표기: [[{m.group(1)}]]")
    return re.sub(r"\[\[([a-z]+(?::[^\]]*)?)\]\]", rep, text)


def render_body(meta):
    body = shortcodes(meta["_body"])
    out = markdown.markdown(body, extensions=["tables", "fenced_code", "md_in_html", "sane_lists"])
    for href in re.findall(r'href="(https?://[^"]+)"', out):
        host = re.sub(r"^https?://", "", href).split("/")[0]
        if host not in ALLOWED_LINK_HOSTS and "coupang.com" not in host:
            print(f"  ! 외부 링크 확인 필요: {href}")
    out = re.sub(r'<a href="(https?://(?!caretsoft\.co\.kr)[^"]+)"', r'<a href="\1" rel="noopener" target="_blank"', out)
    out = out.replace("<img ", '<img loading="lazy" ')
    if "coupang.com" in out:
        out = ('<p class="disc">이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>' + out)
    return out


CSS = """:root{--ink:#121417;--sub:#3f454e;--mute:#6b7079;--bg:#f6f7f5;--line:#e3e5e0;--mint:#12b886;--mint-d:#0c8f68;--mint-l:#dff7ee;--warn:#fff4d6}
*{box-sizing:border-box}body{margin:0;font-family:'Noto Sans KR',system-ui,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;font-size:17px;line-height:1.85}
a{color:var(--mint-d)}
header{position:sticky;top:0;z-index:5;background:rgba(246,247,245,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
header .in{max-width:1100px;margin:0 auto;padding:0 24px;height:64px;display:flex;align-items:center;justify-content:space-between}
header nav a{color:var(--sub);text-decoration:none;font-size:15px;margin-left:20px}
header nav a.cta{background:var(--ink);color:#fff;padding:9px 16px;border-radius:10px;font-weight:700}
main{max-width:760px;margin:0 auto;padding:44px 24px 100px}
.crumb{font-size:14px;color:var(--mute)}.crumb a{color:var(--mute);text-decoration:none}
h1{font-size:36px;line-height:1.3;margin:10px 0 0;letter-spacing:-1px;font-weight:900}
.meta{color:var(--mute);font-size:14px;margin-top:12px}
.lead{font-size:19px;color:var(--sub);margin:16px 0 0}
article h2{font-size:26px;letter-spacing:-.5px;margin:56px 0 8px;line-height:1.35;font-weight:900}
article h3{font-size:20px;margin:32px 0 6px}
article img{max-width:100%;border-radius:14px;display:block;box-shadow:0 14px 34px rgba(18,20,23,.12);margin:18px 0}
article ol,article ul{padding-left:1.3em}article li{margin:6px 0}
.dl{margin:26px 0;background:#fff;border:1px solid var(--line);border-radius:18px;padding:20px 22px;display:flex;flex-wrap:wrap;gap:14px;align-items:center;justify-content:space-between}
.dl small{color:var(--mute);font-size:14px}
.btn{display:inline-flex;background:var(--mint);color:#fff;text-decoration:none;font-weight:700;padding:13px 22px;border-radius:12px}.btn:hover{background:var(--mint-d)}
.tip,.warn{border-radius:14px;padding:14px 20px;margin:18px 0;font-size:16px}.tip{background:var(--mint-l)}.warn{background:var(--warn)}
.tip p,.warn p{margin:0}
.more a{font-weight:700;text-decoration:none}
.disc{font-size:13px;color:var(--mute);background:#fff;border:1px solid var(--line);border-radius:10px;padding:8px 14px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);font-size:16px;margin:16px 0}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line)}th{background:#fafbf9;font-size:14px;color:var(--mute);font-weight:500}
kbd{background:#fff;border:1px solid #cfd2cc;border-bottom-width:3px;border-radius:7px;padding:1px 8px;font-family:inherit;font-size:.9em}
code{background:#eef0ec;border-radius:6px;padding:1px 6px;font-size:.9em}
.list{display:grid;gap:16px;margin-top:30px}
.card{display:block;background:#fff;border:1px solid var(--line);border-radius:16px;padding:22px 24px;color:var(--ink);text-decoration:none}
.card:hover{border-color:var(--mint)}.card small{color:var(--mint-d);font-weight:700}.card h2{font-size:21px;margin:6px 0 4px;line-height:1.4}.card p{margin:0;color:var(--sub);font-size:15px}
.cats{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}.cats a{background:#fff;border:1px solid var(--line);border-radius:999px;padding:4px 14px;font-size:14px;color:var(--sub);text-decoration:none}
.cats a.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.empty{background:#fff;border:1px dashed var(--line);border-radius:16px;padding:40px;text-align:center;color:var(--mute)}
.related{margin-top:60px;border-top:1px solid var(--line);padding-top:24px}.related b{font-size:15px}
.house{margin-top:40px;font-size:15px;color:var(--sub)}
footer{border-top:1px solid var(--line);padding:36px 24px;text-align:center;font-size:13px;color:var(--mute);line-height:1.8}
@media(max-width:700px){h1{font-size:28px}article h2{font-size:22px}header nav a:not(.cta){display:none}}"""

HEAD = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="칼렛소프트 caretsoft">
<meta property="og:title" content="{ogtitle}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{image}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/brand/caretsoft_180.png">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="caretsoft" href="{site}/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap" rel="stylesheet">
{ld}
<style>{css}</style>
</head>
<body>
<header><div class="in">
<a href="/"><img src="/brand/caretsoft_wordmark.svg" alt="칼렛소프트 caretsoft" height="40"></a>
<nav><a href="/">프로그램</a><a href="/blog/">블로그</a><a href="/box">박스 계산기</a><a class="cta" href="/#download">무료 다운로드</a></nav>
</div></header>
"""

FOOT = """<footer>
<img src="/brand/caretsoft_wordmark.svg" alt="caretsoft" height="24"><br>
㈜칼렛바이오 · 대표 권영삼 · 사업자등록번호 543-81-01280 · 문의 cs@caretbio.com<br>
서울특별시 영등포구 선유서로25길 28, 10층 1001·1002호 (영등포 디스테이트) · © 2026 caretsoft<br>
<a href="/terms">이용약관</a> · <a href="/privacy"><b>개인정보처리방침</b></a> · <a href="/licenses">오픈소스 라이선스</a>
</footer>
</body>
</html>
"""


def page(title, desc, url, body, ogtitle=None, image=None, ogtype="website", ld=None):
    return HEAD.format(title=esc(title), desc=esc(desc), url=url, site=SITE, ogtitle=esc(ogtitle or title),
                       image=image or f"{SITE}/og_main.jpg", ogtype=ogtype, css=CSS,
                       ld=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else "") + body + FOOT


def post_url(p):
    return f"{SITE}/blog/{p['slug']}/"


def build_post(p, posts):
    url = post_url(p)
    image = p.get("image") or f"{SITE}/og_main.jpg"
    if image.startswith("/"):
        image = SITE + image
    related = [q for q in posts if q is not p and q["category"] == p["category"]][:2]
    related += [q for q in posts if q is not p and q not in related][: 2 - len(related)]
    rel = "".join(f'<li><a href="/blog/{q["slug"]}/">{esc(q["title"])}</a></li>' for q in related)
    ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["description"],
          "datePublished": p["date"], "dateModified": p.get("updated", p["date"]), "image": image, "url": url, "inLanguage": "ko",
          "author": {"@type": "Organization", "name": "칼렛소프트 caretsoft"},
          "publisher": {"@type": "Organization", "name": "caretsoft (㈜칼렛바이오)", "url": SITE}}
    body = (f'<main><div class="crumb"><a href="/blog/">블로그</a> · <a href="/blog/?c={p["category"]}">{CATS[p["category"]]}</a></div>'
            f'<h1>{esc(p["title"])}</h1><div class="meta">{p["_date"]:%Y년 %-m월 %-d일} · 칼렛소프트</div>'
            f'<p class="lead">{esc(p["description"])}</p><article>{render_body(p)}</article>'
            + (f'<div class="related"><b>함께 보면 좋은 글</b><ul>{rel}</ul></div>' if rel else "")
            + '<p class="house">칼렛소프트는 친환경 포장 플랫폼 <a href="https://www.caretstore.co.kr/?utm_source=caretsoft&amp;utm_medium=blog" rel="noopener" target="_blank">칼렛스토어</a>를 운영하는 ㈜칼렛바이오가 만드는 무료 프로그램입니다.</p></main>')
    d = OUT / p["slug"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page(f'{p["title"]} | 칼렛소프트 블로그', p["description"], url, body,
                                       image=image, ogtype="article", ld=ld), encoding="utf-8")


def build_index(posts):
    cats = "".join(f'<a href="/blog/?c={k}" data-c="{k}">{v}</a>' for k, v in CATS.items()
                   if any(p["category"] == k for p in posts))
    cards = "".join(f'<a class="card" href="/blog/{p["slug"]}/" data-c="{p["category"]}"><small>{CATS[p["category"]]} · {p["_date"]:%Y.%m.%d}</small>'
                    f'<h2>{esc(p["title"])}</h2><p>{esc(p["description"])}</p></a>' for p in posts)
    if not posts:
        cards = '<div class="empty">첫 글을 준비하고 있어요. 그동안 <a href="/capture">캡처</a> · <a href="/image">이미지</a> · <a href="/pdf">PDF</a> 사용법을 먼저 보세요.</div>'
    script = """<script>(()=>{const c=new URLSearchParams(location.search).get('c');if(!c)return;
document.querySelectorAll('.card').forEach(a=>{if(a.dataset.c!==c)a.style.display='none'});
document.querySelectorAll('.cats a').forEach(a=>{if(a.dataset.c===c)a.classList.add('on')});})();</script>"""
    body = (f'<main><h1>칼렛소프트 블로그</h1><p class="lead">캡처, 사진, PDF, 택배 포장까지. PC 업무를 빨리 끝내는 방법을 씁니다.</p>'
            f'<div class="cats"><a href="/blog/">전체</a>{cats}</div><div class="list">{cards}</div></main>{script}')
    (OUT / "index.html").write_text(page("칼렛소프트 블로그 — PC 업무 꿀팁과 무료 프로그램 사용법",
                                         "캡처, 사진 용량 줄이기, PDF 합치기, 택배박스 고르기까지. 칼렛소프트가 PC 업무를 빨리 끝내는 방법을 알려드려요.",
                                         f"{SITE}/blog/", body), encoding="utf-8")


def rfc822(d):
    return dt.datetime.combine(d, dt.time(9, 0), KST).strftime("%a, %d %b %Y %H:%M:%S +0900")


def update_rss(posts):
    f = ROOT / "rss.xml"
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"<item><title>[^<]*</title><link>https://caretsoft\.co\.kr/blog/.*?</item>\n?", "", t, flags=re.S)
    items = "".join(f'<item><title>{esc(p["title"])}</title><link>{post_url(p)}</link><guid isPermaLink="true">{post_url(p)}</guid>'
                    f'<description>{esc(p["description"])}</description><pubDate>{rfc822(p["_date"])}</pubDate></item>\n' for p in posts)
    t = t.replace('type="application/rss+xml"/>\n', 'type="application/rss+xml"/>\n' + items, 1)
    if posts:
        t = re.sub(r"<lastBuildDate>.*?</lastBuildDate>", f"<lastBuildDate>{rfc822(max(p['_date'] for p in posts))}</lastBuildDate>", t)
    f.write_text(t, encoding="utf-8")


def update_sitemap(posts):
    f = ROOT / "sitemap.xml"
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"\s*<url><loc>https://caretsoft\.co\.kr/blog/[^<]*</loc><lastmod>[^<]*</lastmod></url>", "", t)
    last = max([p.get("updated", p["date"]) for p in posts], default="2026-12-20")
    rows = [f"  <url><loc>{SITE}/blog/</loc><lastmod>{last}</lastmod></url>"]
    rows += [f"  <url><loc>{post_url(p)}</loc><lastmod>{p.get('updated', p['date'])}</lastmod></url>" for p in posts]
    t = t.replace("</urlset>", "\n".join(rows) + "\n</urlset>")
    f.write_text(t, encoding="utf-8")


def update_home(posts):
    f = ROOT / "index.html"
    t = f.read_text(encoding="utf-8")
    a, b = "<!-- blog:start -->", "<!-- blog:end -->"
    if a not in t:
        return
    if posts:
        cards = "".join(f'<a class="post" href="/blog/{p["slug"]}/"><small>{CATS[p["category"]]}</small><h3>{esc(p["title"])}</h3><p>{esc(p["description"])}</p></a>\n'
                        for p in posts[:3])
    else:  # 글이 없을 땐 사용법 페이지로
        cards = ('<a class="post" href="/capture"><small>캡처</small><h3>CaretCapture 사용법</h3><p>영역 캡처부터 글자 복사, GIF 녹화, 단축키 바꾸기까지</p></a>\n'
                 '<a class="post" href="/image"><small>이미지</small><h3>CaretImage 사용법</h3><p>사진 여러 장 크기·용량을 한 번에 줄이는 법</p></a>\n'
                 '<a class="post" href="/pdf"><small>PDF</small><h3>CaretPDF 사용법</h3><p>PDF 합치기·나누기·용량 줄이기·도장 넣기</p></a>\n')
    t = re.sub(re.escape(a) + ".*?" + re.escape(b), a + "\n" + cards + b, t, flags=re.S)
    f.write_text(t, encoding="utf-8")


def main():
    posts, errors = [], []
    for path in sorted(POSTS.glob("*.md")):
        try:
            p = parse(path)
        except ValueError as e:
            errors.append(str(e))
            continue
        if p["draft"]:
            print(f"  - 건너뜀 (draft: true): {path.name}")
            continue
        posts.append(p)
    slugs = [p["slug"] for p in posts]
    for s in {s for s in slugs if slugs.count(s) > 1}:
        errors.append(f"slug가 겹쳐요: {s}")
    if errors:
        sys.exit("빌드 실패\n  " + "\n  ".join(errors))
    posts.sort(key=lambda p: (p["_date"], p["slug"]), reverse=True)
    for p in posts:
        build_post(p, posts)
    keep = set(slugs) | {"posts", "img"}
    for d in OUT.iterdir():  # 지운 글의 페이지 정리
        if d.is_dir() and d.name not in keep and (d / "index.html").exists():
            (d / "index.html").unlink()
            try:
                d.rmdir()
            except OSError:
                pass
    build_index(posts)
    update_rss(posts)
    update_sitemap(posts)
    update_home(posts)
    print(f"완료: 글 {len(posts)}편 → blog/, rss.xml, sitemap.xml, index.html")


if __name__ == "__main__":
    main()
