(() => {
  "use strict";
  const D = JSON.parse(document.getElementById("data").textContent);
  const N = D.dhw.length;
  const [y0, m0, d0] = D.start.split("-").map(Number);
  const T0 = Date.UTC(y0, m0 - 1, d0), DAY = 864e5;
  const dhwAt = i => D.dhw[i] / 100;
  const dateOf = i => new Date(T0 + i * DAY);
  const fmt = dt => dt.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const LEVEL_BG = ["#e9f3f7", "#e9f3f7", "#fbe9a6", "#f6c25a", "#ec8a3c", "#d4513a", "#9e2a3a", "#5c2350"];
  const LEVEL_FG = ["#16324a", "#16324a", "#5a4300", "#5a3600", "#3d1c00", "#fff", "#fff", "#fff"];
  const CORAL = ["#e8735a", "#c9853a", "#8e5fae", "#3f9c86", "#d9a441"];
  const WHITE = "#fbfaf6", YMAX = 22;
  const HL_COLORS = ["#8e5fae", "#d4513a", "#ec8a3c", "#c9853a", "#3f9c86", "#2b7bb9"];
  const HL = {}; (D.highlight || []).forEach((y, k) => { HL[y] = HL_COLORS[k % HL_COLORS.length]; });

  const hex = h => [1, 3, 5].map(k => parseInt(h.slice(k, k + 2), 16));
  const mix = (a, b, f) => { const A = hex(a), B = hex(b); return "rgb(" + A.map((v, k) => Math.round(v + (B[k] - v) * f)).join(",") + ")"; };
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  const $ = id => document.getElementById(id);
  const slider = $("slider"), playBtn = $("play"), read = $("read");
  slider.max = N - 1;

  // index of each year's first day
  const years = [];
  for (let i = 0; i < N; i++) {
    const y = dateOf(i).getUTCFullYear();
    if (!years.length || years[years.length - 1].y !== y) years.push({ y, s: i });
  }
  years.forEach((o, k) => { o.e = k + 1 < years.length ? years[k + 1].s : N; });
  const yearOf = i => { let k = years.length - 1; while (k > 0 && years[k].s > i) k--; return years[k]; };
  let peak = 0; for (let i = 1; i < N; i++) if (D.dhw[i] > D.dhw[peak]) peak = i;

  let idx = N - 1, playing = false, raf = 0, timer = 0;

  // ---------- reef scene ----------
  const coralGroups = [...document.querySelectorAll("#corals > g")];
  function paintReef(v) {
    const f = clamp((v - 1) / 11, 0, 1);
    coralGroups.forEach(g => {
      const c = mix(CORAL[+g.dataset.c], WHITE, f);
      g.querySelectorAll("path,ellipse,circle").forEach(el => {
        if (el.hasAttribute("data-keep")) return;
        if (el.getAttribute("fill") === "none") el.setAttribute("stroke", c);
        else if (!el.hasAttribute("stroke")) el.setAttribute("fill", c);
      });
    });
    const cc = mix(CORAL[0], WHITE, f);
    document.querySelectorAll("path.b-coral").forEach(el => el.setAttribute("fill", cc));
    document.querySelectorAll("i.b-coral").forEach(el => { el.style.background = cc; });
    $("water").setAttribute("fill", mix("#2a7fa8", "#3fa7b8", clamp(v / 14, 0, 1)));
  }

  // ---------- canvases ----------
  function setup(cv) {
    const r = window.devicePixelRatio || 1, w = cv.clientWidth, h = +(cv.dataset.h || (cv.dataset.h = cv.getAttribute("height")));
    cv.width = Math.round(w * r); cv.height = Math.round(h * r); cv.style.height = h + "px";
    const base = document.createElement("canvas"); base.width = cv.width; base.height = cv.height;
    return { cv, ctx: cv.getContext("2d"), base, bctx: base.getContext("2d"), r, w, h };
  }
  const PAD = { l: 28, r: 8, t: 8, b: 20 };
  const yPix = (C, v) => PAD.t + (C.h - PAD.t - PAD.b) * (1 - Math.min(v, YMAX) / YMAX);
  function axes(C, ctx) {
    ctx.font = "11px system-ui,sans-serif"; ctx.fillStyle = "#55697a"; ctx.textBaseline = "middle";
    [0, 4, 8, 12, 16, 20].forEach(v => { ctx.fillText(v, 4, yPix(C, v)); });
  }
  function bands(C, ctx) {
    const lv = [[4, 8, 3], [8, 12, 4], [12, 16, 5], [16, 20, 6], [20, YMAX, 7]];
    ctx.globalAlpha = .28;
    lv.forEach(([a, b, k]) => { ctx.fillStyle = LEVEL_BG[k]; ctx.fillRect(PAD.l, yPix(C, b), C.w - PAD.l - PAD.r, yPix(C, a) - yPix(C, b)); });
    ctx.globalAlpha = 1;
  }

  let TL, YR;
  const xTL = i => PAD.l + (TL.w - PAD.l - PAD.r) * i / (N - 1);
  function drawTLBase() {
    const C = TL, ctx = C.bctx; ctx.setTransform(C.r, 0, 0, C.r, 0, 0); ctx.clearRect(0, 0, C.w, C.h);
    bands(C, ctx); axes(C, ctx);
    const cols = Math.max(1, Math.round(C.w - PAD.l - PAD.r));
    ctx.beginPath(); ctx.moveTo(PAD.l, yPix(C, 0));
    for (let c = 0; c <= cols; c++) {
      const a = Math.floor(c / cols * (N - 1)), b = Math.max(a + 1, Math.floor((c + 1) / cols * (N - 1)));
      let m = 0; for (let i = a; i < b && i < N; i++) m = Math.max(m, D.dhw[i]);
      ctx.lineTo(PAD.l + c, yPix(C, m / 100));
    }
    ctx.lineTo(C.w - PAD.r, yPix(C, 0)); ctx.closePath(); ctx.fillStyle = "#16324a"; ctx.fill();
    ctx.fillStyle = "#55697a"; ctx.textBaseline = "alphabetic"; ctx.textAlign = "center";
    years.forEach(o => { if (o.y % 5 === 0) ctx.fillText(o.y, clamp(xTL(o.s), 20, C.w - 18), C.h - 5); });
    ctx.textAlign = "start";
  }
  const xYR = d => PAD.l + (YR.w - PAD.l - PAD.r) * d / 365;
  function yearPath(ctx, o, upto) {
    ctx.beginPath();
    for (let i = o.s; i < Math.min(o.e, upto); i++) {
      const x = xYR(i - o.s), y = yPix(YR, dhwAt(i));
      i === o.s ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  function drawYRBase() {
    const C = YR, ctx = C.bctx; ctx.setTransform(C.r, 0, 0, C.r, 0, 0); ctx.clearRect(0, 0, C.w, C.h);
    bands(C, ctx); axes(C, ctx);
    ctx.lineJoin = "round";
    ctx.strokeStyle = "rgba(85,105,122,.35)"; ctx.lineWidth = 1;
    years.forEach(o => { if (!HL[o.y]) yearPath(ctx, o, N); });
    years.forEach(o => { if (HL[o.y]) { ctx.strokeStyle = HL[o.y]; ctx.lineWidth = 1.8; yearPath(ctx, o, N); } });
    ctx.fillStyle = "#55697a"; ctx.textAlign = "center";
    "JFMAMJJASOND".split("").forEach((m, k) => ctx.fillText(m, xYR(k * 30.4 + 15), C.h - 5));
    ctx.textAlign = "start";
  }
  function drawTL() {
    const C = TL, ctx = C.ctx; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, C.cv.width, C.cv.height); ctx.drawImage(C.base, 0, 0);
    ctx.setTransform(C.r, 0, 0, C.r, 0, 0);
    const x = xTL(idx); ctx.strokeStyle = "#d8613c"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(x, PAD.t); ctx.lineTo(x, C.h - PAD.b); ctx.stroke();
    ctx.fillStyle = "#d8613c"; ctx.beginPath(); ctx.arc(x, yPix(C, dhwAt(idx)), 4.5, 0, 7); ctx.fill();
  }
  function drawYR() {
    const C = YR, ctx = C.ctx; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, C.cv.width, C.cv.height); ctx.drawImage(C.base, 0, 0);
    ctx.setTransform(C.r, 0, 0, C.r, 0, 0);
    const o = yearOf(idx); ctx.strokeStyle = "#16324a"; ctx.lineWidth = 2.8; ctx.lineJoin = "round";
    yearPath(ctx, o, idx + 1);
    ctx.fillStyle = "#d8613c"; ctx.beginPath(); ctx.arc(xYR(idx - o.s), yPix(C, dhwAt(idx)), 4.5, 0, 7); ctx.fill();
  }
  function layout() { TL = setup($("tl")); YR = setup($("yr")); drawTLBase(); drawYRBase(); }

  // ---------- state ----------
  function set(i, announce) {
    idx = clamp(Math.round(i), 0, N - 1);
    const v = dhwAt(idx), k = D.baa[idx], L = D.levels[k] || { name: "", risk: "" }, dt = fmt(dateOf(idx));
    slider.value = idx;
    slider.setAttribute("aria-valuetext", dt + ", " + v.toFixed(1) + " degree heating weeks, " + L.name);
    $("date").textContent = dt;
    $("dhw").textContent = v.toFixed(1);
    const lv = $("level"); lv.textContent = L.name; lv.style.background = LEVEL_BG[k]; lv.style.color = LEVEL_FG[k];
    $("risk").textContent = (k < 3 && v >= 4)
      ? "The heat has eased for now, but the corals still carry " + v.toFixed(1) + " °C-weeks of stress from the last 12 weeks."
      : L.risk;
    $("needle").style.left = clamp(v / 20, 0, 1) * 100 + "%";
    read.setAttribute("aria-live", announce === false ? "off" : "polite");
    paintReef(v); drawTL(); drawYR();
  }

  function stop() {
    playing = false; cancelAnimationFrame(raf); clearTimeout(timer);
    playBtn.textContent = "▶ Play"; playBtn.setAttribute("aria-pressed", "false"); set(idx);
  }
  function step() {
    if (!playing) return;
    const n = idx + (reduce ? 30 : 4);
    if (n >= N - 1) { set(N - 1, false); stop(); return; }
    set(n, false);
    if (reduce) timer = setTimeout(step, 350); else raf = requestAnimationFrame(step);
  }
  playBtn.addEventListener("click", () => {
    if (playing) { stop(); return; }
    if (idx >= N - 1) set(0, false);
    playing = true; playBtn.textContent = "❚❚ Pause"; playBtn.setAttribute("aria-pressed", "true"); step();
  });
  slider.addEventListener("input", () => { if (playing) stop(); set(+slider.value); });

  document.querySelectorAll("[data-jump]").forEach(b => b.addEventListener("click", () => {
    if (playing) stop();
    const j = b.dataset.jump;
    if (j === "peak") return set(peak);
    if (j === "last") return set(N - 1);
    const [y, m, d] = j.split("-").map(Number);
    set((Date.UTC(y, m - 1, d) - T0) / DAY);
  }));

  // timeline scrubbing
  const tl = $("tl");
  const fromX = e => { const r = tl.getBoundingClientRect(); return (e.clientX - r.left - PAD.l) / (r.width - PAD.l - PAD.r) * (N - 1); };
  let drag = false;
  tl.addEventListener("pointerdown", e => { drag = true; tl.setPointerCapture(e.pointerId); if (playing) stop(); set(fromX(e)); });
  tl.addEventListener("pointermove", e => { if (drag) set(fromX(e), false); });
  const end = () => { if (drag) { drag = false; set(idx); } };
  tl.addEventListener("pointerup", end); tl.addEventListener("pointercancel", end);
  tl.addEventListener("keydown", e => {
    const moves = { ArrowLeft: -1, ArrowRight: 1, PageDown: -365, PageUp: 365 };
    let n = null;
    if (e.key in moves) n = idx + moves[e.key] * (e.shiftKey && Math.abs(moves[e.key]) === 1 ? 30 : 1);
    else if (e.key === "Home") n = 0; else if (e.key === "End") n = N - 1;
    if (n !== null) { e.preventDefault(); if (playing) stop(); set(n); }
  });

  // reef map views
  const svgMap = $("mapsvg"), lbls = [...document.querySelectorAll(".lbl")], vbtn = [...document.querySelectorAll("[data-view]")];
  function view(k) {
    const box = D.views[k]; if (!box || !svgMap) return;
    const [vx, vy, vw, vh] = box;
    svgMap.setAttribute("viewBox", box.join(" "));
    lbls.forEach(l => {
      const x = (+l.dataset.x - vx) / vw, y = (+l.dataset.y - vy) / vh;
      l.hidden = x < .03 || x > .97 || y < .04 || y > .96;
      l.style.left = clamp(x, .08, .92) * 100 + "%"; l.style.top = y * 100 + "%";
    });
    const widthKm = vw * D.unit_m / 1000;
    const km = [1, 2, 5, 10, 20, 50].filter(n => n <= widthKm * .25).pop() || 1;
    $("sbBar").style.width = km / widthKm * 100 + "%"; $("sbTxt").textContent = km + " km";
    vbtn.forEach((b, j) => b.setAttribute("aria-pressed", j === k ? "true" : "false"));
  }
  vbtn.forEach((b, k) => b.addEventListener("click", () => view(k)));
  view(0);

  // legend
  const lg = $("legend");
  Object.entries(HL).forEach(([y, c]) => { const s = document.createElement("span"); s.style.setProperty("--c", c); s.textContent = y; lg.appendChild(s); });
  const cur = document.createElement("span"); cur.style.setProperty("--c", "#16324a"); cur.textContent = "Year you are on"; lg.appendChild(cur);

  let lastW = 0;
  window.addEventListener("resize", () => { const w = tl.clientWidth; if (w > 0 && w !== lastW) { lastW = w; layout(); set(idx, false); } });
  lastW = tl.clientWidth; layout(); set(N - 1, false);
})();
