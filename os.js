/* caretsoft: Windows 전용 안내 (맥·모바일 방문자에게만 보임) */
(function () {
  var ua = navigator.userAgent || "";
  var p = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  var mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (/Mac/i.test(p) && navigator.maxTouchPoints > 1);
  var mac = !mobile && /Mac/i.test(p + ua);
  var linux = !mobile && !mac && /Linux|CrOS/i.test(p + ua);
  if (!mac && !mobile && !linux) return;
  document.documentElement.classList.add(mobile ? "os-mobile" : "os-other");

  var css = document.createElement("style");
  css.textContent =
    ".osn{margin:16px 0 0;background:#fff4d6;border:1px solid #f0d98a;border-radius:14px;padding:14px 18px;font-size:15px;line-height:1.7;color:#3f454e}" +
    ".osn b{color:#121417}.osn .r{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}" +
    ".osn a,.osn button{font:inherit;font-size:14px;font-weight:700;border-radius:9px;padding:8px 14px;cursor:pointer;text-decoration:none;border:1px solid #d9c27a;background:#fff;color:#121417}" +
    ".osn .p{background:#121417;border-color:#121417;color:#fff}";
  document.head.appendChild(css);

  var name = mobile ? "휴대폰" : (mac ? "Mac" : "이 컴퓨터");
  var link = location.origin + location.pathname;
  var body = mobile
    ? "<b>지금 휴대폰으로 보고 계세요.</b> 캡처·이미지·PDF 프로그램은 <b>Windows PC</b>에서 설치해요. 링크를 PC로 보내 두세요. 택배박스 계산기는 휴대폰에서도 바로 쓸 수 있어요."
    : "<b>지금은 Windows 10·11 전용이에요.</b> " + name + " 버전은 준비 중이에요. 나오면 가장 먼저 알려드릴게요. 택배박스 계산기는 " + name + "에서도 바로 쓸 수 있어요.";
  var mail = "mailto:cs@caretbio.com?subject=" + encodeURIComponent((mac ? "Mac" : "다른 OS") + " 버전 출시 알림 신청") +
    "&body=" + encodeURIComponent("Mac 버전이 나오면 이 메일로 알려주세요.\n\n(필요한 프로그램: CaretCapture / CaretImage / CaretPDF)");
  var btns = mobile
    ? '<button type="button" class="p" data-copy>PC로 보낼 링크 복사</button><a href="box.html">박스 계산기 열기</a>'
    : '<a class="p" href="' + mail + '">' + name + " 버전 나오면 알림 받기</a><a href=\"box.html\">박스 계산기 열기</a>";

  function make() {
    var d = document.createElement("div");
    d.className = "osn";
    d.innerHTML = body + '<div class="r">' + btns + "</div>";
    var c = d.querySelector("[data-copy]");
    if (c) c.onclick = function () {
      var done = function () { c.textContent = "복사했어요"; };
      if (navigator.share) { navigator.share({ title: "caretsoft", url: link }).catch(function () {}); return; }
      if (navigator.clipboard) navigator.clipboard.writeText(link).then(done, done); else done();
    };
    return d;
  }
  document.addEventListener("DOMContentLoaded", function () {
    var spots = document.querySelectorAll("[data-os-note]");
    for (var i = 0; i < spots.length; i++) spots[i].appendChild(make());
  });
})();
