/* Music step: one horizontal timeline, one chart = one track. */
(function () {
  "use strict";

  const H = { ruler: 22, wave: 50, spec: 34, ref: 20, head: 24, lane: 20, add: 18, sum: 24 };
  const PIN = H.ruler + H.wave + H.spec + H.ref * 3;
  const COLORS = {
    piano: "#d4a24a", drums: "#d06a3a", vocals: "#c45c6a", bass: "#4a9ec4",
    synth: "#8a7a4a", guitar: "#8aaa5a", strings: "#7a9e6a", fx: "#6a7a8a",
    chops: "#b07050", other: "#cfc6b4",
  };
  const PRESETS = {
    drums: { name: "Drums", tag: "drums", lanes: ["kick", "snare", "hat", "tom", "cymbal"], stem: "drums" },
    chops: { name: "Vocal chops", tag: "chops", lanes: ["chop", "untranscribed"], stem: "vocals" },
    piano: { name: "Piano", tag: "piano", lanes: ["low", "mid", "high", "air"], stem: "piano" },
    blank: { name: "Chart", tag: "other", lanes: ["lane1", "lane2", "lane3", "lane4"], stem: "" },
  };

  const ui = {
    charts: [],
    active: "",
    lane: 0,
    mode: "compose",
    record: null,
    quantize: 1,
    offset: 0,
    countIn: false,
    drag: null,
    rows: [],
    migrated: false,
  };

  function ed() {
    return window.__editor;
  }
  function $(id) {
    return document.getElementById(id);
  }
  function state() {
    return ed().state;
  }
  function ops() {
    const s = state();
    s.edits.chart_ops = s.edits.chart_ops || [];
    return s.edits.chart_ops;
  }
  function clone(x) {
    return JSON.parse(JSON.stringify(x));
  }
  function activeChart() {
    return ui.charts.find((c) => c.id === ui.active) || ui.charts[0] || null;
  }
  function chartById(id) {
    return ui.charts.find((c) => c.id === id) || null;
  }
  function laneTags(chart) {
    return window.EditorCharts.laneTags(chart);
  }
  function tagColor(chart) {
    const tag = (chart && (chart.tag || (chart.tags && chart.tags[0]))) || "other";
    return COLORS[tag] || COLORS.other;
  }

  function persistUi() {
    const s = state();
    s.edits.record = { offset_ms: ui.offset, count_in: ui.countIn, quantize: ui.quantize };
  }

  function restoreUi() {
    const rec = (state().edits && state().edits.record) || {};
    ui.offset = Number(rec.offset_ms || 0);
    ui.countIn = !!rec.count_in;
    ui.quantize = rec.quantize == null ? 1 : Number(rec.quantize);
  }

  function baseCharts() {
    const s = state();
    if (s.chartsBase) return clone(s.chartsBase).map(window.EditorCharts.normalizeChart);
    if (s.route === "manual") return [];
    return window.EditorCharts.chartsFromEvents((s.amap && s.amap.events) || []);
  }

  function refresh() {
    if (!window.__editor || !state()) return;
    const s = state();
    if (!s.amap && s.route !== "manual") {
      ui.charts = [];
      renderSide();
      draw();
      return;
    }
    restoreUi();
    let charts = baseCharts();
    if (!ui.migrated) {
      const eventOps = (s.edits.ops || []).filter((op) => {
        const kind = op.kind || op.target || "event";
        return kind === "event" || kind === "";
      });
      if (eventOps.length) charts = window.EditorCharts.migrateEventOps(charts, eventOps);
      ui.migrated = true;
      s.migratedEventOps = true;
    }
    ui.charts = window.EditorCharts.applyOps(charts, s.edits.chart_ops || []);
    if (ui.active && !ui.charts.some((c) => c.id === ui.active)) ui.active = ui.charts[0] ? ui.charts[0].id : "";
    if (!ui.active && ui.charts[0]) ui.active = ui.charts[0].id;
    s.charts = ui.charts;
    if (s.view) s.view.events = window.EditorCharts.chartsToEvents(ui.charts);
    renderSide();
    draw();
    if (ed().renderInspector) ed().renderInspector();
    if (ed().refreshCount) ed().refreshCount();
  }

  function pushOp(op) {
    const s = state();
    s.undo.push(clone(s.edits));
    if (s.undo.length > 80) s.undo.shift();
    s.redo = [];
    ops().push(op);
    s.dirty = true;
    if ($("dirty")) $("dirty").textContent = "Unsaved edits";
  }

  function renderSide() {
    const box = $("track-side");
    if (!box) return;
    const s = state();
    const scroll = box.scrollTop;
    box.innerHTML = "";
    const pin = document.createElement("div");
    pin.innerHTML =
      '<div class="hrow">Ruler · bars</div>' +
      '<div class="hrow wh">Waveform</div>' +
      '<div class="hrow sh">Spectrum</div>' +
      '<div class="ref"><span class="chip" style="background:var(--sect)"></span>Sections <span style="margin-left:auto">' +
      (s.route === "manual" ? "manual" : "auto") +
      "</span></div>" +
      '<div class="ref"><span class="chip" style="background:var(--lyr)"></span>Lyrics <span style="margin-left:auto">TTML</span></div>' +
      '<div class="ref"><span class="chip" style="background:#8a8070"></span>Bookmarks · ' +
      ((s.edits.bookmarks || []).length) +
      "</div>";
    box.appendChild(pin);
    ui.charts.forEach((chart) => {
      const grp = document.createElement("div");
      grp.className = "grp";
      grp.dataset.chart = chart.id;
      const gh = document.createElement("div");
      gh.className = "gh" + (chart.id === ui.active ? " act" : "");
      gh.draggable = true;
      const tags = laneTags(chart);
      gh.innerHTML =
        "<span>" + (chart.collapsed ? "▸" : "▾") + "</span>" +
        '<span class="chip" style="background:' + tagColor(chart) + '"></span>' +
        '<span class="nm"></span>' +
        '<span class="tag"></span>' +
        '<span style="flex:1"></span>';
      gh.querySelector(".nm").textContent = chart.name || "Chart";
      gh.querySelector(".tag").textContent = chart.tag || (chart.tags && chart.tags[0]) || "other";
      const vis = mini(chart.hidden ? "◌" : "◉", chart.hidden ? "Show chart" : "Hide chart", () => toggleHidden(chart.id));
      const mute = mini(chart.muted ? "U" : "M", chart.muted ? "Unmute hits" : "Mute hits", () => toggleMute(chart.id));
      const solo = mini("S", "Solo this chart", () => soloChart(chart.id));
      const del = mini("✕", "Delete chart", () => deleteChart(chart.id));
      del.classList.add("x");
      del.dataset.testid = "delete-chart";
      gh.appendChild(vis);
      gh.appendChild(mute);
      gh.appendChild(solo);
      gh.appendChild(del);
      gh.addEventListener("click", (ev) => {
        if (ev.target.closest(".mini")) return;
        if (ev.target.tagName === "SPAN" && ev.target.textContent.match(/[▸▾]/)) {
          toggleCollapsed(chart.id);
          return;
        }
        ui.active = chart.id;
        s.selection = [{ kind: "chart", id: chart.id, item: chart }];
        s.selected = s.selection[0];
        renderSide();
        draw();
        if (ed().renderInspector) ed().renderInspector();
      });
      gh.addEventListener("dragstart", (ev) => {
        ev.dataTransfer.setData("text/chart-id", chart.id);
      });
      gh.addEventListener("dragover", (ev) => ev.preventDefault());
      gh.addEventListener("drop", (ev) => {
        ev.preventDefault();
        const from = ev.dataTransfer.getData("text/chart-id");
        reorderChart(from, chart.id);
      });
      grp.appendChild(gh);
      if (chart.collapsed) {
        const sum = document.createElement("div");
        sum.className = "sumrow";
        sum.textContent = (chart.notes || []).length + " notes";
        grp.appendChild(sum);
      } else {
        tags.forEach((tag, i) => {
          const lane = document.createElement("div");
          lane.className = "lane" + (chart.id === ui.active && ui.lane === i ? " arm" : "");
          lane.innerHTML = "<span></span><span class=\"k\"></span>";
          lane.firstChild.textContent = tag;
          lane.querySelector(".k").textContent = window.EditorCharts.laneKeyLabel(tags.length, i);
          lane.addEventListener("click", () => {
            ui.active = chart.id;
            ui.lane = i;
            renderSide();
            draw();
          });
          grp.appendChild(lane);
        });
        const add = document.createElement("div");
        add.className = "addlane";
        add.textContent = "+ lane";
        add.addEventListener("click", () => addLane(chart.id));
        grp.appendChild(add);
      }
      box.appendChild(grp);
    });
    box.scrollTop = scroll;
    const empty = $("music-empty");
    if (empty) empty.hidden = ui.charts.length > 0 || !s.amap;
    const foot = $("chart-foot");
    if (foot) foot.hidden = s.tab !== "music";
  }

  function mini(text, title, fn) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "mini";
    btn.textContent = text;
    btn.title = title;
    btn.setAttribute("aria-label", title);
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      fn();
    });
    return btn;
  }

  function xOf(t) {
    const s = state();
    return (t - s.scrollSec) * s.pxPerSec;
  }
  function tOf(x) {
    const s = state();
    return s.scrollSec + x / s.pxPerSec;
  }

  function layoutRows() {
    const rows = [];
    let y = PIN;
    ui.charts.forEach((chart) => {
      rows.push({ kind: "head", chart: chart, y: y, h: H.head });
      y += H.head;
      if (chart.collapsed) {
        rows.push({ kind: "sum", chart: chart, y: y, h: H.sum });
        y += H.sum;
      } else {
        laneTags(chart).forEach((tag, i) => {
          rows.push({ kind: "lane", chart: chart, lane: i, tag: tag, y: y, h: H.lane });
          y += H.lane;
        });
        rows.push({ kind: "add", chart: chart, y: y, h: H.add });
        y += H.add;
      }
    });
    ui.rows = rows;
    ui.contentH = y;
    return rows;
  }

  function draw() {
    const canvas = $("music");
    if (!canvas || !window.__editor || state().tab !== "music") return;
    const wrap = canvas.parentElement;
    const width = Math.max(120, wrap.clientWidth);
    const height = Math.max(80, wrap.clientHeight);
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#141210";
    ctx.fillRect(0, 0, width, height);
    const s = state();
    if (!s.view) return;
    const side = $("track-side");
    const scrollY = side ? side.scrollTop : 0;
    drawRuler(ctx, width);
    drawWave(ctx,  H.ruler, H.wave);
    drawSpectrum(ctx, H.ruler + H.wave, H.spec);
    drawSections(ctx, H.ruler + H.wave + H.spec, H.ref);
    drawLyrics(ctx, H.ruler + H.wave + H.spec + H.ref, H.ref);
    drawBookmarks(ctx, H.ruler + H.wave + H.spec + H.ref * 2, H.ref);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, PIN, width, height - PIN);
    ctx.clip();
    layoutRows();
    ui.rows.forEach((row) => {
      const y = row.y - scrollY;
      if (y + row.h < PIN || y > height) return;
      if (row.kind === "head") {
        band(ctx, width, y, row.h, row.chart.id === ui.active ? "#2a241d" : "#201d19");
      } else if (row.kind === "sum") {
        band(ctx, width, y, row.h, "#1b1916");
        (row.chart.notes || []).forEach((note) => {
          if (row.chart.hidden) return;
          ctx.fillStyle = tagColor(row.chart);
          ctx.fillRect(xOf(note.t), y + 7, Math.max(4, ((note.end || note.t) - note.t) * s.pxPerSec || 6), 10);
        });
      } else if (row.kind === "lane") {
        const armed = row.chart.id === ui.active && ui.lane === row.lane;
        band(ctx, width, y, row.h, armed ? "#2b2219" : row.lane % 2 ? "#161412" : "#141210");
        if (!row.chart.hidden) drawLaneNotes(ctx, row, y);
      } else {
        band(ctx, width, y, row.h, "#141210");
      }
    });
    ctx.restore();
    drawGrid(ctx, width, height);
    drawLoop(ctx, width, height);
    if (ui.marquee) {
      const m = ui.marquee;
      ctx.strokeStyle = "#7eb8a8";
      ctx.setLineDash([4, 3]);
      ctx.strokeRect(Math.min(m.x0, m.x1) + 0.5, Math.min(m.y0, m.y1) + 0.5, Math.abs(m.x1 - m.x0), Math.abs(m.y1 - m.y0));
      ctx.setLineDash([]);
    }
    const px = xOf(s.time);
    ctx.strokeStyle = "#ece6da";
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, height);
    ctx.stroke();
    canvas.dataset.ready = "1";
  }

  function band(ctx, w, y, h, color) {
    ctx.fillStyle = color;
    ctx.fillRect(0, y, w, h);
    ctx.strokeStyle = "#221f1b";
    ctx.beginPath();
    ctx.moveTo(0, y + h - 0.5);
    ctx.lineTo(w, y + h - 0.5);
    ctx.stroke();
  }

  function drawRuler(ctx, width) {
    const s = state();
    ctx.fillStyle = "#181613";
    ctx.fillRect(0, 0, width, H.ruler);
    const points = (s.edits && s.edits.timing_points) || [];
    const beats = (s.view && s.view.beats) || [];
    ctx.font = '11px "JetBrains Mono", monospace';
    beats.forEach((t, i) => {
      const x = xOf(t);
      if (x < -20 || x > width + 20) return;
      const meter = (points[0] && points[0].meter) || 4;
      if (i % meter === 0) {
        ctx.fillStyle = "#a39a8c";
        ctx.fillText(String(Math.floor(i / meter) + 1), x + 3, 14);
      } else {
        ctx.fillStyle = "#5a5146";
        ctx.fillRect(x, 16, 1, 6);
      }
    });
    points.forEach((point) => {
      const x = xOf(Number(point.offset) || 0);
      ctx.fillStyle = "#c45c4a";
      ctx.fillRect(x, 0, 2, H.ruler);
    });
    ((s.view && s.view.bookmarks) || []).forEach((bm) => {
      const x = xOf(bm.t);
      ctx.fillStyle = "#cfc6b4";
      ctx.beginPath();
      ctx.moveTo(x - 4, 0);
      ctx.lineTo(x + 4, 0);
      ctx.lineTo(x, 6);
      ctx.fill();
    });
  }

  function drawWave(ctx, y, h) {
    const s = state();
    ctx.fillStyle = "#151311";
    ctx.fillRect(0, y, ctx.canvas.width, h);
    const samples = s.samples;
    if (!samples || !samples.length) return;
    const mid = y + h / 2;
    const amp = (h - 8) / 2;
    ctx.strokeStyle = "#b9c4a0";
    ctx.beginPath();
    for (let x = 0; x < ctx.canvas.width; x++) {
      const t0 = tOf(x);
      const t1 = tOf(x + 1);
      const i0 = Math.max(0, Math.floor(t0 * s.sampleRate));
      const i1 = Math.min(samples.length, Math.max(i0 + 1, Math.floor(t1 * s.sampleRate)));
      let mn = 1;
      let mx = -1;
      for (let i = i0; i < i1; i++) {
        const v = samples[i];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
      }
      if (mn > mx) continue;
      ctx.moveTo(x + 0.5, mid - mx * amp);
      ctx.lineTo(x + 0.5, mid - mn * amp);
    }
    ctx.stroke();
  }

  function drawSpectrum(ctx, y, h) {
    ctx.fillStyle = "#12100e";
    ctx.fillRect(0, y, ctx.canvas.width, h);
    const s = state();
    if (!s.spec) return;
    s.spec.draw(ctx, "master", y, h - 1, ctx.canvas.width, s.scrollSec, s.pxPerSec, {
      gain: s.specGain,
      contrast: s.specContrast,
      fMin: s.specFMin,
      fMax: s.specFMax,
    }, 0);
  }

  function drawSections(ctx, y, h) {
    const s = state();
    ctx.fillStyle = "#1a2e2a";
    ctx.fillRect(0, y, ctx.canvas.width, h);
    ((s.view && s.view.sections) || []).forEach((sec) => {
      const x = xOf(sec.start);
      const w = Math.max(2, (sec.end - sec.start) * s.pxPerSec);
      ctx.fillStyle = "#24443d";
      ctx.fillRect(x, y, w, h);
      ctx.fillStyle = "#cfe3dc";
      ctx.font = '12px "Source Sans 3", sans-serif';
      ctx.fillText(sec.label || "section", x + 4, y + 14);
    });
  }

  function drawLyrics(ctx, y, h) {
    const s = state();
    ctx.fillStyle = "#2a2312";
    ctx.fillRect(0, y, ctx.canvas.width, h);
    ((s.view && s.view.lyrics) || []).forEach((line) => {
      (line.words && line.words.length ? line.words : [line]).forEach((w) => {
        const start = w.start != null ? w.start : line.start;
        const end = w.end != null ? w.end : line.end || start + 0.2;
        const x = xOf(start);
        const ww = Math.max(8, (end - start) * s.pxPerSec);
        ctx.fillStyle = "#6b5318";
        ctx.fillRect(x, y + 2, ww - 2, h - 4);
        ctx.fillStyle = "#f1d98a";
        ctx.font = '12px "Source Sans 3", sans-serif';
        ctx.fillText(w.text || line.text || "", x + 3, y + 14);
      });
    });
  }

  function drawBookmarks(ctx, y, h) {
    ctx.fillStyle = "#161412";
    ctx.fillRect(0, y, ctx.canvas.width, h);
    ((state().view && state().view.bookmarks) || []).forEach((bm) => {
      ctx.fillStyle = "#cfc6b4";
      ctx.fillRect(xOf(bm.t), y + 3, 2, h - 6);
    });
  }

  function drawLaneNotes(ctx, row, y) {
    const s = state();
    (row.chart.notes || []).forEach((note) => {
      if (Number(note.lane) !== row.lane) return;
      const selected = (s.selection || []).some((item) => item.id === note.id);
      ctx.fillStyle = selected ? "#7eb8a8" : tagColor(row.chart);
      const x = xOf(note.t);
      if (note.end != null && note.end > note.t) {
        ctx.globalAlpha = 0.45;
        ctx.fillRect(x, y + 6, Math.max(4, (note.end - note.t) * s.pxPerSec), 8);
        ctx.globalAlpha = 1;
      }
      ctx.fillRect(x, y + 4, 8, 12);
    });
    if (ui.record && row.chart.id === ui.active) {
      (ui.record.notes || []).forEach((note) => {
        if (note.lane !== row.lane) return;
        ctx.fillStyle = "#ece6da";
        ctx.fillRect(xOf(note.t), y + 4, 8, 12);
      });
    }
  }

  function drawGrid(ctx, width, height) {
    const beats = (state().view && state().view.beats) || [];
    ctx.strokeStyle = "rgba(90,81,70,0.35)";
    beats.forEach((t) => {
      const x = xOf(t);
      if (x < 0 || x > width) return;
      ctx.beginPath();
      ctx.moveTo(x, PIN);
      ctx.lineTo(x, height);
      ctx.stroke();
    });
  }

  function drawLoop(ctx, width, height) {
    const s = state();
    if (!s.loop || !s.loopOn) return;
    ctx.fillStyle = "rgba(208,106,58,0.12)";
    ctx.fillRect(xOf(s.loop[0]), 0, (s.loop[1] - s.loop[0]) * s.pxPerSec, height);
  }

  function hitTest(x, y) {
    const side = $("track-side");
    const scrollY = side ? side.scrollTop : 0;
    const s = state();
    const t = tOf(x);
    if (y < H.ruler) return { kind: "ruler", t: t };
    if (y < H.ruler + H.wave) return { kind: "wave", t: t };
    if (y < H.ruler + H.wave + H.spec) return { kind: "spectrum", t: t };
    if (y < PIN) {
      const refY = y - (H.ruler + H.wave + H.spec);
      if (refY < H.ref) {
        const sec = ((s.view && s.view.sections) || []).find((item) => t >= item.start && t <= item.end);
        return sec ? { kind: "section", id: sec.id, item: sec } : { kind: "seek", t: t };
      }
      if (refY < H.ref * 2) {
        for (const line of (s.view && s.view.lyrics) || []) {
          const words = line.words && line.words.length ? line.words : [line];
          for (const w of words) {
            const start = w.start != null ? w.start : line.start;
            const end = w.end != null ? w.end : line.end || start;
            if (t >= start && t <= end) return { kind: w.id && w.id !== line.id ? "lyric_word" : "lyric_line", id: w.id || line.id, item: w.id ? w : line };
          }
        }
        return { kind: "seek", t: t };
      }
      const bm = ((s.view && s.view.bookmarks) || []).find((b) => Math.abs(b.t - t) < 6 / s.pxPerSec);
      return bm ? { kind: "bookmark", id: bm.id, item: bm } : { kind: "seek", t: t };
    }
    const worldY = y + scrollY;
    layoutRows();
    for (const row of ui.rows) {
      if (worldY >= row.y && worldY < row.y + row.h) {
        if (row.kind === "head") return { kind: "chart", id: row.chart.id, item: row.chart, chart: row.chart.id };
        if (row.kind === "lane") {
          const note = hitNote(row, t);
          if (note) return { kind: "chart_note", id: note.id, item: note, chart: row.chart.id, lane: row.lane };
          return { kind: "lane", chart: row.chart.id, lane: row.lane, t: t };
        }
        if (row.kind === "sum") return { kind: "chart", id: row.chart.id, item: row.chart, chart: row.chart.id };
        return { kind: "seek", t: t };
      }
    }
    return { kind: "seek", t: t };
  }

  function hitNote(row, t) {
    const tol = 8 / state().pxPerSec;
    let best = null;
    let bestD = tol;
    (row.chart.notes || []).forEach((note) => {
      if (Number(note.lane) !== row.lane) return;
      const d = Math.abs(note.t - t);
      if (d < bestD) {
        bestD = d;
        best = note;
      }
    });
    return best;
  }

  function placeNote(chartId, lane, t, end) {
    const chart = chartById(chartId);
    if (!chart) return;
    const snapped = ed().snapTime ? ed().snapTime(t) : t;
    const id = window.EditorCharts.uid("cn");
    pushOp({
      op: "add",
      chart: chart.id,
      id: id,
      data: {
        id: id,
        t: snapped,
        lane: lane,
        end: end || null,
        tier: 2,
        strength: 0.8,
        tag: laneTags(chart)[lane] || "",
        source: "human",
      },
    });
    refresh();
    const s = state();
    s.selection = [{ kind: "chart_note", id: id, chart: chart.id, item: (chartById(chart.id).notes || []).find((n) => n.id === id) }];
    s.selected = s.selection[0];
    if (ed().renderInspector) ed().renderInspector();
  }

  function bindCanvas() {
    const canvas = $("music");
    if (!canvas || canvas.dataset.bound) return;
    canvas.dataset.bound = "1";
    canvas.addEventListener("mousedown", (ev) => {
      if (ui.mode === "record") return;
      const rect = canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;
      const hit = hitTest(x, y);
      const s = state();
      if (hit.kind === "chart_note") {
        if (ev.ctrlKey || ev.metaKey) {
          const cur = (s.selection || []).slice();
          const idx = cur.findIndex((item) => item.id === hit.id);
          if (idx >= 0) cur.splice(idx, 1);
          else cur.push(hit);
          s.selection = cur;
        } else if (ev.shiftKey) {
          const cur = (s.selection || []).slice();
          if (!cur.some((item) => item.id === hit.id)) cur.push(hit);
          s.selection = cur;
        } else if (!(s.selection || []).some((item) => item.id === hit.id)) {
          s.selection = [hit];
        }
        s.selected = hit;
        ui.active = hit.chart;
        ui.lane = hit.lane;
        const edge = hit.item.end != null && Math.abs(tOf(x) - hit.item.end) < 8 / s.pxPerSec;
        ui.drag = {
          kind: edge || ev.shiftKey ? "hold" : "move",
          id: hit.id,
          chart: hit.chart,
          x: x,
          t: hit.item.t,
          lane: hit.item.lane,
          end: hit.item.end,
          alt: ev.altKey,
        };
        draw();
        if (ed().renderInspector) ed().renderInspector();
        return;
      }
      if (hit.kind === "lane") {
        ui.active = hit.chart;
        ui.lane = hit.lane;
        ui.marquee = { x0: x, y0: y, x1: x, y1: y, moved: false, shift: ev.shiftKey, toggle: ev.ctrlKey || ev.metaKey, place: hit };
        return;
      }
      if (hit.kind === "section" || hit.kind === "lyric_line" || hit.kind === "lyric_word" || hit.kind === "bookmark" || hit.kind === "chart") {
        s.selection = [hit];
        s.selected = hit;
        if (hit.chart) ui.active = hit.chart;
        if (ed().seek) ed().seek(hit.item.t != null ? hit.item.t : hit.item.start || s.time);
        draw();
        if (ed().renderInspector) ed().renderInspector();
        return;
      }
      if (ed().seek) ed().seek(hit.t);
    });
    window.addEventListener("mousemove", (ev) => {
      const canvasEl = $("music");
      if (!canvasEl) return;
      const rect = canvasEl.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;
      const s = state();
      if (ui.marquee) {
        ui.marquee.x1 = x;
        ui.marquee.y1 = y;
        if (Math.abs(x - ui.marquee.x0) > 3 || Math.abs(y - ui.marquee.y0) > 3) ui.marquee.moved = true;
        draw();
        return;
      }
      if (!ui.drag) return;
      ui.drag.xNow = x;
      ui.drag.yNow = y;
      draw();
    });
    window.addEventListener("mouseup", (ev) => {
      const s = state();
      if (ui.marquee) {
        const box = ui.marquee;
        ui.marquee = null;
        if (!box.moved) {
          if (box.place) placeNote(box.place.chart, box.place.lane, box.place.t);
          else {
            s.selection = [];
            s.selected = null;
          }
          draw();
          if (ed().renderInspector) ed().renderInspector();
          return;
        }
        const found = notesInMarquee(box);
        if (box.toggle) {
          const cur = (s.selection || []).slice();
          found.forEach((m) => {
            const idx = cur.findIndex((item) => item.id === m.id);
            if (idx >= 0) cur.splice(idx, 1);
            else cur.push(m);
          });
          s.selection = cur;
        } else if (box.shift) {
          const cur = (s.selection || []).slice();
          found.forEach((m) => {
            if (!cur.some((item) => item.id === m.id)) cur.push(m);
          });
          s.selection = cur;
        } else s.selection = found;
        s.selected = s.selection[s.selection.length - 1] || null;
        draw();
        if (ed().renderInspector) ed().renderInspector();
        if (ed().refreshCount) ed().refreshCount(s.selection.length + " selected");
        return;
      }
      if (!ui.drag) return;
      const drag = ui.drag;
      ui.drag = null;
      const canvasEl = $("music");
      const rect = canvasEl.getBoundingClientRect();
      const x = (drag.xNow != null ? drag.xNow : ev.clientX - rect.left);
      let t = tOf(x);
      if (!ev.altKey && ed().snapTime) t = ed().snapTime(t);
      const chart = chartById(drag.chart);
      const note = chart && (chart.notes || []).find((n) => n.id === drag.id);
      if (!note) return;
      if (drag.kind === "hold") {
        pushOp({ op: "modify", chart: chart.id, id: note.id, fields: { end: Math.max(note.t + 0.05, t) } });
      } else {
        const dt = t - (ev.altKey ? tOf(drag.x) : (ed().snapTime ? ed().snapTime(tOf(drag.x)) : tOf(drag.x)));
        const nextT = Math.max(0, drag.t + dt);
        let nextLane = drag.lane;
        if (drag.yNow != null) {
          const hit = hitTest(x, drag.yNow);
          if (hit.kind === "lane" && hit.chart === chart.id) nextLane = hit.lane;
          if (hit.kind === "chart_note" && hit.chart === chart.id) nextLane = hit.lane;
        }
        if (Math.abs(nextT - drag.t) > 0.0005 || nextLane !== drag.lane) {
          const fields = { t: nextT, lane: nextLane };
          if (drag.end != null) fields.end = drag.end + (nextT - drag.t);
          const selected = (s.selection || []).filter((item) => item.kind === "chart_note");
          if (selected.length > 1) {
            s.undo.push(clone(s.edits));
            selected.forEach((item) => {
              const n = item.item;
              const f = { t: Math.max(0, n.t + (nextT - drag.t)), lane: n.lane };
              if (n.end != null) f.end = n.end + (nextT - drag.t);
              ops().push({ op: "modify", chart: item.chart, id: item.id, fields: f });
            });
            s.dirty = true;
          } else {
            pushOp({ op: "modify", chart: chart.id, id: note.id, fields: fields });
          }
        }
      }
      refresh();
    });
    canvas.addEventListener("wheel", onWheel, { passive: false });
    canvas.addEventListener("contextmenu", (ev) => {
      ev.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const hit = hitTest(ev.clientX - rect.left, ev.clientY - rect.top);
      const s = state();
      if (hit.kind === "chart_note" && !(s.selection || []).some((item) => item.id === hit.id)) {
        s.selection = [hit];
        s.selected = hit;
      }
      if (ed().showContextMenu) ed().showContextMenu(ev.clientX, ev.clientY);
    });
    const side = $("track-side");
    if (side) {
      side.addEventListener("scroll", () => draw());
      side.addEventListener("wheel", onWheel, { passive: false });
    }
  }

  function notesInMarquee(box) {
    const left = Math.min(box.x0, box.x1);
    const right = Math.max(box.x0, box.x1);
    const top = Math.min(box.y0, box.y1);
    const bot = Math.max(box.y0, box.y1);
    const t0 = tOf(left);
    const t1 = tOf(right);
    const side = $("track-side");
    const scrollY = side ? side.scrollTop : 0;
    const out = [];
    layoutRows();
    ui.rows.forEach((row) => {
      if (row.kind !== "lane") return;
      const y = row.y - scrollY;
      if (y + row.h < top || y > bot) return;
      (row.chart.notes || []).forEach((note) => {
        if (Number(note.lane) !== row.lane) return;
        const end = note.end != null ? note.end : note.t;
        if (end < t0 || note.t > t1) return;
        out.push({ kind: "chart_note", id: note.id, item: note, chart: row.chart.id, lane: row.lane });
      });
    });
    return out;
  }

  function onWheel(e) {
    const s = state();
    const pinch = e.ctrlKey || e.metaKey;
    const touchpad = Math.abs(e.deltaX) > 0.5 || (e.deltaMode === 0 && Math.abs(e.deltaY) < 40 && Math.abs(e.deltaY) % 1 !== 0);
    if (pinch) {
      e.preventDefault();
      const dir = e.deltaY < 0 ? 1 : -1;
      s.pxPerSec = Math.max(20, Math.min(400, s.pxPerSec + dir * 10));
      if ($("zoom")) $("zoom").value = String(s.pxPerSec);
      draw();
      return;
    }
    if (e.altKey || (touchpad && Math.abs(e.deltaX) > Math.abs(e.deltaY))) {
      e.preventDefault();
      const dx = e.altKey ? e.deltaY : e.deltaX;
      s.scrollSec = Math.max(0, s.scrollSec + (dx > 0 ? 0.35 : -0.35) * (Math.abs(dx) > 40 ? 2 : 1));
      draw();
      if (ed().draw) ed().draw();
      return;
    }
    if (e.currentTarget === $("music")) {
      const side = $("track-side");
      if (side) {
        side.scrollTop += e.deltaY;
        e.preventDefault();
        draw();
      }
    }
  }

  function startRecord() {
    ui.mode = "record";
    ui.record = { held: {}, notes: [] };
    $("mode-compose").classList.remove("is-on");
    $("mode-record").classList.add("is-on");
    const audio = $("audio");
    if (ui.countIn) {
      setTimeout(() => {
        if (audio && audio.paused) audio.play();
        state().playing = true;
      }, 1000);
    } else if (audio && audio.paused) {
      audio.play();
      state().playing = true;
    }
  }

  function stopRecord() {
    if (!ui.record) {
      ui.mode = "compose";
      return;
    }
    const chart = activeChart();
    const s = state();
    s.undo.push(clone(s.edits));
    (ui.record.notes || []).forEach((note) => {
      let t = note.t;
      if (ui.quantize > 0 && ed().snapTime) {
        const snapped = ed().snapTime(t);
        t = t + (snapped - t) * ui.quantize;
      }
      note.t = t;
      ops().push({ op: "add", chart: chart.id, id: note.id, data: note });
    });
    ui.record = null;
    ui.mode = "compose";
    $("mode-compose").classList.add("is-on");
    $("mode-record").classList.remove("is-on");
    s.dirty = true;
    refresh();
  }

  function onKey(ev, down) {
    if (ui.mode !== "record" || !ui.record) return false;
    if (ev.code === "Space") return false;
    const chart = activeChart();
    if (!chart) return false;
    const keys = laneTags(chart).length;
    const map = window.EditorCharts.LANE_KEYS[keys] || window.EditorCharts.LANE_KEYS[4];
    const lane = map.indexOf(ev.code);
    if (lane < 0) return false;
    ev.preventDefault();
    const t = Math.max(0, (state().time || 0) - Number(ui.offset || 0) / 1000);
    if (down) {
      if (ui.record.held[lane]) return true;
      const id = window.EditorCharts.uid("cn");
      const note = { id: id, t: t, lane: lane, end: null, tier: 2, strength: 0.8, source: "human", tag: laneTags(chart)[lane] || "" };
      ui.record.held[lane] = note;
      ui.record.notes.push(note);
    } else if (ui.record.held[lane]) {
      const note = ui.record.held[lane];
      if (t - note.t > 0.12) note.end = t;
      delete ui.record.held[lane];
    }
    draw();
    return true;
  }

  function quantizeTake() {
    const s = state();
    const selected = (s.selection || []).filter((item) => item.kind === "chart_note");
    const chart = activeChart();
    const notes = selected.length ? selected : ((chart && chart.notes) || []).map((n) => ({ kind: "chart_note", id: n.id, item: n, chart: chart.id }));
    if (!notes.length) return;
    s.undo.push(clone(s.edits));
    notes.forEach((item) => {
      const snapped = ed().snapTime ? ed().snapTime(item.item.t) : item.item.t;
      const t = item.item.t + (snapped - item.item.t) * ui.quantize;
      ops().push({ op: "modify", chart: item.chart, id: item.id, fields: { t: t } });
    });
    s.dirty = true;
    refresh();
  }

  function createManual(presetName) {
    const preset = PRESETS[presetName] || PRESETS.blank;
    const name = ($("new-chart-name") && $("new-chart-name").value) || preset.name;
    const tag = ($("new-chart-tag") && $("new-chart-tag").value) || preset.tag;
    const id = window.EditorCharts.uid("chart");
    const chart = window.EditorCharts.emptyChart(id, name, [tag], preset.lanes.length, preset.lanes.slice(), "manual", preset.stem);
    state().chartsBase = state().chartsBase || [];
    pushOp({ op: "add_chart", id: id, data: chart });
    ui.active = id;
    refresh();
  }

  function addAutoCharts() {
    const made = window.EditorCharts.chartsFromEvents((state().amap && state().amap.events) || []);
    const have = new Set(ui.charts.map((c) => c.id));
    state().undo.push(clone(state().edits));
    made.forEach((chart) => {
      if (!have.has(chart.id)) ops().push({ op: "add_chart", id: chart.id, data: chart });
    });
    state().dirty = true;
    refresh();
  }

  function regenerate() {
    const s = state();
    s.undo.push(clone(s.edits));
    const humanCharts = (s.charts || []).filter((c) => c.source === "manual" || c.route === "manual");
    s.chartsBase = window.EditorCharts.chartsFromEvents((s.amap && s.amap.events) || []);
    const keep = (s.edits.chart_ops || []).filter((op) => op.op !== "regen");
    humanCharts.forEach((chart) => {
      if (!keep.some((op) => op.op === "add_chart" && (op.id === chart.id || (op.data && op.data.id === chart.id)))) {
        keep.push({ op: "add_chart", id: chart.id, data: chart });
      }
    });
    s.edits.chart_ops = keep;
    s.dirty = true;
    ui.migrated = true;
    refresh();
  }

  function deleteChart(id) {
    pushOp({ op: "remove_chart", id: id, chart: id });
    if (ui.active === id) ui.active = "";
    const s = state();
    s.selection = [];
    s.selected = null;
    refresh();
  }

  function toggleCollapsed(id) {
    const chart = chartById(id);
    if (!chart) return;
    pushOp({ op: "modify_chart", chart: id, fields: { collapsed: !chart.collapsed } });
    refresh();
  }
  function toggleHidden(id) {
    const chart = chartById(id);
    if (!chart) return;
    pushOp({ op: "modify_chart", chart: id, fields: { hidden: !chart.hidden, visible: !!chart.hidden } });
    refresh();
  }
  function toggleMute(id) {
    const chart = chartById(id);
    if (!chart) return;
    pushOp({ op: "modify_chart", chart: id, fields: { muted: !chart.muted, mute: !chart.muted } });
    refresh();
  }
  function soloChart(id) {
    state().undo.push(clone(state().edits));
    ui.charts.forEach((chart) => {
      ops().push({ op: "modify_chart", chart: chart.id, fields: { muted: chart.id !== id, mute: chart.id !== id } });
    });
    state().dirty = true;
    refresh();
  }
  function addLane(id) {
    pushOp({ op: "add_lane", chart: id, tag: "lane" + (laneTags(chartById(id)).length + 1) });
    refresh();
  }
  function reorderChart(from, to) {
    if (!from || from === to) return;
    const ids = ui.charts.map((c) => c.id);
    const i = ids.indexOf(from);
    const j = ids.indexOf(to);
    if (i < 0 || j < 0) return;
    ids.splice(i, 1);
    ids.splice(j, 0, from);
    pushOp({ op: "reorder_charts", ids: ids });
    refresh();
  }

  function exportOsu() {
    const chart = activeChart();
    if (!chart) return;
    const text = window.EditorCharts.writeOsu(chart, (state().amap && state().amap.bpm) || 120, "master.wav", chart.name, state().edits.timing_points || []);
    const blob = new Blob([text], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (chart.name || "chart").replace(/\s+/g, "-") + ".osu";
    a.click();
  }

  function renderInspector(form, titleEl) {
    const s = state();
    const many = s.selection || [];
    if (many.length > 1 && many.every((item) => item.kind === "chart_note")) {
      titleEl.textContent = many.length + " notes selected";
      form.appendChild(field("Note tag", "", (value) => applyNoteTag(value)));
      const row = document.createElement("div");
      row.className = "stack";
      row.appendChild(btn("Quantize", quantizeTake));
      row.appendChild(btn("Delete", () => ed().deleteSelected && ed().deleteSelected()));
      form.appendChild(row);
      return true;
    }
    const sel = s.selected;
    if (sel && sel.kind === "chart_note") {
      const chart = chartById(sel.chart);
      titleEl.textContent = "Note · " + ((chart && chart.name) || "chart");
      const tags = chart ? laneTags(chart) : [];
      form.appendChild(selectField("Lane", String(sel.item.lane), tags.map((tag, i) => [String(i), tag]), (value) => modifyNote(sel, { lane: Number(value) })));
      form.appendChild(field("Note tag", sel.item.tag || "", (value) => modifyNote(sel, { tag: value })));
      form.appendChild(field("Start", sel.item.t, (value) => modifyNote(sel, { t: Number(value) })));
      form.appendChild(field("Hold end", sel.item.end == null ? "" : sel.item.end, (value) => modifyNote(sel, { end: value === "" ? null : Number(value) })));
      form.appendChild(selectField("Tier", String(sel.item.tier == null ? 2 : sel.item.tier), [["0", "0"], ["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"]], (value) => modifyNote(sel, { tier: Number(value) })));
      form.appendChild(btn("Quantize", quantizeTake));
      form.appendChild(btn("Delete", () => ed().deleteSelected && ed().deleteSelected()));
      return true;
    }
    if (sel && sel.kind === "chart") {
      const chart = chartById(sel.id) || sel.item;
      titleEl.textContent = "Chart · " + (chart.name || "");
      form.appendChild(field("Name", chart.name || "", (value) => modifyChart(chart.id, { name: value })));
      form.appendChild(field("Tag", chart.tag || (chart.tags && chart.tags[0]) || "other", (value) => modifyChart(chart.id, { tag: value, tags: [value] })));
      form.appendChild(field("Stem", chart.stem || "", (value) => modifyChart(chart.id, { stem: value })));
      const table = document.createElement("table");
      table.className = "lanetbl";
      laneTags(chart).forEach((tag, i) => {
        const tr = document.createElement("tr");
        const td = document.createElement("td");
        const input = document.createElement("input");
        input.value = tag;
        input.addEventListener("change", () => {
          const next = laneTags(chartById(chart.id));
          next[i] = input.value;
          modifyChart(chart.id, { lanes: next });
        });
        td.appendChild(input);
        const k = document.createElement("td");
        k.className = "k";
        k.textContent = window.EditorCharts.laneKeyLabel(laneTags(chart).length, i);
        const rm = document.createElement("td");
        const rmBtn = btn("✕", () => removeLane(chart.id, i));
        rm.appendChild(rmBtn);
        tr.appendChild(td);
        tr.appendChild(k);
        tr.appendChild(rm);
        table.appendChild(tr);
      });
      form.appendChild(table);
      form.appendChild(btn("+ lane", () => addLane(chart.id)));
      form.appendChild(btn("Delete chart", () => deleteChart(chart.id)));
      form.appendChild(btn("Regenerate auto", regenerate));
      form.appendChild(rangeField());
      return true;
    }
    if (!sel) {
      titleEl.textContent = "Project";
      const p = document.createElement("p");
      p.className = "muted";
      const bpm = ((s.edits.timing_points || [])[0] || {}).bpm || (s.amap && s.amap.bpm) || 120;
      const offset = ((s.edits.timing_points || [])[0] || {}).offset || 0;
      const notes = ui.charts.reduce((n, c) => n + (c.notes || []).length, 0);
      p.textContent = (s.route || "open") + " · " + bpm + " BPM · offset " + Number(offset).toFixed(3) + " · " + notes + " notes in " + ui.charts.length + " charts";
      form.appendChild(p);
      form.appendChild(rangeField());
      if (ui.charts.length) form.appendChild(btn("Regenerate auto", regenerate));
      return true;
    }
    return false;
  }

  function field(label, value, onChange) {
    const lab = document.createElement("label");
    lab.textContent = label;
    const input = document.createElement("input");
    input.value = value;
    input.addEventListener("change", () => onChange(input.value));
    lab.appendChild(input);
    return lab;
  }
  function selectField(label, value, options, onChange) {
    const lab = document.createElement("label");
    lab.textContent = label;
    const sel = document.createElement("select");
    options.forEach((pair) => {
      const o = document.createElement("option");
      o.value = pair[0];
      o.textContent = pair[1];
      if (String(pair[0]) === String(value)) o.selected = true;
      sel.appendChild(o);
    });
    sel.addEventListener("change", () => onChange(sel.value));
    lab.appendChild(sel);
    return lab;
  }
  function btn(text, fn) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    b.addEventListener("click", fn);
    return b;
  }
  function rangeField() {
    const wrap = document.createElement("div");
    const q = document.createElement("label");
    q.className = "stack-field";
    q.textContent = "Quantize";
    const qr = document.createElement("input");
    qr.type = "range";
    qr.min = "0";
    qr.max = "1";
    qr.step = "0.1";
    qr.value = String(ui.quantize);
    qr.addEventListener("change", () => {
      ui.quantize = Number(qr.value);
      persistUi();
    });
    q.appendChild(qr);
    const off = field("Offset ms", ui.offset, (value) => {
      ui.offset = Number(value || 0);
      persistUi();
      state().dirty = true;
    });
    const cin = document.createElement("label");
    cin.className = "check";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = ui.countIn;
    box.addEventListener("change", () => {
      ui.countIn = box.checked;
      persistUi();
      state().dirty = true;
    });
    cin.appendChild(box);
    cin.appendChild(document.createTextNode(" Count-in"));
    wrap.appendChild(q);
    wrap.appendChild(off);
    wrap.appendChild(cin);
    wrap.appendChild(btn("Apply quantize", quantizeTake));
    return wrap;
  }

  function modifyNote(sel, fields) {
    pushOp({ op: "modify", chart: sel.chart, id: sel.id, fields: fields });
    refresh();
  }
  function modifyChart(id, fields) {
    pushOp({ op: "modify_chart", chart: id, fields: fields });
    refresh();
  }
  function applyNoteTag(tag) {
    const s = state();
    s.undo.push(clone(s.edits));
    (s.selection || []).forEach((item) => {
      if (item.kind === "chart_note") ops().push({ op: "modify", chart: item.chart, id: item.id, fields: { tag: tag } });
    });
    s.dirty = true;
    refresh();
  }
  function removeLane(chartId, lane) {
    const chart = chartById(chartId);
    if (!chart) return;
    const notes = (chart.notes || []).filter((n) => Number(n.lane) === lane);
    if (!notes.length) {
      pushOp({ op: "remove_lane", chart: chartId, lane: lane, move_to: null });
      refresh();
      return;
    }
    const dlg = $("lane-dialog");
    $("lane-dialog-text").textContent = "This lane has " + notes.length + " notes.";
    const dest = $("lane-dialog-dest");
    dest.innerHTML = "";
    laneTags(chart).forEach((tag, i) => {
      if (i === lane) return;
      const o = document.createElement("option");
      o.value = String(i);
      o.textContent = tag;
      dest.appendChild(o);
    });
    dlg.showModal();
    $("lane-dialog-cancel").onclick = () => dlg.close();
    $("lane-dialog-delete").onclick = () => {
      dlg.close();
      pushOp({ op: "remove_lane", chart: chartId, lane: lane, move_to: null });
      refresh();
    };
    $("lane-dialog-move").onclick = () => {
      dlg.close();
      pushOp({ op: "remove_lane", chart: chartId, lane: lane, move_to: Number(dest.value) });
      refresh();
    };
  }

  function selectAll() {
    const s = state();
    const chart = activeChart();
    if (!chart) return;
    let notes = (chart.notes || []).map((n) => ({ kind: "chart_note", id: n.id, item: n, chart: chart.id, lane: n.lane }));
    if (s.loopOn && s.loop) notes = notes.filter((n) => n.item.t >= s.loop[0] && n.item.t <= s.loop[1]);
    s.selection = notes;
    s.selected = notes[notes.length - 1] || null;
    draw();
    if (ed().renderInspector) ed().renderInspector();
    if (ed().refreshCount) ed().refreshCount(notes.length + " selected");
  }

  function placeAtPlayhead() {
    const chart = activeChart();
    if (!chart) return;
    placeNote(chart.id, ui.lane || 0, state().time);
  }

  function mount() {
    if (!$("music")) return;
    $("chart-new").addEventListener("click", () => $("chart-dialog").showModal());
    $("empty-new-chart").addEventListener("click", () => $("chart-dialog").showModal());
    $("chart-dialog-cancel").addEventListener("click", () => $("chart-dialog").close());
    $("chart-dialog-go").addEventListener("click", () => {
      const preset = $("new-chart-preset").value;
      $("chart-dialog").close();
      createManual(preset);
    });
    $("chart-add-auto").addEventListener("click", addAutoCharts);
    $("empty-from-auto").addEventListener("click", addAutoCharts);
    $("mode-compose").addEventListener("click", () => {
      if (ui.mode === "record") stopRecord();
      ui.mode = "compose";
      $("mode-compose").classList.add("is-on");
      $("mode-record").classList.remove("is-on");
    });
    $("mode-record").addEventListener("click", () => {
      if (ui.mode === "record") stopRecord();
      else startRecord();
    });
    if ($("chart-osu")) $("chart-osu").addEventListener("click", exportOsu);
    window.addEventListener("keydown", (ev) => onKey(ev, true));
    window.addEventListener("keyup", (ev) => onKey(ev, false));
    bindCanvas();
    refresh();
    requestAnimationFrame(function tick() {
      if (window.__editor && state().playing && state().tab === "music") draw();
      requestAnimationFrame(tick);
    });
    window.addEventListener("resize", draw);
  }

  window.EditorMania = {
    mount: mount,
    refresh: refresh,
    draw: draw,
    charts: function () { return ui.charts; },
    active: activeChart,
    renderInspector: renderInspector,
    selectAll: selectAll,
    placeAtPlayhead: placeAtPlayhead,
    deleteChart: deleteChart,
    quantizeTake: quantizeTake,
    onKey: onKey,
    resetMigration: function () { ui.migrated = false; },
    ui: ui,
  };
  function wait() {
    if (window.__editor && window.__editor.state) mount();
    else setTimeout(wait, 40);
  }
  wait();
})();
