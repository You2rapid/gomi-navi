// オフライン対応用 Service Worker
// ・ネットにつながるときは最新版を取得してキャッシュを更新（ネットワーク優先）
// ・つながらないときはキャッシュから表示
// ファイル構成を変えたときは VERSION を上げてください。
// 自治体ごとのデータ（data/<県>/<自治体>/）と地図（geo/）は、一度開いたものが下のしくみで保存される。
// キャッシュの名前は "gomiapp32-" で始める（同じサイトの 3.0「gomiapp30-」・3.1「gomiapp31-」は消さない）。
// 3.2 は画面だけの版。データ（data/・geo/・ai/）は ../gomiappV3.1/ から読む。
// もう公開していない前の版（初版 gomi-v1・v2 の gomi2-・v3 の gomi3-）のキャッシュは消す。
const PREFIX = "gomiapp32-";
const VERSION = PREFIX + "v11";
const OLD = ["gomi-v1", "gomi2-", "gomi3-"];
const FILES = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "../gomiappV3.1/data/municipalities.js",
  "../gomiappV3.1/data/holidays.js",
  "../gomiappV3.1/data/ads.js",
  "./i18n/langs.js",
  "./i18n/lang/ej.js",
  "./i18n/lang/en.js",
  "./i18n/lang/zh.js",
  "./i18n/lang/zt.js",
  "./i18n/lang/ko.js",
  "./i18n/lang/vi.js",
  "./i18n/lang/pt.js",
  "./i18n/lang/es.js",
  "./i18n/lang/tl.js",
  "./i18n/lang/ne.js",
  "./i18n/lang/id.js",
  "./privacy.html",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-192.png",
  "./icons/icon-maskable-512.png",
  "./icons/apple-touch-icon.png",
  "./icons/favicon-32.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => (k.startsWith(PREFIX) && k !== VERSION) || OLD.some((o) => k.startsWith(o))).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  // カメラ判定用の AI データ（ai/ 以下・約15MB）は中身が変わらないので、一度保存したらキャッシュを優先する
  if (new URL(req.url).pathname.includes("/ai/")) {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
        return res;
      }))
    );
    return;
  }
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(VERSION).then((c) => c.put(req, copy));
        }
        return res;
      })
      .catch(() =>
        caches.match(req, { ignoreSearch: true }).then(
          (hit) => hit || (req.mode === "navigate" ? caches.match("./index.html") : Response.error())
        )
      )
  );
});
