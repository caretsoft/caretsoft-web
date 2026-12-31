/* 다운로드 안내 창: /download/ 링크를 누르면 받는 중임을 알리고, 다음에 할 일(파일 열기 · 'Windows의 PC 보호' 창 넘기기)을 보여 준다.
   다운로드 자체는 막지 않는다(링크는 그대로 동작). */
(function () {
  var NAMES = { capture: "CaretCapture", caretcapture: "CaretCapture", image: "CaretImage", caretimage: "CaretImage",
    pdf: "CaretPDF", caretpdf: "CaretPDF", zip: "CaretZip", caretzip: "CaretZip", care: "CaretCare", caretcare: "CaretCare",
    view: "CaretView", caretview: "CaretView", record: "CaretRecord", caretrecord: "CaretRecord",
    sheet: "CaretSheet", caretsheet: "CaretSheet", dup: "CaretDup", caretdup: "CaretDup" };
  var WEBALT = { CaretImage: ["/image-web", "사진 용량 줄이기 웹"], CaretView: ["/image-web", "HEIC → JPG 바꾸기 웹"], CaretPDF: ["/pdf-web", "PDF 합치기·나누기 웹"], CaretSheet: ["/sheet-web", "엑셀 합치기·나누기 웹"] };
  var mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
  var css = "#dln{position:fixed;inset:0;z-index:9999;background:rgba(10,12,16,.55);display:flex;align-items:center;justify-content:center;padding:16px;font-family:'Noto Sans KR',system-ui,sans-serif}" +
    "#dln .bx{background:#fff;color:#121417;border-radius:18px;max-width:520px;width:100%;padding:26px 26px 20px;box-shadow:0 30px 80px rgba(0,0,0,.35);line-height:1.6;max-height:92vh;overflow:auto}" +
    "#dln h3{margin:0 0 4px;font-size:21px;display:flex;align-items:center;gap:10px}" +
    "#dln .sp{width:20px;height:20px;border:3px solid #cfeee3;border-top-color:#12b886;border-radius:50%;animation:dlnspin .9s linear infinite;flex:none}" +
    "@keyframes dlnspin{to{transform:rotate(360deg)}}" +
    "#dln .sub{color:#5b616b;font-size:14px;margin:0 0 14px}" +
    "#dln ol{margin:0;padding:0;list-style:none;counter-reset:s}" +
    "#dln li{counter-increment:s;position:relative;padding:10px 0 10px 40px;border-top:1px solid #eceee9;font-size:15px}" +
    "#dln li:before{content:counter(s);position:absolute;left:0;top:10px;width:26px;height:26px;border-radius:50%;background:#dff7ee;color:#0c8f68;font-weight:900;display:grid;place-items:center;font-size:14px}" +
    "#dln .ss{display:flex;gap:10px;align-items:stretch;margin-top:8px}" +
    "#dln .win{flex:1;background:#0f6cbd;color:#fff;border-radius:6px;padding:10px 12px;font-size:12px;line-height:1.5}" +
    "#dln .win b{font-size:14px;display:block;margin-bottom:2px}" +
    "#dln .win u{color:#fff;font-weight:700;background:rgba(255,255,255,.18);padding:0 4px;border-radius:3px}" +
    "#dln .win .run{display:inline-block;margin-top:6px;background:#fff;color:#0f6cbd;font-weight:700;padding:2px 10px;border-radius:3px}" +
    "#dln .arrow{align-self:center;font-weight:900;color:#0c8f68}" +
    "#dln .tip{background:#f6f7f5;border-radius:10px;padding:8px 12px;font-size:13px;color:#3f454e;margin-top:12px}" +
    "#dln .row{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:14px;flex-wrap:wrap}" +
    "#dln .row a{color:#0c8f68;font-size:14px}" +
    "#dln button{background:#121417;color:#fff;border:0;border-radius:10px;padding:10px 20px;font-weight:700;font-size:15px;cursor:pointer;font-family:inherit}";
  function el(html) { var d = document.createElement("div"); d.innerHTML = html; return d.firstChild; }
  function close() { var m = document.getElementById("dln"); if (m) m.remove(); document.removeEventListener("keydown", esc); }
  function esc(e) { if (e.key === "Escape") close(); }
  function show(href, name) {
    close();
    if (!document.getElementById("dln-css")) { var s = document.createElement("style"); s.id = "dln-css"; s.textContent = css; document.head.appendChild(s); }
    var file = name + "_Setup.exe";
    var html;
    if (mobile) {
      html = '<div id="dln"><div class="bx"><h3>' + name + ' · Windows PC 전용 프로그램이에요</h3>' +
        '<p class="sub">휴대폰에는 설치할 수 없어요. PC에서 caretsoft.co.kr 에 들어가 받거나, 아래 버튼으로 이 주소를 PC로 보내 두세요.</p>' +
        (WEBALT[name] ? '<a href="' + WEBALT[name][0] + '?from=mobile_dl" style="display:block;text-align:center;background:#12b886;color:#fff;border-radius:10px;padding:12px;font-weight:700;margin:4px 0 6px">휴대폰에서 바로 쓰기: ' + WEBALT[name][1] + ' →</a>' : '') +
        '<div class="row"><a href="#" id="dln-share">PC로 링크 보내기</a><button type="button" id="dln-x">확인</button></div></div></div>';
    } else {
      html = '<div id="dln"><div class="bx" role="dialog" aria-modal="true" aria-labelledby="dln-t">' +
        '<h3 id="dln-t"><span class="sp"></span>' + name + ' 설치 파일을 받고 있어요</h3>' +
        '<p class="sub">' + file + ' · 약 25~30MB · 인터넷 속도에 따라 몇 초~1분 걸려요</p><ol>' +
        '<li>다 받으면 브라우저 <b>오른쪽 위 다운로드 표시(↓)</b>나 <b>다운로드 폴더</b>에서 <b>' + file + '</b>을 눌러 열어요.</li>' +
        '<li><b>파란 창 ‘Windows의 PC 보호’</b>가 뜨면 <b>[추가 정보]</b> → <b>[실행]</b>을 눌러요.' +
        '<div class="ss"><div class="win"><b>Windows의 PC 보호</b>인식할 수 없는 앱의 시작을 차단했습니다…<br><u>추가 정보</u></div><div class="arrow">→</div>' +
        '<div class="win"><b>Windows의 PC 보호</b>게시자: 알 수 없음<br><span class="run">실행</span></div></div>' +
        '<div style="font-size:13px;color:#5b616b;margin-top:6px">새로 나온 프로그램이라 Windows가 아직 모르는 파일일 때 나오는 안내예요. 바이러스가 아니에요.</div></li>' +
        '<li><b>[설치]</b>를 누르면 끝. 관리자 권한은 필요 없어요.</li></ol>' +
        '<div class="tip">Edge에서 ‘일반적으로 다운로드되지 않습니다’가 뜨면 파일 옆 <b>점 3개(⋯)</b> → <b>유지</b> → <b>그래도 유지</b>를 누르세요.</div>' +
        '<div class="row"><a href="' + href + '" id="dln-again">받기가 시작되지 않나요? 다시 받기</a><button type="button" id="dln-x">확인</button></div></div></div>';
    }
    var m = el(html);
    document.body.appendChild(m);
    m.addEventListener("click", function (e) { if (e.target === m) close(); });
    document.getElementById("dln-x").addEventListener("click", close);
    document.getElementById("dln-x").focus();
    document.addEventListener("keydown", esc);
    var sh = document.getElementById("dln-share");
    if (sh) sh.addEventListener("click", function (e) {
      e.preventDefault();
      var url = location.origin + location.pathname + "?from=share";
      if (navigator.share) navigator.share({ title: name, text: "PC에서 받기: " + name, url: url }).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { sh.textContent = "주소를 복사했어요"; });
    });
    var sp = m.querySelector(".sp");
    if (sp) setTimeout(function () { sp.style.animation = "none"; sp.style.borderColor = "#12b886"; sp.style.background = "#12b886"; }, 6000);
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var m = a.getAttribute("href").match(/^(?:https:\/\/caretsoft\.co\.kr)?\/download\/([a-z]+)/);
    if (!m || !NAMES[m[1]]) return;
    if (mobile) e.preventDefault();  // 휴대폰에서는 exe를 받지 않게
    show(a.getAttribute("href"), NAMES[m[1]]);
  }, false);
  // 휴대폰에서 /download/ 주소를 바로 연 경우(카톡·블로그 링크 등) Worker가 사용법 페이지로 보낸다 → 'PC로 링크 보내기' 안내를 바로 띄운다
  if (/[?&]from=mobile_dl/.test(location.search)) {
    var here = location.pathname.replace(/^\/+|\.html$|\/+$/g, "");
    var go = function () { if (NAMES[here]) show("/download/" + here, NAMES[here]); };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
  }
})();

/* 칼렛멍(웹 멍 화면)은 보던 페이지를 두고 새 창으로 연다 (블로그 글 속 링크 포함) */
(function () {
  function mark() {
    var els = document.querySelectorAll('a[href^="/calm"], a[href^="https://caretsoft.co.kr/calm"], a[href^="calm"]');
    for (var i = 0; i < els.length; i++) {
      if (/^\/calm[.-]/.test(els[i].getAttribute("href"))) continue;  // calm.webmanifest 등은 제외
      els[i].target = "_blank"; els[i].rel = "noopener";
    }
  }
  if (location.pathname.indexOf("/calm") === 0) return;  // 칼렛멍 안의 '처음으로'는 그대로
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mark); else mark();
})();
