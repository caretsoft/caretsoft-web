/* 상단 '무료 다운로드' 버튼 → 프로그램 고르기 (PC: 바로 다운로드 · 휴대폰: 사용법 페이지 + PC로 링크 보내기)
 * 사용: <a class="cta" data-dlmenu href="...">  */
(function () {
  var APPS = [
    ["capture", "CaretCapture", "칼렛캡처 · 화면 캡처 · 글자 복사 · GIF 녹화"],
    ["image", "CaretImage", "칼렛이미지 · 사진 크기·용량 한 번에 줄이기"],
    ["pdf", "CaretPDF", "칼렛PDF · PDF 합치기·나누기·줄이기"],
    ["zip", "CaretZip", "칼렛압축 · 압축 풀기·압축하기, 한글 깨짐 해결"],
    ["care", "CaretCare", "칼렛케어 · PC 보안 점검·용량 정리"],
    ["view", "CaretView", "칼렛뷰 · 광고 없는 사진 뷰어·간단 편집·인쇄"],
    ["record", "CaretRecord", "칼렛녹화 · 화면 녹화 · 소리까지 MP4 · GIF"],
    ["sheet", "CaretSheet", "칼렛시트 · 엑셀 합치기·나누기"],
    ["dup", "CaretDup", "칼렛정리 · 중복 사진·큰 파일 정리"]
  ];
  var ua = navigator.userAgent || "";
  var plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  var mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (/Mac/i.test(plat) && navigator.maxTouchPoints > 1);
  var css = ".dlm-bg{position:fixed;inset:0;background:rgba(18,20,23,.45);z-index:50;display:flex;align-items:flex-start;justify-content:flex-end;padding:72px 24px 0}" +
    ".dlm{background:#fff;border-radius:18px;box-shadow:0 24px 60px rgba(18,20,23,.25);width:360px;max-width:100%;padding:10px;font-family:'Noto Sans KR',system-ui,sans-serif}" +
    ".dlm .hd{display:flex;align-items:center;gap:8px;position:sticky;top:-12px;background:#fff;z-index:1;padding:4px 0}" +
    ".dlm h4{margin:8px 10px 6px;font-size:14px;color:#6b7079;font-weight:500;flex:1}" +
    ".dlm .x{flex:none;width:40px;height:40px;border:0;border-radius:50%;background:#f2f4f1;color:#121417;font-size:22px;line-height:1;cursor:pointer}" +
    ".dlm .close2{display:block;width:calc(100% - 12px);margin:6px 6px 2px;padding:11px;border:1px solid #e3e5e0;border-radius:12px;background:#fff;color:#3f454e;font:500 15px 'Noto Sans KR',sans-serif;cursor:pointer}" +
    ".dlm a.it{display:flex;gap:12px;align-items:center;padding:10px;border-radius:12px;text-decoration:none;color:#121417}" +
    ".dlm a.it:hover{background:#f2f4f1}.dlm a.it img{width:40px;height:40px;flex:none}" +
    ".dlm a.it b{display:block;font-size:15px}.dlm a.it span{font-size:13px;color:#6b7079}.dlm a.it em{margin-left:auto;font-style:normal;font-size:13px;font-weight:700;color:#0c8f68;white-space:nowrap}" +
    ".dlm .note{margin:6px 6px 4px;padding:10px 12px;border-radius:12px;background:#fff4d6;font-size:13px;line-height:1.55;color:#3f454e}" +
    ".dlm .share{display:block;width:calc(100% - 12px);margin:8px 6px 4px;padding:12px;border:0;border-radius:12px;background:#121417;color:#fff;font:700 15px 'Noto Sans KR',sans-serif;cursor:pointer}" +
    ".dlm{max-height:calc(100vh - 96px);overflow-y:auto;overscroll-behavior:contain}" +
    "@media(max-width:700px){.dlm-bg{align-items:flex-end;padding:0}.dlm{width:100%;max-height:88vh;border-radius:20px 20px 0 0;padding:12px 10px calc(14px + env(safe-area-inset-bottom))}}";

  function open(e) {
    e.preventDefault();
    if (document.querySelector(".dlm-bg")) return;
    if (!document.getElementById("dlm-css")) {
      var st = document.createElement("style"); st.id = "dlm-css"; st.textContent = css; document.head.appendChild(st);
    }
    var bg = document.createElement("div");
    bg.className = "dlm-bg";
    var h = '<div class="dlm" role="dialog" aria-modal="true" aria-label="프로그램 고르기"><div class="hd"><h4>' +
      (mobile ? "어떤 프로그램이 필요하세요? (Windows PC용)" : "어떤 프로그램을 받을까요? · Windows 10·11") + '</h4><button class="x" type="button" aria-label="닫기">×</button></div>';
    APPS.forEach(function (a) {
      var href = mobile ? "/" + a[0] : "/download/" + a[0] + "?from=menu";
      h += '<a class="it" href="' + href + '"><img src="/brand/' + "caret" + a[0] + '.svg" alt=""><div><b>' + a[1] +
        "</b><span>" + a[2] + "</span></div><em>" + (mobile ? "보기 →" : "↓ 받기") + "</em></a>";
    });
    if (mobile) {
      h += '<a class="it" href="/phone"><img src="/brand/caretcare.svg" alt=""><div><b>휴대폰 점검</b><span>지금 이 휴대폰에서 바로, 설치 없이</span></div><em>시작 →</em></a>';
      h += '<div class="note">휴대폰에서는 설치할 수 없어요. 아래 버튼으로 이 주소를 카톡 \'나와의 채팅\'에 보내고 PC에서 열어 주세요.</div>' +
        '<button class="share" type="button">PC로 링크 보내기</button>';
    }
    h += '<button class="close2" type="button">닫기</button>';
    bg.innerHTML = h + "</div>";
    // 닫기: × 단추 · 아래 [닫기] · 바깥 누르기 · Esc · 휴대폰 뒤로 가기
    var closed = false;
    function close(fromBack) {
      if (closed) return; closed = true;
      bg.remove(); document.removeEventListener("keydown", esc); window.removeEventListener("popstate", onBack);
      if (!fromBack && history.state && history.state.dlm) history.back();
    }
    function esc(ev) { if (ev.key === "Escape") close(); }
    function onBack() { close(true); }
    bg.addEventListener("click", function (ev) { if (ev.target === bg || ev.target.closest(".x,.close2")) close(); });
    document.addEventListener("keydown", esc);
    try { history.pushState({ dlm: 1 }, ""); window.addEventListener("popstate", onBack); } catch (x) {}
    var sh = bg.querySelector(".share");
    if (sh) sh.onclick = function () {
      var url = "https://caretsoft.co.kr/?from=share";
      if (navigator.share) navigator.share({ title: "칼렛소프트 무료 프로그램", text: "PC에서 열어 설치하세요", url: url }).catch(function () {});
      else { try { navigator.clipboard.writeText(url); sh.textContent = "주소를 복사했어요"; } catch (x) {} }
    };
    document.body.appendChild(bg);
  }
  function bind() {
    var els = document.querySelectorAll("[data-dlmenu]");
    for (var i = 0; i < els.length; i++) {
      els[i].addEventListener("click", open);
      if (mobile && els[i].dataset.dlmenu === "short") els[i].textContent = "프로그램 받기 ▾";
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bind); else bind();
})();
