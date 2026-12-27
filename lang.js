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
    // 휴대폰(좁은 화면): 세 단추 대신 작은 선택 상자 하나 (머리글 단추가 세로로 찌그러지지 않게)
    var sel = document.createElement("select");
    sel.setAttribute("aria-label", "Language");
    items.forEach(function (x) {
      var o = document.createElement("option");
      o.value = new URL(x[1]).pathname; o.textContent = { ko: "KO", en: "EN", ja: "JA" }[x[0]]; if (x[0] === cur) o.selected = true;
      sel.appendChild(o);
    });
    sel.onchange = function () { location.href = sel.value; };
    box.appendChild(sel);
    if (!document.getElementById("langswCss")) {
      var st = document.createElement("style"); st.id = "langswCss";
      st.textContent = ".langsw a,header nav a.cta{white-space:nowrap}.langsw select{display:none;font:inherit;font-size:13px;padding:5px 6px;border:1px solid #d5d8dc;border-radius:8px;background:#fff;color:#121417}" +
        "@media(max-width:720px){.langsw{margin-left:0!important}.langsw a{display:none!important}.langsw select{display:inline-block}header nav{display:flex!important;align-items:center;flex-wrap:nowrap;gap:8px!important}header nav a.cta{margin-left:0!important;padding:8px 12px!important;font-size:14px!important}header .wrap,header .in{gap:8px!important;padding-left:16px!important;padding-right:16px!important}}";
      document.head.appendChild(st);
    }
    var spot = document.querySelector("header nav") || document.querySelector("header .wrap") || document.querySelector("header");
    if (spot) spot.appendChild(box);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
