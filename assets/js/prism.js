// 프리즘: 접힌 빛의 결. 홈의 첫 화면(_includes/hero.html)과 섹션 페이지의 머리(_includes/header.html)를 그린다.
//
//   홈      제목 끝이 결 뒤로 들어가고, 최신 글은 알림처럼 쌓인다. 마우스를 올리거나, 누르거나 끌어올리면
//           펼쳐진다. 올린 알림은 위의 알림을 밀며 소개를 보여 주고 결은 그 글의 섹션 색으로 물든다.
//           펼친 알림을 누르면 글 소개가 카드로 열린다.
//   섹션    결 한 겹이 글 하나다. 올리면 그 아래가 물러나며 소개가 보이고, 누르면 그 결이 펼쳐진다.
//           큰 제목은 스크롤하면 바 안의 자리로 작아진다 (iOS 큰 제목).
//
// 글은 전부 HTML에 있는 링크다. 이 파일은 그 위에 그림과 움직임을 얹을 뿐이라, 파일을 못 받거나 WebGL이
// 없으면 html.no-prism이 붙고 custom.css가 같은 링크를 목록으로 보여 준다. 새 탭으로 열기와 키보드의
// Enter는 언제나 글로 바로 간다.
// 움직임은 모두 스프링이고 독자가 움직일 때만 돈다: 멈추면 그리지 않는다. prefers-reduced-motion과
// 가벼운 모드(data-perf="lite")에서는 바로 끝 모습이 된다.

(function () {
  "use strict";

  const root = document.documentElement;
  const hero = document.getElementById("hero");
  const poster = document.querySelector(".poster");
  if (hero) handOverWordmark();
  if (!hero && !poster) return;

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  function calm() { return reduce.matches || root.getAttribute("data-perf") === "lite"; }
  function isDark() { return root.getAttribute("data-theme") === "dark"; }

  /* --- 홈: 바의 작은 워드마크는 큰 것이 지나간 뒤에 나온다 ----------------------- */

  function handOverWordmark() {
    const title = hero.querySelector(".hero-title");
    if (title && "IntersectionObserver" in window) {
      // 떠 있는 바의 아래쪽부터 센다. 한 번에 여러 기록이 오면 마지막 것이 지금의 위치다
      new IntersectionObserver(function (entries) {
        root.classList.toggle("hero-passed", !entries[entries.length - 1].isIntersecting);
      }, { rootMargin: "-72px 0px 0px 0px" }).observe(title);
    } else {
      root.classList.add("hero-passed");
    }
    // 그때까지 바의 유리는 워드마크가 들어올 빈 왼쪽을 빼고 메뉴만 감싼다 (custom.css의 .nav-on-hero)
    const nav = document.querySelector(".nav-on-hero"), menu = nav && nav.querySelector(".navbar-nav");
    function cutNav() {
      if (!menu || !menu.offsetWidth) return;
      const cut = menu.getBoundingClientRect().left - nav.getBoundingClientRect().left - 8;
      nav.style.setProperty("--nav-cut", Math.max(Math.round(cut), 0) + "px");
    }
    cutNav();
    window.addEventListener("resize", cutNav);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(cutNav);
  }

  /* --- 색: 글 종류마다 깊은 색 넷, 가운데, 밝은 이웃, 끝 색 넷 ---------------------- */

  const PEARL = {
    n: { deep: ["#ECEFF4", "#F1F2F5", "#E8ECF3", "#EFF1F4"], mid: "#DDE3EC", light: "#D3DCE9", glow: ["#DEDAEB", "#DBEAEF", "#EEE0E8", "#E5EDE5"] },
    p: { deep: ["#EFECF2", "#F2F0F3", "#EBEAF2", "#F3EEF1"], mid: "#E3DEE9", light: "#DBD5E5", glow: ["#EDDCE5", "#DCE0ED", "#F0E4DC", "#E3EEEE"] },
    a: { deep: ["#EAF3F0", "#EFF5F1", "#E8F2F2", "#F2F5ED"], mid: "#DBEBE5", light: "#D1E5DE", glow: ["#EEECDA", "#DCE9ED", "#EEE4D9", "#E4EBD9"] },
    b: { deep: ["#F4EFEB", "#F5F2EC", "#F3ECEA", "#F2F0EA"], mid: "#EBE2D9", light: "#E5D9CC", glow: ["#F1E8D0", "#ECD9D5", "#E7E3D2", "#EFE0D2"] },
    // 홈: 뉴스레터의 파랑에서 논문리뷰의 라일락, 분홍으로
    home: { deep: ["#EFF0F4"], mid: "#DDE3EC", light: "#DBD5E5", glow: ["#EEE0E8"] }
  };
  function rgb(hex) { return [1, 3, 5].map(function (i) { return parseInt(hex.slice(i, i + 2), 16) / 255; }); }
  function lin(c) { return c.map(function (v) { return Math.pow(v, 2.2); }); }
  function mix(a, b, t) { return a.map(function (v, i) { return v + (b[i] - v) * t; }); }
  // i번째 글의 네 색: 이웃한 결끼리 색이 겹치지 않는다
  function tones(kind, i) {
    const c = PEARL[kind] || PEARL.n;
    const deep = rgb(c.deep[i % c.deep.length]);
    return { deep: lin(deep), mid: lin(mix(deep, rgb(c.mid), .58)), light: lin(rgb(c.light)), glow: lin(rgb(c.glow[(i * 3 + 1) % c.glow.length])) };
  }
  function palette(kind, i) {
    const c = PEARL[kind] || PEARL.n;
    return [c.deep[i % c.deep.length], c.mid, c.light, c.glow[(i * 3 + 1) % c.glow.length]].map(function (hex) { return lin(rgb(hex)); });
  }

  /* --- 그림 ------------------------------------------------------------------- */

  // 결의 모양은 셰이더와 아래의 crest()/edge()가 똑같이 계산한다: 한쪽을 바꾸면 다른 쪽도 바꾼다.
  // 앞 겹부터 보면서 덮인 점에서 멈춘다: 여덟 겹을 다 칠하고 덮으면 내장 그래픽에서 초당 열 장도 못 그린다.
  // left는 뒤쪽이 아직 비치는 정도(앞 겹들의 그늘까지 곱한 값). 색 유니폼은 이미 선형 값이다 (lin()).
  const UNIT = 900; // 섹션 결의 두께와 그늘을 재는 단위 (px)
  const VERT = "attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0.,1.);}";
  const FRAG = [
    "precision highp float;",
    "varying vec2 v;",
    "uniform vec2 uRes, uPoint;",
    "uniform float uBands, uDark, uSky, uTurn, uOff, uSeed, uUnit, uCount, uOpen, uNarrow;",
    "uniform vec3 uPal[4], uPage, uDeep[8], uMid[8], uLight[8], uGlow[8];",
    "uniform float uY[8], uSlope[8];",
    "float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}",
    // 가장자리에 도는 무지갯빛, 옅게
    "vec3 spectrum(float t){return mix(vec3(1.),.5+.5*cos(6.2832*(t+vec3(0.,.33,.67))),.36);}",
    // 결이 드리우는 그늘: 회색이 아니라 그 결의 색이 섞인 옅은 푸른빛, 닿는 자리만 가늘게 진하다
    "vec3 shade(vec3 t,float d){vec3 k=mix(vec3(.9),t/max(max(max(t.r,t.g),t.b),.01),.67)*vec3(.541,.560,.685);",
    " return mix(vec3(1.),k,.62*(.62*exp(-d/.060)+.38*exp(-d/.010)));}",
    "vec3 ramp(float t){t=fract(t*.5)*2.;t=t>1.?2.-t:t;t*=4.;",
    " vec3 a=uPal[0],b=uPal[1],c=uPal[2],d=uPal[3];",
    " return t<1.?mix(a,b,smoothstep(0.,1.,t)):t<2.?mix(b,c,smoothstep(0.,1.,t-1.)):t<3.?mix(c,d,smoothstep(0.,1.,t-2.)):mix(d,vec3(1.),smoothstep(0.,1.,t-3.));}",

    // 홈과 카드: 기울어진 결 여덟 겹
    "vec3 folds(){",
    " vec3 sum=vec3(0.),left=vec3(1.),top=uPal[0],light=uPal[2],hot=mix(light,vec3(1.),.35);",
    " vec2 p=(v-.5)*vec2(max(uRes.x/uRes.y,.75),1.);",
    " float r=(.50+.10*sin(uSeed*3.1))*uTurn,aa=1.6/uRes.y;p=mat2(cos(r),-sin(r),sin(r),cos(r))*p;",
    " for(int i=7;i>=0;i--){float f=float(i)/7.;",
    "  float x=p.x+(uPoint.x-.5)*.12*(1.-.6*f),a1=x*1.45+uSeed*2.+f*2.3,a2=x*3.3+f*5.1+uSeed*5.;",
    "  float y=mix(.34,-.80,f)*.92-uOff+.17*sin(a1)+.055*sin(a2)+(uPoint.y-.5)*.04*(1.-f);",
    "  float dy=.2465*cos(a1)+.1815*cos(a2),d=(p.y-y)/sqrt(1.+dy*dy);",
    "  if(d<aa){float e=min(d,0.),a=smoothstep(aa,-aa,d);",
    "   vec3 c=ramp(.27+f*1.05+.15*sin(x*1.25+f*3.4+uSeed)-e*.55)*(.94+.13*smoothstep(-.6,.9,dy));",
    "   c=mix(c,spectrum(x*.9+f*.37+e*3.2),.75*exp(e/.030)+.20*exp(e/.16));",
    "   c=mix(c,hot,.34*exp(e/.050));c=mix(c,mix(hot,vec3(1.),.55),.62*exp(e/.009));",
    "   sum+=left*a*c*mix(1.,.78,uDark*uSky);left*=1.-a;}",
    "  if(d<=-aa)return sum;",
    "  if(d>=0.&&d<.5)left*=shade(light,d);}",
    " return sum+left*mix(mix(top*.95,mix(top,vec3(1.),.45),1.-v.y),uPage,uSky);}",

    // 섹션: 글마다 한 겹, 마지막 가장자리 아래는 다시 바탕
    "vec3 bands(){",
    " float x=v.x,y=(1.-v.y)*uRes.y/uUnit,aa=.8/uUnit;vec3 sum=vec3(0.),left=vec3(1.);",
    " for(int i=7;i>=0;i--){float f=float(i);if(f>uCount+.5)continue;",
    "  float a1=x*3.1+f*.42+uSeed+(uPoint.x-.5)*.7,a2=x*7.3-f*.8+uSeed*2.;",
    "  float cy=uY[i]-uSlope[i]*x+.030*sin(a1)+.009*sin(a2);",
    "  float dy=(-uSlope[i]+.093*cos(a1)+.0657*cos(a2))*uUnit/uRes.x,d=(y-cy)/sqrt(1.+dy*dy);",
    "  bool last=f>uCount-.5;vec3 c2=last?uPal[2]:uLight[i];",
    "  if(d>-aa){float e=max(d,0.),a=smoothstep(-aa,aa,d);vec3 c=uPage;",
    "   if(!last){float k=clamp(e/(.17+uOpen*.95),0.,1.4);",
    "    float m=k*.55+(x-mix(.35+.10*uOpen,.60+.34*uOpen,uNarrow))*mix(1.05,1.25,uNarrow)+.07*sin(x*5.+f*1.7+uSeed)",
    "     +uOpen*.80*smoothstep(.50,.92,e+.10*(x-.5));",
    "    c=mix(uDeep[i],uMid[i],smoothstep(-.25,.42,m));",
    "    c=mix(c,c2,smoothstep(.38,.66,m));c=mix(c,uGlow[i],smoothstep(.60,.92,m));",
    "    c=mix(c,spectrum(x*1.1+f*.31-e*4.),(.70*exp(-e/.016)+.26*exp(-e/.09))*smoothstep(-.1,.75,x));",
    "    c=mix(c,mix(c2,vec3(1.),.30+.5*x),(.34+.30*x)*exp(-e/.0045)+.10*exp(-e/.030)*smoothstep(.45,1.,x));",
    "    c*=mix(1.,.78,uDark);}",
    "   sum+=left*a*c;left*=1.-a;}",
    "  if(d>=aa)return sum;",
    "  if(d<=0.&&d>-.5)left*=shade(c2,-d);}",
    " return sum+left*uPage;}",

    "void main(){vec3 c=uBands>.5?bands():folds();",
    " gl_FragColor=vec4(pow(max(c,0.),vec3(1./2.2))+(hash(v*uRes)-.5)*.018,1.);}"
  ].join("\n");

  // WebGL 캔버스 하나로 그려서 보이는 캔버스에 옮긴다: 홈은 배경과 카드, 두 군데에 그린다
  const press = document.createElement("canvas");
  const gl = press.getContext("webgl", { antialias: false, depth: false });
  let program = null, places = {};
  function compile() {
    if (!gl) return false;
    const p = gl.createProgram();
    [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]].forEach(function (s) {
      const sh = gl.createShader(s[0]);
      gl.shaderSource(sh, s[1]);
      gl.compileShader(sh);
      gl.attachShader(p, sh);
    });
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return false;
    gl.useProgram(p);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(p, "a");
    gl.enableVertexAttribArray(a);
    gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    program = p;
    places = {};
    return true;
  }
  if (!compile()) { root.classList.add("no-prism"); return; }
  press.addEventListener("webglcontextlost", function (e) { e.preventDefault(); program = null; });
  press.addEventListener("webglcontextrestored", function () { if (compile()) kick(); });

  function at(name) { return name in places ? places[name] : (places[name] = gl.getUniformLocation(program, name)); }
  // 한 점에 몇 화소로 그릴지. 부드러운 그라데이션이라 1.5배면 충분하고, 움직이는 동안에는 1배에 화소 수도
  // 묶어 둔다(큰 모니터). 멈추면 선명하게 한 번 더 그린다
  let moving = false;
  function density(width, height) {
    const most = moving ? 1 : Math.min(window.devicePixelRatio || 1, 1.5);
    return Math.min(most, Math.sqrt((moving ? 1.6e6 : 5e6) / (width * height)));
  }
  // o의 값은 이름 그대로 유니폼이 된다: 수, 길이 2의 점, vec3들의 배열
  function paint(canvas, width, height, o) {
    if (!program) return;
    const k = density(width, height), w = Math.max(Math.round(width * k), 1), h = Math.max(Math.round(height * k), 1);
    if (press.width < w || press.height < h) {
      press.width = Math.max(press.width, w);
      press.height = Math.max(press.height, h);
    }
    gl.viewport(0, 0, w, h);
    gl.uniform2f(at("uRes"), w, h);
    gl.uniform3fv(at("uPage"), lin(rgb(isDark() ? "#000000" : "#F5F5F7")));
    gl.uniform1f(at("uDark"), isDark() ? 1 : 0);
    Object.keys(o).forEach(function (k) {
      const x = o[k];
      if (typeof x === "number") gl.uniform1f(at(k), x);
      else if (k === "uPoint") gl.uniform2f(at(k), x[0], x[1]);
      else if (typeof x[0] === "number") gl.uniform1fv(at(k + "[0]"), x);
      else gl.uniform3fv(at(k + "[0]"), [].concat.apply([], x));
    });
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    canvas.getContext("2d").drawImage(press, 0, press.height - h, w, h, 0, 0, w, h);
  }

  /* --- 스프링: 반응 시간과 감쇠비로 정하고, 목표가 바뀌어도 속도를 이어받는다 ----------- */

  const springs = [];
  let raf = 0, last = 0, late = 0, view = null;
  function Spring(x, response, damping) {
    this.x = this.t = x;
    this.v = 0;
    this.r = response;
    this.d = damping || 1;
    springs.push(this);
  }
  Spring.prototype.to = function (t, v) {
    this.t = t;
    if (v !== undefined) this.v = v;
    if (calm()) { this.x = t; this.v = 0; }
    kick();
  };
  Spring.prototype.set = function (x) { this.x = this.t = x; this.v = 0; kick(); };
  Spring.prototype.step = function (dt) {
    if (this.x === this.t && !this.v) return false;
    const w = 2 * Math.PI / this.r, n = Math.max(1, Math.ceil(dt / .004)), h = dt / n;
    for (let i = 0; i < n; i++) {
      this.v += (-w * w * (this.x - this.t) - 2 * this.d * w * this.v) * h;
      this.x += this.v * h;
    }
    const size = Math.max(Math.abs(this.t), 1);
    if (Math.abs(this.x - this.t) < 3e-4 * size && Math.abs(this.v) < 3e-3 * size) { this.x = this.t; this.v = 0; }
    return true;
  };
  function kick() { if (!raf && view) { last = performance.now(); raf = requestAnimationFrame(tick); } }
  function tick(now) {
    raf = 0;
    const gap = Math.max(now - last, 0);
    last = now;
    // 페이지를 막 열어 바쁠 때처럼 프레임이 잇달아 늦으면 끊기는 움직임 대신 바로 끝 모습으로 간다
    late = gap > 60 ? late + 1 : 0;
    moving = false;
    springs.forEach(function (s) {
      if (late > 3) { s.x = s.t; s.v = 0; }
      moving = s.step(Math.min(gap / 1000, .1)) || moving;
    });
    view.draw();
    if (moving && !raf) raf = requestAnimationFrame(tick);
  }

  // 스크롤만으로는 그림이 바뀌지 않는다: 제목만 옮긴다
  let scrollRaf = 0;
  function scrolled() {
    if (scrollRaf || !view || !view.scroll) return;
    scrollRaf = requestAnimationFrame(function () { scrollRaf = 0; view.scroll(); });
  }

  // 끝을 넘겨 끌면 고무줄처럼 덜 따라온다
  function rubber(d, size) { return (1 - 1 / (d * .55 / size + 1)) * size; }

  // 끌기: 5px 넘게 움직여야 끌기로 보고, 끝난 자리의 클릭은 삼킨다
  function onDrag(el, on) {
    let id = null, sx, sy, lx, ly, lt, vx, vy, moved;
    el.addEventListener("pointerdown", function (e) {
      if (e.button || !e.isPrimary) return;
      id = e.pointerId;
      sx = lx = e.clientX;
      sy = ly = e.clientY;
      lt = e.timeStamp;
      vx = vy = 0;
      moved = false;
    });
    window.addEventListener("pointermove", function (e) {
      if (e.pointerId !== id) return;
      const dx = e.clientX - sx, dy = e.clientY - sy, dt = Math.max(e.timeStamp - lt, 1);
      vx = vx * .4 + .6 * (e.clientX - lx) / dt * 1000;
      vy = vy * .4 + .6 * (e.clientY - ly) / dt * 1000;
      lx = e.clientX;
      ly = e.clientY;
      lt = e.timeStamp;
      if (!moved && Math.hypot(dx, dy) > 5) {
        moved = true;
        if (on.start) on.start();
      }
      if (moved) on.move(dx, dy);
    });
    function end(e) {
      if (e.pointerId !== id) return;
      id = null;
      if (!moved) return;
      const quit = e.type === "pointercancel";
      if (quit || e.timeStamp - lt > 90) vx = vy = 0;
      if (!quit) {
        const swallow = function (c) { c.preventDefault(); c.stopPropagation(); };
        window.addEventListener("click", swallow, { capture: true, once: true });
        setTimeout(function () { window.removeEventListener("click", swallow, true); }, 0);
      }
      on.end(quit ? 0 : e.clientX - sx, quit ? 0 : e.clientY - sy, vx, vy);
    }
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
    el.addEventListener("dragstart", function (e) { e.preventDefault(); });
  }

  // 그냥 누른 마우스나 손가락만 가로챈다. 새 탭으로 열기와 키보드(detail 0)는 글로 바로 간다
  function isPlainPress(e) {
    return e.button === 0 && e.detail > 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey;
  }

  function make(tag, cls, parent) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (parent) parent.appendChild(el);
    return el;
  }
  // 글 소개: 제목, 날짜, 설명, 글로 가는 버튼. 제목과 버튼은 custom.js의 제목 이어 붙이기가 찾는다
  function fillIntro(box, post) {
    box.textContent = "";
    make("h2", "prism-title", box).textContent = post.title;
    const time = make("time", "", box);
    time.dateTime = post.iso;
    time.textContent = post.date;
    if (post.desc) make("p", "", box).textContent = post.desc;
    const go = make("a", "prism-go", box);
    go.href = post.href;
    go.textContent = "읽기";
    go.setAttribute("aria-label", post.title + " 읽기");
    return go;
  }
  function readPost(a) {
    const time = a.querySelector("time");
    return { href: a.href, kind: a.dataset.kind, title: a.dataset.title, desc: a.dataset.desc || "", iso: time ? time.dateTime : "", date: a.dataset.date || "" };
  }

  // 마우스를 따라 결이 조금 기운다. touch면 손가락이 닿은 쪽으로도 기운다
  const point = [new Spring(.25, .7), new Spring(.45, .7)];
  function followPointer(el, touch) {
    function follow(e) {
      if (e.pointerType !== "mouse" && !touch || calm()) return;
      const r = el.getBoundingClientRect();
      point[0].to((e.clientX - r.left) / r.width);
      point[1].to(1 - (e.clientY - r.top) / r.height);
    }
    el.addEventListener("pointermove", follow);
    if (touch) el.addEventListener("pointerdown", follow);
  }

  /* --- 섹션 페이지: 결마다 글 ------------------------------------------------------ */

  function foldsView(box) {
    const list = box.querySelector(".folds");
    const links = Array.from(list.querySelectorAll(".fold-link")), n = links.length;
    const title = box.querySelector(".poster-title"), sub = box.querySelector(".poster-sub"), below = sub || box.querySelector(".poster-lead");
    const nav = document.querySelector(".navbar-custom"), brand = nav.querySelector(".navbar-brand");
    const large = window.matchMedia("(min-width: 992px)");
    const posts = links.map(function (a) { return Object.assign(readPost(a), { short: a.querySelector(".fold-title").textContent, label: a.querySelector(".fold-date").textContent }); });
    const colors = posts.map(function (p, i) { return tones(p.kind, i); });
    // 섹션마다 다른 물결. kind가 없는 아카이브와 태그는 rest
    const seed = { a: 3.2, n: 2.62, p: 4.7, b: 3.9, rest: 6.1 }[box.dataset.kind || "rest"];

    const canvas = make("canvas", "prism-art");
    canvas.setAttribute("aria-hidden", "true");
    box.insertBefore(canvas, box.firstChild);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "fold-lines");
    svg.setAttribute("aria-hidden", "true");
    box.appendChild(svg);
    const leaf = make("div", "fold-leaf", box);

    let W = 0, H = 0, narrow = false, slope = 0, tops = [], open = -1, hover = -1, room = 0;
    let rows = [], home = null, held = 0, barUntil = 0;
    const y = [], lift = [];
    for (let i = 0; i <= n; i++) y.push(new Spring(0, .62 + i * .035, .86));
    for (let i = 0; i < n; i++) lift.push(new Spring(0, .38, .95));
    const opened = new Spring(0, .5, .9);

    // i번째 결의 가장자리 (px): 셰이더의 cy와 같다. 아래로 갈수록 눕는다
    function slopeOf(i) { return slope * (1 - .55 * i / n); }
    function wave(x, i, px) {
      return UNIT * (.030 * Math.sin(x * 3.1 + i * .42 + seed + (px - .5) * .7) + .009 * Math.sin(x * 7.3 - i * .8 + seed * 2));
    }
    function edge(x, i) { return y[i].x - slopeOf(i) * x + wave(x, i, point[0].x); }
    // 첫 결이 제목과 부제를 덮지 않는 가장 큰 기울기: 다크 모드에서는 흰 글자라 밝은 결과 겹치면 안 보인다
    function clearSlope(most, top) {
      const words = [[title.offsetLeft + title.offsetWidth, title.offsetTop + title.offsetHeight * .93]];
      if (below) {
        const range = document.createRange(), left = box.getBoundingClientRect().left;
        range.selectNodeContents(below);
        words.push([range.getBoundingClientRect().right - left, below.offsetTop + below.offsetHeight + (sub ? 0 : 14)]);
      }
      return words.reduce(function (m, w) {
        const right = w[0] / W;
        for (let x = right; x > .1; x -= .04) m = Math.min(m, (top + Math.min(wave(x, 0, 0), wave(x, 0, 1)) - w[1] - 2) / x);
        return m;
      }, most);
    }

    const pen = document.createElement("canvas").getContext("2d");
    function fitText(text, size, weight, width) {
      pen.font = weight + " " + size + "px \"Pretendard Variable\", Pretendard, sans-serif";
      function wide(s) { return pen.measureText(s).width - s.length * size * .03; }
      if (wide(text) <= width) return text;
      let cut = text;
      while (cut && wide(cut + "…") > width) cut = cut.slice(0, -1);
      return cut.trim() + "…";
    }
    function line(id, cls, size, parts, start) {
      const ns = "http://www.w3.org/2000/svg";
      const path = document.createElementNS(ns, "path"), text = document.createElementNS(ns, "text"), run = document.createElementNS(ns, "textPath");
      path.id = id;
      path.setAttribute("fill", "none");
      text.setAttribute("class", cls);
      text.setAttribute("font-size", size);
      run.setAttribute("href", "#" + id);
      run.setAttribute("startOffset", start);
      parts.forEach(function (p) {
        const t = document.createElementNS(ns, "tspan");
        t.textContent = p.text;
        if (p.cls) t.setAttribute("class", p.cls);
        if (p.size) t.setAttribute("font-size", p.size);
        if (p.dx) t.setAttribute("dx", p.dx);
        run.appendChild(t);
      });
      text.appendChild(run);
      svg.appendChild(path);
      svg.appendChild(text);
      return { path: path, text: text };
    }

    function layout(again) {
      const css = getComputedStyle(box);
      const w = box.clientWidth, h = box.clientHeight, first = !W;
      if (w === W && h === H && !again) return;
      W = w;
      H = h;
      narrow = window.innerWidth < 768;
      room = parseFloat(css.getPropertyValue("--fold-room"));
      const gap = list.offsetHeight / n, top = list.offsetTop, start = parseFloat(css.paddingLeft);
      slope = clearSlope(narrow ? W * .22 : Math.min(W * .155, 240), top);
      tops = y.map(function (s, i) { return top + i * gap; });
      if (first) y.forEach(function (s, i) { s.x = calm() ? tops[i] : H + 90 + i * 45; });
      const size = narrow ? 19 : Math.min(Math.max(W * .0215, 21), 31), small = narrow ? 13.5 : 16.5;
      svg.setAttribute("viewBox", "0 0 " + W + " " + H);
      svg.textContent = "";
      rows = posts.map(function (p, i) {
        // 앞의 이름표는 날짜보다 길 수 있다 (소개의 섹션 이름)
        pen.font = "600 " + size * .62 + "px \"Pretendard Variable\", Pretendard, sans-serif";
        const width = W * (narrow ? .92 : .76) - start - Math.max(size * 2.4, pen.measureText(p.label).width + size * .8);
        return {
          title: line("fold-t" + i, "fold-name", size, [
            { text: p.label, cls: "fold-day", size: size * .62 },
            { text: fitText(p.short, size, 800, width), dx: size * .55 }
          ], start),
          desc: p.desc ? line("fold-d" + i, "fold-note", small, [{ text: fitText(p.desc, small, 500, W * .62) }], start) : null
        };
      });
      // 큰 제목이 쉬는 자리: 넓은 화면에서는 custom.css가 고정해 두고, 스크롤만큼 바 쪽으로 옮긴다
      home = { x: title.offsetLeft, y: title.offsetTop, size: parseFloat(getComputedStyle(title).fontSize) };
      place();
      if (open >= 0) fitLeaf();
    }

    function place(velocity) {
      const raised = narrow ? 118 : 138;
      y.forEach(function (s, i) {
        let t = tops[i] + (hover >= 0 && i > hover ? room : 0);
        // 펼친 결은 위로 올라와 앞의 결을 덮고, 뒤의 결은 마지막 가장자리 아래로 숨는다
        if (open >= 0 && i < n) t = i < open ? tops[i] : i === open ? raised + slopeOf(i) * .12 : tops[n] + 60;
        s.to(t, i === open ? velocity : undefined);
      });
      lift.forEach(function (s, i) { s.to(open < 0 && hover === i ? 1 : 0); });
      opened.to(open >= 0 ? 1 : 0);
      if (open < 0) cutLinks();
    }
    // 링크를 결의 모양대로 오려, 보이는 결이 곧 누르는 자리가 되게 한다. 움직이는 동안에도 누를 수 있게
    // 지금 자리가 아니라 도착할 자리로 오린다
    function cutLinks() {
      function side(i) {
        return Array.from({ length: 17 }, function (_, k) {
          const x = k / 16;
          return (x * W).toFixed(0) + "px " + (y[i].t - slopeOf(i) * x + wave(x, i, point[0].t)).toFixed(0) + "px";
        });
      }
      links.forEach(function (a, i) { a.style.clipPath = "polygon(" + side(i).concat(side(i + 1).reverse()).join(",") + ")"; });
    }
    function setHover(i) { if (open < 0 && i !== hover) { hover = i; place(); } }

    // 펼친 결 안에 소개가 다 들어가도록 글자를 줄인다
    function leafTop() { return edge(.1, open) + (narrow ? 58 : 76); }
    function fitLeaf() {
      const free = tops[n] - (narrow ? 118 : 138) - (narrow ? 58 : 76) - 30;
      for (let k = 1; k >= .55; k -= .05) {
        leaf.style.setProperty("--fit", k.toFixed(2));
        if (leaf.offsetHeight <= free) break;
      }
    }
    function openFold(i) {
      open = i;
      hover = -1;
      const go = fillIntro(leaf, posts[i]);
      list.inert = true;
      box.classList.add("is-open");
      fitLeaf();
      place();
      leaf.style.visibility = "visible"; // 숨어 있으면 초점을 받지 못한다
      go.focus({ preventScroll: true });
      // 아래쪽 결을 눌렀으면 소개가 보이는 데까지 올라간다
      if (box.getBoundingClientRect().top < -60) window.scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" });
    }
    function closeFold(velocity) {
      if (open < 0) return;
      const i = open;
      open = -1;
      list.inert = false;
      box.classList.remove("is-open");
      place();
      if (velocity) y[i].v = velocity;
      links[i].focus({ preventScroll: true });
      if (!links[i].matches(":focus-visible")) links[i].blur();
    }

    links.forEach(function (a, i) {
      a.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") setHover(i); });
      a.addEventListener("focus", function () {
        if (!a.matches(":focus-visible")) return;
        rows[i].title.text.classList.add("is-focus");
        setHover(i);
      });
      a.addEventListener("blur", function () {
        rows[i].title.text.classList.remove("is-focus");
        if (hover === i) setHover(-1);
      });
      a.addEventListener("click", function (e) {
        // 태그처럼 이 페이지 안으로 가는 링크는 그냥 간다
        if (!isPlainPress(e) || a.hash && a.pathname === location.pathname) return;
        e.preventDefault();
        openFold(i);
      });
    });
    list.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") setHover(-1); });
    box.addEventListener("click", function (e) { if (open >= 0 && !e.target.closest("a")) closeFold(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeFold(); });
    onDrag(box, {
      move: function (dx, dy) {
        if (open < 0) return;
        y[open].set(held + (dy > 0 ? dy : -rubber(-dy, H)));
        opened.set(Math.max(0, 1 - Math.max(0, dy) / 420));
      },
      start: function () { if (open >= 0) held = y[open].x; },
      end: function (dx, dy, vx, vy) {
        if (open < 0) return;
        if (dy + vy * .2 > 150 || dy < -90) closeFold(vy);
        else place(vy);
      }
    });
    followPointer(box);
    // 스크롤하면 바가 조금 작아진다: 그동안 제목의 자리도 따라간다
    nav.addEventListener("transitionrun", function () { barUntil = performance.now() + 500; scrolled(); });
    nav.addEventListener("transitionend", scrolled);

    // iOS 큰 제목: 스크롤한 만큼 바 안, 워드마크 옆자리로 작아진다
    function drawTitle(scroll, faded) {
      title.style.opacity = 1 - faded;
      if (!large.matches) {
        title.style.transform = "";
        if (sub) sub.style.opacity = 1 - faded;
        return;
      }
      const slot = brand.getBoundingClientRect(), small = 17;
      const x = slot.right + 14, top = slot.top + slot.height / 2 - small * .5;
      // 먼저 작아지고, 바에 들어갈 크기가 된 뒤에 올라간다: 큰 글자가 바의 끝에 걸치지 않게
      const p = Math.min(scroll / 230, 1), e = 1 - Math.pow(1 - p, 1.6), q = Math.max(p - .55, 0) / .45, up = q * q * (3 - 2 * q);
      const k = Math.exp(Math.log(small / home.size) * e);
      title.style.transform = p ? "translate(" + (x - home.x) * e + "px," + (top - home.y) * up + "px) scale(" + k + ")" : "";
      if (sub) sub.style.opacity = Math.max(0, 1 - p * 3) * (1 - faded);
    }

    return {
      layout: layout,
      draw: function () {
        const o = opened.x, pad = [0, 0, 0];
        function each(key) { return Array.from({ length: 8 }, function (_, i) { return colors[i] ? colors[i][key] : pad; }); }
        function eight(f, rest) { return Array.from({ length: 8 }, function (_, i) { return i <= n ? f(i) : rest; }); }
        paint(canvas, W, H, {
          uBands: 1, uUnit: UNIT * density(W, H), uSeed: seed, uCount: n, uOpen: o, uNarrow: narrow ? 1 : 0, uPoint: [point[0].x, .5],
          uPal: palette(posts[n - 1].kind, 0), uDeep: each("deep"), uMid: each("mid"), uLight: each("light"), uGlow: each("glow"),
          uY: eight(function (i) { return y[i].x / UNIT; }, 9), uSlope: eight(function (i) { return slopeOf(i) / UNIT; }, 0)
        });
        const under = narrow ? 31 : 44, more = narrow ? 24 : 31;
        rows.forEach(function (r, i) {
          let a = "", b = "";
          for (let k = 0; k <= 26; k++) {
            const x = k / 26, py = edge(x, i) + under, at = (k ? "L" : "M") + (x * W).toFixed(1) + " ";
            a += at + py.toFixed(1);
            b += at + (py + more).toFixed(1);
          }
          r.title.path.setAttribute("d", a);
          // 아래에서 올라오는 동안에는 글자가 머리의 아래 끝에 잘리지 않을 만큼 올라온 뒤에 나온다
          const risen = Math.min(1, Math.max(0, (H - edge(0, i) - under - 12) / 20));
          r.title.text.style.opacity = Math.max(0, 1 - o * 2.4) * risen;
          if (!r.desc) return;
          r.desc.path.setAttribute("d", b);
          r.desc.text.style.opacity = Math.max(0, lift[i].x * 1.6 - .6) * Math.max(0, 1 - o * 3);
        });
        leaf.style.visibility = o > .02 ? "visible" : "hidden";
        leaf.style.opacity = Math.max(0, (o - .45) / .55);
        if (open >= 0) leaf.style.transform = "translateY(" + leafTop() + "px)";
        this.scroll();
      },
      scroll: function () {
        drawTitle(Math.max(window.scrollY, 0), Math.min(1, opened.x * 2.2));
        if (performance.now() < barUntil) scrolled();
      }
    };
  }

  /* --- 홈: 잠금 화면 --------------------------------------------------------------- */

  // 기울어진 결의 가장자리 높이 (아래에서부터 0~1). 셰이더의 folds()와 같다
  function crest(seed, aspect, off, turn, x, f, px, py) {
    const r = (.5 + .1 * Math.sin(seed * 3.1)) * turn, c = Math.cos(r), s = Math.sin(r), ux = (x - .5) * Math.max(aspect, .75);
    let lo = -2, hi = 2;
    for (let i = 0; i < 22; i++) {
      const m = (lo + hi) / 2, uy = m - .5, qx = c * ux + s * uy + (px - .5) * .12 * (1 - .6 * f), qy = c * uy - s * ux;
      const y = (.34 - 1.14 * f) * .92 - off + .17 * Math.sin(qx * 1.45 + seed * 2 + f * 2.3) + .055 * Math.sin(qx * 3.3 + f * 5.1 + seed * 5) + (py - .5) * .04 * (1 - f);
      if (qy > y) hi = m; else lo = m;
    }
    return (lo + hi) / 2;
  }
  // 앞의 네 겹 가운데 가장 높은 가장자리 (뒤의 네 겹은 늘 그 아래다)
  function skyline(s, aspect, x, px, py) {
    let m = -9;
    for (let f = 0; f < 4; f++) m = Math.max(m, crest(s.seed, aspect, s.off, s.turn, x, f / 7, px, py));
    return m;
  }

  function lockView(box) {
    const title = box.querySelector(".hero-title"), words = title.querySelectorAll(".wordmark-word"), space = title.querySelector(".wordmark-space");
    const notes = box.querySelector(".notes"), items = Array.from(notes.querySelectorAll(".note")), n = items.length;
    const links = items.map(function (el) { return el.querySelector("a"); });
    const descs = links.map(function (a) { return a.querySelector(".note-desc"); });
    const canvas = make("canvas", "prism-art");
    canvas.setAttribute("aria-hidden", "true");
    box.insertBefore(canvas, box.firstChild);

    let W = 0, H = 0, scene = null, box0 = null, tall = 0, step = 0, rooms = [], pads = [], held = 0;
    const rise = new Spring(calm() ? 1 : 0, 1.25), jolt = new Spring(0, .5, .5), fan = new Spring(0, .5, .84);
    if (!calm()) rise.t = 1;
    const lift = items.map(function () { return new Spring(0, .38, .95); });
    const tints = links.map(function (a, i) { return palette(a.dataset.kind, i); });

    // 결의 자리를 고른다: 제목의 앞쪽은 다 보이고 끝 글자만 결 뒤로 들어가는 것 가운데 가장 많이 걸치는 것
    function findScene() {
      const o = box.getBoundingClientRect(), a = words[0].getBoundingClientRect(), b = words[words.length - 1].getBoundingClientRect();
      const size = parseFloat(getComputedStyle(title).fontSize), aspect = W / H;
      const twoLines = b.top - a.top > size * .4;
      const base1 = space.getBoundingClientRect().bottom - o.top, base2 = base1 + b.top - a.top;
      const left = ((twoLines ? b : a).left - o.left) / W, right = (b.right - o.left) / W;
      const clear = 1 - (base2 + size * .05) / H, dip = 1 - (base2 - size * .30) / H, cap = twoLines ? 1 - (base1 + size * .04) / H : 9;
      const turn = twoLines ? .62 : .36;
      let best = null;
      for (let k = 0; k < 34; k++) {
        for (let off = -.36; off < .7; off += .02) {
          const s = { seed: 3.2 + k * .37, off: off, turn: turn };
          let fits = true, low = 9, hit = -9;
          for (let j = 0; j <= 14 && fits; j++) {
            const x = j / 14, m = skyline(s, aspect, x, .5, .5);
            if (m > cap) fits = false;
            if (x > left - .03 && x < right + .01) {
              if (m > (x < left + (right - left) * .62 ? clear : dip)) fits = false;
              if (x > right - .22 * (right - left)) hit = Math.max(hit, m);
            }
            low = Math.min(low, m);
          }
          if (!fits) continue;
          const score = low * .6 + Math.min(hit - clear, .10) * 2.4;
          if (!best || score > best.score) best = { seed: s.seed, off: off, turn: turn, score: score };
          break; // 더 내리면 점수가 떨어질 뿐이다
        }
      }
      return best || { seed: 3.2, off: .3, turn: turn };
    }

    function layout(again) {
      const w = box.clientWidth, h = box.clientHeight;
      if (w === W && h === H && !again) return;
      W = w;
      H = h;
      scene = findScene();
      box0 = { x: title.offsetLeft, y: title.offsetTop };
      links.forEach(function (a) { a.style.height = ""; });
      tall = items[0].offsetHeight;
      step = tall + 9;
      // 소개를 다 보이려면 알림이 더 커져야 하는 만큼 (아래 여백까지)
      pads = descs.map(function (d) { return parseFloat(getComputedStyle(d).marginBottom); });
      rooms = descs.map(function (d, i) { return d.offsetTop + d.offsetHeight + pads[i] - tall; });
      kick();
    }

    /* 알림 */
    function spread(on, v) {
      fan.to(on ? 1 : 0, v);
      box.classList.toggle("is-spread", on);
      if (!on) setHover(-1);
    }
    // 섹션의 결과 같은 반응: 올린 알림의 소개가 보이고, 결은 한 번 출렁이며 그 글의 색으로 물든다
    let hover = -1, over = -1, leaving = 0;
    function setHover(i) {
      if (i === hover) return;
      hover = i;
      lift.forEach(function (s, k) { s.to(k === i ? 1 : 0); });
      if (i >= 0 && !calm()) { jolt.v += 3; kick(); }
    }
    // 마우스가 떠나면 접는다. 알림 사이의 틈을 지날 때는 접히지 않게 조금 기다린다
    function leave() {
      clearTimeout(leaving);
      leaving = setTimeout(function () {
        if (over < 0 && hover >= 0 && !card.isOpen() && !notes.querySelector(":focus-visible")) spread(false);
      }, 240);
    }
    box.addEventListener("pointermove", function (e) {
      if (e.pointerType !== "mouse" || e.buttons) return;
      const i = items.indexOf(e.target.closest(".note"));
      if (i === over) return;
      over = i;
      if (i < 0) { leave(); return; }
      spread(true);
      setHover(i);
    });
    box.addEventListener("pointerleave", function (e) {
      if (e.pointerType !== "mouse") return;
      over = -1;
      leave();
    });
    onDrag(notes, {
      start: function () { held = fan.x; },
      move: function (dx, dy) {
        const range = step * (n - 1), t = held - dy / range;
        fan.set(t > 1 ? 1 + rubber((t - 1) * range, H) / range : t < 0 ? -rubber(-t * range, H) / range : t);
      },
      end: function (dx, dy, vx, vy) { spread(fan.x - vy * .2 / 300 > .5, -vy / (step * (n - 1))); }
    });
    notes.addEventListener("click", function (e) {
      const a = e.target.closest("a");
      if (!a || !isPlainPress(e)) return;
      e.preventDefault();
      if (fan.t < .5) spread(true); else card.show(a);
    });
    notes.addEventListener("focusin", function (e) {
      if (!e.target.matches(":focus-visible")) return;
      spread(true);
      setHover(links.indexOf(e.target));
    });
    // Tab으로 빠져나가면 접는다. 카드를 닫고 초점만 거둘 때(relatedTarget 없음)는 펼친 채로 둔다
    notes.addEventListener("focusout", function (e) { if (e.relatedTarget && !notes.contains(e.relatedTarget) && !card.isOpen()) spread(false); });
    box.addEventListener("click", function (e) { if (!e.target.closest(".notes, .wordmark-space")) spread(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { if (card.isOpen()) card.hide(); else spread(false); }
      // 스페이스 바는 하던 대로 화면을 내리고, 워드마크의 ␣도 눌린다
      if (e.key !== " " || e.repeat || e.ctrlKey || e.metaKey || e.altKey || window.scrollY > H) return;
      const t = e.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT|BUTTON|A|SUMMARY|LABEL)$/.test(t.tagName))) return;
      pressSpace();
    });

    /* ␣을 누르면 키처럼 내려가고 결이 한 번 출렁인다 */
    let pressTimer = 0;
    function pressSpace() {
      if (calm()) return;
      box.classList.remove("is-pressed");
      void box.offsetWidth;
      box.classList.add("is-pressed");
      clearTimeout(pressTimer);
      pressTimer = setTimeout(function () { box.classList.remove("is-pressed"); }, 400);
      jolt.v += 9;
      kick();
    }
    space.addEventListener("click", pressSpace);
    followPointer(box, true);

    const card = cardOver(box, leave);

    return {
      layout: function (again) { layout(again); card.fit(); },
      draw: function () {
        const s = { seed: scene.seed, off: scene.off + (1 - rise.x) * .12 + jolt.x * .06, turn: scene.turn };
        const colors = lift.reduce(function (pal, l, i) {
          const t = Math.min(1, Math.max(0, l.x));
          return pal.map(function (c, k) { return mix(c, tints[i][k], t); });
        }, palette("home", 0));
        paint(canvas, W, H, { uBands: 0, uSky: isDark() ? 1 : 0, uSeed: s.seed, uOff: s.off, uTurn: s.turn, uPoint: [point[0].x, point[1].x], uPal: colors });
        // 제목을 결의 윗선까지만 남기고 오려 결 뒤로 들어간 것처럼 보이게 한다
        const cut = ["-20% -60%", "120% -60%"];
        for (let k = 40; k >= 0; k--) {
          const x = k / 40, y = (1 - skyline(s, W / H, x, point[0].x, point[1].x)) * H;
          cut.push((x * W - box0.x).toFixed(1) + "px " + (y - box0.y).toFixed(1) + "px");
        }
        title.style.clipPath = "polygon(" + cut.join(",") + ")";
        // 맨 아래 알림부터: 소개만큼 커진 알림이 그 위의 알림을 밀어 올린다
        let up = 0;
        for (let i = n - 1; i >= 0; i--) {
          const e = fan.x, q = Math.min(1, Math.max(0, e)), shut = i * 9, wide = -(n - 1 - i) * step + 9, k = 1 - i * .055, el = items[i];
          const grow = rooms[i] * Math.max(0, lift[i].x) * q;
          up += grow;
          links[i].style.height = tall + grow + "px";
          // 반쯤 잘린 글자가 보이지 않게: 소개는 알림이 그 글자를 다 담을 만큼 커진 뒤에, 뒤에 겹친 알림의
          // 제목은 앞 알림이 제목 위로 비켜난 뒤에 나온다
          descs[i].style.opacity = Math.max(0, Math.min(1, (grow - rooms[i]) / pads[i] + 1));
          links[i].style.setProperty("--clear", i ? Math.max(0, (q - .7) / .3) : 1);
          el.style.transform = "translateY(" + (shut + (wide - shut) * e - up) + "px) scale(" + (k + (1 - k) * q) + ")";
          el.style.opacity = i < 3 ? 1 : Math.max(0, Math.min(1, e * 2.5 - .3));
          el.style.zIndex = n - i;
        }
        card.draw();
      }
    };
  }

  // 알림이 그 자리에서 커져 카드가 되고, 아래로 끌거나 바깥을 누르면 제자리로 돌아간다
  function cardOver(box, closed) {
    const dim = make("div", "prism-dim", document.body), sheet = make("div", "prism-card", document.body);
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    const art = make("canvas", "", sheet), intro = make("div", "prism-intro", sheet), close = make("button", "prism-close", sheet);
    art.setAttribute("aria-hidden", "true");
    close.type = "button";
    close.setAttribute("aria-label", "닫기");
    const s = { x: new Spring(0, .46, .84), y: new Spring(0, .46, .84), w: new Spring(0, .46, .88), h: new Spring(0, .46, .88), r: new Spring(24, .46), o: new Spring(0, .4) };
    let from = null, post = null, index = 0, needW = 0, needH = 0;

    function target() {
      const vw = window.innerWidth, vh = window.innerHeight;
      if (vw < 768) return { x: 0, y: 0, w: vw, h: vh, r: 0 };
      const w = Math.min(820, vw - 80), h = Math.min(vh - 160, 640);
      return { x: (vw - w) / 2, y: (vh - h) / 2 + 20, w: w, h: h, r: 34 };
    }
    // 소개 글자를 피해 아래쪽에만 결이 오는 자리
    function drawArt(t) {
      const bottom = Math.min(.72, intro.offsetHeight / t.h), aspect = t.w / t.h, turn = aspect > .9 ? .7 : 1;
      let best = { seed: 1, off: .9, turn: turn };
      for (let k = 0; k < 8; k++) {
        for (let off = 0; off < best.off; off += .04) {
          const c = { seed: 1 + index * .61 + k * .73, off: off, turn: turn };
          let fits = true;
          for (let x = 0; x <= .9 && fits; x += .1) fits = skyline(c, aspect, x, .5, .5) <= 1 - bottom - .03;
          if (fits) { best = c; break; }
        }
      }
      paint(art, t.w, t.h, { uBands: 0, uSky: 0, uSeed: best.seed, uOff: best.off, uTurn: best.turn, uPoint: [.5, .5], uPal: palette(post.kind, index) });
    }
    function fit() {
      if (!from || s.o.t !== 1) return;
      const t = target();
      intro.style.width = t.w + "px";
      needW = t.w - parseFloat(getComputedStyle(intro).paddingRight) + 24;
      needH = Math.min(intro.offsetHeight, t.h);
      Object.keys(t).forEach(function (k) { s[k].to(t[k]); });
      drawArt(t);
    }
    function show(a) {
      if (from) return;
      from = a;
      post = readPost(a);
      index = Array.from(box.querySelectorAll(".note a")).indexOf(a);
      const b = a.getBoundingClientRect(), t = target();
      s.x.set(b.left);
      s.y.set(b.top);
      s.w.set(b.width);
      s.h.set(b.height);
      s.r.set(24);
      const go = fillIntro(intro, post);
      sheet.setAttribute("aria-label", post.title);
      sheet.classList.add("is-open");
      dim.classList.add("is-open");
      a.style.visibility = "hidden";
      s.o.to(1);
      fit();
      go.focus({ preventScroll: true });
    }
    function hide(vy) {
      if (!from || s.o.t === 0) return;
      const b = from.getBoundingClientRect();
      s.x.to(b.left);
      s.y.to(b.top, vy);
      s.w.to(b.width);
      s.h.to(b.height);
      s.r.to(24);
      s.o.to(0);
      dim.classList.remove("is-open");
    }
    function done() {
      const a = from;
      from = null;
      sheet.classList.remove("is-open");
      a.style.visibility = "";
      a.focus({ preventScroll: true });
      if (!a.matches(":focus-visible")) a.blur();
      closed();
    }
    dim.addEventListener("click", function () { hide(); });
    close.addEventListener("click", function () { hide(); });
    window.addEventListener("scroll", function () { hide(); }, { passive: true });
    // Tab은 카드 안에서만 돈다
    sheet.addEventListener("keydown", function (e) {
      if (e.key !== "Tab") return;
      e.preventDefault();
      (document.activeElement === close ? intro.querySelector("a") : close).focus();
    });
    onDrag(sheet, {
      move: function (dx, dy) {
        if (!from || s.o.t < 1) return;
        const t = target(), d = dy > 0 ? dy : -rubber(-dy, t.h) * .5, k = 1 - Math.min(.16, Math.max(0, d) / 2200);
        s.w.set(t.w * k);
        s.h.set(t.h * k);
        s.x.set(t.x + t.w * (1 - k) / 2 + dx * .35);
        s.y.set(t.y + d);
        s.r.set(Math.max(t.r, Math.min(40, t.r + Math.max(0, d) * .4)));
      },
      end: function (dx, dy, vx, vy) {
        if (!from || s.o.t < 1) return;
        if (dy + vy * .2 > 150) { hide(vy); return; }
        const t = target();
        Object.keys(t).forEach(function (k) { s[k].to(t[k], k === "y" ? vy : undefined); });
      }
    });

    return {
      show: show,
      hide: hide,
      fit: fit,
      isOpen: function () { return !!from; },
      draw: function () {
        if (!from) return;
        const o = s.o.x;
        if (s.o.t === 0 && o < .004 && Math.abs(s.h.x - s.h.t) < 1 && Math.abs(s.y.x - s.y.t) < 1) { done(); return; }
        sheet.style.width = Math.max(1, s.w.x) + "px";
        sheet.style.height = Math.max(1, s.h.x) + "px";
        sheet.style.borderRadius = Math.max(0, s.r.x) + "px";
        sheet.style.transform = "translate(" + s.x.x + "px," + s.y.x + "px)";
        // 카드가 소개를 다 담을 만큼 커야 글자가 보인다. 여백 24px 안에서 나타나고 사라진다
        const fits = 1 - Math.max(needW - s.w.x, needH - s.h.x) / 24;
        intro.style.opacity = close.style.opacity = Math.max(0, Math.min((o - .35) / .65, fits));
      }
    };
  }

  /* --- 시작 ------------------------------------------------------------------------ */

  // 제목의 글꼴이 와야 결이 비켜 갈 자리를 잴 수 있다. 오래 걸리면 있는 글꼴로 먼저 그린다
  function start() {
    const next = hero ? lockView(hero) : foldsView(poster);
    next.layout();
    view = next;
    kick();
    // 글꼴이 뒤늦게 오면 글자 폭이 달라진다: 다시 잰다
    if (document.fonts) document.fonts.addEventListener("loadingdone", function () { view.layout(true); kick(); });
    root.classList.add("prism-ready");

    let timer = 0;
    window.addEventListener("resize", function () {
      clearTimeout(timer);
      timer = setTimeout(function () { view.layout(); kick(); }, 120);
    });
    window.addEventListener("scroll", scrolled, { passive: true });
    new MutationObserver(kick).observe(root, { attributes: true, attributeFilter: ["data-theme"] });
  }
  if (poster && !poster.querySelector(".fold-link")) { root.classList.add("no-prism"); return; }
  const fonts = document.fonts && document.fonts.load
    ? Promise.all([document.fonts.load("900 100px \"Pretendard Variable\"", (hero || poster).textContent), document.fonts.ready])
    : Promise.resolve();
  Promise.race([fonts, new Promise(function (r) { setTimeout(r, 1500); })])
    .then(start).catch(function (e) { root.classList.add("no-prism"); throw e; });
})();
