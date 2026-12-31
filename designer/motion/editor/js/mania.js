/* Mania compose, record, and chart list. Uses window.__editor after boot. */
(function () {
  "use strict";

  const KEYS = {
    1: ["KeyD"],
    2: ["KeyD", "KeyK"],
    3: ["KeyD", "KeyF", "KeyJ"],
    4: ["KeyD", "KeyF", "KeyJ", "KeyK"],
    5: ["KeyD", "KeyF", "Space", "KeyJ", "KeyK"],
    6: ["KeyS", "KeyD", "KeyF", "KeyJ", "KeyK", "KeyL"],
    7: ["KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL"],
    8: ["KeyA", "KeyS", "KeyD", "KeyF", "KeyJ", "KeyK", "KeyL", "Semicolon"],
    9: ["KeyA", "KeyS", "KeyD", "KeyF", "Space", "KeyJ", "KeyK", "KeyL", "Semicolon"],
    10: ["KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyH", "KeyJ", "KeyK", "KeyL", "Semicolon"],
  };

  const ui = {
    charts: [],
    active: "",
    orient: "vertical",
    mode: "compose",
    record: null,
    quantize: 1,
    offset: 0,
    countIn: false,
    drag: null,
  };

  function ed() {
    return window.__editor || { state: { view: null, edits: {}, selection: [] }, snapTime: null };
  }

  function $(id) {
    return document.getElementById(id);
  }

  function activeChart() {
    return ui.charts.find((c) => c.id === ui.active) || ui.charts[0] || null;
  }

  function ops() {
    const state = ed().state;
    state.edits.chart_ops = state.edits.chart_ops || [];
    return state.edits.chart_ops;
  }

  function refresh() {
    if (!window.__editor || !window.__editor.state) return;
    const state = ed().state;
    if (!state.amap && state.route !== "manual") return;
    let base = state.chartsBase;
    if (!base) {
      if (state.route === "manual") base = [];
      else base = window.EditorCharts.chartsFromEvents((state.amap && state.amap.events) || []);
      state.chartsBase = base;
    }
    ui.charts = window.EditorCharts.applyOps(JSON.parse(JSON.stringify(base)), state.edits.chart_ops || []);
    if (!ui.active && ui.charts[0]) ui.active = ui.charts[0].id;
    state.charts = ui.charts;
    renderList();
    syncProps();
    draw();
  }

  function syncProps() {
    const chart = activeChart();
    if (!chart) return;
    if ($("chart-keys")) $("chart-keys").value = String(chart.keys || 4);
    if ($("chart-tag") && chart.tags && chart.tags[0]) $("chart-tag").value = chart.tags[0];
    if ($("chart-lane-tags")) $("chart-lane-tags").value = (chart.lanes || []).join(", ");
  }

  function commitChartFields() {
    const chart = activeChart();
    if (!chart) return;
    const keys = Math.max(1, Math.min(10, Number(($("chart-keys") && $("chart-keys").value) || chart.keys || 4)));
    const tag = ($("chart-tag") && $("chart-tag").value) || (chart.tags && chart.tags[0]) || "other";
    const lanes = (($("chart-lane-tags") && $("chart-lane-tags").value) || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const nextLanes = lanes.length ? lanes : Array.from({ length: keys }, (_, i) => (chart.lanes && chart.lanes[i]) || "lane" + (i + 1));
    while (nextLanes.length < keys) nextLanes.push("lane" + (nextLanes.length + 1));
    nextLanes.length = keys;
    ed().state.undo.push(JSON.parse(JSON.stringify(ed().state.edits)));
    ops().push({ op: "modify_chart", chart: chart.id, fields: { keys: keys, tags: [tag], lanes: nextLanes } });
    ed().state.dirty = true;
    refresh();
  }

  function renderList() {
    const box = $("chart-list");
    if (!box) return;
    box.innerHTML = "";
    ui.charts.forEach((chart) => {
      const row = document.createElement("div");
      row.className = "chart-row" + (chart.id === ui.active ? " is-on" : "");
      row.dataset.chart = chart.id;
      const chip = document.createElement("span");
      chip.className = "chart-chip";
      const tag = (chart.tags && chart.tags[0]) || "other";
      const colors = { piano: "#d4a24a", drums: "#d06a3a", vocals: "#c45c6a", bass: "#4a9ec4", synth: "#8a7a4a", guitar: "#8aaa5a", strings: "#7a9e6a", fx: "#6a7a8a", chops: "#b07050", other: "#cfc6b4" };
      chip.style.background = colors[tag] || colors.other;
      const name = document.createElement("button");
      name.type = "button";
      name.textContent = chart.name + " · " + (chart.keys || 4) + "K";
      name.title = (chart.tags || []).join(", ");
      name.addEventListener("click", () => {
        ui.active = chart.id;
        renderList();
        syncProps();
        draw();
      });
      const vis = document.createElement("button");
      vis.type = "button";
      vis.textContent = chart.visible === false ? "◌" : "◉";
      vis.title = chart.visible === false ? "Show chart" : "Hide chart";
      vis.setAttribute("aria-label", vis.title);
      vis.addEventListener("click", () => {
        chart.visible = chart.visible === false;
        const base = (ed().state.chartsBase || []).find((c) => c.id === chart.id);
        if (base) base.visible = chart.visible;
        draw();
        renderList();
      });
      const mute = document.createElement("button");
      mute.type = "button";
      mute.textContent = chart.mute ? "U" : "M";
      mute.title = chart.mute ? "Unmute hits" : "Mute hits";
      mute.setAttribute("aria-label", mute.title);
      const solo = document.createElement("button");
      solo.type = "button";
      solo.textContent = "S";
      solo.title = "Solo this chart";
      solo.setAttribute("aria-label", "Solo this chart");
      solo.addEventListener("click", () => {
        ui.charts.forEach((c) => {
          c.mute = c.id !== chart.id;
        });
        renderList();
      });
      mute.addEventListener("click", () => {
        chart.mute = !chart.mute;
        renderList();
      });
      row.appendChild(chip);
      row.appendChild(name);
      const tools = document.createElement("span");
      tools.appendChild(vis);
      tools.appendChild(mute);
      tools.appendChild(solo);
      row.appendChild(tools);
      box.appendChild(row);
    });
  }

  function snapColor(t) {
    const state = ed().state;
    const beats = (state.view && state.view.beats) || (state.amap && state.amap.beats) || [];
    if (beats.length < 2) return "#ece6da";
    let i = 0;
    while (i < beats.length - 1 && beats[i + 1] < t) i += 1;
    const span = (beats[i + 1] || beats[i] + 0.5) - beats[i];
    const pos = span ? (t - beats[i]) / span : 0;
    const div = state.snap || 4;
    const step = Math.round(pos * div);
    if (step === 0) return "#ece6da";
    if (div >= 2 && step % (div / 2) === 0) return "#c45c6a";
    if (div >= 4 && step % (div / 4) === 0) return "#4a9ec4";
    return "#d4a24a";
  }

  function draw() {
    const canvas = $("mania");
    if (!canvas || !ed() || !ed().state.view) return;
    const chart = activeChart();
    const wrap = canvas.parentElement;
    const width = Math.max(280, wrap.clientWidth);
    const height = Math.max(160, canvas.clientHeight || wrap.clientHeight || 280);
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#100e0c";
    ctx.fillRect(0, 0, width, height);
    if (!chart) return;
    const state = ed().state;
    const keys = chart.keys || 4;
    const vertical = ui.orient === "vertical";
    const view = 4;
    const t0 = state.time - (vertical ? view * 0.75 : 0);
    function xOfLane(lane) {
      return vertical ? 36 + lane * ((width - 48) / keys) : 8;
    }
    function yOfTime(t) {
      if (vertical) return height - 28 - ((t - (state.time - view * 0.25)) / view) * (height - 40);
      return 24 + (chart.notes ? 0 : 0);
    }
    ctx.strokeStyle = "#3a342c";
    for (let lane = 0; lane <= keys; lane++) {
      const x = 36 + lane * ((width - 48) / keys);
      ctx.beginPath();
      ctx.moveTo(x, 8);
      ctx.lineTo(x, height - 8);
      ctx.stroke();
      if (lane < keys) {
        ctx.fillStyle = "#a39a8c";
        ctx.fillText((chart.lanes && chart.lanes[lane]) || String(lane + 1), x + 4, 16);
      }
    }
    const shown = ui.charts.filter((c) => c.visible !== false);
    shown.forEach((c) => {
      if (c.id !== chart.id && c.keys !== chart.keys) return;
      (c.notes || []).forEach((note) => {
        if (vertical && (note.t < state.time - view || note.t > state.time + view)) return;
        const laneW = (width - 48) / keys;
        const x = 36 + (note.lane || 0) * laneW;
        const y = vertical ? yOfTime(note.t) : 28 + (note.lane || 0) * 22;
        const selected = (state.selection || []).some((s) => s.id === note.id);
        ctx.fillStyle = selected ? "#7eb8a8" : snapColor(note.t);
        if (note.end != null && note.end > note.t) {
          const y2 = vertical ? yOfTime(note.end) : y;
          ctx.globalAlpha = 0.45;
          if (vertical) ctx.fillRect(x + 4, Math.min(y, y2), laneW - 8, Math.abs(y2 - y));
          ctx.globalAlpha = 1;
        }
        if (vertical) ctx.fillRect(x + 3, y - 8, laneW - 6, 16);
        else ctx.fillRect(8 + (note.t - state.scrollSec) * state.pxPerSec, y, 8, 16);
      });
    });
    ctx.strokeStyle = "#7eb8a8";
    ctx.beginPath();
    if (vertical) {
      const y = yOfTime(state.time);
      ctx.moveTo(36, y);
      ctx.lineTo(width - 12, y);
    }
    ctx.stroke();
    canvas.dataset.ready = "1";
  }

  function hitNote(canvas, ev) {
    const chart = activeChart();
    if (!chart) return null;
    const rect = canvas.getBoundingClientRect();
    const x = ev.clientX - rect.left;
    const y = ev.clientY - rect.top;
    const keys = chart.keys || 4;
    const laneW = (canvas.width - 48) / keys;
    const lane = Math.max(0, Math.min(keys - 1, Math.floor((x - 36) / laneW)));
    const state = ed().state;
    const view = 4;
    const height = canvas.height;
    let best = null;
    let bestD = 10;
    (chart.notes || []).forEach((note) => {
      if (note.lane !== lane) return;
      const ny = height - 28 - ((note.t - (state.time - view * 0.25)) / view) * (height - 40);
      const d = Math.abs(ny - y);
      if (d < bestD) {
        bestD = d;
        best = note;
      }
    });
    return best ? { note: note, lane: lane } : { note: null, lane: lane };
  }

  function placeNote(lane, t, end) {
    const chart = activeChart();
    if (!chart) return;
    const state = ed().state;
    const id = window.EditorCharts.uid("cn");
    state.undo.push(JSON.parse(JSON.stringify(state.edits)));
    ops().push({
      op: "add",
      chart: chart.id,
      id: id,
      data: { id: id, t: t, lane: lane, end: end || null, tier: 2, strength: 0.8, tag: (chart.lanes || [])[lane] || "", source: "human" },
    });
    state.dirty = true;
    refresh();
  }

  function bindCanvas() {
    const canvas = $("mania");
    if (!canvas || canvas.dataset.bound) return;
    canvas.dataset.bound = "1";
    canvas.addEventListener("mousedown", (ev) => {
      const hit = hitNote(canvas, ev);
      if (!hit) return;
      if (hit.note) {
        ed().state.selection = [{ kind: "chart_note", id: hit.note.id, item: hit.note, chart: activeChart().id }];
        ed().state.selected = ed().state.selection[0];
        ui.drag = { id: hit.note.id, lane: hit.note.lane, t: hit.note.t, y: ev.clientY, hold: ev.shiftKey };
        draw();
        return;
      }
      const state = ed().state;
      placeNote(hit.lane, state.time);
    });
    window.addEventListener("mouseup", (ev) => {
      if (!ui.drag) return;
      const chart = activeChart();
      const note = chart && (chart.notes || []).find((n) => n.id === ui.drag.id);
      const drag = ui.drag;
      ui.drag = null;
      if (!note) return;
      const state = ed().state;
      state.undo.push(JSON.parse(JSON.stringify(state.edits)));
      if (drag.hold) {
        const dt = (drag.y - ev.clientY) * 0.01;
        ops().push({ op: "modify", chart: chart.id, id: note.id, fields: { end: Math.max(note.t + 0.05, note.t + dt) } });
      }
      state.dirty = true;
      refresh();
    });
  }

  function laneForCode(code) {
    const chart = activeChart();
    if (!chart) return -1;
    const map = KEYS[chart.keys] || KEYS[4];
    return map.indexOf(code);
  }

  function startRecord() {
    ui.mode = "record";
    ui.record = { held: {}, notes: [] };
    const state = ed().state;
    state.undo.push(JSON.parse(JSON.stringify(state.edits)));
    if (ui.countIn) {
      /* count-in is a short pause before play */
    }
    const audio = $("audio");
    if (audio && audio.paused) audio.play();
    state.playing = true;
  }

  function stopRecord() {
    if (!ui.record) return;
    const strength = Number(ui.quantize);
    const chart = activeChart();
    (ui.record.notes || []).forEach((note) => {
      if (strength > 0 && ed().snapTime) {
        /* snap applied below via state snap helper if present */
      }
      ops().push({ op: "add", chart: chart.id, id: note.id, data: note });
    });
    ui.record = null;
    ui.mode = "compose";
    ed().state.dirty = true;
    refresh();
  }

  function onKey(ev, down) {
    if (ui.mode !== "record" || !ui.record) return;
    const lane = laneForCode(ev.code);
    if (lane < 0) return;
    ev.preventDefault();
    const state = ed().state;
    const t = Math.max(0, (state.time || 0) - Number(ui.offset || 0));
    if (down) {
      if (ui.record.held[lane]) return;
      const id = window.EditorCharts.uid("cn");
      const note = { id: id, t: t, lane: lane, end: null, tier: 2, strength: 0.8, source: "human", tag: ((activeChart() || {}).lanes || [])[lane] || "" };
      ui.record.held[lane] = note;
      ui.record.notes.push(note);
    } else if (ui.record.held[lane]) {
      const note = ui.record.held[lane];
      if (t - note.t > 0.12) note.end = t;
      delete ui.record.held[lane];
    }
  }

  function quantizeTake() {
    const chart = activeChart();
    if (!chart) return;
    const state = ed().state;
    const strength = Number(($("chart-quantize") && $("chart-quantize").value) || 1);
    state.undo.push(JSON.parse(JSON.stringify(state.edits)));
    (chart.notes || []).forEach((note) => {
      if (note.source !== "human") return;
      const snapped = snapLocal(note.t);
      const t = note.t + (snapped - note.t) * strength;
      ops().push({ op: "modify", chart: chart.id, id: note.id, fields: { t: t } });
    });
    state.dirty = true;
    refresh();
  }

  function snapLocal(t) {
    const beats = (ed().state.view && ed().state.view.beats) || [];
    if (beats.length < 2) return t;
    let i = 0;
    while (i < beats.length - 1 && beats[i + 1] < t) i += 1;
    const start = beats[i];
    const end = beats[i + 1] || start + 0.5;
    const div = ed().state.snap || 4;
    const step = (end - start) / div;
    return start + Math.round((t - start) / step) * step;
  }

  function createManual() {
    const keys = Number(($("chart-keys") && $("chart-keys").value) || 4);
    const tag = ($("chart-tag") && $("chart-tag").value) || "other";
    const id = window.EditorCharts.uid("chart");
    const lanes = Array.from({ length: keys }, (_, i) => "lane" + (i + 1));
    const chart = window.EditorCharts.emptyChart(id, "Manual " + keys + "K", [tag], keys, lanes, "manual", "");
    ed().state.chartsBase = ed().state.chartsBase || [];
    ed().state.undo.push(JSON.parse(JSON.stringify(ed().state.edits)));
    ops().push({ op: "add_chart", id: id, data: chart });
    ui.active = id;
    ed().state.dirty = true;
    refresh();
  }

  function regenerate() {
    const state = ed().state;
    const human = (state.edits.chart_ops || []).filter((op) => op.op !== "regen");
    state.chartsBase = window.EditorCharts.chartsFromEvents((state.amap && state.amap.events) || []);
    state.edits.chart_ops = human;
    refresh();
  }

  function exportOsu() {
    const chart = activeChart();
    if (!chart) return;
    const text = window.EditorCharts.writeOsu(chart, (ed().state.amap && ed().state.amap.bpm) || 120, "master.wav", chart.name, ed().state.edits.timing_points || []);
    const blob = new Blob([text], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (chart.name || "chart").replace(/\s+/g, "-") + ".osu";
    a.click();
  }

  function mount() {
    if (!$("chart-panel")) return;
    $("chart-new").addEventListener("click", createManual);
    $("chart-regen").addEventListener("click", regenerate);
    $("chart-add-auto").addEventListener("click", () => {
      const made = window.EditorCharts.chartsFromEvents((ed().state.amap && ed().state.amap.events) || []);
      ed().state.undo.push(JSON.parse(JSON.stringify(ed().state.edits)));
      made.forEach((chart) => ops().push({ op: "add_chart", id: chart.id, data: chart }));
      ed().state.dirty = true;
      refresh();
    });
    $("chart-apply-tag").addEventListener("click", () => {
      const tag = ($("chart-note-tag-text").value || $("chart-note-tag").value || "").trim();
      if (!tag) return;
      const chart = activeChart();
      const selected = (ed().state.selection || []).filter((s) => s.kind === "chart_note");
      if (!chart || !selected.length) return;
      ed().state.undo.push(JSON.parse(JSON.stringify(ed().state.edits)));
      selected.forEach((s) => ops().push({ op: "modify", chart: chart.id, id: s.id, fields: { tag: tag } }));
      ed().state.dirty = true;
      refresh();
    });
    $("chart-record").addEventListener("click", () => {
      if (ui.mode === "record") stopRecord();
      else startRecord();
      $("chart-record").textContent = ui.mode === "record" ? "Compose" : "Record";
    });
    if ($("chart-keys")) $("chart-keys").addEventListener("change", commitChartFields);
    if ($("chart-tag")) $("chart-tag").addEventListener("change", commitChartFields);
    if ($("chart-lane-tags")) $("chart-lane-tags").addEventListener("change", commitChartFields);
    $("chart-orient").addEventListener("click", () => {
      ui.orient = ui.orient === "vertical" ? "horizontal" : "vertical";
      draw();
    });
    $("chart-osu").addEventListener("click", exportOsu);
    $("chart-quantize-btn").addEventListener("click", quantizeTake);
    $("chart-offset").addEventListener("change", () => {
      ui.offset = Number($("chart-offset").value || 0);
    });
    $("chart-countin").addEventListener("change", () => {
      ui.countIn = $("chart-countin").checked;
    });
    window.addEventListener("keydown", (ev) => onKey(ev, true));
    window.addEventListener("keyup", (ev) => onKey(ev, false));
    bindCanvas();
    refresh();
    requestAnimationFrame(function tick() {
      if (ed() && ed().state.playing) draw();
      requestAnimationFrame(tick);
    });
  }

  window.EditorMania = { mount: mount, refresh: refresh, draw: draw, charts: function () { return ui.charts; }, active: activeChart };
  function wait() {
    if (window.__editor && window.__editor.state) mount();
    else setTimeout(wait, 40);
  }
  wait();
})();
