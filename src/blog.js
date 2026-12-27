// 칼렛소프트 블로그 (caretsoft.co.kr/blog) — 글은 D1 blog_posts에 있고, 관리자 '블로그' 탭에서 쓴다.
//  - 공개: /blog/ 목록, /blog/<slug>/ 글, /api/blog/latest (홈 '사용 팁' 카드)
//  - sitemap.xml · rss.xml 에 발행한 글을 덧붙인다 (IndexNow 크론도 이 사이트맵을 쓴다)
//  - 마크다운은 여기서 직접 바꾼다. 원고 안의 HTML은 쓸 수 없다(<kbd>만 허용).
//  - 글 상세 하단 댓글은 src/comments.js (D1 blog_comments, /api/blog/comments, /comments.js)

import { commentsAdmin } from './comments.js';

export const BLOG_SCHEMA = [
  `CREATE TABLE IF NOT EXISTS blog_posts (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE, title TEXT, description TEXT,
     category TEXT, body TEXT, image TEXT, keywords TEXT, status TEXT DEFAULT 'draft', published TEXT, updated_day TEXT,
     views INTEGER DEFAULT 0, author TEXT, created INTEGER, updated INTEGER)`,
  `CREATE INDEX IF NOT EXISTS blog_pub ON blog_posts (status, published)`,
];
export const CATS = { capture: "캡처", image: "이미지", pdf: "PDF", zip: "압축", care: "PC·휴대폰 점검", view: "사진 보기·인쇄", record: "화면 녹화", sheet: "엑셀", dup: "PC 정리", box: "택배·포장", seller: "셀러 도구", tip: "업무 팁", news: "칼렛소프트 소식" };
const SITE = "https://caretsoft.co.kr";
const APPS = { capture: ["CaretCapture", "칼렛캡처 · 무료 화면 캡처"], image: ["CaretImage", "칼렛이미지 · 사진 크기·용량 한 번에"], pdf: ["CaretPDF", "칼렛PDF · 내 PC에서 PDF 편집"], zip: ["CaretZip", "칼렛압축 · 압축 풀기·압축하기, 한글 깨짐 해결"], care: ["CaretCare", "칼렛케어 · PC 보안 점검·용량 정리"], view: ["CaretView", "칼렛뷰 · 광고 없는 사진 뷰어·편집·인쇄"], record: ["CaretRecord", "칼렛녹화 · 화면 녹화·소리까지 MP4"], sheet: ["CaretSheet", "칼렛시트 · 엑셀 합치기·나누기"], dup: ["CaretDup", "칼렛정리 · 중복 사진·큰 파일 정리"] };
const DISCLOSURE = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
const DISCLOSURE_TOSS = "이 포스팅은 토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
const TOSS_LINK = /https:\/\/(toss\.im\/_m\/|toss\.shopping\/)/;
const kst = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------------------------------------------------------------- 마크다운
function safeUrl(u) {
  u = String(u || "").trim();
  if (/^(https?:\/\/|\/(?!\/)|#)/i.test(u)) return u.replace(/"/g, "%22");
  return "#";
}
function inline(s) {
  // 코드 조각을 먼저 빼 두고, 나머지를 이스케이프한 뒤 표기를 바꾼다
  const codes = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => `\u0000${codes.push(c) - 1}\u0000`);
  s = esc(s);
  s = s.replace(/&lt;kbd&gt;(.+?)&lt;\/kbd&gt;/g, "<kbd>$1</kbd>");
  s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, a, u) => `<img src="${safeUrl(u.replace(/&amp;/g, "&"))}" alt="${a}" loading="lazy">`);
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => {
    const href = safeUrl(u.replace(/&amp;/g, "&"));
    const ext = /^https?:\/\//.test(href) && !href.startsWith(SITE);
    const sp = /coupang\.com|coupa\.ng/.test(href) || TOSS_LINK.test(href) ? "sponsored noopener" : "noopener";
    return `<a href="${href.replace(/&/g, "&amp;")}"${ext ? ` target="_blank" rel="${sp}"` : ""}>${t}</a>`;
  });
  s = s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>");
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${esc(codes[+i])}</code>`);
}
function shortcode(name, arg) {
  if (name === "download" && APPS[arg]) return `<div class="dl"><div><b>${APPS[arg][0]}</b> · ${APPS[arg][1]}<br><small>윈도우 10·11 · 개인·기업 모두 무료 · 회원가입 없음</small></div><a class="btn" href="/download/${arg}?from=blog">무료 다운로드</a></div>`;
  if (name === "guide" && APPS[arg]) return `<p class="more"><a href="/${arg}">${APPS[arg][0]} 자세한 사용법 보기 →</a></p>`;
  if (name === "phone") return `<div class="dl"><div><b>휴대폰 점검 체크리스트</b><br><small>안드로이드·아이폰 · 설치 없이 10분 · 무료</small></div><a class="btn" href="/phone?from=blog">점검 시작</a></div>`;
  if (name === "box") return `<div class="dl"><div><b>CaretBox 택배박스 계산기</b><br><small>상품 크기만 넣으면 딱 맞는 박스를 찾아드려요 · 설치 없음</small></div><a class="btn" href="/box?from=blog">박스 찾기</a></div>`;
  if (name === "margin") return `<div class="dl"><div><b>CaretMargin 마진 계산기</b><br><small>스마트스토어·쿠팡 수수료·부가세·택배비 빼고 한 개당 순이익 · 설치 없음</small></div><a class="btn" href="/margin?from=blog">계산하기</a></div>`;
  if (name === "mask") return `<div class="dl"><div><b>CaretMask 개인정보 가리기</b><br><small>신분증·통장 사본 주민번호·계좌 자동으로 가리기 · 서버 업로드 없음</small></div><a class="btn" href="/mask?from=blog">가리러 가기</a></div>`;
  if (name === "qr") return `<div class="dl"><div><b>CaretQR QR·바코드·라벨</b><br><small>와이파이 QR, 상품 바코드, 취급주의·유통기한 라벨 인쇄 · 설치 없음</small></div><a class="btn" href="/qr?from=blog">만들기</a></div>`;
  if (name === "tip" || name === "warn") return `<div class="${name}"><p>${inline(arg)}</p></div>`;
  if (name === "aff") return AFF_MARK; // 제휴 상품 카드 자리: blogPost 가 글 분류에 맞는 자리로 바꾼다
  return `<p>${esc(`[[${name}${arg ? ":" + arg : ""}]]`)}</p>`;
}
// 글 상세의 제휴 상품 카드: 글 분류와 같은 이름의 사용법 페이지 자리(capture·pdf…) 상품을 먼저 쓰고, 비어 있으면 blog 자리 상품.
// 기본은 본문이 끝난 바로 뒤(댓글·함께 보면 좋은 글보다 위)에 3장. 본문에 [[aff]] 를 두면 그 자리에 한 번만 나온다.
const AFF_MARK = "<!--aff-->";
const AFF_CAT_SLOT = { capture: "capture", image: "image", pdf: "pdf", zip: "zip", care: "care", view: "view", record: "record", sheet: "sheet", dup: "dup", box: "box", seller: "margin" };
export function affBlock(cat) {
  const slot = AFF_CAT_SLOT[cat] || "blog";
  const title = cat === "box" ? "포장할 때 함께 쓰면 좋은 도구" : "이 글과 함께 쓰면 좋은 PC 소품";
  return `<div class="aff aff-post" data-slot="${slot}"${slot === "blog" ? "" : ' data-fallback="blog"'} data-max="3" data-title="${title}"></div>`;
}
export function placeAff(articleHtml, cat) {
  const i = articleHtml.indexOf(AFF_MARK);
  if (i < 0) return { article: articleHtml, after: affBlock(cat) };
  const rest = articleHtml.slice(i + AFF_MARK.length).split(AFF_MARK).join("");
  return { article: articleHtml.slice(0, i) + affBlock(cat) + rest, after: "" };
}
export function markdown(src) {
  const lines = String(src || "").replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^\s*\[\[([a-z]+)(?::(.*))?\]\]\s*$/))) { out.push(shortcode(m[1], (m[2] || "").trim())); i++; continue; }
    if (l.startsWith("```")) {
      const buf = []; i++;
      while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]);
      i++; out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`); continue;
    }
    if ((m = l.match(/^(#{2,4})\s+(.*)$/))) { const n = m[1].length; out.push(`<h${n}>${inline(m[2])}</h${n}>`); i++; continue; }
    if (/^\s*>/.test(l)) {
      const buf = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, ""));
      out.push(`<blockquote><p>${buf.map(inline).join("<br>")}</p></blockquote>`); continue;
    }
    if (/^\|.*\|\s*$/.test(l) && i + 1 < lines.length && /^\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
      const row = (x) => x.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const head = row(l); i += 2; const body = [];
      while (i < lines.length && /^\|.*\|\s*$/.test(lines[i])) body.push(row(lines[i++]));
      out.push(`<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
      continue;
    }
    if ((m = l.match(/^\s*([-*]|\d+\.)\s+/))) {
      const ol = /\d/.test(m[1]); const items = [];
      while (i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i])) {
        let it = lines[i++].replace(/^\s*([-*]|\d+\.)\s+/, "");
        while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*([-*]|\d+\.)\s+/.test(lines[i])) it += " " + lines[i++].trim();
        items.push(`<li>${inline(it)}</li>`);
      }
      out.push(`<${ol ? "ol" : "ul"}>${items.join("")}</${ol ? "ol" : "ul"}>`); continue;
    }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^(#{2,4}\s|```|\s*>|\s*([-*]|\d+\.)\s+|\s*\[\[)/.test(lines[i]) && !/^\|.*\|\s*$/.test(lines[i])) buf.push(lines[i++]);
    out.push(`<p>${buf.map(inline).join("<br>")}</p>`);
  }
  let html = out.join("\n");
  if (TOSS_LINK.test(html)) html = `<p class="disc">${DISCLOSURE_TOSS}</p>\n` + html;
  if (/coupang\.com|coupa\.ng/.test(html)) html = `<p class="disc">${DISCLOSURE}</p>\n` + html;
  return html;
}

// ---------------------------------------------------------------- 화면
const CSS = `:root{--ink:#121417;--sub:#3f454e;--mute:#6b7079;--bg:#f6f7f5;--line:#e3e5e0;--mint:#12b886;--mint-d:#0c8f68;--mint-l:#dff7ee;--warn:#fff4d6}
*{box-sizing:border-box}body{margin:0;font-family:'Noto Sans KR',system-ui,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;font-size:17px;line-height:1.85}
a{color:var(--mint-d)}
header{position:sticky;top:0;z-index:5;background:rgba(246,247,245,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
header .in{max-width:1100px;margin:0 auto;padding:0 24px;height:64px;display:flex;align-items:center;justify-content:space-between}
header nav a{color:var(--sub);text-decoration:none;font-size:15px;margin-left:20px}
header nav a.cta{background:var(--ink);color:#fff;padding:9px 16px;border-radius:10px;font-weight:700}
main{max-width:760px;margin:0 auto;padding:44px 24px 100px}main.wide{max-width:1100px}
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
/* 블로그 목록: 카드 피드 — 행 우선 CSS 그리드(4/3/2/1열). 시각적 읽기 순서 = DOM 순서라 제휴 카드 자리 계산(aff.js: planFeed)이 그대로 맞는다.
   (CSS 다단 columns 는 세로로 먼저 채워져 첫 줄에 제휴 카드가 나란히 붙는 문제가 있어 그리드로 바꿨다.) */
.feed-note{margin-top:18px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 16px;font-size:13px;color:var(--mute);line-height:1.6}
.feed-note[hidden]{display:none}.feed-note b{display:inline-block;font-size:12px;letter-spacing:.2px;color:var(--sub);margin-right:8px}.feed-note p{margin:0}
.feed{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-flow:row;gap:20px;align-items:start;margin-top:22px}
.pin{display:block;width:100%;margin:0;background:#fff;border:1px solid var(--line);border-radius:18px;overflow:hidden;color:var(--ink);text-decoration:none;line-height:1.55;transition:border-color .15s,box-shadow .15s,transform .15s}
.pin:hover{border-color:var(--mint);box-shadow:0 12px 28px rgba(18,20,23,.09);transform:translateY(-2px)}
.pin-img{display:block;background:#eef0ec;line-height:0}
.pin-img img{display:block;width:100%;height:auto}
.pin-body{display:block;padding:14px 16px 16px}
.pin-chips{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.pin-chips .chip{display:inline-block;font-size:11.5px;font-weight:700;line-height:1.5;border-radius:999px;padding:1px 9px;background:var(--mint-l);color:var(--mint-d);white-space:nowrap}
.pin-chips .chip.prog{background:#f1f3ef;color:var(--sub);font-weight:500}
.pin-chips .chip.ad{background:var(--ink);color:#fff;letter-spacing:.3px}
.pin-chips .chip.adpick{background:var(--warn);color:#7a5a00}
.pin-chips .chip.prov{background:#fff;border:1px solid var(--line);color:var(--sub);font-weight:500}
.pin-t{display:block;font-size:17px;line-height:1.42;letter-spacing:-.4px;font-weight:800;margin:8px 0 0}
.pin-d{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:6px 0 0;font-size:13.5px;line-height:1.62;color:var(--sub)}
.pin-m{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-top:12px;font-size:12.5px;color:var(--mute)}
/* 피드에 섞여 들어오는 제휴 상품 카드 (aff.js 가 /api/aff?slot=blog 상품으로 만든다) */
.pin.aff-pin{border-style:dashed;border-color:#cdd4cb;background:linear-gradient(180deg,#fff 0%,#f9fbf8 100%)}
.pin.aff-pin:hover{border-color:var(--mint)}
.aff-pin .pin-img{display:grid;place-items:center;aspect-ratio:1/1;background:#f4f5f3;overflow:hidden}
.aff-pin .pin-img img{width:100%;height:100%;object-fit:contain}
.aff-pin .pin-t{font-size:16px;line-height:1.45}
.aff-pin .pin-d{-webkit-line-clamp:3;font-size:13px;color:#3f454e}
.aff-pin .pin-go{display:block;margin-top:12px;padding-top:10px;border-top:1px solid var(--line);font-size:13.5px;font-weight:700;color:var(--mint-d)}
@media(max-width:1099px){.feed{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:767px){main.wide{padding:28px 16px 72px}.feed{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:16px}.pin{border-radius:14px}.pin-body{padding:11px 12px 13px}.pin-t{font-size:15px;margin-top:6px}.pin-d{font-size:12.5px;line-height:1.55}.pin-m{font-size:11.5px;margin-top:9px}.pin-chips{gap:4px}.pin-chips .chip{font-size:10.5px;padding:1px 7px}.aff-pin .pin-t{font-size:14px}.aff-pin .pin-d{font-size:12px}.aff-pin .pin-go{font-size:12.5px;margin-top:9px;padding-top:8px}}
@media(max-width:359px){.feed{grid-template-columns:minmax(0,1fr)}}
.cats{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}.cats a{background:#fff;border:1px solid var(--line);border-radius:999px;padding:4px 14px;font-size:14px;color:var(--sub);text-decoration:none}
.cats a.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.empty{background:#fff;border:1px dashed var(--line);border-radius:16px;padding:40px;text-align:center;color:var(--mute)}
.related{margin-top:60px;border-top:1px solid var(--line);padding-top:24px}.related b{font-size:15px}
.house{display:flex;align-items:center;gap:16px;background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 20px;margin-top:40px;color:var(--ink);text-decoration:none;line-height:1.5}
.house .tag{font-size:11px;color:var(--mute);border:1px solid var(--line);border-radius:5px;padding:1px 6px;flex:none}
.house small{display:block;color:var(--sub);font-size:14px}
.house .go{margin-left:auto;color:var(--mint-d);font-weight:700;white-space:nowrap}
@media(max-width:560px){.house{flex-wrap:wrap}.house .go{margin-left:0}}
footer{border-top:1px solid var(--line);padding:36px 24px;text-align:center;font-size:13px;color:var(--mute);line-height:1.8}
@media(max-width:700px){h1{font-size:28px}article h2{font-size:22px}header nav a:not(.cta){display:none}}
.views{color:var(--mute)}
.pager{display:flex;justify-content:space-between;margin-top:26px}
blockquote{margin:18px 0;padding:10px 18px;border-left:4px solid var(--mint);background:#fff;border-radius:0 12px 12px 0;color:var(--sub)}
pre{background:#1b1d23;color:#e9ecef;border-radius:12px;padding:14px 16px;overflow:auto;font-size:14px;line-height:1.6}pre code{background:none;padding:0;color:inherit}
.comments{margin-top:56px;border-top:1px solid var(--line);padding-top:28px}
.cm-head{display:flex;align-items:baseline;gap:8px}.cm-head h2{font-size:22px;margin:0;letter-spacing:-.5px}.cm-count{font-size:15px;font-weight:700;color:var(--mint-d)}
.cm-form{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin-top:14px}
.cm-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.comments input[type=text],.comments input[type=password],.comments textarea{width:100%;font:inherit;font-size:15px;line-height:1.6;color:var(--ink);background:#fafbf9;border:1px solid var(--line);border-radius:10px;padding:10px 12px;outline:none}
.comments input:focus,.comments textarea:focus{border-color:var(--mint);background:#fff}
.cm-form textarea{margin-top:10px;min-height:96px;resize:vertical}
.cm-hp{position:absolute!important;left:-9999px!important;width:1px!important;height:1px!important;opacity:0;pointer-events:none}
.cm-foot{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-top:10px}
.cm-right{display:flex;align-items:center;gap:12px;margin-left:auto}
.cm-msg{font-size:14px;color:var(--mute)}.cm-msg.err{color:#e03131}.cm-msg.ok{color:var(--mint-d)}
.cm-len{font-size:13px;color:var(--mute);white-space:nowrap}
.cm-submit{background:var(--mint);color:#fff;border:0;border-radius:10px;padding:10px 20px;font:inherit;font-weight:700;cursor:pointer}
.cm-submit:hover{background:var(--mint-d)}.cm-submit:disabled{opacity:.6;cursor:default}
.cm-list{margin-top:18px;display:grid;gap:10px}
.cm-item{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.cm-item-h{display:flex;align-items:center;gap:8px}.cm-author{font-weight:700;font-size:15px}.cm-date{color:var(--mute);font-size:13px}
.cm-del{margin-left:auto;background:none;border:0;color:var(--mute);font:inherit;font-size:13px;cursor:pointer;padding:2px 4px}.cm-del:hover{color:#e03131}
.cm-body{margin-top:6px;white-space:pre-wrap;word-break:break-word;line-height:1.7;font-size:15px;color:var(--sub)}
.cm-empty{color:var(--mute);font-size:14px;margin:0;padding:12px 2px}
.cm-delbox{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:10px}
.cm-delbox[hidden],.cm-del[hidden]{display:none}
.cm-delbox input{flex:1;min-width:120px;max-width:220px;padding:7px 10px;font-size:14px}
.cm-delbox button{font:inherit;font-size:13px;border-radius:8px;padding:7px 12px;cursor:pointer;border:1px solid var(--line);background:#fff;color:var(--sub)}
.cm-del-ok{background:#e03131!important;border-color:#e03131!important;color:#fff!important}
.cm-del-msg{font-size:13px;color:#e03131}
@media(max-width:560px){.cm-row{grid-template-columns:1fr}}`;

/* 칼렛스토어 하우스 배너 (블로그: utm_medium=blog_banner, utm_campaign=글 주소) */
function house(campaign) {
  const u = `https://www.caretstore.co.kr/?utm_source=caretsoft&amp;utm_medium=blog_banner&amp;utm_campaign=${encodeURIComponent(campaign)}`;
  return `<a class="house" href="${u}" target="_blank" rel="noopener"><span class="tag">광고</span><div><b>국내 1위 친환경 패키지 솔루션, 칼렛스토어</b><small>박스·봉투·테이프·완충재부터 소량 맞춤 제작까지</small></div><span class="go">보러 가기 →</span></a>`;
}
function page({ title, desc, url, body, image, type = "website", ld, robots }) {
  const lds = ld ? (Array.isArray(ld) ? ld : [ld]) : [];
  return `<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
${robots ? `<meta name="robots" content="${esc(robots)}">` : ""}
<meta property="og:type" content="${type}">
<meta property="og:site_name" content="caretsoft 칼렛소프트">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:image" content="${esc(image || SITE + "/og_main.jpg")}">
<meta property="og:url" content="${url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/brand/caretsoft_180.png">
<link rel="canonical" href="${url}">
<link rel="alternate" type="application/rss+xml" title="caretsoft" href="${SITE}/rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap" rel="stylesheet">
${lds.map((x) => `<script type="application/ld+json">${JSON.stringify(x).replace(/</g, "\\u003c")}</script>`).join("\n")}
<style>${CSS}</style>
</head>
<body>
<header><div class="in">
<a href="/"><img src="/brand/caretsoft_wordmark.svg" alt="caretsoft 칼렛소프트" height="40"></a>
<nav><a href="/">프로그램</a><a href="/blog/">블로그</a><a href="/box">박스 계산기</a><a class="cta" data-dlmenu="short" href="/#tools">무료 다운로드</a></nav>
</div></header>
${body}
<footer>
<img src="/brand/caretsoft_wordmark.svg" alt="caretsoft" height="24"><br>
㈜칼렛바이오 · 대표 권영삼 · 사업자등록번호 543-81-01280 · 문의 cs@caretbio.com<br>
서울특별시 영등포구 선유서로25길 28, 10층 1001·1002호 (영등포 디스테이트) · © 2026 caretsoft<br>
<a href="/terms">이용약관</a> · <a href="/privacy"><b>개인정보처리방침</b></a> · <a href="/licenses">오픈소스 라이선스</a>
</footer>
<script src="/hit.js" defer></script><script src="/aff.js" defer></script><script src="/dlmenu.js" defer></script><script src="/dlnote.js" defer></script>
</body>
</html>`;
}
const fullImg = (u) => (u && u.startsWith("/") ? SITE + u : u);
const korDate = (d) => { const [y, m, dd] = String(d).split("-"); return `${y}년 ${+m}월 ${+dd}일`; };
// HTML 조각 → 사람이 읽는 글자만 (구조화 데이터용)
const stripTags = (s) => String(s ?? "").replace(/<br\s*\/?>/gi, " ").replace(/<[^>]+>/g, " ")
  .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'")
  .replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
const wordCount = (html) => { const t = stripTags(html); return t ? t.split(/\s+/).length : 0; };
// 본문 '자주 묻는 질문' 절의 <p><b>Q. …</b><br>답</p> 를 FAQPage 구조화 데이터로 바꾼다.
// (화면에 실제로 보이는 질문·답만 넣는다 — 없는 내용을 지어내지 않는다)
export function faqsFromHtml(articleHtml) {
  const h = String(articleHtml || "");
  const head = h.search(/<h2[^>]*>[^<]*자주 묻는 질문[^<]*<\/h2>/);
  if (head < 0) return [];
  const after = head + h.slice(head).indexOf("</h2>") + 5;
  const tail = h.slice(after).search(/<h2[\s>]/);
  const sec = tail < 0 ? h.slice(after) : h.slice(after, after + tail);
  const out = [];
  const re = /<p>\s*<b>\s*Q\s*[.．:：]\s*([\s\S]*?)<\/b>\s*(?:<br\s*\/?>)?\s*([\s\S]*?)<\/p>/g;
  let m;
  while ((m = re.exec(sec))) {
    const q = stripTags(m[1]), a = stripTags(m[2]);
    if (q.length >= 2 && a.length >= 2) out.push({ "@type": "Question", name: q, acceptedAnswer: { "@type": "Answer", text: a } });
  }
  return out;
}
// 분류별 목록 페이지 소개말 (검색 결과에 보이는 설명·h1·lead 에 함께 쓴다)
const CAT_DESC = {
  capture: "무료 화면 캡처 프로그램 칼렛캡처의 사용법과 스크롤 캡처·긴 웹페이지 저장 팁을 모았습니다.",
  image: "사진 용량 줄이기, 형식 변환, 배경 지우기(누끼) 같은 무료 이미지 도구 사용법을 모았습니다.",
  pdf: "PDF 합치기·나누기·용량 줄이기를 무료 프로그램으로 하는 방법을 모았습니다.",
  zip: "무료 압축 풀기와 압축 파일의 한글 파일명 깨짐 해결 방법을 모았습니다.",
  care: "PC 보안 점검·용량 정리와 휴대폰 점검 체크리스트를 모았습니다.",
  view: "광고 없는 사진 뷰어로 사진 보기·편집·인쇄하는 방법을 모았습니다.",
  record: "무료 화면 녹화로 PC 소리까지 담는 방법과 녹화 팁을 모았습니다.",
  sheet: "엑셀·CSV 합치기와 나누기, 한글 깨짐 해결 방법을 모았습니다.",
  dup: "중복 사진 지우기, C드라이브 용량 정리, 다운로드 폴더 정리 방법을 모았습니다.",
  box: "택배박스 크기 고르기와 부피·무게 계산 팁을 모았습니다.",
  seller: "스마트스토어·쿠팡 마진 계산, 개인정보 가리기, QR·라벨 인쇄 같은 셀러 실무 팁을 모았습니다.",
  tip: "PC·업무를 빨리 끝내는 실무 팁을 모았습니다.",
  news: "칼렛소프트 프로그램 업데이트 소식을 모았습니다.",
};
const BLOG_LD = { "@type": "Blog", "@id": SITE + "/blog/#blog", name: "칼렛소프트 블로그", url: SITE + "/blog/",
  inLanguage: "ko", publisher: { "@type": "Organization", name: "caretsoft (㈜칼렛바이오)", url: SITE } };
const blogCrumb = () => ({ "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [
  { "@type": "ListItem", position: 1, name: "홈", item: SITE + "/" },
  { "@type": "ListItem", position: 2, name: "블로그", item: SITE + "/blog/" }] });
const html = (s, status = 200, extra = {}) => new Response(s, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300", ...extra } });

// 목록용 컬럼: 본문(body)만 뺀 모든 칸. published() 가 돌려주는 필드 계약은 그대로다.
const LIST_COLS = "id, slug, title, description, category, published, updated_day, image, views, keywords, status, author, created, updated";
async function published(env, extra = "", ...args) {
  return (await env.DB.prepare(`SELECT ${LIST_COLS} FROM blog_posts WHERE status='published' AND published<=? ${extra} ORDER BY published DESC, id DESC`).bind(kst(), ...args).all()).results;
}
// 같은 분류 먼저, 나머지 분류를 뒤에 채워 최대 3편 (본문 없이) — 글 상세 '함께 보면 좋은 글'
async function relatedPosts(env, p, exclude = new Set()) {
  const q = (cmp) => env.DB.prepare(`SELECT id, slug, title, category FROM blog_posts
    WHERE status='published' AND published<=? AND id!=? AND category${cmp}? ORDER BY published DESC, id DESC LIMIT 12`)
    .bind(kst(), p.id, p.category).all().then((r) => r.results || []);
  const [same, other] = await Promise.all([q("="), q("!=")]);
  // 본문에서 이미 링크한 글은 빼고 다른 글을 채운다(같은 링크가 두 번 찍히지 않고 내부 링크가 넓어진다)
  return [...same, ...other].filter((x) => !exclude.has(x.slug)).slice(0, 3);
}

export async function blogRoute(req, env, ctx, path) {
  if (path === "/blog") return Response.redirect(new URL("/blog/", req.url).toString(), 301);
  if (path === "/blog/") return blogIndex(req, env);
  const m = path.match(/^\/blog\/([a-z0-9-]{1,80})(\/?)$/);
  if (!m) return null;
  if (!m[2]) return Response.redirect(new URL(`/blog/${m[1]}/`, req.url).toString(), 301);
  return blogPost(req, env, ctx, m[1]);
}

// 목록 카드 한 장: 썸네일(있을 때만, 비율 그대로) → 분류·프로그램 칩 → 제목 → 2줄 요약 → 날짜·조회수
function pinCard(p) {
  const img = p.image ? `<div class="pin-img"><img src="${esc(p.image)}" width="1200" height="630" alt="" loading="lazy" decoding="async"></div>` : "";
  const prog = APPS[p.category] ? `<span class="chip prog">${esc(APPS[p.category][0])}</span>` : "";
  const views = p.views == null ? "" : `<span class="pin-v">조회 ${Number(p.views).toLocaleString("ko-KR")}</span>`;
  return `<a class="pin" href="/blog/${p.slug}/">${img}<div class="pin-body">
<div class="pin-chips"><span class="chip">${esc(CATS[p.category] || "")}</span>${prog}</div>
<h2 class="pin-t">${esc(p.title)}</h2><p class="pin-d">${esc(p.description)}</p>
<div class="pin-m"><time datetime="${esc(p.published)}">${esc(String(p.published || "").replace(/-/g, "."))}</time>${views}</div></div></a>`;
}

async function blogIndex(req, env) {
  const c = new URL(req.url).searchParams.get("c");
  const all = env.DB ? await published(env) : [];
  const posts = CATS[c] ? all.filter((p) => p.category === c) : all;
  const cats = Object.entries(CATS).filter(([k]) => all.some((p) => p.category === k))
    .map(([k, v]) => `<a href="/blog/?c=${k}"${c === k ? ' class="on"' : ""}>${v}</a>`).join("");
  // 카드 사이에 제휴 상품 카드를 섞어 넣는다(aff.js): 2·3개마다 1장, 행 우선 그리드에서 가로·세로로 붙지 않는 자리에 놓고, 대가성 문구는 feedNote 에 자동으로 채워진다.
  // 피드 하단에 따로 두던 slot=blog 제휴 섹션은 중복이라 없앴다(글 상세 페이지 하단 배너는 그대로).
  const feed = posts.length
    ? `<div class="feed-note" id="feedNote" hidden></div>
<div class="feed" id="blogFeed" data-aff-slot="blog" data-aff-every="2,3" data-aff-note="feedNote">${posts.map(pinCard).join("")}</div>`
    : `<div class="empty">첫 글을 준비하고 있어요. 그동안 <a href="/capture">캡처</a> · <a href="/image">이미지</a> · <a href="/pdf">PDF</a> 사용법을 먼저 보세요.</div>`;
  const cat = CATS[c] ? c : "";
  const h1 = cat ? `${CATS[cat]} 글 모음` : "칼렛소프트 블로그";
  const lead = cat ? (CAT_DESC[cat] || `${CATS[cat]} 글을 모았습니다.`) : "캡처, 사진, PDF, 택배 포장까지. PC 업무를 빨리 끝내는 방법을 씁니다.";
  const body = `<main class="wide"><h1>${h1}</h1><p class="lead">${lead}</p>
<div class="cats"><a href="/blog/"${cat ? "" : ' class="on"'}>전체</a>${cats}</div>
${feed}
${house("blog_list")}</main>`;
  const pageUrl = `${SITE}/blog/${cat ? "?c=" + cat : ""}`;
  const ld = cat ? [
    { "@context": "https://schema.org", "@type": "CollectionPage", name: `${CATS[cat]} 글 모음`, url: pageUrl, description: lead, inLanguage: "ko", isPartOf: BLOG_LD },
    { ...blogCrumb(), itemListElement: [...blogCrumb().itemListElement, { "@type": "ListItem", position: 3, name: CATS[cat], item: pageUrl }] },
  ] : [
    { "@context": "https://schema.org", ...BLOG_LD, description: "캡처, 사진 용량 줄이기, PDF 합치기, 택배박스 고르기까지. 칼렛소프트가 PC 업무를 빨리 끝내는 방법을 알려드려요." },
    blogCrumb(),
  ];
  return html(page({ title: cat ? `${CATS[cat]} 글 모음 | 칼렛소프트 블로그` : "칼렛소프트 블로그 — PC 업무 꿀팁과 무료 프로그램 사용법",
    desc: cat ? lead : "캡처, 사진 용량 줄이기, PDF 합치기, 택배박스 고르기까지. 칼렛소프트가 PC 업무를 빨리 끝내는 방법을 알려드려요.",
    url: pageUrl, body, ld, robots: "max-image-preview:large" }));
}

async function blogPost(req, env, ctx, slug) {
  const preview = new URL(req.url).searchParams.get("preview");
  const p = env.DB && (await env.DB.prepare("SELECT * FROM blog_posts WHERE slug=?").bind(slug).first());
  const live = p && p.status === "published" && p.published <= kst();
  if (!p || (!live && !(preview && preview === (await previewKey(env, p))))) {
    const nf = await env.ASSETS.fetch(new Request(new URL("/404.html", req.url)));
    return new Response(nf.body, { status: 404, headers: nf.headers });
  }
  if (live) ctx.waitUntil(env.DB.prepare("UPDATE blog_posts SET views=views+1 WHERE id=?").bind(p.id).run().catch(() => null));
  const url = `${SITE}/blog/${p.slug}/`;
  const aff = placeAff(markdown(p.body), p.category);
  // 본문에서 이미 링크한 글의 주소(절대·상대 모두) — '함께 보면 좋은 글'에서 겹치지 않게
  const linked = new Set([...aff.article.matchAll(/href="(?:https?:\/\/(?:www\.)?caretsoft\.co\.kr)?\/blog\/([a-z0-9-]{1,80})\/"/g)].map((m) => m[1]));
  const rel = live ? await relatedPosts(env, p, linked) : [];
  const faqs = faqsFromHtml(aff.article);
  const ldList = [{
    "@context": "https://schema.org", "@type": "BlogPosting", headline: p.title, description: p.description,
    datePublished: p.published, dateModified: p.updated_day || p.published, image: fullImg(p.image) || SITE + "/og_main.jpg", url,
    mainEntityOfPage: { "@type": "WebPage", "@id": url }, inLanguage: "ko", articleSection: CATS[p.category] || undefined,
    wordCount: wordCount(aff.article), keywords: p.keywords || undefined,
    author: { "@type": "Organization", name: "caretsoft 칼렛소프트", url: SITE + "/" },
    publisher: { "@type": "Organization", name: "caretsoft (㈜칼렛바이오)", url: SITE, logo: { "@type": "ImageObject", url: SITE + "/brand/caretsoft_180.png" } },
    isPartOf: BLOG_LD,
  },
  { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [
    { "@type": "ListItem", position: 1, name: "홈", item: SITE + "/" },
    { "@type": "ListItem", position: 2, name: "블로그", item: SITE + "/blog/" },
    { "@type": "ListItem", position: 3, name: CATS[p.category] || "글", item: `${SITE}/blog/?c=${p.category}` },
    { "@type": "ListItem", position: 4, name: p.title, item: url },
  ] }];
  if (faqs.length) ldList.push({ "@context": "https://schema.org", "@type": "FAQPage", mainEntity: faqs });
  const commentSection = live ? `<section class="comments" id="comments" data-slug="${esc(p.slug)}">
<div class="cm-head"><h2>댓글</h2><span class="cm-count" id="cmCount">0</span></div>
<form class="cm-form" id="cmForm" autocomplete="off">
<div class="cm-row"><input type="text" id="cmAuthor" name="author" maxlength="20" placeholder="닉네임 (1~20자)" required aria-label="닉네임"><input type="password" id="cmPw" name="password" maxlength="100" placeholder="비밀번호 (4자 이상, 삭제할 때 필요)" autocomplete="new-password" required aria-label="비밀번호"></div>
<textarea id="cmContent" name="content" maxlength="1000" rows="4" placeholder="서로 배려하는 댓글을 남겨 주세요." required aria-label="댓글 내용"></textarea>
<input type="text" id="cmHp" name="website" class="cm-hp" tabindex="-1" autocomplete="off" aria-hidden="true">
<div class="cm-foot"><span class="cm-msg" id="cmMsg"></span><span class="cm-right"><span class="cm-len" id="cmLen">0 / 1000</span><button class="cm-submit" id="cmSubmit" type="submit">댓글 등록</button></span></div>
</form>
<div class="cm-list" id="cmList"><p class="cm-empty">댓글을 불러오는 중…</p></div>
</section>
<script src="/comments.js" defer></script>` : "";
  const body = `<main>${live ? "" : '<div class="warn"><p><b>미리보기</b> · 아직 발행되지 않은 글이에요. 이 주소는 다른 사람과 나누지 마세요.</p></div>'}
<div class="crumb"><a href="/blog/">블로그</a> · <a href="/blog/?c=${p.category}">${CATS[p.category] || ""}</a></div>
<h1>${esc(p.title)}</h1><div class="meta">${korDate(p.published || kst())} · 칼렛소프트</div>
<p class="lead">${esc(p.description)}</p><article>${aff.article}</article>${aff.after}${commentSection}
${rel.length ? `<div class="related"><b>함께 보면 좋은 글</b><ul>${rel.map((q) => `<li><a href="/blog/${q.slug}/">${esc(q.title)}</a></li>`).join("")}</ul></div>` : ""}
${house(p.slug)}</main>`;
  const res = html(page({ title: `${p.title} | 칼렛소프트 블로그`, desc: p.description, url, body, image: fullImg(p.image), type: "article", ld: live ? ldList : null, robots: live ? "max-image-preview:large" : undefined }),
    200, live ? {} : { "cache-control": "no-store", "x-robots-tag": "noindex" });
  return res;
}

export async function previewKey(env, p) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.ADMIN_KEY || "x"), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const s = await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(`preview:${p.id}:${p.created}`));
  return [...new Uint8Array(s)].slice(0, 9).map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function latestJson(env) {
  const rows = env.DB ? ((await env.DB.prepare(`SELECT slug, title, description, category FROM blog_posts
    WHERE status='published' AND published<=? ORDER BY published DESC, id DESC LIMIT 3`).bind(kst()).all()).results || []) : [];
  return new Response(JSON.stringify({ items: rows.map((p) => ({ slug: p.slug, title: p.title, description: p.description, category: CATS[p.category] || "" })) }),
    { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300" } });
}

// 정적 sitemap.xml · rss.xml 에 발행한 글을 덧붙인다
export async function sitemapXml(env, origin) {
  const base = await (await env.ASSETS.fetch(new Request(origin + "/sitemap.xml"))).text();
  const posts = env.DB ? ((await env.DB.prepare(`SELECT slug, updated_day, published FROM blog_posts
    WHERE status='published' AND published<=? ORDER BY published DESC, id DESC`).bind(kst()).all().catch(() => ({ results: [] }))).results || []) : [];
  const last = posts.reduce((a, p) => ((p.updated_day || p.published) > a ? p.updated_day || p.published : a), "2026-12-20");
  const rows = [`  <url><loc>${SITE}/blog/</loc><lastmod>${last}</lastmod></url>`,
    ...posts.map((p) => `  <url><loc>${SITE}/blog/${p.slug}/</loc><lastmod>${p.updated_day || p.published}</lastmod></url>`)];
  return base.replace("</urlset>", rows.join("\n") + "\n</urlset>");
}
const rfc822 = (d) => new Date(d + "T09:00:00+09:00").toUTCString().replace("GMT", "+0000");
export async function rssXml(env, origin) {
  let base = await (await env.ASSETS.fetch(new Request(origin + "/rss.xml"))).text();
  const posts = env.DB ? ((await env.DB.prepare(`SELECT slug, title, description, published FROM blog_posts
    WHERE status='published' AND published<=? ORDER BY published DESC, id DESC LIMIT 30`).bind(kst()).all().catch(() => ({ results: [] }))).results || []) : [];
  if (!posts.length) return base;
  const items = posts.map((p) => `<item><title>${esc(p.title)}</title><link>${SITE}/blog/${p.slug}/</link><guid isPermaLink="true">${SITE}/blog/${p.slug}/</guid><description>${esc(p.description)}</description><pubDate>${rfc822(p.published)}</pubDate></item>`).join("\n");
  base = base.replace(/(<atom:link[^>]*\/>\n?)/, `$1${items}\n`);
  return base.replace(/<lastBuildDate>.*?<\/lastBuildDate>/, `<lastBuildDate>${rfc822(posts[0].published)}</lastBuildDate>`);
}

// ---------------------------------------------------------------- 관리자
// 관리자 '블로그' 탭 목록 (GET /admin/api/blog, /admin/api/bootstrap 공용)
// 정렬: 발행된 글(발행일 최신순) → 예약 글 → 초안(최근 수정순). 초안이 맨 위로 오지 않는다.
export async function blogListData(env) {
  const today = kst();
  const items = (await env.DB.prepare(`SELECT id, slug, title, description, category, status, published, updated_day, views, author, updated,
      (SELECT COUNT(*) FROM blog_comments c WHERE c.post_slug = blog_posts.slug AND c.is_deleted = 0) AS comments
    FROM blog_posts
    ORDER BY CASE WHEN status='published' AND published<=? THEN 0 WHEN status='published' THEN 1 ELSE 2 END,
      CASE WHEN status='published' THEN COALESCE(published,'0000-00-00') ELSE '' END DESC,
      COALESCE(updated,0) DESC, id DESC`).bind(today).all()).results;
  return { items, cats: CATS, today };
}
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export async function blogAdmin(req, env, route, role, HttpError, json) {
  const d = env.DB;
  const url = new URL(req.url);
  if (route === "blog/comments") return await commentsAdmin(req, d, url, role, HttpError, json);
  if (route === "blog" && req.method === "GET") return json(await blogListData(env));
  if (route === "blog/post" && req.method === "GET") {
    const p = await d.prepare("SELECT * FROM blog_posts WHERE id=?").bind(Number(url.searchParams.get("id"))).first();
    if (!p) throw new HttpError(404, "글을 찾지 못했어요.");
    return json({ post: p, previewUrl: `/blog/${p.slug}/?preview=${await previewKey(env, p)}` });
  }
  if (route === "blog/preview" && req.method === "POST") {
    const b = await req.json().catch(() => ({}));
    return json({ html: markdown(b.body) });
  }
  if (route === "blog" && req.method === "POST") {
    const b = await req.json().catch(() => ({}));
    const title = String(b.title || "").trim().slice(0, 60), description = String(b.description || "").trim().slice(0, 160);
    const slug = String(b.slug || "").trim().toLowerCase(), category = String(b.category || "");
    const status = b.status === "published" ? "published" : "draft";
    if (!title) throw new HttpError(400, "제목을 적어 주세요.");
    if (!SLUG_RE.test(slug) || slug.length > 80) throw new HttpError(400, "주소(slug)는 영어 소문자·숫자·하이픈만 써요. 예: pdf-merge-free");
    if (!CATS[category]) throw new HttpError(400, "분류를 골라 주세요.");
    if (status === "published" && description.length < 20) throw new HttpError(400, "발행하려면 요약(검색 결과에 보이는 설명)을 20자 이상 적어 주세요.");
    const body = String(b.body || "").slice(0, 60000);
    const image = String(b.image || "").trim();
    if (image && !/^(\/api\/banner\/[a-z0-9-]{1,60}\.(png|jpg|webp)|https:\/\/caretsoft\.co\.kr\/[^\s"'<>]+)$/.test(image)) throw new HttpError(400, "대표 이미지는 여기서 올린 사진만 쓸 수 있어요.");
    let published = /^\d{4}-\d{2}-\d{2}$/.test(String(b.published || "")) ? b.published : null;
    if (status === "published" && !published) published = kst();
    const keywords = String(b.keywords || "").slice(0, 200);
    const dup = await d.prepare("SELECT id FROM blog_posts WHERE slug=? AND id!=?").bind(slug, Number(b.id) || 0).first();
    if (dup) throw new HttpError(400, "같은 주소(slug)의 글이 이미 있어요.");
    const now = Date.now();
    let id = Number(b.id) || 0;
    if (id) {
      const old = await d.prepare("SELECT status, published, slug FROM blog_posts WHERE id=?").bind(id).first();
      if (!old) throw new HttpError(404, "글을 찾지 못했어요.");
      if (old.status === "published" && old.slug !== slug && old.published <= kst()) throw new HttpError(400, "이미 발행한 글의 주소는 바꿀 수 없어요 (검색 링크가 깨져요).");
      const updatedDay = old.status === "published" && status === "published" && old.published < kst() ? kst() : null;
      await d.prepare(`UPDATE blog_posts SET slug=?, title=?, description=?, category=?, body=?, image=?, keywords=?, status=?, published=?,
        updated_day=COALESCE(?, updated_day), updated=? WHERE id=?`).bind(slug, title, description, category, body, image, keywords, status, published, updatedDay, now, id).run();
    } else {
      const r = await d.prepare(`INSERT INTO blog_posts (slug, title, description, category, body, image, keywords, status, published, author, created, updated)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`).bind(slug, title, description, category, body, image, keywords, status, published, role, now, now).run();
      id = r.meta.last_row_id;
    }
    await d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(now, "blog", `${role === "blog" ? "피클" : "관리자"} · ${status === "published" ? "발행" : "임시저장"}: ${title}`).run();
    return json({ ok: true, id });
  }
  if (route === "blog" && req.method === "DELETE") {
    const id = Number(url.searchParams.get("id"));
    const p = await d.prepare("SELECT title FROM blog_posts WHERE id=?").bind(id).first();
    if (!p) throw new HttpError(404, "글을 찾지 못했어요.");
    await d.batch([d.prepare("DELETE FROM blog_posts WHERE id=?").bind(id),
      d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "blog", `${role === "blog" ? "피클" : "관리자"} · 삭제: ${p.title}`)]);
    return json({ ok: true });
  }
  return null;
}
