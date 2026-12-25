/* '함께 쓰면 좋은 제품' 카드 (쿠팡파트너스 · 토스쇼핑 쉐어링크)
 * 페이지에 <div class="aff" data-slot="capture"></div> 를 두면 관리자에서 등록한 상품을 보여준다.
 * 등록된 상품이 없으면 아무것도 보이지 않는다. 카드 링크는 제휴 링크 그대로.
 * data-fallback="blog" 는 그 자리가 비었을 때 대신 쓸 자리, data-max="3" 은 보여 줄 최대 장수(블로그 글 상세에서 씀).
 * 대가성 문구는 그 자리에 있는 제휴사별로 카드 위에 붙는다. 사진은 자르거나 고치지 않고(contain) 그대로 보인다.
 * 블로그 목록의 피드(<div class="feed" data-aff-slot="blog" data-aff-every="2,3" data-aff-note="feedNote">)에는
 * 글 사이사이에 제휴 상품 카드를 섞어 넣고, 실제로 넣은 제휴사만의 대가성 문구를 data-aff-note 자리에 띄운다.
 * 피드는 행 우선 CSS 그리드(grid-auto-flow:row)라 시각적 읽기 순서 = DOM 순서다. 같은 행 옆칸(위치 차 1)이나
 * 다음 행 같은 열(위치 차 = 열 수)에 제휴 카드가 오면 가로·세로로 붙어 보이므로, planFeed 가 열 수에 맞춰
 * 글 사이 간격을 한 칸 더 띄워 그런 자리를 피한다. 열 수가 바뀌면(반응형) 다시 배치한다. */
(() => {
  // 글 nPosts 편에 제휴 카드 nAff 장을 넣을 때, 몇 번째 글 '뒤'에 넣을지(1부터) 정한다.
  // 기본은 글 2·3개마다 1장(gaps). 행 우선 그리드에서 위치 차가 1(가로 이웃) 또는 cols(세로 이웃)가 되지 않게 조정한다.
  const planFeed = (nPosts, nAff, cols, gaps = [2, 3]) => {
    const step = gaps.filter((n) => n > 0);
    if (nPosts < 2 || nAff < 1 || !step.length || cols < 1) return [];
    const out = [];
    let pos = 0;
    for (let i = 0, gi = 0; i < nAff; i++, gi++) {
      let g = step[gi % step.length];
      if (i > 0 && g + 1 === cols) g += 1; // 글 사이 간격 + 1 = 열 수 → 바로 아래 행 같은 열에 붙으므로 한 칸 더 띄운다
      pos += g;
      if (pos >= nPosts) break; // 마지막 글 뒤에는 넣지 않는다
      out.push(pos);
    }
    return out;
  };
  if (typeof globalThis !== "undefined") globalThis.__affFeedPlan = planFeed; // tests/blog-feed.test.mjs 검증용
  if (typeof document === "undefined") return;
  const css = `.aff{margin:48px 0 8px}
.aff.aff-post{margin:40px 0 8px}
.aff .aff-h{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap}
.aff .aff-h b{font-size:18px;letter-spacing:-.3px}
.aff .aff-d{font-size:12px;color:#6b7079;margin:4px 0 0;line-height:1.5}
.aff .aff-g{margin-top:12px}
.aff .aff-g{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.aff a.aff-c{display:flex;flex-direction:column;background:#fff;border:1px solid #e3e5e0;border-radius:14px;padding:12px;color:#121417;text-decoration:none;line-height:1.45}
.aff a.aff-c:hover{border-color:#12b886}
.aff .aff-i{aspect-ratio:1/1;border-radius:10px;background:#f4f5f3;display:grid;place-items:center;overflow:hidden;margin-bottom:10px}
.aff .aff-i img{width:100%;height:100%;object-fit:contain}
.aff .aff-t{font-weight:700;font-size:15px}
.aff .aff-r{font-size:13px;color:#3f454e;margin-top:3px}
.aff .aff-go{margin-top:auto;padding-top:10px;font-size:13px;font-weight:700;color:#0c8f68}
@media(max-width:640px){.aff .aff-g{grid-template-columns:1fr}.aff a.aff-c{flex-direction:row;gap:12px;align-items:center}
.aff .aff-i{width:84px;flex:none;margin:0}.aff .aff-go{padding-top:4px}}`;
  const DISC = {
    coupang: "이 영역은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
    toss: "이 영역은 토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
  };
  const PROV = { coupang: "쿠팡", toss: "토스쇼핑" };
  const GO = { coupang: "쿠팡에서 보기 →", toss: "토스쇼핑에서 보기 →" };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const provider = (x) => (x.p === "toss" ? "toss" : "coupang");
  const load = async (slot) => {
    try { return (await (await fetch("/api/aff?slot=" + encodeURIComponent(slot))).json()).items || []; } catch { return []; }
  };
  // 관리자에 로그인한 적 있는 브라우저(내부 확인용)는 클릭을 세지 않는다 (hit.js 와 같은 표시)
  let internal = false;
  try { internal = localStorage.getItem("cs_nohit") === "1"; } catch { /* 저장소 막힘 */ }
  const count = (a) => a.addEventListener("click", () => {
    if (internal) return;
    try { navigator.sendBeacon("/api/aff/click", JSON.stringify({ id: +a.dataset.id })); } catch { /* 집계 실패는 무시 */ }
  });
  const boxes = document.querySelectorAll(".aff[data-slot]");
  const feeds = document.querySelectorAll(".feed[data-aff-slot]");
  if (!boxes.length && !feeds.length) return;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  // data-fallback: 그 자리에 상품이 없으면 대신 쓸 자리(블로그 글: 분류 자리 → blog). data-max: 보여 줄 최대 장수.
  boxes.forEach(async (box) => {
    let items = await load(box.dataset.slot);
    if (!items.length && box.dataset.fallback) items = await load(box.dataset.fallback);
    const max = Number(box.dataset.max) || 0;
    if (max > 0) items = items.slice(0, max);
    if (!items.length) { box.remove(); return; }
    box.innerHTML = `<div class="aff-h"><b>${esc(box.dataset.title || "함께 쓰면 좋은 제품")}</b></div>
${[...new Set(items.map(provider))].map((p) => `<p class="aff-d">${DISC[p]}</p>`).join("")}
<div class="aff-g">${items.map((x) => `<a class="aff-c" href="${esc(x.url)}" target="_blank" rel="sponsored noopener noreferrer" data-id="${x.id}">
<span class="aff-i"><img src="${esc(x.img)}" alt="${esc(x.title)}" loading="lazy"></span>
<span><span class="aff-t">${esc(x.title)}</span>${x.reason ? `<span class="aff-r" style="display:block">${esc(x.reason)}</span>` : ""}
<span class="aff-go" style="display:block">${GO[provider(x)]}</span></span></a>`).join("")}</div>`;
    box.querySelectorAll("a.aff-c").forEach(count);
  });
  // 블로그 목록 피드: 글 2~3개마다 제휴 상품 카드 1장을 글 사이에 끼워 넣는다 (쿠팡·토스 번갈아)
  const colCount = (feed) => {
    // 브라우저 계산값은 픽셀 트랙 목록("248px 248px …"). 해석 전 문자열(repeat(...) 등)은 무시하고 CSS 브레이크포인트(4/3/2/1열)로 계산
    const tracks = (getComputedStyle(feed).gridTemplateColumns || "").split(/\s+/).filter((s) => /^\d+(\.\d+)?px$/.test(s));
    if (tracks.length) return tracks.length;
    const w = window.innerWidth || 0;
    return w <= 359 ? 1 : w <= 767 ? 2 : w <= 1099 ? 3 : 4;
  };
  feeds.forEach(async (feed) => {
    const gaps = String(feed.dataset.affEvery || "2,3").split(",").map(Number).filter((n) => n > 0);
    if (!gaps.length) return;
    const items = await load(feed.dataset.affSlot);
    const posts = [...feed.children].filter((n) => n.classList.contains("pin") && !n.classList.contains("aff-pin"));
    if (!items.length || posts.length < 2) return;
    // 제휴사별로 번갈아 나오도록 두 줄을 번갈아 뽑는다 (관리자에서 정한 순서는 제휴사 안에서 그대로)
    const line = { coupang: [], toss: [] };
    items.forEach((x) => line[provider(x)].push(x));
    const queue = [];
    while (line.coupang.length || line.toss.length) {
      if (line.coupang.length) queue.push(line.coupang.shift());
      if (line.toss.length) queue.push(line.toss.shift());
    }
    const note = feed.dataset.affNote ? document.getElementById(feed.dataset.affNote) : null;
    let shownCols = 0;
    const layout = () => {
      const cols = colCount(feed);
      if (cols === shownCols) return;
      shownCols = cols;
      feed.querySelectorAll(".aff-pin").forEach((n) => n.remove());
      const plan = planFeed(posts.length, queue.length, cols, gaps);
      const used = new Set();
      plan.forEach((n, i) => {
        const x = queue[i]; if (!x) return;
        const p = provider(x);
        used.add(p);
        const a = document.createElement("a");
        a.className = "pin aff-pin"; a.href = x.url; a.target = "_blank"; a.rel = "sponsored noopener noreferrer";
        a.dataset.id = x.id; a.dataset.p = p;
        a.innerHTML = `<div class="pin-img"><img src="${esc(x.img)}" alt="${esc(x.title)}" loading="lazy"></div>
<div class="pin-body"><div class="pin-chips"><span class="chip ad">AD</span><span class="chip adpick">제휴 추천</span><span class="chip prov">${PROV[p]}</span></div>
<strong class="pin-t">${esc(x.title)}</strong>${x.reason ? `<span class="pin-d">${esc(x.reason)}</span>` : ""}<span class="pin-go">${GO[p]}</span></div>`;
        count(a);
        posts[n - 1].after(a);
      });
      if (note && used.size) {
        note.innerHTML = `<b>제휴 안내</b>${[...used].map((p) => `<p>${DISC[p]}</p>`).join("")}`;
        note.hidden = false;
      } else if (note) {
        note.innerHTML = ""; note.hidden = true;
      }
    };
    layout();
    // 열 수가 바뀌면(창 너비 변화) 새 열 수 기준으로 다시 배치
    let raf = 0;
    const onResize = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(layout); };
    window.addEventListener("resize", onResize);
    if (window.ResizeObserver) new ResizeObserver(() => { if (colCount(feed) !== shownCols) onResize(); }).observe(feed);
  });
})();
