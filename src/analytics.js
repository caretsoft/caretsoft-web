// 칼렛소프트 분석 데이터
//  - 방문(pageviews): 사이트 페이지마다 /hit.js 가 한 번 보낸다. 쿠키·IP를 저장하지 않고,
//    하루마다 바뀌는 익명 방문자 값(vid = 날짜+IP+브라우저의 해시 앞 16자리)만 남긴다.
//  - 다운로드(downloads): 유입 경로·기기·OS·브라우저·시간대·익명 방문자 값을 함께 남긴다.
//  - 설치 사용자: 프로그램의 무작위 설치 번호(pings.iid) 기준. 개인과 연결되지 않는다.
//  - 관리자 '분석' 탭: 일자별 표, 전환 깔때기, 유입·기기 분석, 설치 사용자 목록, 재방문(리텐션)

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
    const [pv, dl, inst, dau, clk, aff, blog, inq, dlBy, pvPaths, pvRefs, pvSrc, pvDev, dlHour, funnelPv, funnelDl, inst2] = await Promise.all([
      q("SELECT day, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? GROUP BY day", from),
      q("SELECT day, app, COUNT(*) n, COUNT(DISTINCT COALESCE(vid, ts)) u FROM downloads WHERE day>=? GROUP BY day, app", from),
      q("SELECT day, app, COUNT(*) n FROM first_seen WHERE day>=? GROUP BY day, app", from),
      q("SELECT day, app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY day, app", from),
      q("SELECT day, COUNT(*) n FROM clicks WHERE day>=? GROUP BY day", from),
      q("SELECT day, COUNT(*) n FROM aff_clicks WHERE day>=? GROUP BY day", from),
      q("SELECT day, COUNT(*) n FROM pageviews WHERE day>=? AND path LIKE '/blog/%' AND path!='/blog/' GROUP BY day", from),
      q("SELECT strftime('%Y-%m-%d', ts/1000 + 9*3600, 'unixepoch') day, COUNT(*) n FROM inquiries WHERE ts>=? GROUP BY day", Date.parse(from + "T00:00:00+09:00")),
      q(`SELECT app, COALESCE(src,'') src, COALESCE(ref,'') ref, COALESCE(medium,'') medium, COALESCE(campaign,'') campaign,
          COALESCE(device,'') device, COALESCE(os,'') os, COALESCE(browser,'') browser, country, COUNT(*) n
         FROM downloads WHERE day>=? GROUP BY 1,2,3,4,5,6,7,8,9`, from),
      q("SELECT path, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? GROUP BY path ORDER BY pv DESC LIMIT 40", from),
      q("SELECT ref, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? AND ref!='' GROUP BY ref ORDER BY uv DESC LIMIT 30", from),
      q("SELECT src, medium, campaign, COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? AND src!='' GROUP BY 1,2,3 ORDER BY uv DESC LIMIT 30", from),
      q("SELECT device, os, browser, COUNT(DISTINCT vid) uv FROM pageviews WHERE day>=? GROUP BY 1,2,3 ORDER BY uv DESC", from),
      q("SELECT hour, COUNT(*) n FROM downloads WHERE day>=? AND hour IS NOT NULL GROUP BY hour", from),
      q("SELECT COUNT(DISTINCT vid || day) uv FROM pageviews WHERE day>=?", from),
      q("SELECT app, COUNT(*) n, COUNT(DISTINCT COALESCE(vid || day, ts)) u FROM downloads WHERE day>=? GROUP BY app", from),
      q(`SELECT f.app, COUNT(*) inst, SUM(CASE WHEN a.dd>=2 THEN 1 ELSE 0 END) back2, SUM(CASE WHEN a.dd>=5 THEN 1 ELSE 0 END) back5
         FROM first_seen f JOIN (SELECT app, iid, COUNT(DISTINCT day) dd FROM pings GROUP BY app, iid) a ON a.app=f.app AND a.iid=f.iid
         WHERE f.day>=? GROUP BY f.app`, from),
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
    return json({ days, today, apps: APPS, pv, dl, inst, dau, clk, aff, blog, inq, dlBy, pvPaths, pvRefs, pvSrc, pvDev, dlHour,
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
