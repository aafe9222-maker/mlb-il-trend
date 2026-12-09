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
  const tick = (v, top) => v.toFixed(Number.isInteger(top / 4) ? 0 : Number.isInteger(top / 0.4) ? 1 : 2);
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
      el("text", { x: L - 8, y: y + 4, "text-anchor": "end", class: "ax" }, svg, tick(v, ymax));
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
      el("text", { x: L - 8, y: sy(v) + 4, "text-anchor": "end", class: "ax" }, svg, tick(v, ymax));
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
        <div class="n ${up ? "" : "plain"}">${sign(t.slope)} <small>${METRICS[m].unit}，平均每年的變化</small></div>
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

  // =====================================================================
  // 先認識大聯盟：分區球隊、每年的傷兵名單規定
  // =====================================================================
  const TEAMS = D.team_list;
  const DIV_ORDER = ["美聯東區", "美聯中區", "美聯西區", "國聯東區", "國聯中區", "國聯西區"];
  const RULES_BY_YEAR = {
    2016: ["最短天數：所有球員 15 天", "重傷：60 天名單", "腦震盪：7 天名單", "名稱還叫 disabled list"],
    2017: ["最短天數改成 10 天（所有球員）", "重傷：60 天名單", "腦震盪：7 天名單"],
    2018: ["最短天數：10 天（所有球員）", "重傷：60 天名單", "腦震盪：7 天名單"],
    2019: ["改名：disabled list → injured list", "最短天數：10 天（所有球員）", "重傷：60 天名單"],
    2020: ["疫情：只打 60 場", "最短天數：10 天（所有球員）", "長期名單縮短為 45 天（API 仍寫 60-day）", "另設新冠名單"],
    2021: ["最短天數：10 天（投手也是）", "長期名單恢復 60 天", "仍有防疫規定"],
    2022: ["投手和二刀流恢復 15 天（5 月 2 日起；之前因春訓縮短仍用 10 天）", "野手維持 10 天", "重傷：60 天名單"],
    2023: ["投手 15 天、野手 10 天", "重傷：60 天名單", "腦震盪：7 天名單"],
  };
  [2024, 2025, 2026].forEach((y) => (RULES_BY_YEAR[y] = RULES_BY_YEAR[2023]));

  function setupBasics(root) {
    // 分區球隊
    const grid = root.querySelector("[data-divs]");
    const divs = [];
    TEAMS.forEach((t) => {
      const k = t.league + t.division;
      let d = divs.find((x) => x.k === k);
      if (!d) divs.push((d = { k, league: t.league, division: t.division, teams: [] }));
      d.teams.push(t);
    });
    divs.sort((a, b) => DIV_ORDER.indexOf(a.k) - DIV_ORDER.indexOf(b.k));
    grid.innerHTML = divs.map((d) => `<div class="div card"><h4>${d.k}</h4>${d.teams.map((t) =>
      `<button type="button" class="team" data-team="${t.id}" title="${t.name}">${t.zh}<small>${t.abbr}</small></button>`).join("")}</div>`).join("");
    grid.addEventListener("click", (e) => {
      const b = e.target.closest("[data-team]");
      if (!b) return;
      document.dispatchEvent(new CustomEvent("pickteam", { detail: { team: +b.dataset.team } }));
      document.getElementById("teams").scrollIntoView({ behavior: "smooth" });
    });
    // 每年的規定與數字
    const bar = root.querySelector("[data-years]"), info = root.querySelector("[data-yearinfo]");
    bar.innerHTML = Y.map((y) => `<button type="button" data-y="${y}">${y}</button>`).join("");
    function show(y) {
      const i = Y.indexOf(y);
      bar.querySelectorAll("button").forEach((b) => b.classList.toggle("on", +b.dataset.y === y));
      const players = TEAMS.reduce((a, t) => a + t.all.players[i], 0);
      const stints = D.all.stints[i], days = D.all.il_days[i];
      info.innerHTML = `
        <div class="card"><h4>${y} 年的規定</h4><ul>${RULES_BY_YEAR[y].map((r) => `<li>${r}</li>`).join("")}</ul></div>
        <div class="stats three">
          <div class="card"><div class="big">${y === 2020 ? 60 : 162} 場</div><p>每隊例行賽場數；例行賽共 ${D.season_days[i]} 天</p></div>
          <div class="card"><div class="big">${(players / T).toFixed(1)} 人</div><p>平均每隊有幾位球員進過傷兵名單（全聯盟 ${players.toLocaleString()} 人次）</p></div>
          <div class="card"><div class="big">${(days / (T * D.season_days[i])).toFixed(2)} 人</div><p>每隊每天平均有幾人在傷兵名單上（傷兵期 ${stints.toLocaleString()} 次）</p></div>
        </div>`;
    }
    bar.addEventListener("click", (e) => { const b = e.target.closest("[data-y]"); if (b) show(+b.dataset.y); });
    show(2026);
  }

  // =====================================================================
  // 各隊比較
  // =====================================================================
  const TM = {
    players: { label: "受傷球員人數", unit: "人", digits: 0, get: (t, g, i) => t[g].players[i] },
    stints: { label: "傷兵期次數", unit: "次", digits: 0, get: (t, g, i) => t[g].stints[i] },
    days: { label: "傷兵總天數", unit: "天", digits: 0, get: (t, g, i) => t[g].days[i] },
    perday: { label: "每天平均傷兵人數", unit: "人", digits: 2, get: (t, g, i) => t[g].days[i] / D.season_days[i] },
    il60: { label: "重傷次數（進過 60 天名單）", unit: "次", digits: 0, get: (t, g, i) => t[g].il60[i] },
  };
  const teamById = Object.fromEntries(TEAMS.map((t) => [t.id, t]));
  const avg = (m, g, i) => mean(TEAMS.map((t) => TM[m].get(t, g, i)));
  // 每季「每天平均傷兵人數」÷ 當季 30 隊平均；11 季平均用來排長期名次
  const ratios = (t, g) => Y.map((y, k) => TM.perday.get(t, g, k) / avg("perday", g, k));
  const ratio10 = (t, g) => mean(ratios(t, g));

  // 橫條圖：rows=[{id,label,value,color}]，avgV=聯盟平均
  function hbar(box, { rows, avgV, unit, digits, selected, onPick }) {
    box.innerHTML = "";
    const W = size(box), narrow = W < 600, rh = narrow ? 24 : 22, L = narrow ? 92 : 150, R = 54, TP = 26, B = 8;
    const H = TP + rows.length * rh + B;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, box);
    const vmax = niceMax(Math.max(...rows.map((r) => r.value), avgV) * 1.05);
    const sx = (v) => L + (v / vmax) * (W - L - R);
    for (let k = 0; k <= 4; k++) {
      const v = (vmax * k) / 4;
      el("line", { x1: sx(v), x2: sx(v), y1: TP - 4, y2: H - B, stroke: "#EEE7DB" }, svg);
      el("text", { x: sx(v), y: TP - 10, "text-anchor": "middle", class: "ax" }, svg, tick(v, vmax));
    }
    rows.forEach((r, k) => {
      const y = TP + k * rh, on = r.id === selected;
      const g = el("g", { class: "hrow", "data-id": r.id, cursor: "pointer" }, svg);
      el("rect", { x: 0, y, width: W, height: rh, fill: on ? "#F6E3D8" : "transparent" }, g);
      el("text", { x: L - 8, y: y + rh / 2 + 5, "text-anchor": "end", class: on ? "lab on" : "lab" }, g, r.label);
      el("rect", { x: L, y: y + 4, width: Math.max(1, sx(r.value) - L), height: rh - 8, fill: on ? "#2A2521" : r.color, rx: 2 }, g);
      el("text", { x: sx(r.value) + 5, y: y + rh / 2 + 4, class: "val" }, g, r.value.toFixed(digits));
    });
    el("line", { x1: sx(avgV), x2: sx(avgV), y1: TP - 4, y2: H - B, stroke: "#2A2521", "stroke-dasharray": "5 4" }, svg);
    el("text", { x: sx(avgV) + 4, y: H - B - 4, class: "rule" }, svg, `聯盟平均 ${avgV.toFixed(digits === 0 ? 1 : 2)}`);
    svg.addEventListener("click", (e) => { const g = e.target.closest(".hrow"); if (g) onPick(+g.dataset.id); });
  }

  function setupTeams(root) {
    const $ = (s) => root.querySelector(s);
    const season = $("[data-tseason]"), metric = $("[data-tmetric]"), grp = $("[data-tgroup]"),
      scope = $("[data-tscope]"), sortSel = $("[data-tsort]"), teamA = $("[data-team-a]"), teamB = $("[data-team-b]");
    Y.forEach((y) => season.add(new Option(y + " 年", y)));
    season.value = 2026;
    const byName = [...TEAMS].sort((a, b) => a.abbr.localeCompare(b.abbr));
    byName.forEach((t) => teamA.add(new Option(`${t.zh}（${t.abbr}）`, t.id)));
    teamB.add(new Option("聯盟平均", "avg"));
    byName.forEach((t) => teamB.add(new Option(`${t.zh}（${t.abbr}）`, t.id)));
    teamA.value = TEAMS.find((t) => t.abbr === "LAD").id;
    const LCOLOR = { 美聯: "#B9461A", 國聯: "#4F6D7A" };

    function drawBars() {
      const i = Y.indexOf(+season.value), m = metric.value, g = grp.value, sc = scope.value;
      let list = TEAMS.filter((t) => sc === "all" || t.league === sc || t.league + t.division === sc);
      let rows = list.map((t) => ({ id: t.id, label: `${t.zh} ${t.abbr}`, value: TM[m].get(t, g, i), color: LCOLOR[t.league], t }));
      if (sortSel.value === "desc") rows.sort((a, b) => b.value - a.value);
      if (sortSel.value === "asc") rows.sort((a, b) => a.value - b.value);
      if (sortSel.value === "div") rows.sort((a, b) => DIV_ORDER.indexOf(a.t.league + a.t.division) - DIV_ORDER.indexOf(b.t.league + b.t.division));
      hbar($("[data-tbars]"), { rows, avgV: avg(m, g, i), unit: TM[m].unit, digits: TM[m].digits, selected: +teamA.value,
        onPick: (id) => { teamA.value = id; update(); } });
      $("[data-tnote]").textContent = (+season.value === 2020 && m !== "perday")
        ? "2020 年只打 60 場，次數和天數本來就比較少；跨年比較請改用「每天平均傷兵人數」。" : "";
    }

    function drawTeam() {
      const m = metric.value, g = grp.value, i = Y.indexOf(+season.value);
      const a = teamById[+teamA.value];
      const vals = (t) => Y.map((y, k) => TM[m].get(t, g, k));
      const lines = [{ name: `${a.zh}（${a.abbr}）`, color: "#2A2521", values: vals(a) }];
      if (teamB.value === "avg") lines.push({ name: "聯盟平均", color: "#B9461A", values: Y.map((y, k) => avg(m, g, k)), dash: "6 5" });
      else { const b = teamById[+teamB.value]; lines.push({ name: `${b.zh}（${b.abbr}）`, color: "#4F6D7A", values: vals(b) }); }
      lineChart($("[data-tline]"), { xs: Y, unit: TM[m].unit, digits: TM[m].digits, lines });
      // 排名（1 = 最多）
      const v = TM[m].get(a, g, i), av = avg(m, g, i);
      const rank = 1 + TEAMS.filter((t) => TM[m].get(t, g, i) > v).length;
      const tenRank = 1 + TEAMS.filter((t) => ratio10(t, g) > ratio10(a, g)).length;
      const diff = av ? (v / av - 1) * 100 : 0;
      $("[data-tcard]").innerHTML = `
        <div class="card"><div class="big">${v.toFixed(TM[m].digits)} ${TM[m].unit}</div><p>${a.zh} ${season.value} 年的${TM[m].label}（${{ all: "全部", P: "投手", nonP: "野手" }[g]}）</p></div>
        <div class="card"><div class="big plain">第 ${rank} 名</div><p>30 隊中由多到少的排名（1＝最多）</p></div>
        <div class="card"><div class="big ${diff > 0 ? "" : "plain"}">${sign(diff, 0)}%</div><p>和聯盟平均（${av.toFixed(TM[m].digits === 0 ? 1 : 2)}）比較</p></div>
        <div class="card"><div class="big plain">第 ${tenRank} 名</div><p>長期排名：11 季平均是聯盟平均的 ${(ratio10(a, g) * 100).toFixed(0)}%（就是下面那張表最右欄）</p></div>`;
    }

    // 熱度圖：每格＝該隊該季「每天平均傷兵人數」÷ 當季聯盟平均
    function drawHeat() {
      const g = grp.value, box = $("[data-theat]");
      const rows = [...TEAMS].map((t) => ({ t, r: ratios(t, g) }));
      rows.sort((a, b) => mean(b.r) - mean(a.r));
      const col = (r) => {
        const x = Math.max(-1, Math.min(1, (r - 1) / 0.5));
        const bg = x >= 0 ? `rgba(185,70,26,${0.12 + 0.85 * x})` : `rgba(79,109,122,${0.12 + 0.6 * -x})`;
        return `background:${bg};color:${Math.abs(x) > 0.6 ? "#fff" : "#2A2521"}`;
      };
      box.innerHTML = `<table class="heat"><thead><tr><th></th>${Y.map((y) => `<th>${String(y).slice(2)}</th>`).join("")}<th>平均</th></tr></thead><tbody>` +
        rows.map(({ t, r }) => `<tr><th data-team="${t.id}">${t.zh}</th>${r.map((v, k) =>
          `<td style="${col(v)}" data-team="${t.id}" data-y="${Y[k]}" title="${t.zh} ${Y[k]}：聯盟平均的 ${(v * 100).toFixed(0)}%">${(v * 100).toFixed(0)}</td>`).join("")}
          <td class="avg">${(mean(r) * 100).toFixed(0)}</td></tr>`).join("") + "</tbody></table>";
    }

    function update() { drawBars(); drawTeam(); }
    [season, metric, scope, sortSel, teamA, teamB].forEach((e) => e.addEventListener("change", update));
    grp.addEventListener("change", () => { update(); drawHeat(); });
    $("[data-theat]").addEventListener("click", (e) => {
      const c = e.target.closest("[data-team]");
      if (!c) return;
      teamA.value = c.dataset.team;
      if (c.dataset.y) season.value = c.dataset.y;
      update();
      root.querySelector("[data-tbars]").scrollIntoView({ behavior: "smooth", block: "start" });
    });
    document.addEventListener("pickteam", (e) => { teamA.value = e.detail.team; update(); });
    update(); drawHeat();
    redraws.push(update);
  }

  // =====================================================================
  // 制度改變：時間軸、資料裡看得到的變化、2022 機械效果試算
  // =====================================================================
  const G04 = "https://github.com/aafe9222-maker/mlb-il-trend/blob/main/docs/04_查證紀錄.md";
  const CHANGES = [
    { key: "2011", label: "2011", years: [], title: "新增 7 天腦震盪名單",
      what: "腦震盪的球員可以先放進 7 天名單，不用一放就是 15 天。",
      seen: "看得到：每年都有 7 天名單，但很少（投手加野手每季約 6–25 次）。",
      effect: "在資料期間（2016 年起）之前就有了，十年內沒有變，不影響趨勢。",
      src: [["MLB Glossary：7-day IL", "https://www.mlb.com/glossary/injuries/7-day-injured-list"]] },
    { key: "2017", label: "2017", years: [2017], title: "15 天名單改成 10 天",
      what: "2017–2021 年勞資協議把所有球員的最短天數從 15 天縮短成 10 天。",
      seen: "看得到：2016 年的傷兵期幾乎都是 15 天名單，2017 年起變成 10 天名單（下面的圖切到「次數」就看得到顏色整個換掉）。",
      effect: "傷兵期的「次數」變多：2016→2017 全聯盟 +27%。輕傷可以只休 10 天，球隊也比較容易用傷兵名單調整名冊。所以我用「天數」當主指標，次數只當對照。",
      src: [["MLB Glossary：10-day IL", "https://www.mlb.com/glossary/injuries/10-day-injured-list"], ["Wikipedia：Injured list", "https://en.wikipedia.org/wiki/Injured_list"]] },
    { key: "2019", label: "2019", years: [2019], title: "disabled list 改名為 injured list",
      what: "名稱從「傷殘名單」改成「傷兵名單」，規則本身沒變。",
      seen: "部分：API 的文字沒有統一，2021 年仍有 99 筆寫「disabled list」，2016–2018 也有被改寫成「injured」的紀錄。",
      effect: "只影響文字。我的分類規則兩種寫法都接受，所以不影響數字。",
      src: [["MLB Glossary：60-day IL", "https://www.mlb.com/glossary/injuries/60-day-injured-list"]] },
    { key: "2020", label: "2020", years: [2020], title: "疫情短球季：60 場、長期名單 45 天、新冠名單",
      what: "球季只打 60 場；所有球員最短 10 天；60 天名單縮短為 45 天；另外設新冠名單（沒有最短、最長天數）。",
      seen: "10 天看得到；但資料裡一筆「45-day」都沒有，仍寫 60-day；新冠名單也沒有獨立標示。",
      effect: "球季短，所以每年都用「每隊每天」標準化。2020 年寫成 60-day 的都當長期名單處理。主要趨勢排除 2020–21 兩個疫情球季，另外也算了包含它們的版本（圖上空心點）。",
      src: [["MLB.com：2020 球季新規則", "https://www.mlb.com/news/mlb-announces-new-features-for-2020-season"], ["FanGraphs：2020 名冊規則", "https://blogs.fangraphs.com/understanding-this-years-revised-roster-rules"]] },
    { key: "2021", label: "2021", years: [2021], title: "仍是 10 天，長期名單恢復 60 天",
      what: "投手也還是 10 天名單；長期名單恢復 60 天；仍有防疫規範。",
      seen: "看得到：2021 年投手的傷兵期 626 次從 10 天名單開始，15 天名單 0 次。",
      effect: "2021 年傷兵期次數是十一季最多，而且結束日要靠推定的比例最高（64%）。所以和 2020 年一起排除在主要趨勢外，另做敏感度分析。",
      src: [["MLB.com：2021 健康安全規範", "https://www.mlb.com/amp/news/health-and-safety-protocols-for-2021-mlb-season.html"]] },
    { key: "2022", label: "2022", years: [2022], title: "投手和二刀流恢復 15 天，野手維持 10 天",
      what: "新勞資協議讓投手和二刀流球員回到 15 天名單。但因為封館縮短春訓，投手的 10 天名單用到 5 月 1 日，5 月 2 日起才改成 15 天。",
      seen: "看得到：2022 年投手有 143 次從 10 天名單開始，正好是這段過渡期；2023 年起投手幾乎都是 15 天名單。我一開始以為 143 次是錯誤，查到過渡規定後才確認資料是對的。",
      effect: "投手的次數下降、每次待的天數變長。最短天數變長會讓輕傷的天數「機械性」增加，但我估計上限只有每隊每天 +0.08 人，遠小於實際多出來的 +1.7 人（下面可以自己試算）。",
      src: [["MLB Glossary：15-day IL", "https://www.mlb.com/glossary/injuries/15-day-injured-list"], ["MLB.com：2022 年 5 月名冊規則", "https://www.mlb.com/marlins/news/mlb-extends-14-pitcher-limit"]] },
    { key: "every", label: "每年", years: [], title: "世界大賽後 5 天內，60 天名單的球員移回 40 人名單",
      what: "休賽季沒有傷兵名單；世界大賽結束後 5 天內，60 天名單上的球員都要移回 40 人名單。",
      seen: "看得到：很多 60 天傷兵期都在 11 月初「啟用」。",
      effect: "這是我的規則 R8「傷兵期不跨季」的依據：每個傷兵期只算開始那一年的例行賽，不會把休賽季算成傷兵天數。",
      src: [["SI：Cubs 季後啟用 Justin Steele", "https://www.si.com/mlb/cubs/onsi/news/why-cubs-activated-justin-steele-from-60-day-il-in-post-world-series-move"], ["MLB.com：Red Sox 季後恢復 6 名球員", "https://www.mlb.com/press-release/press-release-red-sox-reinstate-six-players-from-60-day-injured-list"]] },
  ];
  const LIST_COLOR = { 7: "#9AA5B1", 10: "#4F6D7A", 15: "#B9461A", 60: "#2A2521" };
  const LIST_NAME = { 7: "7 天（腦震盪）", 10: "10 天", 15: "15 天", 60: "60 天" };

  // 堆疊長條圖：stacks = [{name,color,values}]
  function stackChart(box, { xs, stacks, unit, digits = 0, pct = false, mark = [] }) {
    box.innerHTML = "";
    const W = size(box), narrow = W < 600, H = narrow ? 280 : 330, L = narrow ? 38 : 50, R = 8, TP = 16, B = 34;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, box);
    const tot = xs.map((x, i) => stacks.reduce((a, s) => a + s.values[i], 0));
    const val = (s, i) => (pct ? (tot[i] ? (s.values[i] / tot[i]) * 100 : 0) : s.values[i]);
    const ymax = pct ? 100 : niceMax(Math.max(...tot) * 1.05);
    const sy = (y) => TP + (1 - y / ymax) * (H - TP - B);
    const slot = (W - L - R) / xs.length, bw = slot * 0.7;
    xs.forEach((x, i) => { if (mark.includes(x)) el("rect", { x: L + slot * i, y: TP, width: slot, height: H - TP - B, fill: "#F6E3D8" }, svg); });
    for (let k = 0; k <= 4; k++) {
      const v = (ymax * k) / 4;
      el("line", { x1: L, x2: W - R, y1: sy(v), y2: sy(v), stroke: "#E6DED0" }, svg);
      el("text", { x: L - 8, y: sy(v) + 4, "text-anchor": "end", class: "ax" }, svg, tick(v, ymax) + (pct ? "%" : ""));
    }
    xs.forEach((x, i) => {
      const cx = L + slot * i + (slot - bw) / 2;
      if (!narrow || i % 2 === 0) el("text", { x: cx + bw / 2, y: H - 12, "text-anchor": "middle", class: "ax" }, svg, String(x));
      let acc = 0;
      stacks.forEach((s) => {
        const v = val(s, i);
        if (v <= 0) return;
        const r = el("rect", { x: cx, y: sy(acc + v), width: bw, height: sy(acc) - sy(acc + v), fill: s.color }, svg);
        el("title", {}, r, `${x} ${s.name}：${s.values[i]} ${unit}（${tot[i] ? ((s.values[i] / tot[i]) * 100).toFixed(0) : 0}%）`);
        acc += v;
      });
    });
    const lg = document.createElement("div");
    lg.className = "legend";
    lg.innerHTML = stacks.map((s) => `<span><i style="background:${s.color};height:10px"></i>${s.name}</span>`).join("") + `<span>滑鼠移到長條上看數字</span>`;
    box.appendChild(lg);
  }

  function setupRules(root) {
    const R = D.rules;
    const $ = (s) => root.querySelector(s);
    const bar = $("[data-changes]"), card = $("[data-change]");
    const who = $("[data-rwho]"), view = $("[data-rview]"), chart = $("[data-rchart]");
    let marked = [2022];
    bar.innerHTML = CHANGES.map((c) => `<button type="button" data-k="${c.key}"><b>${c.label}</b><span>${c.title}</span></button>`).join("");
    function pick(k) {
      const c = CHANGES.find((x) => x.key === k);
      bar.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.k === k));
      card.innerHTML = `<h4>${c.label === "每年" ? "每年" : c.label + " 年"}：${c.title}</h4>
        <dl><dt>改了什麼</dt><dd>${c.what}</dd><dt>資料裡看得到嗎</dt><dd>${c.seen}</dd><dt>對這份分析的影響</dt><dd>${c.effect}</dd>
        <dt>出處</dt><dd>${c.src.map(([t, u]) => `<a href="${u}" target="_blank" rel="noopener">${t}</a>`).join("、")}；查證過程見 <a href="${G04}" target="_blank" rel="noopener">04 查證紀錄</a></dd></dl>`;
      marked = c.years;
      draw();
    }
    function draw() {
      const g = who.value;
      if (view.value === "median") {
        lineChart(chart, { xs: Y, unit: "天", digits: 1, rules: true,
          lines: [{ name: "投手", color: COLOR.P, values: R.median.P }, { name: "野手", color: COLOR.nonP, values: R.median.nonP }] });
        $("[data-rcap]").textContent = "每次傷兵期在例行賽內待幾天的中位數（一半比這短、一半比這長）。2020 年球季短，所以特別低。這張圖不分投手野手切換，兩條都畫。";
        return;
      }
      stackChart(chart, { xs: Y, unit: "次", pct: view.value === "pct", mark: marked,
        stacks: [60, 15, 10, 7].map((k) => ({ name: LIST_NAME[k], color: LIST_COLOR[k], values: R.lists[g][k] })) });
      $("[data-rcap]").textContent = `${g === "P" ? "投手" : "野手"}每季的傷兵期，依「第一次登錄的名單」分顏色；後來轉 60 天名單的仍算在第一次的名單。淡紅底是上面選到的年份。`;
    }
    bar.addEventListener("click", (e) => { const b = e.target.closest("[data-k]"); if (b) pick(b.dataset.k); });
    who.addEventListener("change", draw);
    view.addEventListener("change", () => { who.disabled = view.value === "median"; draw(); });
    pick("2017");
    redraws.push(draw);

    // 2022 機械效果試算
    const nIn = $("[data-mn]"), dIn = $("[data-md]"), out = $("[data-mout]");
    const i17 = Y.indexOf(2017), base = [0, 1, 2].map((k) => R.short_P[i17 + k]);
    const days = mean([0, 1, 2].map((k) => D.season_days[i17 + k]));
    const ps = series("il_days", "P");
    const pick5 = (a, b) => mean(Y.map((y, i) => (y >= a && y <= b ? ps[i] : null)).filter((v) => v != null));
    const observed = pick5(2022, 2026) - pick5(2017, 2019);
    $("[data-mbase]").textContent = `2017、2018、2019 年分別是 ${base.join("、")} 次`;
    nIn.value = Math.max(...base);
    function calc() {
      const n = +nIn.value, d = +dIn.value;
      const v = (n * d) / (T * days);
      $("[data-mnv]").textContent = n; $("[data-mdv]").textContent = d;
      const w = Math.min(100, (v / observed) * 100);
      out.innerHTML = `<div class="calc-formula">${n} 次 × ${d} 天 ÷（30 隊 × ${days.toFixed(0)} 天）＝ <b>每隊每天 +${v.toFixed(2)} 人</b></div>
        <div class="mbar"><span>制度最多造成</span><i style="width:${Math.max(w, 0.6)}%"></i><em>+${v.toFixed(2)}</em></div>
        <div class="mbar obs"><span>實際多出來</span><i style="width:100%"></i><em>+${observed.toFixed(2)}</em></div>
        <p class="cap">照這個設定，制度造成的部分只占實際增幅的 ${((v / observed) * 100).toFixed(0)}%。實際增幅＝投手每隊每天傷兵人數 2022–26 平均 ${pick5(2022, 2026).toFixed(2)} − 2017–19 平均 ${pick5(2017, 2019).toFixed(2)}。</p>`;
    }
    nIn.addEventListener("input", calc); dIn.addEventListener("input", calc);
    calc();
  }

  // =====================================================================
  // 2020 年為什麼跳這麼高：用資料拆解（不是因果證明）
  // =====================================================================
  function setupWhy(root) {
    const R = D.rules, $ = (q) => root.querySelector(q);
    const KEY = { il_days: "days", il60: "il60", stints: "stints" };
    const i20 = Y.indexOf(2020), d = D.season_days;
    const adj = (m, g) => raw(m, g).map((v, i) => METRICS[m].per(v - R.noreason[g][KEY[m]][i], d[i]));
    const avgY = (arr, a, b) => mean(Y.map((y, i) => (y >= a && y <= b ? arr[i] : null)).filter((v) => v != null));
    const metric = $("[data-wmetric]"), drop = $("[data-wdrop]");
    function draw() {
      const m = metric.value, lines = [{ name: "投手：全部傷兵期", color: COLOR.P, values: series(m, "P") }];
      if (drop.checked) lines.push({ name: "投手：拿掉沒寫原因的", color: "#2A2521", values: adj(m, "P"), dash: "6 5" });
      lineChart($("[data-wchart]"), { xs: Y, unit: METRICS[m].unit, digits: 2, lines, shade: [2020, 2022] });
    }
    metric.addEventListener("change", draw); drop.addEventListener("change", draw);
    draw(); redraws.push(draw);

    // 三個原因的數字都從資料算，不寫死
    const n = (g, k) => R.noreason[g][k][i20], tot = raw("stints", "P")[i20];
    const op = R.opening_P, per100 = (v, i) => (v / T / d[i]) * 100;
    const op16 = [0, 1, 2].map((k) => per100(op[k], k));
    const il60 = series("il60", "P"), days = series("il_days", "P"), daysAdj = adj("il_days", "P");
    const pct = (a, b) => ((a / b - 1) * 100).toFixed(0);
    const normal = R.noreason.P.stints.filter((v, i) => Y[i] < 2020 || Y[i] > 2022);
    $("[data-wwhy]").innerHTML = `
      <div class="card"><div class="big">${d[i20]} 天</div><h4>球季太短，開季時一次登錄的被放大</h4>
        <p>2020 年 7 月 23 日才開季。開季當天（含之前）就在名單上的投手傷兵期有 ${op[i20]} 次，攤在只有 ${d[i20]} 天的球季，等於每隊每 100 天 ${per100(op[i20], i20).toFixed(2)} 次；2016–18 年只有 ${Math.min(...op16).toFixed(2)}–${Math.max(...op16).toFixed(2)} 次。這主要放大「次數」。（推測：可能包含停擺和夏季集訓期間的傷，資料無法確認受傷日期）</p></div>
      <div class="card"><div class="big">45 天</div><h4>長期名單變短，「重傷」比較容易進</h4>
        <p>2020 年長期名單只要待 45 天（資料仍寫 60-day），門檻比平常低，在只有 ${d[i20]} 天的球季，等於大半季都不能出賽。投手重傷 2020 年每隊每 100 天 ${il60[i20].toFixed(2)} 次，2019 年是 ${il60[i20 - 1].toFixed(2)} 次。所以 2020 年的「重傷」不能和其他年直接比。</p></div>
      <div class="card"><div class="big">${((n("P", "stints") / tot) * 100).toFixed(0)}%</div><h4>很多傷兵期沒寫原因</h4>
        <p>2020 年投手 ${tot} 次傷兵期，有 ${n("P", "stints")} 次沒寫原因（2021 年 ${R.noreason.P.stints[i20 + 1]} 次）；2016–19、2023–26 年每季只有 ${Math.min(...normal)}–${Math.max(...normal)} 次。這段期間新冠相關的登錄多半不公布原因，所以這些很可能和新冠有關（推估，資料沒有標示）。拿掉它們，2020 年投手每隊每天傷兵人數從 ${days[i20].toFixed(2)} 變 ${daysAdj[i20].toFixed(2)} 人。</p></div>`;
    const a1 = avgY(daysAdj, 2017, 2019), a2 = avgY(daysAdj, 2022, 2026);
    const tr = trend(Y.filter((y) => y !== 2020 && y !== 2021), daysAdj.filter((v, i) => Y[i] !== 2020 && Y[i] !== 2021));
    $("[data-wsum]").innerHTML = `<b>那「投手變多」是新冠造成的嗎？不是。</b>把沒寫原因的傷兵期全部拿掉，投手每隊每天傷兵人數 2017–19 平均 ${a1.toFixed(2)} → 2022–26 平均 ${a2.toFixed(2)} 人（+${pct(a2, a1)}%，主分析是 +45%）；十年趨勢 ${sign(tr.slope)} 人／年，可能範圍 ${fmt(tr.lo)} ～ ${fmt(tr.hi)}，${tr.lo > 0 ? "整個大於 0，仍然確實在增加" : "範圍包含 0"}。2020–21 年的數字有一部分是疫情的特殊狀況，但 2022 年以後的高水準不是。`;
  }

  window.SITE = { trend, series, Y, TM, avg, TEAMS };
  document.querySelectorAll("[data-why]").forEach(setupWhy);
  document.querySelectorAll("[data-rules-sec]").forEach(setupRules);
  document.querySelectorAll("[data-basics]").forEach(setupBasics);
  document.querySelectorAll("[data-teams]").forEach(setupTeams);
  document.querySelectorAll("[data-trend]").forEach((r) => setupTrend(r, JSON.parse(r.dataset.trend)));
  document.querySelectorAll("[data-calc]").forEach(setupCalc);
  document.querySelectorAll("[data-body]").forEach(setupBody);
  document.querySelectorAll("[data-month]").forEach(setupMonth);
  document.querySelectorAll("[data-sens]").forEach(setupSens);
})();
