/* Milk Collection Quality & Pricing Analysis — website
   Everything shown here was produced by build_website.py (Python) and stored in site_data.js. */
(function () {
  "use strict";
  const S = window.SITE;
  if (!S) { document.getElementById("app").hidden = true; document.getElementById("nodata").hidden = false; return; }

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  const icon = (n, cls = "") => `<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${(window.ICONS || {})[n] || ""}</svg>`;
  const MEMBER_ICONS = ["database", "trending-up", "sigma", "layout-dashboard"];
  const SHORT = ["Data & Cleaning", "Trends & Seasons", "Quality & Price", "Dashboard & Findings"];
  const fmt = v => (typeof v === "number" ? (Number.isInteger(v) ? v.toLocaleString("en-IN") : v.toLocaleString("en-IN", { maximumFractionDigits: 3 })) : v === null ? "" : String(v));

  const state = { ds: S.order[0], view: "All dairies", page: "home", uploaded: null };
  let CARDS = [], FIGS = [], observer = null;

  // ---------- small persistent store (team names) ----------
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* ignore */ } },
  };
  const names = store.get("milk_team_names", S.team.map(t => t.name));
  const memberName = i => names[i] || S.team[i].name;

  // ---------- helpers ----------
  const ds = () => (state.ds === "__upload" ? state.uploaded : S.datasets[state.ds]);
  const view = () => { const d = ds(); return d && d.views ? (d.views[state.view] || d.views["All dairies"]) : null; };

  function pagesFor(d) {
    if (!d) return [];
    if (d.kind === "upload") return [{ id: "explorer", ico: "table-2", label: "Data Explorer", sub: "Your uploaded CSV" }, { id: "how", ico: "book-open", label: "How it works", sub: "Run the Python" }];
    const p = [{ id: "home", ico: "house", label: "Overview", sub: d.kind === "milk" ? "Project & team" : "Dataset summary" }];
    if (d.kind === "milk") {
      S.team.forEach((t, i) => p.push({ id: t.section, ico: MEMBER_ICONS[i], label: SHORT[i], sub: memberName(i), member: i }));
      p.push({ sep: true });
    }
    p.push({ id: "eda", ico: "clipboard-list", label: "EDA Report", sub: "Automatic profile of this file" });
    p.push({ id: "explorer", ico: "table-2", label: "Data Explorer", sub: "Table & chart builder" });
    p.push({ id: "how", ico: "book-open", label: "How it works", sub: "Python code & build log" });
    return p;
  }

  // ---------- sidebar ----------
  function renderSidebar() {
    const sel = $("#dsSelect");
    const opts = S.order.map(f => `<option value="${esc(f)}">${esc(f)}${S.datasets[f].kind === "milk" ? " (milk data)" : ""}</option>`);
    if (state.uploaded) opts.push(`<option value="__upload">Uploaded: ${esc(state.uploaded.file)}</option>`);
    sel.innerHTML = opts.join("");
    sel.value = state.ds;

    const d = ds();
    const vw = $("#viewWrap");
    if (d && d.views && Object.keys(d.views).length > 1) {
      vw.hidden = false;
      const cur = state.view in d.views ? state.view : "All dairies";
      $("#viewSeg").innerHTML = Object.keys(d.views).map(v =>
        `<button class="seg-btn ${v === cur ? "on" : ""}" data-view="${esc(v)}" aria-pressed="${v === cur}">${esc(v === "All dairies" ? "All" : v)}</button>`).join("");
    } else vw.hidden = true;

    const pages = pagesFor(d);
    if (!pages.some(p => p.id === state.page)) state.page = pages[0].id;
    $("#nav").innerHTML = pages.filter(p => !p.sep).map(p =>
      `<button class="tabnav ${p.id === state.page ? "active" : ""}" data-page="${p.id}"${p.member !== undefined ? ` data-tip="Presented by ${esc(p.sub)}"` : ""}>${esc(p.label)}</button>`).join("");
    $("#sideFoot").innerHTML = `<span>Results computed in Python by <code>build_website.py</code> on ${esc(S.built)}</span><span>${S.order.length} CSV files in the data folder</span>`;
  }

  // ---------- figures (rendered lazily when scrolled into view) ----------
  function figDiv(fig) {
    const id = "fig" + FIGS.length;
    FIGS.push({ id, fig });
    const h = (fig.layout && fig.layout.height) || 420;
    return `<div class="fig loading" id="${id}" style="height:${h}px"></div>`;
  }
  // professional chart theme applied on top of the template Python exported
  const REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TPL = (() => {
    const t = JSON.parse(JSON.stringify(S.template || { layout: {} }));
    const L = t.layout = t.layout || {};
    const axis = a => Object.assign(a || {}, { gridcolor: "#edf0f4", linecolor: "#cfd6df", zerolinecolor: "#dfe4ea", tickcolor: "#cfd6df",
      tickfont: { color: "#5b6573", size: 11 }, title: Object.assign((a && a.title) || {}, { font: { color: "#3b4552", size: 12 } }) });
    L.xaxis = axis(L.xaxis); L.yaxis = axis(L.yaxis);
    Object.assign(L, {
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "#ffffff",
      font: { family: "IBM Plex Sans, system-ui, -apple-system, Segoe UI, Roboto, sans-serif", color: "#3b4552", size: 12 },
      title: Object.assign(L.title || {}, { font: { size: 14, color: "#121a24" } }),
      hoverlabel: { bgcolor: "#121a24", bordercolor: "#121a24", font: { color: "#f4f6f9", size: 12 } },
      legend: Object.assign(L.legend || {}, { font: { size: 11.5, color: "#3b4552" }, bgcolor: "rgba(0,0,0,0)" }),
      hovermode: L.hovermode || "closest",
    });
    return t;
  })();
  function plot(el, fig) {
    const layout = Object.assign({}, fig.layout, { template: TPL, autosize: true });
    delete layout.width;
    // a secondary axis keeps its own clean ticks instead of copying the primary axis
    Object.keys(layout).forEach(k => { if (/^yaxis\d+$/.test(k) && layout[k] && layout[k].overlaying) layout[k] = Object.assign({ tickmode: "auto", tickformat: ".1f" }, layout[k]); });
    Plotly.newPlot(el, fig.data, layout, { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["lasso2d", "select2d"] });
    el.classList.remove("loading");
    el.classList.add("drawn");
  }
  function mountFigs() {
    if (observer) observer.disconnect();
    const byId = Object.fromEntries(FIGS.map(f => [f.id, f.fig]));
    const draw = el => { if (!el.dataset.done) { el.dataset.done = 1; try { plot(el, byId[el.id]); } catch (e) { el.textContent = "Chart error: " + e.message; } } };
    if ("IntersectionObserver" in window) {
      observer = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { draw(e.target); observer.unobserve(e.target); } }), { rootMargin: "400px" });
      FIGS.forEach(f => { const el = document.getElementById(f.id); if (el) observer.observe(el); });
    } else FIGS.forEach(f => { const el = document.getElementById(f.id); if (el) draw(el); });
  }
  function purge() {
    $$(".js-plotly-plot").forEach(el => { try { Plotly.purge(el); } catch (e) { } });
    FIGS = []; CARDS = [];
  }

  // ---------- Python syntax highlight ----------
  const PY = /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(def|return|for|in|if|elif|else|import|from|as|with|not|and|or|is|None|True|False|lambda|try|except|global|while|break|continue|class|pass)\b|\b(\d+\.?\d*)\b|\b([A-Za-z_]\w*)(?=\()/g;
  function highlight(src) {
    let out = "", last = 0, m;
    PY.lastIndex = 0;
    while ((m = PY.exec(src))) {
      out += esc(src.slice(last, m.index));
      const cls = m[1] ? "com" : m[2] ? "str" : m[3] ? "kw" : m[4] ? "num" : "fnc";
      out += `<span class="${cls}">${esc(m[0])}</span>`;
      last = PY.lastIndex;
    }
    return out + esc(src.slice(last));
  }

  // ---------- tables ----------
  function tableHTML(t, sort) {
    if (!t) return `<div class="empty">No table for this result.</div>`;
    let rows = t.rows.slice();
    if (sort && sort.col != null) {
      const c = sort.col, dir = sort.dir;
      rows.sort((a, b) => { const x = a[c], y = b[c]; if (x === y) return 0; if (x === null) return 1; if (y === null) return -1; return (x > y ? 1 : -1) * dir; });
    }
    const head = t.columns.map((c, i) => `<th data-col="${i}">${esc(c)}${sort && sort.col === i ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</th>`).join("");
    const body = rows.map(r => `<tr>${r.map(v => `<td class="${typeof v === "number" ? "num" : ""}">${esc(fmt(v))}</td>`).join("")}</tr>`).join("");
    const note = t.total_rows > t.rows.length ? `<div class="pager">Showing ${t.rows.length} of ${t.total_rows.toLocaleString()} rows — download CSV for all shown rows</div>` : "";
    return `<div class="table-wrap"><table class="data"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>${note}`;
  }
  function downloadCSV(t, name) {
    const q = v => { const s = v === null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const csv = [t.columns.map(q).join(",")].concat(t.rows.map(r => r.map(q).join(","))).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = name + ".csv";
    document.body.appendChild(a); a.click(); a.remove();
  }

  // ---------- result cards ----------
  function card(it) {
    const idx = CARDS.push(it) - 1;
    const figs = (it.figs || []).map(figDiv).join("");
    // results without a chart open their table (or printed output) straight away
    const auto = figs || it.findings ? "" : it.table ? "table" : "output";
    const findings = it.findings ? `<ul class="findings">${it.findings.map(f => `<li>${md(f)}</li>`).join("")}</ul>` : "";
    return `<article class="card ${it.wide ? "wide" : ""}" data-card="${idx}">
      <div class="card-head"><h3>${esc(it.title)}</h3><span class="fn mono" data-tip="Function in analysis.py">${esc(it.func)}()</span></div>
      ${it.insight ? `<p class="insight">${md(it.insight)}</p>` : ""}
      ${findings}
      ${figs ? `<div class="figs">${figs}</div>` : ""}
      <div class="tabs">
        <button class="tab ${auto === "output" ? "on" : ""}" data-tab="output" data-tip="What Python printed">${icon("terminal")}Python output</button>
        <button class="tab" data-tab="code" data-tip="Source code of this result">${icon("code")}Python code</button>
        ${it.table ? `<button class="tab ${auto === "table" ? "on" : ""}" data-tab="table" data-tip="Sortable result table">${icon("table")}Table</button><button class="tab" data-tab="csv" data-tip="Download as CSV">${icon("download")}CSV</button>` : ""}
      </div>
      <div class="panel" ${auto ? "" : "hidden"}>${auto === "table" ? tableHTML(it.table) : auto === "output" ? consoleHTML(it) : ""}</div>
    </article>`;
  }
  function consoleHTML(it) {
    const call = (it.call || "").split("\n").map((l, i) => `<span class="prompt">${i ? "... " : ">>> "}</span><span class="call">${esc(l)}</span>`).join("\n");
    return `<pre class="console">${call}\n${esc(it.output || "")}</pre>`;
  }
  function onCardClick(e) {
    const tab = e.target.closest(".tab");
    const th = e.target.closest("th[data-col]");
    const el = e.target.closest("[data-card]");
    if (!el) return;
    const it = CARDS[+el.dataset.card];
    const panel = $(".panel", el);
    if (th) {
      const c = +th.dataset.col;
      it._sort = it._sort && it._sort.col === c ? { col: c, dir: -it._sort.dir } : { col: c, dir: -1 };
      panel.innerHTML = tableHTML(it.table, it._sort);
      return;
    }
    if (!tab) return;
    const k = tab.dataset.tab;
    if (k === "csv") { downloadCSV(it.table, it.id); return; }
    const was = tab.classList.contains("on");
    $$(".tab", el).forEach(b => b.classList.remove("on"));
    if (was) { panel.hidden = true; return; }
    tab.classList.add("on");
    panel.hidden = false;
    panel.classList.remove("anim"); void panel.offsetWidth; panel.classList.add("anim");
    if (k === "output") panel.innerHTML = consoleHTML(it);
    if (k === "code") panel.innerHTML = `<pre class="console code"><span class="hdr"># analysis.py — function that produced this result</span>\n${highlight(S.code[it.func] || "# source not available")}</pre>`;
    if (k === "table") panel.innerHTML = tableHTML(it.table, it._sort);
  }

  // ---------- pages ----------
  function kpiHTML(k) {
    if (!k) return "";
    return `<div class="kpis">${Object.entries(k).map(([a, b]) => `<div class="kpi"><div class="k">${esc(a)}</div><div class="v" data-final="${esc(b)}">${esc(b)}</div></div>`).join("")}</div>`;
  }
  function rawBanner(d) {
    return d.is_raw ? `<div class="banner">${icon("triangle-alert")}<div>You are viewing the <b>raw</b> file. It was only lightly prepared, so the numbers still include data-entry errors. Switch to <b>milk_collection_clean.csv</b> for final results; Member 1 shows how it was cleaned.</div></div>` : "";
  }

  function pageHome(d) {
    if (d.kind !== "milk") {
      return `<div class="page-head"><div class="eyebrow">Dataset</div><h1>${esc(d.file)}</h1>
        <p class="lead">${d.rows.toLocaleString()} rows · ${d.cols} columns</p>
        <div class="chips">${d.columns.map(c => `<span class="chip">${esc(c)}</span>`).join("")}</div></div>
        <div class="banner info">${icon("info")}<div>This file is not milk-collection data, so the member sections are hidden. Open the <b>EDA Report</b> or the <b>Data Explorer</b>.</div></div>
        <div class="grid">${(d.generic || []).slice(0, 2).map(card).join("")}</div>`;
    }
    const P = S.project, v = view();
    const findings = v.m4.find(x => x.id === "findings");
    return `${rawBanner(d)}
      <section class="intro">
        <div class="kicker">AAT project · Data analytics</div>
        <h1>${esc(P.title)}</h1>
        <p class="lead">${esc(P.subtitle)}. ${esc(P.problem)}</p>
        <p class="meta-line"><b>${d.rows.toLocaleString("en-US")}</b> records <span class="dot"></span> <b>${d.farmers}</b> farmers <span class="dot"></span>
          <b>${d.villages}</b> villages <span class="dot"></span> ${esc(d.date_range)} <span class="dot"></span> Viewing <b>${esc(state.view)}</b></p>
      </section>
      <section class="block">
        <h2 class="block-title">Who presents what</h2>
        <div class="team">${S.team.map((t, i) => `
          <div class="tm">
            <div class="tm-num">Member ${i + 1} · ${esc(t.presentation)}</div>
            <div class="name-row"><span class="name" contenteditable="true" spellcheck="false" data-member="${i}" data-tip="Click to edit">${esc(memberName(i))}</span>${icon("pencil", "edit-hint")}</div>
            <div class="topic">${esc(t.topic)}</div>
            <div class="rub">${esc(t.rubric)}</div>
            <button class="go" data-go="${t.section}">Open section${icon("arrow-right")}</button>
          </div>`).join("")}</div>
      </section>
      <section class="block">
        <h2 class="block-title">Headline numbers <span class="muted">· ${esc(state.view)}</span></h2>
        ${kpiHTML(v.kpis)}
      </section>
      ${findings ? `<section class="block"><h2 class="block-title">Key findings</h2><ol class="findings-list">${findings.findings.map(f => `<li>${md(f)}</li>`).join("")}</ol></section>` : ""}
      <section class="block">
        <h2 class="block-title">Objectives</h2>
        <ol class="objectives">${P.objectives.map(o => `<li><b>${esc(o[0])}</b><span>${esc(o[1])}</span></li>`).join("")}</ol>
      </section>`;
  }

  function pageMember(d, sec) {
    const i = S.team.findIndex(t => t.section === sec), t = S.team[i];
    const items = sec === "m1" ? d.m1 : view()[sec];
    const scope = sec === "m1" ? "Covers the whole data folder, so the dairy filter does not apply"
      : `Dairy: <b>${esc(state.view)}</b>`;
    return `${rawBanner(d)}
      <div class="member-layout">
        <div class="member-main">
          <header class="page-head">
            <div class="kicker">Member ${i + 1} · ${esc(t.presentation)}</div>
            <h1>${esc(t.topic)}</h1>
            <p class="meta-line">Presented by <b>${esc(memberName(i))}</b> <span class="dot"></span> ${items.length} results <span class="dot"></span> ${scope}</p>
          </header>
          ${sec === "m4" ? kpiHTML(view().kpis) : ""}
          <div class="grid">${items.map(card).join("")}</div>
          ${sec === "m4" ? `<div class="card wide builder-card"><div class="card-head"><h3>Live chart builder</h3><span class="fn">runs in the browser</span></div>${builderHTML("b4")}</div>` : ""}
        </div>
        <aside class="rail">
          <div class="rail-block"><div class="rail-label">Presenter</div><div class="rail-name">${esc(memberName(i))}</div><div class="rail-sub">${esc(t.presentation)}</div></div>
          <div class="rail-block"><div class="rail-label">Rubric</div><div class="rail-sub">${esc(t.rubric)}</div></div>
          <div class="rail-block"><div class="rail-label">Speaker notes</div><ol class="rail-notes">${t.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ol></div>
        </aside>
      </div>`;
  }

  function pageEDA(d) {
    return `${rawBanner(d)}<div class="page-head"><div class="eyebrow">Automatic EDA</div><h1>${esc(d.file)}</h1>
      <p class="lead">A generic profile produced by Python for this file${d.kind === "milk" ? " (computed on a random sample of up to 50,000 rows)" : ""}. Works for any CSV you add to the data folder.</p></div>
      <div class="grid">${(d.generic || []).map(card).join("")}</div>`;
  }

  // ---------- explorer & chart builder (runs in the browser on the sample rows) ----------
  function colTypes(t) {
    return t.columns.map((c, i) => {
      let n = 0, num = 0;
      for (const r of t.rows) { const v = r[i]; if (v === null || v === "") continue; n++; if (typeof v === "number") num++; }
      return n > 0 && num / n > 0.9 ? "num" : "cat";
    });
  }
  function builderHTML(id) {
    return `<div class="toolbar" data-builder="${id}">
      <label class="field">Chart<select data-k="type"><option>Bar</option><option>Line</option><option>Scatter</option><option>Box</option><option>Histogram</option><option>Pie</option></select></label>
      <label class="field">X axis<select data-k="x"></select></label>
      <label class="field">Y axis<select data-k="y"></select></label>
      <label class="field">Colour by<select data-k="color"></select></label>
      <label class="field">Aggregate<select data-k="agg"><option>mean</option><option>sum</option><option>median</option><option>count</option><option>min</option><option>max</option></select></label>
    </div><div class="fig" id="${id}-plot" style="height:460px"></div>
    <p class="insight" id="${id}-note"></p>`;
  }
  function setupBuilder(id, t, defaults) {
    const box = $(`[data-builder="${id}"]`); if (!box || !t) return;
    const types = colTypes(t);
    const cats = t.columns.filter((c, i) => types[i] === "cat" && new Set(t.rows.map(r => r[i])).size <= 30);
    const nums = t.columns.filter((c, i) => types[i] === "num");
    const sel = k => $(`[data-k="${k}"]`, box);
    sel("x").innerHTML = t.columns.map(c => `<option>${esc(c)}</option>`).join("");
    sel("y").innerHTML = `<option value="">(count of rows)</option>` + nums.map(c => `<option>${esc(c)}</option>`).join("");
    sel("color").innerHTML = `<option value="">(none)</option>` + cats.map(c => `<option>${esc(c)}</option>`).join("");
    const pick = (k, opts) => { for (const o of opts) if ([...sel(k).options].some(x => x.value === o)) { sel(k).value = o; return; } };
    const xs = (defaults.x || []).concat(cats.length ? [cats[0]] : []), ys = (defaults.y || []).concat(nums.length ? [nums[0]] : []);
    pick("x", xs); pick("y", ys); pick("color", defaults.color); if (defaults.type) sel("type").value = defaults.type;
    const draw = () => drawBuilder(id, t, types, { type: sel("type").value, x: sel("x").value, y: sel("y").value, color: sel("color").value, agg: sel("agg").value });
    box.addEventListener("change", draw);
    draw();
  }
  function agg(vals, how) {
    const v = vals.filter(x => typeof x === "number" && isFinite(x));
    if (how === "count") return vals.length;
    if (!v.length) return null;
    if (how === "sum") return v.reduce((a, b) => a + b, 0);
    if (how === "mean") return v.reduce((a, b) => a + b, 0) / v.length;
    if (how === "min") return Math.min(...v);
    if (how === "max") return Math.max(...v);
    const s = v.slice().sort((a, b) => a - b), m = s.length >> 1;
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }
  const COLORS = ["#1f4e79", "#e07b39", "#2e8b57", "#c0392b", "#7d5ba6", "#c9a227", "#17a2b8", "#8c564b"];
  function drawBuilder(id, t, types, o) {
    const ci = c => t.columns.indexOf(c);
    const xi = ci(o.x), yi = o.y ? ci(o.y) : -1, gi = o.color ? ci(o.color) : -1;
    const groups = new Map();
    for (const r of t.rows) { const g = gi >= 0 ? String(r[gi]) : "all"; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(r); }
    const traces = [];
    let k = 0;
    const xNum = types[xi] === "num";
    const how = yi < 0 ? "count" : o.agg;
    for (const [g, rows] of groups) {
      const color = COLORS[k++ % COLORS.length], name = gi >= 0 ? g : (o.y || "rows");
      if (o.type === "Scatter") traces.push({ type: "scattergl", mode: "markers", name, x: rows.map(r => r[xi]), y: rows.map(r => yi >= 0 ? r[yi] : 1), marker: { color, size: 6, opacity: .6 } });
      else if (o.type === "Histogram") traces.push({ type: "histogram", name, x: rows.map(r => r[xi]), marker: { color }, opacity: .7 });
      else if (o.type === "Box") traces.push({ type: "box", name, x: rows.map(r => r[xi]), y: rows.map(r => yi >= 0 ? r[yi] : null), marker: { color } });
      else {
        const m = new Map();
        for (const r of rows) { const x = r[xi]; if (!m.has(x)) m.set(x, []); m.get(x).push(yi >= 0 ? r[yi] : 1); }
        let pts = [...m.entries()].map(([x, v]) => [x, agg(v, how)]);
        if (o.type === "Bar" && !xNum && gi < 0) pts.sort((a, b) => b[1] - a[1]);
        else pts.sort((a, b) => (a[0] > b[0] ? 1 : a[0] < b[0] ? -1 : 0));
        if (o.type === "Pie") { traces.push({ type: "pie", labels: pts.map(p => p[0]), values: pts.map(p => p[1]), hole: .45, marker: { colors: COLORS } }); break; }
        traces.push({ type: o.type === "Line" ? "scatter" : "bar", mode: "lines+markers", name, x: pts.map(p => p[0]), y: pts.map(p => p[1]), marker: { color }, line: { color } });
      }
    }
    const ylab = o.type === "Histogram" ? "count" : (yi < 0 ? "count of rows" : `${how}(${o.y})`);
    const layout = { template: TPL, title: { text: `${o.type}: ${ylab} by ${o.x}${o.color ? " · colour " + o.color : ""}`, x: .01 }, barmode: o.type === "Histogram" ? "overlay" : "group",
      xaxis: { title: { text: o.x } }, yaxis: { title: { text: ylab } }, margin: { l: 60, r: 20, t: 60, b: 90 }, height: 460, autosize: true };
    Plotly.react(id + "-plot", traces, layout, { responsive: true, displaylogo: false });
    const n = $(`#${id}-note`); if (n) n.textContent = `Built in your browser from ${t.rows.length.toLocaleString()} rows${t.total_rows > t.rows.length ? ` (random sample of ${t.total_rows.toLocaleString()})` : ""}.`;
  }

  let exp = { q: "", page: 0 };
  function pageExplorer(d) {
    const t = d.sample;
    return `<div class="page-head"><div class="eyebrow">Data Explorer</div><h1>${esc(d.file)}</h1>
      <p class="lead">${d.rows.toLocaleString()} rows · ${d.cols} columns${t.total_rows > t.rows.length ? ` — showing a random sample of ${t.rows.length.toLocaleString()} rows` : ""}.</p></div>
      <div class="card wide"><h3>Chart builder</h3><p class="insight">Pick any columns — the chart is drawn live in your browser.</p>${builderHTML("bx")}</div>
      <div class="section-title">Rows</div>
      <div class="card wide"><div class="toolbar"><label class="field">Search<span class="input-icon">${icon("search")}<input id="expSearch" placeholder="Type to filter rows…" value="${esc(exp.q)}"></span></label></div>
      <div id="expTable"></div></div>`;
  }
  function drawExplorerTable(t) {
    const q = exp.q.toLowerCase();
    const rows = q ? t.rows.filter(r => r.some(v => v !== null && String(v).toLowerCase().includes(q))) : t.rows;
    const per = 25, pages = Math.max(1, Math.ceil(rows.length / per));
    exp.page = Math.min(exp.page, pages - 1);
    const slice = { columns: t.columns, rows: rows.slice(exp.page * per, exp.page * per + per), total_rows: 0 };
    $("#expTable").innerHTML = tableHTML(slice) + `<div class="pager">${rows.length.toLocaleString()} matching rows · page ${exp.page + 1} / ${pages}
      <button class="btn ghost" data-pg="-1">${icon("chevron-left")}Prev</button><button class="btn ghost" data-pg="1">Next${icon("chevron-right")}</button>
      <button class="btn ghost" data-dl="1">${icon("download")}CSV</button></div>`;
    $$("[data-pg]").forEach(b => b.onclick = () => { exp.page = Math.max(0, Math.min(pages - 1, exp.page + +b.dataset.pg)); drawExplorerTable(t); });
    $("[data-dl]").onclick = () => downloadCSV({ columns: t.columns, rows }, (ds().file || "data").replace(/\.csv$/i, "") + "_filtered");
  }

  function pageHow(d) {
    const fns = Object.keys(S.code).sort();
    return `<div class="page-head"><div class="eyebrow">Behind the website</div><h1>How it works</h1>
      <p class="lead">Every chart, table and number on this site was produced by Python from the CSV files in the <code>data</code> folder. The website only displays the results.</p></div>
      <ol class="steps">
        <li><b>Put your CSV files in</b> <code>data/</code>. Any CSV works; files with the milk-collection columns get the full analysis.</li>
        <li><b>(Optional) regenerate &amp; clean:</b> <code>python generate_data.py</code> then <code>python clean_data.py</code></li>
        <li><b>Run the analysis:</b> <code>python build_website.py</code> runs <code>analysis.py</code> on every CSV and writes <code>website/site_data.js</code></li>
        <li><b>Open</b> <code>website/index.html</code> in Chrome / Edge / Firefox — no internet or server needed.</li>
      </ol>
      <div class="section-title">Last build (terminal output)</div>
      <pre class="console"><span class="prompt">$ </span><span class="call">python build_website.py</span>\n${esc(S.build_log.join("\n").replace(/\u2714/g, "OK"))}</pre>
      <div class="section-title">Python code browser</div>
      <div class="card wide"><div class="toolbar"><label class="field">Function<select id="codeSel">${fns.map(f => `<option>${esc(f)}</option>`).join("")}</select></label></div>
      <pre class="console code" id="codeBox"></pre></div>`;
  }

  // ---------- top bar, entry animation, number count-up ----------
  function pageLabel() {
    const p = pagesFor(ds()).find(x => x.id === state.page);
    return p ? p.label : "";
  }
  function renderTopbar() {
    const d = ds(), bar = $("#topbar");
    if (!bar || !d) return;
    bar.innerHTML = `<span><b>${(d.rows || 0).toLocaleString("en-US")}</b> rows</span><span class="dot"></span>
      <span>${esc(d.file)}</span><span class="dot"></span><span data-tip="When build_website.py last ran">Built ${esc(S.built)}</span>`;
  }
  function countUp(el) {
    const txt = el.dataset.final, m = txt.match(/^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$/);
    if (!m || REDUCED) return;
    const target = parseFloat(m[2].replace(/,/g, "")), dec = (m[2].split(".")[1] || "").length, grp = m[2].includes(",");
    const t0 = performance.now(), dur = 700;
    const step = now => {
      const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 3), v = target * e;
      el.textContent = m[1] + (grp ? v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : v.toFixed(dec)) + m[3];
      if (k < 1) requestAnimationFrame(step); else el.textContent = txt;
    };
    requestAnimationFrame(step);
  }
  function animateIn(root) {
    root.classList.remove("enter"); void root.offsetWidth; root.classList.add("enter");
    $$(".card, .kpi, .tm, .objectives li, .findings-list li, .rail-block, .steps li", root).forEach((el, i) => el.style.setProperty("--i", Math.min(i, 12)));
    $$(".kpi .v[data-final]", root).forEach(countUp);
  }

  // ---------- main render ----------
  function render() {
    purge();
    renderSidebar();
    const d = ds(), p = state.page, main = $("#main");
    let html = "";
    if (p === "home") html = pageHome(d);
    else if (/^m\d$/.test(p)) html = pageMember(d, p);
    else if (p === "eda") html = pageEDA(d);
    else if (p === "explorer") html = pageExplorer(d);
    else html = pageHow(d);
    document.body.dataset.section = /^m\d$/.test(p) ? p : "base";
    main.innerHTML = html;
    window.scrollTo(0, 0);
    renderTopbar();
    animateIn(main);
    mountFigs();
    if (p === "explorer") {
      setupBuilder("bx", d.sample, d.kind === "milk" ? { x: ["Village"], y: ["Quantity_L"], color: ["Shift"], type: "Bar" } : { x: [d.sample.columns[0]], y: [], color: [] });
      drawExplorerTable(d.sample);
      $("#expSearch").addEventListener("input", e => { exp.q = e.target.value; exp.page = 0; drawExplorerTable(d.sample); });
    }
    if (p === "m4") setupBuilder("b4", d.sample, { x: ["Season_Type", "Village"], y: ["Rate_per_L"], color: ["Milk_Type"], type: "Bar" });
    if (p === "how") { const s = $("#codeSel"), b = $("#codeBox"); const sh = () => b.innerHTML = highlight(S.code[s.value]); s.onchange = sh; sh(); }
    location.hash = p;
  }

  // ---------- CSV upload (parsed in the browser) ----------
  function parseCSV(text) {
    const rows = []; let row = [], f = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += c; }
      else if (c === '"') q = true;
      else if (c === ",") { row.push(f); f = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(f); rows.push(row); row = []; f = ""; }
      else f += c;
    }
    if (f !== "" || row.length) { row.push(f); rows.push(row); }
    return rows.filter(r => r.length > 1 || r[0] !== "");
  }
  $("#fileInput").addEventListener("change", e => {
    const file = e.target.files[0]; if (!file) return;
    const rd = new FileReader();
    rd.onload = () => {
      const all = parseCSV(String(rd.result));
      const cols = all[0] || [], body = all.slice(1);
      const cap = 50000, rows = body.slice(0, cap).map(r => cols.map((_, i) => { const v = r[i]; if (v === undefined || v === "") return null; const n = Number(v); return v.trim() !== "" && isFinite(n) ? n : v; }));
      state.uploaded = { kind: "upload", file: file.name, rows: body.length, cols: cols.length, columns: cols, sample: { columns: cols, rows, total_rows: body.length } };
      state.ds = "__upload"; state.page = "explorer"; exp = { q: "", page: 0 };
      render();
    };
    rd.readAsText(file);
    e.target.value = "";
  });

  // ---------- events ----------
  $("#dsSelect").addEventListener("change", e => { state.ds = e.target.value; exp = { q: "", page: 0 }; render(); });
  $("#viewSeg").addEventListener("click", e => { const b = e.target.closest("[data-view]"); if (b && b.dataset.view !== state.view) { state.view = b.dataset.view; render(); } });
  $("#nav").addEventListener("click", e => { const b = e.target.closest("[data-page]"); if (b) { state.page = b.dataset.page; render(); } });
  $("#main").addEventListener("click", e => {
    const go = e.target.closest("[data-go]"); if (go) { state.page = go.dataset.go; render(); return; }
    onCardClick(e);
  });
  $("#main").addEventListener("input", e => {
    const n = e.target.closest("[data-member]"); if (!n) return;
    names[+n.dataset.member] = n.textContent.trim() || S.team[+n.dataset.member].name;
    store.set("milk_team_names", names);
    renderSidebar();
  });
  window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (h && h !== state.page && pagesFor(ds()).some(p => p.id === h)) { state.page = h; render(); } });

  $$("[data-icon]").forEach(el => { el.innerHTML = icon(el.dataset.icon); });
  const h = location.hash.slice(1);
  if (h) state.page = h;
  render();
})();
