// 成果網頁的互動圖表。資料來自 assets/site_data.js（由 tools/build_site_data.py 從 outputs/ 產生）。
(function () {
  const D = window.SITE_DATA;
  const Y = D.seasons;
  const T = D.teams;
  const COLOR = { P: "#B9461A", nonP: "#8C8279", C: "#C9A27E", IF: "#4F6D7A", OF: "#7A8B4F" };
  const RULES = [
    { year: 2016.5, text: "15→10 天名單" },
    { year: 2018.5, text: "改名 injured list" },
    { year: 2019.5, text: "60 場短球季" },
    { year: 2021.5, text: "投手恢復 15 天" },
  ];
  const METRICS = {
    il_days: { label: "每隊每天傷兵人數", unit: "人", key: "il_days", per: (v, d) => v / (T * d), digits: 2 },
    il60: { label: "重傷：每隊每 100 天幾次", unit: "次", key: "il60", per: (v, d) => (v / T / d) * 100, digits: 2 },
    stints: { label: "新傷兵次數：每隊每 100 天", unit: "次", key: "stints", per: (v, d) => (v / T / d) * 100, digits: 2 },
  };
  const GROUP_LABEL = { P: "投手", nonP: "野手合計", C: "捕手", IF: "內野手", OF: "外野手" };

  // 原始數量（天數或次數）→ 某位置每年的值
  function raw(metric, g) {
    const k = METRICS[metric].key;
    if (g === "nonP") return D.all[k].map((v, i) => v - D.groups.P[k][i]);
    return D.groups[g][k];
  }
  function series(metric, g) {
    return raw(metric, g).map((v, i) => METRICS[metric].per(v, D.season_days[i]));
  }

  // ---------- 線性迴歸，附 95% 信賴區間（和 src/analyze.py 的 trend() 同一個算法） ----------
  const T975 = [NaN, 12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.16, 2.145, 2.131];
  function trend(xs, ys) {
    const n = xs.length;
    if (n < 3) return null;
    const mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
    let sxx = 0, sxy = 0;
    xs.forEach((x, i) => { sxx += (x - mx) ** 2; sxy += (x - mx) * (ys[i] - my); });
    const b = sxy / sxx, a = my - b * mx;
    let sse = 0;
    xs.forEach((x, i) => { sse += (ys[i] - (a + b * x)) ** 2; });
    const se = Math.sqrt(sse / (n - 2) / sxx);
    const t = T975[n - 2];
    return { slope: b, intercept: a, lo: b - t * se, hi: b + t * se, n };
  }
  const mean = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length;
  const fmt = (v, d = 2) => (v < 0 ? "−" : "") + Math.abs(v).toFixed(d);
  const sign = (v, d = 2) => (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d);

  // ---------- SVG 小工具 ----------
  const NS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, parent, text) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  // 圖的寬度跟著畫面寬度，手機上字才不會縮得太小
  function size(box) { return Math.max(320, Math.min(820, Math.round(box.clientWidth || 820))); }
  const redraws = [];
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => redraws.forEach((f) => f()), 200); });
  function niceMax(v) {
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    for (const m of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p;
    return 10 * p;
  }

  // 折線圖：lines = [{name, color, values, dash, hollow:Set(index)}]
  function lineChart(box, { xs, lines, unit, digits = 2, rules = false, shade = null, fit = null }) {
    box.innerHTML = "";
    const W = size(box), narrow = W < 600, H = narrow ? 300 : 360, L = narrow ? 40 : 56, R = 24, TP = 20, B = 40;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, box);
    const all = lines.flatMap((l) => l.values).filter((v) => v != null);
    const ymax = niceMax(Math.max(...all, 0.01) * 1.08);
    const x0 = xs[0], x1 = xs[xs.length - 1];
    const sx = (x) => L + ((x - x0) / (x1 - x0)) * (W - L - R);
    const sy = (y) => TP + (1 - y / ymax) * (H - TP - B);
    if (shade) el("rect", { x: sx(shade[0] - 0.5), y: TP, width: sx(shade[1] + 0.5) - sx(shade[0] - 0.5), height: H - TP - B, fill: "#EAE2D4" }, svg);
    for (let i = 0; i <= 4; i++) {
      const v = (ymax * i) / 4, y = sy(v);
      el("line", { x1: L, x2: W - R, y1: y, y2: y, stroke: "#E6DED0" }, svg);
      el("text", { x: L - 8, y: y + 4, "text-anchor": "end", class: "ax" }, svg, v.toFixed(ymax < 5 ? 1 : 0));
    }
    xs.forEach((x, i) => { if (!narrow || i % 2 === 0) el("text", { x: sx(x), y: H - 14, "text-anchor": "middle", class: "ax" }, svg, String(x)); });
    if (rules) RULES.forEach((r, k) => {
      el("line", { x1: sx(r.year), x2: sx(r.year), y1: TP, y2: H - B, stroke: "#9AA5B1", "stroke-dasharray": "4 4" }, svg);
      if (!narrow) el("text", { x: sx(r.year) + 5, y: TP + 12 + (k % 2) * 16, class: "rule" }, svg, r.text);
    });
    if (fit) {
      const [a, b] = [fit.xs[0], fit.xs[fit.xs.length - 1]];
      el("line", { x1: sx(a), x2: sx(b), y1: sy(fit.t.intercept + fit.t.slope * a), y2: sy(fit.t.intercept + fit.t.slope * b), stroke: "#2A2521", "stroke-width": 2, "stroke-dasharray": "7 5" }, svg);
    }
    lines.forEach((l) => {
      const pts = xs.map((x, i) => (l.values[i] == null ? null : [sx(x), sy(l.values[i])])).filter(Boolean);
      el("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: l.color, "stroke-width": 3, "stroke-dasharray": l.dash || "" }, svg);
      xs.forEach((x, i) => {
        if (l.values[i] == null) return;
        const hollow = l.hollow && l.hollow.has(i);
        el("circle", { cx: sx(x), cy: sy(l.values[i]), r: 5, fill: hollow ? "#fff" : l.color, stroke: l.color, "stroke-width": 2 }, svg);
      });
    });
    // 滑鼠移上去看數字
    const guide = el("line", { y1: TP, y2: H - B, stroke: "#2A2521", "stroke-width": 1, opacity: 0 }, svg);
    const tip = document.createElement("div");
    tip.className = "tip";
    box.appendChild(tip);
    const hit = el("rect", { x: L, y: TP, width: W - L - R, height: H - TP - B, fill: "transparent" }, svg);
    function show(evt) {
      const r = svg.getBoundingClientRect();
      const px = ((evt.clientX - r.left) / r.width) * W;
      let i = Math.round(((px - L) / (W - L - R)) * (x1 - x0));
      i = Math.max(0, Math.min(xs.length - 1, i));
      guide.setAttribute("x1", sx(xs[i])); guide.setAttribute("x2", sx(xs[i])); guide.setAttribute("opacity", 0.4);
      tip.innerHTML = `<b>${xs[i]}</b>` + lines.map((l) => l.values[i] == null ? "" :
        `<div><span style="color:${l.color}">●</span> ${l.name}：${l.values[i].toFixed(digits)} ${unit}</div>`).join("");
      tip.style.display = "block";
      const left = (sx(xs[i]) / W) * r.width;
      tip.style.left = Math.max(0, Math.min(left + 12, r.width - 190)) + "px";
      tip.style.top = "8px";
    }
    hit.addEventListener("mousemove", show);
    hit.addEventListener("touchstart", (e) => show(e.touches[0]), { passive: true });
    hit.addEventListener("mouseleave", () => { tip.style.display = "none"; guide.setAttribute("opacity", 0); });
    // 圖例
    const lg = document.createElement("div");
    lg.className = "legend";
    lg.innerHTML = lines.map((l) => `<span><i style="background:${l.color}"></i>${l.name}</span>`).join("")
      + (rules && narrow ? `<span>虛線：${RULES.map((r) => Math.ceil(r.year) + " " + r.text).join("、")}</span>` : "");
    box.appendChild(lg);
  }

  // 長條圖：groups = [{name,color,values}]
  function barChart(box, { labels, groups, unit, digits = 1 }) {
    box.innerHTML = "";
    const W = size(box), narrow = W < 600, H = narrow ? 280 : 340, L = narrow ? 36 : 50, R = 8, TP = 24, B = 36;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, box);
    const ymax = niceMax(Math.max(...groups.flatMap((g) => g.values)) * 1.12);
    const sy = (y) => TP + (1 - y / ymax) * (H - TP - B);
    for (let i = 0; i <= 4; i++) {
      const v = (ymax * i) / 4;
      el("line", { x1: L, x2: W - R, y1: sy(v), y2: sy(v), stroke: "#E6DED0" }, svg);
      el("text", { x: L - 8, y: sy(v) + 4, "text-anchor": "end", class: "ax" }, svg, v.toFixed(ymax < 5 ? 1 : 0));
    }
    const slot = (W - L - R) / labels.length, bw = (slot * 0.76) / groups.length;
    labels.forEach((lab, i) => {
      el("text", { x: L + slot * (i + 0.5), y: H - 12, "text-anchor": "middle", class: "ax" }, svg, lab);
      groups.forEach((g, j) => {
        const x = L + slot * i + slot * 0.12 + bw * j, v = g.values[i];
        const rect = el("rect", { x, y: sy(v), width: bw - 3, height: sy(0) - sy(v), fill: g.color, rx: 2 }, svg);
        el("title", {}, rect, `${lab} ${g.name}：${v.toFixed(digits)} ${unit}`);
        if (!narrow || groups.length === 1) el("text", { x: x + (bw - 3) / 2, y: sy(v) - 5, "text-anchor": "middle", class: "val" }, svg, v.toFixed(digits));
      });
    });
    const lg = document.createElement("div");
    lg.className = "legend";
    lg.innerHTML = groups.map((g) => `<span><i style="background:${g.color}"></i>${g.name}</span>`).join("");
    box.appendChild(lg);
  }

  // ---------- 1. 十年趨勢（發現 1、2 共用） ----------
  function setupTrend(root, defaults) {
    const box = root.querySelector(".chart");
    const metricSel = root.querySelector("[data-metric]");
    const rulesChk = root.querySelector("[data-rules]");
    const chips = [...root.querySelectorAll("[data-group]")];
    metricSel.value = defaults.metric;
    chips.forEach((c) => (c.checked = defaults.groups.includes(c.dataset.group)));
    function draw() {
      const m = metricSel.value;
      const gs = chips.filter((c) => c.checked).map((c) => c.dataset.group);
      lineChart(box, {
        xs: Y, unit: METRICS[m].unit, rules: rulesChk.checked,
        lines: gs.map((g) => ({ name: GROUP_LABEL[g], color: COLOR[g], values: series(m, g) })),
      });
      const note = root.querySelector("[data-note]");
      if (note) note.textContent = m === "stints"
        ? "注意：次數會跟著最短天數規則（2017 年 10 天、2022 年投手改回 15 天）變多或變少，2021 年特別高也是這個原因。看趨勢請用天數或重傷。"
        : "";
    }
    [metricSel, rulesChk, ...chips].forEach((e) => e.addEventListener("change", draw));
    draw();
    redraws.push(draw);
  }

  // ---------- 2. 自己算趨勢 ----------
  function setupCalc(root) {
    const $ = (s) => root.querySelector(s);
    const from = $("[data-from]"), to = $("[data-to]"), metric = $("[data-cmetric]"), group = $("[data-cgroup]");
    const ex = [...root.querySelectorAll("[data-ex]")];
    Y.forEach((y) => { from.add(new Option(y, y)); to.add(new Option(y, y)); });
    function preset(p) {
      if (p === "main") { from.value = 2016; to.value = 2026; ex.forEach((c) => (c.checked = true)); }
      if (p === "all") { from.value = 2016; to.value = 2026; ex.forEach((c) => (c.checked = false)); }
      if (p === "late") { from.value = 2022; to.value = 2026; ex.forEach((c) => (c.checked = false)); }
      draw();
    }
    root.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => preset(b.dataset.preset)));
    function draw() {
      const m = metric.value, g = group.value, a = +from.value, b = +to.value;
      const excl = new Set(ex.filter((c) => c.checked).map((c) => +c.dataset.ex));
      const ys = series(m, g);
      const idx = Y.map((y, i) => i).filter((i) => Y[i] >= a && Y[i] <= b && !excl.has(Y[i]));
      const res = $("[data-result]");
      const hollow = new Set(Y.map((y, i) => i).filter((i) => !idx.includes(i)));
      const t = trend(idx.map((i) => Y[i]), idx.map((i) => ys[i]));
      lineChart($(".chart"), {
        xs: Y, unit: METRICS[m].unit,
        lines: [{ name: GROUP_LABEL[g] + "（空心點＝沒有算進去）", color: COLOR[g], values: ys, hollow }],
        fit: t ? { xs: idx.map((i) => Y[i]), t } : null,
      });
      if (!t) { res.innerHTML = "<p>至少要 3 個球季才能算趨勢，請把範圍放大或少排除幾年。</p>"; return; }
      const up = t.lo > 0, down = t.hi < 0;
      res.innerHTML = `
        <div class="n ${up ? "" : "plain"}">${sign(t.slope)} <small>${METRICS[m].unit}／每年</small></div>
        <p>可能範圍（95% 信賴區間）：${fmt(t.lo)} ～ ${fmt(t.hi)}　｜　用了 ${t.n} 個球季</p>
        <p class="verdict">${up ? "整個範圍都大於 0 → 確實在增加" : down ? "整個範圍都小於 0 → 確實在減少" : "範圍包含 0 → 看不出確定在增加或減少"}</p>`;
    }
    [from, to, metric, group, ...ex].forEach((e) => e.addEventListener("change", draw));
    preset("main");
    redraws.push(draw);
  }

  // ---------- 3. 部位 ----------
  function setupBody(root) {
    const cats = Object.keys(D.body);
    const palette = ["#B9461A", "#4F6D7A", "#8C8279", "#C9A27E", "#7A8B4F", "#A0522D", "#6B5B95", "#2F7F6F", "#B08D57", "#5B5B5B"];
    const wrap = root.querySelector("[data-cats]");
    const order = ["手肘/前臂", "肩膀", "未註明"].concat(cats.filter((c) => !["手肘/前臂", "肩膀", "未註明"].includes(c)));
    wrap.innerHTML = order.map((c, i) =>
      `<label class="chip"><input type="checkbox" value="${c}" ${i < 3 ? "checked" : ""}><span>${c}</span></label>`).join("");
    const color = Object.fromEntries(order.map((c, i) => [c, palette[i % palette.length]]));
    function draw() {
      const sel = [...wrap.querySelectorAll("input:checked")].map((i) => i.value);
      lineChart(root.querySelector(".chart"), {
        xs: Y, unit: "次", digits: 0, shade: [2020, 2021],
        lines: sel.map((c) => ({ name: c, color: color[c], values: D.body[c] })),
      });
    }
    wrap.addEventListener("change", draw);
    draw();
    redraws.push(draw);
  }

  // ---------- 4. 月份 ----------
  function setupMonth(root) {
    const who = root.querySelector("[data-who]"), unitSel = root.querySelector("[data-unit]");
    function draw() {
      const pct = unitSel.value === "pct";
      const conv = (arr) => { const s = arr.reduce((a, b) => a + b, 0); return pct ? arr.map((v) => (v / s) * 100) : arr; };
      const gs = [];
      if (who.value !== "nonP") gs.push({ name: "投手", color: COLOR.P, values: conv(D.month.P) });
      if (who.value !== "P") gs.push({ name: "野手", color: COLOR.nonP, values: conv(D.month.nonP) });
      barChart(root.querySelector(".chart"), { labels: D.month.labels, groups: gs, unit: pct ? "%" : "次", digits: pct ? 1 : 0 });
    }
    [who, unitSel].forEach((e) => e.addEventListener("change", draw));
    draw();
    redraws.push(draw);
  }

  // ---------- 5. 限制 1：結束日不確定會不會影響結論 ----------
  function setupSens(root) {
    const radios = [...root.querySelectorAll("input[name=scen]")];
    const DROP = { main: "0%", A: "18.8%", B: "25.2%" };
    function draw() {
      const k = radios.find((r) => r.checked).value;
      const s = D.sensitivity[k];
      lineChart(root.querySelector(".chart"), {
        xs: Y, unit: "人",
        lines: [{ name: "投手", color: COLOR.P, values: s.P }, { name: "野手合計", color: COLOR.nonP, values: s.nonP }],
      });
      const days = (arr) => arr.reduce((a, v, i) => a + v * T * D.season_days[i], 0);
      const share = days(s.P) / (days(s.P) + days(s.nonP));
      const yi = (a, b) => Y.map((y, i) => i).filter((i) => Y[i] >= a && Y[i] <= b);
      const before = mean(yi(2017, 2019).map((i) => s.P[i])), after = mean(yi(2022, 2026).map((i) => s.P[i]));
      const idx = Y.map((y, i) => i).filter((i) => Y[i] !== 2020 && Y[i] !== 2021);
      const t = trend(idx.map((i) => Y[i]), idx.map((i) => s.P[i]));
      root.querySelector("[data-sres]").innerHTML = `
        <div class="card"><div class="big">${DROP[k]}</div><p>拿掉的傷兵天數</p></div>
        <div class="card"><div class="big">${(share * 100).toFixed(1)}%</div><p>投手占傷兵天數</p></div>
        <div class="card"><div class="big">${before.toFixed(2)} → ${after.toFixed(2)}</div><p>投手每隊每天人數，2017–19 → 2022–26（${sign((after / before - 1) * 100, 0)}%）</p></div>
        <div class="card"><div class="big">${sign(t.slope)}</div><p>每年變化，可能範圍 ${fmt(t.lo)} ～ ${fmt(t.hi)}（排除 2020–21）${t.lo > 0 ? "，整個大於 0" : ""}</p></div>`;
    }
    radios.forEach((r) => r.addEventListener("change", draw));
    draw();
    redraws.push(draw);
  }

  window.SITE = { trend, series, Y };
  document.querySelectorAll("[data-trend]").forEach((r) => setupTrend(r, JSON.parse(r.dataset.trend)));
  document.querySelectorAll("[data-calc]").forEach(setupCalc);
  document.querySelectorAll("[data-body]").forEach(setupBody);
  document.querySelectorAll("[data-month]").forEach(setupMonth);
  document.querySelectorAll("[data-sens]").forEach(setupSens);
})();
