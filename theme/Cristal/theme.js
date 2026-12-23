// Cristal — tema de Spicetify: Spotify en cristal, centrado en la música.
// https://github.com/munueraaaa/spicetify-cristal
//
//  · Portada de la canción difuminada detrás de toda la app.
//  · Inicio solo con música (fuera podcasts, audiolibros, relleno y promos).
//  · Barra de título propia (KDE Plasma): texto, minimizar / maximizar / cerrar,
//    doble clic para maximizar, arrastrar para mover y bordes para redimensionar.

// Texto de la barra de título. Cámbialo por el tuyo.
const CRISTAL_TITLE = "follow the m3tk0d";
// Lo rellena install.sh si instalas la barra de título (servicio local de ventana).
const CRISTAL_WINDOW_TOKEN = "__CRISTAL_TOKEN__";
const CRISTAL_WINDOW_PORT = 47811;

(function cristal() {
  if (!(window.Spicetify && Spicetify.Player && Spicetify.Platform && document.querySelector(".Root__top-container"))) {
    setTimeout(cristal, 300);
    return;
  }

  // ── Fondo con la portada actual ──
  let bg = document.getElementById("cristal-bg");
  if (!bg) {
    bg = document.createElement("div");
    bg.id = "cristal-bg";
    document.body.prepend(bg);
  }
  const toUrl = (u) => (!u ? "" : u.startsWith("spotify:image:") ? "https://i.scdn.co/image/" + u.slice(14) : u);
  const cssNum = (name, def) => {
    const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(name));
    return Number.isFinite(v) ? v : def;
  };
  let last = "";
  function updateCover() {
    const m = (Spicetify.Player.data && Spicetify.Player.data.item && Spicetify.Player.data.item.metadata) || {};
    const url = toUrl(m.image_large_url || m.image_url || m.image_xlarge_url || m.image_small_url);
    if (!url || url === last) return;
    last = url;
    const img = new Image();
    img.onload = () => {
      // canvas pequeño + desenfoque una sola vez; el navegador lo estira suave
      const S = 160;
      const cv = document.createElement("canvas");
      cv.width = S; cv.height = S;
      const ctx = cv.getContext("2d");
      const blur = cssNum("--cristal-blur", 70) * S / 1000;   // escala el radio al canvas
      const dim = cssNum("--cristal-dim", 0.55);
      ctx.filter = `blur(${blur}px) saturate(1.5) brightness(${dim})`;
      const pad = S * 0.15;                                    // margen para que el borde no se aclare
      ctx.drawImage(img, -pad, -pad, S + 2 * pad, S + 2 * pad);
      bg.appendChild(cv);
      requestAnimationFrame(() => requestAnimationFrame(() => cv.classList.add("on")));
      setTimeout(() => { [...bg.querySelectorAll("canvas")].slice(0, -1).forEach((o) => o.remove()); }, 800);
    };
    img.src = url;
  }
  Spicetify.Player.addEventListener("songchange", updateCover);
  // al arrancar los datos del reproductor pueden tardar: unos reintentos y listo
  // (antes: un setInterval cada 3 s para siempre)
  let tries = 0;
  (function firstCover() { updateCover(); if (!last && ++tries < 20) setTimeout(firstCover, 500); })();

  // ── Marco de la ventana (bordes definidos) ──
  if (!document.getElementById("cristal-frame")) {
    const fr = document.createElement("div");
    fr.id = "cristal-frame";
    document.body.appendChild(fr);
  }

  // ── Barra de título propia ──
  // Spotify en Linux pone "Spotify Free/Premium" en la barra de la ventana y no
  // se puede cambiar. install.sh quita la barra de KWin solo para Spotify y aquí
  // se dibuja una nueva. Los botones hablan con un servicio local (127.0.0.1)
  // que pide a KWin minimizar / maximizar / cerrar / mover.
  const titlebarOn = !CRISTAL_WINDOW_TOKEN.startsWith("__");
  const WIN = `http://127.0.0.1:${CRISTAL_WINDOW_PORT}/${CRISTAL_WINDOW_TOKEN}/`;
  // fetch() a localhost lo bloquea Spotify; una petición de imagen sí llega.
  const win = (a) => { const i = new Image(); i.src = WIN + a + "?" + Date.now(); };
  const svg = (d) => `<svg viewBox="0 0 10 10" width="8" height="8"><path d="${d}" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round"/></svg>`;

  // Arrastrar = mover (solo tras desplazar el ratón unos píxeles, para no
  // romper el doble clic), doble clic = maximizar / restaurar.
  const INTERACTIVE = "button, a, input, textarea, select, img, svg, [role=button], [role=search], [role=link], [role=checkbox], [contenteditable], form, [tabindex]:not([tabindex='-1'])";
  let dragStart = null;
  function windowZone(el, isEmpty) {
    if (!titlebarOn || !el || el.dataset.cristalZone) return;
    el.dataset.cristalZone = "1";
    el.addEventListener("mousedown", (e) => {
      if (e.button === 0 && e.detail === 1 && isEmpty(e.target)) dragStart = [e.screenX, e.screenY];
    });
    el.addEventListener("dblclick", (e) => {
      if (!isEmpty(e.target)) return;
      dragStart = null;
      e.preventDefault();
      win("max");
    });
  }
  const navEmpty = (t) => !t.closest(INTERACTIVE) && !t.closest(".main-globalNav-searchContainer, .main-globalNav-contentRight > *");

  if (titlebarOn) {
    // Mientras se redimensiona, el contenido de los paneles se congela a su tamaño
    // actual (contain: strict): Spotify no recoloca cientos de tarjetas en cada
    // paso y el borde sigue al ratón con fluidez. Al soltar se recoloca una vez.
    // Solo la vista principal (es la que cuesta). Biblioteca, panel derecho y
    // reproductor siguen vivos para que nada se corte. Medido: artista y
    // canciones que te gustan ~80 tamaños pintados por gesto (antes ~43).
    // Inicio se queda en ~30: Chromium invalida todas las fuentes ("Fonts
    // changed") en cada cambio real de tamaño de la ventana y Inicio tiene
    // mucho texto; eso pasa dentro de Spotify y el tema no lo puede evitar.
    const FREEZE = [".main-view-container__scroll-node > div:first-child"];
    let frozen = [];
    function freeze() {
      unfreeze();
      for (const el of document.querySelectorAll(FREEZE.join(","))) {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        frozen.push([el, el.style.cssText]);
        el.style.setProperty("width", r.width + "px", "important");
        el.style.setProperty("height", r.height + "px", "important");
        el.style.setProperty("max-width", r.width + "px", "important");
        el.style.setProperty("min-width", r.width + "px", "important"); // si no, el flex lo encoge y recoloca
        el.style.setProperty("flex", "none", "important");
        el.style.setProperty("contain", "strict", "important");
        // Spotify usa container queries / unidades cq* contra .Root__main-view
        // (contenedor "main-view-grid-area"). Si la caja congelada es ese mismo
        // contenedor, con el mismo tamaño, nada cambia al empezar y deja de
        // reevaluarse todo en cada paso del gesto.
        el.style.setProperty("container", "main-view-grid-area / size", "important");
      }
      document.documentElement.classList.add("cristal-resizing");
    }
    function unfreeze() {
      for (const [el, css] of frozen) el.style.cssText = css;
      frozen = [];
      document.documentElement.classList.remove("cristal-resizing");
    }

    // mover / redimensionar: KWin sigue al cursor hasta que se suelta el ratón
    let session = false;
    const startSession = (a) => { session = true; if (a.startsWith("resize")) freeze(); win(a); };
    const endSession = () => { if (session) { session = false; win("end"); unfreeze(); } };
    window.addEventListener("mousemove", (e) => {
      // con el gesto nativo KWin se queda el ratón y puede no llegar "mouseup":
      // el primer movimiento sin botón pulsado también cierra la sesión
      if (session && !(e.buttons & 1)) endSession();
      if (!dragStart || !(e.buttons & 1)) { dragStart = null; return; }
      if (Math.abs(e.screenX - dragStart[0]) + Math.abs(e.screenY - dragStart[1]) > 5) {
        dragStart = null;
        startSession("move");
      }
    }, true);
    window.addEventListener("mouseup", () => { dragStart = null; endSession(); }, true);
    window.addEventListener("blur", endSession);
    window.addEventListener("pointercancel", endSession, true);
    document.addEventListener("mouseleave", (e) => { if (session && !(e.buttons & 1)) endSession(); });

    // bordes y esquinas para redimensionar (la ventana no tiene marco de KWin)
    if (!document.getElementById("cristal-resize")) {
      const rz = document.createElement("div");
      rz.id = "cristal-resize";
      for (const edge of ["n", "s", "e", "w", "ne", "nw", "se", "sw"]) {
        const h = document.createElement("div");
        h.className = "cr-" + edge;
        h.addEventListener("mousedown", (e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          e.stopPropagation();
          startSession("resize-" + edge);
        });
        h.addEventListener("dblclick", (e) => { e.preventDefault(); e.stopPropagation(); });
        rz.appendChild(h);
      }
      document.body.appendChild(rz);
    }

    if (!document.getElementById("cristal-titlebar")) {
      const bar = document.createElement("div");
      bar.id = "cristal-titlebar";
      bar.innerHTML =
        `<div class="ct-left"></div>` + // ahí queda el botón "···" nativo de Spotify
        `<div class="ct-title"><span></span></div>` +
        `<div class="ct-btns">` +
        `<button data-a="min" title="Minimizar" aria-label="Minimizar">${svg("M2 5h6")}</button>` +
        `<button data-a="max" title="Maximizar" aria-label="Maximizar">${svg("M2 2h6v6H2z")}</button>` +
        `<button data-a="close" title="Cerrar" aria-label="Cerrar">${svg("M2 2l6 6M8 2l-6 6")}</button>` +
        `</div>`;
      bar.querySelector(".ct-title span").textContent = CRISTAL_TITLE;
      bar.querySelectorAll("button").forEach((b) => {
        b.addEventListener("mousedown", (e) => e.stopPropagation());
        b.addEventListener("click", () => win(b.dataset.a));
      });
      windowZone(bar, (t) => !t.closest("button"));
      document.body.appendChild(bar);
      document.documentElement.classList.add("cristal-has-titlebar");
    }
    windowZone(document.querySelector(".Root__globalNav"), navEmpty);
  }

  // ── Inicio: solo música ──
  // Inicio carga directamente el feed «Música» (/home?facet=music-chip) en vez
  // de pintar «Todo» y pulsar el filtro después (doble render y salto de
  // contenido). Las estanterías se clasifican en el MutationObserver, que corre
  // antes del siguiente fotograma: lo que sobra nunca llega a pintarse.
  const H = Spicetify.Platform.History;
  const MUSIC_HOME = "/home?facet=music-chip";
  const isHome = (loc) => loc.pathname === "/" || loc.pathname === "/home";
  function homeToMusic(loc) {
    if (loc.pathname === "/" || (loc.pathname === "/home" && !/facet=/.test(loc.search || ""))) H.replace(MUSIC_HOME);
  }
  H.listen(homeToMusic);
  homeToMusic(H.location);

  const HIDE_CHIPS = /^(podcasts?|audiobooks?|audiolibros?|podcasts y programas)$/i;
  // «Novedades» (la ruta de Inicio) en modo LISTA BLANCA: novedades de tus
  // artistas, tus artistas favoritos y lo escuchado hace poco. Tus playlists y
  // los accesos rápidos no salen aquí: están en la biblioteca, que es la
  // pantalla principal. Todo lo demás (recomendaciones, éxitos, moods,
  // "Made For", lo que Spotify añada mañana) se oculta sin conocer su nombre.
  const KEEP_SHELVES = new RegExp([
    "new releases", "novedades", "nuevos lanzamientos", "lanzamientos para ti",
    "your favorite artists", "tus artistas favoritos",
    "recently played", "escuchado recientemente", "reproducido recientemente",
    "jump back in", "vuelve a escuchar",
  ].join("|"), "i");
  const AD = "[data-testid=home-ads-container], [data-testid=embedded-ad], [data-testid=ad-companion-card], [data-testid*=sponsored], [data-testid=concert-promo]";
  const PROMO = AD + ", [data-testid=big-card-toggle-preview-button]";

  const stats = { observer: 0, ms: 0 };
  window.__cristal = { stats }; // para depurar: coste acumulado del tema

  function classifySection(sec) {
    if (sec.dataset.testid === "home-page") return;
    let hide = !!sec.querySelector(AD); // anuncios: en cualquier página
    if (!hide && isHome(H.location)) {
      const title = (sec.getAttribute("aria-label") || "") + " " + (sec.querySelector("h2")?.textContent || "");
      hide = !KEEP_SHELVES.test(title.trim()) || !!sec.querySelector(PROMO);
    }
    if (hide !== sec.classList.contains("cristal-hidden")) sec.classList.toggle("cristal-hidden", hide);
  }
  function classifyChip(c) {
    if (HIDE_CHIPS.test(c.textContent.trim())) c.classList.add("cristal-hidden");
  }
  const SECTION = ".Root__main-view section, .main-nowPlayingView-section";
  const CHIP = ".Root__main-view [role=checkbox]";
  function fullPass() {
    document.querySelectorAll(SECTION).forEach(classifySection);
    document.querySelectorAll(CHIP).forEach(classifyChip);
  }

  let nav = null;
  new MutationObserver((muts) => {
    const t0 = performance.now();
    const secs = new Set();
    for (const m of muts) {
      const t = m.target.nodeType === 1 ? m.target : m.target.parentElement;
      const host = t && t.closest(SECTION);
      if (host) secs.add(host);
      for (const nd of m.addedNodes) {
        if (nd.nodeType !== 1) continue;
        if (nd.matches(SECTION)) secs.add(nd);
        else if (nd.firstElementChild) nd.querySelectorAll(SECTION).forEach((x) => secs.add(x));
        if (nd.matches(CHIP)) classifyChip(nd);
        else if (nd.firstElementChild) nd.querySelectorAll(CHIP).forEach(classifyChip);
      }
    }
    secs.forEach(classifySection);
    // React puede recrear la barra superior: volver a engancharle doble clic/arrastre
    if (!document.getElementById("cristal-news")) ensureNewsButton?.();
    if (titlebarOn && (!nav || !nav.isConnected)) {
      nav = document.querySelector(".Root__globalNav");
      windowZone(nav, navEmpty);
    }
    stats.observer++;
    stats.ms += performance.now() - t0;
  }).observe(document.body, { childList: true, subtree: true });
  H.listen(() => requestAnimationFrame(fullPass)); // al cambiar de página, repasar lo visible
  fullPass();

  // ── Pantalla principal: tu biblioteca ──
  // Al abrir Spotify y al pulsar la casa se despliega la biblioteca a pantalla
  // completa (el modo "expandido" de Spotify). Al elegir algo, Spotify la
  // recoge solo y lo abre. Las novedades van en su propio botón, junto a la casa.
  const html = document.documentElement;
  const libraryOpen = () => html.hasAttribute("data-cinema-library-postenter") || html.hasAttribute("data-cinema-library-duringenter");
  const EXPAND = /^(expand|expandir|ampliar|abrir) (your library|tu biblioteca)/i;
  const OPEN_SIDEBAR = /^(open|abrir) (your library|tu biblioteca)$/i;
  const navButton = (rx) => [...document.querySelectorAll(".Root__nav-bar button[aria-label], .Root__nav-bar [role=button][aria-label]")]
    .find((b) => rx.test(b.getAttribute("aria-label").trim()));
  function openLibrary() {
    if (libraryOpen()) return true;
    const exp = navButton(EXPAND);
    if (exp) { exp.click(); return true; }
    const side = navButton(OPEN_SIDEBAR); // barra lateral recogida a iconos: primero abrirla
    if (side) { side.click(); setTimeout(() => navButton(EXPAND)?.click(), 250); return true; }
    return false;
  }
  const HOME_BTN = ".Root__globalNav [aria-label=Home], .Root__globalNav [aria-label=Inicio]";
  window.addEventListener("click", (e) => {
    if (!e.target.closest || !e.target.closest(HOME_BTN)) return;
    if (openLibrary()) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  // al arrancar, en cuanto la biblioteca está montada
  (function startOnLibrary(tries) {
    if (openLibrary() || tries > 60) return;
    setTimeout(() => startOnLibrary(tries + 1), 250);
  })(0);

  const NEWS_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" class="e-10451-icon" style="--encore-icon-height: var(--encore-graphic-size-decorative-base); --encore-icon-width: var(--encore-graphic-size-decorative-base);" fill="currentColor"><path d="M10 2.5l1.7 5.1 5.1 1.7-5.1 1.7L10 16.1l-1.7-5.1-5.1-1.7 5.1-1.7zM18 13l.9 2.6 2.6.9-2.6.9L18 20l-.9-2.6-2.6-.9 2.6-.9z"/></svg>';
  function ensureNewsButton() {
    const home = document.querySelector(HOME_BTN);
    if (!home || document.getElementById("cristal-news")) return;
    const b = home.cloneNode(false);
    b.id = "cristal-news";
    b.classList.remove("main-globalNav-navLinkActive");
    b.setAttribute("aria-label", "Novedades de tus artistas"); // ("Novedades" a secas es la campana de Spotify, que el tema oculta)
    b.title = "Novedades";
    b.innerHTML = '<span aria-hidden="true" class="e-10451-button__icon-wrapper">' + NEWS_ICON + "</span>";
    b.addEventListener("click", (e) => {
      e.preventDefault(); e.stopPropagation();
      if (libraryOpen()) navButton(/^(minimize|minimizar|reducir|cerrar|collapse) (your library|tu biblioteca)/i)?.click();
      H.push(MUSIC_HOME);
    });
    home.after(b);
    markNews();
  }
  function markNews() {
    const b = document.getElementById("cristal-news");
    if (b) b.classList.toggle("main-globalNav-navLinkActive", isHome(H.location) && !libraryOpen());
  }
  H.listen(markNews);
  new MutationObserver(markNews).observe(html, { attributes: true, attributeFilter: ["data-cinema-library-postenter", "data-cinema-library-postexit"] });
  ensureNewsButton();
})();
