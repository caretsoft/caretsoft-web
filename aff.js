/* '함께 쓰면 좋은 제품' 카드 (쿠팡파트너스 · 토스쇼핑 쉐어링크)
 * 페이지에 <div class="aff" data-slot="capture"></div> 를 두면 관리자에서 등록한 상품을 보여준다.
 * 등록된 상품이 없으면 아무것도 보이지 않는다. 카드 링크는 제휴 링크 그대로.
 * 대가성 문구는 그 자리에 있는 제휴사별로 카드 위에 붙는다. 사진은 자르거나 고치지 않고(contain) 그대로 보인다. */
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
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const boxes = document.querySelectorAll(".aff[data-slot]");
  if (!boxes.length) return;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  boxes.forEach(async (box) => {
    let items = [];
    try { items = (await (await fetch("/api/aff?slot=" + encodeURIComponent(box.dataset.slot))).json()).items || []; } catch { return; }
    if (!items.length) { box.remove(); return; }
    box.innerHTML = `<div class="aff-h"><b>${esc(box.dataset.title || "함께 쓰면 좋은 제품")}</b></div>
${[...new Set(items.map((x) => x.p || "coupang"))].map((p) => `<p class="aff-d">${DISC[p] || DISC.coupang}</p>`).join("")}
<div class="aff-g">${items.map((x) => `<a class="aff-c" href="${esc(x.url)}" target="_blank" rel="sponsored noopener" data-id="${x.id}">
<span class="aff-i"><img src="${esc(x.img)}" alt="${esc(x.title)}" loading="lazy"></span>
<span><span class="aff-t">${esc(x.title)}</span>${x.reason ? `<span class="aff-r" style="display:block">${esc(x.reason)}</span>` : ""}
<span class="aff-go" style="display:block">${x.p === "toss" ? "토스쇼핑에서 보기 →" : "쿠팡에서 보기 →"}</span></span></a>`).join("")}</div>`;
    box.querySelectorAll("a.aff-c").forEach((a) => a.addEventListener("click", () => {
      try { navigator.sendBeacon("/api/aff/click", JSON.stringify({ id: +a.dataset.id })); } catch { /* 집계 실패는 무시 */ }
    }));
  });
})();
