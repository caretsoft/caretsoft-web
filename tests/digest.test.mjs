// GET /admin/api/digest 응답 검사 — 개인정보 0건(숫자·집계만), 날짜 검증, 집계 매핑
// 실행: node tests/digest.test.mjs
import { digestData, normDay } from "../src/digest.js";

const APPS = ["CaretCapture", "CaretImage", "CaretPDF", "CaretZip", "CaretCare", "CaretView", "CaretRecord", "CaretSheet"];
const SENSITIVE_SQL = /\b(email|phone|company|name|body|author|content|nickname|password_hash|ip_hash|memo|deleted_by|ip|iid)\b/i;
const TOP_KEYS = ["day", "visitors", "pageviews", "blogViews", "downloads", "bannerClicks", "affClicks", "blog", "commentsNew", "inquiries"];
const DL_KEYS = ["total", "fromBlog", "byApp"];
const BLOG_KEYS = ["total", "views", "published", "scheduled", "drafts"];
const INQ_KEYS = ["new", "day"];

let failed = 0;
const ok = (cond, msg) => { if (!cond) { failed++; console.error("FAIL:", msg); } else console.log("ok  :", msg); };
const sameKeys = (obj, keys) => Object.keys(obj).sort().join(",") === [...keys].sort().join(",");
const extra = { email: "victim@example.com", name: "홍길동", phone: "010-0000-0000", body: "문의 원문", author: "닉네임", content: "댓글 본문", ip: "1.2.3.4" };

// 가짜 D1: SQL 을 기록하고, 정해진 값을 돌려준다. (일부러 개인정보처럼 보이는 칼럼을 섞어 둔다)
function mockDb() {
  const sqls = [];
  const prepare = (sql) => {
    sqls.push(sql);
    const run = (args) => ({
      async first(col) {
        if (sql.includes("FROM config")) return undefined;
        if (sql.includes("FROM pageviews WHERE day=? AND path LIKE '/blog/%'")) return { n: 7 };
        if (sql.includes("FROM pageviews WHERE day=?")) return { pv: 41, uv: 18, ...extra };
        if (sql.includes("from_blog")) return { total: 5, from_blog: 2, ...extra };
        if (sql.includes("GROUP BY app") && sql.includes("FROM downloads")) return { results: [{ app: "CaretCapture", n: 3 }, { app: "CaretPDF", n: 2 }, { app: "Evil;drop", n: 99 }] };
        if (sql.includes("FROM clicks WHERE day=?")) return { n: 4 };
        if (sql.includes("FROM aff_clicks WHERE day=?")) return { n: 6 };
        if (sql.includes("FROM blog_posts")) return { total: 13, views: 456, published: 9, scheduled: 1, drafts: 3, ...extra };
        if (sql.includes("FROM blog_comments")) return { n: 1 };
        if (sql.includes("status='new'")) return { n: 2 };
        if (sql.includes("FROM inquiries WHERE ts>=?")) return { n: 1 };
        return { n: 0 };
      },
      async all() {
        if (sql.includes("GROUP BY app") && sql.includes("FROM downloads")) return { results: [{ app: "CaretCapture", n: 3, email: "x@y.z" }, { app: "CaretPDF", n: 2 }, { app: "Evil;drop", n: 99 }] };
        return { results: [] };
      },
    });
    return { bind: (...args) => run(args), ...run([]) };
  };
  return { prepare, sqls };
}

const db = mockDb();
const out = await digestData(db, "2026-12-24");
const json = JSON.stringify(out);

// 1. SQL 이 개인정보 칼럼을 건드리지 않는다
const badSql = db.sqls.filter((s) => SENSITIVE_SQL.test(s));
ok(db.sqls.length >= 8, `쿼리 ${db.sqls.length}개 실행`);
ok(badSql.length === 0, "SQL 에 개인정보 칼럼 없음" + (badSql.length ? " → " + badSql[0] : ""));

// 2. 응답에 정해진 키만 있고, 문자열은 날짜와 앱 이름뿐이다
ok(sameKeys(out, TOP_KEYS), "최상위 키가 정해진 것만: " + Object.keys(out).join(","));
ok(sameKeys(out.downloads, DL_KEYS), "downloads 키");
ok(sameKeys(out.blog, BLOG_KEYS), "blog 키");
ok(sameKeys(out.inquiries, INQ_KEYS), "inquiries 키");
ok(out.day === "2026-12-24", "day 그대로");
for (const k of ["email", "phone", "name", "body", "author", "content", "nickname", "ip"]) {
  ok(!json.includes(extra[k]) && !json.includes(`"${k}"`), `응답에 ${k} 없음`);
}
const badStrings = [];
(function walk(v, path) {
  if (typeof v === "string") {
    const inByApp = path.startsWith("downloads.byApp.");
    if (path !== "day" && !(inByApp && APPS.includes(v))) badStrings.push(path + "=" + v);
  } else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, path ? path + "." + k : k);
})(out, "");
ok(badStrings.length === 0, "문자열은 day 와 앱 이름뿐" + (badStrings.length ? " → " + badStrings.join(", ") : ""));
ok(Object.keys(out.downloads.byApp).every((a) => APPS.includes(a)), "byApp 에는 아는 앱만");

// 3. 집계 매핑
ok(out.visitors === 18 && out.pageviews === 41, "방문자·페이지뷰");
ok(out.blogViews === 7, "블로그 글 조회");
ok(out.downloads.total === 5 && out.downloads.fromBlog === 2, "다운로드 합계·블로그 경유");
ok(out.downloads.byApp.CaretCapture === 3 && out.downloads.byApp.CaretPDF === 2 && out.downloads.byApp.CaretView === 0, "앱별 다운로드");
ok(out.bannerClicks === 4 && out.affClicks === 6, "배너·쿠팡 클릭");
ok(out.blog.published === 9 && out.blog.scheduled === 1 && out.blog.drafts === 3 && out.blog.views === 456 && out.blog.total === 13, "블로그 글 수·누적 조회");
ok(out.commentsNew === 1, "새 댓글 수");
ok(out.inquiries.new === 2 && out.inquiries.day === 1, "문의 건수");

// 4. 날짜 검증
ok(normDay("2026-12-24") === "2026-12-24", "정상 날짜");
ok(normDay("2026-02-31") === normDay(""), "없는 날짜는 오늘로");
ok(normDay("<script>") === normDay(""), "이상한 값은 오늘로");
ok(/^\d{4}-\d{2}-\d{2}$/.test(normDay("")), "빈 값은 오늘(YYYY-MM-DD)");

if (failed) { console.error(`\n${failed}개 실패`); process.exit(1); }
console.log("\n모두 통과");
