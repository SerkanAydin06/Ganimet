const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const link = u => /^https:\/\//.test(u) ? esc(u) : "#";
const nf = new Intl.NumberFormat("tr-TR");
const HEART = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 16.5S3.5 12.7 3.5 8.2A3.6 3.6 0 0 1 10 6a3.6 3.6 0 0 1 6.5 2.2c0 4.500-6.500 8.300-6.500 8.300z"/></svg>';

const phone = !!window.MOBILE;       // telefon sürümü: bildirim, hesap ve kütüphane yok, veri mobil/veri.js'ten gelir
const UNREACHABLE = phone ? ["Fiyatlar indirilemedi", "İnternet bağlantını kontrol et. Bağlanınca liste kendiliğinden gelir."] : ["Uygulamaya ulaşılamıyor", "Ganimet kapanmış olabilir. Yeniden açmayı dene."];
const PAGE = 60;      // 2, 3, 4, 5 ve 6 sütuna tam bölünür
const state = { view: "hepsi", stores: new Set(), pct: "", max: "", rating: "", genre: "", tr: "", dlc: false, hideowned: false, sort: "onerilen", q: "" };
let claims = {}, settings = null;           // "Aldım" denen oyunlar ve ayarlar da sunucuda
let favs = {}, heartApps = new Set();       // kalpler sunucuda durur: id -> {title, appid}
let cur = localStorage.cur || "USD", rate = null, status = null, lastUpdate = null;
let offset = 0, total = 0, loading = false, ticket = 0, firstPage = "", stage = [], open = null;
const known = new Map();

const api = async (path, opt) => {
  const r = await fetch(path, opt);
  if (!r.ok) throw new Error(`Sunucu ${r.status} döndürdü`);
  return r.json();
};
const money = usd => cur === "TRY" && rate
  ? "≈" + nf.format(Math.round(usd * rate)) + " TL"
  : "$" + usd.toFixed(2);

function left(o) {
  if (!o?.end) return "";
  if (!o.endExact) return "Son gün " + new Date(o.end).toLocaleDateString("tr-TR", { day: "numeric", month: "long" });
  const s = Math.max(0, (new Date(o.end) - Date.now()) / 1000 | 0), d = s / 86400 | 0, p = n => String(n).padStart(2, "0");
  return (d ? d + " gün " : "") + `${p(s / 3600 % 24 | 0)}:${p(s / 60 % 60 | 0)}:${p(s % 60)}`;
}
const startText = o => new Date(o.start).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
const ratingHtml = g => g.rating && g.reviews
  ? `<span class="${g.rating >= 80 ? "good" : g.rating >= 60 ? "mid" : "bad"}">%${g.rating} olumlu</span>` : "";
const tag = (g, cls = "") => g.soon ? `<span class="tag ${cls}">Yakında</span>`
  : g.free ? `<span class="tag free ${cls}">Bedava</span>`
  : g.pct > 0 ? `<span class="tag ${cls}">%${g.pct}</span>` : "";
// Aynı görselin büyük hâli: ekran keskinse ya da kart büyükse tarayıcı onu seçer.
function sharper(g, src) {
  if (src === g.hero && g.hero2) return [1920, g.hero2, 3840, "100vw"];
  const at = '(min-width: 2300px) 420px, 320px';
  if (src === g.img && g.img2) return [616, g.img2, 1232, at];
  if (src.includes("_product_card_v2_mobile_slider_639.jpg")) return [639, src.replace("_product_card_v2_mobile_slider_639.jpg", "_ggvgm_2x.jpg"), 1020, at];
  if (/^https:\/\/cdn1\.epicgames\.com\/.*\?w=640&/.test(src)) return [640, src.replace("?w=640&", "?w=1280&"), 1280, at];
}
function picture(g, src) {
  src ||= g.thumb;
  if (!src) return `<div class="noimg">${esc(g.title)}</div>`;
  const s = sharper(g, src);
  return `<img src="${link(src)}" ${s ? `srcset="${link(src)} ${s[0]}w, ${link(s[1])} ${s[2]}w" sizes="${s[3]}"` : ""} data-alt="${link(g.thumb)}" data-name="${esc(g.title)}" alt="" loading="lazy" decoding="async">`;
}
const favOf = g => favs[g.id] || g.appid && Object.values(favs).find(f => f.appid === g.appid) || null;
const isFav = g => g.id in favs || !!g.appid && heartApps.has(g.appid);
const heart = g => `<button class="heart" data-fav="${g.id}" aria-pressed="${isFav(g)}" title="İstek listesi" aria-label="${esc(g.title)}: istek listesinde">${HEART}</button>`;
function setFavs(f) { favs = f; heartApps = new Set(Object.values(f).map(x => x.appid).filter(Boolean)); }
const sendHearts = (what, items) => api("/api/hearts/" + what, { method: "POST", body: JSON.stringify(items) }).then(setFavs);
async function loadHearts() {
  const old = Object.entries(JSON.parse(localStorage.favs || "{}"));      // 1.3 ve öncesindeki favoriler
  if (old.length) { await sendHearts("add", old.map(([id, title]) => ({ id, title }))); localStorage.removeItem("favs"); }
  else setFavs(await api("/api/hearts"));
}

// Görsel açılmazsa önce küçük kapağı, o da yoksa oyunun adını göster.
document.addEventListener("error", e => {
  const i = e.target;
  if (i.tagName !== "IMG" || !i.dataset.name) return;
  if (i.srcset) i.removeAttribute("srcset");       // büyük hâli yoksa normali dene
  else if (i.dataset.alt.startsWith("http") && i.src !== i.dataset.alt) { i.src = i.dataset.alt; i.dataset.alt = ""; }
  else i.replaceWith(Object.assign(document.createElement("div"), { className: "noimg", textContent: i.dataset.name }));
}, true);

// Çerçeveye uymayan kapak kırpılmaz: kendi bulanık kopyasının üstünde bütün hâliyle durur.
document.addEventListener("load", e => {
  const i = e.target;
  if (i.tagName !== "IMG" || !i.dataset.name) return;
  const box = i.parentElement, large = box.classList.contains("lead") ? 1200 : box.classList.contains("dart") ? 800 : 0;
  if (!large && !box.classList.contains("art")) return;
  const r = i.naturalWidth / i.naturalHeight;
  box.classList.toggle("fit", large ? !i.srcset && i.naturalWidth < large : r > 1.95 || r < 1.6);
  box.style.setProperty("--art", `url(${JSON.stringify(i.currentSrc)})`);
}, true);

const isFreeOffer = o => !o.price && o.pct === 100;
const freeNow = o => isFreeOffer(o) && !(o.start && new Date(o.start) > Date.now());
const claimable = g => !(g.id in claims) && (g.offers || []).some(freeNow);

const GIFTS = { key: "Steam anahtarı", item: "Oyun içi hediye", beta: "Deneme sürümü" };

function card(g) {
  known.set(g.id, g);
  const shops = (g.free && !g.soon ? g.offers.filter(freeNow) : g.offers).map(o => o.store);      // bedava kartında yalnızca bedava verenler
  const where = g.gift ? [GIFTS[g.gift], !["Diğer", "Steam anahtarı"].includes(shops[0]) && shops[0], left(g.offers[0])].filter(Boolean).join(" · ") : shops[0] + (shops.length > 1 ? ` +${shops.length - 1} mağaza` : "");
  const worth = g.base || g.worth;
  const price = g.soon ? `<span>${startText(g.offers[0])}</span>`
    : g.free ? (worth ? `<s>${money(worth)}</s>` : "")
    : g.offers[0]?.unpriced ? "<span>Şu an satışta değil</span>"
    : !g.price ? "<strong>Ücretsiz oyun</strong>"
    : `<strong>${money(g.price)}</strong>${g.pct > 0 ? `<s>${money(g.base)}</s>` : ""}`;
  const goal = state.view === "istek" && favOf(g)?.target;
  return `<article class="card"><div class="art">${picture(g, g.img)}${g.owned ? '<span class="mine">Kütüphanende</span>' : g.wish && state.view !== "istek" ? '<span class="mine">İstek listende</span>' : ""}</div>${heart(g)}
    <div class="info"><h3><button data-open="${g.id}" title="${esc(g.title)}">${esc(g.title)}</button></h3>
    <p class="meta">${[goal && `<b class="goal">${phone && !g.soon && bestPrice(g) <= goal ? "Hedefe indi" : "Hedef " + money(goal)}</b>`, ratingHtml(g), esc(where)].filter(Boolean).join(" · ")}</p>
    <div class="price">${tag(g)}${price}${g.free && claimable(g) ? `<button class="got" data-claim="${g.id}" aria-label="${esc(g.title)}: aldım, listeden kaldır">Aldım</button>` : ""}</div></div></article>`;
}

// ---------------------------------------------------------------- liste
function params(extra) {
  const p = new URLSearchParams({ view: state.view, sort: state.sort, limit: PAGE, ...extra });
  for (const k of ["pct", "max", "rating", "genre", "tr", "q"]) if (state[k]) p.set(k, state[k]);
  if (state.stores.size) p.set("stores", [...state.stores].join("|"));
  if (state.dlc) p.set("dlc", "1");
  if (state.hideowned) p.set("hideowned", "1");
  return p;
}

async function load(reset = true) {
  const page = PAGES[state.view];
  $(".layout").hidden = !!page;
  $("#page").hidden = !page;
  if (page) {
    const mine = ++ticket;
    loading = false;
    try {
      const html = await page();
      if (mine === ticket && html !== $("#page").dataset.html) { $("#page").innerHTML = html; $("#page").dataset.html = html; }
      if (mine === ticket) drawPick();      // öneri, sayfa yeniden çizilse de dursun
    } catch {
      if (mine !== ticket) return;
      lastUpdate = null; $("#page").dataset.html = "";
      $("#page").innerHTML = `<div class="empty"><h2>${UNREACHABLE[0]}</h2><p>${UNREACHABLE[1]}</p></div>`;
    }
    return;
  }
  if (!reset && (loading || offset >= total)) return;
  const mine = reset ? ++ticket : ticket;
  loading = true;
  if (reset) {
    offset = 0;
    $("#live").hidden = true;
    if (!$("#grid").children.length) $("#grid").innerHTML = '<div class="skeleton"></div>'.repeat(12);
  }
  try {
    const r = await api("/api/games?" + params({ offset }));
    if (mine !== ticket) return;
    total = r.total;
    const grid = $("#grid");
    if (reset) {
      const markup = r.games.map(card).join("");
      if (markup !== firstPage || grid.children.length !== r.games.length) grid.innerHTML = firstPage = markup;   // aynı listeyi yeniden çizme
    } else {        // tarama sırasında sıralama kayarsa aynı oyun iki kez gelmesin
      const shown = new Set($$("[data-open]", grid).map(b => b.dataset.open));
      grid.insertAdjacentHTML("beforeend", r.games.filter(g => !shown.has(g.id)).map(card).join(""));
    }
    offset += r.games.length;
    if (reset) { drawStores(r.stores); drawCount(); drawEmpty(r); }
    loading = false;
    if (reset && state.q.length > 1) live(mine);
    if (r.games.length) fill();
  } catch (e) {
    if (mine !== ticket) return;
    loading = false;
    if (!reset) return;
    $("#grid").innerHTML = "";
    lastUpdate = null;      // bağlantı gelince liste kendiliğinden dolsun
    message(...UNREACHABLE);
  }
}
function fill() {
  if (!PAGES[state.view] && !loading && offset < total && $("#more").getBoundingClientRect().top < innerHeight + 900) load(false);
}

function drawCount() {
  $("#count").innerHTML = `<b>${nf.format(total)}</b> oyun` + (state.q ? `, “${esc(state.q)}” için` : "");
}
function message(title, text) {
  $("#empty").innerHTML = `<h2>${esc(title)}</h2><p>${esc(text)}</p>`;
  $("#empty").hidden = false;
}
function drawEmpty(r) {
  $("#empty").hidden = true;
  const waiting = state.view === "istek" && !filtered() && r.total <= PAGE
    ? Object.entries(favs).filter(([id, f]) => !r.games.some(g => g.id === id || f.appid && g.appid === f.appid)) : [];
  if (waiting.length) {     // hiçbir listede fiyatı bulunmayanlar
    message("Takipte, şu an indirimi yok", `Biri indirime girince ya da bedava olunca ${phone ? "burada fiyatıyla görünür" : "bildirim gelir"}.`);
    $("#empty").insertAdjacentHTML("beforeend", `<div class="waiting">${waiting.map(([id, f]) =>
      `<button class="ghost" data-unfav="${id}" aria-label="${esc(f.title)}: listeden çıkar">${esc(f.title)} <span aria-hidden="true">×</span></button>`).join("")}</div>`);
  } else if (state.view === "istek" && !r.total && !filtered()) {
    const a = status?.account;
    if (phone) message("İstek listen boş", "Bir oyunun kapağındaki kalbe bas. Hangi mağazada olursa olsun indirime girince burada görürsün.");
    else if (!a) {
      $("#empty").innerHTML = '<h2>İstek listen boş</h2><p>Bir oyunun kapağındaki kalbe bas. Hangi mağazada olursa olsun indirime girince ya da bedava olunca bildirim gelir.</p><p>Steam’deki istek listeni de buraya ekleyebilirsin.</p><p style="margin-top:20px"><a class="cta" href="/auth/steam">Steam ile giriş yap</a></p>';
      $("#empty").hidden = false;
    } else if (!a.synced || status.busy.includes("İstek listesi")) message("İstek listen okunuyor", "Birkaç saniye içinde burada olacak.");
    else if (!a.wishlist) message("İstek listen boş görünüyor", "Bir oyunun kapağındaki kalbe basarak buradan ekleyebilirsin. Steam listende oyun varsa Steam’de gizli olabilir. Steam’de Profili Düzenle, Gizlilik Ayarları bölümünden Oyun Ayrıntıları’nı Herkese Açık yap, sonra hesap menüsünden yeniden eşitle.");
    else message("İstek listende indirim yok", `${nf.format(a.wishlist)} oyunu takip ediyoruz. Biri indirime girince bildirim gelir.`);
  } else if (!r.total) {
    if (status?.busy.length && !filtered()) message("Mağazalar taranıyor", "İlk tarama bir iki dakika sürer. Oyunlar geldikçe burada görünecek.");
    else if (state.view === "ucretsiz" && !filtered() && !state.hideowned) message("Liste hazırlanıyor", "Ücretsiz oyunlar birkaç dakika içinde burada olacak.");
    else if (state.view === "bedava" && !filtered() && !state.hideowned && status?.claims) message("Hepsini aldın", phone ? "Yeni bir bedava oyun çıkınca burada görünür." : "Yeni bir bedava oyun çıkınca bildirim gelir.");
    else if (state.hideowned && !filtered()) message("Hepsi zaten sende var", "Sahip olduklarını da görmek için Göster menüsündeki seçeneği kapat.");
    else if (state.view === "bedava" && state.stores.size === 1 && !(state.pct || state.max || state.rating || state.genre || state.tr || state.q)) message(`${[...state.stores][0]} şu an bedava oyun vermiyor`, "Yeni bir bedava oyun çıkınca burada görünür.");
    else message("Bu aramaya uyan fırsat yok", state.q ? "İndirimde olmayan sonuçlar aşağıda listelenir." : "Filtreleri gevşetmeyi dene.");
  }
}
const filtered = () => !!(state.stores.size || state.pct || state.max || state.rating || state.genre || state.tr || state.q);

async function live(mine) {
  const box = $("#live");
  if (phone) {      // mağazalar telefondaki sayfaya yanıt vermiyor; kendi aramaları açılır
    const q = encodeURIComponent(state.q);
    $("h2", box).textContent = `“${state.q}” mağazalarda ara`;
    $(".grid", box).innerHTML = [["Steam", "https://store.steampowered.com/search/?term=" + q], ["Epic Games", "https://store.epicgames.com/tr/browse?q=" + q], ["GOG", "https://www.gog.com/en/games?query=" + q]]
      .map(([n, u]) => `<a class="ghost" href="${link(u)}" target="_blank" rel="noopener noreferrer">${n}</a>`).join("");
    box.hidden = false;
    return;
  }
  $("h2", box).textContent = "Bütün mağazalarda aranıyor…";
  $(".grid", box).innerHTML = "";
  box.hidden = false;
  try {
    const r = await api("/api/search?q=" + encodeURIComponent(state.q));
    if (mine !== ticket) return;
    const shown = new Set($$("#grid [data-open]").map(b => b.dataset.open));
    const rows = r.games.filter(g => !shown.has(g.id));
    $("h2", box).textContent = rows.length ? "Mağazalardaki diğer sonuçlar" : "Mağazalarda başka sonuç yok";
    if (r.errors.length) $("h2", box).textContent += " (bazı mağazalar yanıt vermedi)";
    $(".grid", box).innerHTML = rows.map(card).join("");
  } catch {
    if (mine === ticket) $("h2", box).textContent = "Mağaza araması şu an çalışmıyor";
  }
}

function drawStores(counts) {
  const top = ["Steam", "Epic Games"];       // bu ikisi o an 0 olsa da listenin başında durur
  for (const s of [...top, ...state.stores]) counts[s] ??= 0;
  $("#stores").innerHTML = Object.entries(counts).sort((a, b) => top.includes(b[0]) - top.includes(a[0]) || top.includes(a[0]) && top.indexOf(a[0]) - top.indexOf(b[0]) || b[1] - a[1])
    .map(([s, n]) => `<button data-store="${esc(s)}" aria-pressed="${state.stores.has(s)}">${esc(s)}<span>${nf.format(n)}</span></button>`).join("");
}
function drawControls() {
  $$("[data-drop=pct], [data-drop=max]").forEach(b => b.closest(".drop").hidden = state.view === "ucretsiz");
  $$("#sort [value=indirim], #sort [value=ucuz]").forEach(o => o.hidden = state.view === "ucretsiz");
  $$("[data-view]").forEach(b => b.setAttribute("aria-pressed", b.dataset.view === state.view));
  $$("[data-cur]").forEach(b => b.setAttribute("aria-pressed", b.dataset.cur === cur));
  $$("[data-filter]").forEach(box => $$("button", box).forEach(b =>
    b.setAttribute("aria-pressed", b.dataset.v === state[box.dataset.filter])));
  $$('[data-filter=max] button').forEach(b => { if (b.dataset.v) b.textContent = money(+b.dataset.v).replace(".00", ""); });
  $("#clear").hidden = !filtered();
  const n = state.stores.size, text = {
    stores: n === 1 ? [...state.stores][0] : n ? `${n} mağaza` : "", pct: state.pct && `%${state.pct}+`,
    max: state.max && `En çok ${money(+state.max).replace(".00", "")}`, rating: state.rating && `%${state.rating}+ puan`, genre: state.genre, tr: state.tr && "Türkçe",
    show: [state.dlc && "Ek paketler", state.hideowned && "Olmayanlar"].filter(Boolean).join(", ") };
  $$("[data-drop]").forEach(b => {
    const s = $("span", b);
    s.dataset.name ||= s.textContent;
    s.textContent = text[b.dataset.drop] || s.dataset.name;
    b.classList.toggle("on", !!text[b.dataset.drop]);
    b.title = text[b.dataset.drop] ? `${s.dataset.name}: ${s.textContent}` : s.dataset.name;
  });
}
function drop(name) {        // filtre listesini açar, öbürlerini kapatır
  $$("[data-drop]").forEach(b => {
    const p = b.nextElementSibling, on = b.dataset.drop === name && p.hidden;
    p.hidden = !on; b.setAttribute("aria-expanded", on);
    if (!on) return;
    p.classList.remove("end");
    p.classList.toggle("end", p.getBoundingClientRect().right > $(".bar2").getBoundingClientRect().right + 1);
  });
}
const update = () => {
  if ($(".layout").getBoundingClientRect().top < 0) $(".layout").scrollIntoView();     // aşağıdayken yeni liste baştan görünsün
  drawControls(); load();
};

// ---------------------------------------------------------------- vitrin
async function loadStage() {
  const r = await api("/api/games?view=bedava&limit=60");
  const rank = g => g.offers.some(o => o.endExact) ? 0 : g.offers.some(o => ["Steam", "Epic Games", "GOG"].includes(o.store) && freeNow(o)) ? 1 : 2;
  const chosen = stage.find(g => g.on)?.id;
  stage = r.games.filter(g => !g.got).sort((a, b) => rank(a) - rank(b)).slice(0, 8);
  stage.forEach(g => known.set(g.id, g));
  if (stage.length) (stage.find(g => g.id === chosen) || stage[0]).on = true;
  drawStage();
}
function drawStage() {
  const box = $("#stage"), g = stage.find(x => x.on);
  box.hidden = !g || state.view !== "hepsi" || !!state.q;
  if (!g) return;
  const o = g.offers[0], worth = g.base || g.worth;
  box.innerHTML = `<div class="lead">${picture(g, g.hero || g.img)}<div>
      <div class="lineup"><span class="tag free big">Bedava</span><b>${esc(o.store)}</b>
        ${o.end ? `<span>${o.endExact ? "Bitmesine" : "Kampanya"} <b data-end="${g.id}">${left(o)}</b></span>` : ""}
        ${worth ? `<span>Normal fiyatı <b>${money(worth)}</b></span>` : ""}</div>
      <h1>${esc(g.title)}</h1>
      ${g.desc && g.desc !== g.title ? `<p>${esc(g.desc)}</p>` : ""}
      <div class="act"><a class="cta free" data-ask="${g.id}" href="${link(o.url)}" target="_blank" rel="noopener noreferrer">${o.store === "Steam anahtarı" ? "Anahtarı al" : "Hesabına ekle"}</a>
        <button class="ghost" data-claim="${g.id}">Aldım</button>
        <button class="ghost" data-open="${g.id}">Ayrıntılar</button></div></div></div>
    <div class="rail">${(stage.indexOf(g) < 4 ? stage : [g, ...stage.filter(x => x !== g)]).slice(0, 6).map(x => `<button data-stage="${x.id}" aria-pressed="${!!x.on}">${picture(x, x.img)}
      <span><b>${esc(x.title)}</b><small>${esc(x.offers[0].store)}</small></span></button>`).join("")}</div>`;
}
setInterval(() => $$("[data-end]").forEach(b => { const o = stage.find(g => g.id === b.dataset.end)?.offers[0]; if (o) b.textContent = left(o); }), 1000);
setInterval(() => $$("[data-until]").forEach(b => b.textContent = left({ end: b.dataset.until, endExact: true })), 1000);
setInterval(fill, 1000);      // kaydırma olayı kaçsa da liste dolmaya devam etsin

// ---------------------------------------------------------------- oyun penceresi
const X = '<button class="x" data-close aria-label="Kapat" title="Kapat"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15"/></svg></button>';
function detail(id) {
  const g = known.get(id), d = $("#detail");
  if (!g) return;
  open = id;
  const facts = [ratingHtml(g) && `${ratingHtml(g)} (${nf.format(g.reviews)} inceleme)`, g.year, g.genres.map(esc).join(", "), g.tr === 2 ? "Türkçe seslendirme" : g.tr === 1 ? "Türkçe destekli" : g.tr === 0 && "Türkçe yok",
    g.lib && `${g.lib.map(esc).join(" ve ")} kütüphanende`, g.lib && played(g.mins)].filter(Boolean);
  const row = o => {
    const free = !o.price && o.pct === 100, when = o.start && new Date(o.start) > Date.now() ? startText(o) + " itibarıyla" : "";
    const info = [when, !when && o.end && (o.endExact ? "Bitiş " + new Date(o.end).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : left(o)),
      o.region === "US" && "ABD fiyatı"].filter(Boolean).join(" · ");
    return `<li><div><b>${esc(o.store)}</b>${info ? `<small>${info}</small>` : ""}</div>
      ${o.pct > 0 ? `<span class="tag ${free ? "free" : ""}">${free ? "Bedava" : "%" + o.pct}</span>` : "<span></span>"}
      <div class="price">${free ? (o.base ? `<s>${money(o.base)}</s>` : "") : `${o.pct > 0 ? `<s>${money(o.base)}</s>` : ""}<strong>${o.unpriced ? "Satışta değil" : o.price ? money(o.price) : "Ücretsiz"}</strong>`}</div>
      <a class="cta ${free ? "free" : ""}" ${freeNow(o) && claimable(g) ? `data-ask="${g.id}"` : ""} href="${link(o.url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(o.store)} sayfasını aç">${g.gift && free ? "Hediyeyi al" : "Mağazaya git"}</a></li>`;
  };
  d.innerHTML = `${X}<div class="dart">${picture(g, g.hero || g.img)}${heart(g)}</div><div class="strip" id="strip"></div><div class="dbody">
    <h2 id="dTitle">${esc(g.title)}</h2><div class="facts">${facts.map(f => `<span>${f}</span>`).join("")}</div>
    <p class="desc" id="desc" ${g.desc && g.desc !== g.title ? "" : "hidden"}>${esc(g.desc)}</p>
    ${g.offers.length ? `<ul class="offers">${g.offers.map(row).join("")}</ul>` : ""}
    ${claimable(g) || !bestPrice(g) ? "" : '<div class="track">' + (phone ? "" : '<p id="low" aria-live="polite">Fiyat geçmişine bakılıyor…</p>') + '<div id="target"></div></div>'}
    ${g.offers.some(o => o.region === "US") ? '<p class="note">ABD fiyatı yazan mağazalarda Türkiye fiyatı farklı olabilir. Ödemeden önce mağaza sayfasında kontrol et.</p>' : ""}
    ${cur === "TRY" ? '<p class="note">TL tutarları güncel kurla hesaplanır, vergi ve kart masrafı dahil değildir.</p>' : ""}
    <div class="row">${g.lib ? playButtons(g) : ""}${claimable(g) ? `<button class="ghost" data-claim="${g.id}">Aldım, listeden kaldır</button>` : ""}</div></div>`;
  if (!d.open) d.showModal();
  d.scrollTop = 0;
  drawTarget();
  if ($("#low")) showLow(g);
  showMedia(g);
}
let media = [];
async function showMedia(g) {
  media = [];
  let m = null;
  try { m = (await api("/api/media?" + new URLSearchParams({ title: g.title, appid: g.appid || "", id: g.id }))).media; } catch { /* görüntüsüz de açılır */ }
  const box = $("#strip");
  if (open !== g.id || !box) return;
  if (m) media = [...(m.video ? [{ ...m.video, url: m.url, thumb: m.video.poster }] : []), ...m.shots];
  box.hidden = !media.length;
  box.innerHTML = media.map((x, i) => `<button data-shot="${i}" class="${x.hls ? "play" : ""}" aria-pressed="false" aria-label="${x.hls ? "Fragmanı oynat" : `Ekran görüntüsü ${i + (m.video ? 0 : 1)}`}"><img src="${link(x.thumb)}" alt="" loading="lazy"></button>`).join("");
  if (m?.desc && (!g.desc || g.desc === g.title)) { $("#desc").textContent = m.desc; $("#desc").hidden = false; }
}
function showShot(i) {
  const x = media[i], box = $("#detail .dart");
  $$("[data-shot]").forEach(b => b.setAttribute("aria-pressed", b.dataset.shot === String(i)));
  box.classList.add("media"); box.classList.remove("fit");
  let el;
  if (x.hls) {
    el = Object.assign(document.createElement("video"), { controls: true, autoplay: true, volume: .5, poster: x.poster, src: x.hls });
    el.onerror = () => {
      const msg = Object.assign(document.createElement("div"), { className: "msg" });
      msg.innerHTML = `<p>Fragman burada oynatılamadı.</p><a class="cta" href="${link(x.url)}" target="_blank" rel="noopener noreferrer">Steam’de izle</a>`;
      el.replaceWith(msg);
    };
  } else el = Object.assign(document.createElement("img"), { src: x.full, alt: "Ekran görüntüsü" });
  box.firstElementChild.replaceWith(el);
  $("#detail").scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}
// Mağaza seçiliyken karttaki fiyat o mağazanındır; geçmiş ve hedef ise bütün mağazaların en ucuzuna bakar.
function bestPrice(g) {
  const now = (g.offers || []).filter(o => !o.unpriced && !(o.start && new Date(o.start) > Date.now()));
  return now.length ? Math.min(...now.map(o => o.price)) : g.price;
}
async function showLow(g) {
  const price = bestPrice(g);
  let text;
  try {
    const { low } = await api("/api/low?" + new URLSearchParams({ title: g.title, appid: g.appid || "" }));
    if (!low) text = "Bu oyun için kayıtlı fiyat geçmişi yok.";
    else {
      const when = low.date ? new Date(low.date * 1000).toLocaleDateString("tr-TR", { month: "long", year: "numeric" }) : "";
      const verdict = price < low.price - 0.004 ? "Şu anki fiyat bundan da ucuz." : price < low.price + 0.01 ? "Şu an en düşük seviyesinde." : `Şu anki fiyat ${money(price - low.price)} daha pahalı.`;
      text = `<b>Kayıtlı en düşük fiyat: ${money(low.price)}</b>${when ? ` (${when})` : ""}. <span class="${price < low.price + 0.01 ? "good" : ""}">${verdict}</span><small>Geçmiş, ABD mağazalarının fiyatlarına dayanır.</small>`;
    }
  } catch { text = "Fiyat geçmişi şu an alınamadı."; }
  if (open === g.id && $("#low")) $("#low").innerHTML = text;
}
const unit = () => cur === "TRY" && rate ? rate : 1;
function drawTarget(note = "") {
  const box = $("#target"), g = known.get(open);
  if (!box || !g) return;
  const goal = favOf(g)?.target;
  note ||= goal ? bestPrice(g) <= goal ? phone ? "Şu an zaten bu fiyatın altında." : "Şu an zaten bu fiyatın altında. Daha da düşerse haber veririz." : `Fiyat ${money(goal)} ya da altına inince ${phone ? "istek listende işaretlenir" : "bildirim gelir"}.` : "";
  box.innerHTML = `<form id="targetForm"><label for="goal">Hedef fiyat (${unit() === 1 ? "$" : "TL"})</label>
    <div class="field"><input id="goal" inputmode="decimal" autocomplete="off" placeholder="Örneğin ${unit() === 1 ? "5" : nf.format(Math.round(5 * rate))}" value="${goal ? String(unit() === 1 ? goal : Math.round(goal * rate)).replace(".", ",") : ""}">
    <button class="ghost">${goal ? "Değiştir" : phone ? "Kaydet" : "Haber ver"}</button>${goal ? '<button type="button" class="ghost" data-notarget>Kaldır</button>' : ""}</div></form>${note ? `<p class="note" role="status">${esc(note)}</p>` : ""}`;
}
function saveTarget(target) {
  const g = known.get(open);
  return sendHearts("target", [{ id: g.id, title: g.title, appid: g.appid, target }]).then(() => {
    drawTarget(target ? "" : "Hedef kaldırıldı. Oyun istek listende" + (phone ? "." : ", her indirimde haber veririz."));
    $$("[data-fav]").forEach(b => b.setAttribute("aria-pressed", isFav(known.get(b.dataset.fav))));
    firstPage = "";
    if (state.view === "istek") load();
    poll();
  }).catch(() => drawTarget("Hedef kaydedilemedi. Yeniden dene."));
}
document.addEventListener("submit", e => {
  if (e.target.id !== "targetForm") return;
  e.preventDefault();
  const v = parseFloat($("#goal").value.replace(/\s/g, "").replace(/\.(?=\d{3}\b)/g, "").replace(",", ".")) / unit();
  if (v >= 0.01 && v <= 1000) saveTarget(v); else drawTarget("0’dan büyük bir fiyat yaz.");
});

// ---------------------------------------------------------------- takvim
const DAY = 864e5, REMIND = { 0: "Kapalı", 1: "1 saat kala", 3: "3 saat kala", 12: "12 saat kala", 24: "1 gün kala" };
let calStore = "";
const PAGES = { hediye: giftsPage, takvim: calendarPage, kutuphane: libraryPage, alinan: claimsPage };
async function calendarPage() {
  const [r] = await Promise.all([api("/api/games?view=takvim&limit=120"), settings || loadSettings()]);
  r.games.forEach(g => known.set(g.id, g));
  let rows = r.games.flatMap(g => g.offers.filter(isFreeOffer).map(o => ({ g, o, start: o.start ? +new Date(o.start) : 0, end: o.end ? +new Date(o.end) : 0 })));
  const stores = {};
  rows.forEach(x => stores[x.o.store] = (stores[x.o.store] || 0) + 1);
  if (!(calStore in stores)) calStore = "";
  const all = rows;
  if (calStore) rows = rows.filter(x => x.o.store === calStore);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const t0 = +today, days = innerWidth / +getComputedStyle(document.documentElement).getPropertyValue("--z") < 900 ? 7 : 14, span = days * DAY;
  const at = t => Math.min(100, Math.max(0, (t - t0) / span * 100));
  const dated = rows.filter(x => x.end).sort((a, b) => a.end - b.end || a.g.title.localeCompare(b.g.title, "tr"));
  const undated = rows.filter(x => !x.end && !x.g.soon).map(x => x.g);
  const ending = all.filter(x => !x.g.got && x.end && x.end < t0 + DAY && x.start <= Date.now()).length, coming = all.filter(x => x.start > Date.now()).length;
  const head = Array.from({ length: days }, (_, i) => { const d = new Date(t0); d.setDate(d.getDate() + i); return `<span class="${[0, 6].includes(d.getDay()) ? "off" : ""}"><small>${i ? d.toLocaleDateString("tr-TR", { weekday: "short" }) : "Bugün"}</small>${d.getDate()}</span>`; }).join("");
  const row = ({ g, o, start, end }) => {
    const soon = start > Date.now(), a = soon ? at(start) : 0, b = Math.max(at(end), a + 1.2), last = end < t0 + DAY;
    const text = soon ? startText(o) + " başlıyor" : !o.endExact ? (last ? "Bugün son gün" : left(o))
      : end - Date.now() < DAY ? `<b data-until="${esc(o.end)}">${left(o)}</b> kaldı` : new Date(end).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) + " bitiyor";
    const place = b - a > 34 ? `left:${a}%;width:${(b - a) * (end - t0 > span ? .82 : 1)}%` : b < 62 ? `left:${b}%` : `right:${100 - a}%`;
    return `<li class="run${last && !soon ? " last" : ""}"><div class="game">${picture(g, g.img)}<div><h3><button data-open="${g.id}">${esc(g.title)}</button></h3><small>${esc(o.store)}</small></div></div>
      <div class="lane"><i class="${soon ? "soon" : ""}${(end - t0) > span ? " on" : ""}" style="left:${a}%;width:${b - a}%"></i><span class="${b - a > 34 && !soon ? "in" : ""}" style="${place}">${text}</span></div>
      ${g.got ? '<span class="have">Sende var</span>' : claimable(g) ? `<button class="got" data-claim="${g.id}" aria-label="${esc(g.title)}: aldım, listeden kaldır">Aldım</button>` : "<span></span>"}</li>`;
  };
  if (!all.length) return `<div class="empty"><h2>${status?.claims ? "Hepsini aldın" : "Şu an bedava oyun yok"}</h2><p>Yeni bir bedava oyun çıkınca burada görünür.</p></div>`;
  return `<div class="top"><div><h1>Bedava oyun takvimi</h1>
      <p>${[ending && `<b>Bugün ${ending} oyunun süresi doluyor.</b>`, coming ? `${coming} oyun yakında bedava olacak.` : "Yakında bedava olacağı duyurulmuş oyun yok."].filter(Boolean).join(" ")}</p></div>
      ${phone ? "" : `<button class="ghost" data-settings>Hatırlatma: ${REMIND[settings.remind].toLowerCase()}</button>`}</div>
    <div class="chips cals"><button data-cal="" aria-pressed="${!calStore}">Bütün mağazalar</button>${Object.entries(stores).sort((a, b) => b[1] - a[1]).map(([s, n]) => `<button data-cal="${esc(s)}" aria-pressed="${s === calStore}">${esc(s)} <small>${n}</small></button>`).join("")}</div>
    ${dated.length ? `<div class="cal" style="--days:${days};--now:${at(Date.now()).toFixed(1)}%"><div class="days" aria-hidden="true"><span></span><div>${head}</div><span></span></div><ol>${dated.map(row).join("")}</ol></div>` : ""}
    ${undated.length ? `<h2 class="sub">Bitiş tarihi açıklanmayanlar</h2><p class="note">Her an bitebilir, istiyorsan bekletme.</p><div class="grid">${undated.map(card).join("")}</div>` : ""}`;
}

// ---------------------------------------------------------------- hediyeler ve kodlar
let giftKind = "";
// Kart kampanyaları ve kodlar her gün değişiyor; toplayan siteler otomatik okumaya izin vermediği için sayfaları açılır.
const CODES = [
  ["https://kartavantaj.com/marka/steam-games", "Steam kart kampanyaları", "Bankaların ve kart uygulamalarının Steam harcamalarına verdiği iade ve indirimler."],
  ["https://kartavantaj.com/marka/epic-games", "Epic kart kampanyaları", "Epic Games harcamalarında iade ve indirim veren kartlar."],
  ["https://isthereanydeal.com/vouchers/", "Mağaza indirim kodları", "Fanatical, Green Man Gaming, GamersGate gibi mağazaların kodları. Sayfa İngilizce."],
  ["https://store.steampowered.com/account/registerkey", "Steam kodunu kullan", "Elindeki oyun anahtarını Steam hesabına ekle."]];
async function giftsPage() {
  const r = await api("/api/games?view=hediye&limit=120"), kinds = {};
  r.games.forEach(g => kinds[g.gift || "item"] = (kinds[g.gift || "item"] || 0) + 1);
  if (!(giftKind in kinds)) giftKind = "";
  const rows = r.games.filter(g => !giftKind || (g.gift || "item") === giftKind);
  return `<div class="top"><div><h1>Hediyeler ve kodlar</h1><p>Steam anahtarları, oyun içi hediyeler, deneme sürümleri ve indirim kodları.</p></div></div>
    <h2 class="sub first">İndirim kodları ve kart kampanyaları</h2>
    <div class="codes">${CODES.map(([url, name, text]) => `<a href="${url}" target="_blank" rel="noopener noreferrer"><b>${name}</b><span>${text}</span></a>`).join("")}</div>
    <p class="note">“Bedava cüzdan kodu” vadeden sitelere güvenme. Steam veya Epic şifreni hiçbirine yazma.</p>
    <h2 class="sub">Bedava hediyeler</h2>
    <p class="note">En yeniler başta. Bazıları için hediyeyi dağıtan sitede ücretsiz üyelik gerekir, anahtarlar bitmiş olabilir. Kaynak: <a class="link" href="https://www.gamerpower.com" target="_blank" rel="noopener noreferrer">GamerPower</a></p>
    ${r.games.length ? `<div class="chips cals"><button data-gift="" aria-pressed="${!giftKind}">Hepsi <small>${r.games.length}</small></button>${Object.keys(GIFTS).filter(k => kinds[k]).map(k => `<button data-gift="${k}" aria-pressed="${k === giftKind}">${{ key: "Steam anahtarları", item: "Oyun içi hediyeler", beta: "Deneme sürümleri" }[k]} <small>${kinds[k]}</small></button>`).join("")}</div>
    <div class="grid">${rows.map(card).join("")}</div>` : '<div class="empty"><h2>Şu an hediye yok</h2><p>Yeni bir hediye çıkınca burada görünür.</p></div>'}`;
}

// ---------------------------------------------------------------- kütüphanem
const ROMAN = { __proto__: null, ii: "2", iii: "3", iv: "4", v: "5", vi: "6", vii: "7", viii: "8", ix: "9" };
const lib = { store: "", sort: "ad", max: 240, pool: [], pick: null, genre: "", seen: new Set() };
const played = m => m >= 60 ? `${nf.format(Math.round(m / 60))} saat oynadın` : m ? `${m} dakika oynadın` : "Henüz oynamadın";
const fold = s => s.toLocaleLowerCase("tr").normalize("NFKD").replace(/[^\p{L}\p{N}]/gu, "").replace(/ı/g, "i");
function shelfCard(g) {
  known.set(g.id, g);
  return `<article class="card"><div class="art">${picture(g, g.img)}</div>
    <div class="info"><h3><button data-open="${g.id}" title="${esc(g.title)}">${esc(g.title)}</button></h3>
    <p class="meta">${g.lib.map(esc).join(" · ")}</p><div class="price"><span class="${g.mins ? "" : "none"}">${played(g.mins)}</span></div></div></article>`;
}
// Oynat düğmeleri: kurulu olan mağaza varsa yalnızca o, yoksa her mağaza için kurma düğmesi.
function playButtons(g, first = "cta") {
  const all = inWindow ? Object.entries(g.play || {}) : [], ready = all.filter(([, p]) => p.ready);
  return (ready.length ? ready.slice(0, 1) : all).map(([s, p], i) => `<button class="${i ? "ghost" : first}" data-play="${g.id}" data-from="${esc(s)}">${p.ready ? "Oyna" : `${esc(s.split(" ")[0])}’${s === "Steam" ? "den" : "ten"} kur`}</button>`).join("");
}
// ---- Ne oynasam? Önce hiç oynanmamışlar; iyi puanlılar daha sık çıkar, hepsi bitmeden aynısı gelmez.
const inPool = () => lib.pool.filter(g => !lib.genre || g.genres.includes(lib.genre));
function choose() {
  if (!inPool().length) lib.genre = "";
  const pool = inPool();
  let left = pool.filter(g => !lib.seen.has(g.id));
  if (!left.length) { pool.forEach(g => g !== lib.pick && lib.seen.delete(g.id)); left = pool.filter(g => !lib.seen.has(g.id)); }
  if (!left.length) left = pool;
  const fresh = left.filter(g => !g.mins), from = fresh.length ? fresh : left;
  const weight = g => g.rating == null ? 1 : Math.max(.1, (g.rating - 45) / 25);
  let r = Math.random() * from.reduce((n, g) => n + weight(g), 0);
  lib.pick = from.find(g => (r -= weight(g)) < 0) || from[from.length - 1] || null;
  if (lib.pick) lib.seen.add(lib.pick.id);
}
function drawPick() {
  const box = $("#pick"), g = lib.pick;
  if (!box) return;
  box.hidden = !g; $("#suggest").hidden = !!g || !lib.pool.length;
  if (!g) return box.innerHTML = "";
  const count = {};
  lib.pool.forEach(x => x.genres.forEach(t => count[t] = (count[t] || 0) + 1));
  const plays = playButtons(g);
  box.innerHTML = `<div class="lead">${picture(g, g.hero || g.img)}<div>
      <div class="lineup"><b>${played(g.mins)}</b>${g.rating ? `<span>%${g.rating} olumlu</span>` : ""}<span>${g.lib.map(esc).join(" · ")}</span></div>
      <h1 aria-live="polite">${esc(g.title)}</h1>
      ${g.genres.length ? `<p>${g.genres.slice(0, 4).map(esc).join(", ")}</p>` : ""}
      <div class="act">${plays}<button class="${plays ? "ghost" : "cta"}" data-pick>Başka öner</button>
        <select id="pickGenre" aria-label="Tür"><option value="">Her tür</option>${Object.entries(count).sort((a, b) => a[0].localeCompare(b[0], "tr")).map(([t, n]) => `<option value="${esc(t)}" ${t === lib.genre ? "selected" : ""}>${esc(t)} (${n})</option>`).join("")}</select>
        <button class="ghost" data-open="${g.id}">Ayrıntılar</button></div></div>
      <button class="x" data-unpick aria-label="Öneriyi kapat" title="Kapat"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15"/></svg></button></div>`;
}
async function libraryPage() {
  const all = await api("/api/library"), steam = status?.account, epic = status?.epic;
  if (!all.length) return `<div class="empty"><h2>${steam?.hasKey && !steam.synced ? "Kütüphanen okunuyor" : "Kütüphanen henüz boş"}</h2><p>Steam hesabını bağla ya da bu bilgisayarda Epic Games Launcher’a giriş yap. Sahip olduğun oyunlar burada toplanır.</p><p style="margin-top:20px"><button class="cta" data-accounts>Hesapları aç</button></p></div>`;
  const games = all.filter(g => !g.dlc), stores = {};
  games.forEach(g => g.lib.forEach(s => stores[s] = (stores[s] || 0) + 1));
  if (!(lib.store in stores)) lib.store = "";
  const num = t => ROMAN[t] || t, whole = fold(state.q), words = state.q.split(/\s+/).map(fold).filter(Boolean).map(num);
  const named = title => fold(title).includes(whole) || words.every(w => title.split(/[\s:/–—-]+/).map(fold).map(num).some(t => /^\d+$/.test(w) ? t === w : t.startsWith(w)));      // sunucudaki aramayla aynı kural
  const pick = g => (!lib.store || g.lib.includes(lib.store)) && named(g.title);
  const rows = games.filter(pick), extra = all.filter(g => g.dlc && pick(g)), both = games.filter(g => g.lib.length > 1).length;
  if (lib.sort === "cok") rows.sort((a, b) => b.mins - a.mins);
  if (lib.sort === "yok") rows.sort((a, b) => a.mins - b.mins);
  all.forEach(g => known.set(g.id, g));
  lib.pool = games.filter(g => !g.tool); lib.pick = lib.pool.find(g => g.id === lib.pick?.id) || null;
  const hours = Math.round(games.reduce((n, g) => n + g.mins, 0) / 60);
  const hint = !steam ? "Steam oyunların için Steam hesabını bağla." : !steam.hasKey ? "Steam oyunların için hesap penceresine Steam API anahtarını ekle." : !epic ? "Epic oyunların için Epic Games Launcher’a giriş yap." : "";
  return `<div class="top"><div><h1>Kütüphanem</h1><p>${both ? `${nf.format(both)} oyun iki mağazada da var.` : "Sahip olduğun oyunlar, hepsi bir arada."}</p></div>
      <div class="won"><div><b>${nf.format(games.length)}</b>oyun</div><div><b>${nf.format(hours)}</b>saat oynadın</div><button class="cta" id="suggest" data-pick>Ne oynasam?</button></div></div>
    <div id="pick" hidden></div>
    <div class="shelf"><div class="chips"><button data-lib="" aria-pressed="${!lib.store}">Hepsi</button>${Object.entries(stores).sort((a, b) => b[1] - a[1]).map(([s, n]) => `<button data-lib="${esc(s)}" aria-pressed="${s === lib.store}">${esc(s)} <small>${nf.format(n)}</small></button>`).join("")}</div>
      <label class="sort"><span>Sırala</span><select id="libSort">${[["ad", "Ada göre"], ["cok", "En çok oynanan"], ["yok", "En az oynanan"]].map(([v, t]) => `<option value="${v}" ${v === lib.sort ? "selected" : ""}>${t}</option>`).join("")}</select></label></div>
    ${hint ? `<p class="note hint">${hint} <button class="link" data-accounts>Hesapları aç</button></p>` : ""}
    ${rows.length || extra.length ? "" : `<div class="empty"><h2>Kütüphanende bulunamadı</h2><p>“${esc(state.q)}” adında bir oyunun yok.</p><p style="margin-top:20px"><button class="cta" data-shops>Mağazalarda ara</button></p></div>`}
    <div class="grid">${rows.slice(0, lib.max).map(shelfCard).join("")}</div>
    ${rows.length > lib.max ? `<p class="morelib"><button class="ghost" data-libmore>Kalan ${nf.format(rows.length - lib.max)} oyunu göster</button></p>` : ""}
    ${extra.length ? `<h2 class="sub">Ek paketler</h2><p class="note">Oyunların için aldığın eklentiler. Oyun sayısına dahil değiller.</p><div class="grid">${extra.map(shelfCard).join("")}</div>` : ""}`;
}
function setView(v) {
  if ((v === "kutuphane") !== (state.view === "kutuphane")) { state.q = $("#q").value = ""; }      // kütüphane araması mağazalara taşınmasın
  if (v === "ucretsiz") {       // fiyat ve indirim burada anlamsız, seçenekleri de görünmez
    state.pct = state.max = "";
    if (["indirim", "ucuz"].includes(state.sort)) state.sort = $("#sort").value = "onerilen";
  }
  state.view = v; lib.max = 240;
  $("#q").placeholder = v === "kutuphane" ? "Kütüphanende ara" : "Bütün mağazalarda oyun ara";
}

// ---------------------------------------------------------------- aldıklarım
async function claimsPage() {
  claims = await api("/api/claims");
  const list = Object.entries(claims).sort((a, b) => b[1].at - a[1].at);
  if (!list.length) return '<div class="empty"><h2>Henüz bir oyun almadın</h2><p>Bedava bir oyunu hesabına ekledikten sonra “Aldım” de. Oyun listelerden kalkar, burada toplam ne kadar kazandığın görünür.</p><p style="margin-top:20px"><button class="cta" data-view="bedava">Bedava oyunlara bak</button></p></div>';
  const sum = list.reduce((n, [, c]) => n + c.worth, 0);
  return `<div class="top"><div><h1>Aldıklarım</h1><p>Bedava alıp hesabına eklediğin oyunlar.</p></div>
      <div class="won"><div><b>${money(sum)}</b>cebinde kaldı</div><div><b>${nf.format(list.length)}</b>oyun</div></div></div>
    <div class="grid">${list.map(([id, c]) => `<article class="card"><div class="art">${picture(c, c.img)}</div>
      <div class="info"><h3 title="${esc(c.title)}">${esc(c.title)}</h3><p class="meta">${esc(c.store)} · ${new Date(c.at * 1000).toLocaleDateString("tr-TR", { day: "numeric", month: "long", year: "numeric" })}</p>
      <div class="price">${c.worth ? `<strong>${money(c.worth)}</strong>` : ""}<button class="got" data-unclaim="${id}" aria-label="${esc(c.title)}: almadım, listelere geri koy">Almadım</button></div></div></article>`).join("")}</div>`;
}
const sendClaims = (what, id) => api("/api/claims/" + what, { method: "POST", body: JSON.stringify([{ id, title: known.get(id)?.title || "", appid: null }]) }).then(c => claims = c);
function claim(id) {
  const title = known.get(id)?.title || "Oyun";
  return sendClaims("add", id).then(() => {
    if (!(id in claims)) return snack("Bu oyunun kampanyası bitmiş görünüyor.");
    $("#detail").close();
    if (PAGES[state.view] || state.view === "istek") load();
    else {      // liste başa sarmasın diye yalnızca o kart kalkar
      const gone = $$(`#grid [data-claim="${id}"]`).map(b => b.closest(".card"));
      gone.forEach(c => c.remove()); offset -= gone.length; total -= gone.length; drawCount();
      if (!total) load();
      else api("/api/games?" + params({ limit: 1 })).then(r => drawStores(r.stores)).catch(() => {});      // mağaza sayıları da insin
    }
    firstPage = "";
    loadStage(); poll();
    snack(`${title} aldıklarına eklendi.`, "Geri al", () => unclaim(id));
  }).catch(() => snack("Kaydedilemedi. Yeniden dene."));
}
const unclaim = id => sendClaims("remove", id).then(() => { firstPage = ""; loadStage(); load(); poll(); snack("Listelere geri kondu."); }).catch(() => snack("Kaydedilemedi. Yeniden dene."));

let snackTimer, snackDo;
function snack(text, label, act, seconds = 8) {
  const s = $("#snack");
  s.innerHTML = `<span>${esc(text)}</span>${label ? `<button data-snack="1">${esc(label)}</button>` : ""}<button data-snack="" aria-label="Kapat">×</button>`;
  s.hidden = false; snackDo = act;
  clearTimeout(snackTimer); snackTimer = setTimeout(() => s.hidden = true, seconds * 1000);
}
// Masaüstünde mağaza sayfaları mağazanın kendi uygulamasında açılır; kararı ve adresi sunucu verir.
const inWindow = document.documentElement.classList.contains("app");
document.addEventListener("click", async e => {
  const a = inWindow && e.target.closest('a[target="_blank"]');
  if (!a || !a.href.startsWith("https://")) return;
  e.preventDefault();
  const ask = "ask" in a.dataset, wait = setTimeout(() => ask || snack("Açılıyor…", "", null, 10), 500);      // aracı adres çözülürken sessiz kalma
  try {
    const { app } = await api("/api/open", { method: "POST", body: a.href });
    clearTimeout(wait);
    if (!ask) app ? snack(`${app} uygulamasında açılıyor.`, "", null, 4) : $("#snack span")?.textContent === "Açılıyor…" && ($("#snack").hidden = true);
  } catch { clearTimeout(wait); snack("Sayfa açılamadı. Yeniden dene."); }
});
async function play(id, store) {
  try {
    const { ok } = await api("/api/play", { method: "POST", body: JSON.stringify({ id, store }) });
    snack(ok ? `${store} uygulamasında açılıyor.` : `${store} uygulaması bu bilgisayarda bulunamadı.`, "", null, 4);
  } catch { snack("Oyun açılamadı. Yeniden dene."); }
}
// Mağazaya gidip dönünce tek dokunuşla işaretlensin.
document.addEventListener("click", e => {
  const id = e.target.closest("a[data-ask]")?.dataset.ask, g = known.get(id);
  if (!g) return;
  $("#detail").close();
  snack(`${g.title} hesabına eklendi mi?`, "Aldım", () => claim(id), 600);
});

// ---------------------------------------------------------------- ayarlar
const loadSettings = async () => settings = await api("/api/settings");
async function settingsDialog() {
  const d = $("#set");
  try { await loadSettings(); } catch { return snack("Ayarlar açılamadı. Yeniden dene."); }
  if (phone) return phoneMenu();        // mobil/mobil.js
  const check = (key, title, text) => `<label class="opt"><span><b>${title}</b>${text ? `<small>${text}</small>` : ""}</span><input type="checkbox" role="switch" data-set="${key}" ${settings[key] ? "checked" : ""}></label>`;
  d.innerHTML = `${X}<div class="dbody"><h2 id="sTitle">Ayarlar</h2>
    <h3>Bildirimler</h3>
    ${check("free", "Yeni bedava oyun çıkınca", "Steam, Epic, GOG gibi büyük mağazalar.")}
    ${check("wish", "İstek listemdeki oyun ucuzlayınca", "Hedef fiyat koyduysan o fiyata inince.")}
    <label class="opt"><span><b>Bedava oyun bitmeden hatırlat</b><small>Yalnızca almadıkların için. Bitiş saati belli değilse son gün haber verir.</small></span>
      <select data-set="remind">${Object.entries(REMIND).map(([v, t]) => `<option value="${v}" ${+v === settings.remind ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    ${inWindow ? `<h3>Uygulama</h3>${check("inapp", "Mağazaları kendi uygulamasında aç", "Steam ve Epic sayfaları tarayıcı yerine Steam’de ve Epic Games Launcher’da açılır. Uygulama kurulu değilse tarayıcı açılır.")}` : ""}
    ${settings.autostart === null ? "" : `${check("autostart", "Windows ile birlikte başlat", "Saatin yanında açılır. Bildirimler için açık kalması gerekir.")}`}
    <h3>Bedava oyunlar</h3>
    ${check("small", "Küçük mağazaları da göster", "itch.io, IndieGala ve anahtar dağıtan siteler. Çoğu az bilinen, amatör oyunlar. Kapalıyken yalnızca Steam’de çok beğenilenler görünür.")}
    <h3>Listelerin</h3>
    <div class="opt files"><span><b>Başka bilgisayara taşı</b><small>İstek listen, hedef fiyatların, aldıkların ve bildirim ayarların. Steam hesabın dosyaya yazılmaz.</small></span>
      <div class="row"><button class="ghost" data-save>Dosyaya kaydet</button><button class="ghost" data-restore>Dosyadan yükle</button></div></div>
    <input type="file" id="restoreFile" accept=".json,application/json" hidden>
    <p class="note" id="setNote" role="status"></p>
    <div class="row"><button class="ghost" data-test>Deneme bildirimi gönder</button></div></div>`;
  if (!d.open) d.showModal();
}
async function saveLists() {
  const note = $("#setNote");
  try {
    if (window.pywebview?.api?.save_backup) { if (!await window.pywebview.api.save_backup()) return; }
    else {
      const url = URL.createObjectURL(new Blob([JSON.stringify(await api("/api/backup"))], { type: "application/json" }));
      Object.assign(document.createElement("a"), { href: url, download: "Ganimet-listelerim.json" }).click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    }
    note.textContent = phone ? "Kaydedildi. Öbür cihazda Ganimet’i açıp bu dosyayı yükle." : "Kaydedildi. Yeni bilgisayarda Ayarlar’dan bu dosyayı yükle.";
  } catch { note.textContent = "Dosya kaydedilemedi. Başka bir klasör dene."; }
}
async function restoreLists(file) {
  const r = await fetch("/api/restore", { method: "POST", body: await file.text() });
  const j = await r.json();
  if (r.ok) {
    await Promise.all([loadHearts(), api("/api/claims").then(c => claims = c)]);
    firstPage = ""; await settingsDialog(); loadStage(); load(); poll();
  }
  $("#setNote").textContent = !r.ok ? j.error : j.favs || j.claims ? `Yüklendi: istek listene ${j.favs}, aldıklarına ${j.claims} oyun eklendi.` : "Dosyadaki oyunların hepsi zaten listende.";
}
document.addEventListener("change", async e => {
  if (e.target.id === "restoreFile" && e.target.files[0]) return restoreLists(e.target.files[0]).catch(() => $("#setNote").textContent = "Dosya yüklenemedi. Yeniden dene.").finally(() => e.target.value = "");
  const key = e.target.dataset?.set;
  if (!key) return;
  try {
    settings = await api("/api/settings", { method: "POST", body: JSON.stringify({ [key]: key === "remind" ? +e.target.value : e.target.checked }) });
    $("#setNote").textContent = "Kaydedildi.";
    if (key === "small") { firstPage = ""; loadStage(); load(); poll(); }
    else if (state.view === "takvim") load();
  } catch { await settingsDialog(); $("#setNote").textContent = "Kaydedilemedi. Yeniden dene."; }
});

// ---------------------------------------------------------------- durum
let polling, genres;
async function poll() {
  try {
    status = await api("/api/status");
    if (rate !== status.rate) { rate = status.rate; drawControls(); }
    const busy = status.busy.length > 0, errors = Object.keys(status.errors), b = $("#refresh");
    b.className = "refresh" + (busy ? " busy" : errors.length ? " warn" : "");
    $("span", b).textContent = busy ? "Taranıyor" : "Yenile";
    b.title = (status.updated ? "Son tarama " + new Date(status.updated * 1000).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }) : "")
      + (errors.length ? `. Yanıt vermeyen kaynak: ${errors.join(", ")}` : "");
    drawAccount();
    $("#ver").hidden = false;
    drawVersion();
    $("#update").hidden = !status.update;
    if (!status.update) $("#update").disabled = false;
    if (!$("#update").disabled) $("#update").textContent = `Güncelle (${status.update})`;
    const n = { istek: status.wish || "", hepsi: status.total, bedava: status.free, ucretsiz: status.f2p || "", takvim: "", hediye: status.gifts || "", kutuphane: status.library || "", alinan: status.claims || "" };
    for (const k in n) $(`[data-view=${k}] b`).textContent = n[k] === "" ? "" : nf.format(n[k]);
    if (genres !== (genres = status.genres.join())) $("#genres").innerHTML = '<button data-v="">Hepsi</button>' + status.genres.map(x => `<button data-v="${esc(x)}">${esc(x)}</button>`).join("");
    drawControls();
    const stamp = status.updated + "|" + status.rev + "|" + (status.account?.synced || "") + "|" + (status.epic?.on ? status.epic.count : "");
    if (stamp !== lastUpdate) {
      const first = lastUpdate === null;
      lastUpdate = stamp;
      loadStage();
      if (first || scrollY < 700) load();     // aşağıda gezinirken liste altından kaymasın
    }
  } catch { lastUpdate = null; $("#refresh").className = "refresh warn"; $("#refresh span").textContent = "Bağlantı yok"; }
  clearTimeout(polling);
  polling = setTimeout(poll, ["checking", "downloading", "installing"].includes(status?.updateState) ? 1200 : status?.busy.length ? 3000 : document.documentElement.classList.contains("app") && !status?.account ? 5000 : 20000);
}

function drawVersion() {
  const s = status.updateState, at = status.updateChecked && new Date(status.updateChecked * 1000).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  $("#installing").hidden = s !== "installing";
  $("#installing").textContent = s === "installing" ? `Yeni sürüm (${status.update}) kuruluyor. Ganimet birazdan kendiliğinden yeniden açılacak.` : "";
  const text = s === "installing" ? "Kuruluyor…" : status.update ? `${status.update} kurulmaya hazır` : { checking: "Denetleniyor…", downloading: "Yeni sürüm indiriliyor…",
    current: `Güncel, son denetim ${at}`, error: "Denetlenemedi, yeniden dene" }[s] || "";
  $("#check b").textContent = "Sürüm " + status.version;
  if ($("#check small").textContent !== text) $("#check small").textContent = text;
  $("#check").className = status.update ? "new" : s || "";
  $("#check").title = [`Sürüm ${status.version}`, text, "Denetlemek için tıkla"].filter(Boolean).join(". ");
}

// ---------------------------------------------------------------- hesap
function drawAccount() {
  const a = status.account, b = $("#account");
  b.innerHTML = a?.name ? `${a.avatar ? `<img src="${link(a.avatar)}" alt="">` : ""}<span>${esc(a.name)}</span>` : "Steam’i bağla";
  b.setAttribute("aria-label", a?.name ? `Steam hesabı: ${a.name}` : "Steam hesabını bağla");
  $("#ownedBox").hidden = !status.anyOwned;
}
function epicBox() {
  const e = status?.epic;
  return `<h3>Epic Games</h3>` + (e ? `<label class="opt"><span><b>Epic kütüphanemi işaretle</b><small>${nf.format(e.count)} oyun ve ek paket bulundu${e.on && e.listed ? `, ${nf.format(e.listed)} tanesi şu an Ganimet’te görünüyor` : ""}.</small></span><input type="checkbox" role="switch" id="epicOn" ${e.on ? "checked" : ""}></label>
    <p class="note">Liste, bu bilgisayardaki Epic Games Launcher’dan okunur. Şifren istenmez, hiçbir yere bir şey gönderilmez.</p>`
  : `<p class="note">Epic Games Launcher’ı bu bilgisayara kur, giriş yap ve Kütüphane sayfasını aç. Ganimet oyunlarını kendiliğinden bulur, şifreni istemez.</p>`);
}
function accountDialog(note = "") {
  const a = status?.account, d = $("#acc");
  const warn = note || a?.problem;
  d.innerHTML = X + '<div class="dbody">' + (a?.name ? `
    <div class="who">${a.avatar ? `<img src="${link(a.avatar)}" alt="">` : ""}<div><h2 id="aTitle">${esc(a.name)}</h2><span class="note">Steam hesabın bağlı</span></div></div>
    <div class="stats"><div><b>${nf.format(a.wishlist)}</b>istek listende</div><div><b>${nf.format(a.deals)}</b>şu an indirimde</div><div><b>${a.hasKey ? nf.format(a.owned) : "–"}</b>sahip olduğun</div></div>
    ${warn ? `<p class="mid" role="alert">${esc(warn)}</p>` : ""}
    <details ${warn || !a.hasKey ? "open" : ""}><summary>Sahip olduğum oyunları da işaretle</summary>
      <p class="note">Steam kütüphaneyi yalnızca kişisel bir API anahtarıyla gösterir. Anahtarını <a href="https://steamcommunity.com/dev/apikey" target="_blank" rel="noopener noreferrer">Steam’in anahtar sayfasından</a> ücretsiz al. Bu bilgisayarda şifreli saklanır ve yalnızca Steam’e gönderilir.</p>
      <form id="keyForm"><label for="key">Steam API anahtarı</label><div class="field"><input id="key" type="password" autocomplete="off" spellcheck="false" placeholder="${a.hasKey ? "Kayıtlı. Değiştirmek için yenisini yaz" : "32 karakter"}"><button class="cta">Kaydet</button></div></form>
      ${a.hasKey ? '<button class="link" data-acc="nokey">Kayıtlı anahtarı sil</button>' : ""}</details>
    <div class="row"><button class="ghost" data-acc="sync">Yeniden eşitle</button><button class="ghost" data-acc="logout">Steam bağlantısını kes</button></div>`
  : `<h2 id="aTitle">Steam hesabını bağla</h2>
    <p>İstek listendeki oyunların Steam, Epic, GOG ve diğer mağazalardaki indirimlerini tek yerde gör.</p>
    <p class="note">Girişi Steam’in kendi sayfasında yaparsın. Şifren Ganimet’e gelmez, yalnızca Steam kimlik numaran gelir.</p>
    ${warn ? `<p class="mid" role="alert">${esc(warn)}</p>` : ""}
    <div class="row"><a class="cta" href="/auth/steam">Steam ile giriş yap</a></div>`) + epicBox() + "</div>";
  if (!d.open) d.showModal();
}
async function accountAction(path, body) {
  let r, j;
  try { r = await fetch("/api/account/" + path, { method: "POST", body }); j = await r.json(); }
  catch { return accountDialog("Ganimet yanıt vermedi. Yeniden dene."); }
  if (!r.ok) return accountDialog(j.error);
  $("#acc").close();
  if (path === "logout") { state.hideowned = $("#hideowned").checked = false; }
  setTimeout(poll, 300);
}
$("#acc").addEventListener("change", async e => {
  if (e.target.id !== "epicOn") return;
  const on = e.target.checked;
  try { await api("/api/settings", { method: "POST", body: JSON.stringify({ epic: on }) }); }
  catch { e.target.checked = !on; return snack("Ayar kaydedilemedi. Yeniden dene."); }
  await poll();
  if ($("#acc").open) { accountDialog(); $("#epicOn")?.focus(); }
});
document.addEventListener("submit", e => {
  if (e.target.id !== "keyForm") return;
  e.preventDefault();
  const v = $("#key").value.trim();
  v ? accountAction("key", v) : accountDialog("Önce anahtarı yapıştır.");
});

// ---------------------------------------------------------------- olaylar
document.addEventListener("click", e => {
  const t = e.target.closest("button");
  if (e.target.tagName === "DIALOG") return e.target.close();
  if (!e.target.closest(".drop")) drop();
  if (!t) return;
  const d = t.dataset;
  if (d.fav) {
    const g = known.get(d.fav);
    sendHearts(isFav(g) ? "remove" : "add", [{ id: g.id, title: g.title, appid: g.appid }]).then(() => {
      $$("[data-fav]").forEach(b => b.setAttribute("aria-pressed", isFav(known.get(b.dataset.fav))));
      drawTarget();
      firstPage = "";       // kalp durumu değişti, liste yeniden çizilebilsin
      if (state.view === "istek") load();
      poll();
    }).catch(() => snack("Kaydedilemedi. Yeniden dene."));
  } else if (d.unfav) sendHearts("remove", [{ id: d.unfav, title: "", appid: favs[d.unfav]?.appid }]).then(() => { load(); poll(); }).catch(() => snack("Kaydedilemedi. Yeniden dene."));
  else if (d.shot) showShot(+d.shot);
  else if ("save" in d) saveLists();
  else if ("restore" in d) $("#restoreFile").click();
  else if (d.claim) claim(d.claim);
  else if (d.unclaim) unclaim(d.unclaim);
  else if ("snack" in d) { $("#snack").hidden = true; if (d.snack) snackDo?.(); }
  else if ("lib" in d) { lib.store = d.lib; load().then(() => $(`[data-lib="${CSS.escape(lib.store)}"]`)?.focus()); }
  else if ("libmore" in d) { lib.max = Infinity; load(); }
  else if ("pick" in d) { const first = !lib.pick; choose(); drawPick(); $("#pick [data-pick]")?.focus({ preventScroll: true }); if (first) $("#pick").scrollIntoView({ block: "nearest" }); }
  else if ("unpick" in d) { lib.pick = null; lib.genre = ""; drawPick(); $("#suggest").focus(); }
  else if (d.play) play(d.play, d.from);
  else if ("accounts" in d) accountDialog();
  else if ("shops" in d) { const q = state.q; setView("hepsi"); state.q = $("#q").value = q; drawStage(); update(); }
  else if ("gift" in d) { giftKind = d.gift; load().then(() => $(`[data-gift="${giftKind}"]`)?.focus()); }
  else if ("cal" in d) { calStore = d.cal; load().then(() => $(`[data-cal="${CSS.escape(calStore)}"]`)?.focus()); }
  else if (t.id === "settings" || "settings" in d) settingsDialog();
  else if ("test" in d) api("/api/settings/test", { method: "POST" }).then(() => $("#setNote").textContent = "Gönderildi. Birkaç saniye içinde sağ altta görünmezse Windows’un bildirim ayarlarına bak.").catch(() => {});
  else if (d.open) detail(d.open);
  else if ("notarget" in d) saveTarget(null);
  else if ("close" in d) t.closest("dialog").close();
  else if (t.id === "account") accountDialog();
  else if (d.acc) d.acc === "nokey" ? accountAction("key", "") : accountAction(d.acc);
  else if (d.stage) { stage.forEach(g => g.on = g.id === d.stage); drawStage(); $(`[data-stage="${d.stage}"]`).focus({ preventScroll: true }); }
  else if (d.view) { setView(d.view); scrollTo(0, 0); drawStage(); update(); }
  else if (d.cur) { cur = localStorage.cur = d.cur; drawStage(); update(); }
  else if (d.store) { state.stores.has(d.store) ? state.stores.delete(d.store) : state.stores.add(d.store); update(); }
  else if (t.closest("[data-filter]")) { drop(); state[t.closest("[data-filter]").dataset.filter] = d.v; update(); }
  else if (t.id === "theme") { localStorage.theme = document.documentElement.dataset.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; paintWindow(); }
  else if (t.id === "refresh") api("/api/refresh", { method: "POST" }).then(() => setTimeout(poll, 400)).catch(() => {});
  else if (t.id === "update") {
    t.disabled = true;
    t.textContent = "Yeniden başlatılıyor…";
    api("/api/update", { method: "POST" }).catch(() => { t.disabled = false; });
  }
  else if (t.id === "check") api("/api/update/check", { method: "POST" }).then(poll).catch(() => {});
  else if (d.drop) drop(d.drop);
  else if (t.id === "clear") { state.stores.clear(); Object.assign(state, { pct: "", max: "", rating: "", genre: "", tr: "", q: "" }); $("#q").value = ""; drawStage(); update(); }
});
$("#detail").addEventListener("close", () => {
  $("#detail video")?.pause(); $("#detail video")?.remove();      // pencere kapanınca ses sürmesin
  const b = $(`.card [data-open="${open}"]`); b?.focus({ preventScroll: true }); });
$("#dlc").addEventListener("change", e => { state.dlc = e.target.checked; drawControls(); load(); });
$("#page").addEventListener("change", e => {
  if (e.target.id !== "pickGenre") return;
  lib.genre = e.target.value;
  if (!inPool().includes(lib.pick)) choose();
  drawPick(); $("#pickGenre").focus();
});
$("#page").addEventListener("change", e => { if (e.target.id === "libSort") { lib.sort = e.target.value; load().then(() => $("#libSort")?.focus()); } });
$("#hideowned").addEventListener("change", e => { state.hideowned = e.target.checked; drawControls(); load(); });
$("#sort").addEventListener("change", e => { state.sort = e.target.value; load(); });
let typing;
$("#q").addEventListener("input", e => { clearTimeout(typing); typing = setTimeout(() => { state.q = e.target.value.trim(); if (state.q && PAGES[state.view] && state.view !== "kutuphane") state.view = "hepsi"; drawStage(); update(); }, 350); });
document.addEventListener("keydown", e => {
  const box = e.key === "Escape" && $('[data-drop][aria-expanded="true"]');
  if (box) { drop(); box.focus(); }
  if ((e.ctrlKey && e.key.toLowerCase() === "f" || e.key === "k" && e.ctrlKey) && !$("dialog[open]")) { e.preventDefault(); $("#q").select(); }
  if (e.key === "/" && !/INPUT|SELECT/.test(document.activeElement.tagName) && !$("dialog[open]")) { e.preventDefault(); $("#q").focus(); }
});
let sizing;
addEventListener("resize", () => { clearTimeout(sizing); sizing = setTimeout(() => state.view === "takvim" && load(), 200); });
addEventListener("scroll", fill, { passive: true });
addEventListener("resize", fill);

// Masaüstü penceresi: başlık çubuğu temaya uysun, Steam girişi gerçek tarayıcıda açılsın.
function paintWindow() { window.pywebview?.api?.theme?.(document.documentElement.dataset.theme); }
addEventListener("pywebviewready", paintWindow);
document.addEventListener("click", e => {
  const a = e.target.closest('a[href="/auth/steam"]');
  if (!a || !window.pywebview?.api?.login) return;
  e.preventDefault();
  window.pywebview.api.login();
  $("#acc").close();
  setView("istek"); drawStage(); update();
  message("Tarayıcıda Steam girişini tamamla", "Girişi bitirince Ganimet kendiliğinden öne gelir.");
  clearTimeout(polling); polling = setTimeout(poll, 3000);
});

if (document.documentElement.classList.contains("app")) $(".logo").removeAttribute("href");

const back = location.hash;
if (back) history.replaceState(null, "", "/");
if (back === "#giris-tamam") state.view = "istek";
drawControls();
Promise.all([loadHearts(), api("/api/claims").then(c => claims = c)]).catch(() => {}).then(poll).then(() => { if (back === "#giris-olmadi") accountDialog("Steam girişi tamamlanmadı. Yeniden dene."); });
