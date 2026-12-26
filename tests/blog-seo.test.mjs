// 블로그 검색 노출(구조화 데이터·내부 링크·분류 목록) + 주소 정리(301) 검사
// 실행: node tests/blog-seo.test.mjs
import { blogRoute, markdown, faqsFromHtml } from "../src/blog.js";
import worker from "../src/worker.js";

let failed = 0;
const ok = (cond, msg) => { if (!cond) { failed++; console.error("FAIL:", msg); } else console.log("ok  :", msg); };

// ---------------------------------------------------------------- FAQ 구조화 데이터
const mdFaq = markdown([
  "도입 문단.",
  "",
  "## 자주 묻는 질문",
  "",
  "**Q. 설치 없이 되나요?**",
  "아니요, PC에 설치해 쓰는 프로그램이에요. **윈도우 10·11** 전용이에요.",
  "",
  "**Q. 회사에서도 무료인가요?**",
  "네. 개인·기업·공공기관 모두 무료예요.",
  "",
  "## 마무리",
  "",
  "다음 절의 글은 넣지 않아요.",
].join("\n"));
const faqs = faqsFromHtml(mdFaq);
ok(faqs.length === 2, "FAQ 절에서 질문 2개만 뽑음(다음 절 제외)");
ok(faqs[0]["@type"] === "Question" && faqs[0].acceptedAnswer["@type"] === "Answer", "FAQPage Question/Answer 형식");
ok(faqs[0].name === "설치 없이 되나요?" && faqs[0].acceptedAnswer.text === "아니요, PC에 설치해 쓰는 프로그램이에요. 윈도우 10·11 전용이에요.", "질문·답 태그 제거·공백 정리");
ok(faqs[1].acceptedAnswer.text === "네. 개인·기업·공공기관 모두 무료예요.", "두 번째 질문·답");
ok(faqsFromHtml(markdown("질문 절이 없는 글 " + "가".repeat(30))).length === 0, "FAQ 절이 없으면 빈 배열");
ok(faqsFromHtml(mdFaq.replace("<b>Q. 회사에서도 무료인가요?</b><br>", "")).length === 1, "Q 표기가 없는 문단은 건너뜀");

// ---------------------------------------------------------------- 블로그 글 상세
const posts = [
  { id: 5, slug: "post-a", title: "첫 글", description: "요약 첫 글입니다 충분히 길어요", category: "pdf", published: "2026-12-23", updated_day: "2026-12-23", image: "/api/banner/blog-a.png", views: 3, status: "published" },
  { id: 4, slug: "post-b", title: "둘째 글", description: "요약 둘", category: "pdf", published: "2026-12-22", updated_day: "2026-12-22", image: "", views: 0, status: "published" },
  { id: 3, slug: "post-c", title: "셋째 글", description: "요약 셋", category: "capture", published: "2026-12-21", updated_day: "2026-12-21", image: "", views: 0, status: "published" },
  { id: 2, slug: "post-d", title: "넷째 글", description: "요약 넷", category: "capture", published: "2026-12-20", updated_day: "2026-12-20", image: "", views: 0, status: "published" },
  { id: 1, slug: "post-e", title: "다섯째 글", description: "요약 다섯", category: "tip", published: "2026-12-19", updated_day: "2026-12-19", image: "", views: 0, status: "published" },
];
const body = [
  "본문에서 이미 [둘째 글](https://caretsoft.co.kr/blog/post-b/) 을 링크해요.",
  "",
  "## 자주 묻는 질문",
  "",
  "**Q. 무료인가요?**",
  "네, 무료예요.",
  "",
  "**Q. 맥에서도 되나요?**",
  "안 돼요. 윈도우 전용이에요.",
].join("\n");
const detail = { ...posts[0], body, keywords: "pdf,합치기", author: "pickle", created: 1, updated: 1 };
function makeEnv(rows) {
  return {
    ASSETS: { fetch: async () => new Response("<!doctype html><title>404</title>", { status: 404 }) },
    DB: {
      prepare(sql) {
        const st = {
          bind: () => st,
          async all() {
            const others = sql.includes("id!=?") ? rows.filter((r) => r.id !== detail.id) : rows;
            if (sql.includes("category=")) return { results: others.filter((r) => r.category === detail.category) };
            if (sql.includes("category!=")) return { results: others.filter((r) => r.category !== detail.category) };
            return { results: others };
          },
          async first() { return sql.includes("WHERE slug=?") ? detail : rows[0]; },
          async run() { return { meta: {} }; },
        };
        return st;
      },
    },
  };
}
const ctx = { waitUntil() {} };
const postRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/post-a/"), makeEnv(posts), ctx, "/blog/post-a/");
const post = await postRes.text();
const lds = [...post.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map((m) => JSON.parse(m[1]));
const byType = (t) => lds.find((x) => x["@type"] === t);
ok(postRes.status === 200, "글 상세 200");
const bp = byType("BlogPosting");
ok(!!bp, "BlogPosting 구조화 데이터");
ok(bp && bp.mainEntityOfPage && bp.mainEntityOfPage["@id"] === "https://caretsoft.co.kr/blog/post-a/", "BlogPosting mainEntityOfPage");
ok(bp && bp.articleSection === "PDF" && bp.wordCount > 10, "BlogPosting articleSection·wordCount");
ok(bp && bp.publisher.logo && bp.publisher.logo.url === "https://caretsoft.co.kr/brand/caretsoft_180.png", "BlogPosting publisher.logo");
ok(bp && bp.isPartOf && bp.isPartOf["@type"] === "Blog" && bp.isPartOf.url === "https://caretsoft.co.kr/blog/", "BlogPosting isPartOf Blog");
const bc = byType("BreadcrumbList");
ok(bc && bc.itemListElement.length === 4 && bc.itemListElement[1].item === "https://caretsoft.co.kr/blog/" && bc.itemListElement[2].item === "https://caretsoft.co.kr/blog/?c=pdf" && bc.itemListElement[3].item === "https://caretsoft.co.kr/blog/post-a/", "BreadcrumbList 홈>블로그>분류>글");
const faqLd = byType("FAQPage");
ok(faqLd && faqLd.mainEntity.length === 2 && faqLd.mainEntity[0].name === "무료인가요?", "FAQPage: 본문 질문·답 2개");
ok(post.includes('<meta name="robots" content="max-image-preview:large">'), "글 상세 robots max-image-preview:large");
// '함께 보면 좋은 글': 본문에서 이미 링크한 post-b 는 빼고 다른 글 3편
const relHtml = post.slice(post.indexOf('class="related"'), post.indexOf("</div>", post.indexOf('class="related"')));
ok(!relHtml.includes("/blog/post-b/") && relHtml.includes("/blog/post-c/") && relHtml.includes("/blog/post-d/") && relHtml.includes("/blog/post-e/"), "관련 글: 본문 링크 글 제외하고 3편 채움");
ok((relHtml.match(/<li><a href="\/blog\//g) || []).length === 3, "관련 글 3편");

// 미리보기(비공개)에는 구조화 데이터·robots 메타 없음
const draft = { ...detail, status: "draft" };
const envDraft = makeEnv(posts); envDraft.DB.prepare = ((orig) => (sql) => {
  const st = orig(sql);
  st.first = async () => draft;
  return st;
})(envDraft.DB.prepare);
const prev = await blogRoute(new Request("https://caretsoft.co.kr/blog/post-a/"), envDraft, ctx, "/blog/post-a/");
ok(prev.status === 404 && !(await prev.text()).includes("BlogPosting"), "초안·미리보기 아님: 404, 구조화 데이터 없음");

// ---------------------------------------------------------------- 블로그 목록·분류
const idxRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/"), makeEnv(posts), ctx, "/blog/");
const idx = await idxRes.text();
const idxLds = [...idx.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map((m) => JSON.parse(m[1]));
ok(idxLds.some((x) => x["@type"] === "Blog" && x["@id"] === "https://caretsoft.co.kr/blog/#blog"), "블로그 목록: Blog 구조화 데이터");
ok(idxLds.some((x) => x["@type"] === "BreadcrumbList" && x.itemListElement.length === 2), "블로그 목록: BreadcrumbList 홈>블로그");
ok(idx.includes("<title>칼렛소프트 블로그 — PC 업무 꿀팁과 무료 프로그램 사용법</title>"), "블로그 목록 제목 유지");

const catRes = await blogRoute(new Request("https://caretsoft.co.kr/blog/?c=capture"), makeEnv(posts), ctx, "/blog/");
const cat = await catRes.text();
const catLds = [...cat.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map((m) => JSON.parse(m[1]));
ok(cat.includes("<title>캡처 글 모음 | 칼렛소프트 블로그</title>") && cat.includes("<h1>캡처 글 모음</h1>"), "분류 페이지: 고유 제목·h1");
ok(cat.includes('name="description" content="무료 화면 캡처 프로그램'), "분류 페이지: 고유 설명");
ok(catLds.some((x) => x["@type"] === "CollectionPage" && x.isPartOf["@id"] === "https://caretsoft.co.kr/blog/#blog"), "분류 페이지: CollectionPage");
ok(catLds.some((x) => x["@type"] === "BreadcrumbList" && x.itemListElement.length === 3 && x.itemListElement[2].item === "https://caretsoft.co.kr/blog/?c=capture"), "분류 페이지: BreadcrumbList 3단계");
ok((cat.match(/<a class="pin" href="\/blog\//g) || []).length === 2, "분류 페이지: 해당 분류 글만 2장");

// ---------------------------------------------------------------- 주소 정리(301)
const assetsOk = { fetch: async () => new Response("asset", { status: 200 }) };
const r1 = await worker.fetch(new Request("http://caretsoft.co.kr/capture?from=blog"), { ASSETS: assetsOk }, ctx);
ok(r1.status === 301 && r1.headers.get("location") === "https://caretsoft.co.kr/capture?from=blog", "http → https 301 (경로·쿼리 유지)");
const r2 = await worker.fetch(new Request("https://www.caretsoft.co.kr/blog/?c=pdf"), { ASSETS: assetsOk }, ctx);
ok(r2.status === 301 && r2.headers.get("location") === "https://caretsoft.co.kr/blog/?c=pdf", "www → 도메인 301");
const r3 = await worker.fetch(new Request("https://caretsoft.co.kr/capture"), { ASSETS: assetsOk }, ctx);
ok(r3.status === 200 && (await r3.text()) === "asset", "정식 주소는 그대로 통과(정적 자산)");
const r4 = await worker.fetch(new Request("http://localhost:8787/capture"), { ASSETS: assetsOk }, ctx);
ok(r4.status === 200 && !r4.headers.get("location"), "localhost 는 리디렉션하지 않음");

console.log(failed ? `\n${failed}개 실패` : "\nFAIL 수: 0");
process.exit(failed ? 1 : 0);
