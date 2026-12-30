#!/usr/bin/env python3
"""웹 도구 세부 기능·결과값별 SEO 랜딩 페이지 만들기 / 전수 검사

  python3 tools/seo_landings.py          # 랜딩 HTML 18장을 다시 만든다
  python3 tools/seo_landings.py --check  # 생성 + 전수 검사(제목·canonical 중복, JSON-LD, 내부 링크)

- 대상: CaretVAT(/vat) · CaretMargin(/margin) · CaretMask(/mask) · CaretQR(/qr) · CaretBox(/box) · CaretCalm(/calm)
- 각 페이지는 자바스크립트 없이도 고유한 title·description·canonical·h1·예시 결과표와
  WebApplication / FAQPage / BreadcrumbList 구조화 데이터(JSON-LD)를 읽을 수 있는 정적 HTML이다.
- 실제 도구는 /vat?mode=total … 처럼 프리셋 파라미터를 붙인 주소로 바로 연결한다.
- 결과 숫자는 도구 페이지(vat.html·margin.html·box.html…)의 계산식 그대로 계산해 적었다.
  도구의 요율·계산식을 고치면 이 파일의 예시 값도 함께 맞춘다.
"""
import json
import os
import re
import sys
from html import escape as hesc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://caretsoft.co.kr"
TODAY = "2026-12-27"

TOOLS = {
    "vat": dict(name="CaretVAT", ko="칼렛부가세", hub="/vat", hub_short="부가세 계산기", crumb="CaretVAT 부가세 계산기",
                icon="/brand/caretvat.svg", og="/og_vat.jpg", category="FinanceApplication",
                aff_slot="vat", aff_title="사장님들이 많이 쓰는 도구",
                accent=("#12a383", "#0b8a6b", "#e3f7f0"), dark=False),
    "margin": dict(name="CaretMargin", ko="칼렛마진", hub="/margin", hub_short="마진 계산기", crumb="CaretMargin 마진 계산기",
                   icon="/brand/caretmargin.svg", og="/og_margin.jpg", category="BusinessApplication",
                   aff_slot="margin", aff_title="셀러가 많이 쓰는 도구",
                   accent=("#4c7dff", "#2f55d4", "#e8efff"), dark=False),
    "mask": dict(name="CaretMask", ko="칼렛가림", hub="/mask", hub_short="개인정보 가리기", crumb="CaretMask 개인정보 가리기",
                 icon="/brand/caretmask.svg", og="/og_mask.jpg", category="UtilitiesApplication",
                 aff_slot="mask", aff_title="서류 정리에 쓰면 좋은 도구",
                 accent=("#7048e8", "#5433c9", "#efeaff"), dark=False),
    "qr": dict(name="CaretQR", ko="칼렛QR", hub="/qr", hub_short="QR·라벨", crumb="CaretQR QR·바코드·라벨",
               icon="/brand/caretqr.svg", og="/og_qr.jpg", category="DesignApplication",
               aff_slot="qr", aff_title="라벨 인쇄에 쓰면 좋은 도구",
               accent=("#343a40", "#121417", "#eceef0"), dark=False),
    "box": dict(name="CaretBox", ko="칼렛박스", hub="/box", hub_short="박스 계산기", crumb="CaretBox 박스 계산기",
                icon="/brand/caretbox.svg", og="/og_box.jpg", category="UtilitiesApplication",
                aff_slot="box", aff_title="포장할 때 함께 쓰면 좋은 도구",
                accent=("#12b886", "#0c8f68", "#dff7ee"), dark=False),
    "calm": dict(name="CaretCalm", ko="칼렛멍", hub="/calm", hub_short="칼렛멍", crumb="CaretCalm 칼렛멍",
                 icon="/brand/caretcalm.svg", og="/og_calm.jpg", category="UtilitiesApplication",
                 aff_slot="calm", aff_title="", accent=(), dark=True),
}

# 도구별 허브·형제 랜딩 링크 (related 카드: 경로, 제목, 짧은 설명)
LINKS = {
    "/vat": ("CaretVAT 부가세 계산기", "공급가액↔합계 역산, 여러 품목, 간이과세자"),
    "/vat/reverse": ("부가세 역산 계산기", "부가세 포함 금액 → 공급가액·부가세 거꾸로"),
    "/vat/simple": ("간이과세자 부가세 계산기", "업종별 부가가치율 15~40% 납부세액"),
    "/vat/hangul": ("한글 금액 표기 변환기", "1,100,000원 → 금 일백일십만원정"),
    "/vat/table": ("부가세 빠른 계산표", "10만·50만·100만·500만·1,000만원 표"),
    "/margin": ("CaretMargin 마진 계산기", "스마트스토어·쿠팡 순이익·마진율"),
    "/margin/smartstore": ("스마트스토어 마진 계산기", "판매수수료 2.73%·결제수수료 1.77~3.30%"),
    "/margin/coupang": ("쿠팡 수수료 마진 계산기", "카테고리 요율 4~10.9%·배송비 수수료 3%"),
    "/margin/target": ("목표 마진율 판매가 계산기", "목표 마진 판매가·손익분기 최저가"),
    "/mask": ("CaretMask 개인정보 가리기", "신분증·통장사본 자동 가림, 업로드 없음"),
    "/mask/rrn": ("주민등록번호 뒷자리 가리기", "신분증 사본 자동 마스킹"),
    "/mask/account": ("통장사본 계좌번호 가리기", "계좌번호 자동으로 찾아 검은 박스"),
    "/mask/watermark": ("제출용 워터마크 넣기", "용도·날짜 문구 겹쳐 넣기"),
    "/qr": ("CaretQR QR·바코드·라벨", "QR·바코드·포장 라벨 만들기·인쇄"),
    "/qr/wifi": ("와이파이 QR코드 만들기", "찍으면 바로 연결, PNG·SVG·라벨"),
    "/qr/ean13": ("EAN-13 바코드 생성기", "12자리 번호 → 검증 숫자 자동"),
    "/qr/label": ("취급주의·냉장·유통기한 라벨", "A4 라벨지·감열 프린터 인쇄"),
    "/box": ("CaretBox 박스 계산기", "상품 크기로 맞는 택배박스·부피무게"),
    "/box/sum": ("택배박스 세 변의 합 계산기", "가로+세로+높이·부피무게(÷6000)"),
    "/box/volume": ("해외배송 부피무게 계산기", "÷6000·÷5000 비교, 청구 무게"),
    "/calm": ("CaretCalm 칼렛멍", "불멍·빗소리·싱잉볼 등 멍 화면 7가지"),
    "/calm/fire": ("불멍", "장작불 화면·소리·녹턴"),
    "/calm/rain": ("빗소리 백색소음", "비 오는 날 창가 영상·빗소리"),
    "/calm/bowl": ("싱잉볼 명상", "4초 들이쉬기·6초 내쉬기 호흡 안내"),
    "/calm#waves": ("파도 화면", "달 뜬 밤바다 화면과 파도 소리"),
    "/calm#leaves": ("가을 낙엽 · 바람", "낙엽 지는 영상과 바람 소리"),
    "/calm#moktak": ("목탁 · 반야심경", "목탁 소리와 반야심경 독송"),
    "/calm#space": ("우주의 고요함", "은하수 화면과 우주 소리"),
}

# ---------------------------------------------------------------- HTML 조각

def tbl(headers, rows, numeric=(), note=None):
    num = set(numeric)
    hs = "".join(
        '<th class="n">%s</th>' % h if i in num else "<th>%s</th>" % h
        for i, h in enumerate(headers)
    )
    body = ""
    for r in rows:
        tds = "".join(
            '<td class="n">%s</td>' % c if i in num else "<td>%s</td>" % c
            for i, c in enumerate(r)
        )
        body += "<tr>%s</tr>" % tds
    out = '<div class="tablewrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (hs, body)
    if note:
        out += '<p class="tnote">%s</p>' % note
    return out


def sec(title, inner, sid=None):
    i = ' id="%s"' % sid if sid else ""
    return "<section%s><h2>%s</h2>%s</section>" % (i, title, inner)


def uses(items):
    lis = "".join("<li><b>%s</b><small>%s</small></li>" % (t, d) for t, d in items)
    return '<ul class="uses">%s</ul>' % lis


def steps(items):
    return '<ol class="steps">%s</ol>' % "".join("<li>%s</li>" % x for x in items)


def faq_html(faq):
    return "".join(
        "<details><summary>%s</summary><p>%s</p></details>" % (hesc(q, quote=False), hesc(a, quote=False))
        for q, a in faq
    )


def rel_html(paths):
    cards = ""
    for p in paths:
        t, d = LINKS[p]
        cards += '<a href="%s"><b>%s</b><small>%s</small></a>' % (hesc(p, quote=True), t, d)
    return '<div class="rel">%s</div>' % cards


def cta_block(cta):
    btns = ""
    for i, b in enumerate(cta["btns"]):
        cls = "btn" if i == 0 else "btn g"
        btns += '<a class="%s" href="%s">%s</a>' % (cls, hesc(b["href"], quote=True), b["label"])
    return (
        '<div class="cta"><div><b>%s</b><p>%s</p></div><div class="btns">%s</div></div>'
        % (cta["title"], cta["text"], btns)
    )


# ---------------------------------------------------------------- CSS

LIGHT_CSS = """
:root{--ink:#121417;--sub:#4a5059;--mute:#6b7079;--bg:#f6f7f5;--line:#e3e5e0;--mint:__M__;--mint-d:__MD__;--mint-l:__ML__}
*{box-sizing:border-box}
body{margin:0;font-family:'Noto Sans KR',system-ui,sans-serif;color:var(--ink);background:var(--bg);line-height:1.7;-webkit-font-smoothing:antialiased}
a{color:var(--mint-d);text-decoration:none}
.wrap{max-width:920px;margin:0 auto;padding:0 22px}
header .wrap{display:flex;align-items:center;justify-content:space-between;height:68px;gap:12px}
.logo{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:900;font-size:19px}
header nav a{color:var(--sub);font-size:14px;white-space:nowrap}
.crumb{font-size:13px;color:var(--mute);margin-bottom:6px}
.crumb a{color:var(--mute)}
.eyebrow{margin-top:18px;font-size:15px;font-weight:800;color:var(--sub);display:flex;align-items:center;gap:8px}
.eyebrow img{width:26px;height:26px}
h1{font-size:38px;font-weight:900;letter-spacing:-1px;margin:6px 0 8px;line-height:1.25}
.lead{color:var(--sub);font-size:17px;margin:0 0 16px}
.safe{display:inline-flex;align-items:center;gap:6px;background:var(--mint-l);color:var(--mint-d);font-weight:700;font-size:13px;border-radius:999px;padding:6px 12px}
.cta{margin:24px 0 0;background:#fff;border:1px solid var(--line);border-radius:18px;padding:22px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;justify-content:space-between}
.cta b{font-size:18px}
.cta p{margin:4px 0 0;color:var(--sub);font-size:14px}
.cta .btns{display:flex;gap:8px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;background:var(--mint);color:#fff;font-weight:700;font-size:16px;padding:13px 20px;border-radius:12px;white-space:nowrap}
.btn:hover{background:var(--mint-d)}
.btn.g{background:#fff;color:var(--ink);border:1px solid var(--line);font-size:15px;padding:12px 16px}
.btn.g:hover{border-color:var(--mint)}
section{margin-top:38px}
h2{font-size:24px;letter-spacing:-.5px;margin:0 0 12px}
h3{font-size:18px;margin:18px 0 6px}
p{margin:8px 0}
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;font-size:15px}
th,td{padding:11px 14px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#fafbf9;color:var(--mute);font-size:13px;font-weight:700;white-space:nowrap}
tr:last-child td{border-bottom:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tnote{font-size:13px;color:var(--mute);margin-top:8px}
ul.uses{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
ul.uses li{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:15px}
ul.uses li b{display:block;font-size:15px}
ul.uses li small{color:var(--sub);font-size:13px;line-height:1.55}
ol.steps{color:var(--sub);line-height:1.9;padding-left:22px}
.faq details{border-bottom:1px solid var(--line);padding:14px 2px}
.faq summary{font-weight:700;cursor:pointer}
.faq p{color:var(--sub);margin:8px 0 0}
.rel{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
.rel a{background:#fff;border:1px solid var(--line);border-radius:12px;padding:13px 15px;color:var(--ink);display:block}
.rel a:hover{border-color:var(--mint)}
.rel a b{display:block;font-size:15px}
.rel a small{color:var(--mute);font-size:13px}
footer{border-top:1px solid #e3e5e0;color:#6b7079;font-size:13px;line-height:1.8;padding:26px 20px;text-align:center;margin-top:44px}
footer a{color:#3f454e}
@media(max-width:760px){h1{font-size:30px}}
""".strip()

DARK_CSS = """
:root{--ink:#e9ecef;--sub:#aeb4bd;--mute:#8a8f98;--bg:#07080b;--line:#232830;--mint:#e8b46a;--mint-d:#f08c3c;--mint-l:#1c1610}
*{box-sizing:border-box}
html{background:#07080b}
body{margin:0;font-family:'Noto Sans KR',system-ui,sans-serif;color:var(--ink);background:radial-gradient(ellipse at 50% -30%,#2a1a10 0%,#07080b 62%) no-repeat,#07080b;line-height:1.7;-webkit-font-smoothing:antialiased;min-height:100vh}
a{color:var(--mint);text-decoration:none}
.wrap{max-width:920px;margin:0 auto;padding:0 22px}
header .wrap{display:flex;align-items:center;justify-content:space-between;height:68px;gap:12px}
.logo{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:900;font-size:19px}
header nav a{color:var(--sub);font-size:14px;white-space:nowrap}
.crumb{font-size:13px;color:var(--mute);margin-bottom:6px}
.crumb a{color:var(--mute)}
.eyebrow{margin-top:18px;font-size:15px;font-weight:800;color:var(--sub);display:flex;align-items:center;gap:8px}
.eyebrow img{width:26px;height:26px}
h1{font-size:38px;font-weight:900;letter-spacing:-1px;margin:6px 0 8px;line-height:1.25}
.lead{color:var(--sub);font-size:17px;margin:0 0 16px}
.safe{display:inline-flex;align-items:center;gap:6px;background:rgba(232,180,106,.12);color:#e8b46a;font-weight:700;font-size:13px;border-radius:999px;padding:6px 12px}
.cta{margin:24px 0 0;background:#12151a;border:1px solid var(--line);border-radius:18px;padding:22px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;justify-content:space-between}
.cta b{font-size:18px}
.cta p{margin:4px 0 0;color:var(--sub);font-size:14px}
.cta .btns{display:flex;gap:8px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;background:#f08c3c;color:#1b1206;font-weight:700;font-size:16px;padding:13px 20px;border-radius:12px;white-space:nowrap}
.btn:hover{background:#e8b46a}
.btn.g{background:#181c22;color:var(--ink);border:1px solid var(--line);font-size:15px;padding:12px 16px}
.btn.g:hover{border-color:#e8b46a}
section{margin-top:38px}
h2{font-size:24px;letter-spacing:-.5px;margin:0 0 12px}
h3{font-size:18px;margin:18px 0 6px}
p{margin:8px 0}
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;background:#12151a;border:1px solid var(--line);border-radius:14px;overflow:hidden;font-size:15px}
th,td{padding:11px 14px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#161a20;color:var(--mute);font-size:13px;font-weight:700;white-space:nowrap}
tr:last-child td{border-bottom:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tnote{font-size:13px;color:var(--mute);margin-top:8px}
ul.uses{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
ul.uses li{background:#12151a;border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:15px}
ul.uses li b{display:block;font-size:15px}
ul.uses li small{color:var(--sub);font-size:13px;line-height:1.55}
ol.steps{color:var(--sub);line-height:1.9;padding-left:22px}
.faq details{border-bottom:1px solid var(--line);padding:14px 2px}
.faq summary{font-weight:700;cursor:pointer;color:var(--ink)}
.faq p{color:var(--sub);margin:8px 0 0}
.rel{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
.rel a{background:#12151a;border:1px solid var(--line);border-radius:12px;padding:13px 15px;color:var(--ink);display:block}
.rel a:hover{border-color:#e8b46a}
.rel a b{display:block;font-size:15px}
.rel a small{color:var(--mute);font-size:13px}
footer{border-top:1px solid var(--line);color:var(--mute);font-size:13px;line-height:1.8;padding:26px 20px;text-align:center;margin-top:44px}
footer a{color:var(--sub)}
@media(max-width:760px){h1{font-size:30px}}
""".strip()

FOOT = (
    '㈜칼렛바이오 · 대표 권영삼 · 사업자등록번호 543-81-01280 · 문의 cs@caretbio.com · © 2026 caretsoft<br>\n'
    '<a href="/terms">이용약관</a> · <a href="/privacy"><b>개인정보처리방침</b></a> · <a href="/licenses">오픈소스 라이선스</a>'
)

SAFE_DEFAULT = "입력값은 어디에도 보내지 않아요 · 무료 · 설치 없음"


def ld_json(obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return '<script type="application/ld+json">%s</script>' % s


def structured_data(tool, page):
    url = SITE + page["url"]
    app = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": page["app_name"],
        "alternateName": page["alt_name"],
        "url": url,
        "description": page["app_desc"],
        "applicationCategory": tool["category"],
        "operatingSystem": "모든 최신 브라우저",
        "browserRequirements": "모든 최신 브라우저",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        "isPartOf": {"@type": "WebApplication", "name": tool["name"], "alternateName": tool["ko"], "url": SITE + tool["hub"]},
        "publisher": {"@type": "Organization", "name": "caretsoft (㈜칼렛바이오)", "url": SITE},
    }
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in page["faq"]
        ],
    }
    crumbs = [("홈", SITE + "/"), (tool["crumb"], SITE + tool["hub"]), (page["crumb"], url)]
    bc = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
            for i, (n, u) in enumerate(crumbs)
        ],
    }
    return "\n".join([ld_json(app), ld_json(faq), ld_json(bc)])


def render(tool, page):
    url = SITE + page["url"]
    dark = tool["dark"]
    if dark:
        css = DARK_CSS
        logo = "/brand/caretsoft_wordmark_white.svg"
    else:
        css = (LIGHT_CSS.replace("__M__", tool["accent"][0])
               .replace("__MD__", tool["accent"][1]).replace("__ML__", tool["accent"][2]))
        logo = "/brand/caretsoft_wordmark.svg"

    body = []
    body.append(cta_block(page["cta"]))
    body.extend(page["body"])
    body.append(
        '<section class="faq" id="faq"><h2>자주 묻는 질문</h2>%s</section>' % faq_html(page["faq"])
    )
    body.append(
        '<section id="related"><h2>함께 보면 좋은 페이지</h2>%s</section>' % rel_html(page["related"])
    )
    aff = '<div class="aff" data-slot="%s"%s></div>' % (
        tool["aff_slot"],
        ' data-title="%s"' % tool["aff_title"] if tool["aff_title"] else "",
    )
    crumb = (
        '<nav class="crumb" aria-label="위치"><div class="wrap">'
        '<a href="/">홈</a> › <a href="%s">%s</a> › <span>%s</span></div></nav>'
        % (tool["hub"], tool["crumb"], page["crumb"])
    )
    html_out = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="caretsoft 칼렛소프트">
<meta property="og:title" content="{og_title}">
<meta property="og:description" content="{og_desc}">
<meta property="og:image" content="{og_image}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/brand/caretsoft_180.png">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="caretsoft" href="https://caretsoft.co.kr/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&amp;display=swap" rel="stylesheet">
<style>h1,h2,h3{{word-break:keep-all}}{css}</style>
{ld}
</head>
<body>
<header><div class="wrap">
<a class="logo" href="/"><img src="{logo}" alt="caretsoft" height="40"></a>
<nav><a href="{hub}">← {tool_name} {hub_short}</a></nav>
</div></header>
{crumb}
<main class="wrap">
<div class="eyebrow"><img src="{icon}" alt="">{tool_name} · {tool_ko}</div>
<h1>{h1}</h1>
<p class="lead">{lead}</p>
<span class="safe">🔒 {safe}</span>
{body}
{aff}
</main>
<footer>
{foot}
</footer>
<script src="/aff.js" defer></script>
<script src="/hit.js" defer></script>
<script src="/share.js" defer></script>
<script src="/guidenav.js" defer></script>
</body>
</html>
""".format(
        title=hesc(page["title"], quote=False),
        desc=hesc(page["desc"]),
        og_title=hesc(page.get("og_title") or page["title"], quote=False),
        og_desc=hesc(page.get("og_desc") or page["desc"]),
        og_image=SITE + tool["og"],
        url=url,
        css=css,
        ld=structured_data(tool, page),
        logo=logo,
        hub=tool["hub"],
        tool_name=tool["name"],
        hub_short=tool["hub_short"],
        crumb=crumb,
        icon=tool["icon"],
        tool_ko=tool["ko"],
        h1=page["h1"],
        lead=page["lead"],
        safe=page.get("safe", SAFE_DEFAULT),
        body="\n".join(body),
        aff=aff,
        foot=FOOT,
    )
    return html_out


# ---------------------------------------------------------------- 페이지 내용

def PAGELIST():
    pages = []

    # ============================================================ CaretVAT(/vat)
    pages.append(dict(
        tool="vat", out="vat/reverse.html", url="/vat/reverse", crumb="부가세 역산 계산기",
        title="부가세 역산 계산기 — 부가세 포함 금액에서 공급가액·부가세 거꾸로 | CaretVAT",
        desc="부가세 포함 금액(합계)만 넣으면 공급가액과 부가세를 거꾸로 계산합니다. 합계 ÷ 1.1, 원 단위 끝수 버림·반올림·올림 선택, 한글 금액 표기까지. 무료, 설치 없음, 입력값 서버 전송 없음.",
        h1="부가세 역산 계산기 (부가세 포함 금액 → 공급가액)",
        lead="카드 영수증이나 거래처에서 받은 <b>부가세 포함 금액(합계)</b>만 알 때, 부가세를 뺀 공급가액과 부가세를 거꾸로 계산해요. 합계 ÷ 1.1로 공급가액을 구하고, 원 단위 끝수는 버림·반올림·올림 중 고를 수 있어요.",
        app_name="부가세 역산 계산기", alt_name="CaretVAT 부가세 역산 계산기",
        app_desc="부가세 포함 금액에서 공급가액과 부가세를 거꾸로 계산하는 무료 웹 계산기 (CaretVAT)",
        cta=dict(title="부가세 포함 금액으로 바로 계산하기", text="합계 모드와 예시 금액(1,100,000원)이 미리 들어간 계산기가 열려요.",
                 btns=[{"href": "/vat?mode=total&amt=1100000&tab=one", "label": "부가세 역산 계산기 열기 →"},
                       {"href": "/vat", "label": "부가세 계산기 전체"}]),
        body=[
            sec("합계 금액별 역산 예시 (기본: 원 단위 버림)", tbl(
                ["합계 금액 (부가세 포함)", "공급가액", "부가세", "한글 금액 (합계)"],
                [["330,000원", "300,000원", "30,000원", "금 삼십삼만원정"],
                 ["660,000원", "600,000원", "60,000원", "금 육십육만원정"],
                 ["5,500,000원", "5,000,000원", "500,000원", "금 오백오십만원정"],
                 ["11,000,000원", "10,000,000원", "1,000,000원", "금 일천일백만원정"]],
                numeric=(0, 1, 2),
                note="합계 − 공급가액 = 부가세로 맞추기 때문에 합계는 넣은 금액 그대로예요. 끝수 처리는 기본 '버림'이고, 반올림·올림으로 바꾸면 끝자리가 달라질 수 있어요.")),
            sec("계산 방법", (
                "<p><b>공급가액 = 합계 ÷ 1.1</b> (원 단위 끝수를 버림·반올림·올림 중 선택)</p>"
                "<p><b>부가세 = 합계 − 공급가액</b></p>"
                "<p>예를 들어 합계가 1,100,000원이면 공급가액은 1,000,000원, 부가세는 100,000원이에요. "
                "거꾸로 공급가액 1,000,000원에 부가세 10%를 더하면 합계 1,100,000원이 되는지로 검산할 수 있어요.</p>"
                "<p>세율이 0%(영세율)인 품목은 세율 칸을 0%로 바꾸면 부가세 0원, 합계 = 공급가액으로 계산돼요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("카드 매출 영수증", "결제한 합계 금액에서 부가세만 떼어 장부에 적을 때"),
                ("거래처 세금계산서 검산", "받은 합계 금액과 공급가액·세액이 맞는지 확인할 때"),
                ("경비 정산·법인카드 증빙", "영수증 합계에서 공급가액과 부가세를 나눠 적을 때"),
                ("프리랜서 견적서", "원하는 실수령 금액(공급가액)에 부가세를 붙여 견적 낼 때"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>부가세 역산 계산기 열기</b>를 누르면 '합계 금액(부가세 포함)' 모드로 계산기가 열려요.",
                "'합계 금액' 칸에 부가세가 포함된 금액을 넣어요. 빠른 버튼(+10만·+100만 등)도 쓸 수 있어요.",
                "오른쪽에 공급가액·부가세·합계와 한글 금액이 바로 나와요. 끝수를 바꾸려면 '원 단위 끝수'에서 버림·반올림·올림을 골라요.",
                "'복사'나 '결과 복사'로 숫자를 복사해 장부·메모에 붙여 넣어요.",
            ])),
        ],
        faq=[
            ("부가세 포함 금액에서 공급가액은 어떻게 구하나요?",
             "합계 금액을 1.1로 나누면 공급가액이에요. 예를 들어 합계 1,100,000원이면 공급가액 1,000,000원, 부가세 100,000원이에요."),
            ("부가세 포함 금액에서 공급가액을 거꾸로 구하면 1원이 안 맞아요.",
             "합계 ÷ 1.1이 딱 나누어떨어지지 않으면 원 단위 끝수가 생겨요. 이 계산기는 공급가액의 원 미만을 버리고(기본), 부가세는 합계에서 공급가액을 뺀 값으로 맞춰 합계가 늘 입력한 금액과 같게 해요. 끝수 처리는 '버림·반올림·올림'에서 바꿀 수 있어요."),
            ("세금계산서 품목이 여러 개일 때는요?",
             "'여러 품목' 탭에서 품목·수량·단가를 넣으면 줄마다 공급가액·세액을 계산하고 합계를 내요. 결과는 엑셀에 붙여 넣을 수 있게 복사돼요."),
            ("간이과세자도 이 계산기를 쓰나요?",
             "이 계산기는 부가세를 따로 받는 일반과세자용이에요. 간이과세자는 매출에 부가세를 붙이지 않으므로, 대략의 납부세액은 간이과세자 부가세 계산기로 계산하세요."),
            ("입력한 금액이 저장되나요?",
             "아니요. 계산은 모두 이 브라우저 안에서 하고 어디에도 보내지 않아요."),
        ],
        related=["/vat", "/vat/hangul", "/vat/table", "/vat/simple", "/margin", "/mask"],
    ))

    pages.append(dict(
        tool="vat", out="vat/simple.html", url="/vat/simple", crumb="간이과세자 부가세 계산기",
        title="간이과세자 부가세 계산기 — 업종별 부가가치율 15~40% 납부세액 | CaretVAT",
        desc="간이과세자 부가세를 매출·매입으로 계산합니다. 업종별 부가가치율(15·20·25·30·40%)과 매입 0.5% 공제를 적용한 대략의 납부세액. 과세기간 공급대가 4,800만 원 미만 안내. 무료.",
        h1="간이과세자 부가세 계산기",
        lead="매출(부가세 포함 공급대가)과 세금계산서 등으로 받은 매입을 넣으면, <b>업종별 부가가치율</b>과 <b>매입 공제(0.5%)</b>를 빼서 대략의 납부세액을 계산해요.",
        app_name="간이과세자 부가세 계산기", alt_name="CaretVAT 간이과세자 계산",
        app_desc="간이과세자 부가세 납부세액을 업종별 부가가치율과 매입 공제로 계산하는 무료 웹 계산기 (CaretVAT)",
        cta=dict(title="간이과세자 탭으로 바로 계산하기", text="업종 30%(그 밖의 서비스업), 매출 3,000만 원·매입 1,000만 원 예시가 미리 들어가요.",
                 btns=[{"href": "/vat?tab=simple&ind=30&sales=30000000&buy=10000000", "label": "간이과세자 계산기 열기 →"},
                       {"href": "/vat", "label": "부가세 계산기 전체"}]),
        body=[
            sec("업종별 부가가치율과 납부세액 예시", tbl(
                ["업종 (부가가치율)", "매출세액 (매출 3,000만 · 30% 기준)", "매입 공제 (매입 1,000만 × 0.5%)", "대략의 납부세액"],
                [["소매업·음식점업·재생용 재료 수집 판매 (15%)", "450,000원", "50,000원", "400,000원"],
                 ["제조업·농업·임업·어업·소화물 전문 운송 (20%)", "600,000원", "50,000원", "550,000원"],
                 ["숙박업 (25%)", "750,000원", "50,000원", "700,000원"],
                 ["건설·운수·창고·정보통신·그 밖의 서비스업 (30%)", "900,000원", "50,000원", "850,000원"],
                 ["금융·보험 관련, 전문·과학·기술 서비스, 사업시설관리·임대, 부동산 관련·임대 (40%)", "1,200,000원", "50,000원", "1,150,000원"]],
                numeric=(1, 2, 3),
                note="계산식: 매출 × 업종별 부가가치율 × 10% − 매입 × 0.5%. 매출·매입은 모두 부가세 포함 공급대가 기준이에요.")),
            sec("계산 방법", (
                "<p><b>매출세액 = 매출(공급대가) × 업종별 부가가치율 × 10%</b></p>"
                "<p><b>매입 공제 = 세금계산서·카드 등으로 받은 매입(공급대가) × 0.5%</b></p>"
                "<p><b>대략의 납부세액 = 매출세액 − 매입 공제</b></p>"
                "<p>부가가치율은 소매·음식점업 15%, 제조업 20%, 숙박업 25%, 건설·운수·정보통신·그 밖의 서비스업 30%, "
                "금융·전문서비스·부동산임대업 등 40%예요. 신용카드 매출 발행 공제, 전자신고 공제, 의제매입 등은 넣지 않은 대략의 계산이에요. "
                "실제 신고 전에는 홈택스 신고 화면이나 세무 대리인과 확인하세요.</p>"
                "<p>해당 과세기간 공급대가가 <b>4,800만 원 미만</b>이면 납부 의무가 면제돼요(신고는 해야 해요). 계산기에 매출을 넣었을 때 이 안내가 함께 나와요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("부가세 신고 전 예상 납부세액", "매출·매입을 넣어 얼마를 준비해야 하는지 미리 확인"),
                ("업종별 부가가치율 비교", "음식점(15%)과 서비스업(30%)의 세액 차이 확인"),
                ("매입 늘렸을 때 효과", "세금계산서를 받은 매입의 0.5% 공제가 얼마인지 확인"),
                ("세무사·장부 전달", "계산 결과를 복사해 신고 자료로 전달"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>간이과세자 계산기 열기</b>를 누르면 '간이과세자' 탭이 열려요.",
                "'업종 (부가가치율)'에서 내 업종을 고르세요. 기본값은 건설·운수·정보통신·그 밖의 서비스업(30%)이에요.",
                "매출(부가세 포함 공급대가, 신고 기간 합계)과 세금계산서·카드 등으로 받은 매입을 넣어요.",
                "매출세액·매입 공제·대략의 납부세액이 바로 나와요.",
            ])),
        ],
        faq=[
            ("간이과세자 부가세는 어떻게 계산하나요?",
             "매출(부가세 포함 공급대가) × 업종별 부가가치율 × 10%에서, 세금계산서 등으로 받은 매입(공급대가)의 0.5%를 빼서 대략의 납부세액을 구해요. 부가가치율은 소매·음식점업 15%, 제조업 20%, 숙박업 25%, 건설·운수·정보통신·그 밖의 서비스업 30%, 금융·전문서비스·부동산임대업 등 40%예요."),
            ("부가가치율은 업종마다 어떻게 다른가요?",
             "소매·음식점업·재생용 재료 수집 판매는 15%, 제조업·농업·임업·어업·소화물 전문 운송은 20%, 숙박업은 25%, 건설·운수·창고·정보통신·그 밖의 서비스업은 30%, 금융·보험 관련, 전문·과학·기술 서비스, 사업시설관리·임대, 부동산 관련·임대는 40%예요."),
            ("매입 공제 0.5%는 무엇인가요?",
             "세금계산서·카드 등으로 받은 매입(공급대가)의 0.5%를 매출세액에서 빼 주는 공제예요. 매입 1,000만 원이면 50,000원이에요."),
            ("공급대가가 4,800만 원 미만이면 세금을 안 내도 되나요?",
             "해당 과세기간 공급대가가 4,800만 원 미만이면 납부 의무가 면제돼요. 다만 신고는 해야 해요."),
            ("신용카드 매출 공제 등도 계산에 들어가나요?",
             "아니요. 신용카드 매출 발행 공제, 전자신고 공제, 의제매입 등은 빠져 있어요. 실제 신고 전에는 홈택스나 세무 대리인과 확인하세요."),
        ],
        related=["/vat", "/vat/reverse", "/vat/hangul", "/vat/table", "/margin"],
    ))

    pages.append(dict(
        tool="vat", out="vat/hangul.html", url="/vat/hangul", crumb="한글 금액 표기 변환기",
        title="한글 금액 표기 변환기 — 1,100,000원을 금 일백일십만원정으로 | CaretVAT",
        desc="숫자 금액을 세금계산서·계약서용 한글 금액 표기(금 일백일십만원정)로 바꿔 줍니다. 1,100,000원 → 금 일백일십만원정 (₩1,100,000). 복사 버튼, 부가세 계산과 함께. 무료.",
        h1="한글 금액 표기 변환기 (금 …원정)",
        lead="계약서·세금계산서·견적서·영수증에 숫자 금액과 함께 적는 <b>한글 금액 표기(금 일백일십만원정)</b>를 바로 만들어 복사해요. 금액을 넣으면 부가세·합계도 같이 계산돼요.",
        app_name="한글 금액 표기 변환기", alt_name="CaretVAT 한글 금액",
        app_desc="숫자 금액을 세금계산서·계약서용 한글 금액 표기(금 …원정)로 바꾸는 무료 웹 도구 (CaretVAT)",
        cta=dict(title="1,100,000원 → 금 일백일십만원정으로 바꿔 보기", text="세율 0%(영세율)로 두면 합계 = 넣은 금액이라 금액 자체를 한글로 그대로 바꿔요.",
                 btns=[{"href": "/vat?mode=supply&amt=1100000&rate=0", "label": "한글 금액 변환기 열기 →"},
                       {"href": "/vat", "label": "부가세 계산기 전체"}]),
        body=[
            sec("숫자 금액 → 한글 금액 표기 예시", tbl(
                ["숫자 금액", "한글 금액 표기 (계산기 표시)"],
                [["110,000원", "금 십일만원정 (₩110,000)"],
                 ["1,100,000원", "금 일백일십만원정 (₩1,100,000)"],
                 ["10,000,000원", "금 일천만원정 (₩10,000,000)"],
                 ["11,000,000원", "금 일천일백만원정 (₩11,000,000)"],
                 ["100,000,000원", "금 일억원정 (₩100,000,000)"],
                 ["123,456,789원", "금 일억이천삼백사십오만육천칠백팔십구원정 (₩123,456,789)"]],
                numeric=(0,),
                note="계산기의 '한글 금액'은 결과의 합계 금액을 한글로 적어요. 부가세 없이 금액 자체만 바꾸려면 세율을 0%(영세율)로 두세요.")),
            sec("공급가액 10% 부가세와 함께 보기", tbl(
                ["공급가액", "부가세 (10%)", "합계 (부가세 포함)", "한글 금액 (합계)"],
                [["100,000원", "10,000원", "110,000원", "금 일십일만원정"],
                 ["1,000,000원", "100,000원", "1,100,000원", "금 일백일십만원정"],
                 ["5,000,000원", "500,000원", "5,500,000원", "금 오백오십만원정"],
                 ["10,000,000원", "1,000,000원", "11,000,000원", "금 일천일백만원정"]],
                numeric=(0, 1, 2),
                note="부가세를 붙인 견적서라면 '한글 금액(합계)'를 그대로 복사해 쓰면 돼요.")),
            sec("한글 금액 표기는 어디에 쓰나요", uses([
                ("세금계산서·견적서", "숫자만으로는 바꿔 쓰기 쉽기 때문에 '금 …원정'을 함께 적을 때"),
                ("계약서·합의서", "계약 금액을 한글로 병기해 분쟁을 줄일 때"),
                ("영수증·현금영수증", "받은 금액을 한글로 함께 적을 때"),
                ("환율·외화 표시", "원화 환산 금액을 한글로 적어 둘 때"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>한글 금액 변환기 열기</b>를 누르면 공급가액 1,100,000원·세율 0%로 열려요.",
                "바꾸려는 숫자 금액을 '공급가액' 칸에 넣어요.",
                "'한글 금액 (합계)'에 <b>금 일백일십만원정 (₩1,100,000)</b>처럼 표시돼요.",
                "'복사' 버튼으로 한글 금액을 복사해 문서에 붙여 넣어요.",
            ])),
        ],
        faq=[
            ("숫자 금액을 한글 금액 표기로 어떻게 바꾸나요?",
             "금액을 넣고 세율을 0%(영세율)로 두면 합계가 넣은 금액 그대로라 한글 금액 표기가 금액 자체를 바꾼 결과가 돼요. 부가세를 붙인 견적서라면 합계 금액 기준으로 표기돼요."),
            ("'금 …원정'은 무슨 뜻인가요?",
             "금액을 바꿔 쓸 수 없게 한글로 적고 '원정(…원으로 정한다)'으로 맺는 표기예요. 예: 1,100,000원 → 금 일백일십만원정."),
            ("0원이나 작은 단위는 어떻게 표기되나요?",
             "0원은 '금 영원정'으로 표기하고, 110,000원은 '금 십일만원정', 123,456,789원은 '금 일억이천삼백사십오만육천칠백팔십구원정'처럼 읽는 대로 적어요."),
            ("한글 금액 표기는 어디에 쓰나요?",
             "세금계산서·견적서·계약서·영수증에 '금 일백일십만원정(₩1,100,000)'처럼 숫자를 고칠 수 없게 한글로 함께 적을 때 써요. 버튼을 누르면 복사돼요."),
            ("입력한 금액이 저장되나요?",
             "아니요. 계산은 모두 이 브라우저 안에서 하고 어디에도 보내지 않아요."),
        ],
        related=["/vat", "/vat/reverse", "/vat/table", "/vat/simple", "/margin"],
    ))

    pages.append(dict(
        tool="vat", out="vat/table.html", url="/vat/table", crumb="부가세 빠른 계산표",
        title="부가세 빠른 계산표 — 10만·50만·100만·500만·1,000만원 한눈에 | CaretVAT",
        desc="10만·50만·100만·500만·1,000만원 공급가액별 부가세와 합계, 한글 금액을 표로 정리했습니다. 10만원 → 부가세 10,000원, 합계 110,000원. 무료 부가세 계산기 링크.",
        h1="부가세 빠른 계산표 (10만·50만·100만·500만·1,000만원)",
        lead="자주 쓰는 금액의 부가세와 합계를 표로 먼저 볼까요? <b>공급가액(부가세 별도)</b> 기준으로 부가세 10%와 합계, 한글 금액을 정리했어요.",
        app_name="부가세 빠른 계산표", alt_name="CaretVAT 부가세 계산표",
        app_desc="10만·50만·100만·500만·1,000만원 공급가액별 부가세·합계를 정리한 빠른 계산표 (CaretVAT)",
        cta=dict(title="내 금액으로 바로 계산하기", text="공급가액 100,000원 예시로 계산기가 열려요. 금액만 바꿔 넣으면 돼요.",
                 btns=[{"href": "/vat?tab=one&mode=supply&amt=100000", "label": "부가세 계산기 열기 →"},
                       {"href": "/vat/reverse", "label": "부가세 역산 계산기"}]),
        body=[
            sec("공급가액 기준 부가세·합계 빠른 계산표 (부가세 10%)", tbl(
                ["공급가액 (부가세 별도)", "부가세 (10%)", "합계 (부가세 포함)", "한글 금액 (합계)"],
                [["100,000원 (10만)", "10,000원", "110,000원", "금 일십일만원정"],
                 ["500,000원 (50만)", "50,000원", "550,000원", "금 오십오만원정"],
                 ["1,000,000원 (100만)", "100,000원", "1,100,000원", "금 일백일십만원정"],
                 ["5,000,000원 (500만)", "500,000원", "5,500,000원", "금 오백오십만원정"],
                 ["10,000,000원 (1,000만)", "1,000,000원", "11,000,000원", "금 일천일백만원정"]],
                numeric=(0, 1, 2),
                note="공급가액 × 10% = 부가세, 공급가액 + 부가세 = 합계예요. 원 단위 끝수는 버림(기본) 기준이에요.")),
            sec("합계 금액에서 거꾸로 찾기 (부가세 포함 → 공급가액)", tbl(
                ["합계 금액 (부가세 포함)", "공급가액", "부가세"],
                [["330,000원", "300,000원", "30,000원"],
                 ["660,000원", "600,000원", "60,000원"],
                 ["5,500,000원", "5,000,000원", "500,000원"],
                 ["11,000,000원", "10,000,000원", "1,000,000원"]],
                numeric=(0, 1, 2),
                note="합계만 알 때는 합계 ÷ 1.1로 공급가액을 구해요. 원 단위 끝수 처리를 바꾸려면 부가세 역산 계산기를 쓰세요.")),
            sec("이럴 때 쓰세요", uses([
                ("견적서 금액 확인", "10만·100만·1,000만 원처럼 자주 쓰는 금액을 바로 확인"),
                ("세금계산서 검산", "공급가액에 붙는 부가세와 합계가 맞는지 대조"),
                ("카드 결제·영수증 대조", "합계만 적힌 영수증에서 공급가액과 부가세 찾기"),
                ("한글 금액 병기", "계약서·견적서에 적을 '금 …원정' 표기 확인"),
            ])),
            sec("이렇게 쓰세요", steps([
                "표에서 내 금액과 가까운 줄을 확인해요.",
                "정확한 금액은 위의 <b>부가세 계산기 열기</b>를 눌러 금액을 직접 넣어요.",
                "'결과 복사'로 공급가액·부가세·합계·한글 금액을 한 번에 복사해요.",
                "부가세 포함 금액으로 거꾸로 계산할 때는 '합계 금액(부가세 포함)' 모드로 바꿔요.",
            ])),
        ],
        faq=[
            ("10만원의 부가세는 얼마인가요?",
             "공급가액 100,000원이면 부가세는 10,000원, 합계는 110,000원이에요."),
            ("100만원 공급가액의 부가세와 합계는 얼마인가요?",
             "공급가액 1,000,000원이면 부가세는 100,000원, 합계는 1,100,000원이에요. 한글 금액은 금 일백일십만원정이에요."),
            ("500만원·1,000만원의 부가세는 얼마인가요?",
             "500만원은 부가세 500,000원·합계 5,500,000원, 1,000만원은 부가세 1,000,000원·합계 11,000,000원이에요."),
            ("합계 금액에서 부가세를 빼려면 어떻게 하나요?",
             "부가세 역산 계산기를 열고 '합계 금액(부가세 포함)' 모드로 금액을 넣으세요. 합계 ÷ 1.1로 공급가액을 구하고 부가세는 합계 − 공급가액으로 계산해요."),
            ("세율이 0%인 품목도 있나요?",
             "네. 영세율 품목은 계산기의 세율을 0%(영세율)로 바꾸면 부가세 0원, 합계 = 공급가액으로 계산돼요."),
        ],
        related=["/vat", "/vat/reverse", "/vat/hangul", "/vat/simple", "/margin", "/box"],
    ))

    # ============================================================ CaretMargin(/margin)
    pages.append(dict(
        tool="margin", out="margin/smartstore.html", url="/margin/smartstore", crumb="스마트스토어 마진 계산기",
        title="스마트스토어 마진 계산기 — 판매·결제 수수료·택배비 빼고 순이익 | CaretMargin",
        desc="스마트스토어 판매수수료 2.73%(마케팅 링크 0.91%)·브랜드스토어 3.64%, 결제수수료 1.77~3.30%, 택배비·포장비를 빼고 한 개당 순이익과 마진율을 계산합니다. 무료, 설치 없음.",
        h1="스마트스토어 마진 계산기",
        lead="판매가·원가·택배비·포장비만 넣으면 스마트스토어 판매수수료(2.73%, 마케팅 링크 0.91%), 네이버페이 결제수수료, 부가세를 빼고 <b>한 개 팔 때 실제로 남는 돈</b>과 마진율을 보여 줘요.",
        app_name="스마트스토어 마진 계산기", alt_name="CaretMargin 스마트스토어",
        app_desc="스마트스토어 판매수수료·결제수수료·택배비·포장비를 빼고 한 개당 순이익과 마진율을 계산하는 무료 웹 계산기 (CaretMargin)",
        cta=dict(title="스마트스토어 조건으로 바로 계산하기", text="판매가 19,900원 · 원가 8,000원 · 택배 3,200원 · 포장 450원 예시가 미리 들어가요.",
                 btns=[{"href": "/margin?c=ss&ss_type=ss&ss_in=n&ss_pay=1.77&ss_sale=2.73&ss_payr=1.77&price=19900&cship=0&cost=8000&ship=3200&pack=450&ad=0&etc=0&goal=25&fixm=0&qty=100&etc_vat=1&vat=0",
                        "label": "스마트스토어 마진 계산기 열기 →"},
                       {"href": "/margin", "label": "마진 계산기 전체"}]),
        body=[
            sec("예시 결과 — 한 개 팔면 남는 돈", tbl(
                ["항목", "금액"],
                [["판매가", "19,900원"],
                 ["판매수수료 2.73% + 결제수수료 1.77% (부가세 포함)", "− 985원"],
                 ["원가", "− 8,000원"],
                 ["택배비", "− 3,200원"],
                 ["포장비", "− 450원"],
                 ["<b>한 개당 순이익</b>", "<b>7,265원</b>"],
                 ["<b>마진율</b>", "<b>36.5%</b>"]],
                numeric=(1,),
                note="정산 받는 돈 18,915원 · 손익분기 판매가 12,260원 · 목표 25% 판매가 16,640원 · 월 100개 팔면 726,495원 · 원가율 40.2%")),
            sec("스토어·유입별 수수료 비교 (판매가 19,900원, 결제수수료 1.77%)", tbl(
                ["스토어·유입", "판매수수료", "수수료 합계 (부가세 포함)", "순이익", "마진율"],
                [["스마트스토어 (네이버 안에서)", "2.73%", "985원", "7,265원", "36.5%"],
                 ["스마트스토어 (마케팅 링크)", "0.91%", "587원", "7,663원", "38.5%"],
                 ["브랜드스토어 (네이버 안에서)", "3.64%", "1,184원", "7,066원", "35.5%"]],
                numeric=(2, 3, 4),
                note="판매수수료는 2025년 6월부터 스마트스토어 2.73%(마케팅 링크 0.91%), 브랜드스토어 3.64%(마케팅 링크 1.82%)예요. 결제수수료는 카드 기준 연 매출 구간에 따라 1.77%~3.30%(2025년 10월 기준)이고, 모든 수수료에는 부가세 10%가 더해집니다.")),
            sec("수수료·부가세 반영 기준", (
                "<p>판매수수료는 상품가에, 결제수수료는 배송비까지 포함한 결제금액에 붙여요. 계산기에 공개 요율을 기본값으로 넣어 두었고, 내 계약 요율이 다르면 칸에서 바로 고칠 수 있어요.</p>"
                "<p>일반과세자라면 '부가세 반영'을 켜세요. 판매가에 들어 있는 부가세(판매가의 11분의 1)를 낼 몫으로 빼 주고, 원가·포장비·택배비·수수료에 들어 있는 부가세는 돌려받는 것으로 계산해요. 같은 예시(판매가 19,900원 · 원가 8,000원 · 택배 3,200원 · 포장 450원)에서 부가세를 반영하면 순이익 6,605원, 마진율 33.2%가 돼요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("상품 가격 정할 때", "판매가를 바꿔 가며 남는 돈이 가장 큰 가격 찾기"),
                ("마케팅 링크 수수료 확인", "유입 경로에 따라 0.91%와 2.73% 차이가 얼마인지 비교"),
                ("부가세 반영 후 순이익", "일반과세자 기준 실제 남는 돈 확인"),
                ("월 매출 계획", "월 판매 수량을 넣어 월 순이익 계산"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>스마트스토어 마진 계산기 열기</b>를 누르면 스마트스토어 조건과 예시 값이 들어간 계산기가 열려요.",
                "스토어(스마트스토어·브랜드스토어), 유입(네이버 안·마케팅 링크), 결제수수료 구간을 고르면 요율이 자동으로 바뀌어요.",
                "판매가·원가·실제 택배비·포장비를 넣어요. 포장비를 모르면 박스 계산기로 먼저 찾아보세요.",
                "오른쪽에 한 개당 순이익·마진율·손익분기 판매가·목표 마진 판매가가 바로 나와요. '링크 복사'로 같은 계산을 보낼 수 있어요.",
            ])),
        ],
        faq=[
            ("스마트스토어 수수료는 어떻게 계산하나요?",
             "2025년 6월부터 스마트스토어는 판매수수료 2.73%(마케팅 링크로 들어온 주문은 0.91%), 브랜드스토어는 3.64%(1.82%)가 붙고, 여기에 네이버페이 결제수수료가 따로 붙습니다. 결제수수료는 카드 기준으로 연 매출 구간에 따라 1.77%~3.30%(2025년 10월 기준)이고, 모든 수수료에는 부가세 10%가 더해집니다. 계산기는 이 값을 기본으로 넣어 두었고, 칸에서 바로 고칠 수 있어요."),
            ("판매가 19,900원이면 스마트스토어에서 얼마가 남나요?",
             "원가 8,000원, 택배비 3,200원, 포장비 450원, 판매수수료 2.73%, 결제수수료 1.77% 기준이면 수수료 985원을 빼고 한 개당 순이익 7,265원(마진율 36.5%)이 남아요. 마케팅 링크(0.91%)로 들어온 주문이면 7,663원(38.5%)이에요."),
            ("부가세 반영은 무엇인가요?",
             "일반과세자라면 판매가에 들어 있는 부가세(판매가의 11분의 1)를 나중에 내고, 원가·포장비·택배비·수수료에 들어 있는 부가세는 돌려받습니다. 이 둘의 차이를 순이익에서 빼서 실제로 남는 돈에 가깝게 보여 줍니다. 간이과세자나 면세 상품이면 꺼 두세요."),
            ("정산 금액과 차이가 나는 이유는 무엇인가요?",
             "쿠폰·할인 분담, 반품·교환 비용, 포인트 적립, 결제수단 비율 같은 값은 주문마다 달라 이 계산기에 넣지 않았습니다. 실제 정산서와 비교해 차이가 크면 광고비나 기타 비용 칸에 평균값을 넣어 맞춰 보세요."),
            ("입력한 값이 서버에 저장되나요?",
             "아니요. 계산은 모두 브라우저 안에서 하고, 원가나 판매가 같은 값은 어디에도 보내지 않습니다. '링크 복사'를 누를 때만 입력값이 주소에 담겨, 그 주소를 받은 사람이 같은 계산을 다시 볼 수 있어요."),
        ],
        related=["/margin", "/margin/coupang", "/margin/target", "/vat/reverse", "/box"],
    ))

    pages.append(dict(
        tool="margin", out="margin/coupang.html", url="/margin/coupang", crumb="쿠팡 수수료 마진 계산기",
        title="쿠팡 수수료 마진 계산기 — 카테고리 요율 4~10.9%로 순이익 계산 | CaretMargin",
        desc="쿠팡 판매수수료(카테고리별 4~10.9%, 대부분 10.8%)와 배송비 수수료 3%, 부가세 10%를 빼고 한 개당 순이익과 마진율을 계산합니다. 판매가 19,900원 기준 예시 포함. 무료.",
        h1="쿠팡 수수료 마진 계산기",
        lead="쿠팡 마켓플레이스 카테고리별 판매수수료(대부분 10.8%)와 배송비 수수료(3%), 부가세 10%를 빼고 <b>한 개당 순이익</b>과 마진율을 계산해요. 같은 상품을 스마트스토어와 나란히 비교할 수도 있어요.",
        app_name="쿠팡 수수료 마진 계산기", alt_name="CaretMargin 쿠팡",
        app_desc="쿠팡 카테고리별 판매수수료·배송비 수수료·부가세를 빼고 한 개당 순이익과 마진율을 계산하는 무료 웹 계산기 (CaretMargin)",
        cta=dict(title="쿠팡 조건으로 바로 계산하기", text="카테고리 10.8% · 판매가 19,900원 · 원가 8,000원 · 택배 3,200원 · 포장 450원 예시가 미리 들어가요.",
                 btns=[{"href": "/margin?c=cp&cp_cat=10.8&cp_rate=10.8&cp_ship=3&price=19900&cship=0&cost=8000&ship=3200&pack=450&ad=0&etc=0&goal=25&fixm=0&qty=100&etc_vat=1&vat=0",
                        "label": "쿠팡 마진 계산기 열기 →"},
                       {"href": "/margin", "label": "마진 계산기 전체"}]),
        body=[
            sec("카테고리 요율별 판매수수료 (판매가 19,900원 · 배송비 수수료 0원)", tbl(
                ["판매수수료", "수수료 (부가세 포함)", "예시 카테고리"],
                [["10.8%", "2,364원", "대부분 카테고리"],
                 ["10.9%", "2,386원", "일부 식품·잡화"],
                 ["7.8%", "1,707원", "가전·디지털 일부"],
                 ["6.4%", "1,401원", "컴퓨터·카메라 일부"],
                 ["5%", "1,095원", "게임기·일부 가전"],
                 ["4%", "876원", "상품권·일부"]],
                numeric=(0, 1),
                note="쿠팡 마켓플레이스 수수료는 카테고리마다 약 4%~10.9%이고 많은 카테고리가 10.8%예요. 수수료에도 부가세 10%가 붙어요. 정확한 요율은 쿠팡 윙의 판매수수료 안내에서 확인해 칸에 넣어 주세요.")),
            sec("예시 결과 — 카테고리 10.8%로 계산", tbl(
                ["항목", "금액"],
                [["판매가", "19,900원"],
                 ["쿠팡 판매수수료 10.8% + 배송비 수수료 3% (부가세 포함)", "− 2,364원"],
                 ["원가", "− 8,000원"],
                 ["택배비", "− 3,200원"],
                 ["포장비", "− 450원"],
                 ["<b>한 개당 순이익</b>", "<b>5,886원</b>"],
                 ["<b>마진율</b>", "<b>29.6%</b>"]],
                numeric=(1,),
                note="정산 받는 돈 17,536원 · 손익분기 판매가 13,230원 · 목표 25% 판매가 18,460원 · 월 100개 팔면 588,588원. 같은 조건의 스마트스토어(판매 2.73% + 결제 1.77%)는 순이익 7,265원(36.5%)이에요.")),
            sec("수수료·부가세 계산 기준", (
                "<p>쿠팡 수수료는 판매가에 붙는 판매수수료와 배송비에 붙는 배송비 수수료로 나뉘어요. 계산기에는 배송비 수수료 기본값이 3%로 들어 있고, 부가세 10%는 계산할 때 더해요.</p>"
                "<p>월 서버이용료처럼 고정으로 나가는 비용은 '월 고정비'와 '월 판매 수량'에 넣으면 1개당 비용으로 나눠 반영돼요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("쿠팡 상품 가격 정할 때", "카테고리 요율을 넣어 한 개당 순이익 확인"),
                ("쿠팡 vs 스마트스토어 비교", "같은 판매가·원가로 채널별 순이익을 나란히 비교"),
                ("배송비 수수료 반영", "고객이 내는 배송비에 붙는 3% 수수료까지 계산"),
                ("서버이용료 포함", "월 고정비를 판매 수량으로 나눠 1개당 비용에 반영"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>쿠팡 마진 계산기 열기</b>를 누르면 쿠팡 조건과 예시 값이 들어간 계산기가 열려요.",
                "'카테고리'에서 내 상품과 가까운 요율을 고르거나, 쿠팡 윙에서 확인한 요율을 '판매수수료' 칸에 직접 넣어요.",
                "판매가·원가·실제 택배비·포장비를 넣고, 필요하면 '월 고정비'에 서버이용료를 넣어요.",
                "오른쪽에 한 개당 순이익·마진율과 채널별 비교가 나와요.",
            ])),
        ],
        faq=[
            ("쿠팡 수수료는 몇 %로 잡으면 되나요?",
             "쿠팡 마켓플레이스는 카테고리마다 약 4%~10.9%이고 많은 카테고리가 10.8%입니다. 수수료에도 부가세 10%가 붙어요. 내 상품의 정확한 요율은 쿠팡 윙의 판매수수료 안내에서 확인해 칸에 넣어 주세요. 배송비에 붙는 수수료와 월 서버이용료도 따로 넣을 수 있습니다."),
            ("판매가 19,900원이면 쿠팡에서 얼마가 남나요?",
             "원가 8,000원, 택배비 3,200원, 포장비 450원, 카테고리 10.8% 기준이면 수수료 2,364원을 빼고 한 개당 순이익 5,886원(마진율 29.6%)이 남아요. 가전·디지털 일부(7.8%)라면 순이익 6,543원(32.9%)이에요."),
            ("배송비에도 수수료가 붙나요?",
             "계산기에는 배송비 수수료 기본값이 3%로 들어 있어요. 고객이 내는 배송비에 붙는 수수료까지 계산에 넣고, 실제 요율은 쿠팡 윙 안내에서 확인해 고쳐 주세요."),
            ("쿠팡과 스마트스토어 중 어디가 더 남나요?",
             "상품·요율에 따라 달라요. 계산기 아래의 '같은 조건, 채널별 한 개당 순이익'에서 스마트스토어·쿠팡·직접 입력을 나란히 비교할 수 있어요. 판매가 19,900원·원가 8,000원 예시에서는 스마트스토어 7,265원, 쿠팡(10.8%) 5,886원이에요."),
            ("월 서버이용료 같은 고정비도 넣을 수 있나요?",
             "네. '월 고정비'에 금액을, '월 판매 수량'에 개수를 넣으면 1개당 비용으로 나눠 순이익에 반영돼요."),
        ],
        related=["/margin", "/margin/smartstore", "/margin/target", "/vat/reverse", "/box"],
    ))

    pages.append(dict(
        tool="margin", out="margin/target.html", url="/margin/target", crumb="목표 마진율 판매가 계산기",
        title="목표 마진율 판매가 계산기 — 손익분기 최저가·목표 판매가 한 번에 | CaretMargin",
        desc="원가·택배비·포장비·수수료를 모두 빼고 목표 마진율이 남는 판매가와 손해 보지 않는 손익분기 판매가를 계산합니다. 스마트스토어·쿠팡 수수료 자동 반영. 무료.",
        h1="목표 마진율 판매가·손익분기 계산기",
        lead="팔고 싶은 가격이 아니라 <b>남기고 싶은 마진율</b>을 먼저 정해 보세요. 원가·택배비·포장비·수수료를 모두 빼고 목표 마진율이 남으려면 판매가를 얼마로 정해야 하는지, 손해 보지 않는 최저 판매가(손익분기)는 얼마인지 계산해요.",
        app_name="목표 마진율 판매가 계산기", alt_name="CaretMargin 목표 마진",
        app_desc="목표 마진율이 남는 판매가와 손익분기 최저가를 계산하는 무료 웹 계산기 (CaretMargin)",
        cta=dict(title="목표 마진율로 판매가 계산하기", text="스마트스토어 · 판매가 12,000원 · 원가 6,000원 · 택배 3,200원 · 포장 450원 · 목표 마진율 20% 예시가 미리 들어가요.",
                 btns=[{"href": "/margin?c=ss&ss_type=ss&ss_in=n&ss_pay=1.77&ss_sale=2.73&ss_payr=1.77&price=12000&cship=0&cost=6000&ship=3200&pack=450&ad=0&etc=0&goal=20&fixm=0&qty=100&etc_vat=1&vat=0",
                        "label": "목표 마진 판매가 계산기 열기 →"},
                       {"href": "/margin", "label": "마진 계산기 전체"}]),
        body=[
            sec("예시 — 원가 6,000원 · 택배 3,200원 · 포장 450원 · 스마트스토어(2.73%+1.77%)", tbl(
                ["구분", "결과"],
                [["지금 판매가 12,000원", "순이익 1,756원 · 마진율 14.6%"],
                 ["<b>손익분기 판매가</b> (이 아래면 손해)", "<b>10,160원</b>"],
                 ["목표 마진율 20% 판매가", "12,860원"],
                 ["목표 마진율 25% 판매가", "13,780원"],
                 ["판매가 15,000원으로 팔면", "순이익 4,608원 · 마진율 30.7%"]],
                note="계산기는 판매가를 바꿔 가며 목표 마진율을 충족하는 최저 판매가를 찾아 10원 단위로 올림해 보여 줘요. 목표 마진율 20%인데 12,000원에 팔면 목표에 못 미쳐 12,860원이 필요하다는 뜻이에요.")),
            sec("부가세를 반영하면 판매가가 올라가요", tbl(
                ["조건 (판매가 19,900원 · 원가 8,000원 · 택배 3,200원 · 포장 450원)", "목표 25% 판매가", "손익분기 판매가"],
                [["부가세 미반영", "16,640원", "12,260원"],
                 ["부가세 반영 (일반과세자)", "17,250원", "12,260원"]],
                numeric=(1, 2),
                note="일반과세자는 판매가에 들어 있는 부가세(판매가의 11분의 1)를 낼 몫으로 빼야 해서, 같은 마진을 남기려면 판매가를 더 높게 잡아야 해요. 간이과세자나 면세 상품이면 꺼 두세요.")),
            sec("계산 방법", (
                "<p>판매가를 정하면 원가·택배비·포장비·광고비(%)·기타 비용과 수수료(판매가 기준)를 빼고 순이익과 마진율을 구해요. "
                "그다음 판매가를 조금씩 올려 가며 <b>목표 마진율을 처음 넘는 가격</b>을 찾아요.</p>"
                "<p><b>손익분기 판매가</b>는 순이익이 0을 넘는 첫 판매가예요. 쿠폰·할인을 걸 때 이 아래로 내리면 팔수록 손해예요.</p>"
                "<p>광고비는 '판매가의 %'로 넣으면 판매가에 비례해 빠지고, 월 고정비는 월 판매 수량으로 나눠 1개당 비용에 더해져요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("신상품 가격 책정", "원가와 비용을 넣고 목표 마진율에 맞는 판매가 찾기"),
                ("최저 판매가 정하기", "손익분기 판매가로 쿠폰·할인 하한선 잡기"),
                ("목표 마진율 비교", "목표를 20%·25%로 바꿔 가며 판매가 차이 확인"),
                ("부가세 반영 재조정", "일반과세자 기준으로 판매가 다시 잡기"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>목표 마진 판매가 계산기 열기</b>를 누르면 예시 값이 들어간 계산기가 열려요.",
                "판매 채널(스마트스토어·쿠팡·직접 입력)과 원가·택배비·포장비를 넣어요.",
                "'목표 마진율'에 남기고 싶은 마진율(%)을 넣어요. 기본값은 25%예요.",
                "오른쪽 '손익분기 판매가'와 '목표 N% 판매가'를 확인하고, 부가세 반영이 필요하면 체크해요.",
            ])),
        ],
        faq=[
            ("목표 마진율을 넣으면 무엇을 알려 주나요?",
             "원가·포장비·택배비·수수료·광고비를 모두 빼고도 목표한 마진율이 남으려면 판매가를 얼마로 정해야 하는지 계산해 줍니다. 손해가 나지 않는 최저 판매가(손익분기 판매가)도 함께 보여 줘요."),
            ("손익분기 판매가란 무엇인가요?",
             "한 개를 팔았을 때 받는 돈과 나가는 돈이 같아지는 판매가예요. 순이익이 0을 넘는 첫 판매가라서, 이 아래로 값을 내리면 팔수록 손해라서 쿠폰·할인 하한선으로 쓰면 좋아요."),
            ("부가세 반영은 무엇인가요?",
             "일반과세자라면 판매가에 들어 있는 부가세(판매가의 11분의 1)를 나중에 내고, 원가·포장비·택배비·수수료에 들어 있는 부가세는 돌려받습니다. 이 둘의 차이를 순이익에서 빼서 실제로 남는 돈에 가깝게 보여 줍니다. 간이과세자나 면세 상품이면 꺼 두세요."),
            ("쿠팡이나 브랜드스토어로도 계산되나요?",
             "네. 판매 채널에서 쿠팡을 고르면 카테고리별 판매수수료와 배송비 수수료가, 스마트스토어에서는 스토어(스마트스토어·브랜드스토어)와 유입(네이버 안·마케팅 링크)에 맞는 요율이 자동으로 들어가요."),
            ("광고비와 월 고정비도 반영되나요?",
             "광고비는 '판매가의 %'로 넣으면 판매가에 비례해 빠지고, 월 고정비는 월 판매 수량으로 나눠 1개당 비용으로 더해져 목표 판매가와 손익분기에 모두 반영돼요."),
        ],
        related=["/margin", "/margin/smartstore", "/margin/coupang", "/vat/reverse", "/box"],
    ))

    # ============================================================ CaretMask(/mask)
    pages.append(dict(
        tool="mask", out="mask/rrn.html", url="/mask/rrn", crumb="주민등록번호 뒷자리 가리기",
        title="주민등록번호 뒷자리 가리기 — 신분증 사본 자동 마스킹 | CaretMask",
        desc="신분증·주민등록등본·가족관계증명서 사본에서 주민등록번호 뒷자리 7자리를 자동으로 찾아 검은 박스로 가립니다. 뒷자리 7자리·성별 숫자만·13자리 전체 선택. 사진은 서버에 올리지 않음. 무료.",
        h1="주민등록번호 뒷자리 가리기",
        lead="은행·관공서·회사에 낼 신분증 사본에서 <b>주민등록번호 뒷자리 7자리</b>를 자동으로 찾아 검은 박스로 가려요. 글자 인식도 브라우저 안에서 돌아서 사진이 서버로 올라가지 않아요.",
        safe="업로드 없음 · 기기 안에서 처리 · 무료 · 설치 없음",
        app_name="주민등록번호 뒷자리 가리기", alt_name="CaretMask 주민번호 마스킹",
        app_desc="신분증 사본의 주민등록번호 뒷자리를 자동으로 찾아 가리는 무료 웹 도구 (CaretMask)",
        cta=dict(title="신분증 견본으로 먼저 해 보기", text="견본 신분증이 열리고, '자동으로 찾아 가리기'를 누르면 뒷자리 7자리가 가려져요. 내 사진은 '다른 파일'에서 고르세요.",
                 btns=[{"href": "/mask?only=rrn&rrnmode=back&demo=1", "label": "신분증 견본으로 체험하기 →"},
                       {"href": "/mask", "label": "내 파일로 가리기"}]),
        body=[
            sec("가리기 방식 세 가지", tbl(
                ["방식", "가려지는 부분", "남는 부분", "쓰는 경우"],
                [["뒷자리 7자리 가리기 (기본)", "성별 숫자부터 끝까지 뒷자리 7자리", "앞 6자리 생년월일", "은행·관공서 제출 사본"],
                 ["성별 숫자만 남기기", "성별 숫자 뒤 6자리", "앞 6자리 + 성별 숫자", "성별 확인이 필요한 제출처"],
                 ["13자리 전체", "주민등록번호 13자리 전체", "번호 없음", "번호가 필요 없는 경우"]],
                note="제출처가 어디까지 가려도 되는지 안내를 먼저 확인하세요. 자동 찾기는 인쇄된 숫자를 대부분 찾지만 흐리거나 기운 사진, 손글씨는 놓칠 수 있어요. 자동으로 가린 뒤 화면을 꼭 확인하고 빠진 곳은 직접 끌어서 가려 주세요.")),
            sec("가리기·저장 흐름", (
                "<p>사진(JPG·PNG·WEBP)이나 PDF를 열고 <b>자동으로 찾아 가리기</b>를 누르면 주민등록번호를 찾아 검은 박스를 씌워요. "
                "노란 점선이 자동으로 가린 곳이고, 잘못 가린 곳은 '되돌리기'로 취소할 수 있어요.</p>"
                "<p>저장은 <b>PNG·JPG·PDF</b>나 '이미지 복사'(카톡·메일에 붙여 넣기)로 해요. 저장할 때 그림을 새로 만들기 때문에 원본 글자와 촬영 위치·기기 정보(EXIF)가 남지 않아요. 여러 쪽 PDF는 쪽마다 가린 뒤 한 번에 PDF로 저장해요(최대 30쪽).</p>")),
            sec("이럴 때 쓰세요", uses([
                ("은행·대출 신분증 사본", "뒷자리를 가린 사본을 제출할 때"),
                ("회사 입사 서류", "인사팀에 신분증 사본을 보낼 때"),
                ("부동산·전월세 계약", "중개사·집주인에게 신분증을 보낼 때"),
                ("가족관계증명서·주민등록등본", "주민등록번호가 찍힌 서류를 가려서 보낼 때"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>신분증 견본으로 체험하기</b>를 누르면 견본 신분증이 열려요. 내 파일은 '다른 파일'이나 '파일 고르기'로 골라요.",
                "자동으로 찾기 목록에서 '주민등록번호·외국인등록번호'만 켜고, 아래에서 가리기 방식을 골라요(기본: 뒷자리 7자리).",
                "'자동으로 찾아 가리기'를 누르고 화면에서 빠진 곳이 없는지 확인해요. 빠진 곳은 손가락·마우스로 끌어서 직접 가려요.",
                "PNG·JPG·PDF로 저장하거나 '이미지 복사'로 바로 붙여 넣어 보내요.",
            ])),
        ],
        faq=[
            ("주민등록번호 뒷자리만 가릴 수 있나요?",
             "네. 자동 찾기에서 '뒷자리 7자리', '성별 숫자만 남기기', '13자리 전체' 중 고를 수 있어요. 은행·관공서에 낼 신분증 사본은 보통 뒷자리를 가려 제출합니다(제출처 안내를 먼저 확인하세요)."),
            ("사진이나 서류가 서버로 올라가나요?",
             "아니요. 파일은 브라우저 안에서만 열고 가리고 저장합니다. 글자 자동 찾기도 이 컴퓨터(휴대폰)에서 직접 돌아가요. 처음 자동 찾기를 쓸 때 글자 인식 데이터(약 7MB)를 caretsoft.co.kr에서 한 번 받아 두지만, 내 사진은 어디로도 보내지 않습니다."),
            ("자동으로 다 찾아 주나요?",
             "인쇄된 숫자는 대부분 찾지만, 사진이 흐리거나 기울었거나 손글씨면 놓칠 수 있습니다. 자동 찾기 뒤에 꼭 화면을 확인하고, 빠진 곳은 손가락이나 마우스로 끌어서 직접 가려 주세요."),
            ("모자이크와 검은 박스 중 무엇이 안전한가요?",
             "숫자·글자는 검은 박스(또는 흰 박스)를 권합니다. 모자이크는 큰 블록으로 거칠게 만들지만, 글자 수가 적으면 추측될 여지가 남아요. 저장할 때 원본 글자는 지워지고 그림으로 다시 만들어지므로, 가린 부분을 복사하거나 되돌릴 수 없습니다."),
            ("사진 속 위치 정보도 지워지나요?",
             "네. 저장할 때 그림을 새로 만들기 때문에 촬영 위치·기기 정보(EXIF)가 함께 지워집니다."),
        ],
        related=["/mask", "/mask/account", "/mask/watermark", "/vat/reverse", "/qr"],
    ))

    pages.append(dict(
        tool="mask", out="mask/account.html", url="/mask/account", crumb="통장사본 계좌번호 가리기",
        title="통장사본 계좌번호 가리기 — 계좌번호 자동 마스킹, 업로드 없음 | CaretMask",
        desc="통장 사본 사진에서 계좌번호를 자동으로 찾아 검은 박스로 가립니다. 하이픈이 있는 계좌번호와 10~14자리 연속 숫자 모두 인식. 사진은 기기 안에서만 처리. 무료, 설치 없음.",
        h1="통장사본 계좌번호 가리기",
        lead="통장 사본을 제출할 때 계좌번호 전체를 보여 줄 필요가 없을 때가 있어요. <b>'계좌번호'만 켜고</b> 자동으로 찾아 가리면 필요한 부분만 남기고 안전하게 보낼 수 있어요.",
        safe="업로드 없음 · 기기 안에서 처리 · 무료 · 설치 없음",
        app_name="통장사본 계좌번호 가리기", alt_name="CaretMask 계좌번호 마스킹",
        app_desc="통장 사본의 계좌번호를 자동으로 찾아 가리는 무료 웹 도구 (CaretMask)",
        cta=dict(title="견본으로 계좌번호 가리기 해 보기", text="견본 신분증이 열려요. '계좌번호'만 켜진 상태라 계좌번호 모양의 숫자만 찾아 가려요.",
                 btns=[{"href": "/mask?only=acc&demo=1", "label": "견본으로 체험하기 →"},
                       {"href": "/mask", "label": "내 파일로 가리기"}]),
        body=[
            sec("계좌번호로 찾는 모양", tbl(
                ["찾는 것", "모양", "예"],
                [["하이픈이 있는 계좌번호", "2~6자리 - 2~6자리 - 2~8자리 (뒤에 - 1~6자리 추가 가능)", "110-123-456789, 123-45-678901"],
                 ["하이픈 없는 계좌번호", "10~14자리 연속 숫자", "110123456789"]],
                note="은행마다 계좌번호 자리 수가 달라요. '계좌번호'만 켜면 다른 개인정보는 그대로 두고 계좌번호만 찾아요.")),
            sec("무엇이 가려지고 무엇이 남나요", (
                "<p>계좌번호는 검은 박스(또는 흰 박스)로 완전히 덮여요. 가린 부분은 그림으로 다시 만들어지므로 원본 글자를 복사하거나 되돌릴 수 없어요.</p>"
                "<p>예금주 이름은 자동으로 찾지 않아요. 이름도 가려야 하면 화면에서 손가락·마우스로 직접 끌어 상자를 그리세요. 그린 상자는 끌어서 옮기거나 지울 수 있고, '되돌리기'로 취소할 수 있어요.</p>"
                "<p>모자이크보다 검은 박스를 기본으로 쓰는 이유는, 글자 수가 적은 숫자는 거친 모자이크로도 추측될 여지가 남기 때문이에요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("급여·용역비 지급 요청", "계좌번호 일부를 가리고 입금 계좌를 알려 줄 때"),
                ("거래처 등록 서류", "사업자 서류와 함께 통장 사본을 보낼 때"),
                ("청약·지원금 신청", "온라인 접수에 통장 사본 사진을 올릴 때"),
                ("중고거래·공동구매 정산", "통장 사본을 인증 자료로 보낼 때"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>견본으로 체험하기</b>를 누르면 견본이 열려요. 내 통장 사본은 '파일 고르기'나 '다른 파일'로 골라요.",
                "자동으로 찾기에서 '계좌번호'만 켜져 있어요. 필요 없으면 다른 항목도 켜거나 끌 수 있어요.",
                "'자동으로 찾아 가리기'를 누르고 화면에서 빠진 곳을 확인해요. 예금주 이름 등은 직접 끌어서 가려요.",
                "PNG·JPG·PDF로 저장하거나 '이미지 복사'로 붙여 넣어요.",
            ])),
        ],
        faq=[
            ("계좌번호가 하이픈 없이 있어도 가려지나요?",
             "네. 하이픈이 있는 계좌번호 모양과 10~14자리 연속 숫자 모두 계좌번호로 찾아요. 잘못 가려진 곳이 있으면 '되돌리기'로 취소할 수 있어요."),
            ("예금주 이름도 자동으로 가려지나요?",
             "아니요. 자동 찾기는 계좌번호만 찾아요. 예금주 이름 등 다른 곳도 가려야 하면 화면에서 손가락이나 마우스로 직접 끌어 상자를 그려요."),
            ("여러 장이나 PDF 통장사본도 되나요?",
             "네. 여러 쪽 PDF도 쪽마다 가린 뒤 한 번에 PDF로 저장합니다. 저장한 PDF는 쪽마다 그림으로 만들어져 가린 글자가 남지 않아요(최대 30쪽)."),
            ("사진이나 서류가 서버로 올라가나요?",
             "아니요. 파일은 브라우저 안에서만 열고 가리고 저장합니다. 글자 자동 찾기도 이 기기에서 직접 돌아가고, 내 사진은 어디로도 보내지 않아요."),
            ("저장은 어떤 형식으로 하나요?",
             "PNG, JPG, PDF로 저장할 수 있고, '이미지 복사'로 카톡·메일 창에 바로 붙여 넣을 수도 있어요. 저장할 때 그림을 새로 만들어 원본 글자와 EXIF(촬영 위치·기기 정보)가 남지 않아요."),
        ],
        related=["/mask", "/mask/rrn", "/mask/watermark", "/vat/reverse", "/margin"],
    ))

    pages.append(dict(
        tool="mask", out="mask/watermark.html", url="/mask/watermark", crumb="제출용 워터마크 넣기",
        title="신분증 사본 제출용 워터마크 넣기 — 용도·날짜 문구 겹치기 | CaretMask",
        desc="신분증·통장 사본에 '○○은행 제출용 2026.12.27'처럼 용도와 날짜 문구를 겹쳐 넣어 저장합니다. 문구·크기·진하기 조절, 사진은 기기 안에서만 처리. 무료.",
        h1="신분증 사본 제출용 워터마크",
        lead="신분증·통장 사본에 <b>'○○은행 대출 제출용 2026.12.27'</b>처럼 용도와 날짜를 겹쳐 두면, 사본이 다른 곳에 쓰이는 것(명의 도용)을 막는 데 도움이 돼요. 문구·크기·진하기를 바꿀 수 있어요.",
        safe="업로드 없음 · 기기 안에서 처리 · 무료 · 설치 없음",
        app_name="제출용 워터마크", alt_name="CaretMask 제출용 문구",
        app_desc="신분증·통장 사본에 용도와 날짜 문구를 겹쳐 넣는 무료 웹 도구 (CaretMask)",
        cta=dict(title="견본에 '은행 대출 제출용' 문구 겹쳐 보기", text="견본이 열리고 문구 칸에 '은행 대출 제출용'이 들어가 있어요. 날짜는 오늘 날짜가 자동으로 붙어요.",
                 btns=[{"href": "/mask?wm=1&wtext=%EC%9D%80%ED%96%89%20%EB%8C%80%EC%B6%9C%20%EC%A0%9C%EC%B6%9C%EC%9A%A9&demo=1",
                        "label": "견본으로 체험하기 →"},
                       {"href": "/mask", "label": "내 파일로 넣기"}]),
        body=[
            sec("문구를 넣으면 이렇게 찍혀요 (2026년 12월 27일 기준)", tbl(
                ["입력한 문구", "사본에 찍히는 글자"],
                [["비워 두면", "제출용  2026.12.27"],
                 ["은행 대출 제출용", "은행 대출 제출용  2026.12.27"],
                 ["회사 입사 서류용", "회사 입사 서류용  2026.12.27"]],
                note="날짜는 오늘 날짜가 자동으로 붙어요. 문구와 날짜 사이는 두 칸 띄어 쓰고, 사본 가운데를 중심으로 대각선으로 반복해서 겹쳐요.")),
            sec("바꿀 수 있는 것", tbl(
                ["설정", "범위", "기본값"],
                [["문구", "최대 40자 (예: OO은행 대출 제출용)", "제출용"],
                 ["크기", "2~9 (짧은 쪽 길이의 %)", "4"],
                 ["진하기", "10~60%", "28%"]],
                note="문구는 사본 위에 반투명하게 겹쳐요. 가린 부분 위에도 문구가 겹쳐 저장돼요. 저장 전에 화면을 한 번 더 확인하세요.")),
            sec("'제출용' 문구는 왜 넣나요", (
                "<p>신분증·통장 사본에 '○○은행 제출용 2026.12.27'처럼 <b>용도와 날짜</b>를 겹쳐 두면, 사본이 다른 곳에 쓰이는 것(명의 도용)을 막는 데 도움이 돼요. "
                "받는 기관에서도 이 사본이 어디에 왜 제출됐는지 알 수 있어요.</p>"
                "<p>'자동으로 찾아 가리기'와 함께 켜면, 주민번호·계좌번호를 가린 위에 문구가 함께 겹쳐 저장돼요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("은행 대출·계좌 개설", "'○○은행 대출 제출용' 문구를 넣어 제출"),
                ("회사 입사·계약 서류", "용도와 제출일을 남겨 다시 쓰이지 않게"),
                ("부동산·전월세 계약", "중개사무소 제출용 문구 넣기"),
                ("임대·청약·지원금 신청", "온라인 접수용 사본에 날짜 남기기"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>견본으로 체험하기</b>를 누르면 견본과 '은행 대출 제출용' 문구가 미리 들어가요. 내 파일은 '파일 고르기'로 골라요.",
                "'사본 위에 문구 겹치기'가 켜져 있는지 확인하고, 문구 칸에 용도를 적어요.",
                "크기·진하기를 조절하고, 필요하면 '자동으로 찾아 가리기'로 주민번호·계좌번호도 함께 가려요.",
                "PNG·JPG·PDF로 저장하거나 '이미지 복사'로 붙여 넣어요.",
            ])),
        ],
        faq=[
            ("'제출용' 문구는 왜 넣나요?",
             "신분증·통장 사본에 '○○은행 제출용 2026.12.27'처럼 용도와 날짜를 겹쳐 두면, 사본이 다른 곳에 쓰이는 것(명의 도용)을 막는 데 도움이 됩니다. 문구·크기·진하기를 바꿀 수 있어요."),
            ("날짜는 어떻게 정해지나요?",
             "문구 칸에 적은 글자 뒤에 오늘 날짜(예: 2026.12.27)가 자동으로 붙어요. 날짜를 따로 고르는 칸은 없어요."),
            ("크기와 진하기는 어떻게 조절하나요?",
             "크기는 2~9(기본 4, 짧은 쪽 길이의 %), 진하기는 10~60%(기본 28%)에서 조절해요. 숫자가 클수록 글자가 크고 진해져요."),
            ("가리기와 함께 쓸 수 있나요?",
             "네. '자동으로 찾아 가리기'로 주민번호·계좌번호를 가린 뒤 그 위에 문구가 겹쳐 저장돼요. '사본 위에 문구 겹치기'를 켜 두면 돼요."),
            ("사진이나 서류가 서버로 올라가나요?",
             "아니요. 파일은 브라우저 안에서만 열고 문구를 넣고 저장합니다. 내 사진은 어디로도 보내지 않아요."),
        ],
        related=["/mask", "/mask/rrn", "/mask/account", "/vat/reverse", "/qr"],
    ))

    # ============================================================ CaretQR(/qr)
    pages.append(dict(
        tool="qr", out="qr/wifi.html", url="/qr/wifi", crumb="와이파이 QR코드 만들기",
        title="와이파이 QR코드 만들기 — 비밀번호 입력 없이 접속, 무료 | CaretQR",
        desc="매장·사무실 와이파이 이름(SSID)과 비밀번호로 QR코드를 만들어 PNG·SVG로 저장하거나 라벨로 인쇄합니다. 손님이 카메라로 찍으면 바로 연결. 만료 없는 정적 QR, 무료.",
        h1="와이파이 QR코드 만들기",
        lead="와이파이 이름(SSID)과 비밀번호, 보안 방식(WPA/WPA2·WEP·비밀번호 없음)을 넣으면 손님이 <b>휴대폰 카메라로 찍기만 해도 바로 연결</b>되는 QR코드를 만들어요.",
        safe="입력한 내용은 기기 안에서만 · 무료 · 설치 없음",
        app_name="와이파이 QR코드 만들기", alt_name="CaretQR 와이파이",
        app_desc="매장·사무실 와이파이 정보로 QR코드를 만들어 PNG·SVG·라벨로 저장하는 무료 웹 도구 (CaretQR)",
        cta=dict(title="와이파이 QR 만들기", text="QR 탭의 '와이파이' 선택이 미리 켜진 상태로 열려요. 와이파이 이름과 비밀번호만 넣으면 돼요.",
                 btns=[{"href": "/qr?qtype=wifi", "label": "와이파이 QR코드 만들기 →"},
                       {"href": "/qr", "label": "QR·바코드·라벨 전체"}]),
        body=[
            sec("QR에 담기는 내용", tbl(
                ["항목", "예시", "설명"],
                [["와이파이 이름 (SSID)", "Caret_WiFi", "공유기의 와이파이 이름"],
                 ["비밀번호", "cafe2026", "비밀번호 없음이면 빈칸"],
                 ["보안", "WPA/WPA2", "WPA/WPA2 · WEP · 비밀번호 없음 중 선택"],
                 ["QR 문자열", "WIFI:T:WPA;S:Caret_WiFi;P:cafe2026;;", "이 내용이 QR 안에 정적으로 담겨요"]],
                note="이름·비밀번호에 ; , : \" \\ 같은 특수문자가 있으면 자동으로 이스케이프돼요. QR은 만료되지 않는 정적 QR이라 caretsoft를 거치지 않고, 광고도 끼지 않아요.")),
            sec("이렇게 쓰세요", steps([
                "위의 <b>와이파이 QR코드 만들기</b>를 누르면 QR 탭의 '와이파이' 선택이 켜져 있어요.",
                "와이파이 이름과 비밀번호를 넣고, 보안 방식(WPA/WPA2·WEP·비밀번호 없음)을 골라요.",
                "오른쪽 미리보기에서 QR을 확인하고 PNG(화면용)나 SVG(인쇄용)로 저장해요. 카페·매장에 붙일 거라면 '라벨로 인쇄 →'로 여러 장 찍어요.",
                "휴대폰 카메라로 직접 찍어 잘 연결되는지 확인한 뒤 붙여요.",
            ])),
            sec("이럴 때 쓰세요", uses([
                ("카페·음식점·매장", "손님이 와이파이 비밀번호를 묻지 않고 바로 연결"),
                ("사무실 방문객", "게스트 와이파이를 메모 없이 안내"),
                ("숙소·게스트하우스", "객실 안내문에 와이파이 QR 붙이기"),
                ("행사장·모임", "손님들에게 한 번에 와이파이 안내"),
            ])),
            sec("와이파이·QR 자주 묻는 것", (
                "<p>와이파이 QR은 휴대폰 카메라로 비추면 연결 버튼이 떠요. 비밀번호는 이 기기 안에서만 QR로 바뀌고 어디에도 저장되지 않아요. "
                "비밀번호를 바꾸면 QR을 다시 만들어 바꿔 붙이면 돼요.</p>"
                "<p>만든 QR은 PNG·SVG로 저장하거나 '라벨로 인쇄 →'를 눌러 A4 라벨지·감열 라벨 프린터 규격으로 여러 장 인쇄할 수 있어요.</p>")),
        ],
        faq=[
            ("와이파이 QR은 어떻게 쓰나요?",
             "와이파이 이름(SSID)과 비밀번호를 넣고 만든 QR을 매장·사무실에 붙여 두면, 손님이 휴대폰 카메라로 찍기만 해도 바로 연결됩니다. 비밀번호는 이 기기 안에서만 QR로 바뀌고 어디에도 저장되지 않아요."),
            ("비밀번호를 바꾸면 어떻게 하나요?",
             "새 비밀번호로 QR을 다시 만들어 바꿔 붙이면 돼요. 주소나 글자를 QR 안에 그대로 담는 정적 QR이라 담은 내용은 나중에 바꿀 수 없어요."),
            ("비밀번호가 노출되나요?",
             "비밀번호는 QR 안에 담길 뿐 caretsoft 서버에 저장되지 않아요. QR을 보여 주는 사람은 누구나 내용을 읽을 수 있으니, 손님에게 공개해도 되는 와이파이에만 쓰세요."),
            ("안드로이드·아이폰 모두 되나요?",
             "네. 요즘 안드로이드·아이폰 카메라나 QR 스캔 기능으로 찍으면 와이파이 연결 버튼이 떠요. 휴대폰 카메라로 꼭 먼저 찍어 확인하세요."),
            ("만든 QR코드는 기간 제한이 있나요?",
             "없습니다. 정적 QR이라 만료되거나 광고가 끼지 않아요. 대신 담은 내용은 나중에 바꿀 수 없으니 바뀌면 다시 만들어 주세요."),
        ],
        related=["/qr", "/qr/ean13", "/qr/label", "/box", "/mask"],
    ))

    pages.append(dict(
        tool="qr", out="qr/ean13.html", url="/qr/ean13", crumb="EAN-13 바코드 생성기",
        title="EAN-13 바코드 생성기 — 12자리 번호로 상품 바코드 만들기 | CaretQR",
        desc="상품용 EAN-13(국내 880 등) 바코드를 번호만 넣어 만들고 PNG·SVG로 저장합니다. 12자리를 넣으면 검증 숫자는 자동 계산. EAN-8·UPC-A·ITF-14·CODE128·CODE39도 지원. 무료.",
        h1="EAN-13 바코드 생성기",
        lead="상품에 붙이는 <b>EAN-13 바코드</b>를 번호만 넣어 바로 만들 수 있어요. 12자리를 넣으면 마지막 <b>검증 숫자는 자동으로 계산</b>되고, PNG·SVG 저장이나 라벨지 인쇄까지 이어집니다.",
        safe="입력한 내용은 기기 안에서만 · 무료 · 설치 없음",
        app_name="EAN-13 바코드 생성기", alt_name="CaretQR EAN-13",
        app_desc="EAN-13 등 상품·물류 바코드를 번호만 넣어 만들어 PNG·SVG로 저장하는 무료 웹 도구 (CaretQR)",
        cta=dict(title="EAN-13 바코드 바로 만들기", text="바코드 탭의 EAN-13이 선택되고 예시 번호 880123456789가 들어간 상태로 열려요.",
                 btns=[{"href": "/qr?tab=bar&bf=EAN13&bv=880123456789", "label": "EAN-13 바코드 만들기 →"},
                       {"href": "/qr", "label": "QR·바코드·라벨 전체"}]),
        body=[
            sec("만들 수 있는 바코드 종류", tbl(
                ["바코드", "번호 자릿수", "쓰는 곳", "예시 (검증 숫자 포함)"],
                [["EAN-13", "12~13자리 (검증 숫자 자동)", "상품 바코드 (국내 880)", "8801234567893"],
                 ["EAN-8", "7~8자리", "작은 상품", "12345670"],
                 ["UPC-A", "11~12자리", "미국·캐나다 상품", "012345678905"],
                 ["ITF-14", "13~14자리", "물류 박스", "18801234567890"],
                 ["CODE128", "영문·숫자·기호 (한글 제외)", "사내 관리·송장", "CARET-2026-0001"],
                 ["CODE39", "영문 대문자·숫자·- . $ / + % 공백", "자산·부품", "CARET-0001"]],
                note="EAN-13은 12자리를 넣으면 마지막 검증 숫자를 자동으로 계산해요. 마지막 숫자까지 13자리를 넣으면 그대로 확인해요.")),
            sec("EAN-13 번호 구조", (
                "<p><b>13자리 = 국가·지역 코드 + 제조사·상품 코드 + 검증 숫자 1자리</b></p>"
                "<p>앞 3자리 <b>880</b>은 대한민국의 GS1 국가 코드예요. 판매용 상품 바코드 번호는 GS1 Korea(대한상공회의소)에서 발급받은 번호를 넣어야 하고, "
                "예시 번호(880123456789)는 모양을 확인하기 위한 예시일 뿐 실제로 판매에 쓸 수 없어요.</p>"
                "<p>바코드 번호는 상품마다 하나씩 붙여요. 같은 상품의 다른 옵션(색·크기)은 다른 번호를 써야 구분돼요.</p>")),
            sec("이렇게 쓰세요", steps([
                "위의 <b>EAN-13 바코드 만들기</b>를 누르면 바코드 탭의 EAN-13과 예시 번호가 들어간 상태로 열려요.",
                "'번호' 칸에 GS1 Korea에서 받은 12자리(또는 13자리) 번호를 넣어요.",
                "미리보기에서 바코드를 확인하고 PNG 저장·SVG 저장·이미지 복사 중 하나로 받아요.",
                "라벨에 붙이려면 '라벨로 인쇄 →'를 눌러 라벨지 규격을 고르고 인쇄해요.",
            ])),
            sec("이럴 때 쓰세요", uses([
                ("상품 바코드 만들기", "GS1 번호가 있을 때 바로 EAN-13 바코드 이미지 만들기"),
                ("라벨지 인쇄", "A4 라벨지·감열 프린터 규격으로 여러 장 인쇄"),
                ("물류·박스 바코드", "ITF-14로 박스마다 붙이는 물류 바코드"),
                ("사내 관리·자산", "CODE128·CODE39로 자산 번호·송장 번호 만들기"),
            ])),
        ],
        faq=[
            ("EAN-13 바코드는 어떻게 만드나요?",
             "바코드 탭에서 'EAN-13 · 상품 (880…)'을 고르고 번호 칸에 12자리(또는 13자리) 번호를 넣으면 바로 만들어져요. PNG·SVG로 저장하거나 '라벨로 인쇄 →'로 인쇄할 수 있습니다."),
            ("검증 숫자는 어떻게 정해지나요?",
             "EAN-13의 마지막 1자리는 앞 12자리로 계산한 검증 숫자예요. 12자리까지만 넣으면 계산기가 자동으로 붙여 주고, 13자리를 다 넣으면 그대로 확인해요."),
            ("880으로 시작하면 되는 번호인가요?",
             "880은 대한민국의 GS1 국가 코드예요. 판매용 상품 바코드 번호는 GS1 Korea(대한상공회의소)에서 발급받은 번호를 넣어야 합니다. 예시 번호는 연습용이에요."),
            ("다른 바코드도 만들 수 있나요?",
             "네. EAN-8, UPC-A, 물류용 ITF-14, 사내 관리용 CODE128·CODE39를 만들 수 있어요. 종류마다 맞는 번호 자릿수 안내가 화면에 나와요."),
            ("만든 바코드를 인쇄할 수 있나요?",
             "네. '라벨로 인쇄 →'를 누르면 만든 바코드/QR을 라벨지 규격(A4 21칸·14칸·8칸·4칸, 감열 100×150·60×40·50×30·40×30mm)에 맞춰 인쇄하거나 PDF로 저장할 수 있어요."),
        ],
        related=["/qr", "/qr/wifi", "/qr/label", "/box", "/margin"],
    ))

    pages.append(dict(
        tool="qr", out="qr/label.html", url="/qr/label", crumb="취급주의·냉장·유통기한 라벨",
        title="취급주의·냉장·유통기한 라벨 인쇄 — A4 라벨지·감열 지원 | CaretQR",
        desc="취급주의·이쪽 위로·물기주의·냉장·냉동·유통기한·감사 카드 라벨을 만들어 A4 라벨지(21칸 등)나 감열 라벨 프린터 규격으로 바로 인쇄·PDF 저장합니다. 무료, 설치 없음.",
        h1="취급주의·냉장·유통기한 라벨 인쇄",
        lead="택배 포장에 붙이는 <b>취급주의·이쪽 위로·냉장 보관</b> 라벨과 식품의 <b>유통기한</b> 라벨을 규격에 맞춰 만들어 바로 인쇄해요. A4 라벨지와 감열 라벨 프린터 크기를 지원해요.",
        safe="입력한 내용은 기기 안에서만 · 무료 · 설치 없음",
        app_name="포장 라벨 만들기·인쇄", alt_name="CaretQR 포장 라벨",
        app_desc="취급주의·냉장·유통기한 등 포장 라벨을 만들어 A4 라벨지·감열 프린터 규격으로 인쇄하는 무료 웹 도구 (CaretQR)",
        cta=dict(title="라벨 바로 만들기", text="라벨 탭이 열려요. 취급주의·냉장·유통기한 중 원하는 라벨을 골라 규격만 맞추면 바로 인쇄돼요.",
                 btns=[{"href": "/qr?tab=lab&tpl=fragile", "label": "취급주의 라벨 만들기 →"},
                       {"href": "/qr?tab=lab&tpl=cold", "label": "냉장·냉동 라벨"},
                       {"href": "/qr?tab=lab&tpl=date", "label": "유통기한 라벨"}]),
        body=[
            sec("라벨 종류 8가지", tbl(
                ["라벨", "기본 문구·내용", "쓰는 곳"],
                [["취급주의", "취급주의 · FRAGILE · 깨지기 쉬워요", "유리·도자기·병 포장"],
                 ["이쪽 위로", "이쪽 위로 · THIS SIDE UP", "눕히면 안 되는 상품"],
                 ["물기주의", "물기주의 · KEEP DRY · 젖지 않게 보관해 주세요", "종이·전자제품"],
                 ["냉장·냉동", "냉장/냉동/실온 보관 · 받으시면 바로 냉장 보관해 주세요", "신선식품"],
                 ["유통기한", "제품명·제조일·소비기한·보관방법·제조·판매", "수제 식품·간식"],
                 ["감사 카드", "구매해 주셔서 감사합니다 · 리뷰 주소 QR(선택)", "리뷰·재구매 안내"],
                 ["QR·바코드", "QR코드·바코드 탭에서 만든 코드", "상품·박스 바코드"],
                 ["자유 문구", "큰 글자·작은 글자를 직접 입력", "반품 상품 등"]],
                note="모든 라벨은 큰 글자·작은 글자를 바꿀 수 있고, 색은 빨강·검정·파랑·초록 중 고를 수 있어요(감열 프린터는 검정).")),
            sec("라벨 규격 (고를 수 있는 크기)", tbl(
                ["규격", "크기", "한 장에"],
                [["A4 라벨지 21칸", "63.5×38.1mm", "3열 × 7행 = 21칸"],
                 ["A4 라벨지 14칸", "99.1×38.1mm", "2열 × 7행 = 14칸"],
                 ["A4 라벨지 8칸", "99.1×67.7mm", "2열 × 4행 = 8칸"],
                 ["A4 라벨지 4칸", "99.1×139mm", "2열 × 2행 = 4칸"],
                 ["감열 라벨 100×150mm", "100×150mm", "송장 크기, 1장씩"],
                 ["감열 라벨 60×40mm", "60×40mm", "1장씩"],
                 ["감열 라벨 50×30mm", "50×30mm", "1장씩"],
                 ["감열 라벨 40×30mm", "40×30mm", "1장씩"]],
                note="인쇄 창에서 배율은 '실제 크기(100%)', 여백은 '없음'으로 두세요. 이미 몇 칸 쓴 라벨지는 '시작 칸'을 바꿔 남은 칸부터 인쇄할 수 있어요. 인쇄 장수는 칸 수에 맞춰 자동으로 채워져요.")),
            sec("유통기한 라벨 날짜", (
                "<p>제조일(또는 포장일)과 기간을 넣으면 <b>소비기한</b>을 자동으로 계산해 넣어요. 기간은 '일' 또는 '개월' 단위로 고를 수 있어요.</p>"
                "<p>예: 제조일 2026-12-27, 기간 90일 → 소비기한 2027. 03. 27. 까지 · 6개월 → 2027. 06. 27. 까지</p>"
                "<p>표시 문구와 기간은 식품 표시 기준에 맞게 직접 확인해 고쳐 주세요.</p>")),
            sec("이렇게 쓰세요", steps([
                "위의 <b>취급주의 라벨 만들기</b>(또는 냉장·유통기한 라벨)를 눌러 라벨 탭을 열어요.",
                "라벨 종류를 고르고 글자를 확인해요. 유통기한 라벨은 제품명·제조일·기간·보관방법·업체를 넣어요.",
                "라벨 크기, 인쇄 장수, 시작 칸, 색을 고르고 미리보기를 확인해요.",
                "'인쇄하기'로 바로 인쇄하거나 PDF 저장·라벨 1장 PNG로 저장해요.",
            ])),
        ],
        faq=[
            ("라벨지에 맞춰 인쇄할 수 있나요?",
             "A4 라벨지(21칸·14칸·8칸 등 많이 쓰는 규격)와 감열 라벨 프린터용 크기(100×150, 60×40, 50×30, 40×30mm)를 고를 수 있어요. 이미 몇 칸 쓴 라벨지는 '시작 칸'을 바꿔 남은 칸부터 인쇄하세요. 인쇄 창에서 배율은 '실제 크기(100%)'로 두어야 칸이 맞습니다."),
            ("유통기한 라벨의 날짜는 어떻게 정해지나요?",
             "제조일(또는 포장일)과 기간(일·개월)을 넣으면 유통기한(소비기한)을 자동으로 계산해 넣어요. 표시 문구와 기간은 식품 표시 기준에 맞게 직접 확인해 고쳐 주세요."),
            ("감열 라벨 프린터로도 인쇄되나요?",
             "네. 감열 라벨 100×150·60×40·50×30·40×30mm 규격을 고를 수 있어요. 감열 프린터는 라벨 색을 검정으로 고르세요."),
            ("냉장·냉동 라벨은 무엇이 들어가나요?",
             "보관 방식(냉장·냉동·실온)과 안내 문구가 들어가요. 기본값은 '냉장 보관 · 받으시면 바로 냉장 보관해 주세요'이고, 문구를 바꿀 수 있어요."),
            ("만든 라벨을 상업적으로 써도 되나요?",
             "네. 만든 이미지와 인쇄물은 자유롭게 쓰셔도 됩니다. 'QR코드'는 덴소웨이브의 등록상표예요."),
        ],
        related=["/qr", "/qr/wifi", "/qr/ean13", "/box", "/mask"],
    ))

    # ============================================================ CaretBox(/box)
    pages.append(dict(
        tool="box", out="box/sum.html", url="/box/sum", crumb="택배박스 세 변의 합 계산기",
        title="택배박스 세 변의 합 계산기 — 가로+세로+높이, 부피무게까지 | CaretBox",
        desc="택배·골판지 박스의 가로·세로·높이 세 변의 합(cm)과 부피무게(÷6000)를 계산합니다. 상품 크기를 넣으면 468가지 A형 박스 중 딱 맞는 박스와 세 변의 합을 바로 보여 줍니다. 무료.",
        h1="택배박스 세 변의 합 계산기",
        lead="택배사는 박스의 가로·세로·높이를 더한 <b>세 변의 합</b>과 무게로 요금 구간을 정해요. 상품 크기를 넣으면 딱 맞는 박스를 찾아 주고, 그 박스의 세 변의 합과 부피무게를 바로 보여 드려요.",
        app_name="택배박스 세 변의 합 계산기", alt_name="CaretBox 세 변의 합",
        app_desc="택배 박스의 세 변의 합과 부피무게를 계산하고 맞는 골판지 박스를 찾는 무료 웹 도구 (CaretBox)",
        cta=dict(title="상품 크기로 딱 맞는 박스 찾기", text="상품 20×15×8cm 2개, 완충 여유 1cm, 무게 0.5kg 예시가 미리 들어가요.",
                 btns=[{"href": "/box?l=20&w=15&h=8&q=2&pad=1&kg=0.5", "label": "박스 계산기 열기 →"},
                       {"href": "/box/volume", "label": "부피무게 계산기"}]),
        body=[
            sec("예시 결과 — 상품 20×15×8cm 2개, 완충 여유 1cm", tbl(
                ["항목", "결과"],
                [["가장 딱 맞는 박스 (바깥 크기)", "23×20×18cm · B골 · 지구박스"],
                 ["배치", "2×1×1 (가로×세로×층) · 공간 활용 63%"],
                 ["<b>세 변의 합</b>", "<b>61cm</b>"],
                 ["부피무게 (÷6000)", "1.4kg"],
                 ["예상 실제 무게 (상품 0.5kg×2 + 박스 0.3kg)", "1.3kg"]],
                note="세 변의 합 = 23 + 20 + 18 = 61cm. 부피무게 = 23×20×18 ÷ 6,000 = 1.38kg → 1.4kg. 실제 무게(1.3kg)보다 부피무게(1.4kg)가 커서 요금은 1.4kg 기준으로 계산돼요(택배사 기준에 따라 다를 수 있어요).")),
            sec("칼렛스토어 A형 골판지박스 크기별 세 변의 합", tbl(
                ["박스 바깥 크기 (cm)", "골 · 브랜드", "세 변의 합", "부피무게 (÷6000)"],
                [["12×11×5.3", "E골 · 지구박스", "28.3cm", "0.1kg"],
                 ["20×14×7", "E골 · 안박스", "41cm", "0.3kg"],
                 ["20×15×10", "B골 · 지구박스", "45cm", "0.5kg"],
                 ["25×18×6", "B골 · 지구박스", "49cm", "0.5kg"],
                 ["25×20×15", "B골 · 지구박스", "60cm", "1.3kg"],
                 ["35×25×15", "B골 · 안박스", "75cm", "2.2kg"],
                 ["40×30×20", "BA골 · 안박스", "90cm", "4.0kg"],
                 ["50×35×25", "A골 · 안박스", "110cm", "7.3kg"],
                 ["60×40×30", "A골 · 안박스", "130cm", "12.0kg"]],
                numeric=(2, 3),
                note="박스 크기는 칼렛스토어 상품에 표기된 바깥 치수예요. 세 변의 합과 부피무게는 참고값이고, 택배사마다 요금 구간 기준이 달라 정확한 요금은 이용하는 택배사에 확인하세요.")),
            sec("박스 크기는 어떻게 계산하나요", (
                "<p>계산기는 칼렛스토어에서 바로 살 수 있는 A형 골판지박스 468가지 크기 가운데 품절이 아닌 것을 기준으로 해요. "
                "박스 바깥 치수에서 골판지 두께(E 1.5mm · B 3mm · A 5mm · BA 8mm)를 양쪽에서 빼 <b>안쪽 공간</b>을 구한 뒤, 상품과 완충 여유가 들어가는지 따져요.</p>"
                "<p>상품을 눕히거나 세워서 여러 개를 쌓는 모든 배치를 계산해 가장 작은 박스를 찾고, 같은 크기가 여러 묶음이 있으면 가장 적은 묶음을 먼저 보여 드려요.</p>")),
            sec("이럴 때 쓰세요", uses([
                ("택배 요금 구간 확인 전", "상자 세 변의 합이 얼마인지 미리 계산"),
                ("박스 주문 전 크기 고르기", "상품 크기·수량·완충 여유를 넣어 딱 맞는 박스 찾기"),
                ("부피무게 줄이기", "박스가 너무 클 때 한 단계 작은 크기로 바꾸기"),
                ("선물 포장·이사", "넣을 물건 크기로 박스 규격 정하기"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>박스 계산기 열기</b>를 누르면 예시 상품 크기가 들어간 계산기가 열려요.",
                "상품 1개 크기(가로·세로·높이), 단위(cm·mm), 한 박스에 넣을 수량, 완충 여유(0~3cm)를 넣어요.",
                "상품 무게를 넣으면 예상 실제 무게와 부피무게를 함께 보여 줘요.",
                "결과에서 가장 딱 맞는 박스의 바깥 크기·세 변의 합·부피무게를 확인하고, '구매하러 가기'로 바로 살 수 있어요.",
            ])),
        ],
        faq=[
            ("세 변의 합과 부피무게는 왜 중요한가요?",
             "택배사는 박스의 가로·세로·높이를 더한 값과 무게로 요금 구간을 정합니다. 가벼워도 박스가 크면 부피무게(가로×세로×높이÷6000)로 요금이 매겨질 수 있습니다. 택배사마다 기준이 달라 정확한 요금은 이용하는 택배사에 확인하세요."),
            ("박스 크기는 바깥 치수인가요, 안쪽 치수인가요?",
             "박스 크기는 칼렛스토어 상품에 표기된 바깥 치수예요. 골판지 두께(E골 약 1.5mm, B골 약 3mm, A골 약 5mm, BA골 약 8mm)를 양쪽에서 빼서 안쪽 공간을 구한 뒤, 상품과 완충 여유가 들어가는지 계산합니다."),
            ("어떤 박스 중에서 찾아 주나요?",
             "칼렛스토어에서 바로 살 수 있는 A형 골판지박스(지구박스·안박스·상상박스) 가운데 품절이 아닌 크기를 기준으로 합니다. 같은 크기가 여러 묶음으로 있으면 가장 적은 묶음을 먼저 보여드려요."),
            ("상품을 눕히거나 세워서 넣는 경우도 계산하나요?",
             "네. 상품 방향을 바꿔 가며 여러 개를 쌓는 모든 배치를 따져 가장 작은 박스를 찾습니다. 같은 방향으로 가지런히 넣는 배치만 계산합니다."),
            ("원하는 크기의 박스가 없으면 어떻게 하나요?",
             "결과 화면의 '이 크기로 맞춤 제작 견적 받기'로 계산한 필요 안쪽 크기를 담아 칼렛스토어 맞춤 제작 견적을 받을 수 있어요."),
        ],
        related=["/box", "/box/volume", "/margin", "/qr/label", "/mask"],
    ))

    pages.append(dict(
        tool="box", out="box/volume.html", url="/box/volume", crumb="해외배송 부피무게 계산기",
        title="해외배송 부피무게 계산기 — 가로×세로×높이÷6000 (÷5000 비교) | CaretBox",
        desc="박스 가로·세로·높이(cm)로 부피무게(kg)를 계산합니다. 우체국 EMS 기준 ÷6000과 국제 특송(DHL·FedEx·UPS)에서 쓰는 ÷5000을 함께 비교. 실제 무게와 큰 쪽이 청구 무게. 무료.",
        h1="해외배송 부피무게 계산기",
        lead="가벼워도 박스가 크면 요금은 <b>부피무게</b>로 매겨져요. 가로×세로×높이(cm)÷6000(우체국 EMS 등)과 ÷5000(DHL·FedEx·UPS 등 국제 특송)을 함께 계산해 실제 무게와 비교해 보세요.",
        app_name="해외배송 부피무게 계산기", alt_name="CaretBox 부피무게",
        app_desc="박스 크기로 부피무게(÷6000·÷5000)를 계산하고 청구 무게를 확인하는 무료 웹 도구 (CaretBox)",
        cta=dict(title="박스 크기로 부피무게 계산하기", text="상품 40×30×20cm 1개, 완충 여유 없음, 무게 0.8kg 예시가 들어가요. 결과에 딱 맞는 박스의 부피무게(÷6000)가 나와요.",
                 btns=[{"href": "/box?l=40&w=30&h=20&q=1&pad=0&kg=0.8", "label": "박스 계산기 열기 →"},
                       {"href": "/box/sum", "label": "세 변의 합 계산기"}]),
        body=[
            sec("부피무게 계산표 (cm → kg)", tbl(
                ["박스 크기 (cm)", "부피 (cm³)", "부피무게 ÷6000 (EMS·국내 택배)", "부피무게 ÷5000 (국제 특송)"],
                [["20×15×10", "3,000", "0.5kg", "0.6kg"],
                 ["30×20×15", "9,000", "1.5kg", "1.8kg"],
                 ["30×25×20", "15,000", "2.5kg", "3.0kg"],
                 ["35×25×20", "17,500", "2.9kg", "3.5kg"],
                 ["40×30×20", "24,000", "4.0kg", "4.8kg"],
                 ["50×40×30", "60,000", "10.0kg", "12.0kg"],
                 ["60×40×35", "84,000", "14.0kg", "16.8kg"]],
                numeric=(1, 2, 3),
                note="부피무게 = 가로×세로×높이(cm) ÷ 계수. 계수가 작을수록 부피무게가 커져요. 예: 40×30×20cm 박스에 실제 무게 0.8kg이면 ÷6000은 4.0kg, ÷5000은 4.8kg이에요.")),
            sec("계산 방법 — 청구 무게", (
                "<p><b>부피무게(kg) = 가로(cm) × 세로(cm) × 높이(cm) ÷ 계수</b></p>"
                "<p><b>청구 무게 = 실제 무게와 부피무게 중 큰 값</b> (운송사가 정한 단위로 올림)</p>"
                "<p>계수는 우체국 EMS·항공소포·K-Packet·EMS 프리미엄이 6,000이고, DHL·FedEx·UPS 등 국제 특송이 5,000이에요. "
                "인치와 파운드로 재면 가로×세로×높이(인치) ÷ 139가 부피무게(lb)예요.</p>"
                "<p>치수는 테이프까지 붙인 <b>박스 바깥 치수</b>로 재세요. 완충재를 많이 넣으면 바깥 치수가 커지는 만큼 부피무게도 늘어나요. "
                "운송사·서비스·계약 조건에 따라 계수가 다를 수 있으니 실제 요금은 이용하는 배송사에 확인하세요.</p>")),
            sec("예시 결과 — 상품 40×30×20cm 1개, 여유 없음, 0.8kg", tbl(
                ["항목", "결과"],
                [["가장 딱 맞는 박스 (바깥 크기)", "43×31×21cm · B골 · 지구박스"],
                 ["세 변의 합", "95cm"],
                 ["부피무게 (÷6000)", "4.7kg"],
                 ["예상 실제 무게", "1.1kg"]],
                note="계산기가 찾은 박스는 상품보다 조금 커요. 그 박스 기준 부피무게(÷6000)가 4.7kg이라 실제 무게 1.1kg보다 부피무게로 요금이 붙어요. ÷5000이면 5.6kg이에요.")),
            sec("이럴 때 쓰세요", uses([
                ("해외배송 전 예상 무게", "EMS·국제 특송 중 어느 쪽이 유리한지 비교"),
                ("부피무게 줄이기", "박스를 줄이면 요금 구간이 얼마나 내려가는지 확인"),
                ("포장재 고르기", "완충재를 늘렸을 때 부피무게 변화 확인"),
                ("국내 택배·EMS 검산", "운송사 요금표에 적힌 부피무게 다시 계산"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>박스 계산기 열기</b>를 누르면 예시 상품 크기가 들어간 계산기가 열려요.",
                "상품 1개 크기(가로·세로·높이 cm), 수량, 완충 여유, 상품 무게를 넣어요.",
                "결과 카드에서 <b>부피무게 (÷6000)</b>와 <b>예상 실제 무게</b>를 비교해요. 부피무게가 더 크면 부피무게로 요금이 붙어요.",
                "국제 특송(÷5000)으로 보낼 때는 부피무게에 6000÷5000 = 1.2를 곱해 보거나, 위 계산표에서 확인해요.",
            ])),
        ],
        faq=[
            ("부피무게 계산식은 무엇인가요?",
             "가로(cm) × 세로(cm) × 높이(cm) ÷ 계수예요. 우체국 EMS는 계수 6,000, DHL·FedEx·UPS 같은 국제 특송은 계수 5,000을 써요. 인치·파운드는 가로×세로×높이(인치) ÷ 139로 계산해요."),
            ("실제 무게와 부피무게 중 어느 쪽으로 요금이 붙나요?",
             "두 값 중 큰 쪽이 청구 무게가 돼요. 실제 무게가 0.8kg이어도 40×30×20cm 박스는 부피무게가 4.0kg(÷6000)이라 4.0kg 기준으로 요금이 매겨져요."),
            ("박스 크기는 어디를 재나요?",
             "테이프까지 붙인 박스 바깥 치수(가로·세로·높이)를 cm로 재요. 완충재나 뽁뽁이로 부푼 부분도 포함해서 재야 정확해요."),
            ("왜 ÷6000과 ÷5000을 같이 보여 주나요?",
             "운송사마다 계수가 달라서예요. 같은 박스라도 EMS(÷6000)와 국제 특송(÷5000)의 부피무게가 다르기 때문에 두 값을 나란히 비교해 볼 수 있게 했어요."),
            ("계산기에서 부피무게는 어디에 나오나요?",
             "상품 크기와 수량을 넣으면 결과 카드에 '세 변의 합', '부피무게 (÷6000)', '예상 실제 무게'가 바로 나와요. 짐작으로 계산할 때는 이 페이지의 계산표를 쓰세요."),
        ],
        related=["/box", "/box/sum", "/margin", "/qr/label", "/mask"],
    ))

    # ============================================================ CaretCalm(/calm)
    pages.append(dict(
        tool="calm", out="calm/fire.html", url="/calm/fire", crumb="불멍",
        title="불멍 무료로 켜기 — 장작 타는 소리·불빛 멍 때리기 | CaretCalm 칼렛멍",
        desc="불멍 화면을 설치 없이 브라우저에서 바로 켭니다. 장작불 사진과 일렁이는 불빛 연출, 장작 타는 소리, 쇼팽 녹턴 등 클래식, 10·30·60분 타이머까지. 무료.",
        h1="불멍 — 장작불 화면과 소리로 멍 때리기",
        lead="불멍은 장작 타는 모습을 보며 아무 생각 없이 쉬는 시간이에요. 휴대폰이나 PC에서 버튼 한 번으로 <b>장작불 화면·장작 타는 소리·잔잔한 클래식</b>이 함께 켜져요.",
        safe="설치 없음 · 무료 · 장면 위에 광고 없음",
        app_name="불멍 화면", alt_name="CaretCalm 불멍",
        app_desc="장작불 화면과 장작 타는 소리, 클래식 음악을 무료로 켜는 웹 화면 (CaretCalm 칼렛멍)",
        cta=dict(title="불멍 화면으로 가기", text="열린 화면에서 '🔥 불멍'을 누르면 장작불 화면과 소리, 음악이 함께 켜져요.",
                 btns=[{"href": "/calm#fire", "label": "불멍 화면 열기 →"},
                       {"href": "/calm", "label": "칼렛멍 전체 보기"}]),
        body=[
            sec("불멍에 들어 있는 것", tbl(
                ["구성", "내용"],
                [["화면", "장작불 사진 위로 일렁이는 불빛과 불티, 불꽃에 번지는 붉은빛"],
                 ["소리", "브라우저가 직접 합성한 장작 타는 소리 (낮게 타오르는 소리와 불티 튀는 소리)"],
                 ["기본 음악", "쇼팽 녹턴 Op.9 No.2 · 녹턴 20번 · 사티 짐노페디 1번 · 베토벤 월광 소나타 1악장"],
                 ["타이머", "10분 · 30분 · 60분 (끄기 가능), 정해진 시간이 지나면 '잘 쉬셨어요' 화면"],
                 ["조작", "화면을 누르면 소리·음악 볼륨, 다음 곡, 타이머 버튼이 나와요"]],
                note="장면 위에는 광고를 띄우지 않아요. 음악은 저작권이 풀린 위키미디어 공용 녹음만 재생해요.")),
            sec("이럴 때 켜세요", uses([
                ("잠들기 전", "불빛을 보며 생각을 내려놓고 싶을 때. 타이머 30분·1시간이 편해요"),
                ("하루 끝 스트레스 풀기", "조명을 끄고 불멍만 켜 두면 방이 카페처럼 바뀌어요"),
                ("카페·식당·매장 분위기", "TV 대신 불멍 화면을 틀어 두기"),
                ("캠핑 감성을 집에서", "장작 타는 소리를 켜고 책이나 차 한 잔"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>불멍 화면 열기</b>를 누르면 칼렛멍 첫 화면에서 '🔥 불멍' 버튼이 강조돼 있어요.",
                "강조된 '🔥 불멍'을 누르면 화면과 소리, 음악이 함께 켜져요.",
                "화면을 누르면 조작 버튼이 나와요. 소리·음악 볼륨을 맞추고, 타이머를 10·30·60분으로 설정해요.",
                "전체 화면으로 보고 싶으면 '전체 화면'을 누르고, 휴대폰은 홈 화면에 앱처럼 설치할 수도 있어요.",
            ])),
        ],
        faq=[
            ("불멍은 무료인가요?",
             "네. 설치·회원가입 없이 무료로 켤 수 있어요. 장면 위에는 광고를 띄우지 않아요."),
            ("설치 없이 쓸 수 있나요?",
             "네. 휴대폰·PC 브라우저에서 바로 켜져요. 원하면 휴대폰 홈 화면에 앱처럼 설치할 수도 있어요."),
            ("소리는 실제 녹음인가요?",
             "불·파도·싱잉볼·목탁·우주 같은 자연 소리는 이 페이지가 브라우저에서 직접 합성하고, 음악은 저작권이 풀린 위키미디어 공용 녹음만 재생해요. 장면 화면은 실제 사진이에요."),
            ("타이머는 어떻게 거나요?",
             "화면을 누르면 나오는 조작 막대에서 10분·30분·1시간을 고르거나 '타이머 끔'을 누르면 돼요. 시간이 지나면 '잘 쉬셨어요' 화면이 나오고, '조금 더 있기(10분)'를 누를 수 있어요."),
            ("화면이 꺼지지 않나요?",
             "브라우저가 지원하면 화면 켜짐 고정(Wake Lock)을 켜서 보는 동안 화면이 꺼지지 않게 해요. 탭을 바꾸거나 앱을 나가면 다시 누를 때까지 꺼질 수 있어요."),
        ],
        related=["/calm", "/calm/rain", "/calm/bowl", "/calm#waves", "/calm#leaves"],
    ))

    pages.append(dict(
        tool="calm", out="calm/rain.html", url="/calm/rain", crumb="빗소리 백색소음",
        title="빗소리 백색소음 — 비 오는 날 창가 영상·집중과 수면 전 | CaretCalm 칼렛멍",
        desc="비 오는 날 창에 흐르는 빗방울 영상과 빗소리로 멍 때리기, 잠들기 전, 공부·일 집중을 도와요. 설치 없이 무료, 10·30·60분 타이머, 장면 위에 광고 없음.",
        h1="빗소리 백색소음 — 비 오는 날 창가 화면",
        lead="비 오는 날 유리창에 흐르는 빗방울 영상과 빗소리를 틀어 두고 멍 때리거나 잠들기 전, 책상 앞에서 집중할 때 써 보세요. 설치 없이 브라우저에서 바로 켜져요.",
        safe="설치 없음 · 무료 · 장면 위에 광고 없음",
        app_name="빗소리 백색소음 화면", alt_name="CaretCalm 비 오는 날",
        app_desc="비 오는 날 창가 빗방울 영상과 빗소리, 클래식으로 멍·집중·수면 전에 쓰는 무료 웹 화면 (CaretCalm 칼렛멍)",
        cta=dict(title="빗소리 화면으로 가기", text="열린 화면에서 '🌧️ 비 오는 날'을 누르면 빗방울 영상과 빗소리, 음악이 함께 켜져요.",
                 btns=[{"href": "/calm#rain", "label": "빗소리 화면 열기 →"},
                       {"href": "/calm", "label": "칼렛멍 전체 보기"}]),
        body=[
            sec("빗소리 장면에 들어 있는 것", tbl(
                ["구성", "내용"],
                [["화면", "비 오는 날 유리창에 흐르는 빗방울 영상 (Pexels 무료 라이선스 영상)"],
                 ["소리", "브라우저가 직접 합성한 빗소리 (고른 빗소리에 빗방울 떨어지는 소리를 더한 소리)"],
                 ["기본 음악", "쇼팽 녹턴 20번 · 사티 짐노페디 1번 · 베토벤 월광 소나타 1악장 · 쇼팽 녹턴 Op.9 No.2"],
                 ["타이머", "10분 · 30분 · 60분 (끄기 가능)"],
                 ["조작", "화면을 누르면 소리·음악 볼륨, 음악 켜기/끄기, 다음 곡, 타이머 버튼이 나와요"]],
                note="음악을 끄고 빗소리만 들을 수도 있어요. 장면 위에는 광고를 띄우지 않아요.")),
            sec("빗소리 백색소음이란", (
                "<p><b>백색소음</b>은 넓은 범위의 소리가 고르게 섞여 일정하게 들리는 소리예요. 빗소리·파도·바람처럼 귀에 익은 소리는 "
                "주변의 작은 소리를 덮어 주어, 잠들기 전이나 공부·일할 때 배경으로 트는 사람이 많아요.</p>"
                "<p>잘 듣는지는 사람마다 달라요. 크게 느껴지면 소리 볼륨을 줄이고, 귀가 불편하거나 잠이 더 안 오면 바로 끄세요. "
                "소리는 이 페이지가 직접 만들어 내므로 한 장면만 반복 재생해도 끊기지 않아요.</p>")),
            sec("이럴 때 켜세요", uses([
                ("잠들기 전", "방 조명을 낮추고 타이머 30분으로 빗소리를 틀어 두기"),
                ("공부·업무 집중", "책상 앞에서 주변 소리를 덮는 배경음으로"),
                ("카페·매장 분위기", "비 오는 날 영상을 TV·모니터에 띄워 두기"),
                ("멍 때리기", "창밖 빗방울을 보며 아무것도 하지 않는 시간"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>빗소리 화면 열기</b>를 누르면 칼렛멍 첫 화면에서 '🌧️ 비 오는 날' 버튼이 강조돼 있어요.",
                "강조된 '🌧️ 비 오는 날'을 누르면 빗방울 영상과 빗소리, 음악이 함께 켜져요.",
                "화면을 눌러 소리·음악 볼륨을 맞추고, 음악이 필요 없으면 '음악' 버튼으로 꺼요.",
                "타이머를 10·30·60분으로 설정하면 정한 시간이 지나고 '잘 쉬셨어요' 화면이 나와요.",
            ])),
        ],
        faq=[
            ("빗소리 백색소음은 어떻게 듣나요?",
             "위의 '빗소리 화면 열기'로 칼렛멍에 가서 '🌧️ 비 오는 날'을 누르면 창가 빗방울 영상과 빗소리가 함께 켜져요. 음악을 끄고 빗소리만 들을 수도 있어요."),
            ("화면은 진짜 영상인가요?",
             "네. 비 오는 날 유리창에 흐르는 빗방울 영상(Pexels 무료 라이선스)이 흘러요. 영상이 안 불러와지면 빗방울 그림과 효과로 대신 보여요."),
            ("음악 없이 빗소리만 들을 수 있나요?",
             "네. 조작 막대의 '음악' 버튼을 누르면 음악을 끄고 빗소리만 들을 수 있어요."),
            ("잠들기 전에 틀어 두려면 어떻게 하나요?",
             "타이머에서 30분이나 1시간을 고르면 정한 시간이 지난 뒤 화면이 '잘 쉬셨어요'로 바뀌어요. 소리가 크게 느껴지면 소리 볼륨을 줄여서 틀어 두세요."),
            ("무료인가요? 광고는 나오나요?",
             "네, 설치 없이 무료예요. 장면 위에는 광고를 띄우지 않고, 끝 화면에만 제휴 상품이 나와요."),
        ],
        related=["/calm", "/calm/fire", "/calm/bowl", "/calm#leaves", "/calm#waves"],
    ))

    pages.append(dict(
        tool="calm", out="calm/bowl.html", url="/calm/bowl", crumb="싱잉볼 명상",
        title="싱잉볼 명상 — 호흡 안내·싱잉볼 소리로 마음 다스리기 | CaretCalm 칼렛멍",
        desc="싱잉볼 명상 화면을 설치 없이 무료로 켭니다. 4초 들이쉬고 6초 내쉬는 호흡 원 안내, 싱잉볼 소리, 바흐 G선상의 아리아 등 잔잔한 음악, 10·30·60분 타이머.",
        h1="싱잉볼 명상 — 호흡 안내와 싱잉볼 소리",
        lead="원을 따라 <b>4초 들이쉬고 6초 내쉬는 호흡</b>에 싱잉볼 소리를 맞춰 두고 잠깐 마음을 가라앉혀 보세요. 화면 가운데 원이 커졌다 작아지며 호흡 박자를 알려 줘요.",
        safe="설치 없음 · 무료 · 장면 위에 광고 없음",
        app_name="싱잉볼 명상 화면", alt_name="CaretCalm 싱잉볼",
        app_desc="4초 들이쉬기·6초 내쉬기 호흡 안내와 싱잉볼 소리로 하는 무료 명상 웹 화면 (CaretCalm 칼렛멍)",
        cta=dict(title="싱잉볼 명상 화면으로 가기", text="열린 화면에서 '🔔 싱잉볼 명상'을 누르면 호흡 원과 싱잉볼 소리, 음악이 함께 켜져요.",
                 btns=[{"href": "/calm#bowl", "label": "싱잉볼 명상 열기 →"},
                       {"href": "/calm", "label": "칼렛멍 전체 보기"}]),
        body=[
            sec("싱잉볼 명상에 들어 있는 것", tbl(
                ["구성", "내용"],
                [["호흡 안내", "4초 들이쉬기 → 6초 내쉬기 (10초에 한 번). 가운데 원이 커졌다 작아지며 박자를 알려요"],
                 ["싱잉볼 소리", "20초마다 울리는 싱잉볼 소리 (음 높이 3가지를 번갈아), 은은한 저음 배경"],
                 ["기본 음악", "바흐 G선상의 아리아 · 사티 짐노페디 1번 · 쇼팽 녹턴 20번"],
                 ["화면", "싱잉볼 사진 위로 호흡 원과 잔물결이 퍼지는 모습"],
                 ["타이머", "10분 · 30분 · 60분 (끄기 가능)"]],
                note="싱잉볼 소리와 배경 소리는 브라우저가 직접 만들어 내요. 음악은 저작권이 풀린 위키미디어 공용 녹음만 재생해요.")),
            sec("호흡 따라 하기", (
                "<p>편하게 앉아 어깨의 힘을 빼고, 화면 가운데 원을 보세요.</p>"
                "<p><b>원이 커지는 4초 동안 코로 들이쉬고, 원이 작아지는 6초 동안 입으로 천천히 내쉬어요.</b> 숨을 참지 않아도 돼요. "
                "숨이 부족하면 조금 얕게, 어지러우면 잠깐 멈추고 평소 호흡으로 돌아오세요.</p>"
                "<p>20초마다 싱잉볼 소리가 울리면 그 소리가 사그라드는 동안 호흡에만 집중해 보세요. 5분만 해도 좋고, 익숙해지면 10분·20분으로 늘려 보세요.</p>")),
            sec("이럴 때 켜세요", uses([
                ("잠들기 전 마음 가라앉히기", "누워서 호흡 원을 따라 깊게 숨 쉬기"),
                ("아침 시작", "10분 타이머로 하루를 차분하게 시작"),
                ("집중이 안 될 때", "5분 호흡으로 머리 식히기"),
                ("명상이 처음일 때", "호흡 박자를 화면이 알려 줘서 따라 하기 쉬워요"),
            ])),
            sec("이렇게 쓰세요", steps([
                "위의 <b>싱잉볼 명상 열기</b>를 누르면 칼렛멍 첫 화면에서 '🔔 싱잉볼 명상' 버튼이 강조돼 있어요.",
                "강조된 '🔔 싱잉볼 명상'을 누르면 호흡 원과 싱잉볼 소리, 음악이 함께 켜져요.",
                "원이 커질 때 들이쉬고 작아질 때 내쉬며 호흡을 맞춰요.",
                "화면을 눌러 소리·음악 볼륨과 타이머(10·30·60분)를 맞춰요.",
            ])),
        ],
        faq=[
            ("싱잉볼 명상은 어떻게 켜나요?",
             "위의 '싱잉볼 명상 열기'로 칼렛멍에 가서 '🔔 싱잉볼 명상'을 누르면 호흡 원과 싱잉볼 소리, 음악이 함께 켜져요."),
            ("호흡은 어떻게 따라 하나요?",
             "화면 가운데 원이 커지는 4초 동안 들이쉬고, 원이 작아지는 6초 동안 내쉬어요. 10초에 한 번 반복되고, 숨을 참지 않아도 돼요."),
            ("싱잉볼 소리는 실제 녹음인가요?",
             "아니요. 싱잉볼과 배경 소리는 이 페이지가 브라우저에서 직접 합성해 내요. 음악만 위키미디어 공용의 퍼블릭 도메인·CC 녹음을 재생해요."),
            ("음악을 끄고 싱잉볼만 들을 수 있나요?",
             "네. 조작 막대의 '음악' 버튼을 누르면 음악을 끄고 싱잉볼 소리와 호흡 안내만 사용할 수 있어요."),
            ("무료인가요? 광고는 나오나요?",
             "네, 설치 없이 무료예요. 명상 화면 위에는 광고를 띄우지 않아요."),
        ],
        related=["/calm", "/calm/fire", "/calm/rain", "/calm#moktak", "/calm#space"],
    ))

    return pages


# ---------------------------------------------------------------- 생성·검사

def out_path(rel):
    return os.path.join(ROOT, rel)


def write_all(pages):
    for pg in pages:
        tool = TOOLS[pg["tool"]]
        html_out = render(tool, pg)
        p = out_path(pg["out"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(html_out)
        print("wrote", pg["out"])


def route_exists(urlpath):
    """정적 자산 라우팅: /x → x.html 또는 x/index.html (Cloudflare html_handling auto-trailing-slash)"""
    p = urlpath.strip("/")
    if p == "":
        return os.path.exists(out_path("index.html"))
    if p.startswith("api/") or p.startswith("admin"):
        return True
    return os.path.exists(out_path(p + ".html")) or os.path.exists(out_path(os.path.join(p, "index.html")))


def check(pages):
    errs = []
    warns = []
    # 1) 전체 HTML 의 title·canonical 중복 검사
    titles, canons = {}, {}
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "vendor", "apps", "tools", "tests")]
        for fn in sorted(files):
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, ROOT)
            if rel in ("admin.html", "404.html") or fn.startswith("google"):
                continue
            s = open(fp, encoding="utf-8").read()
            m = re.search(r"<title>(.*?)</title>", s, re.S)
            if not m:
                errs.append("title 없음: " + rel)
            else:
                t = m.group(1).strip()
                if t in titles:
                    errs.append("title 중복: %s == %s (%s)" % (rel, titles[t], t))
                titles[t] = rel
            cs = re.findall(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', s)
            if len(cs) > 1:
                errs.append("canonical 여러 개: " + rel)
            for c in cs:
                if c in canons:
                    errs.append("canonical 중복: %s == %s (%s)" % (rel, canons[c], c))
                canons[c] = rel

    # 2) 랜딩별 검사
    import html5lib  # noqa: F401  (설치돼 있으면 엄격 파서로 문법 검사)
    from lxml import html as LH

    for pg in pages:
        rel = pg["out"]
        url = SITE + pg["url"]
        fp = out_path(rel)
        if not os.path.exists(fp):
            errs.append("파일 없음: " + rel)
            continue
        s = open(fp, encoding="utf-8").read()
        doc = LH.document_fromstring(s)
        # HTML 문법 (html5lib 엄격 파서: 파싱 오류가 나면 ParseError)
        try:
            import html5lib as h5
            h5.HTMLParser(strict=True).parse(s)
        except Exception as e:  # noqa
            errs.append("HTML 문법: %s — %s" % (rel, str(e)[:120]))
        t = doc.find(".//title")
        if t is None or t.text != pg["title"]:
            errs.append("title 불일치: " + rel)
        h1s = doc.xpath("//h1")
        if len(h1s) != 1 or "".join(h1s[0].itertext()).strip() != pg["h1"]:
            errs.append("h1 불일치/개수: " + rel)
        desc = doc.xpath('//meta[@name="description"]/@content')
        if len(desc) != 1 or desc[0] != pg["desc"]:
            errs.append("description 불일치: " + rel)
        canon = doc.xpath('//link[@rel="canonical"]/@href')
        if canon != [url]:
            errs.append("canonical 불일치: %s %s" % (rel, canon))
        ogn = doc.xpath('//meta[@property="og:url"]/@content')
        if ogn != [url]:
            errs.append("og:url 불일치: " + rel)
        if not doc.xpath('//meta[@property="og:image"]/@content'):
            errs.append("og:image 없음: " + rel)
        if not doc.xpath('//script[@src="/share.js"]') or not doc.xpath('//script[@src="/hit.js"]'):
            errs.append("share.js/hit.js 없음: " + rel)
        # JSON-LD
        lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
        if len(lds) != 3:
            errs.append("JSON-LD 개수(3 기대): %s %d" % (rel, len(lds)))
        types = {}
        for raw in lds:
            try:
                o = json.loads(raw)
            except Exception as e:
                errs.append("JSON-LD 파싱 실패: %s — %s" % (rel, e))
                continue
            types[o.get("@type")] = o
        for need in ("WebApplication", "FAQPage", "BreadcrumbList"):
            if need not in types:
                errs.append("JSON-LD %s 없음: %s" % (need, rel))
        wa = types.get("WebApplication", {})
        if wa.get("url") != url or wa.get("@context") != "https://schema.org":
            errs.append("WebApplication url 불일치: " + rel)
        if wa.get("offers", {}).get("price") != "0":
            errs.append("WebApplication offers 누락: " + rel)
        fq = types.get("FAQPage", {}).get("mainEntity", [])
        if [(q.get("name"), q.get("acceptedAnswer", {}).get("text")) for q in fq] != [(q, a) for q, a in pg["faq"]]:
            errs.append("FAQPage가 화면 FAQ와 다름: " + rel)
        # 화면 FAQ details 개수·문구
        qs = ["".join(x.itertext()).strip() for x in doc.xpath('//section[@id="faq"]//summary')]
        if qs != [q for q, _ in pg["faq"]]:
            errs.append("화면 FAQ 질문 불일치: " + rel)
        bc = types.get("BreadcrumbList", {}).get("itemListElement", [])
        if len(bc) != 3 or bc[-1].get("item") != url or bc[1].get("item") != SITE + TOOLS[pg["tool"]]["hub"]:
            errs.append("BreadcrumbList 불일치: " + rel)
        # 내부 링크: 파일이 있어야 함
        for href in doc.xpath("//a/@href"):
            if href.startswith("/") and not href.startswith("//"):
                path = href.split("#")[0].split("?")[0]
                if not route_exists(path):
                    errs.append("내부 링크 대상 없음: %s → %s" % (rel, href))
            elif href.startswith("#") or href.startswith("http"):
                continue
            else:
                errs.append("상대 링크 사용(중첩 경로에서 깨질 수 있음): %s → %s" % (rel, href))
        # CTA 가 도구 페이지로 프리셋 파라미터와 함께 가는지
        hrefs = [b["href"] for b in pg["cta"]["btns"]]
        if not any(h.startswith(TOOLS[pg["tool"]]["hub"] + "?") or "#" in h for h in hrefs):
            errs.append("프리셋 CTA 없음: " + rel)
        # 다른 페이지(허브·형제)로 가는 링크 2개 이상
        rel_links = doc.xpath('//section[@id="related"]//a/@href')
        if len(rel_links) < 4:
            errs.append("관련 링크 부족: " + rel)
        # FAQ·본문 외에 중복 h1 없음 확인은 위에서 함

    # 3) sitemap 에 모든 랜딩이 2026-12-27 이후 날짜로 들어 있는지
    sm = open(out_path("sitemap.xml"), encoding="utf-8").read()
    for pg in pages:
        loc = SITE + pg["url"]
        m_lm = re.search(r'<loc>%s</loc><lastmod>(\d{4}-\d{2}-\d{2})</lastmod>' % re.escape(loc), sm)
        if not m_lm or m_lm.group(1) < TODAY:  # 처음 낸 날 이후로 고친 날짜는 괜찮다
            errs.append("sitemap 누락/날짜: " + loc)

    # 4) 허브 페이지가 랜딩을 링크하는지
    hubs = {"vat": "vat.html", "margin": "margin.html", "mask": "mask.html", "qr": "qr.html", "box": "box.html", "calm": "calm.html"}
    for tool, fn in hubs.items():
        s = open(out_path(fn), encoding="utf-8").read()
        for pg in pages:
            if pg["tool"] == tool and ('href="%s"' % pg["url"]) not in s:
                errs.append("허브(%s)가 %s 를 링크하지 않음" % (fn, pg["url"]))

    print("\n== 검사 결과 ==")
    print("랜딩 %d장 · 전체 HTML 파일 %d개" % (len(pages), len(titles)))
    print("title 중복 0 · canonical 중복 0" if not any("중복" in e for e in errs) else "중복 발견")
    if errs:
        print("오류 %d건:" % len(errs))
        for e in errs:
            print("  -", e)
        return False
    print("오류 0건 (HTML 문법 · JSON-LD 3종 · FAQ 일치 · 내부 링크 · sitemap · 허브 링크)")
    return True


def main():
    pages = PAGELIST()
    write_all(pages)
    if "--check" in sys.argv:
        ok = check(pages)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
