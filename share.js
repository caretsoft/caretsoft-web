/* 페이지 공유하기 (사용법 페이지 · 박스 계산기 · 휴대폰 점검 공통)
 * - 제목(h1) 아래에 [↗ 공유하기] 버튼. 위치를 정하려면 페이지에 <div data-share></div>
 * - 휴대폰·Windows 크롬/엣지: 기기 공유 창 / 그 밖: 카카오톡(주소 복사)·밴드·페이스북·X·주소 복사
 * - 공유 주소에는 ?from=share 를 붙여 유입을 집계한다
 * - 다른 페이지를 공유하는 버튼: <button data-share-url="/margin" data-share-title="…" data-share-text="…">
 *   (홈 카드 등. 이런 버튼이 있는 페이지는 제목 아래 자동 버튼을 달지 않는다) */
(function () {
  var canon = document.querySelector('link[rel="canonical"]');
  var base = (canon && canon.href) || location.origin + location.pathname;
  var withFrom = function (b) { return b + (b.indexOf("?") < 0 ? "?" : "&") + "from=share"; };
  var url = withFrom(base), pageUrl = url;
  var og = function (p) { var m = document.querySelector('meta[property="og:' + p + '"]'); return m ? m.content : ""; };
  var title = og("title") || document.title.split("|")[0].trim(), pageTitle = title;
  var text = og("description") || "", pageText = text;
  var slug = (location.pathname.replace(/^\/+|\.html$|\/+$/g, "") || "home").toLowerCase(), pageSlug = slug;

  function hit(ev) { try { navigator.sendBeacon && navigator.sendBeacon("/api/hit", JSON.stringify({ p: "/" + slug + "/" + ev, q: "", r: "" })); } catch (e) {} }

  var css = ".shbtn{display:inline-flex;align-items:center;gap:6px;background:#fff;color:var(--ink,#121417);border:1px solid var(--line,#dfe2dc);border-radius:999px;padding:8px 16px;font-size:14px;font-weight:600;line-height:1.2;font-family:inherit;cursor:pointer;margin:10px 0 4px}" +
    ".shbtn:hover{border-color:var(--mint,#12b886);color:var(--mint-d,#0c8f68)}" +
    "#shSheet{position:fixed;inset:0;z-index:60;display:flex;align-items:flex-end;justify-content:center;background:rgba(10,12,16,.5)}#shSheet[hidden]{display:none}" +
    "#shSheet .bx{background:#fff;color:#121417;width:min(440px,100%);border-radius:18px 18px 0 0;padding:20px 20px calc(20px + env(safe-area-inset-bottom));font-family:inherit}" +
    "@media(min-width:600px){#shSheet{align-items:center}#shSheet .bx{border-radius:18px}}" +
    "#shSheet h3{margin:0 0 4px;font-size:17px}#shSheet p{margin:0 0 14px;color:#6b7079;font-size:13px;line-height:1.5}" +
    "#shSheet .g{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}" +
    "#shSheet .g a,#shSheet .g button{display:flex;flex-direction:column;align-items:center;gap:6px;background:#f3f5f2;border:0;border-radius:12px;padding:12px 4px;color:#121417;font-size:12px;font-weight:500;font-family:inherit;text-decoration:none;cursor:pointer}" +
    "#shSheet .g i{font-style:normal;font-size:22px;line-height:1}" +
    "#shSheet .u{display:flex;gap:8px;margin-top:14px}#shSheet .u input{flex:1;min-width:0;border:1px solid #dfe2dc;border-radius:10px;padding:9px 10px;font-size:13px;color:#3f454e}" +
    "#shSheet .u button{background:var(--mint,#12b886);color:#fff;border:0;border-radius:10px;padding:0 14px;font-weight:700;font-family:inherit}" +
    "#shSheet .x{display:block;width:100%;margin-top:12px;background:transparent;border:0;color:#6b7079;padding:8px;font-family:inherit}" +
    "#shToast{position:fixed;left:50%;bottom:calc(90px + env(safe-area-inset-bottom));transform:translateX(-50%);z-index:61;background:rgba(18,20,23,.94);color:#fff;padding:10px 16px;border-radius:999px;font-size:14px;opacity:0;transition:opacity .3s;pointer-events:none}#shToast.on{opacity:1}";
  // 페이지 언어별 문구 (영어·일본어 페이지에 한국어가 섞이지 않게)
  var LG = (document.documentElement.lang || "ko").slice(0, 2);
  var S = {
    ko: { btn: "↗ 공유하기", card: "↗ 공유", head: "이 페이지 공유하기", copy: "복사", close: "닫기", copied: "주소를 복사했어요", hold: "주소를 길게 눌러 복사해 주세요" },
    en: { btn: "↗ Share", card: "↗ Share", head: "Share this page", copy: "Copy", close: "Close", copied: "Link copied", hold: "Press and hold the link to copy" },
    ja: { btn: "↗ 共有", card: "↗ 共有", head: "このページを共有", copy: "コピー", close: "閉じる", copied: "リンクをコピーしました", hold: "リンクを長押ししてコピーしてください" }
  }[LG] || null;
  if (!S) S = { btn: "↗ 공유하기", card: "↗ 공유", head: "이 페이지 공유하기", copy: "복사", close: "닫기", copied: "주소를 복사했어요", hold: "주소를 길게 눌러 복사해 주세요" };
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  var sheet = document.createElement("div");
  sheet.id = "shSheet"; sheet.hidden = true; sheet.setAttribute("role", "dialog"); sheet.setAttribute("aria-modal", "true");
  sheet.innerHTML = '<div class="bx"><h3></h3><p></p><div class="g">' +
    (LG === "ko" ? '<button type="button" data-k="kakao"><i>💬</i>카카오톡</button><a data-k="band" target="_blank" rel="noopener"><i>🅑</i>밴드</a>'
      : '<a data-k="line" target="_blank" rel="noopener"><i>💬</i>LINE</a><a data-k="mail"><i>✉</i>' + (LG === "ja" ? "メール" : "Email") + '</a>') +
    '<a data-k="fb" target="_blank" rel="noopener"><i>ⓕ</i>' + (LG === "ko" ? "페이스북" : "Facebook") + '</a><a data-k="x" target="_blank" rel="noopener"><i>𝕏</i>X</a></div>' +
    '<div class="u"><input readonly aria-label="URL"><button type="button" data-k="copy">' + S.copy + '</button></div><button type="button" class="x">' + S.close + '</button></div>';
  var toastEl = document.createElement("div"); toastEl.id = "shToast"; toastEl.setAttribute("role", "status");

  function toast(t) { toastEl.textContent = t; toastEl.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(function () { toastEl.classList.remove("on"); }, 2400); }
  function copy(t) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(t);
    return new Promise(function (ok, no) { var i = sheet.querySelector("input"); i.value = t; i.select(); try { document.execCommand("copy") ? ok() : no(); } catch (e) { no(e); } });
  }
  function openSheet() {
    var u = encodeURIComponent(url), t = encodeURIComponent(title + (text ? " — " + text : ""));
    sheet.querySelector("h3").textContent = S.head;
    sheet.querySelector("p").textContent = text;
    sheet.querySelector("input").value = url;
    var band = sheet.querySelector('[data-k="band"]'); if (band) band.href = "https://band.us/plugin/share?body=" + t + "%0A" + u + "&route=caretsoft.co.kr";
    var line = sheet.querySelector('[data-k="line"]'); if (line) line.href = "https://social-plugins.line.me/lineit/share?url=" + u;
    var mail = sheet.querySelector('[data-k="mail"]'); if (mail) mail.href = "mailto:?subject=" + encodeURIComponent(title) + "&body=" + u;
    sheet.querySelector('[data-k="fb"]').href = "https://www.facebook.com/sharer/sharer.php?u=" + u;
    sheet.querySelector('[data-k="x"]').href = "https://twitter.com/intent/tweet?text=" + encodeURIComponent(title) + "&url=" + u;
    sheet.hidden = false; hit("share_sheet");
  }
  function share(btn) {
    var to = btn && btn.getAttribute && btn.getAttribute("data-share-url");
    if (to) {
      var abs = new URL(to, "https://caretsoft.co.kr").href;
      url = withFrom(abs); title = btn.getAttribute("data-share-title") || title; text = btn.getAttribute("data-share-text") || "";
      slug = (new URL(abs).pathname.replace(/^\/+|\.html$|\/+$/g, "") || "home").toLowerCase();
    } else { url = pageUrl; title = pageTitle; text = pageText; slug = pageSlug; }
    if (navigator.share) {
      navigator.share({ title: title, text: text, url: url }).then(function () { hit("share_ok"); })
        .catch(function (e) { if (!e || e.name !== "AbortError") openSheet(); });
    } else openSheet();
  }
  sheet.addEventListener("click", function (e) {
    var k = e.target.closest && e.target.closest("[data-k]");
    if (e.target === sheet || (e.target.classList && e.target.classList.contains("x"))) { sheet.hidden = true; return; }
    if (!k) return;
    var key = k.getAttribute("data-k");
    if (key === "copy") copy(url).then(function () { toast(S.copied); hit("share_copy"); }, function () { sheet.querySelector("input").select(); toast(S.hold); });
    else if (key === "kakao") copy(title + "\n" + url).then(function () { toast("복사했어요 · 카카오톡 대화창에 붙여 넣어 주세요"); hit("share_kakao"); }, function () { toast("주소를 복사해 카카오톡에 붙여 넣어 주세요"); });
    else hit("share_" + key);
  });
  addEventListener("keydown", function (e) { if (e.key === "Escape") sheet.hidden = true; });

  function mount() {
    document.body.appendChild(sheet); document.body.appendChild(toastEl);
    var cards = document.querySelectorAll("[data-share-url]");
    for (var i = 0; i < cards.length; i++) cards[i].addEventListener("click", function (e) { e.preventDefault(); share(this); });
    if (cards.length) return;
    var b = document.createElement("button");
    b.type = "button"; b.className = "shbtn"; b.innerHTML = S.btn; b.onclick = function () { share(); };
    var spot = document.querySelector("[data-share]");
    if (spot) { spot.appendChild(b); return; }
    var hero = document.querySelector("main .hero"), h1 = document.querySelector("main h1") || document.querySelector("h1");
    var after = hero || h1;
    if (after && after.parentNode) after.parentNode.insertBefore(b, after.nextSibling);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
