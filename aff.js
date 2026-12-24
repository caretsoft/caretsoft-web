/* '함께 쓰면 좋은 제품' 카드 (쿠팡파트너스 · 토스쇼핑 쉐어링크)
 * 페이지에 <div class="aff" data-slot="capture"></div> 를 두면 관리자에서 등록한 상품을 보여준다.
 * 등록된 상품이 없으면 아무것도 보이지 않는다. 카드 링크는 제휴 링크 그대로.
 * 대가성 문구는 그 자리에 있는 제휴사별로 카드 위에 붙는다. 사진은 자르거나 고치지 않고(contain) 그대로 보인다.
 * 블로그 목록의 핀터레스트 피드(<div class="feed" data-aff-slot="blog" data-aff-every="2,3" data-aff-note="feedNote">)에는
 * 글 사이사이에 제휴 상품 카드를 섞어 넣고, 실제로 넣은 제휴사만의 대가성 문구를 data-aff-note 자리에 띄운다. */
(() => {
  const css = `.aff{margin:48px 0 8px}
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
  const count = (a) => a.addEventListener("click", () => {
    try { navigator.sendBeacon("/api/aff/click", JSON.stringify({ id: +a.dataset.id })); } catch { /* 집계 실패는 무시 */ }
  });
  const boxes = document.querySelectorAll(".aff[data-slot]");
  const feeds = document.querySelectorAll(".feed[data-aff-slot]");
  if (!boxes.length && !feeds.length) return;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  boxes.forEach(async (box) => {
    const items = await load(box.dataset.slot);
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
    // 몇 번째 글 뒤에 넣을지: 2, 3, 2, 3 … (마지막 글 뒤에는 넣지 않는다)
    const after = [];
    for (let pos = 0, gi = 0; ; gi++) {
      pos += gaps[gi % gaps.length];
      if (pos >= posts.length) break;
      after.push(pos);
    }
    const used = new Set();
    after.forEach((n, i) => {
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
    const note = feed.dataset.affNote ? document.getElementById(feed.dataset.affNote) : null;
    if (note && used.size) {
      note.innerHTML = `<b>제휴 안내</b>${[...used].map((p) => `<p>${DISC[p]}</p>`).join("")}`;
      note.hidden = false;
    }
  });
})();
