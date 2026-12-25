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
ok(html.includes(".feed{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-flow:row;gap:20px;align-items:start;margin-top:22px}"), "행 우선 CSS 그리드(4열, grid-auto-flow:row, align-items:start)");
ok(!html.includes("columns:4") && !html.includes("break-inside:avoid") && !html.includes("column-gap"), "세로 우선 다단(columns) 제거 — 시각적 순서 = DOM 순서");
ok(html.includes("@media(max-width:1099px){.feed{grid-template-columns:repeat(3,minmax(0,1fr))}}") && html.includes(".feed{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:16px}") && html.includes("@media(max-width:359px){.feed{grid-template-columns:minmax(0,1fr)}}"), "반응형 4/3/2/1열 그리드");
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
ok(postRes.status === 200 && post.includes('</article><div class="aff aff-post" data-slot="pdf" data-fallback="blog" data-max="3" data-title="이 글과 함께 쓰면 좋은 PC 소품"></div><section class="comments"'), "상세 페이지: 분류(pdf) 자리 제휴 카드 3장이 본문 바로 뒤·댓글 위");
ok(!post.includes('<div class="aff" data-slot="blog"></div>'), "상세 페이지: 맨 아래 slot=blog 배너는 없앰");
ok(post.includes("<h1>첫 글 &lt;제목&gt;</h1>") && post.includes("본문 <b>굵게</b>"), "상세 페이지 본문 렌더 유지");
ok(!post.includes('id="blogFeed"') && !post.includes("data-aff-slot"), "상세 페이지에는 피드 컨테이너 없음");
ok(post.includes('<section class="comments" id="comments" data-slug="post-a">'), "상세 페이지 댓글 영역 유지");

// 글 상세 제휴 자리: 분류별 자리·blog 대체, [[aff]] 로 본문 안 위치 지정(한 번만)
const { affBlock, placeAff, markdown } = await import("../src/blog.js");
ok(affBlock("tip") === '<div class="aff aff-post" data-slot="blog" data-max="3" data-title="이 글과 함께 쓰면 좋은 PC 소품"></div>', "업무 팁 글: blog 자리(대체 없음)");
ok(affBlock("box").includes('data-slot="box" data-fallback="blog"') && affBlock("box").includes("포장할 때 함께 쓰면 좋은 도구"), "택배·포장 글: box 자리 + 포장 도구 제목");
const md = markdown("도입\n\n[[aff]]\n\n## 방법\n\n[[aff]]\n\n끝");
const placed = placeAff(md, "capture");
ok(placed.after === "" && (placed.article.match(/class="aff aff-post"/g) || []).length === 1 && placed.article.indexOf("aff-post") < placed.article.indexOf("<h2>"), "[[aff]]: 첫 자리 한 번만, 글 끝 자동 카드 없음");
ok(!placed.article.includes("<!--aff-->") && !placed.article.includes("[[aff]]"), "[[aff]]: 표시 문자 남지 않음");
const auto = placeAff(markdown("본문만"), "zip");
ok(auto.after.includes('data-slot="zip"') && !auto.article.includes("aff-post"), "[[aff]] 없으면 본문 끝에 자동");
const affSrc0 = await (await import("node:fs/promises")).readFile(new URL("../aff.js", import.meta.url), "utf8");
ok(affSrc0.includes("box.dataset.fallback") && affSrc0.includes("box.dataset.max"), "aff.js: data-fallback·data-max 처리");
const hitSrc = await (await import("node:fs/promises")).readFile(new URL("../hit.js", import.meta.url), "utf8");
ok(hitSrc.includes('localStorage.getItem("cs_nohit")') && hitSrc.includes("preview="), "hit.js: 관리자 브라우저·미리보기 방문 제외");

// ---------------------------------------------------------------- 시각적 비인접 검증
// 피드는 행 우선 CSS 그리드(grid-auto-flow:row): DOM 위치 i → 행 floor(i/cols), 열 i%cols (0부터).
// aff.js 의 planFeed(nPosts, nAff, cols, gaps) 결과로 최종 DOM 순서를 만들고, 제휴 카드 쌍이
// 가로(같은 행·바로 옆 열) 또는 세로(같은 열·바로 위아래 행)로 인접한 쌍이 0건인지 확인한다.
await import("../aff.js");
const planFeed = globalThis.__affFeedPlan;
ok(typeof planFeed === "function", "aff.js: 피드 배치 함수(planFeed) 노출");

function feedLayout(nPosts, nAff, cols, gaps = [2, 3]) {
  const plan = planFeed(nPosts, nAff, cols, gaps);
  const seq = []; // "P" 글 / "A" 제휴
  let pi = 0;
  for (let p = 1; p <= nPosts; p++) {
    seq.push("P");
    while (pi < plan.length && plan[pi] === p) { seq.push("A"); pi++; }
  }
  const ads = seq.map((t, i) => ({ t, i, row: Math.floor(i / cols), col: i % cols })).filter((c) => c.t === "A");
  const adjacent = [];
  for (let a = 0; a < ads.length; a++) for (let b = a + 1; b < ads.length; b++) {
    const x = ads[a], y = ads[b];
    const horiz = x.row === y.row && Math.abs(x.col - y.col) === 1;
    const vert = x.col === y.col && Math.abs(x.row - y.row) === 1;
    if (horiz || vert) adjacent.push({ a: x.i, b: y.i, dir: horiz ? "가로" : "세로" });
  }
  return { plan, seq, ads, adjacent, len: seq.length };
}

// 1) 라이브 데이터 기준(글 9편·제휴 6종): 4열/3열/2열/1열 모두 인접 0건, 제휴 3장 유지
for (const cols of [4, 3, 2, 1]) {
  const L = feedLayout(9, 6, cols);
  ok(L.adjacent.length === 0, `${cols}열(글 9·제휴 3): 가로·세로 인접 제휴 쌍 0건 (${L.seq.join("")} / ${L.adjacent.map((x) => x.dir + x.a + "-" + x.b).join(",") || "없음"})`);
  ok(L.ads.length === 3 && L.seq[0] === "P" && L.seq[L.len - 1] === "P", `${cols}열: 제휴 3장, 처음·마지막은 글`);
}
// 2) 여러 글 수·열 수에서도 인접 0건
const bad = [];
for (const n of [2, 3, 4, 5, 6, 8, 9, 12, 17, 25]) for (const cols of [4, 3, 2, 1]) {
  const L = feedLayout(n, 6, cols);
  if (L.adjacent.length) bad.push(`글${n}·${cols}열:${JSON.stringify(L.adjacent)}`);
  if (L.seq.length && (L.seq[0] !== "P" || L.seq[L.len - 1] !== "P")) bad.push(`글${n}·${cols}열:끝이 제휴`);
}
ok(bad.length === 0, "글 수 2~25편 × 4/3/2/1열: 인접 제휴 쌍 0건" + (bad.length ? " — " + bad.join(" / ") : ""));
// 3) 기본 간격(2·3개마다) 유지: 세로 이웃이 되는 간격만 한 칸 벌린다
ok(feedLayout(9, 6, 4).plan.join(",") === "2,6,8", `4열 글 9편: 2,6,8 뒤(글 사이 3은 세로 이웃이라 4로 벌림) → ${feedLayout(9, 6, 4).plan.join(",")}`);
ok(feedLayout(9, 6, 3).plan.join(",") === "2,5,8", `3열 글 9편: 2,5,8 뒤(글 사이 2는 세로 이웃이라 3으로 벌림) → ${feedLayout(9, 6, 3).plan.join(",")}`);
ok(feedLayout(9, 6, 2).plan.join(",") === "2,5,7", `2열 글 9편: 기본 2,3 간격 유지 → ${feedLayout(9, 6, 2).plan.join(",")}`);
// 4) 글 3편(테스트 목록 HTML) → 4열·3열·2열 모두 제휴 1장, 인접 0건, 마지막 글 뒤 아님
for (const cols of [4, 3, 2]) {
  const L = feedLayout(3, 6, cols);
  ok(L.ads.length === 1 && L.adjacent.length === 0 && L.seq[L.len - 1] === "P", `${cols}열 글 3편: 제휴 1장, 인접 0건`);
}
// 5) aff.js 가 같은 규칙을 쓰는지(소스 확인): 카드 rel·클릭 집계·note·배치 함수 호출
const affSrc = await (await import("node:fs/promises")).readFile(new URL("../aff.js", import.meta.url), "utf8");
ok(affSrc.includes("rel = \"sponsored noopener noreferrer\"") && affSrc.includes('navigator.sendBeacon("/api/aff/click"'), "aff.js: 제휴 링크 rel·클릭 집계 유지");
ok(affSrc.includes("planFeed(posts.length, queue.length, cols, gaps)") && affSrc.includes('addEventListener("resize"'), "aff.js: 열 수 기준 재배치(planFeed) + resize 대응");

console.log("\nFAIL 수:", failed);
process.exit(failed ? 1 : 0);
