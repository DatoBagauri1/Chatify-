/* Chatify landing motion engine — transcribed from the imported design's DCLogic.
   Vanilla (no framework). Honors prefers-reduced-motion and coarse-pointer. */
(function () {
  "use strict";
  var root = document.querySelector("[data-chatify-root]");
  if (!root) return;

  var P = window.CHATIFY_MOTION || {}; // {intro, particles, customCursor}
  var mm = function (q) { return window.matchMedia(q).matches; };
  var reduce = mm("(prefers-reduced-motion: reduce)");
  var fine = mm("(pointer: fine)");
  var touch = !fine;
  var cursorEnabled = fine && !reduce && (P.customCursor !== false);
  var scrubEnabled = !reduce && !touch;

  var q = function (s) { return root.querySelector(s); };
  var qa = function (s) { return Array.prototype.slice.call(root.querySelectorAll(s)); };
  var innerH = window.innerHeight;

  var state = {
    nav: null, navSolid: false,
    pin: null, statInner: null, stats: [], statProgress: null,
    dot: null, ring: null, grain: null,
    mx: window.innerWidth / 2, my: window.innerHeight / 2,
    rx: window.innerWidth / 2, ry: window.innerHeight / 2,
    ringScale: 1, hovering: false, seen: false, cursorReady: false,
    lenis: null, loadRaf: 0, cursorReadyFlag: false
  };

  /* ---------- grain ---------- */
  function setupGrain() {
    var g = document.createElement("div");
    var noise = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E";
    Object.assign(g.style, {
      position: "fixed", inset: "0", zIndex: "900", pointerEvents: "none",
      opacity: "0.05", backgroundSize: "160px 160px", backgroundImage: 'url("' + noise + '")'
    });
    document.body.appendChild(g);
    state.grain = g;
  }

  /* ---------- reveals ---------- */
  function reveal(el) {
    el.style.opacity = "1";
    el.style.transform = "none";
    el.querySelectorAll("[data-word]").forEach(function (w) { w.style.opacity = "1"; w.style.transform = "none"; });
    var line = el.querySelector("[data-line] line");
    if (line) setTimeout(function () { line.style.strokeDashoffset = "0"; }, 650);
  }
  function setupReveals() {
    var els = qa("[data-reveal]");
    if (!("IntersectionObserver" in window)) { els.forEach(reveal); return; }
    var io = new IntersectionObserver(function (ents) {
      ents.forEach(function (en) { if (en.isIntersecting) { reveal(en.target); io.unobserve(en.target); } });
    }, { threshold: 0.15, rootMargin: "0px 0px -8% 0px" });
    els.forEach(function (e) { io.observe(e); });
  }

  /* ---------- nav ---------- */
  function setupNav() { state.nav = q("[data-nav]"); state.navSolid = false; }
  function applyNav() {
    var n = state.nav; if (!n) return;
    if (state.navSolid) {
      n.style.background = "rgba(20,17,13,0.82)";
      n.style.backdropFilter = "blur(14px)";
      n.style.webkitBackdropFilter = "blur(14px)";
      n.style.borderBottomColor = "rgba(245,241,236,0.08)";
      n.style.paddingTop = "16px"; n.style.paddingBottom = "16px";
    } else {
      n.style.background = "transparent";
      n.style.backdropFilter = "none";
      n.style.webkitBackdropFilter = "none";
      n.style.borderBottomColor = "transparent";
      n.style.paddingTop = "22px"; n.style.paddingBottom = "22px";
    }
  }

  /* ---------- stats (pinned scroll-jacking) ---------- */
  function setupStats() {
    state.pin = q("[data-pin]");
    state.statInner = q("[data-pin-inner]");
    state.stats = qa("[data-stat]");
    state.statProgress = q("[data-stat-progress]");
    if (!scrubEnabled) collapseStats();
  }
  function collapseStats() {
    if (state.pin) state.pin.style.height = "auto";
    if (state.statInner) Object.assign(state.statInner.style, { position: "static", height: "auto", minHeight: "100vh", paddingTop: "120px", paddingBottom: "120px" });
    var stack = q("[data-stat-stack]");
    if (stack) Object.assign(stack.style, { position: "static", height: "auto", display: "flex", flexDirection: "column", gap: "90px" });
    state.stats.forEach(function (s) { s.style.position = "static"; s.style.opacity = "1"; s.style.transform = "none"; });
    var pw = q("[data-stat-progress-wrap]"); if (pw) pw.style.display = "none";
  }
  function updateStats(p) {
    if (state.statProgress) state.statProgress.style.width = (p * 100).toFixed(1) + "%";
    var band = function (x, a, b, c, d) { if (x < a || x > d) return 0; if (x < b) return (x - a) / (b - a); if (x > c) return 1 - (x - c) / (d - c); return 1; };
    var o = [band(p, -0.01, 0.05, 0.34, 0.40), band(p, 0.40, 0.46, 0.64, 0.70), band(p, 0.70, 0.76, 1.2, 1.21)];
    state.stats.forEach(function (s, i) {
      var v = Math.max(0, Math.min(1, o[i]));
      s.style.opacity = v.toFixed(3);
      s.style.transform = "scale(" + (0.82 + 0.18 * v).toFixed(3) + ") translateY(" + ((1 - v) * 24).toFixed(1) + "px)";
    });
  }

  /* ---------- loader ---------- */
  function setupLoader() {
    var loader = q("[data-loader]"); if (!loader) return;
    var skip = P.intro === false || sessionStorage.getItem("chatify_intro_done") === "1";
    if (reduce || skip) {
      loader.style.display = "none";
      qa("[data-hero-word],[data-hero-reveal]").forEach(function (el) { el.style.transition = "none"; el.style.opacity = "1"; el.style.transform = "none"; });
      sessionStorage.setItem("chatify_intro_done", "1");
      return;
    }
    var logo = q("[data-loader-logo]");
    var countEl = q("[data-loader-count]");
    var bar = q("[data-loader-bar]");
    requestAnimationFrame(function () { if (logo) logo.style.opacity = "1"; });
    var dur = 2500, start = performance.now();
    var tick = function (now) {
      var p = Math.min((now - start) / dur, 1);
      var e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      if (countEl) countEl.textContent = Math.round(e * 100) + "%";
      if (bar) bar.style.transform = "scaleX(" + e + ")";
      if (p < 1) state.loadRaf = requestAnimationFrame(tick);
      else finishIntro(loader);
    };
    state.loadRaf = requestAnimationFrame(tick);
  }
  function finishIntro(loader) {
    sessionStorage.setItem("chatify_intro_done", "1");
    loader.style.opacity = "0";
    loader.style.pointerEvents = "none";
    qa("[data-hero-word],[data-hero-reveal]").forEach(function (el) { el.style.opacity = "1"; el.style.transform = "none"; });
    setTimeout(function () { loader.style.display = "none"; }, 700);
  }

  /* ---------- particles ---------- */
  function setupParticles() {
    var layer = q("[data-particles]"); if (!layer) return;
    for (var i = 0; i < 26; i++) {
      var s = document.createElement("span");
      var size = 2 + Math.random() * 4;
      var dur = 7 + Math.random() * 9;
      var teal = Math.random() < 0.35;
      Object.assign(s.style, {
        position: "absolute", bottom: "-20px", left: (Math.random() * 100) + "%",
        width: size + "px", height: size + "px", borderRadius: "50%",
        background: teal ? "#2DD4BF" : "#FF5630",
        boxShadow: "0 0 8px " + (teal ? "rgba(45,212,191,0.6)" : "rgba(255,86,48,0.6)"),
        opacity: "0", willChange: "transform,opacity",
        animation: "chatify-ember " + dur + "s linear " + (-Math.random() * dur) + "s infinite"
      });
      layer.appendChild(s);
    }
  }

  /* ---------- ripples ---------- */
  function setupRipples() {
    document.addEventListener("pointerdown", function (e) {
      var t = e.target.closest && e.target.closest("[data-ripple]");
      if (!t) return;
      var r = t.getBoundingClientRect();
      var size = Math.max(r.width, r.height) * 1.5;
      var span = document.createElement("span");
      Object.assign(span.style, {
        position: "absolute", left: (e.clientX - r.left - size / 2) + "px", top: (e.clientY - r.top - size / 2) + "px",
        width: size + "px", height: size + "px", borderRadius: "50%", background: "rgba(255,255,255,0.35)",
        pointerEvents: "none", transform: "scale(0)", opacity: "0.55", zIndex: "0",
        transition: "transform .55s ease, opacity .6s ease"
      });
      t.prepend(span);
      requestAnimationFrame(function () { span.style.transform = "scale(1)"; span.style.opacity = "0"; });
      setTimeout(function () { span.remove(); }, 680);
    }, true);
  }

  /* ---------- custom cursor ---------- */
  function setupCursor() {
    var dot = document.createElement("div");
    var ring = document.createElement("div");
    Object.assign(dot.style, { position: "fixed", left: "0", top: "0", width: "7px", height: "7px", borderRadius: "50%", background: "#FF5630", pointerEvents: "none", zIndex: "10001", transform: "translate(-50%,-50%)", transition: "opacity .25s ease", willChange: "transform" });
    Object.assign(ring.style, { position: "fixed", left: "0", top: "0", width: "34px", height: "34px", borderRadius: "50%", border: "1px solid rgba(245,241,236,0.5)", background: "transparent", pointerEvents: "none", zIndex: "10000", transform: "translate(-50%,-50%)", transition: "border-color .25s ease, background-color .25s ease", willChange: "transform" });
    document.body.appendChild(dot); document.body.appendChild(ring);
    state.dot = dot; state.ring = ring;
    document.documentElement.style.cursor = "none";
    state.cursorReadyFlag = true;

    window.addEventListener("mousemove", function (e) {
      state.mx = e.clientX; state.my = e.clientY;
      if (!state.seen) { state.seen = true; state.rx = state.mx; state.ry = state.my; }
      dot.style.transform = "translate(" + state.mx + "px," + state.my + "px) translate(-50%,-50%)";
    }, { passive: true });
    document.addEventListener("mouseover", function (e) {
      if (e.target.closest && e.target.closest("a,button,[data-cursor]")) { state.hovering = true; state.ringScale = 1.7; ring.style.borderColor = "#FF5630"; ring.style.background = "rgba(255,86,48,0.08)"; dot.style.opacity = "0"; }
    }, true);
    document.addEventListener("mouseout", function (e) {
      if (e.target.closest && e.target.closest("a,button,[data-cursor]")) { state.hovering = false; state.ringScale = 1; ring.style.borderColor = "rgba(245,241,236,0.5)"; ring.style.background = "transparent"; dot.style.opacity = "1"; }
    }, true);
    window.addEventListener("mousedown", function () { state.ringScale = state.hovering ? 1.4 : 0.78; });
    window.addEventListener("mouseup", function () { state.ringScale = state.hovering ? 1.7 : 1; });
  }

  /* ---------- lenis smooth scroll ---------- */
  function initLenisWhenReady(n) {
    if (reduce) return;
    if (window.Lenis) {
      try { state.lenis = new window.Lenis({ duration: 1.1, easing: function (t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); }, smoothWheel: true }); }
      catch (e) { state.lenis = null; }
      return;
    }
    if (n < 12) setTimeout(function () { initLenisWhenReady(n + 1); }, 180);
  }

  /* ---------- main loop ---------- */
  function loop(time) {
    if (state.lenis) state.lenis.raf(time);
    if (state.cursorReadyFlag) {
      state.rx += (state.mx - state.rx) * 0.18;
      state.ry += (state.my - state.ry) * 0.18;
      state.ring.style.transform = "translate(" + state.rx + "px," + state.ry + "px) translate(-50%,-50%) scale(" + state.ringScale + ")";
    }
    var solid = window.scrollY > window.innerHeight * 0.7;
    if (solid !== state.navSolid) { state.navSolid = solid; applyNav(); }
    if (scrubEnabled && state.pin) {
      var r = state.pin.getBoundingClientRect();
      var denom = (r.height - innerH) || 1;
      var p = (-r.top) / denom;
      p = Math.max(0, Math.min(1, p));
      updateStats(p);
    }
    requestAnimationFrame(loop);
  }

  setupGrain();
  setupReveals();
  setupNav();
  setupStats();
  setupRipples();
  if (cursorEnabled) setupCursor();
  if (!reduce && P.particles !== false) setupParticles();
  setupLoader();
  initLenisWhenReady(0);
  window.addEventListener("resize", function () { innerH = window.innerHeight; });
  requestAnimationFrame(loop);
})();
