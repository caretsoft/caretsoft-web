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

const APPS = ["CaretCapture", "CaretImage", "CaretPDF"];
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
];
let schemaReady = false;

async function db(env) {
  if (!env.DB) throw new HttpError(503, "데이터베이스(D1)가 아직 연결되지 않았어요.");
  if (!schemaReady) {
    await env.DB.batch(SCHEMA.map((s) => env.DB.prepare(s)));
    schemaReady = true;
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

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const p = url.pathname;
    try {
      if (p === "/api/ping") return await ping(req, env);
      if (p === "/api/apps.json") return await appsJson(req, env);
      if (p.startsWith("/api/go/")) return await go(req, env, ctx, decodeURIComponent(p.slice(8)));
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
  out.banners = (out.banners || []).filter((b) => b.enabled !== false).map((b) => {
    const { target, enabled, ...rest } = b;
    if (target) rest.url = `${origin}/api/go/${encodeURIComponent(b.id)}`;
    return rest;
  });
  return out;
}

async function appsJson(req, env) {
  const { cfg } = await currentConfig(req, env);
  return new Response(JSON.stringify(publicConfig(cfg, new URL(req.url).origin)), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300" },
  });
}

async function go(req, env, ctx, id) {
  const { cfg } = await currentConfig(req, env);
  const b = (cfg.banners || []).find((x) => x.id === id);
  const target = b && (b.target || b.url);
  if (!target || !/^https:\/\/([a-z0-9-]+\.)*caretstore\.co\.kr\//.test(target)) {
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

async function makeToken(env) {
  const payload = b64u(enc.encode(JSON.stringify({ sub: adminId(env), exp: Date.now() + SESSION_HOURS * 3600e3 })));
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
}

const adminId = (env) => env.ADMIN_ID || "idoo21c";

async function admin(req, env, route) {
  if (!env.ADMIN_KEY) throw new HttpError(503, "관리자 비밀번호(ADMIN_KEY)가 아직 설정되지 않았어요.");
  if (route === "login" && req.method === "POST") return login(req, env);
  await checkToken(req, env);
  if (route === "stats" && req.method === "GET") return stats(req, env);
  if (route === "config" && req.method === "GET") return getConfig(req, env);
  if (route === "config" && req.method === "PUT") return putConfig(req, env);
  if (route === "config/reset" && req.method === "POST") return resetConfig(req, env);
  if (route === "audit" && req.method === "GET") return auditLog(env);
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
  if (!(okId && okPw)) {
    await d.batch([
      d.prepare("INSERT INTO login_fail VALUES (?,?)").bind(ip, Date.now()),
      d.prepare("DELETE FROM login_fail WHERE ts<?").bind(Date.now() - 86400e3),
    ]);
    throw new HttpError(401, `아이디나 비밀번호가 맞지 않아요. (${4 - fails}번 더 틀리면 15분 동안 막혀요)`);
  }
  await d.batch([
    d.prepare("DELETE FROM login_fail WHERE ip=?").bind(ip),
    d.prepare("INSERT INTO audit VALUES (?,?,?)").bind(Date.now(), "login", req.cf?.country || ""),
  ]);
  return json({ token: await makeToken(env), hours: SESSION_HOURS });
}

function daysBack(n) {
  const out = [];
  const now = Date.now();
  for (let i = n - 1; i >= 0; i--) out.push(today(new Date(now - i * 86400e3)));
  return out;
}

async function stats(req, env) {
  const d = await db(env);
  const n = Math.min(90, Math.max(7, Number(new URL(req.url).searchParams.get("days")) || 30));
  const days = daysBack(n);
  const from = days[0];
  const d7 = days[days.length - 7];
  const q = (sql, ...args) => d.prepare(sql).bind(...args).all().then((r) => r.results);
  const [dau, installs, versions, events, oses, clicks, clickDay, totals, wau] = await Promise.all([
    q("SELECT day, app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY day, app", from),
    q("SELECT day, app, COUNT(*) n FROM first_seen WHERE day>=? GROUP BY day, app", from),
    q("SELECT app, ver, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY app, ver ORDER BY n DESC", d7),
    q("SELECT app, ev, COUNT(*) n FROM pings WHERE day>=? AND ev!='open' GROUP BY app, ev ORDER BY n DESC", d7),
    q("SELECT os, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY os ORDER BY n DESC LIMIT 6", d7),
    q("SELECT banner, app, COUNT(*) n FROM clicks WHERE day>=? GROUP BY banner, app ORDER BY n DESC", d7),
    q("SELECT day, COUNT(*) n FROM clicks WHERE day>=? GROUP BY day", from),
    q("SELECT app, COUNT(*) n FROM first_seen GROUP BY app"),
    q("SELECT app, COUNT(DISTINCT iid) n FROM pings WHERE day>=? GROUP BY app", d7),
  ]);
  return json({ days, dau, installs, versions, events, oses, clicks, clickDay, totals, wau, apps: APPS, today: today() });
}

async function getConfig(req, env) {
  const c = await currentConfig(req, env);
  return json(c);
}

const URL_RE = /^https:\/\/[^\s"'<>]+$/;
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
    if (!/^https:\/\/([a-z0-9-]+\.)*caretstore\.co\.kr\//.test(target)) errs.push(`${at}: 연결 주소는 caretstore.co.kr 주소만 쓸 수 있어요.`);
    if (b.image && !URL_RE.test(b.image)) errs.push(`${at}: 이미지 주소가 https로 시작하지 않아요.`);
    if (b.start && !DATE_RE.test(b.start)) errs.push(`${at}: 시작일 형식은 2026-12-16처럼 적어 주세요.`);
    if (b.end && !DATE_RE.test(b.end)) errs.push(`${at}: 종료일 형식은 2027-03-31처럼 적어 주세요.`);
    if (b.start && b.end && b.start > b.end) errs.push(`${at}: 종료일이 시작일보다 빨라요.`);
    const apps = Array.isArray(b.apps) && b.apps.length ? b.apps.filter((a) => a === "*" || APPS.includes(a)) : ["*"];
    return {
      id, title: clip(b.title, 80).trim(), sub: clip(b.sub, 120).trim(), image: clip(b.image, 600).trim(),
      url: target, target, start: b.start || "", end: b.end || "", apps: apps.length ? apps : ["*"],
      weight: Math.max(1, Math.min(10, Number(b.weight) || 1)), enabled: b.enabled !== false,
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
