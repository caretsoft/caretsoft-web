/* 칼렛소프트 웹 도구 앱(PWA)용 서비스 워커: /image-web · /pdf-web · /sheet-web 화면과 부품을 저장해 두고,
   인터넷이 없어도 열리게 한다. 사진·PDF는 어디에도 보내지 않으므로 저장할 것도 없다. */
const CACHE = "caretsoft-tools-v2";
const PAGES = ["/image-web", "/pdf-web", "/sheet-web"];
const CORE = PAGES.concat(["/image-web.webmanifest", "/pdf-web.webmanifest", "/sheet-web.webmanifest", "/brand/caretimage.svg", "/brand/caretpdf.svg", "/brand/caretsheet.svg",
  "/brand/caretsoft_wordmark.svg", "/vendor/fflate/fflate.min.js", "/vendor/pdflib/pdf-lib.min.js", "/vendor/pdfjs/pdf.min.js", "/vendor/pdfjs/pdf.worker.min.js", "/vendor/sheetjs/xlsx.full.min.js"]);
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("caretsoft-tools-") && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  const page = PAGES.find((p) => u.pathname === p || u.pathname === p + ".html");
  if (page) {  // 화면: 새것 먼저, 안 되면 저장본
    e.respondWith(fetch(e.request).then((r) => { const c = r.clone(); caches.open(CACHE).then((x) => x.put(page, c)); return r; })
      .catch(() => caches.match(page)));
  } else if (CORE.includes(u.pathname) || u.pathname === "/vendor/heic/heic-to.js") {  // 부품: 저장본 먼저
    e.respondWith(caches.match(u.pathname).then((r) => r || fetch(e.request).then((res) => {
      if (res.ok) { const c = res.clone(); caches.open(CACHE).then((x) => x.put(u.pathname, c)); }
      return res;
    })));
  }
});
