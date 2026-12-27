/* 언어 선택: 페이지의 <link rel="alternate" hreflang> 를 읽어 머리글 오른쪽에 '한국어 · EN · 日本語'를 단다(이미 .langsw 가 있으면 그대로) */
(function () {
  function mount() {
    if (document.querySelector(".langsw")) return;
    var alts = document.querySelectorAll('link[rel="alternate"][hreflang]');
    var NAME = { ko: "한국어", en: "EN", ja: "日本語" }, items = [];
    for (var i = 0; i < alts.length; i++) { var h = alts[i].getAttribute("hreflang"); if (NAME[h]) items.push([h, alts[i].href]); }
    if (items.length < 2) return;
    var cur = (document.documentElement.lang || "ko").slice(0, 2);
    var box = document.createElement("span");
    box.className = "langsw";
    box.style.cssText = "display:inline-flex;gap:2px;align-items:center;font-size:13px;margin-left:10px";
    items.forEach(function (x) {
      var a = document.createElement("a");
      a.href = new URL(x[1]).pathname; a.textContent = NAME[x[0]]; a.hreflang = x[0]; a.lang = x[0];
      a.style.cssText = "display:inline-block;padding:5px 8px;border-radius:8px;text-decoration:none;color:" + (x[0] === cur ? "#fff;background:#121417" : "#4a5059");
      box.appendChild(a);
    });
    var spot = document.querySelector("header nav") || document.querySelector("header .wrap") || document.querySelector("header");
    if (spot) spot.appendChild(box);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
