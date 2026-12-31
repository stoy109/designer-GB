/* Chart model for the mania editor. Classic script, no modules. */
(function () {
  "use strict";

  const DRUM_LANES = ["kick", "snare", "hat", "tom", "cymbal"];

  function uid(prefix) {
    return prefix + ":" + Date.now().toString(36) + ":" + Math.random().toString(36).slice(2, 7);
  }

  function emptyChart(id, name, tags, keys, lanes, route, stem) {
    return {
      id: id,
      name: name,
      tags: tags,
      tag_text: "",
      stem: stem || "",
      route: route,
      keys: keys,
      lanes: lanes,
      notes: [],
      comment: "",
      visible: true,
      mute: false,
    };
  }

  function laneFor(event, chart) {
    const typ = String(event.type || "");
    const lanes = chart.lanes || [];
    const idx = lanes.indexOf(typ);
    if (idx >= 0) return idx;
    if (typ === "crash" && lanes.indexOf("cymbal") >= 0) return lanes.indexOf("cymbal");
    if (typ === "untranscribed_vocal" && lanes.length > 1) return 1;
    if (typ === "chart_kiai") return Math.min(1, chart.keys - 1);
    if (typ === "chart_stream") return Math.min(2, chart.keys - 1);
    const hz = Number(event.hz || event.freq || 0);
    if (hz > 0) {
      const band = Math.max(0, Math.min(chart.keys - 1, Math.floor(Math.log2(Math.max(40, hz) / 40))));
      return band % chart.keys;
    }
    return 0;
  }

  function chartsFromEvents(events) {
    const drums = emptyChart("chart:drums", "Drums", ["drums"], 5, DRUM_LANES.slice(), "auto", "drums");
    const chops = emptyChart("chart:chops", "Vocal chops", ["chops"], 2, ["chop", "untranscribed"], "auto", "vocals");
    const osu = emptyChart("chart:osu", "Chart", ["other"], 3, ["note", "kiai", "stream"], "auto", "chart");
    const fills = emptyChart("chart:fills", "Fills", ["drums"], 2, ["fill", "burst"], "auto", "drums");
    const gaps = emptyChart("chart:gaps", "Gaps", ["fx"], 2, ["gap", "release"], "auto", "mix");
    (events || []).forEach((event, i) => {
      const typ = String(event.type || "");
      if (["section", "drop", "lyric", "beat", "downbeat"].indexOf(typ) >= 0) return;
      let target = null;
      if (["kick", "snare", "hat", "tom", "crash", "hit"].indexOf(typ) >= 0) target = drums;
      else if (typ === "vocal_chop" || typ === "untranscribed_vocal") target = chops;
      else if (typ.indexOf("chart") === 0) target = osu;
      else if (typ === "fill_hit" || typ === "burst" || typ === "fill_release") target = fills;
      else if (typ === "gap" || typ === "gap_shot" || typ === "dropout") target = gaps;
      if (!target) return;
      const lane = laneFor(event, target);
      const t = Number(event.t || 0);
      target.notes.push({
        id: event.id || target.id + ":n:" + t.toFixed(3) + ":" + lane + ":" + i,
        t: t,
        lane: lane,
        end: event.end == null ? null : Number(event.end),
        strength: event.strength,
        tier: event.tier,
        tag: typ,
      });
    });
    return [drums, chops, osu, fills, gaps].filter((c) => c.notes.length);
  }

  function applyOps(charts, ops) {
    const byId = {};
    charts.forEach((c) => {
      byId[c.id] = c;
    });
    (ops || []).forEach((op) => {
      if (op.op === "add_chart") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || op.id;
        if (!byId[data.id]) {
          charts.push(data);
          byId[data.id] = data;
        }
        return;
      }
      const chart = byId[op.chart];
      if (!chart) return;
      chart.notes = chart.notes || [];
      if (op.op === "add") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || op.id;
        if (!chart.notes.some((n) => n.id === data.id)) chart.notes.push(data);
      } else if (op.op === "remove") {
        chart.notes = chart.notes.filter((n) => n.id !== op.id);
      } else if (op.op === "modify") {
        chart.notes.forEach((n) => {
          if (n.id === op.id) Object.assign(n, op.fields || {}, { source: "human" });
        });
      } else if (op.op === "modify_chart") {
        Object.assign(chart, op.fields || {});
      }
    });
    charts.forEach((c) => (c.notes || []).sort((a, b) => a.t - b.t || a.lane - b.lane));
    return charts;
  }

  function columnX(lane, keys) {
    return Math.floor((lane + 0.5) * 512 / Math.max(1, keys));
  }

  function writeOsu(chart, bpm, audioName, title, points) {
    const keys = chart.keys || 4;
    const list = points && points.length ? points : [{ offset: 0, bpm: bpm || 120, meter: 4 }];
    const lines = [
      "osu file format v14",
      "",
      "[General]",
      "AudioFilename: " + (audioName || "master.wav"),
      "Mode: 3",
      "",
      "[Metadata]",
      "Title:" + (title || "chart"),
      "Artist:unknown",
      "Creator:chart-editor",
      "Version:" + (chart.name || "mania"),
      "",
      "[Difficulty]",
      "CircleSize:" + keys,
      "OverallDifficulty:5",
      "HPDrainRate:5",
      "ApproachRate:5",
      "",
      "[TimingPoints]",
      "",
      "[HitObjects]",
    ];
    const timingAt = lines.indexOf("[HitObjects]");
    const rows = list.map((point) => {
      const beat = 60000 / Math.max(1, Number(point.bpm) || 120);
      const ms = Math.round((Number(point.offset) || 0) * 1000);
      return ms + "," + beat.toFixed(3) + "," + (point.meter || 4) + ",1,0,100,1,0";
    });
    lines.splice(timingAt, 0, ...rows, "");
    (chart.notes || []).forEach((note) => {
      const x = columnX(note.lane || 0, keys);
      const t = Math.round((note.t || 0) * 1000);
      if (note.end != null && note.end > note.t) {
        lines.push(x + ",192," + t + ",128,0," + Math.round(note.end * 1000) + ":0:0:0:0:");
      } else {
        lines.push(x + ",192," + t + ",1,0,0:0:0:0:");
      }
    });
    return lines.join("\n") + "\n";
  }

  function parseOsu(text) {
    let mode = 0;
    let keys = 4;
    let section = "";
    const notes = [];
    String(text || "").split(/\r?\n/).forEach((raw) => {
      const line = raw.trim();
      if (line.charAt(0) === "[") {
        section = line;
        return;
      }
      if (section === "[General]" && line.indexOf("Mode:") === 0) mode = Number(line.split(":")[1] || 0);
      if (section === "[Difficulty]" && line.indexOf("CircleSize:") === 0) keys = Math.max(1, Math.round(Number(line.split(":")[1] || 4)));
      if (section === "[HitObjects]" && line) {
        const parts = line.split(",");
        if (parts.length < 5) return;
        const x = Number(parts[0]);
        const t = Number(parts[2]) / 1000;
        const typ = Number(parts[3]);
        let lane = Math.max(0, Math.min(keys - 1, Math.floor(x * keys / 512)));
        let end = null;
        if (typ & 128 && parts.length >= 6) end = Number(String(parts[5]).split(":")[0]) / 1000;
        if (mode !== 3) lane = lane % 4;
        notes.push({ t: t, lane: lane, end: end, tag: "osu" });
      }
    });
    if (!notes.length) return null;
    const useKeys = mode === 3 ? keys : 4;
    const chart = emptyChart("chart:imported", "Imported osu", ["other"], useKeys, Array.from({ length: useKeys }, (_, i) => "lane" + (i + 1)), "auto");
    notes.forEach((note, i) => {
      note.id = chart.id + ":n:" + note.t.toFixed(3) + ":" + note.lane + ":" + i;
      chart.notes.push(note);
    });
    return chart;
  }

  function mapLane(note, fromChart, toChart) {
    const fromTag = (fromChart.lanes || [])[note.lane];
    const toLanes = toChart.lanes || [];
    if (fromTag) {
      const idx = toLanes.indexOf(fromTag);
      if (idx >= 0) return idx;
    }
    return Math.max(0, Math.min((toChart.keys || 1) - 1, note.lane || 0));
  }

  window.EditorCharts = {
    uid: uid,
    emptyChart: emptyChart,
    chartsFromEvents: chartsFromEvents,
    applyOps: applyOps,
    writeOsu: writeOsu,
    parseOsu: parseOsu,
    mapLane: mapLane,
  };
})();
