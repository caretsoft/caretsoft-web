// 칼렛소프트 블로그 댓글 (caretsoft.co.kr/blog/<slug>/)
//  - D1 blog_comments: 원문 저장, 비밀번호는 salt + SHA-256 해시, IP는 해시만 저장
//  - 공개 API: GET /api/blog/comments?slug=… · POST /api/blog/comments · POST /api/blog/comments/delete (DELETE /api/blog/comments?id=… 도 가능)
//  - 관리자: /admin/api/blog/comments (GET 목록 · DELETE 삭제). 토큰이 있으면 비밀번호 없이 삭제한다.
//  - API로 내보낼 때 author·content를 HTML 이스케이프한다. 화면은 그 값을 innerHTML로 그린다.

export const COMMENTS_SCHEMA = [
  `CREATE TABLE IF NOT EXISTS blog_comments (
     id INTEGER PRIMARY KEY AUTOINCREMENT,
     post_slug TEXT NOT NULL,
     author TEXT NOT NULL,
     password_hash TEXT NOT NULL,
     content TEXT NOT NULL,
     ip_hash TEXT,
     created_at INTEGER NOT NULL,
     is_deleted INTEGER DEFAULT 0,
     deleted_at INTEGER,
     deleted_by TEXT
   )`,
  `CREATE INDEX IF NOT EXISTS blog_comments_slug ON blog_comments (post_slug, is_deleted, created_at)`,
  `CREATE INDEX IF NOT EXISTS blog_comments_ip ON blog_comments (ip_hash, created_at)`,
  `CREATE TABLE IF NOT EXISTS comment_fail (ip_hash TEXT, ts INTEGER)`,
  `CREATE INDEX IF NOT EXISTS comment_fail_ip ON comment_fail (ip_hash, ts)`,
];

const enc = new TextEncoder();
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const kst = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

async function sha256(s) {
  return hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
}

async function hashPassword(pw) {
  const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
  return `sha256$${salt}$${await sha256(`caretsoft-comment:${salt}:${pw}`)}`;
}

async function checkPassword(pw, stored) {
  const m = String(stored || "").match(/^sha256\$([0-9a-f]{32})\$([0-9a-f]{64})$/);
  if (!m) return false;
  const got = await sha256(`caretsoft-comment:${m[1]}:${pw}`);
  if (got.length !== m[2].length) return false;
  let diff = 0;
  for (let i = 0; i < got.length; i++) diff |= got.charCodeAt(i) ^ m[2].charCodeAt(i);
  return diff === 0;
}

async function clientIpHash(req, env) {
  const ip = req.headers.get("cf-connecting-ip") || "local";
  return (await sha256(`caretsoft-comment-ip:${ip}:${env.ADMIN_KEY || "caretsoft"}`)).slice(0, 32);
}

// 줄바꿈은 살리고 제어 문자만 지운다. singleLine이면 닉네임용으로 한 줄로 만든다.
function cleanText(v, singleLine) {
  let s = String(v ?? "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "");
  if (singleLine) s = s.replace(/[\r\n\t]+/g, " ");
  return s.trim();
}

// API 응답용: DB에 저장한 원문을 내보낼 때 HTML 이스케이프한다.
function publicItem(r) {
  return { id: r.id, author: esc(r.author), content: esc(r.content), created_at: r.created_at };
}

async function commentCount(d, slug) {
  return (await d.prepare("SELECT COUNT(*) n FROM blog_comments WHERE post_slug=? AND is_deleted=0").bind(slug).first("n")) || 0;
}

export async function commentsApi(req, env, path, HttpError, json, checkToken) {
  if (!env.DB) throw new HttpError(503, "데이터베이스(D1)가 아직 연결되지 않았어요.");
  const d = env.DB;
  const url = new URL(req.url);

  if (path === "/api/blog/comments") {
    if (req.method === "GET") {
      const slug = String(url.searchParams.get("slug") || "");
      if (!SLUG_RE.test(slug) || slug.length > 80) throw new HttpError(400, "글 주소가 맞지 않아요.");
      const rows = (await d.prepare(`SELECT id, author, content, created_at FROM blog_comments
        WHERE post_slug=? AND is_deleted=0 ORDER BY created_at DESC, id DESC LIMIT 500`).bind(slug).all()).results || [];
      const items = rows.map(publicItem);
      return json({ items, count: items.length });
    }
    if (req.method === "POST") return await createComment(req, env, d, HttpError, json);
    if (req.method === "DELETE") return await deleteComment(req, env, d, url, HttpError, json, checkToken);
    throw new HttpError(405, "GET·POST·DELETE만 받아요.");
  }

  if (path === "/api/blog/comments/delete") {
    if (req.method === "POST") return await deleteComment(req, env, d, url, HttpError, json, checkToken);
    throw new HttpError(405, "POST만 받아요.");
  }

  throw new HttpError(404, "없는 기능이에요.");
}

async function createComment(req, env, d, HttpError, json) {
  let b = {};
  try { b = await req.json(); } catch { throw new HttpError(400, "보낸 내용을 읽지 못했어요."); }
  if (b.website || b.hp) return json({ ok: true }); // 허니팟(자동 등록 프로그램이 채우는 숨은 칸)

  const slug = String(b.slug || "");
  if (!SLUG_RE.test(slug) || slug.length > 80) throw new HttpError(400, "글 주소가 맞지 않아요.");
  const author = cleanText(b.author, true);
  const content = cleanText(b.content, false);
  const password = String(b.password ?? "");
  if (author.length < 1 || author.length > 20) throw new HttpError(400, "닉네임은 1~20자로 적어 주세요.");
  if (password.length < 4 || password.length > 100) throw new HttpError(400, "비밀번호는 4~100자로 정해 주세요.");
  if (content.length < 1 || content.length > 1000) throw new HttpError(400, "댓글은 1~1000자로 적어 주세요.");

  const post = await d.prepare("SELECT id FROM blog_posts WHERE slug=? AND status='published' AND published<=?").bind(slug, kst()).first();
  if (!post) throw new HttpError(404, "글을 찾지 못했어요.");

  const iph = await clientIpHash(req, env);
  const now = Date.now();
  const last = await d.prepare("SELECT created_at FROM blog_comments WHERE ip_hash=? ORDER BY created_at DESC LIMIT 1").bind(iph).first();
  if (last && now - last.created_at < 15000) throw new HttpError(429, "댓글을 연달아 남길 때는 15초쯤 기다려 주세요.");
  const recent = await d.prepare("SELECT COUNT(*) n FROM blog_comments WHERE ip_hash=? AND created_at>?").bind(iph, now - 3600e3).first("n");
  if (recent >= 20) throw new HttpError(429, "한 시간에 댓글이 너무 많아요. 잠시 뒤 다시 시도해 주세요.");

  const hash = await hashPassword(password);
  const r = await d.prepare(`INSERT INTO blog_comments (post_slug, author, password_hash, content, ip_hash, created_at, is_deleted)
    VALUES (?,?,?,?,?,?,0)`).bind(slug, author, hash, content, iph, now).run();
  const id = r.meta.last_row_id;
  const count = await commentCount(d, slug);
  return json({ ok: true, item: { id, author: esc(author), content: esc(content), created_at: now }, count }, 201);
}

async function deleteComment(req, env, d, url, HttpError, json, checkToken) {
  let b = {};
  try { const t = await req.text(); if (t) b = JSON.parse(t); } catch { /* 본문 없음 */ }
  const id = Number(b.id ?? url.searchParams.get("id"));
  if (!Number.isInteger(id) || id < 1) throw new HttpError(400, "지울 댓글을 찾지 못했어요.");

  // 관리자(또는 블로그 작성자) 토큰이 있으면 비밀번호 없이 삭제한다.
  let adminRole = null;
  const auth = req.headers.get("authorization") || "";
  if (auth.startsWith("Bearer ")) {
    if (!env.ADMIN_KEY) throw new HttpError(401, "다시 로그인해 주세요.");
    adminRole = await checkToken(req, env);
  }

  const row = await d.prepare("SELECT id, post_slug, author, password_hash, is_deleted FROM blog_comments WHERE id=?").bind(id).first();
  if (!row || row.is_deleted) throw new HttpError(404, "댓글을 찾지 못했어요.");

  if (!adminRole) {
    const iph = await clientIpHash(req, env);
    const now = Date.now();
    const fails = await d.prepare("SELECT COUNT(*) n FROM comment_fail WHERE ip_hash=? AND ts>?").bind(iph, now - 15 * 60e3).first("n");
    if (fails >= 10) throw new HttpError(429, "비밀번호를 여러 번 틀려 잠시 막혔어요. 15분 뒤에 다시 시도해 주세요.");
    const pw = String(b.password ?? "");
    if (!pw) throw new HttpError(400, "비밀번호를 입력해 주세요.");
    if (!(await checkPassword(pw, row.password_hash))) {
      await d.batch([
        d.prepare("INSERT INTO comment_fail VALUES (?,?)").bind(iph, now),
        d.prepare("DELETE FROM comment_fail WHERE ts<?").bind(now - 86400e3),
      ]);
      throw new HttpError(403, "비밀번호가 맞지 않아요.");
    }
    await d.prepare("DELETE FROM comment_fail WHERE ip_hash=?").bind(iph).run().catch(() => null);
  }

  const now = Date.now();
  const ops = [d.prepare("UPDATE blog_comments SET is_deleted=1, deleted_at=?, deleted_by=? WHERE id=?").bind(now, adminRole || "author", id)];
  if (adminRole) {
    ops.push(d.prepare("INSERT INTO audit VALUES (?,?,?)")
      .bind(now, "blog", `${adminRole === "blog" ? "피클" : "관리자"} · 댓글 삭제: ${row.author}`));
  }
  await d.batch(ops);
  const count = await commentCount(d, row.post_slug);
  return json({ ok: true, id, count });
}

// 관리자 '블로그' 탭 댓글 목록 (GET /admin/api/blog/comments, /admin/api/bootstrap 공용)
export async function adminCommentList(d) {
  const rows = (await d.prepare(`SELECT c.id, c.post_slug, c.author, c.content, c.created_at, c.is_deleted, c.deleted_by,
      p.title AS post_title
    FROM blog_comments c LEFT JOIN blog_posts p ON p.slug = c.post_slug
    WHERE c.is_deleted=0 ORDER BY c.created_at DESC, c.id DESC LIMIT 200`).all()).results || [];
  return rows.map((r) => ({ ...r, author: esc(r.author), content: esc(r.content) }));
}

// 관리자 '블로그' 탭: 댓글 목록 · 삭제 (admin·pickle 계정 모두 블로그 탭 안에서 쓴다)
export async function commentsAdmin(req, d, url, role, HttpError, json) {
  if (req.method === "GET") return json({ items: await adminCommentList(d) });
  if (req.method === "DELETE") {
    const id = Number(url.searchParams.get("id"));
    if (!Number.isInteger(id) || id < 1) throw new HttpError(400, "지울 댓글을 찾지 못했어요.");
    const row = await d.prepare("SELECT id, post_slug, author, is_deleted FROM blog_comments WHERE id=?").bind(id).first();
    if (!row || row.is_deleted) throw new HttpError(404, "댓글을 찾지 못했어요.");
    const now = Date.now();
    await d.batch([
      d.prepare("UPDATE blog_comments SET is_deleted=1, deleted_at=?, deleted_by=? WHERE id=?").bind(now, role, id),
      d.prepare("INSERT INTO audit VALUES (?,?,?)")
        .bind(now, "blog", `${role === "blog" ? "피클" : "관리자"} · 댓글 삭제: ${row.author}`),
    ]);
    return json({ ok: true, id });
  }
  throw new HttpError(405, "GET·DELETE만 받아요.");
}
