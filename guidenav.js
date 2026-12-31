/* 프로그램 사용법 페이지 공통: 위쪽 '다른 프로그램' 이동 막대 + 스크롤해도 따라다니는 다운로드 버튼
 * 사용: 사용법 페이지 끝에 <script src="/guidenav.js" defer></script> (다운로드 상자 .dl#download 의 .btn 을 그대로 씀) */
(function () {
  var APPS = [
    ["capture", "CaretCapture", "화면 캡처"],
    ["image", "CaretImage", "사진 줄이기·누끼"],
    ["pdf", "CaretPDF", "PDF 편집"],
    ["zip", "CaretZip", "압축"],
    ["view", "CaretView", "사진 뷰어"],
    ["record", "CaretRecord", "화면 녹화"],
    ["sheet", "CaretSheet", "엑셀 합치기"],
    ["dup", "CaretDup", "중복·용량 정리"],
    ["care", "CaretCare", "PC 점검"]
  ];
  var WEB = [["/image-web", "caretimage", "사진 줄이기"], ["/pdf-web", "caretpdf", "PDF 합치기"], ["/sheet-web", "caretsheet", "엑셀 합치기"], ["/margin", "caretmargin", "마진 계산기"], ["/mask", "caretmask", "개인정보 가리기"], ["/vat", "caretvat", "부가세 계산기"], ["/qr", "caretqr", "QR·라벨"], ["/box", "caretbox", "박스 계산기"], ["/calm", "caretcalm", "칼렛멍", true], ["/phone", "caretcare", "휴대폰 점검"]];
  var slug = (location.pathname.replace(/^\/+|\.html$|\/+$/g, "") || "").toLowerCase();
  var me = null;
  APPS.forEach(function (a) { if (a[0] === slug) me = a; });
  var dlBox = document.getElementById("download"), dlBtn = dlBox && dlBox.querySelector("a.btn");

  var css = "" +
    ".gnav{position:sticky;top:64px;z-index:4;background:rgba(255,255,255,.96);backdrop-filter:blur(8px);border-bottom:1px solid var(--line,#e3e5e0)}" +
    ".gnav .in{max-width:1200px;margin:0 auto;padding:0 24px;display:flex;gap:4px;align-items:center;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}" +
    ".gnav .in::-webkit-scrollbar{display:none}" +
    ".gnav a{flex:none;display:flex;align-items:center;gap:7px;padding:9px 11px;border-radius:10px;text-decoration:none;color:var(--sub,#3f454e);font-size:14px;line-height:1.2;white-space:nowrap}" +
    ".gnav a img{width:22px;height:22px;flex:none}" +
    ".gnav a b{font-weight:700;color:var(--ink,#121417)}.gnav a small{display:block;font-size:11px;color:var(--mute,#6b7079)}" +
    ".gnav a:hover{background:#f2f4f1}" +
    ".gnav a.on{background:var(--mint-l,#e6f7f1);box-shadow:inset 0 -2px 0 var(--mint,#12b886)}" +
    ".gnav .sep{flex:none;width:1px;height:26px;background:var(--line,#e3e5e0);margin:0 6px}" +
    ".gnav .lab{flex:none;font-size:12px;color:var(--mute,#6b7079);margin-right:4px}" +
    "aside{top:146px!important}h2[id],.dl{scroll-margin-top:140px}" +
    ".gdl{position:fixed;right:24px;bottom:24px;z-index:20;display:flex;align-items:center;gap:10px;background:var(--mint,#12b886);color:#fff;text-decoration:none;" +
    "font-weight:700;font-size:16px;padding:13px 20px 13px 14px;border-radius:999px;box-shadow:0 14px 34px rgba(18,20,23,.28);transform:translateY(140%);opacity:0;transition:transform .25s,opacity .25s}" +
    ".gdl.show{transform:none;opacity:1}.gdl:hover{background:var(--mint-d,#0c8f68)}" +
    ".gdl img{width:28px;height:28px;background:#fff;border-radius:8px;padding:2px}.gdl small{display:block;font-size:11px;font-weight:500;opacity:.85}" +
    "@media(max-width:1380px){.gnav a small{display:none}}" +
    "@media(max-width:900px){.gnav{top:64px}.gnav a small{display:none}.gnav a{padding:8px 9px}aside{top:auto!important}" +
    ".gdl{left:12px;right:12px;bottom:max(12px,env(safe-area-inset-bottom));justify-content:center;border-radius:14px}main{padding-bottom:120px!important}}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  // 위쪽 프로그램 막대
  var header = document.querySelector("header");
  if (header) {
    var h = '<div class="in"><span class="lab">프로그램</span>';
    APPS.forEach(function (a) {
      h += '<a href="/' + a[0] + '"' + (me && a[0] === me[0] ? ' class="on" aria-current="page"' : "") + '><img src="/brand/caret' + a[0] + '.svg" alt=""><span><b>' + a[1] + "</b><small>" + a[2] + "</small></span></a>";
    });
    h += '<span class="sep"></span><span class="lab">웹</span>';
    WEB.forEach(function (w) {
      h += '<a href="' + w[0] + '"' + (w[3] ? ' target="_blank" rel="noopener"' : "") + (top === w[0].slice(1) ? ' class="on"' : "") + '><img src="/brand/' + w[1] + '.svg" alt=""><span><b>' + w[2] + "</b></span></a>";
    });
    h += "</div>";
    var nav = document.createElement("nav"); nav.className = "gnav"; nav.setAttribute("aria-label", "다른 프로그램"); nav.innerHTML = h;
    header.parentNode.insertBefore(nav, header.nextSibling);
    // 머리글이 고정이 아니면(웹 도구 페이지) 막대를 화면 맨 위에 붙인다
    var hp = getComputedStyle(header).position;
    if (hp !== "sticky" && hp !== "fixed") { nav.style.top = "0"; document.documentElement.style.setProperty("--gnav-top", "52px"); }
    var on = nav.querySelector("a.on");
    if (on && on.scrollIntoView) { var box = nav.firstChild; box.scrollLeft = on.offsetLeft - box.clientWidth / 2 + on.clientWidth / 2; }
  }

  // 따라다니는 다운로드 버튼 (위쪽 다운로드 상자가 화면에서 사라지면 나타남)
  if (me && dlBtn) {
    var f = document.createElement("a");
    f.className = "gdl"; f.href = dlBtn.getAttribute("href").replace("from=guide", "from=guide_float");
    f.innerHTML = '<img src="/brand/caret' + me[0] + '.svg" alt=""><span>' + me[1] + " 무료 다운로드<small>Windows 10·11 · 회원가입 없음</small></span>";
    document.body.appendChild(f);
    var foot = document.querySelector("footer");
    var dlSeen = true, footSeen = false;
    function upd() { f.classList.toggle("show", !dlSeen && !footSeen); }
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { dlSeen = es[0].isIntersecting; upd(); }).observe(dlBox);
      if (foot) new IntersectionObserver(function (es) { footSeen = es[0].isIntersecting; upd(); }).observe(foot);
    } else { dlSeen = false; upd(); }
    // 위쪽 '무료 다운로드' 단추(#download로 이동)는 그대로 둔다
  }
})();
