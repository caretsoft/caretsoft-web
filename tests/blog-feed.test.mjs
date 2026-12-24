// 블로그 목록 핀터레스트 피드 검사 — /blog/ 목록과 /blog/<slug>/ 상세가 서로 깨지지 않는지
// 실행: node tests/blog-feed.test.mjs
import { blogRoute } from "../src/blog.js";

let failed = 0;
const ok = (cond, msg) => { if (!cond) { failed++; console.error("FAIL:", msg); } else console.log("ok  :", msg); };

const posts = [
  { id: 5, slug: "post-a", title: "첫 글 <제목>", description: "요약 & 설명", category: "pdf", published: "2026-12-23", updated_day: "2026-12-23", image: "/api/banner/blog-a.png", views: 1234, status: "published", author: "pickle", created: 0, updated: 0 },
  { id: 4, slug: "post-b", title: "둘째 글", description: "요약 둘", category: "tip", published: "2026-12-22", updated_day: "2026-12-22", image: "", views: 0, status: "published", author: "pickle", created: 0, updated: 0 },
  { id: 3, slug: "post-c", title: "셋째 글", description: "요약 셋", category: "capture", published: "2026-12-21", updated_day: "2026-12-21", image: "/api/banner/blog-c.png", views: 7, status: "published", author: "pickle", created: 0, updated: 0 },
];
const detail = { ...posts[0], body: "본문 **굵게**", keywords: "pdf" };
const env = {
  ASSETS: { fetch: async () => new Response("404", { status: 404 }) },
  DB: {
    prepare(sql) {
      const st = {
        bind: () => st,
        async all() { return { results: sql.includes("category!=") ? [] : posts }; },
        async first() { return sql.includes("WHERE slug=?") ? detail : posts[0]; },
        async run() { return { meta: {} }; },
      };
      return st;
    },
  },
};
const ctx = { waitUntil() {} };

const indexRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/"), env, ctx, "/blog/");
const html = await indexRes.text();

ok(indexRes.status === 200, "목록 200");
ok(html.includes('<div class="feed" id="blogFeed" data-aff-slot="blog" data-aff-every="2,3" data-aff-note="feedNote">'), "피드 컨테이너와 data-aff-* 속성");
ok((html.match(/<a class="pin" href="\/blog\//g) || []).length === 3, "글 카드 3장");
ok(html.includes('id="feedNote" hidden'), "대가성 문구 자리(feedNote)는 처음에 숨김");
ok(!html.includes('<div class="aff" data-slot="blog">'), "목록 하단의 중복 slot=blog 섹션 없음");
ok(html.includes("utm_campaign=blog_list"), "하단 칼렛스토어 배너는 유지");
ok(html.includes("columns:4") && html.includes("break-inside:avoid"), "핀터레스트 다단 CSS(columns + break-inside:avoid)");
ok(html.includes("@media(max-width:1099px){.feed{columns:3}}") && html.includes(".feed{columns:2;") && html.includes("@media(max-width:359px){.feed{columns:1}}"), "반응형 4/3/2/1열");
ok(html.includes('<main class="wide">'), "목록 본문은 넓은 폭(main.wide)");
ok(html.includes('width="1200" height="630" alt="" loading="lazy"'), "썸네일(비율 유지, lazy)");
ok(html.includes('<span class="chip">PDF</span><span class="chip prog">CaretPDF</span>'), "분류·프로그램 칩");
ok(html.includes("첫 글 &lt;제목&gt;") && html.includes("요약 &amp; 설명"), "제목·요약 HTML 이스케이프");
ok(html.includes('class="pin-d"') && html.includes("-webkit-line-clamp:2"), "2줄 요약");
ok(html.includes('<time datetime="2026-12-23">2026.12.23</time>') && html.includes("조회 1,234"), "날짜·조회수");
ok(html.includes(".aff-pin .pin-img img{width:100%;height:100%;object-fit:contain}"), "제휴 카드 사진 contain(자르지 않음)");
ok(!html.includes('<div class="aff" data-slot="blog"></div>') && html.includes('<script src="/aff.js" defer></script>'), "aff.js 로드(피드 믹스·상세 배너 공용)");
ok(!/[<>]script[^>]*>[^<]*fetch\(/.test(html), "목록에 인라인 스크립트 없음");

// 분류 필터(?c=tip → 1편): 피드 컨테이너는 그대로, 빈 상태 문구 없음
const catRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/?c=tip"), env, ctx, "/blog/");
const cat = await catRes.text();
ok((cat.match(/<a class="pin" href="\/blog\//g) || []).length === 1 && cat.includes('data-aff-every="2,3"'), "분류 필터: 글 1장 + 피드 컨테이너 유지");

// 상세 페이지: 하단 slot=blog 배너 그대로, 피드 컨테이너 없음
const postRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/post-a/"), env, ctx, "/blog/post-a/");
const post = await postRes.text();
ok(postRes.status === 200 && post.includes('<div class="aff" data-slot="blog"></div>'), "상세 페이지: 하단 slot=blog 배너 그대로");
ok(post.includes("<h1>첫 글 &lt;제목&gt;</h1>") && post.includes("본문 <b>굵게</b>"), "상세 페이지 본문 렌더 유지");
ok(!post.includes('id="blogFeed"') && !post.includes("data-aff-slot"), "상세 페이지에는 피드 컨테이너 없음");
ok(post.includes('<section class="comments" id="comments" data-slug="post-a">'), "상세 페이지 댓글 영역 유지");

console.log("\nFAIL 수:", failed);
process.exit(failed ? 1 : 0);
