// caretsoft.co.kr Worker
//  - 정적 사이트는 그대로 (env.ASSETS)
//  - /api/ping        프로그램이 하루 한 번 보내는 익명 사용 신호
//  - /api/apps.json   프로그램이 읽는 원격 설정 (관리자에서 고친 값이 있으면 그것, 없으면 저장소 파일)
//  - /api/go/<배너id> 배너 클릭을 세고 칼렛스토어로 보내기 (등록된 배너 주소로만)
//  - /admin/api/*     관리자 (자체 비밀번호, 서명된 세션)
//
// 필요한 설정 (Cloudflare 대시보드)
//  - D1 바인딩 DB
//  - 비밀 값 ADMIN_KEY (관리자 비밀번호. 코드·저장소에는 절대 넣지 않음)
//  - (선택) ADMIN_ID, 기본값 idoo21c

const APPS = ["CaretCapture", "CaretImage", "CaretPDF", "CaretZip", "CaretCare", "CaretView", "CaretRecord", "CaretSheet", "CaretDup"];
const SESSION_HOURS = 12;
const enc = new TextEncoder();

const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS pings (day TEXT, app TEXT, ver TEXT, iid TEXT, ev TEXT, os TEXT, lang TEXT, country TEXT,
     PRIMARY KEY (day, app, iid, ev))`,
  `CREATE INDEX IF NOT EXISTS pings_app_day ON pings (app, day)`,
  `CREATE TABLE IF NOT EXISTS first_seen (app TEXT, iid TEXT, day TEXT, PRIMARY KEY (app, iid))`,
  `CREATE TABLE IF NOT EXISTS clicks (ts INTEGER, day TEXT, banner TEXT, app TEXT, country TEXT)`,
  `CREATE INDEX IF NOT EXISTS clicks_day ON clicks (day)`,
  `CREATE TABLE IF NOT EXISTS config (k TEXT PRIMARY KEY, v TEXT, updated INTEGER)`,
  `CREATE TABLE IF NOT EXISTS login_fail (ip TEXT, ts INTEGER)`,
  `CREATE TABLE IF NOT EXISTS audit (ts INTEGER, action TEXT, detail TEXT)`,
  `CREATE TABLE IF NOT EXISTS images (name TEXT PRIMARY KEY, mime TEXT, data BLOB, created INTEGER)`,
  `CREATE TABLE IF NOT EXISTS downloads (ts INTEGER, day TEXT, app TEXT, src TEXT, country TEXT)`,
  `CREATE INDEX IF NOT EXISTS downloads_day ON downloads (day)`,
  `CREATE INDEX IF NOT EXISTS downloads_day_app ON downloads (day, app)`,
  `CREATE TABLE IF NOT EXISTS inquiries (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT, name TEXT, company TEXT,
     email TEXT, phone TEXT, budget TEXT, due TEXT, platform TEXT, body TEXT, lang TEXT, country TEXT, status TEXT, memo TEXT)`,
  `CREATE TABLE IF NOT EXISTS contact_rate (ip TEXT, ts INTEGER)`,
  `CREATE TABLE IF NOT EXISTS aff_items (id INTEGER PRIMARY KEY AUTOINCREMENT, slot TEXT, title TEXT, reason TEXT, url TEXT,
     img TEXT, sort INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1, start TEXT, end TEXT, created INTEGER, updated INTEGER)`,
  `CREATE TABLE IF NOT EXISTS aff_clicks (ts INTEGER, day TEXT, item INTEGER, slot TEXT, country TEXT)`,
  `CREATE INDEX IF NOT EXISTS aff_clicks_day ON aff_clicks (day)`,
];
const RELEASE = "https://github.com/caretsoft/caretsoft-web/releases/latest/download/";
const SLUG = { caretcapture: "CaretCapture", capture: "CaretCapture", caretimage: "CaretImage", image: "CaretImage",
  caretpdf: "CaretPDF", pdf: "CaretPDF", caretzip: "CaretZip", zip: "CaretZip", caretcare: "CaretCare", care: "CaretCare",
  caretview: "CaretView", view: "CaretView", caretrecord: "CaretRecord", record: "CaretRecord",
  caretsheet: "CaretSheet", sheet: "CaretSheet", caretdup: "CaretDup", dup: "CaretDup" };
let schemaReady = false;
let schemaPromise = null;
// 스키마 DDL 은 isolate 마다 매번 돌리지 않고, D1 config 에 적어 둔 버전이 다를 때만 한 번 돌린다.
//  - SCHEMA · BLOG_SCHEMA · ANALYTICS_SCHEMA · COMMENTS_SCHEMA 에 항목을 더하면 이 값을 올릴 것.
//  - 모든 DDL 은 IF NOT EXISTS 라 이미 있는 표·인덱스는 건드리지 않는다.
const SCHEMA_VERSION = "2026-12-27-i18n";

async function ensureSchema(d) {
  let v = null;
  try { const row = await d.prepare("SELECT v FROM config WHERE k='schema_v'").first(); v = row && row.v; } catch { /* config 표가 아직 없음 */ }
  if (v === SCHEMA_VERSION) return;
  await d.batch([...SCHEMA, ...BLOG_SCHEMA, ...ANALYTICS_SCHEMA, ...COMMENTS_SCHEMA].map((s) => d.prepare(s)));
  await migrate(d);
  // 블로그 언어(ko·en·ja). 예전 글은 모두 한국어
  await d.prepare("ALTER TABLE blog_posts ADD COLUMN lang TEXT DEFAULT 'ko'").run().catch(() => null);
  await d.prepare("INSERT INTO config (k, v, updated) VALUES ('schema_v', ?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v, updated=excluded.updated")
    .bind(SCHEMA_VERSION, Date.now()).run();
}

async function db(env) {
  if (!env.DB) throw new HttpError(503, "데이터베이스(D1)가 아직 연결되지 않았어요.");
  if (!schemaReady) {
    if (!schemaPromise) {
      schemaPromise = ensureSchema(env.DB)
        .then(() => { schemaReady = true; schemaPromise = null; })
        .catch((e) => { schemaPromise = null; throw e; });
    }
    await schemaPromise;
  }
  return env.DB;
}

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

const json = (data, status = 200, extra = {}) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...extra },
  });

const today = (d = new Date()) => new Date(d.getTime() + 9 * 3600e3).toISOString().slice(0, 10); // 한국 날짜
const clip = (s, n) => String(s ?? "").slice(0, n);

import { indexNowRun } from './indexnow.js';
import { ANALYTICS_SCHEMA, migrate, hit, visit, agent, analyticsAdmin, PAGE_SQL, DL_CLEAN } from './analytics.js';
import { BLOG_SCHEMA, blogRoute, blogAdmin, blogListData, latestJson, sitemapXml, rssXml } from './blog.js';
import { COMMENTS_SCHEMA, commentsApi, adminCommentList } from './comments.js';
import { digestData } from './digest.js';

// 검색엔진에 보여 줄 주소는 https://caretsoft.co.kr 하나만 둔다.
// http:// 와 https://www.caretsoft.co.kr 도 같은 내용을 200으로 내보내고 있어(중복 주소·색인 신호 분산)
// 301로 정리한다. 로컬 개발(localhost)·미리보기 주소는 건드리지 않는다.
const CANON_HOST = "caretsoft.co.kr";
function canonicalHost(url) {
  const host = url.hostname.toLowerCase();
  if (host !== CANON_HOST && host !== "www." + CANON_HOST) return null;
  if (url.protocol === "https:" && host === CANON_HOST) return null;
  return Response.redirect(`https://${CANON_HOST}${url.pathname}${url.search}`, 301);
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const p = url.pathname;
    const canon = canonicalHost(url);
    if (canon) return canon;
    try {
      if (p === "/api/ping") return await ping(req, env);
      if (p === "/api/apps.json") return await appsJson(req, env);
      if (p.startsWith("/api/go/")) return await go(req, env, ctx, decodeURIComponent(p.slice(8)));
      if (p.startsWith("/api/banner/")) return await bannerImage(env, p.slice(12));
      if (p === "/api/contact") return await contact(req, env);
      if (p === "/api/aff") return await affList(req, env);
      if (p === "/api/hit") return env.DB ? await hit(req, env, await db(env)) : new Response(null, { status: 204 });
      if (p === "/api/blog/latest") { if (env.DB) await db(env); return await latestJson(env, url.searchParams.get("lang") || "ko"); }
      if (p === "/api/blog/comments" || p === "/api/blog/comments/delete") {
        if (env.DB) await db(env);
        return await commentsApi(req, env, p, HttpError, json, checkToken);
      }
      if (p === "/blog" || p.startsWith("/blog/") || /^\/(en|ja)\/(blog(\/.*)?|rss\.xml)$/.test(p)) {
        if (env.DB) await db(env);
        const r = await blogRoute(req, env, ctx, p);
        if (r) return r;
      }
      if (p === "/sitemap.xml" || p === "/rss.xml") {
        if (env.DB) await db(env);
        const xml = p === "/rss.xml" ? await rssXml(env, url.origin) : await sitemapXml(env, url.origin);
        return new Response(xml, { headers: { "content-type": p === "/rss.xml" ? "application/rss+xml; charset=utf-8" : "application/xml; charset=utf-8", "cache-control": "public, max-age=600" } });
      }
      if (p === "/api/aff/click") return await affClick(req, env);
      if (p.startsWith("/download/")) return await download(req, env, ctx, p.slice(10).replace(/\/$/, "").toLowerCase());
      if (p.startsWith("/admin/api/")) return await admin(req, env, p.slice(11));
      if (p === "/admin" || p === "/admin/") {
        const r = await env.ASSETS.fetch(new Request(new URL("/admin", url), req));
        const h = new Headers(r.headers);
        h.set("x-robots-tag", "noindex, nofollow");
        h.set("cache-control", "no-store");
        return new Response(r.body, { status: r.status, headers: h });
      }
      return env.ASSETS.fetch(req);
    } catch (e) {
      if (e instanceof HttpError) return json({ error: e.message }, e.status);
      console.error(e);
      return json({ error: "서버에서 처리하지 못했어요." }, 500);
    }
  },
  // 3시간마다: 사이트맵에서 바뀐 주소를 네이버·빙에 IndexNow로 알림 (src/indexnow.js)
  async scheduled(ev, env, ctx) { ctx.waitUntil(indexNowRun(env).catch(() => null)); },
};

// ---------------------------------------------------------------------------
// 공개 API
// ---------------------------------------------------------------------------
async function ping(req, env) {
  if (req.method !== "POST") return json({ ok: false }, 405);
  let b;
  try { b = await req.json(); } catch { return json({ ok: false }, 400); }
  const app = APPS.includes(b.app) ? b.app : null;
  const iid = /^[A-Za-z0-9-]{8,64}$/.test(b.id || "") ? b.id : null;
  if (!app || !iid) return json({ ok: false }, 400);
  const d = await db(env);
  const day = today();
  const ev = /^[a-z_]{1,20}$/.test(b.ev || "") ? b.ev : "open";
  await d.batch([
    d.prepare("INSERT OR IGNORE INTO pings VALUES (?,?,?,?,?,?,?,?)")
      .bind(day, app, clip(b.v, 16), iid, ev, clip(b.os, 16), clip(b.lang, 8), req.cf?.country || ""),
    d.prepare("INSERT OR IGNORE INTO first_seen VALUES (?,?,?)").bind(app, iid, day),
  ]);
  return json({ ok: true });
}

async function staticConfig(req, env) {
  const r = await env.ASSETS.fetch(new Request(new URL("/api/apps.json", req.url)));
  return r.ok ? await r.json() : { banners: [], apps: {}, notice: {} };
}

async function currentConfig(req, env) {
  if (env.DB) {
    try {
      const row = await (await db(env)).prepare("SELECT v, updated FROM config WHERE k='apps'").first();
      if (row) return { cfg: JSON.parse(row.v), source: "admin", updated: row.updated };
    } catch (e) { console.error(e); }
  }
  return { cfg: await staticConfig(req, env), source: "repo", updated: null };
}

function publicConfig(cfg, origin) {
  // 프로그램이 읽는 형식 그대로. 클릭 집계를 위해 배너 주소만 /api/go/로 바꾼다.
  const out = JSON.parse(JSON.stringify(cfg));
  out.apps = out.apps || {};
  for (const name of APPS) {
    out.apps[name] = out.apps[name] || {};
    if (!out.apps[name].download) out.apps[name].download = `${origin}/download/${name.toLowerCase()}`;
  }
  out.banners = (out.banners || []).filter((b) => b.enabled !== false).map((b) => {
    const { target, enabled, design, ...rest } = b;
    if (target) rest.url = `${origin}/api/go/${encodeURIComponent(b.id)}`;
    return rest;
  });
  return out;
}

// 버전 비교: "1.0.10" > "1.0.9"
function vcmp(a, b) {
  const x = String(a || "0").split(".").map(Number), y = String(b || "0").split(".").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] || 0) - (y[i] || 0);
    if (d) return d > 0 ? 1 : -1;
  }
  return 0;
}

// 관리자에서 저장한 설정이 있어도, 저장소 파일(api/apps.json)의 최신 버전이 더 높으면 그것을 쓴다.
// (프로그램을 새로 낼 때 저장소만 고치면 업데이트 알림이 나가게)
async function withRepoVersions(cfg, req, env) {
  const st = await staticConfig(req, env);
  cfg.apps = cfg.apps || {};
  for (const name of APPS) {
    const s = (st.apps || {})[name];
    if (!s || !s.latest) continue;
    const a = cfg.apps[name] = cfg.apps[name] || {};
    if (vcmp(s.latest, a.latest) > 0) {
      a.latest = s.latest;
      if (s.notes) a.notes = s.notes;
    }
    if (s.force_below && vcmp(s.force_below, a.force_below) > 0) a.force_below = s.force_below;
  }
  return cfg;
}

async function appsJson(req, env) {
  let { cfg, source } = await currentConfig(req, env);
  if (source === "admin") cfg = await withRepoVersions(cfg, req, env);
  return new Response(JSON.stringify(publicConfig(cfg, new URL(req.url).origin)), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300" },
  });
}

async function go(req, env, ctx, id) {
  const { cfg } = await currentConfig(req, env);
  const b = (cfg.banners || []).find((x) => x.id === id);
  const target = b && (b.target || b.url);
  if (!target || !BANNER_TARGET.test(target)) {
    return Response.redirect("https://www.caretstore.co.kr/", 302);
  }
  const src = new URL(req.url);
  const app = APPS.includes(src.searchParams.get("utm_content")) ? src.searchParams.get("utm_content") : "";
  const dest = new URL(target);
  for (const [k, v] of src.searchParams) if (k.startsWith("utm_") && !dest.searchParams.has(k)) dest.searchParams.set(k, v);
  if (env.DB) {
    ctx.waitUntil((async () => {
      const d = await db(env);
      await d.prepare("INSERT INTO clicks VALUES (?,?,?,?,?)")
        .bind(Date.now(), today(), clip(id, 60), app, req.cf?.country || "").run();
    })().catch((e) => console.error(e)));
  }
  return Response.redirect(dest.toString(), 302);
}

// ---------------------------------------------------------------------------
// 관리자
// ---------------------------------------------------------------------------
const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

async function hmac(key, data) {
  const k = await crypto.subtle.importKey("raw", enc.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64u(await crypto.subtle.sign("HMAC", k, enc.encode(data)));
}

async function safeEqual(a, b, key) {
  // 길이·내용이 달라도 걸리는 시간이 같도록 HMAC 값끼리 비교
  const [x, y] = await Promise.all([hmac(key, "cmp:" + a), hmac(key, "cmp:" + b)]);
  let r = x.length ^ y.length;
  for (let i = 0; i < Math.min(x.length, y.length); i++) r |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return r === 0;
}

async function makeToken(env, role = "admin") {
  const payload = b64u(enc.encode(JSON.stringify({ sub: role === "blog" ? blogId(env) : adminId(env), role, exp: Date.now() + SESSION_HOURS * 3600e3 })));
  return payload + "." + (await hmac(env.ADMIN_KEY, "session:" + payload));
}

async function checkToken(req, env) {
  const h = req.headers.get("authorization") || "";
  const t = h.startsWith("Bearer ") ? h.slice(7) : "";
  const [payload, sig] = t.split(".");
  if (!payload || !sig) throw new HttpError(401, "다시 로그인해 주세요.");
  if (!(await safeEqual(sig, await hmac(env.ADMIN_KEY, "session:" + payload), env.ADMIN_KEY))) {
    throw new HttpError(401, "다시 로그인해 주세요.");
  }
  const data = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/")));
  if (data.exp < Date.now()) throw new HttpError(401, "로그인 시간이 지났어요. 다시 로그인해 주세요.");
  return data.role === "blog" ? "blog" : "admin";
}

const adminId = (env) => env.ADMIN_ID || "idoo21c";
// 블로그 작성자(피클) 계정: 비밀 값 BLOG_KEY가 있을 때만 로그인 가능. '블로그' 탭과 사진 올리기만 쓸 수 있다.
const blogId = (env) => env.BLOG_ID || "pickle";

async function admin(req, env, route) {
  if (!env.ADMIN_KEY) throw new HttpError(503, "관리자 비밀번호(ADMIN_KEY)가 아직 설정되지 않았어요.");
  if (route === "login" && req.method === "POST") return login(req, env);
  const role = await checkToken(req, env);
  if (route === "me") return json({ role });
  // 로그인 직후 한 번에: role=blog → 블로그 목록·댓글·마감 요약 / admin → 대시보드 통계
  if (route === "bootstrap" && req.method === "GET") return bootstrap(env, role);
  // 마감 보고 요약 (role=blog 허용, 개인정보 없이 건수만)
  if (route === "digest" && req.method === "GET") return json(await digestData(await db(env), new URL(req.url).searchParams.get("day") || today()));
  if (route === "blog" || route.startsWith("blog/")) {
    await db(env);
    const r = await blogAdmin(req, env, route, role, HttpError, json);
    if (r) return r;
    throw new HttpError(404, "없는 기능이에요.");
  }
  if (route === "banner/image" && req.method === "POST") return uploadImage(req, env);
  if (role !== "admin") throw new HttpError(403, "블로그 작성자 계정은 블로그만 쓸 수 있어요.");
  if (route === "analytics" || route.startsWith("analytics/")) {
    const r = await analyticsAdmin(req, env, route, await db(env), json);
    if (r) return r;
  }
  if (route === "stats" && req.method === "GET") return stats(req, env);
  if (route === "config" && req.method === "GET") return getConfig(req, env);
  if (route === "config" && req.method === "PUT") return putConfig(req, env);
  if (route === "config/reset" && req.method === "POST") return resetConfig(req, env);
  if (route === "audit" && req.method === "GET") return auditLog(env);
  if (route === "banner/design" && req.method === "POST") return designBanner(req, env);
  if (route === "banner/background" && req.method === "POST") return designBackground(req, env);
  if (route === "banner/image" && req.method === "POST") return uploadImage(req, env);
  if (route === "banner/nanobanana" && req.method === "POST") return nanoBanana(req, env);
  if (route === "inquiries" && req.method === "GET") return listInquiries(env);
  if (route === "inquiries" && req.method === "PUT") return updateInquiry(req, env);
  if (route === "aff" && req.method === "GET") return affAdminList(env);
  if (route === "aff" && req.method === "POST") return affSave(req, env);
  if (route === "aff/lookup" && req.method === "POST") return affLookup(req, env);
  if (route === "aff" && req.method === "DELETE") return affDelete(req, env);
  throw new HttpError(404, "없는 기능이에요.");
}

async function login(req, env) {
  const ip = req.headers.get("cf-connecting-ip") || "local";
  const d = await db(env);
  const since = Date.now() - 15 * 60e3;
  const fails = await d.prepare("SELECT COUNT(*) n FROM login_fail WHERE ip=? AND ts>?").bind(ip, since).first("n");
  if (fails >= 5) throw new HttpError(429, "로그인 실패가 많아 15분 동안 막혔어요. 잠시 뒤 다시 시도해 주세요.");
  let b = {};
  try { b = await req.json(); } catch { /* 빈 요청 */ }
  const okId = await safeEqual(String(b.id || ""), adminId(env), env.ADMIN_KEY);
  const okPw = await safeEqual(String(b.password || ""), env.ADMIN_KEY, env.ADMIN_KEY);
  // 블로그 작성자: 피클(BLOG_ID·BLOG_KEY)과 뮤즈(아이디 muse·MUSE_KEY). 둘 다 '블로그' 탭만 쓴다
  const pickleOk = !!env.BLOG_KEY && env.BLOG_KEY.length >= 12 &&
    (await safeEqual(String(b.id || ""), blogId(env), env.ADMIN_KEY)) && (await safeEqual(String(b.password || ""), env.BLOG_KEY, env.ADMIN_KEY));
  const museOk = !pickleOk && !!env.MUSE_KEY && env.MUSE_KEY.length >= 12 &&
    (await safeEqual(String(b.id || ""), "muse", env.ADMIN_KEY)) && (await safeEqual(String(b.password || ""), env.MUSE_KEY, env.ADMIN_KEY));
  const blogOk = pickleOk || museOk;
  if (!(okId && okPw) && !blogOk) {
    await d.batch([
      d.prepare("INSERT INTO login_fail VALUES (?,?)").bind(ip, Date.now()),
      d.prepare("DELETE FROM login_fail WHERE ts<?").bind(Date.now() - 86400e3),
    ]);
    throw new HttpError(401, `아이디나 비밀번호가 맞지 않아요. (${4 - fails}번 더 틀리면 15분 동안 막혀요)`);
  }
  await d.batch([
    d.prepare("DELETE FROM login_fail WHERE ip=?").bind(ip),
    d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "login", (blogOk && !(okId && okPw) ? `블로그 작성자(${museOk ? "뮤즈" : "피클"}) · ` : "") + (req.cf?.country || "")),
  ]);
  const role = okId && okPw ? "admin" : "blog";
  return json({ token: await makeToken(env, role), hours: SESSION_HOURS, role });
}

function daysBack(n) {
  const out = [];
  const now = Date.now();
  for (let i = n - 1; i >= 0; i--) out.push(today(new Date(now - i * 86400e3)));
  return out;
}

async function statsData(env, n = 30) {
  const d = await db(env);
  const days = daysBack(n);
  const from = days[0];
  const d7 = days[days.length - 7];
  const q = (sql, ...args) => d.prepare(sql).bind(...args).all().then((r) => r.results);
  const [dau, installs, versions, events, oses, clicks, clickDay, totals, wau, dl7, dlTotal, dlDay] = await Promise.all([
    q("SELECT day, app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY day, app", from),
    q("SELECT day, app, COUNT(*) n FROM first_seen WHERE day>=? GROUP BY day, app", from),
    q("SELECT app, ver, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY app, ver ORDER BY n DESC", d7),
    q("SELECT app, ev, COUNT(*) n FROM pings WHERE day>=? AND ev!='open' GROUP BY app, ev ORDER BY n DESC", d7),
    q("SELECT os, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY os ORDER BY n DESC LIMIT 6", d7),
    q("SELECT banner, app, COUNT(*) n FROM clicks WHERE day>=? GROUP BY banner, app ORDER BY n DESC", d7),
    q("SELECT day, COUNT(*) n FROM clicks WHERE day>=? GROUP BY day", from),
    q("SELECT app, COUNT(*) n FROM first_seen GROUP BY app"),
    q("SELECT app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY app", d7),
    q(`SELECT app, COUNT(*) n FROM downloads WHERE day>=? AND ${DL_CLEAN} GROUP BY app`, d7),
    q(`SELECT app, COUNT(*) n FROM downloads WHERE ${DL_CLEAN} GROUP BY app`),
    q(`SELECT day, app, COUNT(*) n FROM downloads WHERE day>=? AND ${DL_CLEAN} GROUP BY day, app`, from),
  ]);
  // 사이트 방문자 (하루마다 바뀌는 익명 값 기준). 웹 도구 이벤트는 페이지뷰에서 뺀다
  const [visitDay, live, topToday] = await Promise.all([
    q(`SELECT day, COUNT(DISTINCT vid) uv, SUM(CASE WHEN ${PAGE_SQL} THEN 1 ELSE 0 END) pv FROM pageviews WHERE day>=? GROUP BY day`, from),
    d.prepare("SELECT COUNT(DISTINCT vid) n FROM pageviews WHERE ts>=?").bind(Date.now() - 30 * 60e3).first("n"),
    q(`SELECT path, COUNT(DISTINCT vid) uv FROM pageviews WHERE day=? AND ${PAGE_SQL} GROUP BY path ORDER BY uv DESC LIMIT 8`, days[days.length - 1]),
  ]);
  const inqNew = await d.prepare("SELECT COUNT(*) n FROM inquiries WHERE status='new'").first("n");
  const aff7 = await d.prepare("SELECT COUNT(*) n FROM aff_clicks WHERE day>=?").bind(d7).first("n");
  return { days, dau, installs, versions, events, oses, clicks, clickDay, totals, wau, dl7, dlTotal, dlDay, visitDay, live: live || 0, topToday,
    inqNew, aff7, apps: APPS, today: today() };
}

async function stats(req, env) {
  const n = Math.min(90, Math.max(7, Number(new URL(req.url).searchParams.get("days")) || 30));
  return json(await statsData(env, n));
}

async function bootstrap(env, role) {
  const d = await db(env);
  if (role === "blog") {
    const [blog, comments, digest] = await Promise.all([blogListData(env), adminCommentList(d), digestData(d, today())]);
    return json({ role, blog, comments: { items: comments }, digest });
  }
  return json({ role, stats: await statsData(env, 30) });
}

async function getConfig(req, env) {
  const c = await currentConfig(req, env);
  return json(c);
}

// 프로그램 배너가 연결할 수 있는 곳: 칼렛스토어(기본 자리), 마이마이미(옆 자리)
const BANNER_TARGET = /^https:\/\/(([a-z0-9-]+\.)*caretstore\.co\.kr|(www\.)?mymyme\.app|(www\.)?caretsoft\.co\.kr)\//;
const BANNER_SLOTS = ["main", "side", "third"]; // 프로그램 하단 배너 3칸
const URL_RE = /^(https:\/\/|http:\/\/(127\.0\.0\.1|localhost)(:\d+)?\/)[^\s"'<>]+$/; // 로컬 개발 서버 주소 허용
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const VER_RE = /^\d+(\.\d+){0,3}$/;

function validate(cfg) {
  const errs = [];
  if (!cfg || typeof cfg !== "object") throw new HttpError(400, "설정 형식이 맞지 않아요.");
  const ids = new Set();
  const banners = (cfg.banners || []).map((b, i) => {
    const at = `배너 ${i + 1}`;
    const id = clip(b.id, 60).trim();
    if (!/^[a-z0-9-]{2,60}$/.test(id)) errs.push(`${at}: 아이디는 영어 소문자·숫자·하이픈만 써 주세요.`);
    if (ids.has(id)) errs.push(`${at}: 아이디 '${id}'가 겹쳐요.`);
    ids.add(id);
    if (!clip(b.title, 80).trim()) errs.push(`${at}: 제목을 적어 주세요.`);
    const target = clip(b.target || b.url, 600).trim();
    if (!BANNER_TARGET.test(target)) errs.push(`${at}: 연결 주소는 caretstore.co.kr · mymyme.app · caretsoft.co.kr 주소만 쓸 수 있어요.`);
    if (b.image && !URL_RE.test(b.image)) errs.push(`${at}: 이미지 주소가 https로 시작하지 않아요.`);
    if (b.start && !DATE_RE.test(b.start)) errs.push(`${at}: 시작일 형식은 2026-12-16처럼 적어 주세요.`);
    if (b.end && !DATE_RE.test(b.end)) errs.push(`${at}: 종료일 형식은 2027-03-31처럼 적어 주세요.`);
    if (b.start && b.end && b.start > b.end) errs.push(`${at}: 종료일이 시작일보다 빨라요.`);
    const apps = Array.isArray(b.apps) && b.apps.length ? b.apps.filter((a) => a === "*" || APPS.includes(a)) : ["*"];
    return {
      id, title: clip(b.title, 80).trim(), sub: clip(b.sub, 120).trim(), image: clip(b.image, 600).trim(),
      url: target, target, slot: BANNER_SLOTS.includes(b.slot) ? b.slot : "main", start: b.start || "", end: b.end || "", apps: apps.length ? apps : ["*"],
      weight: Math.max(1, Math.min(10, Number(b.weight) || 1)), enabled: b.enabled !== false,
      design: cleanDesign(b.design),
    };
  });
  const apps = {};
  for (const name of APPS) {
    const a = (cfg.apps || {})[name] || {};
    if (a.latest && !VER_RE.test(a.latest)) errs.push(`${name}: 최신 버전은 1.0.0처럼 적어 주세요.`);
    if (a.force_below && !VER_RE.test(a.force_below)) errs.push(`${name}: 강제 업데이트 기준 버전 형식이 맞지 않아요.`);
    if (a.download && !/^https:\/\/(caretsoft\.co\.kr|www\.caretsoft\.co\.kr|github\.com)\//.test(a.download)) {
      errs.push(`${name}: 다운로드 주소는 caretsoft.co.kr 또는 github.com 주소만 쓸 수 있어요.`);
    }
    apps[name] = { latest: clip(a.latest, 16), download: clip(a.download, 600), notes: clip(a.notes, 120), force_below: clip(a.force_below, 16) };
  }
  const n = cfg.notice || {};
  if (n.url && !/^https:\/\/([a-z0-9-]+\.)*(caretsoft|caretstore)\.co\.kr\//.test(n.url)) errs.push("공지: 링크는 caretsoft·caretstore 주소만 쓸 수 있어요.");
  const notice = { id: n.text ? clip(n.id || "n" + Date.now().toString(36), 30) : "", text: clip(n.text, 100), url: clip(n.url, 600) };
  if (errs.length) throw new HttpError(400, errs.join("\n"));
  return { updated: today(), banners, apps, notice };
}

async function putConfig(req, env) {
  let body;
  try { body = await req.json(); } catch { throw new HttpError(400, "설정 형식이 맞지 않아요."); }
  const cfg = validate(body);
  const d = await db(env);
  await d.batch([
    d.prepare("INSERT INTO config VALUES ('apps', ?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v, updated=excluded.updated")
      .bind(JSON.stringify(cfg), Date.now()),
    d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "config",
      `배너 ${cfg.banners.length}개 (켜짐 ${cfg.banners.filter((b) => b.enabled).length}) · 공지 ${cfg.notice.text ? "있음" : "없음"}`),
  ]);
  return json({ ok: true, cfg });
}

async function resetConfig(req, env) {
  const d = await db(env);
  await d.batch([
    d.prepare("DELETE FROM config WHERE k='apps'"),
    d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "reset", "저장소 파일(api/apps.json)로 되돌림"),
  ]);
  return json({ ok: true });
}

async function auditLog(env) {
  const d = await db(env);
  const r = await d.prepare("SELECT ts, action, detail FROM audit ORDER BY ts DESC LIMIT 50").all();
  return json({ items: r.results });
}

// ---------------------------------------------------------------------------
// 배너 디자인 (프롬프트 → AI 문구·색 3가지 → 관리자 화면이 그림으로 그림 → PNG 저장)
// ---------------------------------------------------------------------------
const THEMES = ["forest", "kraft", "mint", "night", "sunset", "berry", "paper"];
const ICONS = ["box", "tape", "leaf", "footprint", "gift", "truck", "sparkle", "percent", "bag", "cup"];
const LAYOUTS = ["icon-left", "text-only", "icon-right"];

function cleanDesign(d) {
  if (!d || typeof d !== "object") return undefined;
  return {
    badge: clip(d.badge, 16), headline: clip(d.headline, 30), sub: clip(d.sub, 48), cta: clip(d.cta, 10),
    theme: THEMES.includes(d.theme) ? d.theme : "forest", icon: ICONS.includes(d.icon) ? d.icon : "box",
    layout: LAYOUTS.includes(d.layout) ? d.layout : "icon-left",
    bg: URL_RE.test(d.bg || "") ? clip(d.bg, 300) : "",
    keyword: clip(d.keyword, 30), prompt: clip(d.prompt, 300), mode: d.mode === "nb" ? "nb" : "",
  };
}

const FACTS = `확인된 사실(이것만 주장 가능):
- 칼렛스토어: 국내 1위 친환경 패키지 솔루션. 박스·봉투·테이프·완충재, 소량 맞춤 제작.
- 리펄프테이프: 국내 1위 100% 재활용 가능한 종이 테이프. 떼지 않고 박스째 종이 재활용. 환경표지 인증, 혁신제품 지정.
- 스텝포넷제로: 칼렛바이오의 탄소중립 친환경 브랜드. "탄소중립을 위한 발자국".`;

const DESIGN_SYSTEM = `너는 칼렛스토어의 배너 카피라이터이자 디자이너야. 무료 윈도우 프로그램(caretsoft) 아래에 뜨는 720×144 가로 배너를 만든다.
${FACTS}
규칙:
- 위 사실과 사용자 요청에 적힌 내용만 쓴다. 가격·할인율·기간·수상·수치를 지어내지 않는다. "최저가", "No.1"(국내 1위 외) 같은 근거 없는 표현 금지.
- 한국어. 해요체 또는 명사형. 짧고 또렷하게.
- badge: 0~10자 (예: "국내 1위", "연말 특가"). 요청에 근거가 없으면 "국내 1위" 또는 빈 문자열.
- headline: 8~22자. sub: 12~36자. cta: 2~6자 (예: "보러 가기", "구경하기").
- theme: forest(진한 초록) | kraft(크라프트 베이지) | mint(연한 민트) | night(남색) | sunset(주황·빨강, 행사) | berry(보라) | paper(흰색·검정)
- icon: box | tape | leaf | footprint | gift | truck | sparkle | percent | bag | cup
- layout: icon-left | text-only | icon-right
- keyword: 칼렛스토어에서 검색할 상품명 (예: "리펄프테이프"). 홈으로 보내면 "".
- bg_prompt: 배경 그림용 영어 설명. 글자·로고·사람 없이 은은한 사진/일러스트 (예: "soft kraft paper texture with green leaves, minimal, warm light").
- 세 가지는 톤을 다르게 (예: 신뢰형 / 혜택형 / 감성형).
JSON만 답한다: {"variants":[{"badge":"","headline":"","sub":"","cta":"","theme":"","icon":"","layout":"","keyword":"","bg_prompt":""}, ...3개]}`;

const TEXT_MODELS = ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-70b-instruct", "@cf/meta/llama-3.1-8b-instruct"];

function pickJson(text) {
  if (typeof text === "object" && text) return text;
  const m = String(text || "").match(/\{[\s\S]*\}/);
  if (!m) throw new Error("no json");
  return JSON.parse(m[0]);
}

async function designBanner(req, env) {
  let b = {};
  try { b = await req.json(); } catch { /* 빈 요청 */ }
  const prompt = clip(b.prompt, 300).trim();
  if (prompt.length < 2) throw new HttpError(400, "어떤 배너를 원하는지 적어 주세요.");
  const messages = [
    { role: "system", content: DESIGN_SYSTEM },
    { role: "user", content: `요청: ${prompt}${b.target ? `\n연결 페이지: ${clip(b.target, 200)}` : ""}` },
  ];
  let variants = null;
  let lastErr = "";
  if (env.DESIGN_MOCK) {
    variants = [
      { badge: "국내 1위", headline: prompt.slice(0, 20), sub: "떼지 않고 박스째 종이 재활용", cta: "보러 가기", theme: "kraft", icon: "tape", layout: "icon-left", keyword: "리펄프테이프", bg_prompt: "kraft paper texture" },
      { badge: "연말 특가", headline: "올해 마지막 포장은 친환경으로", sub: "박스·봉투·테이프 한 곳에서", cta: "구경하기", theme: "sunset", icon: "gift", layout: "icon-right", keyword: "", bg_prompt: "warm festive bokeh" },
      { badge: "", headline: "탄소중립을 위한 발자국", sub: "오늘의 포장 하나로 친환경 한걸음", cta: "알아보기", theme: "mint", icon: "footprint", layout: "text-only", keyword: "스텝포넷제로", bg_prompt: "soft green leaves" },
    ];
  } else {
    if (!env.AI) throw new HttpError(503, "AI 기능이 아직 연결되지 않았어요.");
    for (const model of TEXT_MODELS) {
      try {
        const r = await env.AI.run(model, { messages, max_tokens: 900, temperature: 0.8, response_format: { type: "json_object" } });
        const j = pickJson(r.response ?? r);
        if (Array.isArray(j.variants) && j.variants.length) { variants = j.variants; break; }
      } catch (e) {
        lastErr = String(e?.message || e).slice(0, 120);
        try {  // JSON 모드를 지원하지 않는 모델이면 일반 모드로 한 번 더
          const r = await env.AI.run(model, { messages, max_tokens: 900, temperature: 0.8 });
          const j = pickJson(r.response ?? r);
          if (Array.isArray(j.variants) && j.variants.length) { variants = j.variants; break; }
        } catch (e2) { lastErr = String(e2?.message || e2).slice(0, 120); }
      }
    }
  }
  if (!variants) throw new HttpError(502, "AI가 배너를 만들지 못했어요. 잠시 뒤 다시 시도해 주세요." + (lastErr ? `\n(${lastErr})` : ""));
  const out = variants.slice(0, 3).map((v) => ({ ...cleanDesign({ ...v, prompt }), bg_prompt: clip(v.bg_prompt, 200) }));
  const d = await db(env);
  await d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "design", prompt.slice(0, 80)).run();
  return json({ variants: out });
}

async function designBackground(req, env) {
  let b = {};
  try { b = await req.json(); } catch { /* 빈 요청 */ }
  const prompt = clip(b.prompt, 200).trim() || "soft abstract eco-friendly packaging texture, minimal";
  if (env.DESIGN_MOCK) return json({ image: "" });
  if (!env.AI) throw new HttpError(503, "AI 기능이 아직 연결되지 않았어요.");
  try {
    const r = await env.AI.run("@cf/black-forest-labs/flux-1-schnell", {
      prompt: `${prompt}. wide banner background, no text, no letters, no logo, no people, plenty of empty space`,
      steps: 6,
    });
    return json({ image: r.image ? "data:image/jpeg;base64," + r.image : "" });
  } catch (e) {
    throw new HttpError(502, "배경 그림을 만들지 못했어요. 배경 없이 만들거나 잠시 뒤 다시 시도해 주세요.");
  }
}

async function uploadImage(req, env) {
  let b = {};
  try { b = await req.json(); } catch { throw new HttpError(400, "이미지를 받지 못했어요."); }
  const m = String(b.data || "").match(/^data:(image\/(png|jpeg|webp));base64,([A-Za-z0-9+/=]+)$/);
  if (!m) throw new HttpError(400, "PNG·JPG·WebP 이미지만 올릴 수 있어요.");
  const bytes = Uint8Array.from(atob(m[3]), (c) => c.charCodeAt(0));
  if (bytes.length > 1200 * 1024) throw new HttpError(400, "이미지가 너무 커요 (1.2MB 이하). 관리자 화면을 새로고침한 뒤 다시 저장해 주세요.");
  const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].slice(0, 6).map((x) => x.toString(16).padStart(2, "0")).join("");
  const base = clip(String(b.id || "banner").toLowerCase().replace(/[^a-z0-9-]/g, ""), 40) || "banner";
  const ext = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[m[1]];
  const name = `${base}-${hash}.${ext}`;
  const d = await db(env);
  await d.prepare("INSERT OR IGNORE INTO images VALUES (?,?,?,?)").bind(name, m[1], bytes, Date.now()).run();
  return json({ url: `${new URL(req.url).origin}/api/banner/${name}`, name });
}

async function bannerImage(env, name) {
  if (!/^[a-z0-9-]{1,60}\.(png|jpg|webp)$/.test(name) || !env.DB) return new Response("not found", { status: 404 });
  const row = await (await db(env)).prepare("SELECT mime, data FROM images WHERE name=?").bind(name).first();
  if (!row) return new Response("not found", { status: 404 });
  return new Response(new Uint8Array(row.data), {
    headers: { "content-type": row.mime, "cache-control": "public, max-age=31536000, immutable" },
  });
}

// ---------------------------------------------------------------------------
// 다운로드: 수를 세고 최신 설치 파일(GitHub 릴리스)로 보내기
// ---------------------------------------------------------------------------
async function download(req, env, ctx, slug) {
  const app = SLUG[slug];
  if (!app) return Response.redirect(new URL("/", req.url).toString(), 302);
  const u = new URL(req.url);
  const src = clip(u.searchParams.get("from") || u.searchParams.get("utm_source") || (req.headers.get("referer") ? "site" : "direct"), 20);
  // 휴대폰·태블릿은 설치할 수 없으니 설치 파일 대신 사용법 페이지(PC로 링크 보내기 안내)로 보낸다. 다운로드로 세지 않고 이벤트로만 남긴다
  const ua0 = agent(req.headers.get("user-agent"));
  if ((ua0.device === "mobile" || ua0.device === "tablet") && !u.searchParams.has("force")) {
    const page = app.replace("Caret", "").toLowerCase();
    if (env.DB && !ua0.bot) ctx.waitUntil((async () => {
      const d = await db(env); const v = await visit(req, env);
      await d.prepare("INSERT INTO pageviews VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)")
        .bind(Date.now(), v.day, v.hour, `/${page}/dl_mobile`, "", src, "", "", v.country, v.device, v.os, v.browser, v.vid).run();
    })().catch((e) => console.error(e)));
    const lp = (src.match(/^(?:blog_)?(en|ja)(?:_|$)/) || [])[1];  // 영어·일본어 페이지·블로그에서 온 링크는 그 언어 사용법으로
    return Response.redirect(new URL(`${lp ? "/" + lp : ""}/${page}?from=mobile_dl#download`, req.url).toString(), 302);
  }
  if (env.DB) {
    ctx.waitUntil((async () => {
      const d = await db(env);
      const v = await visit(req, env);
      if (v.bot) return; // 검색봇·점검 도구는 세지 않음
      let ref = "";
      try { const r = new URL(req.headers.get("referer") || ""); ref = r.hostname.replace(/^www\./, "") === u.hostname.replace(/^www\./, "") ? r.pathname : r.hostname; } catch { /* 없음 */ }
      await d.prepare(`INSERT INTO downloads (ts, day, app, src, country, hour, ref, medium, campaign, device, os, browser, vid)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)`).bind(Date.now(), v.day, app, src, v.country, v.hour, clip(ref, 80),
        clip(u.searchParams.get("utm_medium"), 40), clip(u.searchParams.get("utm_campaign"), 60), v.device, v.os, v.browser, v.vid).run();
    })().catch((e) => console.error(e)));
  }
  return Response.redirect(RELEASE + `${app}_Setup.exe`, 302);
}

// ---------------------------------------------------------------------------
// 문의 · 개발 의뢰 접수
// ---------------------------------------------------------------------------
const KINDS = { dev: "소프트웨어 개발 의뢰", b2b: "기업·제휴(B2B)", idea: "기능 건의", bug: "오류 신고", etc: "의견·기타" };

async function contact(req, env) {
  if (req.method !== "POST") return json({ ok: false }, 405);
  let b = {};
  try { b = await req.json(); } catch { throw new HttpError(400, "보낸 내용을 읽지 못했어요."); }
  if (b.website) return json({ ok: true }); // 자동 등록 프로그램이 채우는 숨은 칸
  const kind = KINDS[b.kind] ? b.kind : "etc";
  const email = clip(b.email, 120).trim();
  const body = clip(b.body, 4000).trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new HttpError(400, "답장을 받을 이메일 주소를 확인해 주세요.");
  if (body.length < 5) throw new HttpError(400, "내용을 조금 더 적어 주세요.");
  if (!b.agree) throw new HttpError(400, "개인정보 수집·이용에 동의해 주세요.");
  const d = await db(env);
  const ip = req.headers.get("cf-connecting-ip") || "local";
  const hour = Date.now() - 3600e3;
  const n = await d.prepare("SELECT COUNT(*) n FROM contact_rate WHERE ip=? AND ts>?").bind(ip, hour).first("n");
  if (n >= 5) throw new HttpError(429, "짧은 시간에 너무 많이 보냈어요. 잠시 뒤 다시 보내 주세요.");
  await d.batch([
    d.prepare("INSERT INTO contact_rate VALUES (?,?)").bind(ip, Date.now()),
    d.prepare("DELETE FROM contact_rate WHERE ts<?").bind(hour),
    d.prepare(`INSERT INTO inquiries (ts, kind, name, company, email, phone, budget, due, platform, body, lang, country, status, memo)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'new', '')`)
      .bind(Date.now(), kind, clip(b.name, 60), clip(b.company, 80), email, clip(b.phone, 30), clip(b.budget, 30),
        clip(b.due, 30), clip(b.platform, 60), body, clip(b.lang, 8), req.cf?.country || ""),
  ]);
  return json({ ok: true });
}

async function listInquiries(env) {
  const d = await db(env);
  const r = await d.prepare("SELECT * FROM inquiries ORDER BY id DESC LIMIT 300").all();
  return json({ items: r.results, kinds: KINDS });
}

async function updateInquiry(req, env) {
  const b = await req.json().catch(() => ({}));
  const status = ["new", "doing", "done", "spam"].includes(b.status) ? b.status : null;
  if (!b.id || !status) throw new HttpError(400, "바꿀 문의를 찾지 못했어요.");
  const d = await db(env);
  await d.prepare("UPDATE inquiries SET status=?, memo=? WHERE id=?").bind(status, clip(b.memo, 2000), Number(b.id)).run();
  return json({ ok: true });
}

// ---------------------------------------------------------------------------
// 나노바나나(Gemini 이미지)로 배너 통째로 그리기 (GEMINI_API_KEY 필요)
// ---------------------------------------------------------------------------
const NB_MODELS = { flash: ["gemini-3.1-flash-image", "4:1"], pro: ["gemini-3-pro-image", "21:9"] };

async function nanoBanana(req, env) {
  if (!env.GEMINI_API_KEY) throw new HttpError(503, "나노바나나를 쓰려면 Cloudflare에 GEMINI_API_KEY 비밀 값을 넣어 주세요.");
  const b = await req.json().catch(() => ({}));
  const v = cleanDesign(b.design || {}) || {};
  const [model, ratio] = NB_MODELS[b.model] || NB_MODELS.flash;
  const want = clip(b.prompt, 300);
  const prompt = `Design a horizontal web advertising banner for a Korean eco-friendly packaging company "칼렛스토어 (Caretstore)".
Request from the marketer (Korean): ${want}
Render EXACTLY this Korean text, spelled character by character, no other text:
- small badge: "${v.badge || ""}"
- headline (largest, bold): "${v.headline}"
- subline: "${v.sub}"
- button: "${(v.cta || "보러 가기")} →"
Layout: very wide ${ratio} banner. Keep ALL text and the main illustration inside the central horizontal band (middle 70% of the height), left-aligned text, the button at the right.
Leave the top-right corner empty (a small "광고" label will be added there).
Style: clean, modern Korean e-commerce banner, flat illustration or soft product photo of packaging (boxes, paper tape, leaves), high contrast, readable at small size.
Do not add logos, prices, discounts, numbers, people or any words other than the text above.`;
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
    body: JSON.stringify({
      contents: [{ parts: [{ text: prompt }] }],
      generationConfig: { responseModalities: ["IMAGE"], imageConfig: { aspectRatio: ratio } },
    }),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new HttpError(502, "나노바나나가 그리지 못했어요: " + clip(j.error?.message || r.status, 160));
  const part = (j.candidates?.[0]?.content?.parts || []).find((x) => x.inlineData || x.inline_data);
  const data = part && (part.inlineData || part.inline_data);
  if (!data) throw new HttpError(502, "나노바나나가 그림 대신 다른 답을 했어요. 요청을 바꿔 다시 시도해 주세요.");
  const d = await db(env);
  await d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "nanobanana", `${model} · ${v.headline}`).run();
  return json({ image: `data:${data.mimeType || data.mime_type || "image/png"};base64,${data.data}`, model });
}

// ---------------------------------------------------------------------------
// 제휴 상품 (사이트 '함께 쓰면 좋은 제품' 카드): 쿠팡파트너스 · 토스쇼핑 쉐어링크
//  - 자리(slot)별로 최대 6개, 켜짐 + 기간 안의 것만 보인다. 링크는 쿠팡파트너스·쉐어링크 주소만.
//  - 카드 링크는 제휴 링크 그대로(중간 경유 없음). 클릭은 /api/aff/click 으로 따로 센다.
//  - 쉐어링크는 토스쇼핑 앱 상품 화면의 [쉐어링크 공유하기]로 만든 링크(toss.im/_m/… · toss.shopping/…)만 수익이 잡힌다.
//    (Open API의 상품 조회는 토스쇼핑 인증 크리에이터 전용이고, 링크 발급 API는 고정 서버 IP가 필요해 Workers에선 쓰지 않는다)
// ---------------------------------------------------------------------------
const AFF_SLOTS = { capture: "캡처 사용법", image: "이미지 사용법", pdf: "PDF 사용법", zip: "압축 사용법", care: "PC 점검 사용법", view: "사진 뷰어 사용법", record: "화면 녹화 사용법", sheet: "엑셀 합치기 사용법", dup: "중복·용량 정리 사용법", box: "박스 계산기", margin: "마진 계산기", vat: "부가세 계산기", mask: "개인정보 가리기", qr: "QR·라벨", home: "홈", phone: "휴대폰 점검", calm: "칼렛멍 (끝 화면)", blog: "블로그 (목록 · 업무 팁·소식 글 · 분류 자리가 빈 글)" };
const AFF_PER_SLOT = 6;
const AFF_COUPANG = /^https:\/\/(link\.coupang\.com|coupa\.ng)\/[A-Za-z0-9/_\-?=&.%]+$/;
// 쉐어링크: 단축(toss.im/_m/…, toss.shopping/_m/…) 또는 추적 키(k=)가 붙은 원본 주소만. 일반 상품 주소는 수익이 안 잡혀 받지 않는다.
const AFF_TOSS = /^https:\/\/(toss\.im\/_m\/[A-Za-z0-9_-]+|toss\.shopping\/_m\/[A-Za-z0-9_-]+|toss\.shopping\/[A-Za-z0-9/_-]+\?(?:[A-Za-z0-9_\-=&.%]*&)?k=[A-Za-z0-9_\-.%]+[A-Za-z0-9_\-=&.%]*)$/;
const AFF_URL = { test: (u) => AFF_COUPANG.test(u) || AFF_TOSS.test(u) };
const affProvider = (u) => (AFF_TOSS.test(String(u || "")) ? "toss" : "coupang");
const AFF_LINK_MSG = "쿠팡파트너스 링크(https://link.coupang.com/… · https://coupa.ng/…) 또는 토스쇼핑 쉐어링크(https://toss.im/_m/… · https://toss.shopping/…)만 넣을 수 있어요.";
const AFF_IMG = /^(\/api\/banner\/[a-z0-9-]{1,60}\.(png|jpg|webp)|https:\/\/[a-z0-9.-]*(coupangcdn\.com|toss\.im|toss\.shopping|tossshopping\.com|tossinvest\.com)\/[^\s"'<>]+)$/;

async function affList(req, env) {
  const slot = new URL(req.url).searchParams.get("slot");
  if (!AFF_SLOTS[slot] || !env.DB) return json({ items: [] });
  const t = today();
  const r = await (await db(env)).prepare(`SELECT id, title, reason, url, img FROM aff_items WHERE slot=? AND enabled=1
    AND (start IS NULL OR start='' OR start<=?) AND (end IS NULL OR end='' OR end>=?) ORDER BY sort, id LIMIT ?`)
    .bind(slot, t, t, AFF_PER_SLOT).all();
  for (const it of r.results) it.p = affProvider(it.url);
  return json({ items: r.results }, 200, { "cache-control": "public, max-age=120" });
}

async function affClick(req, env) {
  if (req.method !== "POST") throw new HttpError(405, "POST만 받아요.");
  let b = {};
  try { b = JSON.parse(await req.text()); } catch { /* sendBeacon 본문 */ }
  const id = Number(b.id);
  if (!Number.isInteger(id) || id < 1) return json({ ok: false });
  const d = await db(env);
  const it = await d.prepare("SELECT slot FROM aff_items WHERE id=?").bind(id).first();
  if (it) await d.prepare("INSERT INTO aff_clicks VALUES (?,?,?,?,?)").bind(Date.now(), today(), id, it.slot, clip(req.cf?.country, 4)).run();
  return json({ ok: true });
}

async function affAdminList(env) {
  const d = await db(env);
  const d7 = daysBack(7)[0];
  const [items, c7, call] = await Promise.all([
    d.prepare("SELECT * FROM aff_items ORDER BY slot, sort, id").all().then((r) => r.results),
    d.prepare("SELECT item, COUNT(*) n FROM aff_clicks WHERE day>=? GROUP BY item").bind(d7).all().then((r) => r.results),
    d.prepare("SELECT item, COUNT(*) n FROM aff_clicks GROUP BY item").all().then((r) => r.results),
  ]);
  const m7 = Object.fromEntries(c7.map((r) => [r.item, r.n])), ma = Object.fromEntries(call.map((r) => [r.item, r.n]));
  for (const it of items) { it.c7 = m7[it.id] || 0; it.call = ma[it.id] || 0; }
  return json({ items, slots: AFF_SLOTS, perSlot: AFF_PER_SLOT, today: today() });
}

// 제휴 링크 → 상품 이름·사진 자동으로 가져오기 (막히면 found:false, 관리자 화면이 카드 이미지를 만든다)
async function affLookup(req, env) {
  const b = await req.json().catch(() => ({}));
  const url = String(b.url || "").trim();
  if (!AFF_URL.test(url)) throw new HttpError(400, AFF_LINK_MSG);
  const toss = affProvider(url) === "toss";
  const headers = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "accept": "text/html,application/xhtml+xml", "accept-language": "ko-KR,ko;q=0.9",
  };
  let cur = url, productUrl = "", html = "";
  try {
    for (let i = 0; i < 6; i++) {
      const r = await fetch(cur, { headers, redirect: "manual", signal: AbortSignal.timeout(6000) });
      const loc = r.headers.get("location");
      if (r.status >= 300 && r.status < 400 && loc) { cur = new URL(loc, cur).toString(); continue; }
      if (/coupang\.com\/vp\/products\/|toss\.shopping\/t\//.test(cur)) productUrl = cur;
      if (r.ok) html = (await r.text()).slice(0, 400000);
      break;
    }
  } catch { /* 시간 초과·차단 */ }
  if (!productUrl && /coupang\.com\/vp\/products\//.test(cur)) productUrl = cur;
  const meta = (k) => {
    const m = html.match(new RegExp(`<meta[^>]+(?:property|name)=["']${k}["'][^>]*content=["']([^"']+)`, "i"))
      || html.match(new RegExp(`<meta[^>]+content=["']([^"']+)["'][^>]*(?:property|name)=["']${k}["']`, "i"));
    return m ? m[1].replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").trim() : "";
  };
  let title = meta("og:title").replace(/\s*[-|]\s*(쿠팡!?|토스쇼핑|토스)\s*$/, "");
  if (toss && /^토스(쇼핑)?$/.test(title)) title = "";
  let img = meta("og:image");
  if (img.startsWith("//")) img = "https:" + img;
  if (!AFF_IMG.test(img)) img = "";
  return json({ found: !!(title || img), title: clip(title, 80), img, provider: toss ? "toss" : "coupang", productUrl: productUrl ? productUrl.split("?")[0] : "" });
}

async function affSave(req, env) {
  const b = await req.json().catch(() => ({}));
  const slot = String(b.slot || "");
  if (!AFF_SLOTS[slot]) throw new HttpError(400, "노출 자리를 골라 주세요.");
  const title = clip(String(b.title || "").trim(), 40), reason = clip(String(b.reason || "").trim(), 60);
  const url = String(b.url || "").trim(), img = String(b.img || "").trim();
  if (!title) throw new HttpError(400, "상품 이름을 적어 주세요.");
  if (!AFF_URL.test(url)) throw new HttpError(400, AFF_LINK_MSG);
  if (!AFF_IMG.test(img)) throw new HttpError(400, "상품 사진을 올리거나 쿠팡·토스쇼핑 이미지 주소를 넣어 주세요.");
  const date = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(String(s || "")) ? s : "");
  const start = date(b.start), end = date(b.end);
  if (start && end && end < start) throw new HttpError(400, "끝나는 날이 시작일보다 빨라요.");
  const sort = Math.max(0, Math.min(99, Number(b.sort) || 0)), enabled = b.enabled === false ? 0 : 1;
  const d = await db(env);
  const now = Date.now();
  if (b.id) {
    await d.prepare("UPDATE aff_items SET slot=?, title=?, reason=?, url=?, img=?, sort=?, enabled=?, start=?, end=?, updated=? WHERE id=?")
      .bind(slot, title, reason, url, img, sort, enabled, start, end, now, Number(b.id)).run();
  } else {
    await d.prepare("INSERT INTO aff_items (slot, title, reason, url, img, sort, enabled, start, end, created, updated) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
      .bind(slot, title, reason, url, img, sort, enabled, start, end, now, now).run();
  }
  await d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(now, "aff", `${b.id ? "수정" : "추가"}: ${AFF_SLOTS[slot]} · ${title}`).run();
  return json({ ok: true });
}

async function affDelete(req, env) {
  const id = Number(new URL(req.url).searchParams.get("id"));
  if (!id) throw new HttpError(400, "지울 상품을 찾지 못했어요.");
  const d = await db(env);
  const it = await d.prepare("SELECT title FROM aff_items WHERE id=?").bind(id).first();
  await d.batch([
    d.prepare("DELETE FROM aff_items WHERE id=?").bind(id),
    d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "aff", `삭제: ${it?.title || id}`),
  ]);
  return json({ ok: true });
}
