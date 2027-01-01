// Telefon sürümünde sunucu yok: app.js'in "/api/..." isteklerini, GitHub'ın saatte bir hazırladığı fiyat dosyasından bu betik yanıtlar.
// Kurallar app.py'deki visible(), query() ve Me ile aynıdır; biri değişirse öbürü de değişmeli.
document.documentElement.dataset.theme = localStorage.theme || "dark";
window.MOBILE = true;
(() => {
  const real = window.fetch.bind(window), FILES = "veri";        // FILES: son indirilen fiyatlar, internetsiz açılışta kullanılır
  const box = (name, empty) => { try { return JSON.parse(localStorage[name]) ?? empty; } catch { return empty; } };
  const put = (name, value) => localStorage.setItem(name, JSON.stringify(value));
  let favs = box("g.favs", {}), claims = box("g.claims", {}), settings = { small: false, free: true, wish: true, remind: 3, epic: true, inapp: true, ...box("g.settings", {}) };
  let raw = null, games = [], byId = new Map(), rate = null, at = 0, rev = 0, next = Infinity, mine, memo = {}, offline = false;

  // ---------------------------------------------------------------- dosyayı açma
  // Saat dilimi yazmayan tarihler UTC'dir (app.py parse_time gibi).
  const when = t => t ? Date.parse(/Z$|[+-]\d\d:?\d\d$/.test(t) ? t : t + (t.includes("T") ? "Z" : "T00:00:00Z")) || 0 : 0;
  const pending = (o, now) => o.t0 > now;
  const freeNow = (o, now) => o.price === 0 && o.pct === 100 && !pending(o, now);
  const MAJOR = new Set(["Steam", "Epic Games", "GOG", "Ubisoft"]);
  const score = g => (g.rating || 50) / 100 * (Math.log10(g.reviews + 1) / 6) * (.35 + g.pct / 100);

  function unpack(d) {
    const long = u => { const m = /^(\d)\|/.exec(u); return m ? d.pre[m[1]] + u.slice(2) : u; };
    return d.games.map(([id, title, dlc, appid, img, img2, rating, reviews, year, genres, tr, offers, x]) => {
      img = long(img);
      return { id, title, kind: dlc ? "dlc" : "game", appid: appid || null, img, thumb: img, img2: img2 === 1 ? img.replace(/(\.\w+)(\?|$)/, "_2x$1$2") : img2 ? long(img2) : "",
        rating: rating || null, reviews, year: year || null, genres: genres.map(i => d.genres[i]), tr: tr < 0 ? null : tr, hero: long(x.hero || "") || img, hero2: long(x.hero2 || ""),
        desc: x.desc || "", gift: x.gift || "", at: x.at || 0, worth: x.worth, wish: false,
        all: offers.map(([shop, price, base, pct, url, flags, start, end, endExact]) => ({ store: d.shops[shop], price, base, pct, url: long(url), region: flags & 1 ? "US" : "TR",
          ...(flags & 2 ? { f2p: true } : {}), start: start || null, end: end || null, endExact: !!endExact, t0: when(start), t1: when(end) })) };
    });
  }
  // group_offers'ın zamana bağlı yarısı: biten teklif düşer, başlayan öne geçer.
  function settle() {
    const now = Date.now();
    next = Infinity; games = []; byId = new Map();
    for (const g of raw) {
      const list = g.all.filter(o => !o.t1 || o.t1 >= now);
      for (const o of list) for (const t of [o.t0, o.t1]) if (t > now && t < next) next = t;
      if (!list.length) continue;
      if (list.length > 1) list.sort((a, b) => pending(a, now) - pending(b, now) || a.price - b.price || b.pct - a.pct);
      const started = list.filter(o => !pending(o, now)), best = started[0] || list[0];
      Object.assign(g, { offers: list, soon: !started.length, upcoming: started.length < list.length, price: best.price, base: best.base, pct: best.pct, free: best.price === 0 && best.pct === 100 });
      g.score = score(g);
      games.push(g); byId.set(g.id, g);
    }
    rev++; memo = {};
  }
  const current = () => { if (raw && Date.now() >= next) settle(); return games; };

  // ---------------------------------------------------------------- indirme
  const file = name => real("./" + name, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(r.status); return r; });
  function use(d) { raw = unpack(d); rate = d.rate; at = d.at; settle(); }
  async function check() {        // yeni fiyat dosyası varsa indirir
    try {
      const d = await (await file("durum.json")).json();
      offline = false;
      if (d.at === at || !/^veri-\w+\.json$/.test(d.veri)) return;
      const r = await file(d.veri), copy = r.clone();
      use(await r.json());
      try {
        const c = await caches.open(FILES);
        for (const k of await c.keys()) await c.delete(k);
        await c.put(d.veri, copy);
      } catch { /* yer yoksa internetsiz açılmaz, o kadar */ }
    } catch (e) { offline = true; if (!raw) throw e; }
  }
  async function stored() {
    try { const c = await caches.open(FILES), [k] = await c.keys(); if (k) use(await (await c.match(k)).json()); } catch { /* ilk açılış */ }
  }
  let ready = stored().then(() => { const c = check(); return raw ? void c.catch(() => {}) : c; }), checked = Date.now();
  ready.catch(() => {});
  async function data() {
    try { await ready; } catch { ready = check(); await ready; }
    if (Date.now() - checked > 5 * 60e3) { checked = Date.now(); check().catch(() => {}); }
  }
  const parts = {};
  const part = id => parts[id.slice(0, 2)] ||= real(`./d/${id.slice(0, 2)}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch(e => { delete parts[id.slice(0, 2)]; throw e; });

  // ---------------------------------------------------------------- app.py: Me, visible, query
  const ROMAN = { __proto__: null, ii: "2", iii: "3", iv: "4", v: "5", vi: "6", vii: "7", viii: "8", ix: "9" };
  const norm = s => s.replace(/[™®©]/g, "").normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  function matcher(q) {
    const words = q.split(/\s+/).map(norm).filter(Boolean), whole = words.join(""), want = words.map(w => ROMAN[w] || w);
    return title => {
      if (norm(title).includes(whole)) return true;
      const have = title.split(/[\s:/–—-]+/).map(norm).map(t => ROMAN[t] || t);
      return want.every(w => have.some(t => /^\d+$/.test(w) ? t === w : t.startsWith(w)));
    };
  }
  function me() {
    return mine ||= { hearts: new Set(Object.values(favs).map(f => f.appid).filter(Boolean)), apps: new Set(Object.values(claims).map(c => c.appid).filter(Boolean)) };
  }
  const claimed = g => g.id in claims || !!g.appid && me().apps.has(g.appid);
  const fav = g => g.id in favs || !!g.appid && me().hearts.has(g.appid);
  const fine = (g, o) => settings.small || MAJOR.has(o.store) || o.price > 0 || o.pct < 100 || g.kind !== "game" || (g.rating || 0) >= 80 && g.reviews >= 500;
  const mark = g => ({ ...g, all: undefined, owned: claimed(g), got: claimed(g) });

  function visible(view, now) {
    const out = [], add = (g, hits) => { if (view !== "istek" && view !== "hediye") hits = hits.filter(o => fine(g, o)); if (hits.length) out.push([g, hits]); };
    for (const g of current()) {
      if (view === "istek") { if (fav(g)) add(g, g.offers); }
      else if (view === "takvim") { if ((g.free || g.upcoming) && !claimed(g)) add(g, g.offers.filter(o => freeNow(o, now) || pending(o, now))); }
      else if (view === "hediye") { if ((g.gift || g.kind === "dlc") && !claimed(g)) add(g, g.offers.filter(o => freeNow(o, now))); }
      else if (view === "ucretsiz") add(g, g.offers.filter(o => o.f2p));
      else if (view === "bedava") { if (g.free && !claimed(g)) add(g, g.offers.filter(o => freeNow(o, now))); }
      else if (!(g.free && claimed(g))) add(g, g.offers.filter(o => o.pct > 0 && !pending(o, now)));
    }
    return out;
  }
  const bigFree = g => g.free && g.offers.some(o => o.price === 0 && o.pct === 100 && MAJOR.has(o.store)) ? 1 : 0;
  const SORTS = {
    onerilen: g => [-bigFree(g), -g.score], indirim: g => [-g.pct, -g.score], ucuz: g => [g.price, -g.score],
    puan: g => [g.reviews >= 50 ? -(g.rating || 0) : 0, -g.reviews], populer: g => [-g.reviews, 0], yeni: g => [-(g.year || 0), -g.score],
  };
  const order = (rows, key) => rows.map(g => [key(g), g]).sort(([a], [b]) => a[0] - b[0] || (a[1] || 0) - (b[1] || 0)).map(x => x[1]);
  function focus(g, hits, now) {
    const best = hits[0];
    if (best === g.offers[0]) return g;
    const o = { ...g, offers: [...hits, ...g.offers.filter(x => !hits.includes(x))], soon: pending(best, now), free: best.price === 0 && best.pct === 100, price: best.price, base: best.base, pct: best.pct };
    o.score = score(o);
    return o;
  }
  function query(p) {
    const now = Date.now(), view = p.get("view") || "hepsi", sort = p.get("sort") in SORTS ? p.get("sort") : "onerilen", num = (k, d) => p.get(k) && isFinite(p.get(k)) ? +p.get(k) : d;
    const q = new URLSearchParams(p); q.delete("offset"); q.delete("limit");
    const key = q + "";
    let r = memo[key];
    if (!r || r.rev !== rev) {
      let rows = visible(view, now);
      if (norm(p.get("q") || "")) { const fits = matcher(p.get("q")); rows = rows.filter(([g]) => fits(g.title)); }
      const pct = num("pct", 0), max = num("max", 1e9), rating = num("rating", 0), genre = p.get("genre"), dlc = p.get("dlc") === "1" || view === "istek" || view === "hediye";
      rows = rows.filter(([g]) => (g.rating || 0) >= rating && (!genre || g.genres.includes(genre)) && (p.get("tr") !== "1" || g.tr) && (dlc || g.kind === "game") && !(p.get("hideowned") === "1" && claimed(g)))
        .map(([g, hits]) => [g, hits.filter(o => o.pct >= pct && o.price <= max)]);
      const counts = {}, stores = new Set((p.get("stores") || "").split("|").filter(Boolean));
      for (const [, hits] of rows) for (const o of hits) counts[o.store] = (counts[o.store] || 0) + 1;
      if (stores.size) rows = rows.map(([g, hits]) => [g, hits.filter(o => stores.has(o.store))]);
      let list = order(rows.filter(([, hits]) => hits.length).map(([g, hits]) => focus(g, hits, now)), SORTS[sort]);
      if (view === "ucretsiz" && sort === "onerilen") list = order(list, g => [-Math.max(g.score, g.offers[0].store === "Epic Games" ? .29 : 0)]);
      if (view === "hediye") list = order(list, g => [-g.at]);
      if (view === "istek") list = order(list, g => [+(g.pct === 0)]);
      if (Object.keys(memo).length > 30) memo = {};
      r = memo[key] = { rev, counts, list };
    }
    const offset = Math.max(0, num("offset", 0)), limit = Math.min(120, Math.max(1, num("limit", 48)));
    return { total: r.list.length, stores: { ...r.counts }, games: r.list.slice(offset, offset + limit).map(mark) };
  }
  function status() {
    current();
    if (memo.status?.rev !== rev) {
      const now = Date.now(), genres = {}, count = (view, pick = () => true) => visible(view, now).filter(([g]) => pick(g)).length;
      const live = visible("hepsi", now).filter(([g]) => g.kind === "game");
      for (const [g] of live) for (const n of g.genres) genres[n] = (genres[n] || 0) + 1;
      memo.status = { rev, account: null, epic: null, version: "", update: null, updateState: null, updateChecked: null, busy: [], errors: {}, rate, updated: at,
        wish: count("istek"), anyOwned: !!Object.keys(claims).length, claims: Object.keys(claims).length, library: 0, total: live.length, free: count("bedava", g => g.kind === "game"),
        f2p: count("ucretsiz"), gifts: count("hediye"), soon: games.filter(g => g.upcoming).length, genres: Object.keys(genres).sort((a, b) => genres[b] - genres[a]) };
    }
    return { ...memo.status, offline };
  }

  // ---------------------------------------------------------------- telefonda duran listeler
  const changed = () => { mine = null; memo = {}; };
  const saveFavs = f => { put("g.favs", f); favs = f; changed(); return f; };
  const saveClaims = c => { put("g.claims", c); claims = c; changed(); return c; };
  const same = f => Object.keys(favs).find(k => k === f.id) || f.appid && Object.keys(favs).find(k => favs[k].appid === f.appid) || f.id;
  function hearts(what, items) {
    const all = { ...favs };
    for (const f of items) {
      const appid = f.appid || byId.get(f.id)?.appid || null;
      if (what === "add") all[f.id] = { ...all[f.id], title: f.title, appid };
      else if (what === "remove") { for (const k in all) if (k === f.id || appid && all[k].appid === appid) delete all[k]; }
      else { const k = same(f), { target, ...rest } = { title: f.title, appid, ...all[k] }; all[k] = f.target ? { ...rest, target: Math.round(f.target * 100) / 100 } : rest; }
    }
    return saveFavs(all);
  }
  function claim(what, items) {
    const all = { ...claims };
    for (const { id } of items) {
      const g = byId.get(id);
      if (what === "remove") delete all[id];
      else if (g?.free && !(id in all)) {
        const o = g.offers.find(x => x.price === 0 && x.pct === 100);
        all[id] = { title: g.title, appid: g.appid, store: o.store, url: o.url, worth: g.base || g.worth || 0, img: g.img, thumb: g.thumb, at: Date.now() / 1000 | 0 };
      }
    }
    return saveClaims(all);
  }
  // app.py clean_backup: dosyadan gelen listeler doğrulanır. Bilgisayardaki Ganimet'in dosyası da aynıdır.
  function restore(text) {
    let d;
    try { d = JSON.parse(text); } catch { return [400, { error: "Dosya okunamadı. Ganimet’ten kaydettiğin dosyayı seç." }]; }
    if (d?.app !== "Ganimet") return [400, { error: "Bu dosya Ganimet’ten kaydedilmemiş." }];
    const str = (v, n = 200) => typeof v === "string" ? v.slice(0, n) : "", url = v => typeof v === "string" && v.startsWith("https://") ? v.slice(0, 2000) : "", no = (v, top) => typeof v === "number" && v >= 0 && v <= top ? v : 0;
    const rows = k => Object.entries(d[k] && typeof d[k] === "object" && !Array.isArray(d[k]) ? d[k] : {}).filter(([i, r]) => /^[0-9a-f]{12}$/.test(i) && str(r?.title)), app = r => Number.isInteger(r.appid) ? r.appid : null;
    const f = Object.fromEntries(rows("favs").map(([i, r]) => [i, { title: str(r.title), appid: app(r), ...(no(r.target, 1000) ? { target: r.target } : {}) }]));
    const c = Object.fromEntries(rows("claims").map(([i, r]) => [i, { title: str(r.title), appid: app(r), store: str(r.store), url: url(r.url), worth: no(r.worth, 1e5), img: url(r.img), thumb: url(r.thumb), at: no(r.at, 4e9) | 0 }]));
    const fresh = (a, b) => Object.keys(a).filter(k => !(k in b)).length, n = { favs: fresh(f, favs), claims: fresh(c, claims) };
    saveFavs({ ...f, ...favs }); saveClaims({ ...c, ...claims });
    return [200, n];
  }
  const STEAM = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/";
  async function media(p) {
    const g = byId.get(p.get("id")) || games.find(x => x.title === p.get("title")), m = g && (await part(g.id))[g.id];
    if (!m) return { media: null };
    const [desc, shots, film, poster] = m, size = (s, n) => STEAM + s.replace(/(\.\w+)(\?|$)/, `.${n}$1$2`);
    return { media: { url: `https://store.steampowered.com/app/${g.appid}/`, desc, shots: shots.map(s => ({ thumb: size(s, "600x338"), full: size(s, "1920x1080") })),
      video: film ? { name: g.title, poster: STEAM + poster, hls: "https://video.fastly.steamstatic.com/store_trailers/" + film } : null } };
  }

  async function answer(url, opt) {
    const path = url.pathname.replace("/api/", ""), body = () => JSON.parse(opt.body), p = url.searchParams;
    if (path === "restore") return restore(opt.body);
    if (path === "hearts") return [200, favs];
    if (path === "claims") return [200, claims];
    if (path === "settings") {
      if (opt?.body) { settings = { ...settings, ...body() }; put("g.settings", settings); changed(); }
      return [200, { ...settings, autostart: null }];
    }
    if (path === "backup") return [200, { app: "Ganimet", version: "mobil", favs, claims, settings }];
    await data();
    if (path === "games") return [200, query(p)];
    if (path === "status") return [200, status()];
    if (path === "media") return [200, await media(p)];
    if (path.startsWith("hearts/")) return [200, hearts(path.slice(7), body())];
    if (path.startsWith("claims/")) return [200, claim(path.slice(7), body())];
    if (path === "refresh") { checked = Date.now(); await check(); return [202, { ok: true }]; }
    return [404, { error: "bulunamadı" }];
  }
  window.fetch = async (input, opt) => {
    if (typeof input !== "string" || !input.startsWith("/api/")) return real(input, opt);
    const [code, value] = await answer(new URL(input, location.origin), opt);
    return new Response(JSON.stringify(value), { status: code, headers: { "Content-Type": "application/json" } });
  };
  window.ganimet = { prefetch: id => part(id).catch(() => {}), get at() { return at; }, get offline() { return offline; } };
})();
