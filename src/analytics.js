// 칼렛소프트 분석 데이터
//  - 방문(pageviews): 사이트 페이지마다 /hit.js 가 한 번 보낸다. 쿠키·IP를 저장하지 않고,
//    하루마다 바뀌는 익명 방문자 값(vid = 날짜+IP+브라우저의 해시 앞 16자리)만 남긴다.
//  - 다운로드(downloads): 유입 경로·기기·OS·브라우저·시간대·익명 방문자 값을 함께 남긴다.
//  - 설치 사용자: 프로그램의 무작위 설치 번호(pings.iid) 기준. 개인과 연결되지 않는다.
//  - 관리자 '분석' 탭: 일자별 표, 전환 깔때기, 유입·기기 분석, 설치 사용자 목록, 재방문(리텐션)

// 웹 도구 이벤트(/calm/start_fire, /mask/draw, /<쪽>/share_x …)는 /api/hit 로 함께 들어온다. 페이지와 나눠 센다.
// 세부 SEO 랜딩(/vat/reverse …)은 /<도구>/<랜딩> 두 칸 주소라 이벤트(/vat/calc)와 모양이 같다.
// 랜딩 주소는 페이지뷰로 세도록 이벤트에서 뺀다(목록은 tools/seo_landings.py 가 만드는 주소와 같게 유지).
export const LANDING_PATHS = [
  "/vat/reverse", "/vat/simple", "/vat/hangul", "/vat/table",
  "/margin/smartstore", "/margin/coupang", "/margin/target",
  "/mask/rrn", "/mask/account", "/mask/watermark",
  "/qr/wifi", "/qr/ean13", "/qr/label",
  "/box/sum", "/box/volume",
  "/calm/fire", "/calm/rain", "/calm/bowl",
];
const LANDING_SQL = LANDING_PATHS.map((p) => `'${p}'`).join(",");
// 웹 도구 이벤트(/<쪽>/<동작>)와 페이지를 나눈다. 블로그 글·랜딩·영어·일본어 페이지(/en/capture, /ja/calm, /en/blog/…)는 페이지,
// 공유 이벤트(…/share_*)는 어디서 나와도 이벤트
export const EV_SQL = `((path GLOB '/*/*' AND path NOT LIKE '/download/%' AND path NOT IN (${LANDING_SQL})
  AND NOT (path LIKE '/blog/%' OR path LIKE '/en/blog/%' OR path LIKE '/ja/blog/%' OR ((path GLOB '/en/*' OR path GLOB '/ja/*') AND path NOT GLOB '/??/*/*')))
  OR path GLOB '*/share_*')`;
export const PAGE_SQL = "NOT " + EV_SQL;
// 사이트 언어(주소 앞부분)와 해외 방문 조건
const SITE_LANG_SQL = "CASE WHEN path='/en' OR path LIKE '/en/%' THEN 'en' WHEN path='/ja' OR path LIKE '/ja/%' THEN 'ja' ELSE 'ko' END";
const ABROAD_SQL = "((COALESCE(country,'')!='' AND country!='KR') OR path='/en' OR path LIKE '/en/%' OR path='/ja' OR path LIKE '/ja/%')";
// 다운로드 봇 거르기: 원격 설정(/api/apps.json)을 읽고 주소를 따라온 점검기, 하루에 3개 이상 프로그램을 받아 간 같은 방문자
export const DL_CLEAN = `(COALESCE(ref,'')!='/api/apps.json' AND (vid IS NULL OR (day||vid) NOT IN
  (SELECT day||vid FROM downloads WHERE vid IS NOT NULL GROUP BY day, vid HAVING COUNT(DISTINCT app)>=3)))`;

export const ANALYTICS_SCHEMA = [
  `CREATE TABLE IF NOT EXISTS pageviews (ts INTEGER, day TEXT, hour INTEGER, path TEXT, ref TEXT, src TEXT, medium TEXT,
     campaign TEXT, country TEXT, device TEXT, os TEXT, browser TEXT, vid TEXT)`,
  `CREATE INDEX IF NOT EXISTS pv_day ON pageviews (day)`,
  `CREATE INDEX IF NOT EXISTS pv_day_path ON pageviews (day, path)`,
  `CREATE INDEX IF NOT EXISTS pings_iid ON pings (app, iid)`,
  `CREATE INDEX IF NOT EXISTS aff_clicks_item ON aff_clicks (item)`,
];
// 기존 downloads 표에 칸을 더한다 (이미 있으면 건너뜀)
const DL_COLS = ["hour INTEGER", "ref TEXT", "medium TEXT", "campaign TEXT", "device TEXT", "os TEXT", "browser TEXT", "vid TEXT"];
let migrated = false;
export async function migrate(d) {
  if (migrated) return;
  const cols = new Set(((await d.prepare("PRAGMA table_info(downloads)").all()).results || []).map((r) => r.name));
  for (const c of DL_COLS) if (!cols.has(c.split(" ")[0])) await d.prepare(`ALTER TABLE downloads ADD COLUMN ${c}`).run().catch(() => null);
  migrated = true;
}

const clip = (s, n) => String(s ?? "").slice(0, n);
const kstNow = () => new Date(Date.now() + 9 * 3600e3);
const BOT = /bot|crawl|spider|slurp|preview|fetch|monitor|headless|lighthouse|python|curl|wget|axios|node-fetch|go-http|java\//i;

export function agent(ua) {
  ua = ua || "";
  const mobile = /Mobile|Android|iPhone|iPod/i.test(ua), tablet = /iPad|Tablet/i.test(ua) || (/Android/i.test(ua) && !/Mobile/i.test(ua));
  const os = /Windows NT/i.test(ua) ? "Windows" : /iPhone|iPad|iPod/i.test(ua) ? "iOS" : /Android/i.test(ua) ? "Android"
    : /CrOS/i.test(ua) ? "ChromeOS" : /Mac OS X|Macintosh/i.test(ua) ? "Mac" : /Linux/i.test(ua) ? "Linux" : "기타";
  const browser = /Whale\//.test(ua) ? "Whale" : /Edg\//.test(ua) ? "Edge" : /SamsungBrowser/.test(ua) ? "Samsung" : /NAVER\(inapp|KAKAOTALK/i.test(ua) ? "앱 내 브라우저"
    : /Firefox\//.test(ua) ? "Firefox" : /OPR\//.test(ua) ? "Opera" : /Chrome\//.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : "기타";
  return { device: tablet ? "tablet" : mobile ? "mobile" : "desktop", os, browser, bot: BOT.test(ua) || !ua };
}

async function vid(req, env, day) {
  const raw = `${day}|${req.headers.get("cf-connecting-ip") || ""}|${req.headers.get("user-agent") || ""}|${env.ADMIN_KEY || "caretsoft"}`;
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw));
  return [...new Uint8Array(h)].slice(0, 8).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function refHost(r, selfHost) {
  try {
    const h = new URL(r).hostname.replace(/^www\.|^m\./, "");
    if (!h || h === selfHost) return "";
    if (/(^|\.)google\./.test(h)) return "google";
    if (/naver\.com$/.test(h)) return /blog|cafe/.test(h) ? h : "naver";
    if (/daum\.net$|kakao\.com$/.test(h)) return h.includes("kakao") ? "kakao" : "daum";
    if (/bing\.com$/.test(h)) return "bing";
    return clip(h, 60);
  } catch { return ""; }
}

// 방문·다운로드 공통: 익명 방문 정보
export async function visit(req, env, extra = {}) {
  const ua = agent(req.headers.get("user-agent"));
  const day = kstNow().toISOString().slice(0, 10);
  return { ...ua, day, hour: kstNow().getUTCHours(), country: clip(req.cf?.country, 4), vid: await vid(req, env, day), ...extra };
}

export async function hit(req, env, d) {
  if (req.method !== "POST") return new Response(null, { status: 405 });
  let b = {};
  try { b = JSON.parse(await req.text()); } catch { /* 무시 */ }
  const v = await visit(req, env);
  if (v.bot) return new Response(null, { status: 204 });
  const self = new URL(req.url).hostname.replace(/^www\./, "");
  const path = clip(String(b.p || "/").split("?")[0].split("#")[0], 120);
  const q = new URLSearchParams(String(b.q || ""));
  const src = clip(q.get("utm_source") || q.get("from") || "", 40), medium = clip(q.get("utm_medium") || "", 40), campaign = clip(q.get("utm_campaign") || "", 60);
  await d.prepare("INSERT INTO pageviews VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)")
    .bind(Date.now(), v.day, v.hour, path, refHost(b.r || "", self), src, medium, campaign, v.country, v.device, v.os, v.browser, v.vid).run();
  return new Response(null, { status: 204 });
}

// ---------------------------------------------------------------- 관리자
const APPS = ["CaretCapture", "CaretImage", "CaretPDF", "CaretZip", "CaretCare", "CaretView", "CaretRecord", "CaretSheet", "CaretDup"];
function daysBack(n) {
  const out = [], now = Date.now();
  for (let i = n - 1; i >= 0; i--) out.push(new Date(now + 9 * 3600e3 - i * 86400e3).toISOString().slice(0, 10));
  return out;
}
const addDays = (day, n) => new Date(Date.parse(day + "T00:00:00Z") + n * 86400e3).toISOString().slice(0, 10);

export async function analyticsAdmin(req, env, route, d, json) {
  const url = new URL(req.url);
  const n = Math.min(180, Math.max(7, Number(url.searchParams.get("days")) || 30));
  const days = daysBack(n), from = days[0];
  const q = (sql, ...a) => d.prepare(sql).bind(...a).all().then((r) => r.results || []);

  if (route === "analytics") {
    const [pv, dl, inst, dau, clk, aff, blog, inq, dlBy, pvPaths, pvRefs, pvSrc, pvDev, dlHour, funnelPv, funnelDl, inst2, evPaths, dlBot, instGeo, pvGeo, abPaths, abRefs] = await Promise.all([
      q(`SELECT day, SUM(CASE WHEN ${PAGE_SQL} THEN 1 ELSE 0 END) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? GROUP BY day`, from),
      q(`SELECT day, app, COUNT(*) n, COUNT(DISTINCT COALESCE(vid, ts)) u FROM downloads WHERE day>=? AND ${DL_CLEAN} GROUP BY day, app`, from),
      q("SELECT day, app, COUNT(*) n FROM first_seen WHERE day>=? GROUP BY day, app", from),
      q("SELECT day, app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY day, app", from),
      q("SELECT day, COUNT(*) n FROM clicks WHERE day>=? GROUP BY day", from),
      q("SELECT day, COUNT(*) n FROM aff_clicks WHERE day>=? GROUP BY day", from),
      q("SELECT day, COUNT(*) n FROM pageviews WHERE day>=? AND path LIKE '/blog/%' AND path!='/blog/' GROUP BY day", from),
      q("SELECT strftime('%Y-%m-%d', ts/1000 + 9*3600, 'unixepoch') day, COUNT(*) n FROM inquiries WHERE ts>=? GROUP BY day", Date.parse(from + "T00:00:00+09:00")),
      q(`SELECT app, COALESCE(src,'') src, COALESCE(ref,'') ref, COALESCE(medium,'') medium, COALESCE(campaign,'') campaign,
          COALESCE(device,'') device, COALESCE(os,'') os, COALESCE(browser,'') browser, country, COUNT(*) n
         FROM downloads WHERE day>=? AND ${DL_CLEAN} GROUP BY 1,2,3,4,5,6,7,8,9`, from),
      q(`SELECT path, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? AND ${PAGE_SQL} GROUP BY path ORDER BY pv DESC LIMIT 40`, from),
      q("SELECT ref, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? AND ref!='' GROUP BY ref ORDER BY uv DESC LIMIT 30", from),
      q("SELECT src, medium, campaign, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? AND src!='' GROUP BY 1,2,3 ORDER BY uv DESC LIMIT 30", from),
      q("SELECT device, os, browser, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? GROUP BY 1,2,3 ORDER BY uv DESC", from),
      q(`SELECT hour, COUNT(*) n FROM downloads WHERE day>=? AND hour IS NOT NULL AND ${DL_CLEAN} GROUP BY hour`, from),
      q("SELECT COUNT(DISTINCT vid || day) uv FROM pageviews WHERE day>=?", from),
      q(`SELECT app, COUNT(*) n, COUNT(DISTINCT COALESCE(vid || day, ts)) u FROM downloads WHERE day>=? AND ${DL_CLEAN} GROUP BY app`, from),
      q(`SELECT f.app, COUNT(*) inst, SUM(CASE WHEN a.dd>=2 THEN 1 ELSE 0 END) back2, SUM(CASE WHEN a.dd>=5 THEN 1 ELSE 0 END) back5
         FROM first_seen f JOIN (SELECT app, iid, COUNT(DISTINCT day) dd FROM pings GROUP BY app, iid) a ON a.app=f.app AND a.iid=f.iid
         WHERE f.day>=? GROUP BY f.app`, from),
      q(`SELECT path, COUNT(*) n, COUNT(DISTINCT vid || day) u FROM pageviews WHERE day>=? AND ${EV_SQL} GROUP BY path ORDER BY n DESC LIMIT 60`, from),
      q(`SELECT COUNT(*) n FROM downloads WHERE day>=? AND NOT ${DL_CLEAN}`, from),
      // 설치 사용자를 나라·프로그램 언어별로 (lang은 새 버전부터 ko·en·ja, 예전 버전은 ko_KR 같은 지역 값이라 앞 두 글자만)
      q(`SELECT COALESCE(country,'') country, LOWER(SUBSTR(COALESCE(lang,''),1,2)) lang, app, COUNT(DISTINCT iid) n
         FROM pings WHERE day>=? GROUP BY 1,2,3`, from),
      // 해외 유입: 방문을 나라 × 사이트 언어(/en/·/ja/·그 밖은 한국어)로
      q(`SELECT COALESCE(country,'') country, ${SITE_LANG_SQL} sl, COUNT(DISTINCT vid || day) uv, SUM(CASE WHEN ${PAGE_SQL} THEN 1 ELSE 0 END) pv
         FROM pageviews WHERE day>=? GROUP BY 1,2`, from),
      // 해외 방문(한국 밖 나라이거나 /en/·/ja/ 페이지)이 많이 본 페이지와 들어온 곳
      q(`SELECT path, COUNT(*) pv, COUNT(DISTINCT vid || day) uv FROM pageviews WHERE day>=? AND ${PAGE_SQL} AND ${ABROAD_SQL}
         GROUP BY path ORDER BY uv DESC LIMIT 30`, from),
      q(`SELECT CASE WHEN COALESCE(src,'')!='' THEN src || CASE WHEN COALESCE(medium,'')!='' THEN ' / ' || medium ELSE '' END ELSE COALESCE(NULLIF(ref,''),'(직접 · 북마크)') END k,
         COUNT(DISTINCT vid || day) uv FROM pageviews WHERE day>=? AND ${PAGE_SQL} AND ${ABROAD_SQL} GROUP BY 1 ORDER BY uv DESC LIMIT 25`, from),
    ]);
    // 리텐션: 첫 실행 주(월요일 시작)별 묶음, N일 뒤에도 쓴 비율
    const act = await q(`SELECT f.app, f.iid, f.day first, p.day FROM first_seen f JOIN pings p ON p.app=f.app AND p.iid=f.iid
      WHERE f.day>=? GROUP BY f.app, f.iid, p.day`, addDays(from, -0));
    const today = days[days.length - 1];
    const coh = {};
    const byUser = {};
    for (const r of act) (byUser[r.app + "|" + r.iid] = byUser[r.app + "|" + r.iid] || { first: r.first, app: r.app, days: [] }).days.push(r.day);
    for (const u of Object.values(byUser)) {
      const dt = new Date(u.first + "T00:00:00Z"); const wk = addDays(u.first, -((dt.getUTCDay() + 6) % 7));
      const c = (coh[wk] = coh[wk] || { week: wk, size: 0, d1: [0, 0], d7: [0, 0], d14: [0, 0], d30: [0, 0] });
      c.size++;
      for (const [k, N] of [["d1", 1], ["d7", 7], ["d14", 14], ["d30", 30]]) {
        if (addDays(u.first, N) > today) continue;          // 아직 N일이 안 지남
        c[k][1]++;
        if (u.days.some((x) => x >= addDays(u.first, N))) c[k][0]++; // N일째 이후 한 번이라도 다시 씀
      }
    }
    const journey = await journeyData(q, from);
    return json({ days, today, apps: APPS, pv, dl, inst, dau, clk, aff, blog, inq, dlBy, pvPaths, pvRefs, pvSrc, pvDev, dlHour, evPaths, journey,
      dlBot: dlBot[0]?.n || 0, instGeo, pvGeo, abPaths, abRefs,
      funnel: { visitors: funnelPv[0]?.uv || 0, dl: funnelDl, inst: inst2 }, cohorts: Object.values(coh).sort((a, b) => (a.week < b.week ? 1 : -1)) });
  }

  if (route === "analytics/users") {
    const app = APPS.includes(url.searchParams.get("app")) ? url.searchParams.get("app") : null;
    const rows = await q(`SELECT p.app, p.iid, MIN(p.day) first, MAX(p.day) last, COUNT(DISTINCT p.day) days,
        MAX(p.ver) ver, MAX(p.os) os, MAX(p.lang) lang, MAX(p.country) country,
        GROUP_CONCAT(CASE WHEN p.ev!='open' THEN p.ev END) evs, f.day installed
      FROM pings p LEFT JOIN first_seen f ON f.app=p.app AND f.iid=p.iid
      WHERE p.day>=? ${app ? "AND p.app=?" : ""} GROUP BY p.app, p.iid ORDER BY last DESC, days DESC LIMIT 1000`, ...(app ? [from, app] : [from]));
    for (const r of rows) {
      const c = {};
      for (const e of String(r.evs || "").split(",").filter(Boolean)) c[e] = (c[e] || 0) + 1;
      r.evs = c; r.id = r.iid.slice(0, 8); delete r.iid;
    }
    return json({ users: rows, from });
  }
  return null;
}

// ---------------------------------------------------------------- 고객 동선
// 방문 = 같은 익명 값(vid)의 하루. 페이지를 본 순서, 웹 도구를 썼는지, 프로그램을 받았는지로 첫 페이지·나간 페이지·이동 흐름을 센다.
const DL_PAGE = "⬇ 다운로드", OUT = "나감";
function pageGroup(p) {
  if (p.startsWith("/blog/") && p !== "/blog/") return "/blog/(글)";
  return p.replace(/\.html$/, "").replace(/\/index$/, "/") || "/";
}
export async function journeyData(q, from) {
  const [rows, dls] = await Promise.all([
    q("SELECT vid, day, ts, path, device FROM pageviews WHERE day>=? AND vid IS NOT NULL ORDER BY vid, day, ts LIMIT 60000", from),
    q(`SELECT vid, day, ts, app FROM downloads WHERE day>=? AND vid IS NOT NULL AND ${DL_CLEAN}`, from),
  ]);
  const dlBy = {};
  for (const r of dls) (dlBy[r.vid + r.day] = dlBy[r.vid + r.day] || []).push(r.ts);
  const sess = {};
  for (const r of rows) {
    const k = r.vid + r.day, s = (sess[k] = sess[k] || { pages: [], ev: 0, dev: r.device || "", dl: dlBy[k] || [] });
    const isEv = /^\/[^/]+\/[^/]+/.test(r.path) && !r.path.startsWith("/blog/") && !r.path.startsWith("/download/") && !LANDING_PATHS.includes(r.path);
    if (isEv) { s.ev++; continue; }
    const g = pageGroup(r.path);
    if (s.pages.length && s.pages[s.pages.length - 1].p === g) continue; // 새로고침은 한 번으로
    s.pages.push({ p: g, ts: r.ts });
  }
  const entry = {}, exit = {}, trans = {}, seen = {}, dev = {};
  let total = 0, bounce = 0, conv = 0, engaged = 0;
  const bump = (o, k, f) => { const x = (o[k] = o[k] || { n: 0, bounce: 0, dl: 0, ev: 0 }); f(x); };
  for (const s of Object.values(sess)) {
    if (!s.pages.length) continue;
    total++;
    const did = s.dl.length > 0, single = s.pages.length === 1 && !s.ev && !did;
    if (single) bounce++;
    if (did) conv++;
    if (s.ev) engaged++;
    const first = s.pages[0].p, last = s.pages[s.pages.length - 1].p;
    bump(entry, first, (x) => { x.n++; if (single) x.bounce++; if (did) x.dl++; if (s.ev) x.ev++; });
    const dv = s.dev || "?";
    bump(dev, dv, (x) => { x.n++; if (single) x.bounce++; if (did) x.dl++; if (s.ev) x.ev++; });
    if (!did) exit[last] = (exit[last] || 0) + 1;
    const uniq = new Set(s.pages.map((x) => x.p));
    for (const p of uniq) bump(seen, p, (x) => { x.n++; if (did) x.dl++; });
    for (let i = 1; i < s.pages.length; i++) { const t = s.pages[i - 1].p + " → " + s.pages[i].p; trans[t] = (trans[t] || 0) + 1; }
    const tail = last + " → " + (did ? DL_PAGE : OUT);
    trans[tail] = (trans[tail] || 0) + 1;
  }
  const top = (o, n, f) => Object.entries(o).map(([k, v]) => f(k, v)).sort((a, b) => b.n - a.n).slice(0, n);
  return {
    total, bounce, conv, engaged,
    entry: top(entry, 15, (k, v) => ({ page: k, ...v })),
    exit: top(exit, 15, (k, v) => ({ page: k, n: v, of: seen[k]?.n || v })),
    seen: top(seen, 25, (k, v) => ({ page: k, ...v })),
    trans: top(trans, 30, (k, v) => ({ path: k, n: v })),
    dev: top(dev, 6, (k, v) => ({ device: k, ...v })),
  };
}
