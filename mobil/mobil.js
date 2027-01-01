// Telefona özgü arayüz: alt menü, geri tuşu, aşağı çekerek kapatma, ana ekrana ekleme. app.js'ten sonra çalışır.
(() => {
  const svg = d => `<svg viewBox="0 0 20 20" aria-hidden="true">${d}</svg>`;
  const icon = v => $(`#tabs [data-view=${v}] svg`).outerHTML;
  const root = document.documentElement, small = matchMedia("(max-width: 859px)");

  // ---------------------------------------------------------------- alt menü ve sayfa başlığı
  const dock = Object.assign(document.createElement("nav"), { className: "dock", ariaLabel: "Ana menü" });
  dock.innerHTML = [["hepsi", "Fırsatlar"], ["bedava", "Bedava"], ["takvim", "Takvim"], ["istek", "İstek listem"]]
    .map(([v, t]) => `<button data-view="${v}">${icon(v)}<span>${t}</span></button>`).join("") + `<button data-settings id="dockMenu">${svg('<path d="M3.500 6h13M3.500 10h13M3.500 14h13"/>')}<span>Menü</span></button>`;
  document.body.append(dock);
  $(".logo").addEventListener("click", e => { e.preventDefault(); go("hepsi"); });
  const head = Object.assign(document.createElement("h1"), { id: "viewTitle" });
  $(".layout").before(head);
  const TITLES = { bedava: "Bedava oyunlar", ucretsiz: "Hep ücretsiz oyunlar", istek: "İstek listem" }, MORE = ["ucretsiz", "hediye", "alinan"];
  const controls = drawControls;
  drawControls = () => {
    controls();
    head.textContent = TITLES[state.view] || ""; head.hidden = !head.textContent;
    $("#dockMenu").setAttribute("aria-pressed", MORE.includes(state.view));
    remember();
  };

  // ---------------------------------------------------------------- geri tuşu: önce açık pencereyi kapatır, sonra önceki sayfaya döner
  let moving = false;
  const go = v => { setView(v); scrollTo(0, 0); drawStage(); update(); };
  const sheet = () => $("dialog[open]") || $('.drop [aria-expanded="true"]');
  function remember() {
    if (moving || history.state?.view === state.view && !history.state.sheet) return;
    if (history.state?.sheet) history.replaceState({ view: state.view }, "");      // menüden sayfa seçildi: menünün yerine geçer
    else history.pushState({ view: state.view }, "");
  }
  const opened = () => { if (!history.state?.sheet) history.pushState({ view: state.view, sheet: true }, ""); };
  const closed = () => setTimeout(() => { if (history.state?.sheet && !sheet()) { moving = true; history.back(); } });
  const show = HTMLDialogElement.prototype.showModal;
  HTMLDialogElement.prototype.showModal = function () { show.call(this); opened(); };
  $$("dialog").forEach(d => d.addEventListener("close", closed));
  const panels = drop;
  drop = name => {
    const had = !!$('.drop [aria-expanded="true"]');
    panels(name);
    const has = !!$('.drop [aria-expanded="true"]');
    root.classList.toggle("sheet", has);
    if (has && !had) opened(); else if (had && !has) closed();
  };
  addEventListener("popstate", e => {
    if (moving) { moving = false; return remember(); }
    const box = sheet();
    if (box) return box.close ? box.close() : drop();
    moving = true;
    if (e.state?.view && e.state.view !== state.view) go(e.state.view);
    moving = false;
  });

  // ---------------------------------------------------------------- aşağı çekince kapanan pencereler
  let drag = null;
  document.addEventListener("touchstart", e => {
    const box = small.matches && e.touches.length === 1 && e.target.closest("dialog, .panel");
    drag = box && !box.scrollTop && !e.target.closest("video, .strip, input, select") ? { box, x: e.touches[0].clientX, y: e.touches[0].clientY, at: e.timeStamp, dy: 0 } : null;
  }, { passive: true });
  document.addEventListener("touchmove", e => {
    if (!drag) return;
    const dy = e.touches[0].clientY - drag.y, dx = e.touches[0].clientX - drag.x;
    if (!drag.on && (Math.abs(dx) > Math.abs(dy) || dy < 0 || drag.box.scrollTop)) return drag = null;
    if (!drag.on && dy < 8) return;
    drag.on = true; drag.dy = Math.max(0, dy);
    if (e.cancelable) e.preventDefault();
    drag.box.style.cssText = `transform: translateY(${drag.dy}px); transition: none; animation: none`;
  }, { passive: false });
  const release = e => {
    if (!drag?.on) return drag = null;
    const { box, dy, at } = drag, out = e.type === "touchend" && (dy > 130 || dy > 40 && dy / (e.timeStamp - at) > .6);
    drag = null;
    box.style.cssText = out ? "" : "transition: transform .2s; animation: none";
    if (out) box.close ? box.close() : drop();
    else setTimeout(() => { if (!drag) box.style.cssText = ""; }, 220);
  };
  document.addEventListener("touchend", release); document.addEventListener("touchcancel", release);

  // Vitrinde yana kaydırınca sıradaki bedava oyun gelir.
  let swipe = null;
  $("#stage").addEventListener("touchstart", e => { swipe = e.target.closest(".lead") ? [e.touches[0].clientX, e.touches[0].clientY] : null; }, { passive: true });
  $("#stage").addEventListener("touchend", e => {
    if (!swipe || stage.length < 2) return;
    const dx = e.changedTouches[0].clientX - swipe[0], dy = e.changedTouches[0].clientY - swipe[1];
    if (Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
    const i = stage.findIndex(g => g.on), n = (i + (dx < 0 ? 1 : -1) + stage.length) % stage.length;
    stage.forEach((g, k) => g.on = k === n); drawStage();
  }, { passive: true });
  document.addEventListener("pointerdown", e => { const b = e.target.closest("[data-open]"); if (b) ganimet.prefetch(b.dataset.open); }, { passive: true });

  // ---------------------------------------------------------------- menü: öbür sayfalar ve ayarlar
  let installer = null;
  const installed = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) || navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
  addEventListener("beforeinstallprompt", e => { e.preventDefault(); installer = e; if ($("#set").open) phoneMenu(); });
  const age = () => {
    if (!ganimet.at) return "Fiyatlar henüz indirilmedi";
    const d = new Date(ganimet.at * 1000), today = d.toDateString() === new Date().toDateString();
    return `Fiyatlar: ${d.toLocaleString("tr-TR", { ...(today ? {} : { day: "numeric", month: "long" }), hour: "2-digit", minute: "2-digit" })}${ganimet.offline ? " (bağlantı yok)" : ""}`;
  };
  window.phoneMenu = () => {
    const d = $("#set"), count = v => $(`#tabs [data-view=${v}] b`).textContent;
    const page = (v, t, s) => `<button data-page="${v}" aria-pressed="${state.view === v}">${icon(v)}<span><b>${t}</b><small>${s}</small></span><em>${count(v)}</em></button>`;
    d.innerHTML = `${X}<div class="dbody menu"><h2 id="sTitle">Menü</h2>
      <div class="pages">${page("ucretsiz", "Hep ücretsiz", "Her zaman bedava oynanan oyunlar")}${page("hediye", "Hediyeler ve kodlar", "Anahtarlar, oyun içi hediyeler, kampanyalar")}${page("alinan", "Aldıklarım", "Bedava alıp hesabına eklediklerin")}</div>
      ${installed ? "" : `<div class="install"><img src="./simge-192.png" alt="" width="48" height="48"><div><b>Ganimet’i ana ekranına ekle</b><small>${installer ? "Kendi simgesiyle, tam ekran açılır."
        : apple ? "Safari’de Paylaş düğmesine, sonra “Ana Ekrana Ekle”ye dokun." : "Tarayıcının menüsünden “Ana ekrana ekle” ya da “Uygulamayı yükle”yi seç."}</small></div>${installer ? '<button class="cta" id="install">Ekle</button>' : ""}</div>`}
      <h3>Görünüm</h3>
      <div class="opt"><span><b>Para birimi</b><small>TL tutarları güncel kurla yaklaşık hesaplanır.</small></span><div class="seg"><button data-cur="USD" aria-pressed="${cur === "USD"}">USD</button><button data-cur="TRY" aria-pressed="${cur === "TRY"}">TL</button></div></div>
      <label class="opt"><span><b>Koyu tema</b></span><input type="checkbox" role="switch" id="dark" ${root.dataset.theme === "dark" ? "checked" : ""}></label>
      <label class="opt"><span><b>Küçük mağazaları da göster</b><small>itch.io, IndieGala ve anahtar dağıtan sitelerin bedavaları. Çoğu az bilinen oyunlar.</small></span><input type="checkbox" role="switch" data-set="small" ${settings?.small ? "checked" : ""}></label>
      <h3>Listelerin</h3>
      <div class="opt files"><span><b>Başka cihaza taşı</b><small>İstek listen ve aldıkların yalnızca bu cihazda durur. Bilgisayardaki Ganimet’te Ayarlar’dan kaydettiğin dosyayı da buraya yükleyebilirsin.</small></span>
        <div class="row"><button class="ghost" data-save>Dosyaya kaydet</button><button class="ghost" data-restore>Dosyadan yükle</button></div></div>
      <input type="file" id="restoreFile" accept=".json,application/json" hidden>
      <p class="note" id="setNote" role="status"></p>
      <p class="note">${age()}. Saatte bir yenilenir.</p></div>`;
    if (!d.open) d.showModal();
  };
  $("#set").addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (b?.dataset.page) { e.stopPropagation(); go(b.dataset.page); $("#set").close(); }
    else if (b?.id === "install") { installer.prompt(); if ((await installer.userChoice).outcome === "accepted") { installer = null; $("#set").close(); } }
  });
  const paint = () => $('meta[name="theme-color"]').content = getComputedStyle(root).getPropertyValue("--bg").trim();
  document.addEventListener("change", e => { if (e.target.id === "dark") { localStorage.theme = root.dataset.theme = e.target.checked ? "dark" : "light"; } });
  new MutationObserver(paint).observe(root, { attributeFilter: ["data-theme"] }); paint();

  // ---------------------------------------------------------------- açılış
  const first = location.hash.slice(1);
  history.replaceState({ view: "hepsi" }, "", "./");
  if (["bedava", "takvim", "istek", "ucretsiz", "hediye", "alinan"].includes(first)) setView(first);
  drawControls();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
  addEventListener("online", () => poll());
  addEventListener("hashchange", () => { const v = location.hash.slice(1); if (v in TITLES || PAGES[v]) { history.replaceState(history.state, "", "./"); go(v); } });
  navigator.storage?.persist?.().catch(() => {});      // telefon yer açarken istek listesi silinmesin
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("./sw.js").catch(() => {});
})();
