// 칼렛소프트 마감 보고 요약 (GET /admin/api/digest?day=YYYY-MM-DD)
//  - role=blog(피클)도 부를 수 있으므로 개인정보를 한 칸도 내보내지 않는다.
//  - 이메일·이름·연락처·IP·문의 원문·댓글 본문·닉네임은 조회조차 하지 않고, 건수·집계 숫자만 돌려준다.
//  - 방문·페이지뷰·블로그 글 조회는 pageviews 기준이다(봇은 /api/hit 에서 이미 걸러 저장하지 않는다).

const APPS = ["CaretCapture", "CaretImage", "CaretPDF", "CaretZip", "CaretCare", "CaretView", "CaretRecord", "CaretSheet", "CaretDup"];
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

// 한국 날짜(YYYY-MM-DD)
export const kstDay = (d = new Date()) => new Date(d.getTime() + 9 * 3600e3).toISOString().slice(0, 10);

// day 파라미터 검증: 형식이 틀리거나 없는 날짜(2026-02-31 등)면 오늘(한국 날짜)
export function normDay(s) {
  const v = String(s || "").trim();
  if (!DAY_RE.test(v)) return kstDay();
  const t = Date.parse(v + "T00:00:00+09:00");
  if (!Number.isFinite(t)) return kstDay();
  return new Date(t + 9 * 3600e3).toISOString().slice(0, 10) === v ? v : kstDay();
}

export async function digestData(d, dayInput) {
  const day = normDay(dayInput);
  const from = Date.parse(day + "T00:00:00+09:00");
  const to = from + 86400e3;
  const today = kstDay();
  const first = (sql, ...a) => d.prepare(sql).bind(...a).first();
  const all = (sql, ...a) => d.prepare(sql).bind(...a).all().then((r) => (r && r.results) || []);

  const [pv, dlDay, dlApp, bannerClicks, affClicks, blogViewsDay, postRow, commentsNew, inqDay, inqNew] = await Promise.all([
    first("SELECT COUNT(*) pv, COUNT(DISTINCT vid) uv FROM pageviews WHERE day=?", day),
    first("SELECT COUNT(*) total, COALESCE(SUM(CASE WHEN src='blog' THEN 1 ELSE 0 END),0) from_blog FROM downloads WHERE day=?", day),
    all("SELECT app, COUNT(*) n FROM downloads WHERE day=? GROUP BY app", day),
    first("SELECT COUNT(*) n FROM clicks WHERE day=?", day),
    first("SELECT COUNT(*) n FROM aff_clicks WHERE day=?", day),
    first("SELECT COUNT(*) n FROM pageviews WHERE day=? AND path LIKE '/blog/%' AND path!='/blog/'", day),
    first(`SELECT COUNT(*) total, COALESCE(SUM(views),0) views,
      COALESCE(SUM(CASE WHEN status='published' AND published<=? THEN 1 ELSE 0 END),0) published,
      COALESCE(SUM(CASE WHEN status='published' AND published>? THEN 1 ELSE 0 END),0) scheduled,
      COALESCE(SUM(CASE WHEN status!='published' THEN 1 ELSE 0 END),0) drafts
      FROM blog_posts`, today, today),
    first("SELECT COUNT(*) n FROM blog_comments WHERE is_deleted=0 AND created_at>=? AND created_at<?", from, to),
    first("SELECT COUNT(*) n FROM inquiries WHERE ts>=? AND ts<?", from, to),
    first("SELECT COUNT(*) n FROM inquiries WHERE status='new'"),
  ]);

  const byApp = {};
  for (const a of APPS) byApp[a] = 0;
  for (const r of dlApp) if (APPS.includes(r && r.app)) byApp[r.app] = Number(r.n) || 0;
  const n = (x, k = "n") => Number(x && x[k]) || 0;

  return {
    day,
    visitors: n(pv, "uv"),
    pageviews: n(pv, "pv"),
    blogViews: n(blogViewsDay),
    downloads: { total: n(dlDay, "total"), fromBlog: n(dlDay, "from_blog"), byApp },
    bannerClicks: n(bannerClicks),
    affClicks: n(affClicks),
    blog: {
      total: n(postRow, "total"), views: n(postRow, "views"),
      published: n(postRow, "published"), scheduled: n(postRow, "scheduled"), drafts: n(postRow, "drafts"),
    },
    commentsNew: n(commentsNew),
    inquiries: { new: n(inqNew), day: n(inqDay) },
  };
}
