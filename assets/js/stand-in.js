// 미리보기 전용: WebGL이 없는 브라우저에서 prism.js의 배치를 진짜로 돌려 본다. 배경만 가짜 그라데이션이다.
(function () {
  const Q = new URLSearchParams(location.search), slow = +(Q.get("slow") || 1);
  const get = Storage.prototype.getItem;
  Storage.prototype.getItem = function (k) { return k === "perf" ? Q.get("perf") || "full" : k === "theme" && Q.get("theme") ? Q.get("theme") : get.call(this, k); };
  const real = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind) {
    if (kind !== "webgl") return real.apply(this, arguments);
    const c = this, pen = real.call(c, "2d"); let pal = null, vp = [1, 1], sky = 0; const U = {};
    const f = { getProgramParameter: () => true, getUniformLocation: (p, n) => n, viewport: (x, y, w, h) => { vp = [w, h]; },
      uniform1f: (n, v) => { U[n] = v; if (n === "uSky") sky = v; }, uniform1fv: (n, v) => { U[n] = Array.from(v); }, uniform2f: (n, x, y) => { U[n] = [x, y]; }, uniform3fv: (n, v) => { U[n] = Array.from(v); if (n === "uPal[0]") pal = Array.from(v); },
      drawArrays: () => { if (U.uBands) { bands(); return; } const g = pen.createLinearGradient(0, c.height - vp[1], vp[0], c.height);
        for (let i = 0; i < 4; i++) g.addColorStop(i / 3, "rgb(" + [0, 1, 2].map(k => Math.round(255 * Math.pow(pal ? pal[i * 3 + k] : 1, 1 / 2.2))) + ")");
        pen.fillStyle = g; pen.fillRect(0, 0, c.width, c.height); if (sky) { pen.fillStyle = "#000"; pen.beginPath(); pen.moveTo(0, 0); pen.lineTo(vp[0], 0); pen.lineTo(vp[0], c.height - vp[1] * .62); pen.lineTo(0, c.height - vp[1] * .55); pen.fill(); pen.fillStyle = "rgba(0,0,0,.22)"; pen.fillRect(0, 0, c.width, c.height); } } };
    // 섹션의 결: 셰이더의 bands()와 같은 가장자리에 단순한 그라데이션
    const css = (a, i) => "rgb(" + [0, 1, 2].map(k => Math.round(255 * Math.pow(a[i * 3 + k], 1 / 2.2))) + ")";
    function bands() {
      const [w, h] = vp, top = c.height - h, u = U.uUnit;
      pen.fillStyle = css(U.uPage, 0); pen.fillRect(0, top, w, h);
      for (let i = 0; i <= U.uCount; i++) {
        pen.beginPath(); pen.moveTo(0, top + h);
        for (let k = 0; k <= 60; k++) {
          const x = k / 60, cy = U["uY[0]"][i] - U["uSlope[0]"][i] * x + .030 * Math.sin(x * 3.1 + i * .42 + U.uSeed + (U.uPoint[0] - .5) * .7) + .009 * Math.sin(x * 7.3 - i * .8 + U.uSeed * 2);
          pen.lineTo(x * w, top + cy * u);
        }
        pen.lineTo(w, top + h);
        if (i < U.uCount) { const g = pen.createLinearGradient(0, 0, w, 0); ["uDeep[0]", "uMid[0]", "uLight[0]", "uGlow[0]"].forEach((n, k) => g.addColorStop(k / 3, css(U[n], i))); pen.fillStyle = g; }
        else pen.fillStyle = css(U.uPage, 0);
        pen.shadowColor = "rgba(90,95,130,.35)"; pen.shadowBlur = 14; pen.shadowOffsetY = -3; pen.fill(); pen.shadowColor = "transparent";
      }
    }
    return new Proxy({}, { get: (t, k) => f[k] || (/^[A-Z_]+$/.test(k) ? 1 : () => ({})) });
  };
  if (slow !== 1) {
    const now = performance.now.bind(performance), t0 = now(), raf = window.requestAnimationFrame.bind(window);
    performance.now = () => t0 + (now() - t0) / slow;
    window.requestAnimationFrame = fn => raf(t => fn(t0 + (t - t0) / slow));
  }
  const cap = Element.prototype.setPointerCapture;
  Element.prototype.setPointerCapture = function (id) { try { cap.call(this, id); } catch (e) {} };

  // 매 프레임: 보이는 글자가 자기 알림의 아래 끝이나 앞 알림에 잘렸는지 잰다
  if (Q.has("play")) document.addEventListener("DOMContentLoaded", () => document.querySelectorAll("main, footer").forEach(e => { e.style.display = "none"; }));
  const log = {}; let phase = "처음", frames = 0;
  const op = (el, end) => { let o = 1; for (; el && el !== end; el = el.parentElement) { const s = getComputedStyle(el); if (s.visibility === "hidden") return 0; o *= +s.opacity; } return o; };
  function note(name, o, px, text) {
    const k = phase + " / " + name, r = log[k] || (log[k] = { o: 0, px: 0 });
    if (o * px > r.o * r.px) { r.o = o; r.px = px; r.t = text; }
  }
  function audit() {
    frames++;
    const box = document.querySelector(".notes"), cards = Array.from(document.querySelectorAll(".note a"));
    const rects = cards.map(a => a.getBoundingClientRect()), alpha = cards.map(a => op(a, box));
    cards.forEach((a, i) => {
      [["제목", ".note-title"], ["날짜", "time"], ["소개", ".note-desc > span"]].forEach(([n, q]) => {
        const el = a.querySelector(q), r = el.getBoundingClientRect(), o = op(el, box);
        if (o < .02 || !r.height) return;
        let px = Math.max(0, r.bottom - rects[i].bottom);
        for (let j = 0; j < i; j++) if (alpha[j] > .02) px = Math.max(px, Math.min(r.bottom, rects[j].bottom) - Math.max(r.top, rects[j].top));
        if (px > .5) note(n, o, Math.min(px, r.height), i + ":" + el.textContent.slice(0, 14));
      });
    });
    const sheet = document.querySelector(".prism-card.is-open"), intro = sheet && sheet.querySelector(".prism-intro");
    if (intro) {
      const s = sheet.getBoundingClientRect(), o = op(intro, document.body);
      if (o >= .02) Array.from(intro.children).forEach(el => { const r = el.getBoundingClientRect(), px = Math.max(r.bottom - s.bottom, /^(P|H2)$/.test(el.tagName) ? r.right - s.right : 0); if (r.height && px > .5) note("카드 글", o, Math.min(px, r.height), el.tagName); });
    }
    document.title = (Object.keys(log).length ? "잘림 " + Object.keys(log).length : "잘림 없음") + " · " + frames + "프레임 · " + phase;
  }
  (function loop() { setTimeout(() => { if (document.querySelector(".prism-ready .notes")) audit(); requestAnimationFrame(loop); }, 0); })();

  const wait = ms => new Promise(r => setTimeout(r, ms * slow));
  const fire = (el, type, x, y, kind, more) => el.dispatchEvent(new PointerEvent(type, Object.assign({ bubbles: true, cancelable: true, pointerId: 7, isPrimary: true, pointerType: kind, clientX: x, clientY: y, button: type === "pointermove" ? -1 : 0, buttons: type === "pointerup" ? 0 : 1 }, more)));
  async function drag(el, kind, path, hold) {
    const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; let at = 0;
    fire(el, "pointerdown", x, y, kind);
    for (const to of path) { for (let i = 1; i <= 24; i++) { fire(el, "pointermove", x, y + at + (to - at) * i / 24, kind); await wait(16); } at = to; await wait(hold); }
    fire(el, "pointerup", x, y + at, kind);
  }
  async function play() {
    const box = document.getElementById("hero"), notes = box.querySelector(".notes"), cards = Array.from(notes.querySelectorAll(".note a"));
    const over = el => fire(el, "pointermove", 1, 1, "mouse", { buttons: 0 }), esc = () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    const press = el => el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
    await wait(1200);
    phase = "접힌 채"; await wait(400);
    phase = "올려서 펼치기"; over(cards[0]); await wait(1100);
    for (let i = 1; i < 4; i++) { phase = "다른 알림으로"; over(cards[i]); await wait(600); }
    phase = "떠나서 접기"; over(box); await wait(1500);
    phase = "빠르게 드나들기"; for (let k = 0; k < 4; k++) { over(cards[k]); await wait(130); over(box); await wait(330); } await wait(1200);
    phase = "손가락으로 끌기"; await drag(cards[0], "touch", [-40, -90, -150, -200, -300, -120, 20, 60], 200); await wait(1200);
    esc(); await wait(1000);
    phase = "키보드 초점"; for (let i = 0; i < 4; i++) { cards[i].focus({ focusVisible: true }); await wait(500); } cards[3].blur(); esc(); await wait(1200);
    phase = "카드 열기"; press(cards[0]); await wait(900); press(cards[1]); await wait(1100);
    const sheet = document.querySelector(".prism-card");
    phase = "카드 끌기"; await drag(sheet, "touch", [60, 120], 200); await wait(700);
    phase = "카드 닫기"; esc(); await wait(1300);
    phase = "다시 접기"; esc(); await wait(1200);
    const pre = document.createElement("pre"); pre.setAttribute("role", "status");
    pre.style.cssText = "position:fixed;top:4.5rem;left:8px;z-index:9999;font:11px/1.4 monospace;background:#fff;color:#000;padding:8px;max-width:95vw;white-space:pre-wrap";
    pre.textContent = "검사 끝 · " + frames + "프레임 · " + innerWidth + "px\n" + (Object.keys(log).map(k => k + ": 불투명도 " + log[k].o.toFixed(2) + ", " + log[k].px.toFixed(0) + "px (" + log[k].t + ")").join("\n") || "잘린 글자 없음");
    document.body.appendChild(pre); phase = "검사 끝";
  }
  window.addEventListener("load", () => { if (Q.has("play")) { (function go() { document.documentElement.classList.contains("prism-ready") ? play() : setTimeout(go, 100); })(); } });
})();
