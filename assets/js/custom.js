// Theme and settings panel, the navbar and segmented-control lenses, post reading aids (TOC, callouts,
// heading links, Mermaid, code blocks, images), search, the archive heatmap and the newsletter calendar.
// Loaded through `site-js` in _config.yml, after beautifuljekyll.js.

(function () {
  "use strict";

  const root = document.documentElement;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* --- Icons: the sprite next to this script's folder (assets/img/icons.svg) -- */

  const ICON_SPRITE = (function () {
    const src = document.currentScript && document.currentScript.src;
    return src ? src.replace(/js\/custom\.js.*$/, "img/icons.svg") : "/assets/img/icons.svg";
  })();
  function icon(name, cls) {
    return '<svg class="icon' + (cls ? " " + cls : "") + '" aria-hidden="true" focusable="false"><use href="' +
      ICON_SPRITE + "#" + name + '"></use></svg>';
  }

  /* --- Theme: system, light or dark (chosen in the settings panel) ---------- */

  const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

  function syncNavbarClass() {
    const nav = document.querySelector(".navbar");
    if (!nav) return;
    const dark = root.getAttribute("data-theme") === "dark";
    nav.classList.toggle("navbar-dark", dark);
    nav.classList.toggle("navbar-light", !dark);
  }
  // head.html applied the stored choice before first paint; "system" is no stored choice at all
  function themeChoice() {
    const t = read("theme");
    return t === "light" || t === "dark" ? t : "system";
  }
  function applyTheme(choice) {
    const theme = choice === "system" ? (systemDark.matches ? "dark" : "light") : choice;
    root.setAttribute("data-theme", theme);
    syncNavbarClass();
  }

  function initTheme() {
    // beautifuljekyll.js sets the navbar class after a 10ms timeout; run after it
    setTimeout(syncNavbarClass, 20);
    // follow the system while the page is open, unless a theme was picked
    systemDark.addEventListener("change", function () {
      if (themeChoice() === "system") applyTheme("system");
    });
  }

  /* --- Search palette: shortcuts, keyboard nav, backdrop close ------------ */

  function initSearchPalette() {
    const overlay = document.getElementById("beautifuljekyll-search-overlay");
    const input = document.getElementById("nav-search-input");
    const results = document.getElementById("search-results-container");
    const openLink = document.getElementById("nav-search-link");
    const exit = document.getElementById("nav-search-exit");
    if (!overlay || !input || !results) return;
    let active = -1;

    function isOpen() { return overlay.style.display === "block"; }
    function links() { return Array.prototype.slice.call(results.querySelectorAll("a")); }
    function setActive(i) {
      const all = links();
      if (!all.length) { active = -1; return; }
      active = (i + all.length) % all.length;
      all.forEach(function (a, n) { a.classList.toggle("is-active", n === active); });
      all[active].scrollIntoView({ block: "nearest" });
    }

    // Ctrl/Cmd+K or "/" opens search from anywhere
    document.addEventListener("keydown", function (e) {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (e.key === "/" && !typing)) {
        if (!openLink || isOpen()) return;
        e.preventDefault();
        openLink.click();
      }
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); setActive(active + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); setActive(active - 1); }
      else if (e.key === "Enter") {
        const all = links();
        const target = all[active] || all[0];
        if (target) { e.preventDefault(); target.click(); }
      }
    });
    // New results: start with the first one highlighted
    new MutationObserver(function () { active = -1; if (links().length) setActive(0); })
      .observe(results, { childList: true });

    overlay.addEventListener("click", function (e) {
      if (e.target === overlay && exit) exit.click();
    });

    // In-page buttons (e.g. on the 404 page) that open the palette
    document.querySelectorAll("[data-open-search]").forEach(function (btn) {
      btn.addEventListener("click", function () { if (openLink) openLink.click(); });
    });
  }

  /* --- Reading progress (posts only) -------------------------------------- */

  function initReadProgress() {
    const post = document.querySelector(".blog-post");
    if (!post) return;
    const bar = document.createElement("div");
    bar.className = "read-progress";
    bar.setAttribute("aria-hidden", "true");
    document.body.appendChild(bar);
    let frame = null;
    function update() {
      frame = null;
      const r = post.getBoundingClientRect();
      const total = r.height - window.innerHeight * 0.6;
      const p = total > 0 ? Math.min(Math.max(-r.top / total, 0), 1) : 1;
      bar.style.setProperty("--p", p.toFixed(4));
    }
    window.addEventListener("scroll", function () { if (!frame) frame = requestAnimationFrame(update); }, { passive: true });
    window.addEventListener("resize", update);
    update();
  }

  /* --- Table of contents (posts with 3+ headings) ------------------------ */

  function initToc() {
    const post = document.querySelector(".blog-post");
    if (!post) return;
    const heads = Array.prototype.slice.call(post.querySelectorAll("h1, h2, h3"));
    if (heads.length < 3) return;

    function buildList() {
      const ol = document.createElement("ol");
      heads.forEach(function (h, i) {
        if (!h.id) h.id = "section-" + (i + 1);
        const li = document.createElement("li");
        li.className = h.tagName === "H3" ? "toc-h3" : "toc-h2";
        const a = document.createElement("a");
        a.href = "#" + h.id;
        a.textContent = h.textContent.trim();
        li.appendChild(a);
        ol.appendChild(li);
      });
      return ol;
    }

    // Side panel for wide screens, collapsible box above the post otherwise
    const side = document.createElement("nav");
    side.className = "toc toc-side";
    side.setAttribute("aria-label", "목차");
    side.innerHTML = '<p class="toc-title">목차</p>';
    side.appendChild(buildList());
    document.body.appendChild(side);

    const inline = document.createElement("details");
    inline.className = "toc toc-inline";
    inline.innerHTML = "<summary><span>목차</span>" + icon("chevron-down", "toc-caret") + "</summary>";
    inline.appendChild(buildList());
    post.parentNode.insertBefore(inline, post);

    const links = document.querySelectorAll(".toc a");
    function setActive(id) {
      links.forEach(function (a) { a.classList.toggle("is-active", a.getAttribute("href") === "#" + id); });
    }

    // Scrollspy: the last heading above ~30% of the viewport is current
    let frame = null;
    function update() {
      frame = null;
      const line = window.innerHeight * 0.3;
      let current = heads[0];
      for (let i = 0; i < heads.length; i++) {
        if (heads[i].getBoundingClientRect().top <= line) current = heads[i]; else break;
      }
      setActive(current.id);
      // Only show the side panel once the reader is inside the post
      const r = post.getBoundingClientRect();
      side.classList.toggle("is-shown", r.top < line && r.bottom > 0);
    }
    window.addEventListener("scroll", function () { if (!frame) frame = requestAnimationFrame(update); }, { passive: true });
    update();

    document.querySelectorAll(".toc a").forEach(function (a) {
      a.addEventListener("click", function (e) {
        const target = document.getElementById(a.getAttribute("href").slice(1));
        if (!target) return;
        e.preventDefault();
        const top = target.getBoundingClientRect().top + window.pageYOffset - 80;
        window.scrollTo({ top: top, behavior: reduceMotion ? "auto" : "smooth" });
        history.replaceState(null, "", a.getAttribute("href"));
      });
    });
  }

  /* --- Code blocks: language label + copy button -------------------------- */

  function initCodeBlocks() {
    document.querySelectorAll(".blog-post div.highlighter-rouge").forEach(function (block) {
      const pre = block.querySelector("pre.highlight");
      if (!pre) return;
      const m = block.className.match(/language-([\w+#-]+)/);
      const lang = m && m[1] !== "plaintext" ? m[1] : "";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "code-copy";
      btn.setAttribute("aria-label", "코드 복사");
      btn.innerHTML = icon("copy") + "<span>복사</span>";
      if (lang) {
        const bar = document.createElement("div");
        bar.className = "code-bar";
        const label = document.createElement("span");
        label.className = "code-lang";
        label.textContent = lang;
        bar.appendChild(label);
        bar.appendChild(btn);
        block.insertBefore(bar, block.firstChild);
      } else {
        // no language (a formula, a sketch): no label bar, the button waits in the corner
        block.classList.add("is-plain");
        btn.classList.add("code-copy-float");
        block.appendChild(btn);
      }

      let timer = null;
      btn.addEventListener("click", function () {
        const code = pre.querySelector("code") || pre;
        const done = function (ok) {
          btn.classList.toggle("is-copied", ok);
          btn.innerHTML = ok
            ? icon("check") + "<span>복사됨</span>"
            : icon("xmark") + "<span>실패</span>";
          clearTimeout(timer);
          timer = setTimeout(function () {
            btn.classList.remove("is-copied");
            btn.innerHTML = icon("copy") + "<span>복사</span>";
          }, 1600);
        };
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(code.innerText).then(function () { done(true); }, function () { done(false); });
        } else {
          done(false);
        }
      });
    });
  }

  /* --- Tables: scroll sideways inside a wrapper so the table can stay full width */

  function initTables() {
    document.querySelectorAll(".blog-post table").forEach(function (table) {
      if (table.parentElement.classList.contains("table-scroll")) return;
      const wrap = document.createElement("div");
      wrap.className = "table-scroll";
      table.parentNode.insertBefore(wrap, table);
      wrap.appendChild(table);
    });
  }

  /* --- Images: ![alt](src "caption") becomes a captioned figure ------------ */

  function initFigures() {
    document.querySelectorAll(".blog-post img[title]").forEach(function (img) {
      const caption = img.getAttribute("title").trim();
      if (!caption) return;
      const p = img.parentElement;
      const figure = document.createElement("figure");
      figure.className = "post-figure";
      // A lone image in its own paragraph: replace the paragraph itself
      const target = p && p.tagName === "P" && p.childNodes.length === 1 ? p : img;
      target.parentNode.insertBefore(figure, target);
      figure.appendChild(img);
      if (target !== img) target.remove();
      const fc = document.createElement("figcaption");
      fc.textContent = caption;
      figure.appendChild(fc);
      img.removeAttribute("title");
    });

    // 논문리뷰 봇의 형식: 그림 바로 아래 줄의 *기울임* 한 줄이 캡션이다.
    // hard_wrap 때문에 <p><img><br><em>캡션</em></p> 로 나온다.
    document.querySelectorAll(".blog-post p > img").forEach(function (img) {
      const p = img.parentElement;
      const rest = Array.prototype.filter.call(p.childNodes, function (n) {
        return n !== img && !(n.nodeType === 3 && !n.textContent.trim());
      });
      if (rest.length !== 2 || rest[0].tagName !== "BR" || rest[1].tagName !== "EM") return;
      const figure = document.createElement("figure");
      figure.className = "post-figure";
      p.parentNode.insertBefore(figure, p);
      figure.appendChild(img);
      const fc = document.createElement("figcaption");
      fc.textContent = rest[1].textContent.trim();
      figure.appendChild(fc);
      p.remove();
    });
  }

  /* --- Images: click to enlarge ------------------------------------------- */

  function initLightbox() {
    const imgs = document.querySelectorAll(".blog-post img");
    if (!imgs.length) return;

    const box = document.createElement("div");
    box.className = "lightbox";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "이미지 크게 보기");
    box.hidden = true;
    box.innerHTML = '<button type="button" class="lightbox-close" aria-label="닫기">' + icon("xmark") + '</button><img alt="">';
    document.body.appendChild(box);
    const big = box.querySelector("img");
    const closeBtn = box.querySelector(".lightbox-close");
    let opener = null;

    function close() {
      box.classList.remove("is-open");
      document.documentElement.classList.remove("lightbox-lock");
      setTimeout(function () { box.hidden = true; big.removeAttribute("src"); }, reduceMotion ? 0 : 200);
      if (opener) opener.focus();
    }

    imgs.forEach(function (img) {
      // Linked images keep their link; tiny images (icons, badges) are not worth enlarging
      if (img.closest("a")) return;
      img.classList.add("zoomable");
      img.tabIndex = 0;
      function open() {
        if (img.naturalWidth && img.naturalWidth < 200) return;
        opener = img;
        big.src = img.currentSrc || img.src;
        big.alt = img.alt;
        box.hidden = false;
        document.documentElement.classList.add("lightbox-lock");
        requestAnimationFrame(function () { box.classList.add("is-open"); });
        closeBtn.focus();
      }
      img.addEventListener("click", open);
      img.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
      });
    });

    box.addEventListener("click", function (e) { if (e.target !== big) close(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !box.hidden) close();
    });
  }

  /* --- Settings panel: theme, accent colour, lite mode ------------------------ */

  // Accent colours, after macOS's 강조 색상. The ids are the older palette names, kept so saved
  // choices still apply; custom.css maps each id to its --accent-1.
  const ACCENTS = [
    { id: "aurora", name: "블루",     c: "#0071E3" },
    { id: "mono",   name: "그라파이트", c: "#5E5E63" },
    { id: "forest", name: "그린",     c: "#1E8E3E" },
    { id: "ocean",  name: "틸",       c: "#00838F" },
    { id: "sunset", name: "오렌지",   c: "#E35D00" },
    { id: "lava",   name: "레드",     c: "#D70015" },
    { id: "sakura", name: "핑크",     c: "#D6336C" }
  ];

  function store(key, value) {
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, value);
    } catch (e) {}
  }
  function read(key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }

  function applyAccent(id, color) {
    root.style.removeProperty("--accent-1");
    if (id === "custom" && color) root.style.setProperty("--accent-1", color);
    if (id === "aurora") root.removeAttribute("data-palette");
    else root.setAttribute("data-palette", id);
    syncFavicon();
  }

  // The tab's icon is the wordmark's ␣ in the accent. favicon.svg draws the default blue; for any other
  // accent the same drawing is made here (keep the two alike), its dark shade mixed as custom.css mixes
  // --accent. The paper follows the browser's own light or dark, which is what the tab strip follows.
  const favicon = document.querySelector('link[rel="icon"][type="image/svg+xml"]');
  const faviconHref = favicon && favicon.getAttribute("href");
  function faviconSvg(c) {
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><style>' +
      ".paper{fill:#FFFFFF}.edge{fill:none;stroke:#000000;stroke-opacity:.1}.space{fill:" + c + "}" +
      "@media (prefers-color-scheme: dark){.paper{fill:#1C1C1E}.edge{stroke:#FFFFFF;stroke-opacity:.14}" +
      ".space{fill:color-mix(in oklab, " + c + " 78%, #fff)}}</style>" +
      '<rect class="paper" width="32" height="32" rx="7"/>' +
      '<rect class="edge" x=".5" y=".5" width="31" height="31" rx="6.5"/>' +
      '<path class="space" d="M6 10h4v8h12v-8h4v12H6z"/></svg>';
  }
  function syncFavicon() {
    if (!favicon) return;
    const c = root.hasAttribute("data-palette") ? getComputedStyle(root).getPropertyValue("--accent-1").trim() : "";
    const href = /^#[0-9a-f]{3,8}$/i.test(c) ? "data:image/svg+xml," + encodeURIComponent(faviconSvg(c)) : faviconHref;
    if (favicon.getAttribute("href") !== href) favicon.setAttribute("href", href);
  }

  // One "보기 설정" button opens this panel: theme, accent colour, lite mode
  function initSettings() {
    const btn = document.getElementById("settings-toggle");
    if (!btn) return;

    const themes = [["system", "시스템", "desktop"], ["light", "라이트", "sun"], ["dark", "다크", "moon"]];
    const swatches = ACCENTS.map(function (a) {
      return '<button type="button" class="palette-swatch" data-palette-id="' + a.id + '" aria-pressed="false">' +
        '<span class="palette-dot" style="--c1:' + a.c + '"></span>' + a.name + "</button>";
    }).join("");

    const panel = document.createElement("div");
    panel.className = "settings-panel";
    panel.id = "settings-panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-labelledby", "settings-title");
    panel.innerHTML =
      '<div class="palette-head"><p class="palette-title" id="settings-title">보기 설정</p>' +
      '<button type="button" class="palette-close" aria-label="닫기">' + icon("xmark") + "</button></div>" +
      '<div class="theme-seg" role="group" aria-label="테마">' +
        themes.map(function (t) {
          return '<button type="button" class="theme-seg-btn" data-theme-choice="' + t[0] + '" aria-pressed="false">' +
            icon(t[2]) + t[1] + "</button>";
        }).join("") +
      "</div>" +
      '<p class="palette-label" id="accent-label">강조 색상</p>' +
      '<div class="palette-grid" role="group" aria-labelledby="accent-label">' + swatches +
        '<label class="palette-swatch" data-palette-id="custom" aria-pressed="false">' +
          '<span class="palette-dot palette-dot-custom">' +
          '<input type="color" value="#0071E3" aria-label="직접 고르기"></span>직접</label>' +
      "</div>" +
      '<div class="palette-row"><label for="palette-lite">가벼운 모드</label><span class="palette-value palette-auto"></span>' +
        '<span class="switch"><input id="palette-lite" type="checkbox"><i aria-hidden="true"></i></span></div>' +
      '<button type="button" class="palette-reset">기본값으로</button>';
    document.body.appendChild(panel);

    const lite = panel.querySelector("#palette-lite");
    const liteAuto = panel.querySelector(".palette-auto");
    const picker = panel.querySelector('input[type="color"]');
    const customDot = panel.querySelector(".palette-dot-custom");

    function sync() {
      const theme = themeChoice();
      panel.querySelectorAll(".theme-seg-btn").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b.dataset.themeChoice === theme));
      });
      const current = read("palette") || "aurora";
      panel.querySelectorAll(".palette-swatch").forEach(function (s) {
        s.setAttribute("aria-pressed", String(s.dataset.paletteId === current));
      });
      // older saves listed four colours; the first one is the accent
      const custom = (read("paletteCustom") || "").split(",")[0];
      if (/^#[0-9a-f]{6}$/i.test(custom)) {
        picker.value = custom;
        customDot.style.setProperty("--c1", custom);
        customDot.classList.add("is-set");
      }
      const liteOn = isLite();
      lite.checked = liteOn;
      liteAuto.textContent = liteOn && !read("perf") ? "자동" : "";
    }

    function open() {
      // on phones the button sits in the folded menu: fold it away so the panel stands alone
      const menu = document.getElementById("main-navbar");
      if (menu && menu.classList.contains("show") && window.jQuery) window.jQuery(menu).collapse("hide");
      sync();
      panel.classList.add("is-open");
      btn.setAttribute("aria-expanded", "true");
      // the panel sits at the end of <body>: take keyboard focus to it, on the theme that is on
      const first = panel.querySelector('.theme-seg-btn[aria-pressed="true"]') || panel.querySelector("button");
      requestAnimationFrame(function () { first.focus(); });
    }
    function close(returnFocus) {
      if (!panel.classList.contains("is-open")) return;
      panel.classList.remove("is-open");
      btn.setAttribute("aria-expanded", "false");
      // back to the button, or to the menu button when the phone menu has folded it away
      if (returnFocus) (btn.offsetParent ? btn : document.querySelector(".navbar-toggler") || btn).focus();
    }

    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      panel.classList.contains("is-open") ? close(false) : open();
    });
    panel.querySelector(".palette-close").addEventListener("click", function () { close(true); });
    document.addEventListener("click", function (e) {
      if (panel.classList.contains("is-open") && !panel.contains(e.target) && !btn.contains(e.target)) close(false);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape" || !panel.classList.contains("is-open")) return;
      close(panel.contains(document.activeElement) || document.activeElement === document.body);
    });

    panel.querySelectorAll(".theme-seg-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        const choice = b.dataset.themeChoice;
        store("theme", choice === "system" ? null : choice);
        applyTheme(choice);
        sync();
      });
    });

    panel.querySelectorAll("button.palette-swatch").forEach(function (s) {
      s.addEventListener("click", function () {
        const id = s.dataset.paletteId;
        applyAccent(id);
        store("palette", id === "aurora" ? null : id);
        sync();
      });
    });

    picker.addEventListener("input", function () {
      applyAccent("custom", picker.value);
      store("palette", "custom");
      store("paletteCustom", picker.value);
      sync();
    });

    lite.addEventListener("change", function () {
      setLite(lite.checked);
      store("perf", lite.checked ? "lite" : "full");
      sync();
    });

    panel.querySelector(".palette-reset").addEventListener("click", function () {
      applyAccent("aurora");
      applyTheme("system");
      // "frost" and "motion" belonged to the older glass settings; clear them too
      ["theme", "palette", "paletteCustom", "frost", "motion", "perf"].forEach(function (k) { store(k, null); });
      setLite(autoLite());
      sync();
    });
    syncPalette = sync;
  }

  /* --- Lite mode: no blur on slow devices ------------------------------------ */

  const AUTO_LITE_DAYS = 7;
  let syncPalette = function () {};

  function setLite(on) {
    if (on) root.setAttribute("data-perf", "lite");
    else root.removeAttribute("data-perf");
  }
  function isLite() { return root.getAttribute("data-perf") === "lite"; }
  // head.html's automatic choice (weak-device hints or a recent slow probe), whatever the panel says
  function autoLite() { return root.getAttribute("data-perf-auto") === "lite"; }

  // head.html already applies a stored choice, low-end hints and a recent slow verdict; here we
  // time real frames and switch to lite if the page can't keep up. A slow verdict expires after
  // AUTO_LITE_DAYS, so one unlucky sample (a busy CPU, a throttled tab) can't stick for good.
  function initPerfProbe() {
    if (read("perf") || read("perfAuto") === "full" || isLite() || reduceMotion) return;
    if (!("requestAnimationFrame" in window)) return;
    setTimeout(function () {
      if (document.visibilityState !== "visible") return;
      const deltas = [];
      let last = performance.now(), aborted = false;
      const stop = last + 2000;
      function onHide() { aborted = true; }
      document.addEventListener("visibilitychange", onHide, { once: true });
      function frame(now) {
        deltas.push(now - last);
        last = now;
        if (now < stop && !aborted) return requestAnimationFrame(frame);
        document.removeEventListener("visibilitychange", onHide);
        if (aborted || deltas.length < 10) return;
        deltas.sort(function (a, b) { return a - b; });
        const median = deltas[Math.floor(deltas.length / 2)];
        const fastest = deltas[Math.floor(deltas.length / 10)];
        const slow = deltas.filter(function (d) { return d > 50; }).length / deltas.length;
        // Steady ~30fps with nothing faster is a 30Hz cap (Chrome Energy Saver, iOS Low Power
        // Mode), not a struggling page: decide nothing and measure again next visit
        if (fastest > 28 && median < 40 && slow <= 0.25) return;
        // under ~35fps typical, or one frame in four badly late
        if (median > 28 || slow > 0.25) {
          store("perfAuto", "lite");
          store("perfAutoUntil", String(Date.now() + AUTO_LITE_DAYS * DAY));
          root.setAttribute("data-perf-auto", "lite");
          setLite(true);
          syncPalette();
          toast("기기가 버거워 보여서 가벼운 모드로 바꿨어요");
        } else {
          store("perfAuto", "full");
          store("perfAutoUntil", null);
        }
      }
      requestAnimationFrame(frame);
    }, 1500);
  }

  /* --- Resume reading: offer to jump back to where the reader left off ---- */

  function initResume() {
    const post = document.querySelector(".blog-post");
    if (!post) return;
    const key = location.pathname;
    function load() {
      try { return JSON.parse(read("readpos") || "{}") || {}; } catch (e) { return {}; }
    }
    const saved = load()[key];

    function docTop(el) { return el.getBoundingClientRect().top + window.pageYOffset; }
    function progress() {
      const total = post.offsetHeight - window.innerHeight * 0.6;
      return total > 0 ? Math.min(Math.max((window.pageYOffset - docTop(post)) / total, 0), 1) : 1;
    }
    // The spot is the block at the top of the screen and how far into it the reader was, not a pixel
    // offset: on the next visit, lazy images above it may not have their height yet.
    // (f < 0 when the top of the screen sits in the margin just above the block.)
    function spot() {
      const y = window.pageYOffset;
      for (let i = 0; i < post.children.length; i++) {
        const el = post.children[i], top = docTop(el), h = el.offsetHeight;
        if (top + h > y) return { i: i, f: h ? +((y - top) / h).toFixed(4) : 0 };
      }
      return { y: Math.round(y - docTop(post)) };
    }
    function spotTop(s) {
      const el = s.i !== undefined && post.children[s.i];
      // entries saved before spots existed only have a pixel offset
      const top = el ? docTop(el) + s.f * el.offsetHeight : docTop(post) + (s.y || 0);
      return Math.min(top, document.documentElement.scrollHeight - window.innerHeight);
    }
    function save() {
      const p = progress();
      if (p <= 0.05) return;
      // Read again: another tab, or this page before a back/forward restore, may have saved since
      const all = load();
      if (p >= 0.95) delete all[key];
      else all[key] = Object.assign(spot(), { p: Math.round(p * 100), t: Date.now() });
      // keep the 40 most recent posts
      const keys = Object.keys(all).sort(function (a, b) { return all[b].t - all[a].t; });
      keys.slice(40).forEach(function (k) { delete all[k]; });
      store("readpos", JSON.stringify(all));
    }

    // Images above the spot load first, so the page above it has its final height before we glide
    function preload() {
      const anchor = saved.i !== undefined && post.children[saved.i];
      const imgs = Array.prototype.filter.call(post.querySelectorAll("img"), function (img) {
        return !img.complete && (!anchor || anchor.contains(img) ||
          !!(img.compareDocumentPosition(anchor) & Node.DOCUMENT_POSITION_FOLLOWING));
      });
      return Promise.all(imgs.map(function (img) {
        return new Promise(function (done) {
          img.addEventListener("load", done, { once: true });
          img.addEventListener("error", done, { once: true });
          img.loading = "eager";
        });
      }));
    }
    function jump(y) {
      try { window.scrollTo({ top: y, behavior: "instant" }); } catch (e) { window.scrollTo(0, y); }
    }
    // After the glide, keep the spot in place while late images above it still change the page,
    // until the reader scrolls on their own or a few seconds pass
    function hold() {
      const inputs = ["wheel", "touchstart", "keydown", "pointerdown"];
      let on = true, last = NaN, still = 0;
      function stop() {
        on = false;
        inputs.forEach(function (t) { window.removeEventListener(t, stop); });
      }
      inputs.forEach(function (t) { window.addEventListener(t, stop, { passive: true }); });
      setTimeout(stop, 4000);
      (function check() {
        if (!on) return;
        const y = window.pageYOffset;
        still = y === last ? still + 1 : 0;
        last = y;
        if (still > 5 && Math.abs(spotTop(saved) - y) > 2) jump(spotTop(saved));
        requestAnimationFrame(check);
      })();
    }
    let timer = null;
    window.addEventListener("scroll", function () { clearTimeout(timer); timer = setTimeout(save, 400); }, { passive: true });
    window.addEventListener("pagehide", save);

    if (!saved || location.hash) return;
    // Let the browser restore scroll first (back/forward); only offer when we're still near the top
    setTimeout(function () {
      if (window.pageYOffset > 200) return;
      const ready = preload();
      const pill = document.createElement("div");
      pill.className = "resume";
      pill.setAttribute("role", "region");
      pill.setAttribute("aria-label", "이어 읽기");
      pill.style.setProperty("--p", saved.p / 100);
      pill.innerHTML =
        '<button type="button" class="resume-go">' + icon("bookmark") +
        "<span>이어 읽기</span><span class=\"resume-pct\">" + saved.p + "%</span></button>" +
        '<button type="button" class="resume-close" aria-label="닫기">' + icon("xmark") + "</button>";
      document.body.appendChild(pill);
      requestAnimationFrame(function () { pill.classList.add("is-shown"); });

      let hideTimer = setTimeout(hide, 12000);
      const startY = window.pageYOffset;
      function hide() {
        clearTimeout(hideTimer);
        window.removeEventListener("scroll", onScroll);
        pill.classList.remove("is-shown");
        setTimeout(function () { pill.remove(); }, 400);
      }
      function onScroll() { if (Math.abs(window.pageYOffset - startY) > 600) hide(); }
      window.addEventListener("scroll", onScroll, { passive: true });

      pill.querySelector(".resume-go").addEventListener("click", function () {
        hide();
        // give images still loading a moment; hold() covers any that take longer
        Promise.race([ready, new Promise(function (r) { setTimeout(r, 800); })]).then(function () {
          window.scrollTo({ top: spotTop(saved), behavior: reduceMotion ? "auto" : "smooth" });
          hold();
        });
      });
      pill.querySelector(".resume-close").addEventListener("click", hide);
    }, 600);
  }

  /* --- Navbar: a glass lens glides to the item under the pointer ------------ */

  function initNavLens() {
    const list = document.querySelector(".navbar-custom .navbar-nav");
    if (!list || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    const lens = document.createElement("li");
    lens.className = "nav-lens";
    lens.setAttribute("aria-hidden", "true");
    list.appendChild(lens);

    function place(link, jump) {
      const l = list.getBoundingClientRect(), r = link.getBoundingClientRect();
      if (jump) lens.style.transition = "none";
      lens.style.width = r.width + "px";
      lens.style.height = r.height + "px";
      lens.style.transform = "translate(" + (r.left - l.left) + "px, " + (r.top - l.top) + "px)";
      if (jump) { void lens.offsetWidth; lens.style.transition = ""; }
    }
    list.addEventListener("pointerover", function (e) {
      const link = e.target.closest(".nav-link");
      if (!link || window.innerWidth < 768) return;
      // appear under the first item the pointer reaches, then glide from item to item
      place(link, !lens.classList.contains("is-on"));
      lens.classList.add("is-on");
    });
    list.addEventListener("pointerleave", function () { lens.classList.remove("is-on"); });
  }

  /* --- Segmented controls: a raised lens slides to the pressed option -------- */

  function initSegments() {
    document.querySelectorAll(".nl-switch, .heat-ranges, .theme-seg").forEach(function (seg) {
      const lens = document.createElement("span");
      lens.className = "seg-lens";
      lens.setAttribute("aria-hidden", "true");
      seg.prepend(lens);
      let placed = false;

      function place() {
        const on = seg.querySelector('[aria-pressed="true"]');
        if (!on || !on.offsetWidth) return;
        // the first placement jumps there; later ones glide
        if (!placed) lens.style.transition = "none";
        lens.style.width = on.offsetWidth + "px";
        lens.style.transform = "translateX(" + on.offsetLeft + "px)";
        if (!placed) { void lens.offsetWidth; lens.style.transition = ""; placed = true; }
      }
      new MutationObserver(place).observe(seg, { subtree: true, attributes: true, attributeFilter: ["aria-pressed"] });
      window.addEventListener("resize", place);
      if (document.fonts) document.fonts.ready.then(place);
      place();
    });
  }

  /* --- Phone tab bar: tucks in while scrolling down, back on the way up ------ */

  function initTabbar() {
    if (!document.querySelector(".tabbar")) return;
    let lastY = window.pageYOffset, frame = 0;
    window.addEventListener("scroll", function () {
      if (frame) return;
      frame = requestAnimationFrame(function () {
        frame = 0;
        const y = window.pageYOffset, dy = y - lastY;
        if (Math.abs(dy) < 8) return;
        root.classList.toggle("tabbar-compact", dy > 0 && y > 120);
        lastY = y;
      });
    }, { passive: true });
  }

  /* --- Toast --------------------------------------------------------------- */

  let toastTimer = null;
  function toast(msg) {
    let t = document.querySelector(".toast");
    if (!t) {
      t = document.createElement("div");
      t.className = "toast";
      t.setAttribute("role", "status");
      document.body.appendChild(t);
    }
    t.innerHTML = icon("check") + " ";
    t.appendChild(document.createTextNode(msg));
    requestAnimationFrame(function () { t.classList.add("is-shown"); });
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("is-shown"); }, 1800);
  }

  /* --- Obsidian callouts: > [!type]± Title ----------------------------------- */

  // callout type -> icon in assets/img/icons.svg
  const CALLOUT_TYPES = {
    note: "pen", abstract: "clipboard-list", info: "circle-info", todo: "circle-check",
    tip: "fire-flame-curved", success: "check", question: "circle-question",
    warning: "triangle-exclamation", failure: "xmark", danger: "bolt", bug: "bug",
    example: "list", quote: "quote-left"
  };
  const CALLOUT_ALIASES = {
    summary: "abstract", tldr: "abstract", hint: "tip", important: "tip", check: "success", done: "success",
    help: "question", faq: "question", caution: "warning", attention: "warning", fail: "failure",
    missing: "failure", error: "danger", cite: "quote"
  };

  function initCallouts() {
    // kramdown (GFM, hard_wrap) renders the marker line and the next lines as one <p> split by <br />
    const marker = /^\s*\[!([\w-]+)\]([+-]?)[ \t]*((?:(?!<br)[^\n])*?)\s*(?:<br\s*\/?>\s*|\n|$)/i;
    document.querySelectorAll(".blog-post blockquote").forEach(function (bq) {
      const first = bq.firstElementChild;
      if (!first || first.tagName !== "P") return;
      const m = first.innerHTML.match(marker);
      if (!m) return;

      const name = m[1].toLowerCase();
      const type = CALLOUT_TYPES[name] ? name : CALLOUT_ALIASES[name] || "note";
      const fold = m[2];
      first.innerHTML = first.innerHTML.slice(m[0].length);
      if (!first.innerHTML.trim()) first.remove();

      // a newsletter's "> [!tip] 엔지니어의 시선" looks like the insights initInsights converts
      const insight = type === "tip" && /엔지니어의 시선/.test(m[3]);
      const box = document.createElement(fold ? "details" : "div");
      box.className = "callout callout-" + type + (insight ? " callout-insight" : "");
      if (fold === "+") box.open = true;
      const head = document.createElement(fold ? "summary" : "div");
      head.className = "callout-title";
      head.innerHTML = icon(insight ? "lightbulb" : CALLOUT_TYPES[type], "callout-icon") + "<span>" +
        (m[3] || name.charAt(0).toUpperCase() + name.slice(1)) + "</span>" +
        (fold ? icon("chevron-down", "callout-fold") : "");
      box.appendChild(head);

      if (bq.childNodes.length && bq.textContent.trim() || bq.querySelector("img")) {
        const body = document.createElement("div");
        body.className = "callout-body";
        while (bq.firstChild) body.appendChild(bq.firstChild);
        box.appendChild(body);
      }
      bq.replaceWith(box);
    });
  }

  // A <details> written in a post gets the folds' chevron (custom.css styles the rest)
  function initDetails() {
    document.querySelectorAll(".blog-post details:not(.callout) > summary").forEach(function (s) {
      if (!s.querySelector(".callout-fold")) s.insertAdjacentHTML("beforeend", icon("chevron-down", "callout-fold"));
    });
  }

  /* --- Newsletter insights: the "💡 데이터/AI 엔지니어의 시선" item becomes a tip callout --
     The n8n posts end each story's list with the author's own take; set apart, it reads as the
     point of the story instead of a fourth bullet. Only a plain last item is moved. */

  function initInsights() {
    document.querySelectorAll(".blog-post li > strong:first-child").forEach(function (label) {
      const li = label.parentElement, list = li.parentElement;
      if (!/엔지니어의 시선/.test(label.textContent) || label.previousSibling && label.previousSibling.textContent.trim()) return;
      if (list.lastElementChild !== li || li.querySelector("ul, ol, li")) return;

      const box = document.createElement("div");
      box.className = "callout callout-tip callout-insight";
      box.innerHTML = '<div class="callout-title">' + icon("lightbulb", "callout-icon") + "<span></span></div>";
      box.querySelector(".callout-title span").textContent =
        label.textContent.replace(/^[\s\u{1F4A1}]+/u, "").replace(/[:：]\s*$/, "").trim();
      label.remove();
      const body = document.createElement("div");
      body.className = "callout-body";
      const p = document.createElement("p");
      while (li.firstChild) p.appendChild(li.firstChild);
      // a take written on the line under its label arrives as <br> + text (kramdown's hard_wrap)
      while (p.firstChild && (p.firstChild.nodeName === "BR" ||
        p.firstChild.nodeType === Node.TEXT_NODE && !p.firstChild.textContent.trim())) p.firstChild.remove();
      if (p.firstChild && p.firstChild.nodeType === Node.TEXT_NODE) {
        p.firstChild.textContent = p.firstChild.textContent.replace(/^\s+/, "");
      }
      body.appendChild(p);
      box.appendChild(body);
      li.remove();
      list.after(box);
      if (!list.children.length) list.remove();
    });
  }

  /* --- Heading anchors: hover a heading, click the link to copy it -------- */

  function initHeadingAnchors() {
    const post = document.querySelector(".blog-post");
    if (!post) return;
    post.querySelectorAll("h1, h2, h3, h4").forEach(function (h, i) {
      if (h.closest(".callout")) return;
      if (!h.id) h.id = "h-" + (i + 1);
      const a = document.createElement("a");
      a.className = "heading-anchor";
      a.href = "#" + h.id;
      a.setAttribute("aria-label", "이 섹션 링크 복사");
      a.innerHTML = icon("link");
      h.appendChild(a);
      a.addEventListener("click", function (e) {
        e.preventDefault();
        const url = new URL("#" + h.id, location.href).href;
        history.replaceState(null, "", "#" + h.id);
        const top = h.getBoundingClientRect().top + window.pageYOffset - 80;
        window.scrollTo({ top: top, behavior: reduceMotion ? "auto" : "smooth" });
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(url).then(function () { toast("섹션 링크를 복사했어요"); }, function () {});
        }
      });
    });
  }

  /* --- Mermaid: ```mermaid blocks become diagrams in the current palette -- */

  // Pinned: a floating tag would change the renderer (and its error handling) under the site
  const MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.esm.min.mjs";

  function initMermaid() {
    // Rouge wraps fenced code in div.language-x; unknown languages can come out as a bare pre > code
    const blocks = document.querySelectorAll(".blog-post div.language-mermaid, .blog-post pre > code.language-mermaid");
    if (!blocks.length) return;

    const items = [];
    blocks.forEach(function (node) {
      const b = node.tagName === "CODE" ? node.parentElement : node;
      const src = (b.querySelector("code") || b).textContent;
      const fig = document.createElement("figure");
      fig.className = "mermaid-figure is-loading";
      const pre = document.createElement("pre");
      pre.textContent = src;
      fig.appendChild(pre);
      b.replaceWith(fig);
      items.push({ el: fig, src: src });
    });

    // Any CSS colour (hex, hsl(), color-mix() result) -> [r, g, b]
    const ctx = document.createElement("canvas").getContext("2d");
    function rgb(css) {
      ctx.fillStyle = "#000";
      ctx.fillStyle = css.trim() || "#000";
      ctx.fillRect(0, 0, 1, 1);
      return Array.prototype.slice.call(ctx.getImageData(0, 0, 1, 1).data, 0, 3);
    }
    function mix(a, b, t) {
      return "#" + a.map(function (v, i) {
        return Math.round(v * (1 - t) + b[i] * t).toString(16).padStart(2, "0");
      }).join("");
    }
    function themeVars() {
      const cs = getComputedStyle(root);
      const dark = root.getAttribute("data-theme") === "dark";
      const base = dark ? [28, 28, 30] : [255, 255, 255];
      const ink = dark ? [245, 245, 247] : [29, 29, 31];
      const a = [1, 2, 3, 4].map(function (n) { return rgb(cs.getPropertyValue("--accent-" + n)); });
      const t = dark ? 0.72 : 0.84;
      return {
        darkMode: dark,
        background: "transparent",
        fontFamily: cs.getPropertyValue("--body-font").trim(),
        fontSize: "15px",
        primaryColor: mix(a[0], base, t),
        primaryBorderColor: mix(a[0], base, 0.15),
        primaryTextColor: mix(ink, ink, 0),
        secondaryColor: mix(a[1], base, t),
        secondaryBorderColor: mix(a[1], base, 0.15),
        tertiaryColor: mix(a[2], base, t + 0.04),
        tertiaryBorderColor: mix(a[2], base, 0.15),
        lineColor: mix(a[0], ink, 0.45),
        textColor: mix(ink, ink, 0),
        noteBkgColor: mix(a[3], base, t),
        noteBorderColor: mix(a[3], base, 0.2),
        clusterBkg: mix(a[1], base, 0.92),
        clusterBorder: mix(a[1], base, 0.4),
        edgeLabelBackground: mix(base, base, 0)
      };
    }

    let mermaid = null, seq = 0, last = "";
    async function render() {
      const vars = themeVars();
      const sig = JSON.stringify(vars);
      if (sig === last) return;
      last = sig;
      // suppressErrorRendering: otherwise a failed render leaves mermaid's error graphic on <body>,
      // one more copy on every theme or palette change; the figure's .is-error state covers it
      mermaid.initialize({ startOnLoad: false, theme: "base", securityLevel: "strict", suppressErrorRendering: true, themeVariables: vars });
      for (const it of items) {
        try {
          const out = await mermaid.render("mermaid-" + (++seq), it.src);
          it.el.innerHTML = out.svg;
          it.el.classList.remove("is-error");
        } catch (e) {
          it.el.classList.add("is-error");
        }
        it.el.classList.remove("is-loading");
      }
    }

    import(MERMAID_URL).then(function (mod) {
      mermaid = mod.default;
      render();
      // Re-draw when the theme or palette changes
      let timer = null;
      new MutationObserver(function () {
        clearTimeout(timer);
        timer = setTimeout(render, 250);
      }).observe(root, { attributes: true, attributeFilter: ["data-theme", "data-palette", "style"] });
    }, function () {
      items.forEach(function (it) { it.el.classList.remove("is-loading"); it.el.classList.add("is-error"); });
    });
  }

  /* --- Dates (local, so a post on the 2nd stays on the 2nd) ---------------- */

  const DAY = 86400000;
  function dayKey(d) {
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function parseDay(s) {
    const p = s.split("-");
    return new Date(+p[0], +p[1] - 1, +p[2]);
  }
  // Post days come from Jekyll in the site's timezone (_config.yml), so "today" has to be that day
  // too: the visitor's own date would put the newest post in the future west of Korea
  const SITE_TZ = "Asia/Seoul";
  function siteToday() {
    const p = {};
    try {
      new Intl.DateTimeFormat("en-US", { timeZone: SITE_TZ, year: "numeric", month: "numeric", day: "numeric" })
        .formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
      return new Date(+p.year, +p.month - 1, +p.day);
    } catch (e) {
      const d = new Date();
      d.setHours(0, 0, 0, 0);
      return d;
    }
  }
  function addDays(d, n) {
    // via setDate so DST shifts never skip or repeat a day
    const r = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    r.setDate(r.getDate() + n);
    return r;
  }
  function readJson(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent); } catch (e) { return null; }
  }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  // 굵은 글자 한 줄의 대략적인 폭(em): CSS에서 글자를 칸에 맞추는 데 쓴다
  function textWidth(s) {
    let w = 0;
    for (const c of s) w += /[\u1100-\uFFDC]/.test(c) ? .9 : /[A-Z0-9@%&]/.test(c) ? .68 : /[ .,:'iljt|-]/.test(c) ? .32 : .58;
    return w.toFixed(1);
  }
  function groupByDay(posts) {
    const map = {};
    posts.forEach(function (p) { (map[p.d] = map[p.d] || []).push(p); });
    return map;
  }

  /* --- Archive: activity heatmap ------------------------------------------ */

  function initHeatmap() {
    const box = document.querySelector(".heat");
    const posts = readJson("archive-data");
    if (!box || !posts || !posts.length) return;

    const byDay = groupByDay(posts);
    const today = siteToday();
    const grid = box.querySelector(".heat-grid");
    const monthsRow = box.querySelector(".heat-months");
    const summary = box.querySelector(".heat-summary");
    const rangesEl = box.querySelector(".heat-ranges");
    const scroller = box.querySelector(".heat-scroll");

    const years = Object.keys(posts.reduce(function (o, p) { o[p.d.slice(0, 4)] = 1; return o; }, {}))
      .sort().reverse();
    // 첫 범위는 최근 1년이지만, 그 안에 90일 넘게 쉰 때가 있으면 다시 쓰기 시작한 날부터 보여 준다:
    // 빈칸이 대부분인 판이 되지 않게
    let since = addDays(today, -364), picked = false;
    const active = Object.keys(byDay).sort().map(parseDay).filter(function (d) { return d >= since && d <= today; });
    active.forEach(function (d, i) {
      if (d - (i ? active[i - 1] : since) > 90 * 864e5) { since = d; picked = true; }
    });
    const ranges = [{ id: "recent", label: picked ? (since.getMonth() + 1) + "월부터" : "최근 1년", start: since, end: today }]
      .concat(years.map(function (y) {
        return { id: y, label: y, start: new Date(+y, 0, 1), end: new Date(+y, 11, 31) };
      }));

    rangesEl.innerHTML = ranges.map(function (r) {
      return '<button type="button" class="heat-range" data-range="' + r.id + '" aria-pressed="false">' + r.label + "</button>";
    }).join("");

    function streaks(start, end) {
      let best = 0, run = 0, active = 0, count = 0;
      for (let d = start; d <= end; d = addDays(d, 1)) {
        const n = (byDay[dayKey(d)] || []).length;
        count += n;
        if (n) { active++; run++; best = Math.max(best, run); } else run = 0;
      }
      // Current streak: a run ending today, or yesterday if today has nothing yet
      let cur = 0;
      let d = byDay[dayKey(today)] ? today : addDays(today, -1);
      while (byDay[dayKey(d)]) { cur++; d = addDays(d, -1); }
      return { count: count, active: active, best: best, cur: cur };
    }

    function render(range) {
      rangesEl.querySelectorAll(".heat-range").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b.dataset.range === range.id));
      });

      const gridStart = addDays(range.start, -range.start.getDay());
      const gridEnd = addDays(range.end, 6 - range.end.getDay());
      let html = "", week = 0, months = "";
      for (let d = gridStart, i = 0; d <= gridEnd; d = addDays(d, 1), i++) {
        week = Math.floor(i / 7);
        if (d < range.start || d > range.end) { html += '<span class="cell is-out"></span>'; continue; }
        // Label each month at its first week; label the starting month too unless the next label is too close
        if (d.getDate() === 1 || (+d === +range.start && d.getDate() < 20)) {
          months += '<span style="grid-column:' + (week + 1) + '">' + (d.getMonth() + 1) + "월</span>";
        }
        const key = dayKey(d);
        const list = byDay[key];
        const future = d > today ? " is-future" : "";
        const isToday = +d === +today ? " is-today" : "";
        if (!list) {
          html += '<span class="cell' + future + isToday + '" data-key="' + key + '" style="--w:' + week + '"></span>';
          continue;
        }
        // 그날의 글마다 섹션 색 줄 하나
        const step = 100 / list.length;
        const stripes = list.map(function (p, n) {
          return "var(--kind-" + p.k + ") " + (n * step).toFixed(1) + "% " + ((n + 1) * step).toFixed(1) + "%";
        }).join(",");
        const href = list.length === 1 ? list[0].u : "#m-" + key.slice(0, 7);
        html += '<a class="cell' + isToday + '" href="' + href + '" data-key="' + key +
          '" style="--w:' + week + ";background:linear-gradient(" + stripes + ')" aria-label="' + key + " 글 " + list.length + "개: " +
          escapeHtml(list.map(function (p) { return p.t; }).join(", ")) + '"></a>';
      }
      grid.style.setProperty("--weeks", week + 1);
      monthsRow.style.setProperty("--weeks", week + 1);
      grid.innerHTML = html;
      monthsRow.innerHTML = months;
      grid.classList.remove("is-in");
      void grid.offsetWidth;
      grid.classList.add("is-in");

      const s = streaks(range.start, range.end < today ? range.end : today);
      const live = range.end >= today;
      summary.innerHTML = (range.id !== "recent" ? range.label + "년에는" : picked
        ? (since.getMonth() + 1) + "월 " + since.getDate() + "일부터" : "최근 1년 동안") +
        " <strong>" + s.active + "일</strong>에 걸쳐 <strong>" + s.count + "편</strong>을 올렸어요. " +
        "가장 길게 이어진 기간은 <strong>" + s.best + "일</strong>" +
        (live && s.cur > 0 ? "이고, 지금 <strong>" + s.cur + "일</strong>째 이어지고 있어요." : "이에요.");

      fit();
      scroller.scrollLeft = scroller.scrollWidth;
    }

    // Size cells so the whole range fits the card; narrow screens scroll instead
    function fit() {
      const weeks = +grid.style.getPropertyValue("--weeks") || 53;
      const gap = weeks >= 40 ? 3 : scroller.clientWidth > 700 ? 5 : 2;
      const avail = scroller.clientWidth - 8 - box.querySelector(".heat-weekdays").offsetWidth - gap;
      const cell = Math.max(9, Math.min(80, Math.floor(avail / weeks) - gap));
      box.style.setProperty("--gap", gap + "px");
      box.style.setProperty("--cell", cell + "px");
    }
    let resizeTimer = null;
    window.addEventListener("resize", function () { clearTimeout(resizeTimer); resizeTimer = setTimeout(fit, 150); });

    rangesEl.addEventListener("click", function (e) {
      const b = e.target.closest(".heat-range");
      if (!b) return;
      render(ranges.filter(function (r) { return r.id === b.dataset.range; })[0]);
    });

    // Tooltip
    const tip = document.createElement("div");
    tip.className = "heat-tip";
    tip.setAttribute("aria-hidden", "true");
    document.body.appendChild(tip);
    function showTip(cell) {
      const key = cell.dataset.key;
      if (!key) return;
      const list = byDay[key] || [];
      const d = parseDay(key);
      tip.innerHTML = '<p class="heat-tip-date">' + d.getFullYear() + ". " + (d.getMonth() + 1) + ". " + d.getDate() +
        " (" + "일월화수목금토"[d.getDay()] + ")</p>" +
        (list.length
          ? "<ul>" + list.slice(0, 4).map(function (p) {
              return '<li><i class="kind-dot kind-' + p.k + '"></i>' + escapeHtml(p.t) + "</li>";
            }).join("") + (list.length > 4 ? "<li>+" + (list.length - 4) + "</li>" : "") + "</ul>"
          : '<p class="heat-tip-empty">글 없음</p>');
      const r = cell.getBoundingClientRect();
      tip.classList.add("is-shown");
      const w = tip.offsetWidth, h = tip.offsetHeight;
      const x = Math.min(Math.max(r.left + r.width / 2 - w / 2, 8), window.innerWidth - w - 8);
      const y = r.top - h - 10 < 8 ? r.bottom + 10 : r.top - h - 10;
      tip.style.transform = "translate(" + x + "px," + y + "px)";
    }
    function hideTip() { tip.classList.remove("is-shown"); }
    grid.addEventListener("pointerover", function (e) {
      const c = e.target.closest(".cell[data-key]");
      if (c) showTip(c);
    });
    grid.addEventListener("pointerleave", hideTip);
    grid.addEventListener("focusin", function (e) {
      const c = e.target.closest(".cell[data-key]");
      if (c) showTip(c);
    });
    grid.addEventListener("focusout", hideTip);
    window.addEventListener("scroll", hideTip, { passive: true });
    scroller.addEventListener("scroll", hideTip, { passive: true });

    render(ranges[0]);
  }

  /* --- Newsletters: month calendar ---------------------------------------- */

  function initNewsCalendar() {
    const view = document.querySelector(".nl-view");
    const posts = readJson("news-data");
    if (!view || !posts || !posts.length) return;

    const byDay = groupByDay(posts);
    const cal = view.querySelector(".cal");
    const sw = view.querySelector(".nl-switch");
    const today = siteToday();

    function ym(d) { return d.getFullYear() * 12 + d.getMonth(); }
    const dates = posts.map(function (p) { return parseDay(p.d); });
    const min = Math.min.apply(null, dates.map(ym));
    const latest = Math.max.apply(null, dates.map(ym));
    const max = Math.max(latest, ym(today));
    let month = latest;
    const fromHash = location.hash.match(/^#(\d{4})-(\d{2})$/);
    if (fromHash) {
      const h = +fromHash[1] * 12 + +fromHash[2] - 1;
      if (h >= min && h <= max) month = h;
    }

    cal.innerHTML =
      '<div class="cal-head">' +
        '<button type="button" class="cal-nav" data-step="-1" aria-label="이전 달">' + icon("chevron-left") + '</button>' +
        '<h2 class="cal-title" aria-live="polite" tabindex="-1"></h2>' +
        '<button type="button" class="cal-nav" data-step="1" aria-label="다음 달">' + icon("chevron-right") + '</button>' +
        '<button type="button" class="cal-today">최신</button>' +
      "</div>" +
      '<div class="cal-week" aria-hidden="true"><span>일</span><span>월</span><span>화</span><span>수</span><span>목</span><span>금</span><span>토</span></div>' +
      '<div class="cal-grid"></div>' +
      '<div class="cal-preview" aria-live="polite"></div>';
    const title = cal.querySelector(".cal-title");
    const grid = cal.querySelector(".cal-grid");
    const preview = cal.querySelector(".cal-preview");
    const prev = cal.querySelector('[data-step="-1"]');
    const next = cal.querySelector('[data-step="1"]');

    // Rebuilding the card restarts its fade-in, so only do it when the day changes
    // (pointerover also fires for the number, title and "+1" inside the same day)
    let shown;
    function showPreview(key) {
      if (key === shown) return;
      shown = key;
      const list = key && byDay[key];
      if (!list) {
        preview.innerHTML = '<p class="cal-preview-empty">이 달에는 뉴스레터가 없어요.</p>';
        return;
      }
      const p = list[0];
      const d = parseDay(p.d);
      preview.innerHTML =
        '<a class="cal-preview-card" href="' + p.u + '">' +
          '<span class="cal-preview-date">' + (d.getMonth() + 1) + "월 " + d.getDate() + "일 " +
            "일월화수목금토"[d.getDay()] + "요일" + (list.length > 1 ? " · " + list.length + "개" : "") + "</span>" +
          '<strong class="cal-preview-title">' + escapeHtml(p.t) + "</strong>" +
          '<span class="cal-preview-text">' + escapeHtml(p.e) + "</span>" +
          '<span class="cal-preview-more">읽기</span>' +
        "</a>";
    }

    function render(dir) {
      const y = Math.floor(month / 12), m = month % 12;
      const first = new Date(y, m, 1);
      const days = new Date(y, m + 1, 0).getDate();
      const lead = first.getDay();
      const cells = Math.ceil((lead + days) / 7) * 7;
      let html = "", monthPosts = [];
      for (let i = 0; i < cells; i++) {
        const day = i - lead + 1;
        if (day < 1 || day > days) { html += '<span class="cal-day is-out" aria-hidden="true"></span>'; continue; }
        const d = new Date(y, m, day);
        const key = dayKey(d);
        const list = byDay[key];
        const cls = "cal-day" + (d.getDay() === 0 ? " is-sun" : d.getDay() === 6 ? " is-sat" : "") +
          (+d === +today ? " is-today" : "") + (d > today ? " is-future" : "") +
          (list && key === posts[0].d ? " is-latest" : "");
        const num = '<span class="cal-num">' + day + "</span>";
        if (!list) { html += '<span class="' + cls + '">' + num + "</span>"; continue; }
        monthPosts = list.concat(monthPosts);
        // 그 호의 키워드를 칸 폭에 맞춰 넣고(--w는 대략의 폭, em), 키워드가 없으면 제목을 넣는다
        const words = list[0].w && list[0].w.length ? list[0].w : null;
        const fill = words
          ? '<span class="cal-words">' + words.map(function (w) {
              return '<span style="--w:' + textWidth(w) + '">' + escapeHtml(w) + "</span>";
            }).join("") + "</span>"
          : '<span class="cal-post">' + escapeHtml(list[0].t) + "</span>";
        html += '<a class="' + cls + ' has-post" href="' + list[0].u + '" data-key="' + key + '" style="--n:' + i + '" ' +
          'aria-label="' + (m + 1) + "월 " + day + "일: " + escapeHtml(list[0].t) + '">' + num +
          fill +
          (list.length > 1 ? '<span class="cal-more">+' + (list.length - 1) + "</span>" : "") + "</a>";
      }
      grid.innerHTML = html;
      title.innerHTML = y + "년 " + (m + 1) + '월 <span class="cal-count">' + monthPosts.length + "개</span>";
      // aria-disabled, not disabled: a disabled button would drop the keyboard focus it holds
      prev.setAttribute("aria-disabled", String(month <= min));
      next.setAttribute("aria-disabled", String(month >= max));
      showPreview(monthPosts.length ? monthPosts[0].d : null);

      grid.classList.remove("slide-left", "slide-right", "is-in");
      void grid.offsetWidth;
      grid.classList.add(dir > 0 ? "slide-left" : dir < 0 ? "slide-right" : "is-in");
    }

    function go(step) {
      const to = Math.min(Math.max(month + step, min), max);
      if (to === month) return;
      // The new grid and preview replace a focused day or card; keep focus in the calendar so
      // PageUp/PageDown keep working
      const inGrid = grid.contains(document.activeElement), inPreview = preview.contains(document.activeElement);
      month = to;
      render(step);
      if (inGrid) (grid.querySelector(".has-post") || title).focus();
      else if (inPreview) (preview.querySelector("a") || title).focus();
      history.replaceState(null, "", "#" + Math.floor(month / 12) + "-" + String(month % 12 + 1).padStart(2, "0"));
    }

    prev.addEventListener("click", function () { go(-1); });
    next.addEventListener("click", function () { go(1); });
    cal.querySelector(".cal-today").addEventListener("click", function () { go(latest - month); });

    grid.addEventListener("pointerover", function (e) {
      const c = e.target.closest(".has-post");
      if (c) showPreview(c.dataset.key);
    });
    grid.addEventListener("focusin", function (e) {
      const c = e.target.closest(".has-post");
      if (c) showPreview(c.dataset.key);
    });
    cal.addEventListener("keydown", function (e) {
      if (e.key === "PageUp") { e.preventDefault(); go(-1); }
      else if (e.key === "PageDown") { e.preventDefault(); go(1); }
    });

    // Swipe between months on touch screens
    let sx = null, sy = null;
    grid.addEventListener("touchstart", function (e) { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, { passive: true });
    grid.addEventListener("touchend", function (e) {
      if (sx === null) return;
      const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
      sx = null;
      if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) go(dx < 0 ? 1 : -1);
    }, { passive: true });

    function setView(v) {
      view.dataset.view = v;
      sw.querySelectorAll(".nl-switch-btn").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b.dataset.view === v));
      });
      store("newsView", v === "calendar" ? null : v);
    }
    sw.addEventListener("click", function (e) {
      const b = e.target.closest(".nl-switch-btn");
      if (b) setView(b.dataset.view);
    });

    sw.hidden = false;
    cal.hidden = false;
    setView(read("newsView") === "list" ? "list" : "calendar");
    render(0);
  }

  /* --- 논문 타일: 포인터를 가로로 움직이면 그 리뷰의 그림이 차례로 넘어간다 ---------- */

  function initTiles() {
    if (!window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    document.querySelectorAll(".tile-figs").forEach(function (box) {
      const imgs = box.querySelectorAll("img"), ticks = box.querySelectorAll(".tile-ticks i");
      if (imgs.length < 2) return;
      let on = 0;
      function show(n) {
        // 아직 받는 중인 그림으로는 바꾸지 않는다
        if (n === on || !imgs[n].complete || !imgs[n].naturalWidth) return;
        [imgs, ticks].forEach(function (set) {
          set[on].classList.remove("is-on");
          set[n].classList.add("is-on");
        });
        on = n;
      }
      box.addEventListener("pointerenter", function () {
        imgs.forEach(function (img) {
          if (img.dataset.src) { img.src = img.dataset.src; img.removeAttribute("data-src"); }
        });
      });
      box.addEventListener("pointermove", function (e) {
        const r = box.getBoundingClientRect();
        show(Math.min(Math.max(Math.floor((e.clientX - r.left) / r.width * imgs.length), 0), imgs.length - 1));
      });
      box.addEventListener("pointerleave", function () { show(0); });
    });
  }

  /* --- Title morph: the title you click becomes the post's title ----------- */

  // Cross-document view transitions are on in custom.css; this names the clicked title so it
  // morphs into the post's h1 (also named post-title) instead of just cross-fading. Only one
  // element per page may carry the name, so it is set at the moment of the click.
  function initTitleMorph() {
    if (!window.CSS || !CSS.supports("view-transition-name: a")) return;
    const TITLE = ".post-row-title, .feed-title, .posts-list .post-title, .related-post-title, " +
      ".post-nav-title, .bill-title, .archive-title, .tag-post-title, .search-result-title, .cal-preview-title";
    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = e.target.closest && e.target.closest("a[href]");
      if (!a || a.origin !== location.origin || a.target === "_blank") return;
      // the 읽기 button of a post opened from the prism (prism.js) sits beside its title, not around it
      const t = a.classList.contains("prism-go") ? a.parentNode.querySelector(".prism-title") : a.querySelector(TITLE);
      if (!t) return;
      document.querySelectorAll(".is-morphing").forEach(function (el) {
        el.classList.remove("is-morphing");
        el.style.viewTransitionName = "";
      });
      t.classList.add("is-morphing");
      t.style.viewTransitionName = "post-title";
    });
    // back from a post (bfcache): don't leave the name on, or the next click would find two
    window.addEventListener("pageshow", function () {
      document.querySelectorAll(".is-morphing").forEach(function (el) {
        el.classList.remove("is-morphing");
        el.style.viewTransitionName = "";
      });
    });
  }

  function init() {
    initTheme();
    initSettings();
    syncFavicon();
    initSearchPalette();
    initNavLens();
    initTabbar();
    initReadProgress();
    initResume();
    initInsights();
    initCallouts();
    initDetails();
    initToc();
    initHeadingAnchors();
    initMermaid();
    initCodeBlocks();
    initTables();
    initFigures();
    initLightbox();
    initPerfProbe();
    initHeatmap();
    initNewsCalendar();
    initTiles();
    initSegments();
    initTitleMorph();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
