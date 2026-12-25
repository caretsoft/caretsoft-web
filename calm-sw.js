/* 칼렛멍 앱(PWA)용 서비스 워커: 칼렛멍 화면과 아이콘을 저장해 두고, 인터넷이 끊겨도 장면(그림·합성 소리)은 열리게 한다.
   음악(위키미디어)·사진은 저장하지 않는다(인터넷이 있을 때만). */
const CACHE = "caretcalm-v1";
const CORE = ["/calm", "/calm.webmanifest", "/brand/caretcalm.svg", "/brand/caretcalm_192.png", "/brand/caretcalm_512.png"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("caretcalm-") && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  if (u.pathname === "/calm" || u.pathname === "/calm.html") {  // 화면: 새것 먼저, 안 되면 저장본
    e.respondWith(fetch(e.request).then((r) => { const c = r.clone(); caches.open(CACHE).then((x) => x.put("/calm", c)); return r; })
      .catch(() => caches.match("/calm")));
  } else if (CORE.includes(u.pathname)) {
    e.respondWith(caches.match(u.pathname).then((r) => r || fetch(e.request)));
  }
});
