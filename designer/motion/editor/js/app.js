/* Portable chart + storyboard editor. Classic script so file:// works. */
(function () {
  "use strict";

  const FILTERS = [
    ["waveform", "Waveform"],
    ["spectrum", "Spectrum"],
    ["stems", "Stems"],
    ["beats", "Beats"],
    ["sections", "Sections"],
    ["lyrics", "Lyric timing"],
    ["drums", "Drums"],
    ["fills", "Fills / bursts"],
    ["gaps", "Gaps / releases"],
    ["chart", "Chart"],
    ["chops", "Chops"],
    ["bookmarks", "Bookmarks"],
    ["notes", "Notes"],
    ["shots", "Shots"],
  ];

  const LANE_H = {
    waveform: 72,
    spectrum: 96,
    stem: 36,
    beats: 22,
    sections: 28,
    lyrics: 36,
    words: 28,
    drums: 28,
    fills: 26,
    gaps: 22,
    chart: 22,
    chops: 22,
    bookmarks: 22,
    notes: 22,
    shots: 40,
  };

  const state = {
    mode: location.protocol === "file:" ? "local" : "server",
    tab: "music",
    route: "open",
    layerTab: "all",
    paletteType: "kick",
    sectionEnergy: "mid",
    projectId: "",
    files: {},
    blobs: {},
    amap: null,
    storyboard: { schema_version: 1, shots: [] },
    edits: emptyEdits(),
    view: null,
    filters: Object.fromEntries(FILTERS.map(([k]) => [k, true])),
    pxPerSec: 90,
    scrollSec: 0,
    time: 0,
    playing: false,
    rate: 1,
    snap: 4,
    selected: null,
    selection: [],
    follow: false,
    clipboard: null,
    marquee: null,
    loop: null,
    loopOn: false,
    metro: false,
    hits: true,
    dirty: false,
    undo: [],
    redo: [],
    peaks: null,
    samples: null,
    sampleRate: 22050,
    stemPeaks: {},
    stemSamples: {},
    spec: null,
    specGain: 8,
    specContrast: 1.2,
    specFMin: 30,
    specFMax: 8000,
    duration: 0,
    audioHash: "",
    drag: null,
    lastTick: -1,
    rawJson: false,
    shotQuery: "",
    shotSort: "start",
    shotDir: 1,
    shotFlags: {},
    shotSplit: 220,
  };
  const LABEL_W = 78;

  const $ = (id) => document.getElementById(id);
  const audio = $("audio");
  const preview = $("preview");
  const lanes = $("lanes");
  const pins = $("pins");
  const ruler = $("ruler");

  const LAYER_TABS = [
    ["all", "All"],
    ["beats", "Beats"],
    ["sections", "Sections"],
    ["lyrics", "Lyrics"],
    ["drums", "Drums"],
    ["fills", "Fills"],
    ["gaps", "Gaps"],
    ["chart", "Chart"],
    ["chops", "Chops"],
    ["marks", "Marks"],
  ];

  const TYPE_DEFAULTS = {
    kick: { stem: "drums", tier: 2 },
    snare: { stem: "drums", tier: 2 },
    hat: { stem: "drums", tier: 1 },
    tom: { stem: "drums", tier: 2 },
    crash: { stem: "drums", tier: 3 },
    hit: { stem: "drums", tier: 2 },
    fill_hit: { stem: "drums", tier: 3 },
    burst: { stem: "drums", tier: 3 },
    fill_release: { stem: "drums", tier: 4 },
    gap: { stem: "mix", tier: 0 },
    dropout: { stem: "mix", tier: 0 },
    vocal_chop: { stem: "vocals", tier: 3 },
    untranscribed_vocal: { stem: "vocals", tier: 4 },
    chart_note: { stem: "chart", tier: 2 },
    chart_kiai: { stem: "chart", tier: 4 },
    chart_stream: { stem: "chart", tier: 2 },
  };

  const LAYER_TYPES = {
    drums: ["kick", "snare", "hat", "tom", "crash", "hit"],
    fills: ["fill_hit", "burst", "fill_release"],
    gaps: ["gap", "dropout", "fill_release"],
    chart: ["chart_note", "chart_kiai", "chart_stream"],
    chops: ["vocal_chop", "untranscribed_vocal"],
  };

  const LAYER_STEMS = {
    drums: ["drums"],
    fills: ["drums", "mix"],
    gaps: ["mix", "drums"],
    chart: ["chart"],
    chops: ["vocals"],
  };

  const PALETTES = {
    all: [
      ["kick", "Kick", "q"],
      ["snare", "Snare", "w"],
      ["section", "Section", "e"],
      ["bookmark", "Bookmark", "r"],
    ],
    beats: [
      ["beat", "Beat", "q"],
      ["downbeat", "Downbeat", "w"],
      ["tempo", "Tempo / offset", "e"],
    ],
    sections: [
      ["intro", "Intro", "q"],
      ["verse", "Verse", "w"],
      ["pre-chorus", "Pre-chorus", "e"],
      ["chorus", "Chorus", "r"],
      ["build-up", "Build-up", "t"],
      ["drop", "Drop", "y"],
      ["bridge", "Bridge", "u"],
      ["breakdown", "Breakdown", "p"],
      ["outro", "Outro", ";"],
      ["calm", "Calm", "z"],
      ["mid", "Mid", "x"],
      ["peak", "Peak", "c"],
    ],
    lyrics: [
      ["split", "Split line", "q"],
      ["merge", "Merge line", "w"],
      ["word", "Add word", "e"],
      ["retime", "Retime", "r"],
    ],
    drums: [
      ["kick", "Kick", "q"],
      ["snare", "Snare", "w"],
      ["hat", "Hat", "e"],
      ["tom", "Tom", "r"],
      ["crash", "Cymbal", "t"],
      ["hit", "Hit", "y"],
    ],
    fills: [
      ["fill_hit", "Fill", "q"],
      ["burst", "Burst", "w"],
      ["fill_release", "Release", "e"],
    ],
    gaps: [
      ["gap", "Gap", "q"],
      ["fill_release", "Release", "w"],
    ],
    chart: [
      ["chart_note", "Chart note", "q"],
      ["chart_kiai", "Kiai", "w"],
      ["chart_stream", "Stream", "e"],
    ],
    chops: [
      ["vocal_chop", "Chop", "q"],
      ["untranscribed_vocal", "Untranscribed", "w"],
    ],
    marks: [
      ["bookmark", "Bookmark", "q"],
      ["note", "Note", "w"],
    ],
  };

  function emptyEdits() {
    return {
      schema_version: 1,
      project_id: "",
      updated_at: "",
      audio: { file: "", duration_s: 0, sha256: "" },
      ops: [],
      bookmarks: [],
      notes: [],
      scene_notes: [],
      storyboard_ops: [],
      beat_ops: [],
      chart_ops: [],
    };
  }

  function setStatus(msg) {
    $("status").textContent = msg;
  }

  function markDirty() {
    state.dirty = true;
    $("dirty").textContent = "Unsaved edits";
  }

  function fmt(t) {
    t = Math.max(0, t || 0);
    const m = Math.floor(t / 60);
    const s = t - m * 60;
    return String(m).padStart(2, "0") + ":" + s.toFixed(3).padStart(6, "0");
  }

  function uid(prefix) {
    return prefix + ":" + Date.now().toString(36) + ":" + Math.random().toString(36).slice(2, 7);
  }

  function clone(x) {
    return JSON.parse(JSON.stringify(x));
  }

  function pushUndo() {
    state.undo.push(clone(state.edits));
    if (state.undo.length > 80) state.undo.shift();
    state.redo = [];
  }

  function eventId(ev, i) {
    if (ev.id) return String(ev.id);
    return "ev:" + (ev.type || "event") + ":" + Number(ev.t || 0).toFixed(3) + ":" + i;
  }

  function assignIds(amap) {
    const out = clone(amap || {});
    out.events = (out.events || []).map((ev, i) => Object.assign({}, ev, { id: eventId(ev, i) }));
    out.lyrics = (out.lyrics || []).map((line, i) => {
      const id = line.id || "ly:" + i + ":" + Number(line.start || 0).toFixed(3);
      const words = (line.words || []).map((w, j) =>
        Object.assign({}, w, { id: w.id || id + ":w" + j + ":" + Number(w.start || 0).toFixed(3) })
      );
      return Object.assign({}, line, { id, words });
    });
    out.sections = (out.sections || []).map((sec, i) =>
      Object.assign({}, sec, { id: sec.id || "sec:" + i + ":" + Number(sec.start || 0).toFixed(3) })
    );
    return out;
  }

  function assignShots(board) {
    const out = clone(board || { shots: [] });
    out.shots = (out.shots || []).map((shot, i) =>
      Object.assign({}, shot, { id: shot.id || "shot:" + i + ":" + Number(shot.start || 0).toFixed(3) })
    );
    return out;
  }

  function applyView() {
    if (!state.amap) {
      state.view = null;
      return;
    }
    const amap = assignIds(state.amap);
    const events = amap.events.slice();
    const byId = {};
    events.forEach((e) => {
      byId[e.id] = e;
    });
    const removed = new Set();
    (state.edits.ops || []).forEach((op) => {
      const kind = op.kind || op.target || "event";
      if (kind !== "event" && kind !== "") return;
      if (op.op === "add") {
        const data = Object.assign({ source: "human" }, op.data || {});
        data.id = data.id || op.id;
        byId[data.id] = data;
        if (!events.find((e) => e.id === data.id)) events.push(data);
        removed.delete(data.id);
      } else if (op.op === "remove") {
        removed.add(op.id);
      } else if (op.op === "modify" && byId[op.id]) {
        Object.assign(byId[op.id], op.fields || {});
        byId[op.id].source = "human";
      } else if (op.op === "flag") {
        if (op.flag === "false_positive") removed.add(op.id);
        if (byId[op.id]) byId[op.id].flag = op.flag;
      }
    });
    let lyrics = clone(amap.lyrics);
    if (Array.isArray(state.edits.lyrics)) lyrics = clone(state.edits.lyrics);
    (state.edits.ops || []).forEach((op) => {
      if (op.kind === "lyric_line" && op.op === "add") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || op.id;
        if (!lyrics.find((l) => l.id === data.id)) lyrics.push(data);
        return;
      }
      if (op.kind === "lyric_line" && op.op === "remove") {
        lyrics = lyrics.filter((l) => l.id !== op.id);
        return;
      }
      if (op.kind === "lyric_line") {
        const line = lyrics.find((l) => l.id === op.id);
        if (line && op.fields) Object.assign(line, op.fields);
      }
      if (op.kind === "lyric_word" && op.op === "add") {
        const line = lyrics.find((l) => l.id === (op.data && op.data.line_id));
        if (line) {
          line.words = line.words || [];
          const data = Object.assign({}, op.data || {});
          data.id = data.id || op.id;
          if (!line.words.find((w) => w.id === data.id)) line.words.push(data);
        }
        return;
      }
      if (op.kind === "lyric_word") {
        lyrics.forEach((line) => {
          const w = (line.words || []).find((x) => x.id === op.id);
          if (w && op.fields) Object.assign(w, op.fields);
        });
      }
    });
    lyrics.sort((a, b) => a.start - b.start);
    let sections = state.route === "manual" ? [] : clone(amap.sections);
    if (Array.isArray(state.edits.sections)) sections = clone(state.edits.sections);
    (state.edits.ops || []).forEach((op) => {
      if (op.kind !== "section") return;
      if (op.op === "add") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || op.id;
        if (!sections.find((s) => s.id === data.id)) sections.push(data);
        return;
      }
      if (op.op === "remove") {
        sections = sections.filter((s) => s.id !== op.id);
        return;
      }
      const sec = sections.find((s) => s.id === op.id);
      if (sec && op.fields) Object.assign(sec, op.fields);
    });
    sections.sort((a, b) => a.start - b.start);
    let beatTimes = (amap.beats || []).slice();
    let downTimes = (amap.downbeats || []).slice();
    const timing = state.edits.timing || {};
    const offset = Number(timing.offset_s || 0);
    if (offset) {
      beatTimes = beatTimes.map((t) => Number(t) + offset);
      downTimes = downTimes.map((t) => Number(t) + offset);
    }
    (state.edits.beat_ops || []).forEach((op) => {
      const t = Number(op.t);
      if (op.kind === "downbeat") {
        if (op.op === "remove") downTimes = downTimes.filter((x) => Math.abs(x - t) > 0.001);
        else if (!downTimes.some((x) => Math.abs(x - t) < 0.001)) downTimes.push(t);
        if (op.op !== "remove" && !beatTimes.some((x) => Math.abs(x - t) < 0.001)) beatTimes.push(t);
      } else if (op.op === "remove") beatTimes = beatTimes.filter((x) => Math.abs(x - t) > 0.001);
      else if (!beatTimes.some((x) => Math.abs(x - t) < 0.001)) beatTimes.push(t);
    });
    beatTimes.sort((a, b) => a - b);
    downTimes.sort((a, b) => a - b);
    let barTimes = [];
    const grid = timingGrid();
    beatTimes = grid.beats;
    barTimes = grid.bars;
    if (state.route === "manual") downTimes = [];
    const shots = assignShots(state.storyboard).shots.slice();
    const shotBy = {};
    shots.forEach((s) => {
      shotBy[s.id] = s;
    });
    const shotRemoved = new Set();
    (state.edits.storyboard_ops || []).forEach((op) => {
      if (op.op === "add") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || op.id;
        shotBy[data.id] = data;
        if (!shots.find((s) => s.id === data.id)) shots.push(data);
      } else if (op.op === "remove") shotRemoved.add(op.id);
      else if (op.op === "modify" && shotBy[op.id]) Object.assign(shotBy[op.id], op.fields || {});
    });
    state.view = {
      amap,
      events: events.filter((e) => !removed.has(e.id)).map((e) => byId[e.id] || e),
      lyrics,
      sections,
      shots: shots.filter((s) => !shotRemoved.has(s.id)).map((s) => shotBy[s.id] || s),
      bookmarks: state.edits.bookmarks || [],
      notes: state.edits.notes || [],
      sceneNotes: state.edits.scene_notes || [],
      beats: beatTimes,
      downbeats: downTimes,
      bars: barTimes,
    };
    if (state.charts && state.charts.length && window.EditorCharts && window.EditorCharts.chartsToEvents) {
      state.view.events = window.EditorCharts.chartsToEvents(state.charts);
    } else if (state.route === "manual") {
      state.view.events = [];
    }
    state.view.events.sort((a, b) => a.t - b.t);
    state.view.shots.sort((a, b) => a.start - b.start);
  }

  function durationOf() {
    if (state.duration) return state.duration;
    const amap = state.amap || {};
    if (amap.duration || amap.duration_s) return Number(amap.duration || amap.duration_s);
    const ends = [];
    (amap.sections || []).forEach((s) => ends.push(Number(s.end || 0)));
    (amap.events || []).forEach((e) => ends.push(Number(e.t || 0)));
    return Math.max(8, ...(ends.length ? ends : [8]));
  }

  function timingPoints() {
    if (state.edits.timing_points && state.edits.timing_points.length) return state.edits.timing_points;
    const bpm = Number((state.amap && state.amap.bpm) || 120);
    const detected = (state.amap && state.amap.beats) || [];
    const offset = detected.length ? Number(detected[0]) : 0;
    return [{ id: "tp:0", bpm: bpm, offset: offset, meter: 4 }];
  }

  function timingGrid() {
    const points = timingPoints().slice().sort((a, b) => Number(a.offset) - Number(b.offset));
    const dur = durationOf();
    const beatsOut = [];
    const bars = [];
    points.forEach((point, i) => {
      const bpm = Math.max(1, Number(point.bpm) || 120);
      const meter = Math.max(1, Number(point.meter) || 4);
      const step = 60 / bpm;
      const start = Number(point.offset) || 0;
      const end = i + 1 < points.length ? Number(points[i + 1].offset) : dur + step;
      let n = 0;
      for (let t = start; t < end - 1e-6; t += step) {
        beatsOut.push(Number(t.toFixed(4)));
        if (n % meter === 0) bars.push(Number(t.toFixed(4)));
        n += 1;
      }
    });
    return { beats: beatsOut, bars: bars };
  }

  function beats() {
    if (state.view && state.view.beats) return state.view.beats;
    return (state.amap && state.amap.beats) || [];
  }

  function layerOfType(typ) {
    const t = String(typ || "");
    if (LAYER_TYPES.drums.indexOf(t) >= 0 || t === "tom" || t === "crash") return "drums";
    if (t === "fill_hit" || t === "burst") return "fills";
    if (t === "gap" || t === "gap_shot" || t === "dropout" || t === "fill_release") return "gaps";
    if (t.indexOf("chart") === 0) return "chart";
    if (t === "vocal_chop" || t === "untranscribed_vocal") return "chops";
    if (t === "lyric") return "lyrics";
    if (t === "section" || t === "drop") return "sections";
    if (t === "beat" || t === "downbeat") return "beats";
    return "drums";
  }

  function eventCount() {
    const charts = state.charts || [];
    if (charts.length) return charts.reduce((n, c) => n + ((c.notes || []).length), 0);
    return ((state.view && state.view.events) || []).length;
  }

  function refreshCount(prefix) {
    const charts = state.charts || [];
    const n = eventCount();
    const selected = (state.selection || []).length;
    const active = window.EditorMania && window.EditorMania.active ? window.EditorMania.active() : null;
    const lane = window.EditorMania && window.EditorMania.ui ? window.EditorMania.ui.lane : 0;
    const tags = active && window.EditorCharts ? window.EditorCharts.laneTags(active) : [];
    const laneName = active ? (active.name + " / " + (tags[lane] || "lane") + " (" + (window.EditorCharts.laneKeyLabel(tags.length, lane) || "") + ")") : "";
    const bits = [];
    if (selected) bits.push(selected + " selected");
    bits.push(n + " notes in " + charts.length + " charts");
    if (laneName) bits.push("active lane: " + laneName);
    setStatus((prefix ? prefix + " · " : "") + bits.join(" · "));
  }

  function snapTime(t) {
    const b = beats();
    if (!b.length) return Math.max(0, t);
    let i = 0;
    while (i < b.length - 1 && b[i + 1] < t) i += 1;
    const start = b[i];
    const end = i < b.length - 1 ? b[i + 1] : start + (b[1] - b[0] || 0.5);
    const div = state.snap || 4;
    const step = (end - start) / div;
    if (step <= 0) return t;
    const n = Math.round((t - start) / step);
    return Math.max(0, start + n * step);
  }

  async function sha256(buf) {
    if (!crypto.subtle) return "";
    const hash = await crypto.subtle.digest("SHA-256", buf);
    return Array.from(new Uint8Array(hash))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  function mixMono(buffer) {
    const n = buffer.length;
    const out = new Float32Array(n);
    const chs = buffer.numberOfChannels;
    for (let c = 0; c < chs; c++) {
      const data = buffer.getChannelData(c);
      for (let i = 0; i < n; i++) out[i] += data[i] / chs;
    }
    return out;
  }

  function peaksFromSamples(samples, buckets) {
    const n = buckets || 2400;
    const size = Math.max(1, Math.floor(samples.length / n));
    const peaks = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let m = 0;
      const start = i * size;
      for (let j = 0; j < size && start + j < samples.length; j++) {
        const v = Math.abs(samples[start + j]);
        if (v > m) m = v;
      }
      peaks[i] = m;
    }
    return peaks;
  }

  async function decodePeaks(arrayBuf) {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const copy = arrayBuf.slice(0);
    const buffer = await ctx.decodeAudioData(copy);
    const samples = mixMono(buffer);
    const peaks = peaksFromSamples(samples, 2400);
    const duration = buffer.duration;
    const sampleRate = buffer.sampleRate;
    ctx.close();
    return { peaks, samples, duration, sampleRate };
  }

  function currentAudioName() {
    const names = Object.keys(state.files);
    for (const cand of ["master.wav", "master.mp3", "audio.wav", "track.wav"]) {
      if (state.files[cand] || state.blobs[cand]) return cand;
    }
    return names.find((n) => /\.(wav|mp3|flac|ogg|m4a)$/i.test(n)) || "";
  }

  async function loadAudioFromUrl(url) {
    audio.src = url;
    const res = await fetch(url);
    const buf = await res.arrayBuffer();
    state.audioHash = await sha256(buf);
    const decoded = await decodePeaks(buf);
    state.peaks = decoded.peaks;
    state.samples = decoded.samples;
    state.sampleRate = decoded.sampleRate;
    state.duration = decoded.duration;
  }

  async function loadAudioFromBlob(blob) {
    const url = URL.createObjectURL(blob);
    audio.src = url;
    const buf = await blob.arrayBuffer();
    state.audioHash = await sha256(buf);
    const decoded = await decodePeaks(buf);
    state.peaks = decoded.peaks;
    state.samples = decoded.samples;
    state.sampleRate = decoded.sampleRate;
    state.duration = decoded.duration;
  }

  async function fetchJson(name) {
    const res = await fetch("/api/file?name=" + encodeURIComponent(name));
    if (!res.ok) return null;
    return res.json();
  }

  async function loadServerProject() {
    const meta = await fetch("/api/project").then((r) => r.json());
    if (!meta.ok) throw new Error(meta.error || "project failed");
    state.projectId = meta.project_id;
    $("project-label").textContent = meta.project_id + (state.mode === "server" ? " · server" : "");
    const amap = await fetchJson("audio-map.json");
    if (!amap) throw new Error("audio-map.json missing");
    state.amap = amap;
    state.storyboard = (await fetchJson("storyboard.json")) || { schema_version: 1, shots: [] };
    const edits = await fetchJson("edits.json");
    state.edits = edits ? Object.assign(emptyEdits(), edits) : emptyEdits();
    const chartsFile = await fetchJson("charts.json");
    state.chartsFile = chartsFile;
    state.chartsBase = chartsFile && chartsFile.charts ? chartsFile.charts : null;
    if (chartsFile && chartsFile.route) state.route = chartsFile.route;
    else if (state.edits && state.edits.route) state.route = state.edits.route;
    if (chartsFile && chartsFile.timing_points && chartsFile.timing_points.length && !(state.edits.timing_points || []).length) {
      state.edits.timing_points = chartsFile.timing_points;
    }
    const master = (meta.media && meta.media.master) || "";
    if (master) await loadAudioFromUrl("/media/" + master);
    const stems = (meta.media && meta.media.stems) || [];
    state.stemPeaks = {};
    state.stemSamples = {};
    for (const stem of stems) {
      try {
        const res = await fetch("/media/" + stem);
        const buf = await res.arrayBuffer();
        const decoded = await decodePeaks(buf);
        state.stemPeaks[stem] = decoded.peaks;
        state.stemSamples[stem] = decoded.samples;
      } catch (err) {
        /* skip undecodable stem */
      }
    }
    const previewName = (meta.media && meta.media.preview) || "";
    if (previewName) {
      preview.src = "/media/" + previewName;
      preview.muted = true;
      $("preview-wrap").hidden = false;
    }
    afterLoad();
  }

  function readFile(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.onerror = reject;
      if (/\.(json|txt|csv)$/i.test(file.name)) r.readAsText(file);
      else r.readAsArrayBuffer(file);
    });
  }

  async function ingestFiles(fileList) {
    const files = Array.from(fileList);
    state.files = {};
    state.blobs = {};
    for (const file of files) {
      const rel = file.webkitRelativePath || file.name;
      const base = rel.split("/").pop();
      if (/\.json$/i.test(base)) {
        const text = await readFile(file);
        state.files[base] = JSON.parse(text);
      } else {
        state.blobs[base] = file;
        if (rel.includes("/")) state.blobs[rel] = file;
      }
    }
    if (!state.files["audio-map.json"]) throw new Error("audio-map.json not in the drop");
    state.amap = state.files["audio-map.json"];
    state.storyboard = state.files["storyboard.json"] || { schema_version: 1, shots: [] };
    state.edits = state.files["edits.json"] ? Object.assign(emptyEdits(), state.files["edits.json"]) : emptyEdits();
    state.chartsFile = state.files["charts.json"] || null;
    state.chartsBase = state.chartsFile && state.chartsFile.charts ? state.chartsFile.charts : null;
    if (state.chartsFile && state.chartsFile.route) state.route = state.chartsFile.route;
    else if (state.edits && state.edits.route) state.route = state.edits.route;
    const audioName = currentAudioName();
    if (audioName && state.blobs[audioName]) await loadAudioFromBlob(state.blobs[audioName]);
    state.stemPeaks = {};
    state.stemSamples = {};
    for (const [name, blob] of Object.entries(state.blobs)) {
      if (name.includes("stem") || /drums|vocals|bass|other/i.test(name)) {
        try {
          const decoded = await decodePeaks(await blob.arrayBuffer());
          state.stemPeaks[name] = decoded.peaks;
          state.stemSamples[name] = decoded.samples;
        } catch (err) {
          /* skip */
        }
      }
    }
    const vid = Object.keys(state.blobs).find((n) => /\.(mp4|webm)$/i.test(n));
    if (vid) {
      preview.src = URL.createObjectURL(state.blobs[vid]);
      $("preview-wrap").hidden = false;
    }
    state.projectId = "local-project";
    $("project-label").textContent = "local files · no server";
    afterLoad();
  }

  function afterLoad() {
    $("loader").classList.add("is-hidden");
    document.body.classList.add("has-project");
    document.body.classList.remove("no-project");
    applyView();
    state.duration = durationOf();
    state.spec = new window.EditorSpectrogram.Bank();
    if (state.samples) state.spec.setTrack("master", state.samples, state.sampleRate);
    Object.keys(state.stemSamples).forEach((name) => {
      state.spec.setTrack(name, state.stemSamples[name], state.sampleRate);
    });
    draw();
    renderInspector();
    renderShotList();
    ensureTimingPoints();
    applyView();
    if (window.EditorMania) {
      window.EditorMania.resetMigration();
      window.EditorMania.refresh();
    }
    refreshCount("Loaded");
    state.dirty = false;
    $("dirty").textContent = "";
    requestAnimationFrame(() => {
      draw();
      if (window.EditorMania) window.EditorMania.draw();
    });
  }

  function pinnedLanes() {
    const rows = [];
    if (state.filters.waveform) rows.push({ id: "waveform", h: LANE_H.waveform, label: "Wave" });
    if (state.tab === "scene") return rows;
    if (state.filters.spectrum) rows.push({ id: "spectrum", h: 72, label: "Spectrum", track: "master" });
    if (state.filters.stems) {
      Object.keys(state.stemPeaks).forEach((name) => {
        rows.push({ id: "stem:" + name, h: LANE_H.stem, label: name.split("/").pop() });
        if (state.filters.spectrum) rows.push({ id: "spectrum:" + name, h: 48, label: name.split("/").pop() + " Hz", track: name });
      });
    }
    return rows;
  }

  function visibleLanes() {
    const rows = [];
    const tab = state.tab === "scene" ? "scene" : state.layerTab;
    if (tab === "scene") {
      if (state.filters.shots) rows.push({ id: "shots", h: 56, label: "Shots" });
      if (state.filters.sections) rows.push({ id: "sections", h: LANE_H.sections, label: "Sections" });
      if (state.filters.lyrics) rows.push({ id: "lyrics", h: LANE_H.lyrics, label: "Lyrics" });
      if (state.filters.bookmarks) rows.push({ id: "bookmarks", h: LANE_H.bookmarks, label: "Marks" });
      if (state.filters.notes) rows.push({ id: "notes", h: LANE_H.notes, label: "Notes" });
      return rows;
    }
    const tall = tab !== "all";
    const show = (id) => tab === "all" || tab === id || (id === "bookmarks" && tab === "marks") || (id === "notes" && tab === "marks");
    if (show("beats") && (tab !== "all" || state.filters.beats)) {
      rows.push({ id: "beats", h: tall ? 64 : LANE_H.beats, label: "Grid" });
      if (tall && state.route !== "manual") rows.push({ id: "downbeats", h: 36, label: "Downbeats" });
    }
    if (show("sections") && (tab !== "all" || state.filters.sections)) rows.push({ id: "sections", h: tall ? 72 : LANE_H.sections, label: "Sections" });
    if (show("lyrics") && (tab !== "all" || state.filters.lyrics)) {
      rows.push({ id: "lyrics", h: tall ? 56 : LANE_H.lyrics, label: "Lines" });
      rows.push({ id: "words", h: tall ? 48 : LANE_H.words, label: "Words" });
    }
    if (state.route !== "manual" && show("drums") && (tab !== "all" || state.filters.drums)) {
      if (tall) {
        [["kick", "Kick"], ["snare", "Snare"], ["hat", "Hat"], ["tom", "Tom"], ["crash", "Cymbal"], ["other", "Other"]].forEach((pair) => {
          rows.push({ id: "drum:" + pair[0], h: 32, label: pair[1] });
        });
      } else rows.push({ id: "drums", h: LANE_H.drums, label: "Drums" });
    }
    if (state.route !== "manual" && show("fills") && (tab !== "all" || state.filters.fills)) rows.push({ id: "fills", h: tall ? 64 : LANE_H.fills, label: "Fills" });
    if (state.route !== "manual" && show("gaps") && (tab !== "all" || state.filters.gaps)) rows.push({ id: "gaps", h: tall ? 56 : LANE_H.gaps, label: "Gaps" });
    if (state.route !== "manual" && show("chart") && (tab !== "all" || state.filters.chart)) rows.push({ id: "chart", h: tall ? 56 : LANE_H.chart, label: "Chart" });
    if (state.route !== "manual" && show("chops") && (tab !== "all" || state.filters.chops)) rows.push({ id: "chops", h: tall ? 56 : LANE_H.chops, label: "Chops" });
    if (show("bookmarks") && (tab !== "all" || state.filters.bookmarks)) rows.push({ id: "bookmarks", h: tall ? 40 : LANE_H.bookmarks, label: "Marks" });
    if (show("notes") && (tab !== "all" || state.filters.notes)) rows.push({ id: "notes", h: tall ? 40 : LANE_H.notes, label: "Notes" });
    if (tab === "all" && state.filters.shots) rows.push({ id: "shots", h: LANE_H.shots, label: "Shots" });
    return rows;
  }

  function xOf(t) {
    return LABEL_W + (t - state.scrollSec) * state.pxPerSec;
  }

  function tOf(x) {
    return state.scrollSec + (x - LABEL_W) / state.pxPerSec;
  }

  function drawWave(ctx, samples, y, h, color) {
    if (!samples || !samples.length) return;
    const w = ctx.canvas.width;
    const mid = y + h / 2;
    const amp = (h - 8) / 2;
    ctx.strokeStyle = color;
    ctx.beginPath();
    for (let x = LABEL_W; x < w; x++) {
      const t0 = tOf(x);
      const t1 = tOf(x + 1);
      const i0 = Math.max(0, Math.floor(t0 * state.sampleRate));
      const i1 = Math.min(samples.length, Math.max(i0 + 1, Math.floor(t1 * state.sampleRate)));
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

  function specOpts() {
    return {
      gain: state.specGain,
      contrast: state.specContrast,
      fMin: state.specFMin,
      fMax: state.specFMax,
    };
  }

  function drawSpectrum(ctx, track, y, h) {
    if (!state.spec) return;
    const width = ctx.canvas.width - LABEL_W;
    if (width < 8) return;
    state.spec.draw(ctx, track, y, h - 1, width, state.scrollSec, state.pxPerSec, specOpts(), LABEL_W);
  }

  function paintRows(canvas, rows) {
    const width = canvas.width;
    const height = rows.reduce((s, r) => s + r.h, 0) + 4;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#100e0c";
    ctx.fillRect(0, 0, width, height);
    if (!state.view) return;
    let y = 0;
    rows.forEach((row) => {
      ctx.fillStyle = "#161410";
      ctx.fillRect(0, y, width, row.h - 1);
      ctx.fillStyle = "#1c1a17";
      ctx.fillRect(0, y, LABEL_W, row.h - 1);
      ctx.fillStyle = "#d8d0c4";
      ctx.font = "11px Source Sans 3, sans-serif";
      ctx.fillText(row.label, 8, y + Math.min(16, row.h - 6));
      if (row.id === "waveform") drawWave(ctx, state.samples, y, row.h, "#9aab90");
      else if (row.id === "spectrum" || row.id.startsWith("spectrum:")) drawSpectrum(ctx, row.track || "master", y, row.h);
      else if (row.id.startsWith("stem:")) drawWave(ctx, state.stemSamples[row.id.slice(5)], y, row.h, "#8aa0aa");
      else if (row.id === "beats") drawBeats(ctx, y, row.h, false);
      else if (row.id === "downbeats") drawBeats(ctx, y, row.h, true);
      else if (row.id === "sections") drawSections(ctx, y, row.h);
      else if (row.id === "lyrics") drawLyrics(ctx, y, row.h, false);
      else if (row.id === "words") drawLyrics(ctx, y, row.h, true);
      else if (row.id === "drums") drawEvents(ctx, y, row.h, ["kick", "snare", "hat", "crash", "tom", "hit"]);
      else if (row.id.indexOf("drum:") === 0) drawDrumRow(ctx, y, row.h, row.id.slice(5));
      else if (row.id === "fills") drawFills(ctx, y, row.h);
      else if (row.id === "gaps") drawEvents(ctx, y, row.h, ["gap", "gap_shot", "fill_release", "dropout"]);
      else if (row.id === "chart") drawEvents(ctx, y, row.h, null, "chart");
      else if (row.id === "chops") drawEvents(ctx, y, row.h, ["untranscribed_vocal", "vocal_chop"]);
      else if (row.id === "bookmarks") drawMarks(ctx, y, row.h, state.view.bookmarks, "#4a9ec4");
      else if (row.id === "notes") drawMarks(ctx, y, row.h, state.view.notes, "#d4a24a");
      else if (row.id === "shots") drawShots(ctx, y, row.h);
      y += row.h;
    });
    const px = xOf(state.time);
    ctx.strokeStyle = "#ece6da";
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, height);
    ctx.stroke();
    if (state.loop) {
      ctx.fillStyle = "rgba(208,106,58,0.12)";
      ctx.fillRect(xOf(state.loop[0]), 0, (state.loop[1] - state.loop[0]) * state.pxPerSec, height);
    }
    if (state.marquee && canvas === lanes) {
      const m = state.marquee;
      ctx.strokeStyle = "#7eb8a8";
      ctx.fillStyle = "rgba(126,184,168,0.12)";
      const x = Math.min(m.x0, m.x1);
      const y = Math.min(m.y0, m.y1);
      ctx.fillRect(x, y, Math.abs(m.x1 - m.x0), Math.abs(m.y1 - m.y0));
      ctx.strokeRect(x + 0.5, y + 0.5, Math.abs(m.x1 - m.x0), Math.abs(m.y1 - m.y0));
    }
  }

  function draw() {
    document.body.classList.toggle("tab-music", state.tab === "music");
    document.body.classList.toggle("tab-scene", state.tab === "scene");
    document.body.classList.toggle("tab-timing", state.tab === "timing");
    document.body.classList.toggle("no-project", !state.amap);
    if (state.tab === "music") {
      if (window.EditorMania) window.EditorMania.draw();
      drawOverview();
      return;
    }
    const wrap = $("lane-scroll");
    const widthHost = wrap && !wrap.hidden ? wrap : $("timeline");
    const width = Math.max(320, widthHost.clientWidth);
    lanes.width = width;
    if (pins) pins.width = width;
    ruler.width = width;
    ruler.height = 28;
    const rctx = ruler.getContext("2d");
    rctx.fillStyle = "#1c1a17";
    rctx.fillRect(0, 0, width, 28);
    rctx.fillStyle = "#a39a8c";
    rctx.font = "11px JetBrains Mono, monospace";
    const dur = durationOf();
    const step = state.pxPerSec > 140 ? 0.5 : state.pxPerSec > 60 ? 1 : 2;
    for (let t = Math.floor(state.scrollSec / step) * step; t < state.scrollSec + (width - LABEL_W) / state.pxPerSec + step; t += step) {
      const x = xOf(t);
      rctx.fillRect(x, 18, 1, 10);
      rctx.fillText(fmt(t), x + 3, 14);
    }
    timingPoints().forEach((point) => {
      const x = xOf(Number(point.offset) || 0);
      rctx.fillStyle = "#c45c4a";
      rctx.fillRect(x, 0, 2, 28);
      rctx.fillText(String(Math.round(Number(point.bpm) || 0)), x + 4, 26);
    });
    if (state.loop && state.loopOn) {
      rctx.fillStyle = "rgba(74,158,196,0.55)";
      rctx.fillRect(xOf(state.loop[0]), 20, Math.max(2, (state.loop[1] - state.loop[0]) * state.pxPerSec), 8);
      rctx.fillStyle = "#4a9ec4";
      rctx.fillRect(xOf(state.loop[0]), 0, 2, 28);
      rctx.fillRect(xOf(state.loop[1]), 0, 2, 28);
    }
    if (pins) paintRows(pins, pinnedLanes());
    paintRows(lanes, visibleLanes());
    const px = xOf(state.time);
    rctx.strokeStyle = "#ece6da";
    rctx.beginPath();
    rctx.moveTo(px, 0);
    rctx.lineTo(px, 28);
    rctx.stroke();
    drawOverview();
  }

  function drawOverview() {
    const canvas = $("overview");
    if (!canvas) return;
    const width = Math.max(120, canvas.clientWidth);
    canvas.width = width;
    canvas.height = 32;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#100e0c";
    ctx.fillRect(0, 0, width, 32);
    const dur = durationOf();
    if (state.samples && dur > 0) {
      ctx.strokeStyle = "#8a9a80";
      ctx.beginPath();
      for (let x = 0; x < width; x++) {
        const i0 = Math.floor((x / width) * state.samples.length);
        const i1 = Math.floor(((x + 1) / width) * state.samples.length);
        let mn = 1;
        let mx = -1;
        for (let i = i0; i < i1 && i < state.samples.length; i++) {
          const v = state.samples[i];
          if (v < mn) mn = v;
          if (v > mx) mx = v;
        }
        ctx.moveTo(x + 0.5, 16 - mx * 12);
        ctx.lineTo(x + 0.5, 16 - mn * 12);
      }
      ctx.stroke();
    }
    const laneWrap = state.tab === "music" ? $("music-stage") : $("lane-scroll");
    const viewHost = laneWrap && !laneWrap.hidden ? laneWrap : $("timeline");
    const label = state.tab === "music" ? 0 : LABEL_W;
    const viewW = (viewHost.clientWidth - label) / state.pxPerSec;
    const x0 = (state.scrollSec / dur) * width;
    const x1 = ((state.scrollSec + viewW) / dur) * width;
    ctx.fillStyle = "rgba(208,106,58,0.18)";
    ctx.fillRect(x0, 0, Math.max(4, x1 - x0), 32);
    ctx.strokeStyle = "#d06a3a";
    ctx.strokeRect(x0 + 0.5, 0.5, Math.max(4, x1 - x0) - 1, 31);
    if (state.loop && state.loopOn) {
      const lx0 = (state.loop[0] / dur) * width;
      const lx1 = (state.loop[1] / dur) * width;
      ctx.fillStyle = "rgba(74,158,196,0.28)";
      ctx.fillRect(lx0, 22, Math.max(2, lx1 - lx0), 10);
    }
    const px = (state.time / dur) * width;
    ctx.strokeStyle = "#ece6da";
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, 32);
    ctx.stroke();
  }

  function nearestEvent(t) {
    if (!state.view) return null;
    let best = null;
    let bestD = 0.08;
    (state.view.events || []).forEach((ev) => {
      const d = Math.abs((ev.t || 0) - t);
      if (d < bestD) {
        bestD = d;
        best = ev;
      }
    });
    return best;
  }

  function beatIndexAt(t) {
    const b = beats();
    if (!b.length) return 0;
    let idx = 0;
    for (let i = 0; i < b.length; i++) {
      if (b[i] <= t + 1e-4) idx = i;
      else break;
    }
    return idx;
  }

  function barStartIndex(idx) {
    const b = beats();
    const downs = state.amap && state.amap.downbeats ? state.amap.downbeats : [];
    if (!downs.length) return Math.floor(idx / 4) * 4;
    let start = 0;
    for (let i = 0; i < b.length; i++) {
      if (downs.some((d) => Math.abs(d - b[i]) < 0.02) && b[i] <= b[idx] + 1e-4) start = i;
    }
    return start;
  }

  function setLoopRange(a, b, enable) {
    const lo = Math.min(a, b);
    const hi = Math.max(a, b);
    if (hi - lo < 0.02) return;
    state.loop = [lo, hi];
    if (enable !== false) state.loopOn = true;
    const btn = $("btn-loop");
    if (btn) btn.textContent = state.loopOn ? "Loop on" : "Loop";
    draw();
  }

  function setLoopEdge(which) {
    const t = snapBeat(playheadTime());
    if (!state.loop) state.loop = [t, t + beatLen()];
    if (which === "in") state.loop[0] = t;
    else state.loop[1] = Math.max(t, state.loop[0] + 0.02);
    if (state.loop[1] <= state.loop[0]) state.loop[1] = state.loop[0] + beatLen();
    state.loopOn = true;
    $("btn-loop").textContent = "Loop on";
    draw();
  }

  function toggleLoop() {
    if (!state.loop) loopPreset("bar");
    else {
      state.loopOn = !state.loopOn;
      $("btn-loop").textContent = state.loopOn ? "Loop on" : "Loop";
      draw();
    }
  }

  function beatLen() {
    const b = beats();
    return b.length > 1 ? b[1] - b[0] : 0.5;
  }

  function snapBeat(t) {
    const b = beats();
    if (!b.length) return Math.max(0, t);
    let best = b[0];
    b.forEach((bt) => {
      if (Math.abs(bt - t) < Math.abs(best - t)) best = bt;
    });
    return best;
  }

  function loopPreset(kind) {
    const b = beats();
    const t = playheadTime();
    const idx = beatIndexAt(t);
    if (kind === "beat") {
      const start = b[idx] != null ? b[idx] : t;
      const end = b[idx + 1] != null ? b[idx + 1] : start + beatLen();
      setLoopRange(start, end);
      return;
    }
    if (kind === "bar" || kind === "2bars" || kind === "4bars") {
      const bars = kind === "bar" ? 1 : kind === "2bars" ? 2 : 4;
      const startIdx = barStartIndex(idx);
      const start = b[startIdx] != null ? b[startIdx] : t;
      let endIdx = startIdx;
      let seen = 0;
      const downs = new Set((state.amap.downbeats || []).map((d) => Number(d).toFixed(3)));
      for (let i = startIdx + 1; i < b.length; i++) {
        if (downs.size ? downs.has(Number(b[i]).toFixed(3)) : i % 4 === 0) {
          seen += 1;
          if (seen >= bars) {
            endIdx = i;
            break;
          }
        }
        endIdx = i;
      }
      const end = b[endIdx] != null ? b[endIdx] : start + beatLen() * 4 * bars;
      setLoopRange(start, end > start ? end : start + beatLen() * 4 * bars);
      return;
    }
    const sel = state.selected;
    if (!sel || !sel.item) return;
    if (sel.item.start != null) setLoopRange(sel.item.start, sel.item.end || sel.item.start + beatLen());
    else if (sel.item.t != null) {
      const i = beatIndexAt(sel.item.t);
      const start = b[i] != null ? b[i] : sel.item.t;
      const end = b[i + 1] != null ? b[i + 1] : start + beatLen();
      setLoopRange(start, end);
    }
  }

  function drawBeats(ctx, y, h, downsOnly) {
    const downList = (state.view && state.view.downbeats) || (state.amap && state.amap.downbeats) || [];
    const downs = new Set(downList.map((t) => Number(t).toFixed(3)));
    const bars = new Set(((state.view && state.view.bars) || []).map((t) => Number(t).toFixed(3)));
    const times = downsOnly ? downList : beats();
    times.forEach((t) => {
      if (!downsOnly && bars.has(Number(t).toFixed(3))) {
        ctx.fillStyle = "#ece6da";
        ctx.fillRect(xOf(t), y + 2, 2, h - 4);
        return;
      }
      const x = xOf(t);
      const down = downs.has(Number(t).toFixed(3));
      if (downsOnly && !down) return;
      ctx.fillStyle = down ? "#ece6da" : "#cfc6b4";
      ctx.fillRect(x, y + 4, down ? 2 : 1, h - 8);
    });
  }

  function drawDrumRow(ctx, y, h, kind) {
    const known = ["kick", "snare", "hat", "tom", "crash"];
    (state.view.events || []).forEach((ev) => {
      const typ = ev.type || "";
      if (kind === "other") {
        if (known.indexOf(typ) >= 0) return;
        if (layerOfType(typ) !== "drums") return;
      } else if (typ !== kind) return;
      const x = xOf(ev.t);
        const sel = isSel(ev.id);
      ctx.fillStyle = ev.flag === "miss" ? "#c45c4a" : eventColor(ev);
      ctx.fillRect(x - (sel ? 3 : 2), y + 6, sel ? 6 : 4, h - 12);
    });
  }

  function drawSections(ctx, y, h) {
    (state.view.sections || []).forEach((sec) => {
      const x = xOf(sec.start);
      const w = Math.max(2, (sec.end - sec.start) * state.pxPerSec);
      ctx.fillStyle = "#3d8b7a";
      ctx.globalAlpha = 0.35 + 0.2 * Number(sec.energy || 0.4);
      ctx.fillRect(x, y + 4, w, h - 8);
      ctx.globalAlpha = 1;
      ctx.fillStyle = "#ece6da";
      ctx.fillText((sec.label || "section") + " · " + (sec.energy_level || ""), x + 4, y + 16);
    });
  }

  function drawLyrics(ctx, y, h, words) {
    (state.view.lyrics || []).forEach((line) => {
      if (!words) {
        const x = xOf(line.start);
        const w = Math.max(4, ((line.end || line.start) - line.start) * state.pxPerSec);
        const sel = isSel(line.id);
        ctx.fillStyle = sel ? "#e0b85a" : "#d4a24a";
        ctx.fillRect(x, y + 6, w, h - 12);
        ctx.fillStyle = "#1a100c";
        ctx.fillText(line.text || "", x + 4, y + 18);
      } else {
        (line.words || []).forEach((w) => {
          const x = xOf(w.start);
          const ww = Math.max(3, ((w.end || w.start) - w.start) * state.pxPerSec);
          ctx.fillStyle = "#c4923a";
          ctx.fillRect(x, y + 6, ww, h - 12);
          ctx.fillStyle = "#1a100c";
          ctx.fillText(w.text || "", x + 2, y + 16);
        });
      }
    });
  }

  function eventColor(ev) {
    const t = ev.type || "";
    if (t === "kick") return "#d06a3a";
    if (t === "snare") return "#c45c6a";
    if (t === "hat") return "#7a9e6a";
    if (t.indexOf("chart") === 0) return "#8a7a4a";
    if (t === "fill_hit" || t === "burst") return "#c47a3a";
    if (t === "fill_release") return "#4a8aaa";
    if (t === "gap" || t === "gap_shot") return "#6a7a8a";
    if (t === "untranscribed_vocal" || t === "vocal_chop") return "#b07050";
    return "#cfc6b4";
  }

  function drawEvents(ctx, y, h, types, prefix) {
    (state.view.events || []).forEach((ev) => {
      const typ = ev.type || "";
      if (types && types.indexOf(typ) < 0) return;
      if (prefix && typ.indexOf(prefix) !== 0) return;
      const x = xOf(ev.t);
      ctx.fillStyle = ev.flag === "miss" ? "#c45c4a" : eventColor(ev);
        const sel = isSel(ev.id);
      ctx.fillRect(x - (sel ? 2 : 1), y + 5, sel ? 4 : 2, h - 10);
    });
  }

  function drawFills(ctx, y, h) {
    (state.amap.fills || []).forEach((fill) => {
      const x = xOf(fill.start);
      const w = Math.max(2, ((fill.end || fill.start) - fill.start) * state.pxPerSec);
      ctx.fillStyle = fill.kind === "burst" ? "#e08a4a" : "#c47a3a";
      ctx.globalAlpha = 0.45;
      ctx.fillRect(x, y + 5, w, h - 10);
      ctx.globalAlpha = 1;
    });
    drawEvents(ctx, y, h, ["fill_hit", "fill_release"]);
  }

  function drawMarks(ctx, y, h, items, color) {
    (items || []).forEach((m) => {
      const x = xOf(m.t);
      ctx.fillStyle = color;
      ctx.fillRect(x, y + 3, 2, h - 6);
      ctx.fillText(m.label || m.text || "", x + 4, y + 14);
    });
  }

  function drawShots(ctx, y, h) {
    (state.view.shots || []).forEach((shot) => {
      const x = xOf(shot.start);
      const w = Math.max(4, ((shot.end || shot.start) - shot.start) * state.pxPerSec);
      const active = state.time >= shot.start && state.time < (shot.end || shot.start);
      ctx.fillStyle = active ? "#8aaa5a" : "#5a7040";
      ctx.fillRect(x, y + 6, w, h - 12);
      ctx.fillStyle = "#141210";
      const label = (shot.id || "") + " " + (shot.intent || shot.layout || "");
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y + 6, w, h - 12);
      ctx.clip();
      let shown = label;
      if (ctx.measureText(shown).width > w - 8) {
        while (shown.length > 1 && ctx.measureText(shown + "…").width > w - 8) shown = shown.slice(0, -1);
        shown += "…";
      }
      ctx.fillText(shown, x + 4, y + 22);
      ctx.restore();
    });
  }

  function hitTest(x, y, rows) {
    rows = rows || visibleLanes();
    let top = 0;
    const t = tOf(x);
    for (const row of rows) {
      if (y >= top && y < top + row.h) {
        return pickInRow(row, t, x, y - top);
      }
      top += row.h;
    }
    return { kind: "seek", t };
  }

  function pickInRow(row, t, x, localY) {
    const tol = 6 / state.pxPerSec;
    if (row.id === "shots") {
      const shot = (state.view.shots || []).find((s) => t >= s.start && t <= (s.end || s.start));
      if (shot) return { kind: "shot", id: shot.id, item: shot };
    }
    if (row.id === "lyrics" || row.id === "words") {
      for (const line of state.view.lyrics || []) {
        if (row.id === "lyrics" && t >= line.start - tol && t <= (line.end || line.start) + tol) {
          const edge = Math.abs(t - line.start) < tol ? "start" : Math.abs(t - line.end) < tol ? "end" : "body";
          return { kind: "lyric_line", id: line.id, item: line, edge };
        }
        if (row.id === "words") {
          for (const w of line.words || []) {
            if (t >= w.start - tol && t <= (w.end || w.start) + tol) {
              const edge = Math.abs(t - w.start) < tol ? "start" : Math.abs(t - w.end) < tol ? "end" : "body";
              return { kind: "lyric_word", id: w.id, item: w, edge, line };
            }
          }
        }
      }
    }
    if (row.id === "sections") {
      const sec = (state.view.sections || []).find((s) => t >= s.start && t <= s.end);
      if (sec) return { kind: "section", id: sec.id, item: sec };
    }
    if (row.id === "beats" || row.id === "downbeats") {
      const times = row.id === "downbeats" ? ((state.view && state.view.downbeats) || []) : beats();
      const hit = times.find((bt) => Math.abs(bt - t) < tol);
      if (hit != null) return { kind: "beat", id: "beat:" + Number(hit).toFixed(3), item: { t: hit }, down: row.id === "downbeats" };
    }
    const types = {
      drums: ["kick", "snare", "hat", "crash", "tom", "hit"],
      fills: ["fill_hit", "burst", "fill_release"],
      gaps: ["gap", "gap_shot", "fill_release", "dropout"],
      chops: ["untranscribed_vocal", "vocal_chop"],
    };
    let pool = state.view.events || [];
    if (row.id.indexOf("drum:") === 0) {
      const kind = row.id.slice(5);
      const known = ["kick", "snare", "hat", "tom", "crash"];
      pool = pool.filter((e) => (kind === "other" ? known.indexOf(e.type) < 0 && layerOfType(e.type) === "drums" : e.type === kind));
    } else if (types[row.id]) pool = pool.filter((e) => types[row.id].indexOf(e.type) >= 0);
    if (row.id === "chart") pool = pool.filter((e) => String(e.type || "").indexOf("chart") === 0);
    if (["drums", "fills", "gaps", "chart", "chops"].indexOf(row.id) >= 0 || row.id.indexOf("drum:") === 0) {
      let best = null;
      let bestD = tol;
      pool.forEach((ev) => {
        const d = Math.abs(ev.t - t);
        if (d < bestD) {
          bestD = d;
          best = ev;
        }
      });
      if (best) return { kind: "event", id: best.id, item: best };
    }
    if (row.id === "bookmarks") {
      const m = (state.view.bookmarks || []).find((b) => Math.abs(b.t - t) < tol);
      if (m) return { kind: "bookmark", id: m.id, item: m };
    }
    if (row.id === "notes") {
      const m = (state.view.notes || []).find((b) => Math.abs(b.t - t) < tol);
      if (m) return { kind: "note", id: m.id, item: m };
    }
    if (row.id === "spectrum" || String(row.id).indexOf("spectrum:") === 0) {
      return { kind: "spectrum", t: t, track: row.track || "master", localY: localY, h: row.h };
    }
    return { kind: "seek", t };
  }

  function selectionList() {
    if (state.selection && state.selection.length) return state.selection;
    return state.selected ? [state.selected] : [];
  }

  function isSel(id) {
    return selectionList().some((s) => s.id === id);
  }

  function setSelection(items) {
    state.selection = items || [];
    state.selected = state.selection.length ? state.selection[state.selection.length - 1] : null;
  }

  function clearSelection() {
    state.selection = [];
    state.selected = null;
  }

  function markTime(item) {
    if (!item) return 0;
    if (item.t != null) return Number(item.t);
    return Number(item.start || 0);
  }

  function markEnd(item) {
    if (!item) return 0;
    if (item.end != null) return Number(item.end);
    return markTime(item);
  }

  function collectMarks(rows) {
    const out = [];
    (rows || visibleLanes()).forEach((row) => {
      if (row.id === "drums" || row.id.indexOf("drum:") === 0) {
        const kind = row.id.indexOf("drum:") === 0 ? row.id.slice(5) : "";
        const known = ["kick", "snare", "hat", "tom", "crash"];
        (state.view.events || []).forEach((ev) => {
          if (kind) {
            if (kind === "other") {
              if (known.indexOf(ev.type) >= 0 || layerOfType(ev.type) !== "drums") return;
            } else if (ev.type !== kind) return;
          } else if (["kick", "snare", "hat", "crash", "tom", "hit"].indexOf(ev.type) < 0) return;
          out.push({ kind: "event", id: ev.id, item: ev, row: row.id });
        });
      } else if (row.id === "fills") {
        (state.view.events || []).forEach((ev) => {
          if (ev.type === "fill_hit" || ev.type === "burst" || ev.type === "fill_release") out.push({ kind: "event", id: ev.id, item: ev, row: row.id });
        });
      } else if (row.id === "gaps") {
        (state.view.events || []).forEach((ev) => {
          if (["gap", "gap_shot", "fill_release", "dropout"].indexOf(ev.type) >= 0) out.push({ kind: "event", id: ev.id, item: ev, row: row.id });
        });
      } else if (row.id === "chart") {
        (state.view.events || []).forEach((ev) => {
          if (String(ev.type || "").indexOf("chart") === 0) out.push({ kind: "event", id: ev.id, item: ev, row: row.id });
        });
      } else if (row.id === "chops") {
        (state.view.events || []).forEach((ev) => {
          if (ev.type === "vocal_chop" || ev.type === "untranscribed_vocal") out.push({ kind: "event", id: ev.id, item: ev, row: row.id });
        });
      } else if (row.id === "sections") {
        (state.view.sections || []).forEach((sec) => out.push({ kind: "section", id: sec.id, item: sec, row: row.id }));
      } else if (row.id === "lyrics") {
        (state.view.lyrics || []).forEach((line) => out.push({ kind: "lyric_line", id: line.id, item: line, row: row.id }));
      } else if (row.id === "words") {
        (state.view.lyrics || []).forEach((line) => {
          (line.words || []).forEach((w) => out.push({ kind: "lyric_word", id: w.id, item: w, row: row.id }));
        });
      } else if (row.id === "bookmarks") {
        (state.view.bookmarks || []).forEach((m) => out.push({ kind: "bookmark", id: m.id, item: m, row: row.id }));
      } else if (row.id === "notes") {
        (state.view.notes || []).forEach((m) => out.push({ kind: "note", id: m.id, item: m, row: row.id }));
      } else if (row.id === "shots") {
        (state.view.shots || []).forEach((s) => out.push({ kind: "shot", id: s.id, item: s, row: row.id }));
      } else if (row.id === "beats" || row.id === "downbeats") {
        const times = row.id === "downbeats" ? ((state.view && state.view.downbeats) || []) : beats();
        times.forEach((t) => out.push({ kind: "beat", id: "beat:" + Number(t).toFixed(3), item: { t }, row: row.id, down: row.id === "downbeats" }));
      }
    });
    return out;
  }

  function marksInMarquee(x0, y0, x1, y1) {
    const left = Math.min(x0, x1);
    const right = Math.max(x0, x1);
    const top = Math.min(y0, y1);
    const bot = Math.max(y0, y1);
    const t0 = tOf(left);
    const t1 = tOf(right);
    const rows = visibleLanes();
    const hitRows = [];
    let y = 0;
    rows.forEach((row) => {
      if (y < bot && y + row.h > top) hitRows.push(row);
      y += row.h;
    });
    const seen = new Set();
    return collectMarks(hitRows).filter((m) => {
      if (seen.has(m.id)) return false;
      const a = markTime(m.item);
      const b = markEnd(m.item);
      if (b < t0 || a > t1) return false;
      seen.add(m.id);
      return true;
    });
  }

  function selectAllActive() {
    if (state.tab === "music" && window.EditorMania && window.EditorMania.selectAll) {
      window.EditorMania.selectAll();
      return;
    }
    let marks = collectMarks(visibleLanes());
    if (state.loopOn && state.loop) {
      marks = marks.filter((m) => markEnd(m.item) >= state.loop[0] && markTime(m.item) <= state.loop[1]);
    }
    setSelection(marks);
    renderInspector();
    draw();
    renderShotList();
    refreshCount(marks.length + " selected");
  }

  function refreshSelectionItems() {
    state.selection = selectionList().map((s) => findSelected(s.kind, s.id)).filter(Boolean);
    state.selected = state.selection.length ? state.selection[state.selection.length - 1] : null;
  }

  function bulkModify(key, value) {
    const items = selectionList();
    if (!items.length) return;
    pushUndo();
    items.forEach((sel) => {
      if (sel.kind === "event") {
        state.edits.ops.push({ op: "modify", kind: "event", id: sel.id, fields: { [key]: value }, base: { [key]: sel.item[key] } });
      } else if (sel.kind === "shot") {
        state.edits.storyboard_ops.push({ op: "modify", id: sel.id, fields: { [key]: value }, base: { [key]: sel.item[key] } });
      } else if (sel.kind === "lyric_line" || sel.kind === "lyric_word" || sel.kind === "section") {
        state.edits.ops.push({ op: "modify", kind: sel.kind, id: sel.id, fields: { [key]: value }, base: { [key]: sel.item[key] } });
      }
    });
    markDirty();
    applyView();
    refreshSelectionItems();
    draw();
    renderInspector();
    renderShotList();
    refreshCount("Edited " + items.length);
  }

  function shiftSelection(delta, snap) {
    const items = selectionList();
    if (!items.length) return;
    pushUndo();
    items.forEach((sel) => {
      if (sel.item.t != null) {
        let t = Math.max(0, Number(sel.item.t) + delta);
        if (snap) t = snapTime(t);
        if (sel.kind === "event") state.edits.ops.push({ op: "modify", kind: "event", id: sel.id, fields: { t }, base: { t: sel.item.t } });
        else if (sel.kind === "bookmark") {
          const m = state.edits.bookmarks.find((b) => b.id === sel.id);
          if (m) m.t = t;
        } else if (sel.kind === "note") {
          const m = state.edits.notes.find((b) => b.id === sel.id);
          if (m) m.t = t;
        }
      } else if (sel.item.start != null) {
        const dur = markEnd(sel.item) - markTime(sel.item);
        let start = Math.max(0, Number(sel.item.start) + delta);
        if (snap) start = snapTime(start);
        const fields = { start, end: start + dur };
        if (sel.kind === "shot") state.edits.storyboard_ops.push({ op: "modify", id: sel.id, fields, base: { start: sel.item.start, end: sel.item.end } });
        else state.edits.ops.push({ op: "modify", kind: sel.kind, id: sel.id, fields, base: { start: sel.item.start, end: sel.item.end } });
      }
    });
    markDirty();
    applyView();
    refreshSelectionItems();
    draw();
    renderInspector();
    refreshCount("Moved " + items.length);
  }

  function clipboardPayload(items) {
    const chart = window.EditorMania && window.EditorMania.active ? window.EditorMania.active() : null;
    return {
      kind: "editor-clipboard",
      chart_id: chart ? chart.id : "",
      keys: chart ? chart.keys : 0,
      lanes: chart ? chart.lanes || [] : [],
      items: items.map((s) => ({ kind: s.kind, chart: s.chart || "", item: clone(s.item) })),
    };
  }

  function writeSystemClipboard(payload) {
    const text = JSON.stringify(payload);
    try {
      sessionStorage.setItem("editor-clipboard", text);
    } catch (err) {
      /* session storage may be blocked */
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).catch(() => {});
    }
  }

  function readSystemClipboard() {
    try {
      const raw = sessionStorage.getItem("editor-clipboard");
      if (raw) return JSON.parse(raw);
    } catch (err) {
      /* ignore */
    }
    return null;
  }

  function copySelection(cut) {
    const items = selectionList();
    if (!items.length) return;
    state.clipboard = clipboardPayload(items);
    writeSystemClipboard(state.clipboard);
    if (cut) deleteSelected();
    else refreshCount("Copied " + items.length);
  }

  function pasteSelection(laneShift, duplicate) {
    const payload = state.clipboard || readSystemClipboard();
    if (!payload || !payload.items || !payload.items.length) return;
    state.clipboard = payload;
    pushUndo();
    const origin = Math.min.apply(null, payload.items.map((c) => markTime(c.item)));
    let dest = snapTime(playheadTime());
    if (duplicate) {
      const end = Math.max.apply(null, payload.items.map((c) => markEnd(c.item)));
      dest = snapTime(end);
    }
    const delta = dest - origin;
    const target = window.EditorMania && window.EditorMania.active ? window.EditorMania.active() : null;
    if (target && payload.keys && payload.keys !== target.keys) {
      refreshCount("Key counts differ: " + payload.keys + " to " + target.keys);
    }
    const shift = Number(laneShift || 0);
    const added = [];
    payload.items.forEach((c) => {
      const data = clone(c.item);
      if (c.kind === "chart_note" && target) {
        const id = uid("cn");
        const from = { lanes: payload.lanes || [], keys: payload.keys || target.keys };
        let lane = window.EditorCharts ? window.EditorCharts.mapLane(data, from, target) : data.lane || 0;
        lane = Math.max(0, Math.min(target.keys - 1, lane + shift));
        const dur = data.end != null ? Number(data.end) - Number(data.t) : null;
        data.id = id;
        data.t = Math.max(0, Number(data.t) + delta);
        data.lane = lane;
        data.end = dur == null ? null : data.t + dur;
        data.source = "human";
        state.edits.chart_ops = state.edits.chart_ops || [];
        state.edits.chart_ops.push({ op: "add", chart: target.id, id: id, data: data });
        added.push({ kind: "chart_note", id: id, chart: target.id });
      } else if (c.kind === "event") {
        const id = uid("usr");
        data.id = id;
        data.t = Math.max(0, Number(data.t) + delta);
        data.source = "human";
        state.edits.ops.push({ op: "add", kind: "event", id, data });
        added.push({ kind: "event", id });
      } else if (c.kind === "bookmark") {
        const item = { id: uid("bm"), t: Math.max(0, Number(data.t) + delta), label: data.label || "mark" };
        state.edits.bookmarks.push(item);
        added.push({ kind: "bookmark", id: item.id });
      } else if (c.kind === "note") {
        const item = { id: uid("nt"), t: Math.max(0, Number(data.t) + delta), text: data.text || "note" };
        state.edits.notes.push(item);
        added.push({ kind: "note", id: item.id });
      } else if (c.kind === "beat") {
        state.edits.beat_ops = state.edits.beat_ops || [];
        const t = Math.max(0, Number(data.t) + delta);
        state.edits.beat_ops.push({ op: "add", kind: c.item.down ? "downbeat" : "beat", t: t });
        added.push({ kind: "beat", id: "beat:" + t.toFixed(3) });
      } else if (c.kind === "section" || c.kind === "lyric_line") {
        const id = uid(c.kind === "section" ? "sec" : "ly");
        const dur = markEnd(data) - markTime(data);
        data.id = id;
        data.start = Math.max(0, Number(data.start) + delta);
        data.end = data.start + dur;
        state.edits.ops.push({ op: "add", kind: c.kind, id: id, data: data });
        added.push({ kind: c.kind, id: id });
      } else if (c.kind === "lyric_word") {
        const id = uid("wd");
        const dur = markEnd(data) - markTime(data);
        data.id = id;
        data.start = Math.max(0, Number(data.start) + delta);
        data.end = data.start + dur;
        state.edits.ops.push({ op: "add", kind: "lyric_word", id: id, data: data });
        added.push({ kind: "lyric_word", id: id });
      } else if (c.kind === "shot") {
        const id = uid("shot");
        const dur = markEnd(data) - markTime(data);
        data.id = id;
        data.start = Math.max(0, Number(data.start) + delta);
        data.end = data.start + dur;
        state.edits.storyboard_ops.push({ op: "add", id, data });
        added.push({ kind: "shot", id });
      }
    });
    markDirty();
    applyView();
    if (window.EditorMania) window.EditorMania.refresh();
    setSelection(added.map((a) => findSelected(a.kind, a.id) || a).filter((a) => a && a.id));
    draw();
    renderInspector();
    renderShotList();
    refreshCount("Pasted " + added.length);
  }

  function quantizeSelection() {
    const items = selectionList();
    if (!items.length) return;
    pushUndo();
    items.forEach((sel) => {
      if (sel.kind === "chart_note") {
        const t = snapTime(sel.item.t);
        state.edits.chart_ops = state.edits.chart_ops || [];
        state.edits.chart_ops.push({ op: "modify", chart: sel.chart, id: sel.id, fields: { t } });
      } else if (sel.item.t != null && sel.kind === "event") {
        const t = snapTime(sel.item.t);
        state.edits.ops.push({ op: "modify", kind: "event", id: sel.id, fields: { t }, base: { t: sel.item.t } });
      } else if (sel.item.start != null) {
        const dur = markEnd(sel.item) - markTime(sel.item);
        const start = snapTime(sel.item.start);
        const fields = { start, end: start + dur };
        if (sel.kind === "shot") state.edits.storyboard_ops.push({ op: "modify", id: sel.id, fields, base: { start: sel.item.start } });
        else state.edits.ops.push({ op: "modify", kind: sel.kind, id: sel.id, fields, base: { start: sel.item.start } });
      }
    });
    markDirty();
    applyView();
    if (window.EditorMania) window.EditorMania.refresh();
    refreshSelectionItems();
    draw();
    renderInspector();
    refreshCount("Quantized " + items.length);
  }

  function mixedValue(items, key) {
    const first = items[0].item[key];
    return items.every((s) => String(s.item[key]) === String(first)) ? first : "";
  }

  function renderBulkInspector(form, items) {
    $("inspect-title").textContent = items.length + " selected";
    const events = items.filter((s) => s.kind === "event");
    if (events.length === items.length) {
      const layer = layerOfType(events[0].item.type);
      const sameLayer = events.every((s) => layerOfType(s.item.type) === layer);
      const types = sameLayer ? (LAYER_TYPES[layer] || []) : [];
      if (types.length) {
        form.appendChild(selectField("Type", mixedValue(events, "type") || "", types.concat(mixedValue(events, "type") ? [] : [""]), (value) => {
          if (value) bulkModify("type", value);
        }));
      }
      form.appendChild(selectField("Tier", mixedValue(events, "tier") === "" ? "" : String(mixedValue(events, "tier")), ["", "0", "1", "2", "3", "4"], (value) => {
        if (value !== "") bulkModify("tier", Number(value));
      }));
      const stems = sameLayer ? (LAYER_STEMS[layer] || ["mix"]) : ["drums", "vocals", "mix", "chart"];
      form.appendChild(selectField("Stem", mixedValue(events, "stem") || "", stems.concat([""]), (value) => {
        if (value) bulkModify("stem", value);
      }));
      const miss = document.createElement("button");
      miss.type = "button";
      miss.textContent = "Mark miss";
      miss.addEventListener("click", () => flagSelection("miss"));
      const fp = document.createElement("button");
      fp.type = "button";
      fp.textContent = "False positive";
      fp.addEventListener("click", () => flagSelection("false_positive"));
      form.appendChild(miss);
      form.appendChild(fp);
    }
    const note = document.createElement("p");
    note.className = "muted";
    note.textContent = "Mixed values stay blank until you choose one.";
    form.appendChild(note);
  }

  function flagSelection(flag) {
    const items = selectionList().filter((s) => s.kind === "event");
    if (!items.length) return;
    pushUndo();
    items.forEach((s) => state.edits.ops.push({ op: "flag", kind: "event", id: s.id, flag }));
    markDirty();
    applyView();
    refreshSelectionItems();
    draw();
    renderInspector();
    refreshCount(flag === "miss" ? "Marked miss" : "Marked false positive");
  }

  function renderInspector() {
    const form = $("inspect-form");
    form.innerHTML = "";
    if (state.tab === "music" && window.EditorMania && window.EditorMania.renderInspector) {
      const handled = window.EditorMania.renderInspector(form, $("inspect-title"));
      if (handled) {
        updateShotNow();
        return;
      }
    }
    const many = selectionList();
    if (many.length > 1) {
      renderBulkInspector(form, many);
      updateShotNow();
      return;
    }
    const sel = state.selected;
    if (!sel || !sel.item) {
      $("inspect-title").textContent = state.tab === "scene" ? "Scene overview" : "Project";
      form.appendChild(emptyInspector());
      updateShotNow();
      return;
    }
    $("inspect-title").textContent = sel.kind + " · " + sel.id;
    const item = sel.item;
    const fields = [];
    if (sel.kind === "event") {
      fields.push(["t", "Time", item.t]);
    } else if (sel.kind === "beat") {
      fields.push(["t", "Time", item.t]);
    } else if (sel.kind === "lyric_line" || sel.kind === "lyric_word") {
      fields.push(["start", "Start", item.start], ["end", "End", item.end], ["text", "Text", item.text || ""]);
    } else if (sel.kind === "section") {
      fields.push(["start", "Start", item.start], ["end", "End", item.end]);
    } else if (sel.kind === "shot") {
      renderShotInspector(form, sel);
      updateShotNow();
      return;
    } else if (sel.kind === "bookmark" || sel.kind === "note") {
      fields.push(["t", "Time", item.t], ["label", "Label", item.label || item.text || ""]);
    }
    fields.forEach(([key, label, value]) => {
      const lab = document.createElement("label");
      lab.textContent = label;
      const input = document.createElement(key === "intent" || key === "camera" || key === "effects" || key === "text" ? "textarea" : "input");
      input.value = value;
      input.dataset.key = key;
      input.addEventListener("change", () => commitField(sel, key, input.value));
      lab.appendChild(input);
      form.appendChild(lab);
    });
    if (sel.kind === "event") {
      const layer = layerOfType(item.type);
      form.appendChild(selectField("Type", item.type, LAYER_TYPES[layer] || [item.type], (value) => commitField(sel, "type", value)));
      form.appendChild(selectField("Tier", String(item.tier == null ? 2 : item.tier), ["0", "1", "2", "3", "4"], (value) => commitField(sel, "tier", value)));
      const stems = LAYER_STEMS[layer] || ["mix"];
      form.appendChild(selectField("Stem", item.stem || stems[0], stems, (value) => commitField(sel, "stem", value)));
      const move = document.createElement("label");
      move.textContent = "Move to layer";
      const moveSel = document.createElement("select");
      moveSel.dataset.testid = "move-layer";
      ["drums", "fills", "gaps", "chart", "chops"].forEach((name) => {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        if (name === layer) opt.selected = true;
        moveSel.appendChild(opt);
      });
      const moveBtn = document.createElement("button");
      moveBtn.type = "button";
      moveBtn.textContent = "Move";
      moveBtn.addEventListener("click", () => moveEventToLayer(sel, moveSel.value));
      move.appendChild(moveSel);
      form.appendChild(move);
      form.appendChild(moveBtn);
    }
    if (sel.kind === "section") {
      form.appendChild(selectField("Label", item.label || "verse", ["intro", "verse", "pre-chorus", "chorus", "build-up", "drop", "bridge", "breakdown", "outro"], (value) => commitField(sel, "label", value)));
      form.appendChild(selectField("Energy", item.energy_level || "mid", ["calm", "mid", "peak"], (value) => commitField(sel, "energy_level", value)));
    }
    if (sel.kind === "event") {
      const row = document.createElement("div");
      row.className = "stack";
      const miss = document.createElement("button");
      miss.type = "button";
      miss.textContent = "Mark miss";
      miss.addEventListener("click", () => flagSelected("miss"));
      const fp = document.createElement("button");
      fp.type = "button";
      fp.textContent = "False positive";
      fp.addEventListener("click", () => flagSelected("false_positive"));
      row.appendChild(miss);
      row.appendChild(fp);
      form.appendChild(row);
    }
    if (sel.kind === "shot") {
      const lab = document.createElement("label");
      lab.textContent = "Note for builder";
      const ta = document.createElement("textarea");
      const existing = (state.edits.scene_notes || []).find((n) => n.shot_id === sel.id);
      ta.value = existing ? existing.text : "";
      ta.addEventListener("change", () => {
        pushUndo();
        state.edits.scene_notes = (state.edits.scene_notes || []).filter((n) => n.shot_id !== sel.id);
        if (ta.value.trim()) {
          state.edits.scene_notes.push({
            id: uid("sn"),
            shot_id: sel.id,
            t: item.start,
            text: ta.value.trim(),
          });
        }
        markDirty();
        applyView();
      });
      lab.appendChild(ta);
      form.appendChild(lab);
    }
    updateShotNow();
  }

  function emptyInspector() {
    const wrap = document.createElement("div");
    wrap.className = "empty-inspect";
    const viewStart = state.scrollSec;
    const viewEnd = state.scrollSec + Math.max(0.1, ($("lane-scroll").clientWidth - LABEL_W) / state.pxPerSec);
    const events = ((state.view && state.view.events) || []).filter((e) => e.t >= viewStart && e.t <= viewEnd);
    const byType = {};
    const byTier = { 0: 0, 1: 0, 2: 0, 3: 0, 4: 0 };
    events.forEach((e) => {
      byType[e.type || "event"] = (byType[e.type || "event"] || 0) + 1;
      const tier = Number(e.tier || 0);
      byTier[tier] = (byTier[tier] || 0) + 1;
    });
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "View " + fmt(viewStart) + " – " + fmt(viewEnd) + " · " + events.length + " events";
    wrap.appendChild(p);
    const table = document.createElement("table");
    table.className = "stat-table";
    Object.keys(byType).sort().forEach((typ) => {
      const tr = document.createElement("tr");
      tr.innerHTML = "<td></td><td></td>";
      tr.children[0].textContent = typ;
      tr.children[1].textContent = String(byType[typ]);
      table.appendChild(tr);
    });
    [0, 1, 2, 3, 4].forEach((tier) => {
      const tr = document.createElement("tr");
      tr.innerHTML = "<td></td><td></td>";
      tr.children[0].textContent = "T" + tier;
      tr.children[1].textContent = String(byTier[tier] || 0);
      table.appendChild(tr);
    });
    wrap.appendChild(table);
    const hints = document.createElement("p");
    hints.className = "hint";
    hints.textContent = "Space play. Click spectrum to add a snapped event. Ctrl+B bookmark. ? shortcuts.";
    wrap.appendChild(hints);
    return wrap;
  }

  function asObj(v, fallback) {
    if (v && typeof v === "object" && !Array.isArray(v)) return Object.assign({}, v);
    return Object.assign({}, fallback);
  }

  function asList(v) {
    if (Array.isArray(v)) return v.slice();
    if (!v) return [];
    return [String(v)];
  }

  function renderShotInspector(form, sel) {
    const item = sel.item;
    [["start", "Start", item.start], ["end", "End", item.end], ["intent", "Intent", item.intent || ""], ["lyric", "Lyric", item.lyric || ""], ["layout", "Layout", item.layout || ""], ["text", "Text", item.text || ""]].forEach(([key, label, value]) => {
      const lab = document.createElement("label");
      lab.textContent = label;
      const input = document.createElement(key === "intent" || key === "text" ? "textarea" : "input");
      input.value = value;
      input.addEventListener("change", () => commitField(sel, key, input.value));
      lab.appendChild(input);
      form.appendChild(lab);
    });
    const cam = asObj(item.camera, { move: "hold", easing: "linear", framing: "wide" });
    [["move", ["hold", "drift", "push", "pull", "pan", "orbit", "hit"]], ["easing", ["linear", "ease-out", "ease-in-out"]], ["framing", ["wide", "medium", "close"]]].forEach(([key, opts]) => {
      const lab = document.createElement("label");
      lab.textContent = "Camera " + key;
      const selEl = document.createElement("select");
      opts.forEach((o) => {
        const opt = document.createElement("option");
        opt.value = o;
        opt.textContent = o;
        if (String(cam[key] || "") === o) opt.selected = true;
        selEl.appendChild(opt);
      });
      selEl.addEventListener("change", () => {
        const next = asObj(sel.item.camera, cam);
        next[key] = selEl.value;
        commitField(sel, "camera", JSON.stringify(next));
      });
      lab.appendChild(selEl);
      form.appendChild(lab);
    });
    const trans = asObj(item.transition, { in: "cut", out: "cut" });
    [["in", "Transition in"], ["out", "Transition out"]].forEach(([key, label]) => {
      const lab = document.createElement("label");
      lab.textContent = label;
      const selEl = document.createElement("select");
      ["cut", "fade", "dissolve", "wipe"].forEach((o) => {
        const opt = document.createElement("option");
        opt.value = o;
        opt.textContent = o;
        if (String(trans[key] || "cut") === o) opt.selected = true;
        selEl.appendChild(opt);
      });
      selEl.addEventListener("change", () => {
        const next = asObj(sel.item.transition, trans);
        next[key] = selEl.value;
        commitField(sel, "transition", JSON.stringify(next));
      });
      lab.appendChild(selEl);
      form.appendChild(lab);
    });
    form.appendChild(chipEditor(sel, "effects", asList(item.effects)));
    form.appendChild(chipEditor(sel, "assets", asList(item.assets)));
    const rawLab = document.createElement("label");
    rawLab.className = "check";
    const raw = document.createElement("input");
    raw.type = "checkbox";
    raw.checked = state.rawJson;
    raw.addEventListener("change", () => {
      state.rawJson = raw.checked;
      renderInspector();
    });
    rawLab.appendChild(raw);
    rawLab.appendChild(document.createTextNode(" Raw JSON"));
    form.appendChild(rawLab);
    if (state.rawJson) {
      ["camera", "effects", "transition", "assets"].forEach((key) => {
        const lab = document.createElement("label");
        lab.textContent = key + " JSON";
        const ta = document.createElement("textarea");
        ta.value = JSON.stringify(item[key] == null ? (key === "effects" || key === "assets" ? [] : {}) : item[key]);
        ta.addEventListener("change", () => commitField(sel, key, ta.value));
        lab.appendChild(ta);
        form.appendChild(lab);
      });
    }
    const lab = document.createElement("label");
    lab.textContent = "Note for builder";
    const ta = document.createElement("textarea");
    const existing = (state.edits.scene_notes || []).find((n) => n.shot_id === sel.id);
    ta.value = existing ? existing.text : "";
    ta.addEventListener("change", () => {
      pushUndo();
      state.edits.scene_notes = (state.edits.scene_notes || []).filter((n) => n.shot_id !== sel.id);
      if (ta.value.trim()) {
        state.edits.scene_notes.push({ id: uid("sn"), shot_id: sel.id, t: item.start, text: ta.value.trim() });
      }
      markDirty();
      applyView();
    });
    lab.appendChild(ta);
    form.appendChild(lab);
  }

  function chipEditor(sel, key, values) {
    const wrap = document.createElement("div");
    const title = document.createElement("div");
    title.className = "muted";
    title.textContent = key;
    wrap.appendChild(title);
    const row = document.createElement("div");
    row.className = "chip-row";
    values.forEach((val, idx) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.appendChild(document.createTextNode(String(val)));
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Remove";
      btn.addEventListener("click", () => {
        const next = asList(sel.item[key]).filter((_, i) => i !== idx);
        commitField(sel, key, JSON.stringify(next));
      });
      chip.appendChild(btn);
      row.appendChild(chip);
    });
    wrap.appendChild(row);
    const add = document.createElement("input");
    add.type = "text";
    add.placeholder = "Add " + key.slice(0, -1);
    add.addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      e.preventDefault();
      const text = add.value.trim();
      if (!text) return;
      const next = asList(sel.item[key]);
      next.push(text);
      commitField(sel, key, JSON.stringify(next));
    });
    wrap.appendChild(add);
    return wrap;
  }

  function parseValue(key, raw) {
    if (["t", "start", "end", "tier"].indexOf(key) >= 0) return Number(raw);
    if (["camera", "effects", "assets", "transition"].indexOf(key) >= 0) {
      try {
        return JSON.parse(raw);
      } catch (err) {
        return raw;
      }
    }
    return raw;
  }

  function commitField(sel, key, raw) {
    pushUndo();
    const value = parseValue(key, raw);
    if (sel.kind === "event") {
      state.edits.ops.push({
        op: "modify",
        kind: "event",
        id: sel.id,
        fields: { [key]: value },
        base: { [key]: sel.item[key] },
      });
    } else if (sel.kind === "lyric_line" || sel.kind === "lyric_word" || sel.kind === "section") {
      state.edits.ops.push({
        op: "modify",
        kind: sel.kind,
        id: sel.id,
        fields: { [key]: value },
        base: { [key]: sel.item[key] },
      });
    } else if (sel.kind === "shot") {
      state.edits.storyboard_ops.push({
        op: "modify",
        id: sel.id,
        fields: { [key]: value },
        base: { [key]: sel.item[key] },
      });
    } else if (sel.kind === "bookmark") {
      const m = state.edits.bookmarks.find((b) => b.id === sel.id);
      if (m) m[key === "label" ? "label" : key] = value;
    } else if (sel.kind === "note") {
      const m = state.edits.notes.find((b) => b.id === sel.id);
      if (m) {
        if (key === "label") m.text = value;
        else m[key] = value;
      }
    }
    markDirty();
    applyView();
    if (sel.kind === "event" && key === "type") revealLaneForType(String(value));
    refreshCount("Edited");
    const next = findSelected(sel.kind, sel.id);
    state.selected = next;
    draw();
    renderInspector();
    renderShotList();
  }

  function revealLaneForType(typ) {
    if (["kick", "snare", "hat", "crash", "tom"].indexOf(typ) >= 0) state.filters.drums = true;
    else if (typ === "fill_hit" || typ === "fill_release" || typ === "burst") state.filters.fills = true;
    else if (typ === "gap" || typ === "gap_shot" || typ === "dropout") state.filters.gaps = true;
    else if (String(typ).indexOf("chart") === 0) state.filters.chart = true;
    else if (typ === "untranscribed_vocal" || typ === "vocal_chop") state.filters.chops = true;
    else if (typ === "lyric") state.filters.lyrics = true;
    else if (typ === "section" || typ === "drop") state.filters.sections = true;
    fillFilters();
  }

  function findSelected(kind, id) {
    if (!state.view) return null;
    if (kind === "event") {
      const item = state.view.events.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    if (kind === "shot") {
      const item = state.view.shots.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    if (kind === "lyric_line") {
      const item = state.view.lyrics.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    if (kind === "lyric_word") {
      for (const line of state.view.lyrics || []) {
        const item = (line.words || []).find((w) => w.id === id);
        if (item) return { kind, id, item };
      }
      return null;
    }
    if (kind === "beat") {
      const t = Number(String(id).replace("beat:", ""));
      return { kind, id, item: { t } };
    }
    if (kind === "chart_note") {
      const charts = state.charts || [];
      for (const chart of charts) {
        const item = (chart.notes || []).find((n) => n.id === id);
        if (item) return { kind, id, item, chart: chart.id };
      }
      return null;
    }
    if (kind === "section") {
      const item = state.view.sections.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    if (kind === "bookmark") {
      const item = state.view.bookmarks.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    if (kind === "note") {
      const item = state.view.notes.find((e) => e.id === id);
      return item ? { kind, id, item } : null;
    }
    return state.selected;
  }

  function flagSelected(flag) {
    if (!state.selected || state.selected.kind !== "event") return;
    pushUndo();
    state.edits.ops.push({ op: "flag", kind: "event", id: state.selected.id, flag });
    markDirty();
    applyView();
    draw();
    setStatus(flag === "miss" ? "Marked miss" : "Marked false positive");
  }

  function playheadTime() {
    if (state.playing && audio && !audio.paused) return audio.currentTime || state.time || 0;
    return state.time || 0;
  }

  function selectField(label, value, options, onChange) {
    const lab = document.createElement("label");
    lab.textContent = label;
    const sel = document.createElement("select");
    options.forEach((opt) => {
      const o = document.createElement("option");
      o.value = opt;
      o.textContent = opt;
      if (String(opt) === String(value)) o.selected = true;
      sel.appendChild(o);
    });
    sel.addEventListener("change", () => onChange(sel.value));
    lab.appendChild(sel);
    return lab;
  }

  function moveEventToLayer(sel, layer) {
    const types = LAYER_TYPES[layer];
    if (!types || !sel || sel.kind !== "event") return;
    const next = types[0];
    const def = TYPE_DEFAULTS[next] || { stem: "mix", tier: 2 };
    commitField(sel, "type", next);
    const again = findSelected("event", sel.id);
    if (again) {
      commitField(again, "stem", def.stem);
      const third = findSelected("event", sel.id);
      if (third) commitField(third, "tier", String(def.tier));
    }
    setLayerTab(layer);
  }

  function addEvent(atTime, typ) {
    if (!state.amap) return;
    pushUndo();
    const raw = typeof atTime === "number" && isFinite(atTime) ? atTime : playheadTime();
    const t = snapTime(raw);
    const type = typ || state.paletteType || "kick";
    const def = TYPE_DEFAULTS[type] || { stem: "drums", tier: 2 };
    const id = uid("usr");
    state.edits.ops.push({
      op: "add",
      kind: "event",
      id,
      data: { id, t, type, stem: def.stem, strength: 0.8, tier: def.tier, source: "human" },
    });
    markDirty();
    applyView();
    state.selected = findSelected("event", id);
    const layer = layerOfType(type);
    if (state.tab === "music" && state.layerTab !== "all" && state.layerTab !== layer) setLayerTab(layer);
    draw();
    renderInspector();
    refreshCount("Added " + type);
  }

  function addBookmark() {
    pushUndo();
    const item = { id: uid("bm"), t: snapTime(playheadTime()), label: "mark" };
    state.edits.bookmarks.push(item);
    markDirty();
    applyView();
    draw();
  }

  function addNote() {
    pushUndo();
    const item = { id: uid("nt"), t: snapTime(playheadTime()), text: "note" };
    state.edits.notes.push(item);
    markDirty();
    applyView();
    draw();
  }

  function addShot() {
    pushUndo();
    const id = uid("shot");
    const start = snapTime(playheadTime());
    state.edits.storyboard_ops.push({
      op: "add",
      id,
      data: {
        id,
        start,
        end: start + 2,
        trigger_event_ids: [],
        intent: "",
        lyric: "",
        layout: "",
        camera: { move: "hold", easing: "linear", framing: "wide" },
        effects: [],
        transition: { in: "cut", out: "cut" },
        assets: [],
        text: "",
      },
    });
    markDirty();
    applyView();
    state.selected = findSelected("shot", id);
    draw();
    renderInspector();
  }

  function deleteSelected() {
    const items = selectionList();
    if (!items.length) return;
    pushUndo();
    items.forEach((sel) => {
      if (sel.kind === "event") state.edits.ops.push({ op: "remove", kind: "event", id: sel.id });
      else if (sel.kind === "shot") state.edits.storyboard_ops.push({ op: "remove", id: sel.id });
      else if (sel.kind === "bookmark") state.edits.bookmarks = state.edits.bookmarks.filter((b) => b.id !== sel.id);
      else if (sel.kind === "note") state.edits.notes = state.edits.notes.filter((b) => b.id !== sel.id);
      else if (sel.kind === "section") state.edits.ops.push({ op: "remove", kind: "section", id: sel.id });
      else if (sel.kind === "lyric_line") state.edits.ops.push({ op: "remove", kind: "lyric_line", id: sel.id });
      else if (sel.kind === "beat") {
        state.edits.beat_ops = state.edits.beat_ops || [];
        state.edits.beat_ops.push({ op: "remove", kind: sel.down ? "downbeat" : "beat", t: sel.item.t });
      } else if (sel.kind === "chart_note") {
        state.edits.chart_ops = state.edits.chart_ops || [];
        state.edits.chart_ops.push({ op: "remove", chart: sel.chart, id: sel.id });
      } else if (sel.kind === "chart") {
        state.edits.chart_ops = state.edits.chart_ops || [];
        state.edits.chart_ops.push({ op: "remove_chart", id: sel.id, chart: sel.id });
      }
    });
    clearSelection();
    markDirty();
    applyView();
    if (window.EditorMania) window.EditorMania.refresh();
    draw();
    renderInspector();
    refreshCount("Deleted");
  }

  function nudge(dir) {
    const items = selectionList();
    if (!items.length) return;
    const b = beats();
    const beat = b.length > 1 ? b[1] - b[0] : 0.5;
    const step = beat / (state.snap || 4);
    if (items.length === 1) {
      const sel = items[0];
      if (sel.kind === "event") commitField(sel, "t", String(Math.max(0, sel.item.t + dir * step)));
      else if (sel.item.t != null) commitField(sel, "t", String(Math.max(0, sel.item.t + dir * step)));
      else if (sel.item.start != null) commitField(sel, "start", String(Math.max(0, sel.item.start + dir * step)));
      return;
    }
    shiftSelection(dir * step, false);
  }

  function stampEdits() {
    state.edits.schema_version = 1;
    state.edits.project_id = state.projectId;
    state.edits.updated_at = new Date().toISOString();
    state.edits.audio = {
      file: currentAudioName(),
      duration_s: durationOf(),
      sha256: state.audioHash,
    };
    return state.edits;
  }

  function download(name, text, type) {
    const blob = new Blob([text], { type: type || "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  async function saveNamed(name, text) {
    if (state.mode === "server") {
      const res = await fetch("/api/file?name=" + encodeURIComponent(name), {
        method: "PUT",
        headers: { "Content-Type": name.endsWith(".json") ? "application/json" : "text/plain" },
        body: text,
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "save failed");
      return;
    }
    download(name, text, name.endsWith(".json") ? "application/json" : "text/plain");
  }

  async function saveEdits() {
    const payload = stampEdits();
    await saveNamed("edits.json", JSON.stringify(payload, null, 2) + "\n");
    const chartsPayload = window.EditorCharts.serialize(state.charts || [], state.route === "open" ? "auto" : state.route, state.edits.timing_points || []);
    await saveNamed("charts.json", JSON.stringify(chartsPayload, null, 2) + "\n");
    state.edits.route = state.route;
    if (payload.scene_notes && payload.scene_notes.length) {
      await saveNamed("scene-notes.json", JSON.stringify({ schema_version: 1, notes: payload.scene_notes }, null, 2) + "\n");
    }
    state.dirty = false;
    $("dirty").textContent = "";
    setStatus(state.mode === "server" ? "Saved edits.json" : "Downloaded edits.json");
  }

  function rebuildList() {
    const lines = [];
    (state.edits.ops || []).forEach((op) => {
      const t = (op.fields && (op.fields.t || op.fields.start)) || (op.data && (op.data.t || op.data.start)) || 0;
      lines.push("- " + (op.op || "edit") + " " + (op.kind || "event") + " " + (op.id || "") + " @ " + fmt(Number(t) || 0));
    });
    (state.edits.storyboard_ops || []).forEach((op) => {
      const t = (op.fields && op.fields.start) || (op.data && op.data.start) || 0;
      lines.push("- " + (op.op || "edit") + " shot " + (op.id || "") + " @ " + fmt(Number(t) || 0));
    });
    (state.edits.scene_notes || []).forEach((n) => {
      lines.push("- scene note " + (n.shot_id || "") + " @ " + fmt(Number(n.t) || 0) + ": " + (n.text || ""));
    });
    (state.edits.bookmarks || []).forEach((b) => {
      lines.push("- bookmark " + (b.id || "") + " @ " + fmt(b.t) + " " + (b.label || ""));
    });
    return lines;
  }

  function exportLayerRows() {
    const rows = (state.charts || []).map((chart) => [chart.id, chart.name || chart.id]);
    rows.push(["sections", "Sections"], ["lyrics", "Lyrics"], ["bookmarks", "Bookmarks"], ["shots", "Shots / scene notes"]);
    return rows;
  }

  function defaultExportChoice() {
    return { layers: exportLayerRows().map((row) => row[0]), scope: "edited" };
  }

  function loadExportChoice() {
    try {
      const raw = localStorage.getItem("editor-export-layers");
      if (!raw) return defaultExportChoice();
      const parsed = JSON.parse(raw);
      if (!parsed || !Array.isArray(parsed.layers)) return defaultExportChoice();
      return { layers: parsed.layers, scope: parsed.scope === "all" ? "all" : "edited" };
    } catch (err) {
      return defaultExportChoice();
    }
  }

  function saveExportChoice(choice) {
    localStorage.setItem("editor-export-layers", JSON.stringify(choice));
  }

  function openExportDialog(mode) {
    state.exportMode = mode;
    const choice = loadExportChoice();
    const box = $("export-layers");
    box.innerHTML = "";
    exportLayerRows().forEach((row) => {
      const label = document.createElement("label");
      label.className = "check";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = row[0];
      input.checked = choice.layers.indexOf(row[0]) >= 0;
      label.appendChild(input);
      label.appendChild(document.createTextNode(" " + row[1]));
      box.appendChild(label);
    });
    document.querySelectorAll("input[name=export-scope]").forEach((el) => {
      el.checked = el.value === choice.scope;
    });
    $("export-dialog").showModal();
  }

  function readExportChoice() {
    const layers = [];
    $("export-layers").querySelectorAll("input").forEach((el) => {
      if (el.checked) layers.push(el.value);
    });
    const scopeEl = document.querySelector("input[name=export-scope]:checked");
    return { layers, scope: scopeEl ? scopeEl.value : "edited" };
  }

  function layerOfOp(op) {
    const typ = (op.fields && op.fields.type) || (op.data && op.data.type) || "";
    if (op.kind === "lyric_line" || op.kind === "lyric_word") return "lyrics";
    if (op.kind === "section") return "sections";
    if (["kick", "snare", "hat", "crash", "tom"].indexOf(typ) >= 0) return "drums";
    if (typ === "fill_hit" || typ === "burst" || typ === "fill_release") return "fills";
    if (typ === "gap" || typ === "gap_shot" || typ === "dropout") return "gaps";
    if (String(typ).indexOf("chart") === 0) return "chart";
    if (typ === "untranscribed_vocal" || typ === "vocal_chop") return "chops";
    if (typ === "beat" || typ === "downbeat") return "beats";
    return "drums";
  }

  function filterEdits(edits, choice) {
    const allow = new Set(choice.layers);
    const out = clone(edits);
    out.ops = (edits.ops || []).filter((op) => {
      const kind = op.kind || "";
      if (kind === "section") return allow.has("sections");
      if (kind.indexOf("lyric") === 0) return allow.has("lyrics");
      return true;
    });
    out.chart_ops = (edits.chart_ops || []).filter((op) => {
      if (op.op === "add_chart" || op.op === "remove_chart" || op.op === "reorder_charts") return allow.has(op.id || op.chart);
      return !op.chart || allow.has(op.chart);
    });
    out.bookmarks = allow.has("bookmarks") ? edits.bookmarks || [] : [];
    out.notes = edits.notes || [];
    out.scene_notes = allow.has("shots") ? edits.scene_notes || [] : [];
    out.storyboard_ops = allow.has("shots") ? edits.storyboard_ops || [] : [];
    out.export_layers = choice.layers;
    out.export_scope = choice.scope;
    if (choice.scope === "all" && state.view) {
      out.included = {
        events: (state.view.events || []).filter((ev) => !ev.chart_id || allow.has(ev.chart_id)),
        sections: allow.has("sections") ? state.view.sections || [] : [],
        lyrics: allow.has("lyrics") ? state.view.lyrics || [] : [],
        shots: allow.has("shots") ? state.view.shots || [] : [],
      };
    }
    return out;
  }

  function buildHandoff(choice) {
    const edits = filterEdits(stampEdits(), choice || loadExportChoice());
    return {
      schema_version: 1,
      kind: "motion-handoff",
      project_id: state.projectId,
      created_at: edits.updated_at,
      updated_at: edits.updated_at,
      audio: edits.audio,
      export_layers: edits.export_layers,
      export_scope: edits.export_scope,
      edits,
      bookmarks: edits.bookmarks,
      notes: edits.notes,
      scene_notes: edits.scene_notes,
      storyboard_ops: edits.storyboard_ops,
      charts: (state.charts || []).filter((chart) => !(choice && choice.layers) || choice.layers.indexOf(chart.id) >= 0),
      chart_ops: edits.chart_ops || [],
      sections: state.view && choice && choice.layers.indexOf("sections") >= 0 ? state.view.sections || [] : (state.view ? state.view.sections || [] : []),
      lyrics: state.view ? state.view.lyrics || [] : [],
    };
  }

  function buildPrompt(choice) {
    const picked = choice || loadExportChoice();
    const filtered = filterEdits(state.edits, picked);
    const prev = state.edits;
    state.edits = filtered;
    const changes = rebuildList();
    state.edits = prev;
    return [
      "Load the designer skill motion workflow.",
      "Apply handoff.json with: python3 designer/motion/editor/apply_edits.py . --edits handoff.json",
      "Human edits win over auto detection. Read merge-report.json for conflicts.",
      "Rebuild only the listed changes unless a scene note asks for more.",
      "Do not retouch shots or events that were not edited.",
      "Rerun qa_sync.py on the merged audio-map before rendering.",
      "Export layers: " + picked.layers.join(", ") + " (" + picked.scope + ").",
      "Charts: " + ((state.charts || []).map((c) => c.name + " [" + (c.tags || []).join(",") + "] lanes " + (c.lanes || []).join("/")).join("; ") || "(none)"),
      "",
      "Changes:",
      changes.length ? changes.join("\n") : "- (no edits recorded)",
    ].join("\n");
  }

  async function finishExport() {
    const choice = readExportChoice();
    saveExportChoice(choice);
    $("export-dialog").close();
    if (state.exportMode === "prompt") {
      $("prompt-text").value = buildPrompt(choice);
      showPrompt();
      await copyPrompt();
      await saveNamed("handoff-prompt.txt", $("prompt-text").value + "\n");
      return;
    }
    await exportHandoff(choice);
  }

  async function exportHandoff(choice) {
    const picked = choice || loadExportChoice();
    const handoff = buildHandoff(picked);
    await saveNamed("handoff.json", JSON.stringify(handoff, null, 2) + "\n");
    const prompt = buildPrompt(picked);
    $("prompt-text").value = prompt;
    await saveNamed("handoff-prompt.txt", prompt + "\n");
    setStatus(state.mode === "server" ? "Wrote handoff.json" : "Downloaded handoff.json");
  }

  function showPrompt() {
    $("prompt-box").hidden = false;
    if (!$("prompt-text").value) $("prompt-text").value = buildPrompt();
  }

  async function copyPrompt() {
    showPrompt();
    const text = $("prompt-text").value;
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Prompt copied");
    } catch (err) {
      $("prompt-text").select();
      setStatus("Select the prompt and copy");
    }
    await saveNamed("handoff-prompt.txt", text + "\n");
  }

  function seek(t) {
    state.time = Math.max(0, Math.min(durationOf(), t));
    audio.currentTime = state.time;
    if (preview.src) preview.currentTime = state.time;
    $("clock").textContent = fmt(state.time);
    draw();
    updateShotNow();
  }

  function updateShotNow() {
    if (!state.view) return;
    const shot = (state.view.shots || []).find((s) => state.time >= s.start && state.time < (s.end || s.start));
    $("shot-now").textContent = shot ? shot.id + " · " + (shot.intent || "") : "";
  }

  function playPause() {
    if (!audio.src) return;
    if (state.playing) {
      audio.pause();
      preview.pause();
      state.playing = false;
      $("btn-play").textContent = "▶";
      $("btn-play").setAttribute("aria-label", "Play");
    } else {
      audio.playbackRate = state.rate;
      audio.play();
      if (preview.src) {
        preview.playbackRate = state.rate;
        preview.play().catch(() => {});
      }
      state.playing = true;
      $("btn-play").textContent = "❚❚";
      $("btn-play").setAttribute("aria-label", "Pause");
    }
  }

  let tickCtx = null;
  function clickTick(freq) {
    if (!state.hits && !state.metro) return;
    tickCtx = tickCtx || new (window.AudioContext || window.webkitAudioContext)();
    const o = tickCtx.createOscillator();
    const g = tickCtx.createGain();
    o.frequency.value = freq;
    g.gain.value = 0.04;
    o.connect(g);
    g.connect(tickCtx.destination);
    o.start();
    o.stop(tickCtx.currentTime + 0.03);
  }

  function onFrame() {
    if (state.playing) {
      state.time = audio.currentTime;
      if (state.loopOn && state.loop && state.time >= state.loop[1]) seek(state.loop[0]);
      $("clock").textContent = fmt(state.time);
      if (state.hits && state.view) {
        const hit = state.view.events.find((e) => Math.abs(e.t - state.time) < 0.03);
        if (hit && hit.id !== state.lastTick) {
          clickTick(hit.type === "kick" ? 180 : 420);
          state.lastTick = hit.id;
        }
      }
      if (state.metro && state.amap) {
        const beat = (state.amap.beats || []).find((t) => Math.abs(t - state.time) < 0.03);
        if (beat != null && String(beat) !== String(state.lastTick)) {
          clickTick(880);
          state.lastTick = beat;
        }
      }
      if (preview.src && Math.abs(preview.currentTime - state.time) > 0.12) preview.currentTime = state.time;
      if (state.follow) {
        const viewW = Math.max(0.2, ($("lane-scroll").clientWidth - LABEL_W) / state.pxPerSec);
        if (state.time < state.scrollSec || state.time > state.scrollSec + viewW * 0.85) {
          state.scrollSec = Math.max(0, state.time - viewW * 0.2);
        }
      }
      draw();
      updateShotNow();
    }
    requestAnimationFrame(onFrame);
  }

  function fillFilters() {
    const box = $("filter-list");
    if (!box) return;
    box.innerHTML = "";
    FILTERS.forEach(([key, label]) => {
      const lab = document.createElement("label");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.checked = state.filters[key];
      input.dataset.filter = key;
      input.addEventListener("change", () => {
        state.filters[key] = input.checked;
        draw();
      });
      lab.appendChild(input);
      lab.appendChild(document.createTextNode(label));
      box.appendChild(lab);
    });
  }

  function layerStorageKey() {
    return "editor-layer-tab:" + (state.projectId || "local");
  }

  function restoreLayerTab() {
    const saved = localStorage.getItem(layerStorageKey());
    if (saved && LAYER_TABS.some((row) => row[0] === saved)) state.layerTab = saved;
    renderLayerChrome();
  }

  function setLayerTab(id) {
    state.layerTab = id;
    localStorage.setItem(layerStorageKey(), id);
    const palette = PALETTES[id] || PALETTES.all;
    const firstEvent = palette.find((row) => TYPE_DEFAULTS[row[0]]);
    if (firstEvent) state.paletteType = firstEvent[0];
    const visible = new Set(collectMarks(visibleLanes()).map((m) => m.id));
    const kept = selectionList().filter((s) => visible.has(s.id));
    if (kept.length !== selectionList().length) setSelection(kept);
    renderLayerChrome();
    draw();
    renderInspector();
  }

  function renderLayerChrome() {
    const bar = $("layer-tabs");
    if (!bar) return;
    bar.innerHTML = "";
    LAYER_TABS.forEach((row) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-selected", state.layerTab === row[0] ? "true" : "false");
      btn.dataset.layer = row[0];
      btn.dataset.testid = "layer-" + row[0];
      btn.textContent = row[1];
      btn.addEventListener("click", () => setLayerTab(row[0]));
      bar.appendChild(btn);
    });
    const box = $("layer-palette-bar") || $("layer-palette");
    if (!box) return;
    box.innerHTML = "";
    (PALETTES[state.layerTab] || []).forEach((row) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.palette = row[0];
      btn.textContent = row[1];
      btn.title = row[1] + " (" + row[2].toUpperCase() + ")";
      if (state.paletteType === row[0] || state.sectionEnergy === row[0]) btn.classList.add("is-on");
      btn.addEventListener("click", () => runPalette(row[0]));
      box.appendChild(btn);
    });
  }

  function runPalette(kind) {
    if (kind === "calm" || kind === "mid" || kind === "peak") {
      state.sectionEnergy = kind;
      if (state.selected && state.selected.kind === "section") commitField(state.selected, "energy_level", kind);
      else renderLayerChrome();
      return;
    }
    if (kind === "bookmark") {
      state.paletteType = "bookmark";
      addBookmark();
      refreshCount("Bookmark");
      return;
    }
    if (kind === "note") {
      addNote();
      refreshCount("Note");
      return;
    }
    if (kind === "section" || ["intro", "verse", "pre-chorus", "chorus", "build-up", "drop", "bridge", "breakdown", "outro"].indexOf(kind) >= 0) {
      addSection(kind === "section" ? "verse" : kind);
      return;
    }
    if (kind === "beat" || kind === "downbeat") {
      addBeat(kind);
      return;
    }
    if (kind === "tempo") {
      renderTempoInspector();
      return;
    }
    if (kind === "split" || kind === "merge" || kind === "word" || kind === "retime") {
      lyricAction(kind);
      return;
    }
    state.paletteType = kind;
    addEvent(null, kind);
    renderLayerChrome();
  }

  function addSection(label) {
    pushUndo();
    const start = snapTime(playheadTime());
    const beat = beats().length > 1 ? beats()[1] - beats()[0] : 0.5;
    const id = uid("sec");
    state.edits.ops.push({
      op: "add",
      kind: "section",
      id,
      data: { id, start, end: start + beat * 8, label, energy: state.sectionEnergy === "peak" ? 0.9 : state.sectionEnergy === "calm" ? 0.25 : 0.55, energy_level: state.sectionEnergy },
    });
    markDirty();
    applyView();
    state.selected = findSelected("section", id);
    draw();
    renderInspector();
    refreshCount("Section " + label);
  }

  function addBeat(kind) {
    pushUndo();
    const t = snapTime(playheadTime());
    state.edits.beat_ops = state.edits.beat_ops || [];
    state.edits.beat_ops.push({ op: "add", kind, t });
    markDirty();
    applyView();
    draw();
    refreshCount(kind);
  }

  function renderTempoInspector() {
    const form = $("inspect-form");
    form.innerHTML = "";
    $("inspect-title").textContent = "Tempo / offset";
    const timing = state.edits.timing || { bpm: (state.amap && state.amap.bpm) || 120, offset_s: 0 };
    [["bpm", "BPM", timing.bpm], ["offset_s", "Offset s", timing.offset_s || 0]].forEach((row) => {
      const lab = document.createElement("label");
      lab.textContent = row[1];
      const input = document.createElement("input");
      input.value = row[2];
      input.addEventListener("change", () => {
        pushUndo();
        state.edits.timing = state.edits.timing || {};
        state.edits.timing[row[0]] = Number(input.value);
        markDirty();
        applyView();
        draw();
        refreshCount("Timing");
      });
      lab.appendChild(input);
      form.appendChild(lab);
    });
  }

  function lyricAction(kind) {
    const t = snapTime(playheadTime());
    const lines = (state.view && state.view.lyrics) || [];
    const sel = state.selected;
    if (kind === "retime") {
      if (!sel || (sel.kind !== "lyric_line" && sel.kind !== "lyric_word")) return;
      commitField(sel, "start", String(t));
      return;
    }
    if (kind === "word") {
      const line = (sel && sel.kind === "lyric_line" && sel.item) || lines.find((ln) => t >= ln.start && t <= (ln.end || ln.start)) || lines[0];
      if (!line) return;
      pushUndo();
      const id = uid("wd");
      state.edits.ops.push({
        op: "add",
        kind: "lyric_word",
        id,
        data: { id, line_id: line.id, start: t, end: t + 0.25, text: "word" },
      });
      markDirty();
      applyView();
      draw();
      refreshCount("Word");
      return;
    }
    if (kind === "split") {
      const line = (sel && sel.kind === "lyric_line" && sel.item) || lines.find((ln) => t > ln.start && t < (ln.end || ln.start));
      if (!line) return;
      pushUndo();
      const id = uid("ly");
      state.edits.ops.push({ op: "modify", kind: "lyric_line", id: line.id, fields: { end: t }, base: { end: line.end } });
      state.edits.ops.push({
        op: "add",
        kind: "lyric_line",
        id,
        data: { id, start: t, end: line.end, text: line.text || "", words: [] },
      });
      markDirty();
      applyView();
      draw();
      refreshCount("Split line");
      return;
    }
    if (kind === "merge") {
      const line = (sel && sel.kind === "lyric_line" && sel.item) || lines[0];
      if (!line) return;
      const next = lines.find((ln) => ln.start >= (line.end || line.start) - 0.001 && ln.id !== line.id);
      if (!next) return;
      pushUndo();
      state.edits.ops.push({
        op: "modify",
        kind: "lyric_line",
        id: line.id,
        fields: { end: next.end, text: ((line.text || "") + " " + (next.text || "")).trim() },
        base: { end: line.end, text: line.text },
      });
      state.edits.ops.push({ op: "remove", kind: "lyric_line", id: next.id });
      markDirty();
      applyView();
      draw();
      refreshCount("Merge line");
    }
  }

  function paletteHotkey(key) {
    const rows = PALETTES[state.layerTab] || [];
    const hit = rows.find((row) => row[2] === key);
    if (!hit) return false;
    runPalette(hit[0]);
    return true;
  }

  function showContextMenu(x, y) {
    const menu = $("ctx-menu");
    menu.innerHTML = "";
    const actions = [
      ["Copy", () => copySelection(false)],
      ["Cut", () => copySelection(true)],
      ["Paste", () => pasteSelection()],
      ["Duplicate", () => { copySelection(false); pasteSelection(); }],
      ["Quantize", () => quantizeSelection()],
      ["Delete", () => deleteSelected()],
      ["Mark miss", () => flagSelection("miss")],
      ["False positive", () => flagSelection("false_positive")],
    ];
    actions.forEach((row) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = row[0];
      btn.addEventListener("click", () => {
        menu.hidden = true;
        row[1]();
      });
      menu.appendChild(btn);
    });
    menu.hidden = false;
    menu.style.left = x + "px";
    menu.style.top = y + "px";
  }

  function ensureTimingPoints() {
    if (!state.edits.timing_points || !state.edits.timing_points.length) {
      state.edits.timing_points = timingPoints();
    }
  }

  function selectedTimingPoint() {
    ensureTimingPoints();
    const id = state.timingSel || state.edits.timing_points[0].id;
    return state.edits.timing_points.find((p) => p.id === id) || state.edits.timing_points[0];
  }

  function commitTiming() {
    markDirty();
    applyView();
    draw();
    renderTimingTab();
  }

  function renderTimingTab() {
    const table = $("tp-table");
    if (!table) return;
    ensureTimingPoints();
    table.innerHTML = "<tr><th>Time</th><th>BPM</th><th>Meter</th><th>Notes</th></tr>";
    state.edits.timing_points.forEach((point) => {
      const tr = document.createElement("tr");
      if (point.id === (state.timingSel || state.edits.timing_points[0].id)) tr.className = "is-on";
      tr.addEventListener("click", () => {
        state.timingSel = point.id;
      });
      [["offset", point.offset], ["bpm", point.bpm], ["meter", point.meter || 4], ["note", point.note || ""]].forEach((pair) => {
        const td = document.createElement("td");
        const input = document.createElement("input");
        input.value = pair[1];
        input.addEventListener("change", () => {
          pushUndo();
          point[pair[0]] = pair[0] === "note" ? input.value : Number(input.value);
          commitTiming();
        });
        td.appendChild(input);
        tr.appendChild(td);
      });
      table.appendChild(tr);
    });
    const list = $("bm-list");
    list.innerHTML = "";
    (state.edits.bookmarks || []).forEach((bm) => {
      const row = document.createElement("div");
      const name = document.createElement("input");
      name.value = bm.label || "";
      name.addEventListener("change", () => {
        pushUndo();
        bm.label = name.value;
        markDirty();
      });
      const jump = document.createElement("button");
      jump.type = "button";
      jump.textContent = fmt(bm.t);
      jump.addEventListener("click", () => seek(bm.t));
      const del = document.createElement("button");
      del.type = "button";
      del.textContent = "Delete";
      del.addEventListener("click", () => {
        pushUndo();
        state.edits.bookmarks = state.edits.bookmarks.filter((b) => b.id !== bm.id);
        markDirty();
        applyView();
        renderTimingTab();
      });
      row.appendChild(jump);
      row.appendChild(name);
      row.appendChild(del);
      list.appendChild(row);
    });
  }

  function bindTimingTab() {
    if (!$("tp-add")) return;
    $("tp-add").addEventListener("click", () => {
      pushUndo();
      ensureTimingPoints();
      const cur = selectedTimingPoint();
      const point = { id: uid("tp"), offset: playheadTime(), bpm: cur.bpm, meter: cur.meter || 4, note: "" };
      state.edits.timing_points.push(point);
      state.timingSel = point.id;
      commitTiming();
    });
    $("tp-here").addEventListener("click", () => {
      pushUndo();
      selectedTimingPoint().offset = playheadTime();
      commitTiming();
    });
    $("tp-nudge-back").addEventListener("click", () => {
      pushUndo();
      selectedTimingPoint().offset = Number(selectedTimingPoint().offset) - 0.001;
      commitTiming();
    });
    $("tp-nudge-fwd").addEventListener("click", () => {
      pushUndo();
      selectedTimingPoint().offset = Number(selectedTimingPoint().offset) + 0.001;
      commitTiming();
    });
    $("tp-delete").addEventListener("click", () => {
      ensureTimingPoints();
      if (state.edits.timing_points.length < 2) return;
      pushUndo();
      const id = selectedTimingPoint().id;
      state.edits.timing_points = state.edits.timing_points.filter((p) => p.id !== id);
      state.timingSel = state.edits.timing_points[0].id;
      commitTiming();
    });
    $("tp-tap").addEventListener("click", () => {
      const now = performance.now();
      state.tapTimes = state.tapTimes || [];
      if (state.tapTimes.length && now - state.tapTimes[state.tapTimes.length - 1] > 2000) state.tapTimes = [];
      state.tapTimes.push(now);
      if (state.tapTimes.length >= 2) {
        const gaps = [];
        for (let i = 1; i < state.tapTimes.length; i++) gaps.push(state.tapTimes[i] - state.tapTimes[i - 1]);
        const avg = gaps.reduce((a, b) => a + b, 0) / gaps.length;
        const bpm = Math.round(60000 / avg);
        $("tp-tap-readout").textContent = bpm + " BPM";
        pushUndo();
        selectedTimingPoint().bpm = bpm;
        commitTiming();
      }
    });
    $("bm-add").addEventListener("click", () => {
      addBookmark();
      renderTimingTab();
    });
  }

  function setTab(tab) {
    state.tab = tab;
    $("tab-music").classList.toggle("is-on", tab === "music");
    $("tab-scene").classList.toggle("is-on", tab === "scene");
    if ($("tab-timing")) $("tab-timing").classList.toggle("is-on", tab === "timing");
    $("tab-music").setAttribute("aria-pressed", tab === "music" ? "true" : "false");
    $("tab-scene").setAttribute("aria-pressed", tab === "scene" ? "true" : "false");
    if ($("tab-timing")) $("tab-timing").setAttribute("aria-pressed", tab === "timing" ? "true" : "false");
    $("timeline").classList.toggle("is-scene", tab === "scene");
    $("timeline").classList.toggle("is-timing", tab === "timing");
    $("shot-panel").hidden = tab !== "scene";
    if ($("timing-panel")) $("timing-panel").hidden = tab !== "timing";
    if ($("music-stage")) $("music-stage").hidden = tab !== "music";
    if ($("lane-scroll")) $("lane-scroll").hidden = tab !== "scene";
    if ($("pin-wrap")) $("pin-wrap").hidden = tab !== "scene";
    if ($("scene-ruler-row")) $("scene-ruler-row").hidden = tab !== "scene";
    if ($("track-side")) $("track-side").hidden = tab !== "music";
    if ($("scene-side")) $("scene-side").hidden = tab === "music";
    if ($("chart-foot")) $("chart-foot").hidden = tab !== "music";
    if (tab === "timing") renderTimingTab();
    if (tab === "scene") $("shot-panel").style.height = state.shotSplit + "px";
    draw();
    renderInspector();
    renderShotList();
  }

  function shotRows() {
    const shots = ((state.view && state.view.shots) || []).slice().sort((a, b) => a.start - b.start);
    const events = (state.view && state.view.events) || [];
    const notes = state.edits.scene_notes || [];
    const edited = new Set((state.edits.storyboard_ops || []).map((op) => op.id));
    const spans = window.ShotList.burstSpans(state.amap);
    return shots.map((shot, i) => {
      const start = Number(shot.start || 0);
      const end = Number(shot.end || start);
      const dur = Math.max(0, end - start);
      const beat = window.ShotList.beatLen(state.amap, start);
      const mid = 0.5 * (start + end);
      const burst = window.ShotList.inBurst(mid, spans) || window.ShotList.inBurst(start, spans) || window.ShotList.inBurst(end, spans);
      const triggers = (shot.trigger_event_ids || []).map((id) => {
        const ev = events.find((e) => e.id === id);
        return ev ? id + " " + (ev.type || "") : id;
      });
      const linked = triggers.length > 0 || events.some((e) => e.t >= start - 1e-3 && e.t <= end + 1e-3);
      const prev = shots[i - 1];
      const next = shots[i + 1];
      const overlap = (prev && start < Number(prev.end || prev.start) - 1e-3) || (next && end > Number(next.start) + 1e-3);
      const gap = (prev && start > Number(prev.end || prev.start) + 0.02) || (!prev && start > 0.02);
      const note = notes.some((n) => n.shot_id === shot.id) || !!(shot.note || shot.builder_note);
      const flags = [];
      if (!burst && dur + 1e-6 < beat) flags.push("short");
      if (!linked) flags.push("unlinked");
      if (overlap) flags.push("overlap");
      if (gap) flags.push("gap");
      if (note) flags.push("note");
      if (edited.has(shot.id)) flags.push("edit");
      return {
        shot: shot,
        id: shot.id,
        start: start,
        end: end,
        range: fmt(start) + "-" + fmt(end),
        dur: dur,
        durText: dur.toFixed(2) + "s / " + (dur / beat).toFixed(2) + "b",
        intent: shot.intent || "",
        lyric: shot.lyric || "",
        layout: shot.layout || "",
        camera: window.ShotList.camText(shot.camera),
        effects: window.ShotList.listText(shot.effects),
        transition: window.ShotList.transText(shot.transition),
        triggers: triggers.join(", "),
        flags: flags,
        noteKind: notes.some((n) => n.shot_id === shot.id) ? "user" : shot.builder_note ? "builder" : "",
      };
    });
  }

  function filteredShotRows() {
    const q = (state.shotQuery || "").toLowerCase();
    const need = Object.keys(state.shotFlags).filter((k) => state.shotFlags[k]);
    let rows = shotRows().filter((row) => {
      if (q) {
        const blob = [row.id, row.intent, row.lyric, row.layout, row.camera, row.effects, row.triggers, row.flags.join(" ")].join(" ").toLowerCase();
        if (blob.indexOf(q) < 0) return false;
      }
      return need.every((flag) => row.flags.indexOf(flag) >= 0);
    });
    const key = state.shotSort;
    rows.sort((a, b) => {
      const av = key === "dur" ? a.dur : key === "start" || key === "range" ? a.start : String(a[key] || "");
      const bv = key === "dur" ? b.dur : key === "start" || key === "range" ? b.start : String(b[key] || "");
      if (av < bv) return -1 * state.shotDir;
      if (av > bv) return 1 * state.shotDir;
      return 0;
    });
    return rows;
  }

  function selectShot(id, center) {
    const item = state.view && state.view.shots.find((s) => s.id === id);
    if (!item) return;
    state.selected = { kind: "shot", id: id, item: item };
    if (center) {
      const mid = 0.5 * (Number(item.start) + Number(item.end || item.start));
      const viewW = Math.max(0.2, ($("lane-scroll").clientWidth - LABEL_W) / state.pxPerSec);
      state.scrollSec = Math.max(0, mid - viewW / 2);
      seek(Number(item.start));
    }
    renderInspector();
    draw();
    renderShotList();
  }

  function renderShotList() {
    const panel = $("shot-panel");
    if (!panel || state.tab !== "scene" || !state.view) return;
    const head = $("shot-head");
    if (!head.dataset.ready) {
      head.innerHTML = "";
      window.ShotList.COLS.forEach(([key, label]) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = label;
        btn.addEventListener("click", () => {
          if (state.shotSort === key) state.shotDir *= -1;
          else {
            state.shotSort = key;
            state.shotDir = 1;
          }
          renderShotList();
        });
        head.appendChild(btn);
      });
      head.dataset.ready = "1";
    }
    const chips = $("shot-chips");
    if (!chips.dataset.ready) {
      [["short", "Too short"], ["unlinked", "No event"], ["overlap", "Overlap"], ["gap", "Gap"], ["note", "Has note"], ["edit", "Edited"]].forEach(([key, label]) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip";
        btn.textContent = label;
        btn.dataset.flag = key;
        btn.addEventListener("click", () => {
          state.shotFlags[key] = !state.shotFlags[key];
          btn.classList.toggle("is-on", !!state.shotFlags[key]);
          renderShotList();
        });
        chips.appendChild(btn);
      });
      chips.dataset.ready = "1";
    }
    const rows = filteredShotRows();
    $("shot-count").textContent = rows.length + " / " + ((state.view.shots || []).length);
    const scroll = $("shot-scroll");
    const virt = $("shot-virt");
    const top = scroll.scrollTop;
    const viewH = scroll.clientHeight;
    const start = Math.max(0, Math.floor(top / ROW_SAFE()) - 4);
    const end = Math.min(rows.length, Math.ceil((top + viewH) / ROW_SAFE()) + 4);
    virt.style.height = rows.length * ROW_SAFE() + "px";
    virt.innerHTML = "";
    for (let i = start; i < end; i++) {
      const row = rows[i];
      const el = document.createElement("div");
      el.className = "shot-row" + (isSel(row.id) ? " is-on" : "");
      el.style.position = "absolute";
      el.style.top = i * ROW_SAFE() + "px";
      el.style.left = "0";
      el.style.right = "0";
      el.dataset.id = row.id;
      const cells = [row.id, row.range, row.durText, row.intent, row.lyric, row.layout, row.camera, row.effects, row.transition, row.triggers];
      cells.forEach((text) => {
        const span = document.createElement("span");
        span.textContent = text;
        el.appendChild(span);
      });
      const flags = document.createElement("span");
      row.flags.forEach((flag) => {
        const b = document.createElement("span");
        b.className = "badge " + flag;
        b.textContent = flag === "note" ? row.noteKind || "note" : flag;
        flags.appendChild(b);
      });
      el.appendChild(flags);
      el.addEventListener("click", (ev) => {
        const item = state.view.shots.find((s) => s.id === row.id);
        if (!item) return;
        const hit = { kind: "shot", id: row.id, item };
        if (ev.ctrlKey || ev.metaKey) {
          const cur = selectionList().slice();
          const idx = cur.findIndex((s) => s.id === row.id);
          if (idx >= 0) cur.splice(idx, 1);
          else cur.push(hit);
          setSelection(cur);
        } else if (ev.shiftKey) {
          const cur = selectionList().filter((s) => s.kind === "shot");
          if (!cur.some((s) => s.id === row.id)) cur.push(hit);
          setSelection(cur);
        } else setSelection([hit]);
        selectShot(row.id, true);
        setSelection(selectionList());
        renderInspector();
        renderShotList();
      });
      virt.appendChild(el);
    }
  }

  function ROW_SAFE() {
    return window.ShotList.ROW_H;
  }

  function bind() {
    function showLoader(canCancel) {
      $("loader").classList.remove("is-hidden");
      if ($("loader-cancel")) $("loader-cancel").hidden = !canCancel;
    }
    function hideLoader() {
      $("loader").classList.add("is-hidden");
    }
    function chooseRoute(route) {
      state.route = route;
      if ($("route-label")) $("route-label").textContent = "Route: " + route;
      if (state.amap) {
        if (route === "manual") {
          state.chartsBase = [];
          state.edits.chart_ops = [];
          state.edits.timing_points = timingPoints();
          state.edits.sections = [];
        } else if (route === "auto") {
          state.chartsBase = window.EditorCharts.chartsFromEvents((state.amap && state.amap.events) || []);
          state.edits.chart_ops = [];
        } else {
          state.chartsBase = state.chartsFile && state.chartsFile.charts ? state.chartsFile.charts : null;
        }
        if (window.EditorMania) window.EditorMania.resetMigration();
        applyView();
        if (window.EditorMania) window.EditorMania.refresh();
        draw();
        renderInspector();
        refreshCount("Route " + route);
      }
    }
    function requestRoute(route) {
      $("file-menu").hidden = true;
      if (state.amap) {
        chooseRoute(route);
        if (route === "open") showLoader(true);
        return;
      }
      chooseRoute(route);
    }
    if ($("route-manual")) $("route-manual").addEventListener("click", () => requestRoute("manual"));
    if ($("route-auto")) $("route-auto").addEventListener("click", () => requestRoute("auto"));
    if ($("route-open")) $("route-open").addEventListener("click", () => requestRoute("open"));
    if ($("route-manual-start")) $("route-manual-start").addEventListener("click", () => chooseRoute("manual"));
    if ($("route-auto-start")) $("route-auto-start").addEventListener("click", () => chooseRoute("auto"));
    if ($("route-open-start")) $("route-open-start").addEventListener("click", () => chooseRoute("open"));
    if ($("loader-cancel")) $("loader-cancel").addEventListener("click", hideLoader);
    function toggleMenu(id) {
      const menu = $(id);
      if (menu) menu.hidden = !menu.hidden;
    }
    $("file-menu-btn").addEventListener("click", () => toggleMenu("file-menu"));
    $("loop-menu-btn").addEventListener("click", () => toggleMenu("loop-menu"));
    if ($("more-menu-btn")) $("more-menu-btn").addEventListener("click", () => toggleMenu("more-menu"));
    function fitTopbar() {
      const top = document.querySelector(".top");
      const moreBtn = $("more-menu-btn");
      const moreMenu = $("more-menu");
      const transport = document.querySelector(".transport");
      if (!top || !moreBtn || !moreMenu || !transport) return;
      ["rate", "snap"].forEach((id) => {
        const el = $(id);
        if (el && el.parentElement === moreMenu) transport.insertBefore(el, $("chk-metro").parentElement);
      });
      moreBtn.hidden = true;
      moreMenu.hidden = true;
      if (top.scrollWidth > top.clientWidth + 1) {
        moreBtn.hidden = false;
        ["rate", "snap"].forEach((id) => {
          const el = $(id);
          if (el) moreMenu.appendChild(el);
        });
      }
    }
    fitTopbar();
    window.addEventListener("resize", fitTopbar);
    $("loop-clear").addEventListener("click", () => {
      state.loopOn = false;
      state.loop = null;
      $("btn-loop").textContent = "Loop";
      $("loop-menu").hidden = true;
      draw();
    });
    if ($("pin-toggle")) $("pin-toggle").addEventListener("click", () => {
      $("pin-wrap").classList.toggle("is-collapsed");
      draw();
    });
    window.addEventListener("mousedown", (e) => {
      if (!$("file-menu").contains(e.target) && e.target !== $("file-menu-btn")) $("file-menu").hidden = true;
      if (!$("loop-menu").contains(e.target) && e.target !== $("loop-menu-btn") && e.target !== $("btn-loop")) $("loop-menu").hidden = true;
      if ($("more-menu") && !$("more-menu").contains(e.target) && e.target !== $("more-menu-btn")) $("more-menu").hidden = true;
    });
    $("btn-play").addEventListener("click", playPause);
    $("rate").addEventListener("change", () => {
      state.rate = Number($("rate").value);
      audio.playbackRate = state.rate;
    });
    $("snap").addEventListener("change", () => {
      state.snap = Number($("snap").value);
    });
    $("chk-metro").addEventListener("change", () => {
      state.metro = $("chk-metro").checked;
    });
    $("chk-hits").addEventListener("change", () => {
      state.hits = $("chk-hits").checked;
    });
    $("chk-follow").addEventListener("change", () => {
      state.follow = $("chk-follow").checked;
    });
    $("btn-play").title = "Play / pause (Space)";
    $("btn-save").title = "Save edits (Ctrl+S)";
    $("btn-loop").title = "Toggle loop (L)";
    $("btn-loop").addEventListener("click", toggleLoop);
    $("loop-beat").addEventListener("click", () => loopPreset("beat"));
    $("loop-bar").addEventListener("click", () => loopPreset("bar"));
    $("loop-2").addEventListener("click", () => loopPreset("2bars"));
    $("loop-4").addEventListener("click", () => loopPreset("4bars"));
    $("loop-sel").addEventListener("click", () => loopPreset("selection"));
    $("btn-save").addEventListener("click", () => saveEdits().catch((e) => setStatus(String(e.message || e))));
    $("btn-export").addEventListener("click", () => openExportDialog("json"));
    $("btn-prompt").addEventListener("click", () => openExportDialog("prompt"));
    $("export-cancel").addEventListener("click", () => $("export-dialog").close());
    $("export-go").addEventListener("click", () => finishExport().catch((e) => setStatus(String(e.message || e))));
    $("btn-copy-prompt").addEventListener("click", () => copyPrompt().catch((e) => setStatus(String(e.message || e))));
    $("tab-music").addEventListener("click", () => setTab("music"));
    $("tab-timing").addEventListener("click", () => setTab("timing"));
    $("tab-scene").addEventListener("click", () => setTab("scene"));
    bindTimingTab();
    if ($("btn-add-shot")) $("btn-add-shot").addEventListener("click", addShot);
    $("shot-filter").addEventListener("input", () => {
      state.shotQuery = $("shot-filter").value;
      renderShotList();
    });
    $("shot-scroll").addEventListener("scroll", () => renderShotList());
    $("shot-resizer").addEventListener("mousedown", (e) => {
      const startY = e.clientY;
      const startH = state.shotSplit;
      function move(ev) {
        state.shotSplit = Math.max(120, Math.min(520, startH + (startY - ev.clientY)));
        $("shot-panel").style.height = state.shotSplit + "px";
        draw();
      }
      function up() {
        window.removeEventListener("mousemove", move);
        window.removeEventListener("mouseup", up);
      }
      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", up);
    });
    $("zoom").addEventListener("input", () => {
      state.pxPerSec = Number($("zoom").value);
      draw();
    });
    ["spec-gain", "spec-contrast", "spec-fmin", "spec-fmax"].forEach((id) => {
      if (!$(id)) return;
      $(id).addEventListener("input", () => {
        state.specGain = Number($("spec-gain").value);
        state.specContrast = Number($("spec-contrast").value) / 100;
        state.specFMin = Number($("spec-fmin").value);
        state.specFMax = Number($("spec-fmax").value);
        draw();
      });
    });
    $("ruler").addEventListener("mousedown", (e) => {
      const rect = $("ruler").getBoundingClientRect();
      const t = snapBeat(tOf(e.clientX - rect.left));
      state.loopDrag = { start: t, moved: false };
    });
    window.addEventListener("mousemove", (e) => {
      if (!state.loopDrag) return;
      const rect = $("ruler").getBoundingClientRect();
      const t = snapBeat(tOf(e.clientX - rect.left));
      if (Math.abs(t - state.loopDrag.start) > 0.01) state.loopDrag.moved = true;
      if (state.loopDrag.moved) setLoopRange(state.loopDrag.start, t, true);
    });
    window.addEventListener("mouseup", (e) => {
      if (!state.loopDrag) return;
      const drag = state.loopDrag;
      state.loopDrag = null;
      if (!drag.moved) {
        const rect = $("ruler").getBoundingClientRect();
        seek(tOf(e.clientX - rect.left));
      }
    });
    $("overview").addEventListener("mousedown", (e) => {
      const rect = $("overview").getBoundingClientRect();
      const x = e.clientX - rect.left;
      const dur = durationOf();
      const t = (x / rect.width) * dur;
      const viewW = ($("lane-scroll").clientWidth - LABEL_W) / state.pxPerSec;
      state.scrollSec = Math.max(0, Math.min(Math.max(0, dur - viewW), t - viewW / 2));
      seek(t);
    });
    $("help-close").addEventListener("click", () => $("help").close());
    $("folder-input").addEventListener("change", (e) => ingestFiles(e.target.files).catch((err) => setStatus(String(err.message || err))));
    $("file-input").addEventListener("change", (e) => ingestFiles(e.target.files).catch((err) => setStatus(String(err.message || err))));

    function canvasPoint(canvas, e) {
      const rect = canvas.getBoundingClientRect();
      return {
        x: e.clientX - rect.left,
        y: (e.clientY - rect.top) * (canvas.height / rect.height),
      };
    }
    if (pins) {
      pins.addEventListener("mousedown", (e) => {
        const pt = canvasPoint(pins, e);
        const hit = hitTest(pt.x, pt.y, pinnedLanes());
        if (hit.kind === "spectrum") {
          const near = nearestEvent(hit.t);
          if (near && !e.altKey) {
            state.selected = { kind: "event", id: near.id, item: near };
            seek(near.t);
            renderInspector();
            draw();
            return;
          }
          const hz = window.EditorSpectrogram.yToFreq(hit.localY, hit.h, state.specFMin, state.specFMax);
          const typ = hz < 180 ? "kick" : hz < 2500 ? "snare" : "hat";
          addEvent(hit.t, typ);
          return;
        }
        seek(hit.t);
      });
      pins.addEventListener("wheel", onTimelineWheel, { passive: false });
    }
    lanes.addEventListener("mousedown", (e) => {
      const rect = lanes.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const hit = hitTest(x, y * (lanes.height / rect.height));
      if (hit.kind === "spectrum") {
        const near = nearestEvent(hit.t);
        if (near && !e.altKey) {
          state.selected = { kind: "event", id: near.id, item: near };
          seek(near.t);
          renderInspector();
          draw();
          return;
        }
        const hz = window.EditorSpectrogram.yToFreq(hit.localY, hit.h, state.specFMin, state.specFMax);
        const typ = hz < 180 ? "kick" : hz < 2500 ? "snare" : "hat";
        addEvent(hit.t, typ);
        return;
      }
      if (hit.kind === "seek") {
        state.marquee = {
          x0: x,
          y0: y * (lanes.height / rect.height),
          x1: x,
          y1: y * (lanes.height / rect.height),
          shift: e.shiftKey,
          toggle: e.ctrlKey || e.metaKey,
          t: hit.t,
          moved: false,
        };
        return;
      }
      if ((e.ctrlKey || e.metaKey) && hit.id) {
        const cur = selectionList().slice();
        const idx = cur.findIndex((s) => s.id === hit.id);
        if (idx >= 0) cur.splice(idx, 1);
        else cur.push(hit);
        setSelection(cur);
        renderInspector();
        draw();
        return;
      }
      if (e.shiftKey && hit.id) {
        const cur = selectionList().slice();
        if (!cur.some((s) => s.id === hit.id)) cur.push(hit);
        setSelection(cur);
      } else if (!isSel(hit.id)) {
        setSelection([hit]);
      }
      const group = selectionList();
      state.drag = {
        hit,
        startX: x,
        orig: clone(hit.item),
        group: group.map((s) => ({ kind: s.kind, id: s.id, item: s.item, t: markTime(s.item), start: s.item.start, end: s.item.end })),
      };
      seek(hit.item.t != null ? hit.item.t : hit.item.start);
      renderInspector();
      draw();
      renderShotList();
    });
    window.addEventListener("mousemove", (e) => {
      if (state.marquee) {
        const rect = lanes.getBoundingClientRect();
        state.marquee.x1 = e.clientX - rect.left;
        state.marquee.y1 = (e.clientY - rect.top) * (lanes.height / rect.height);
        if (Math.abs(state.marquee.x1 - state.marquee.x0) > 3 || Math.abs(state.marquee.y1 - state.marquee.y0) > 3) state.marquee.moved = true;
        draw();
        return;
      }
      if (!state.drag) return;
      const rect = lanes.getBoundingClientRect();
      const x = e.clientX - rect.left;
      let t = tOf(x);
      if (!e.altKey) t = snapTime(t);
      const hit = state.drag.hit;
      const origin = state.drag.orig.t != null ? state.drag.orig.t : state.drag.orig.start;
      const delta = t - (e.altKey ? tOf(state.drag.startX) : snapTime(tOf(state.drag.startX)));
      if (state.drag.group && state.drag.group.length > 1 && !hit.edge) {
        state.drag.group.forEach((g) => {
          if (g.item.t != null) g.item.t = Math.max(0, g.t + delta);
          else if (g.item.start != null) {
            const dur = (g.end || g.start) - g.start;
            g.item.start = Math.max(0, g.start + delta);
            if (g.item.end != null) g.item.end = g.item.start + dur;
          }
        });
        draw();
        return;
      }
      if (hit.kind === "event") hit.item.t = t;
      else if (hit.edge === "start") hit.item.start = t;
      else if (hit.edge === "end") hit.item.end = t;
      else if (hit.item.start != null) {
        const dur = (hit.item.end || hit.item.start) - hit.item.start;
        hit.item.start = t;
        if (hit.item.end != null) hit.item.end = t + dur;
      } else if (hit.item.t != null) hit.item.t = t;
      draw();
    });
    window.addEventListener("mouseup", () => {
      if (state.marquee) {
        const box = state.marquee;
        state.marquee = null;
        if (!box.moved) {
          clearSelection();
          seek(box.t);
          renderInspector();
          draw();
          return;
        }
        const found = marksInMarquee(box.x0, box.y0, box.x1, box.y1);
        if (box.toggle) {
          const cur = selectionList().slice();
          found.forEach((m) => {
            const idx = cur.findIndex((s) => s.id === m.id);
            if (idx >= 0) cur.splice(idx, 1);
            else cur.push(m);
          });
          setSelection(cur);
        } else if (box.shift) {
          const cur = selectionList().slice();
          found.forEach((m) => {
            if (!cur.some((s) => s.id === m.id)) cur.push(m);
          });
          setSelection(cur);
        } else setSelection(found);
        renderInspector();
        draw();
        renderShotList();
        refreshCount(selectionList().length + " selected");
        return;
      }
      if (!state.drag) return;
      const hit = state.drag.hit;
      const orig = state.drag.orig;
      const group = state.drag.group || [];
      state.drag = null;
      if (group.length > 1) {
        const moved = group.some((g) => (g.item.t != null && g.item.t !== g.t) || (g.item.start != null && g.item.start !== g.start));
        if (!moved) return;
        pushUndo();
        group.forEach((g) => {
          if (g.item.t != null && g.item.t !== g.t) {
            if (g.kind === "event") state.edits.ops.push({ op: "modify", kind: "event", id: g.id, fields: { t: g.item.t }, base: { t: g.t } });
            else if (g.kind === "bookmark") {
              const m = state.edits.bookmarks.find((b) => b.id === g.id);
              if (m) m.t = g.item.t;
            } else if (g.kind === "note") {
              const m = state.edits.notes.find((b) => b.id === g.id);
              if (m) m.t = g.item.t;
            }
          } else if (g.item.start != null && g.item.start !== g.start) {
            const fields = { start: g.item.start, end: g.item.end };
            if (g.kind === "shot") state.edits.storyboard_ops.push({ op: "modify", id: g.id, fields, base: { start: g.start, end: g.end } });
            else state.edits.ops.push({ op: "modify", kind: g.kind, id: g.id, fields, base: { start: g.start, end: g.end } });
          }
        });
        markDirty();
        applyView();
        refreshSelectionItems();
        draw();
        renderInspector();
        refreshCount("Moved " + group.length);
        return;
      }
      if (hit.kind === "event" && hit.item.t !== orig.t) commitField(hit, "t", String(hit.item.t));
      else if ((hit.kind === "lyric_line" || hit.kind === "lyric_word" || hit.kind === "section" || hit.kind === "shot") && (hit.item.start !== orig.start || hit.item.end !== orig.end)) {
        if (hit.item.start !== orig.start) commitField(hit, "start", String(hit.item.start));
        if (hit.item.end !== orig.end) commitField(hit, "end", String(hit.item.end));
      } else if ((hit.kind === "bookmark" || hit.kind === "note") && hit.item.t !== orig.t) {
        commitField(hit, "t", String(hit.item.t));
      }
    });
    function onTimelineWheel(e) {
      const pinch = e.ctrlKey || e.metaKey;
      const touchpad = Math.abs(e.deltaX) > 0.5 || e.deltaMode === 0 && Math.abs(e.deltaY) < 40 && Math.abs(e.deltaY) % 1 !== 0;
      if (pinch) {
        e.preventDefault();
        const dir = e.deltaY < 0 ? 1 : -1;
        state.pxPerSec = Math.max(20, Math.min(400, state.pxPerSec + dir * 10));
        $("zoom").value = String(state.pxPerSec);
        draw();
        return;
      }
      if (e.altKey || (touchpad && Math.abs(e.deltaX) > Math.abs(e.deltaY))) {
        e.preventDefault();
        const dx = e.altKey ? e.deltaY : e.deltaX;
        state.scrollSec = Math.max(0, state.scrollSec + (dx > 0 ? 0.35 : -0.35) * (Math.abs(dx) > 40 ? 2 : 1));
        draw();
        return;
      }
      // plain wheel / vertical touchpad: let the lane list scroll
    }
    $("lane-scroll").addEventListener("wheel", onTimelineWheel, { passive: false });
    $("ruler").addEventListener("wheel", onTimelineWheel, { passive: false });
    lanes.addEventListener("mousemove", (e) => {
      const rect = lanes.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const hit = hitTest(x, y * (lanes.height / rect.height));
      const tip = $("spec-hover");
      if (hit.kind === "shot" && hit.item) {
        tip.hidden = false;
        tip.style.left = x + 12 + "px";
        tip.style.top = y + 12 + "px";
        tip.textContent = (hit.item.id || "") + " " + (hit.item.intent || hit.item.layout || "");
        return;
      }
      if (hit.kind !== "spectrum" || !state.spec) {
        tip.hidden = true;
        return;
      }
      const sample = state.spec.sampleAt(hit.track, hit.t, hit.localY, hit.h, state.pxPerSec, specOpts());
      if (!sample) {
        tip.hidden = true;
        return;
      }
      tip.hidden = false;
      tip.style.left = x + 12 + "px";
      tip.style.top = y + 12 + "px";
      tip.textContent = fmt(sample.t) + "  " + Math.round(sample.hz) + " Hz  " + sample.db.toFixed(1) + " dB";
    });
    lanes.addEventListener("mouseleave", () => {
      $("spec-hover").hidden = true;
    });
    lanes.addEventListener("mousemove", (e) => {
      if (state.drag || state.marquee) return;
      const rect = lanes.getBoundingClientRect();
      const hit = hitTest(e.clientX - rect.left, (e.clientY - rect.top) * (lanes.height / rect.height));
      if (hit.edge === "start" || hit.edge === "end") lanes.style.cursor = "ew-resize";
      else if (hit.kind && hit.kind !== "seek") lanes.style.cursor = "move";
      else lanes.style.cursor = "crosshair";
    });
    lanes.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      const rect = lanes.getBoundingClientRect();
      const hit = hitTest(e.clientX - rect.left, (e.clientY - rect.top) * (lanes.height / rect.height));
      if (hit.kind && hit.kind !== "seek" && !isSel(hit.id)) setSelection([hit]);
      showContextMenu(e.clientX, e.clientY);
    });
    window.addEventListener("mousedown", (e) => {
      if ($("ctx-menu") && !$("ctx-menu").contains(e.target)) $("ctx-menu").hidden = true;
    });

    window.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        e.stopPropagation();
        if (e.shiftKey) {
          if (state.redo.length) {
            state.undo.push(clone(state.edits));
            state.edits = state.redo.pop();
            applyView();
            if (window.EditorMania) window.EditorMania.refresh();
            draw();
            renderInspector();
          }
        } else if (state.undo.length) {
          state.redo.push(clone(state.edits));
          state.edits = state.undo.pop();
          applyView();
          if (window.EditorMania) window.EditorMania.refresh();
          draw();
          renderInspector();
        }
        return;
      }
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if (!(e.ctrlKey || e.metaKey)) return;
      }
      if (window.EditorMania && window.EditorMania.onKey && window.EditorMania.onKey(e, true)) return;
      if (e.code === "Space") {
        e.preventDefault();
        playPause();
      } else if (e.key === "1" && !e.shiftKey && !e.ctrlKey && !e.altKey) setTab("music");
      else if (e.key === "2" && !e.shiftKey && !e.ctrlKey && !e.altKey) setTab("timing");
      else if (e.key === "3" && !e.shiftKey && !e.ctrlKey && !e.altKey) setTab("scene");
      else if (e.key === "?" || (e.shiftKey && e.key === "/")) $("help").showModal();
      else if (state.tab === "scene" && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
        e.preventDefault();
        const rows = filteredShotRows();
        if (!rows.length) return;
        let idx = rows.findIndex((r) => state.selected && r.id === state.selected.id);
        if (idx < 0) idx = 0;
        else idx = Math.max(0, Math.min(rows.length - 1, idx + (e.key === "ArrowDown" ? 1 : -1)));
        selectShot(rows[idx].id, true);
        const scroll = $("shot-scroll");
        const top = idx * ROW_SAFE();
        if (top < scroll.scrollTop) scroll.scrollTop = top;
        if (top + ROW_SAFE() > scroll.scrollTop + scroll.clientHeight) scroll.scrollTop = top + ROW_SAFE() - scroll.clientHeight;
      } else if (state.tab === "scene" && e.key === "Enter" && state.selected && state.selected.kind === "shot") {
        const field = $("inspect-form").querySelector("input, textarea, select");
        if (field) field.focus();
      } else if (e.key === "ArrowLeft") seek(state.time - (e.shiftKey ? 1 : 0.1));
      else if (e.key === "ArrowRight") seek(state.time + (e.shiftKey ? 1 : 0.1));
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b" && e.shiftKey) {
        const near = (state.edits.bookmarks || []).find((b) => Math.abs(b.t - state.time) < 2);
        if (near) {
          pushUndo();
          state.edits.bookmarks = state.edits.bookmarks.filter((b) => b.id !== near.id);
          markDirty();
          applyView();
          draw();
        }
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        addBookmark();
      } else if ((e.ctrlKey || e.metaKey) && e.key === "ArrowRight") {
        const next = (state.edits.bookmarks || []).map((b) => b.t).filter((t) => t > state.time + 0.01).sort((a, b) => a - b)[0];
        if (next != null) seek(next);
      } else if ((e.ctrlKey || e.metaKey) && e.key === "ArrowLeft") {
        const prev = (state.edits.bookmarks || []).map((b) => b.t).filter((t) => t < state.time - 0.01).sort((a, b) => b - a)[0];
        if (prev != null) seek(prev);
      } else if ((e.ctrlKey || e.metaKey) && e.key === "ArrowUp") {
        state.rate = Math.min(1, state.rate + 0.25);
        $("rate").value = String(state.rate);
        audio.playbackRate = state.rate;
      } else if ((e.ctrlKey || e.metaKey) && e.key === "ArrowDown") {
        state.rate = Math.max(0.25, state.rate - 0.25);
        $("rate").value = String(state.rate);
        audio.playbackRate = state.rate;
      } else if (e.shiftKey && "12345".indexOf(e.key) >= 0) {
        const map = { 1: 1, 2: 2, 3: 4, 4: 8, 5: 3 };
        state.snap = map[e.key];
        $("snap").value = String(state.snap);
      } else if ((e.key === "a" || e.key === "Enter") && !e.ctrlKey && !e.metaKey) {
        if (state.tab === "music" && window.EditorMania) window.EditorMania.placeAtPlayhead();
        else addEvent();
      }
      else if (e.key === "i") setLoopEdge("in");
      else if (e.key === "o") setLoopEdge("out");
      else if (e.key === "l" && !e.ctrlKey) toggleLoop();
      else if (e.key === "j") nudge(-1);
      else if (e.key === "k") nudge(1);
      else if (e.key === "m") addNote();
      else if (e.key === "[") seek(Math.max(0, state.time - 1));
      else if (e.key === "]") seek(state.time + 1);
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "a") {
        e.preventDefault();
        selectAllActive();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "c") {
        e.preventDefault();
        copySelection(false);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "x") {
        e.preventDefault();
        copySelection(true);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
        e.preventDefault();
        let shift = 0;
        if (e.shiftKey) {
          const raw = window.prompt("Lane shift", "1");
          shift = Number(raw || 0);
        }
        pasteSelection(shift, false);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") {
        e.preventDefault();
        copySelection(false);
        pasteSelection(0, true);
      } else if (e.key === "Q" && e.shiftKey && !e.ctrlKey && !e.metaKey) {
        quantizeSelection();
      } else if (e.key === "Delete" || e.key === "Backspace") {
        if (tag !== "INPUT" && tag !== "TEXTAREA") deleteSelected();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        if (state.redo.length) {
          state.undo.push(clone(state.edits));
          state.edits = state.redo.pop();
          applyView();
          if (window.EditorMania) window.EditorMania.refresh();
          draw();
          renderInspector();
        }
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveEdits().catch((err) => setStatus(String(err.message || err)));
      }
    });

    window.addEventListener("dragover", (e) => {
      e.preventDefault();
      document.body.classList.add("is-drop");
    });
    window.addEventListener("dragleave", () => document.body.classList.remove("is-drop"));
    window.addEventListener("drop", (e) => {
      e.preventDefault();
      document.body.classList.remove("is-drop");
      if (e.dataTransfer && e.dataTransfer.files) {
        ingestFiles(e.dataTransfer.files).catch((err) => setStatus(String(err.message || err)));
      }
    });
    window.addEventListener("beforeunload", (e) => {
      if (state.dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    });
    window.addEventListener("resize", draw);
    audio.addEventListener("ended", () => {
      state.playing = false;
      $("btn-play").textContent = "▶";
      $("btn-play").setAttribute("aria-label", "Play");
    });
  }

  async function boot() {
    document.body.classList.add("no-project", "tab-music");
    window.__editor = {
      state,
      setTab,
      saveEdits,
      exportHandoff,
      addEvent,
      addBookmark,
      applyView,
      draw,
      seek,
      snapTime,
      renderInspector,
      refreshCount,
      deleteSelected,
      showContextMenu,
    };
    bind();
    requestAnimationFrame(onFrame);
    if (state.mode === "server") {
      try {
        const meta = await fetch("/api/project").then((r) => r.json());
        if (meta.ok) await loadServerProject();
        else setStatus("Open a project folder with serve.py");
      } catch (err) {
        if (!state.amap) setStatus("Server project not loaded; drop files or start serve.py with a folder");
      }
    } else {
      setStatus("No-server mode: drop a project folder or choose files");
    }
  }

  boot();
})();
