/* 방문 통계 (익명): 쿠키·개인정보 없이 이 페이지 주소·이전 사이트·유입 표시(utm)만 보낸다 */
(function () {
  try {
    if (navigator.webdriver) return;
    // 내부 방문은 빼기: 관리자에 로그인한 적 있는 브라우저(cs_nohit), 발행 전 미리보기 주소(?preview=)
    try { if (localStorage.getItem("cs_nohit") === "1") return; } catch (e) {}
    if (/[?&]preview=/.test(location.search)) return;
    var d = JSON.stringify({ p: location.pathname, q: location.search, r: document.referrer });
    if (!(navigator.sendBeacon && navigator.sendBeacon("/api/hit", d))) fetch("/api/hit", { method: "POST", body: d, keepalive: true });
  } catch (e) {}
})();
