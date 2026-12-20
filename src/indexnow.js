/* IndexNow: 바뀐 주소를 네이버·빙 등에 바로 알린다 (키는 공개값: /42ab119e237557c5d38f32b042923798.txt).
 * 크론 3시간마다 sitemap.xml에서 lastmod가 지난번과 달라진 주소만 보낸다. 보낸 기록은 D1 표 indexnow(loc, mod). 실패하면 기록하지 않아 다음에 다시 보낸다. */
import { sitemapXml } from './blog.js';
const KEY = '42ab119e237557c5d38f32b042923798', HOST = 'caretsoft.co.kr', SITE = 'https://' + HOST + '/';
const ENGINES = ['https://searchadvisor.naver.com/indexnow', 'https://api.indexnow.org/indexnow'];
export async function indexNowRun(env) {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS indexnow (loc TEXT PRIMARY KEY, mod TEXT, sent INTEGER)').run();
  const x = await sitemapXml(env, 'https://' + HOST); // 정적 사이트맵 + 발행한 블로그 글
  const list = [...x.matchAll(/<url>([\s\S]*?)<\/url>/g)].map((m) => ({ loc: ((m[1].match(/<loc>([^<]+)<\/loc>/) || [])[1] || '').trim(), mod: ((m[1].match(/<lastmod>([^<]+)<\/lastmod>/) || [])[1] || '').trim() })).filter((u) => u.loc.indexOf(SITE) === 0);
  const seen = new Map(((await env.DB.prepare('SELECT loc, mod FROM indexnow').all()).results || []).map((r) => [r.loc, r.mod]));
  const pick = list.filter((u) => seen.get(u.loc) !== u.mod);
  if (!pick.length) return { ok: true, sent: 0 };
  const body = JSON.stringify({ host: HOST, key: KEY, keyLocation: SITE + KEY + '.txt', urlList: pick.map((u) => u.loc) });
  const res = {};
  for (const e of ENGINES) { try { res[new URL(e).host] = (await fetch(e, { method: 'POST', headers: { 'Content-Type': 'application/json; charset=utf-8' }, body })).status; } catch (err) { res[new URL(e).host] = 'error'; } }
  if (Object.values(res).some((s) => s === 200 || s === 202)) await env.DB.batch(pick.map((u) => env.DB.prepare('INSERT OR REPLACE INTO indexnow (loc, mod, sent) VALUES (?, ?, ?)').bind(u.loc, u.mod, Date.now())));
  return { ok: true, sent: pick.length, res };
}
