/* Chart model for the music editor. Classic script, no modules. */
(function () {
  "use strict";

  const DRUM_LANES = ["kick", "snare", "hat", "tom", "cymbal"];
  const TYPE_LANE = {
    crash: "cymbal",
    hit: "kick",
    vocal_chop: "chop",
    untranscribed_vocal: "untranscribed",
    chart_note: "note",
    chart_kiai: "kiai",
    chart_stream: "stream",
    fill_hit: "fill",
    burst: "burst",
    fill_release: "burst",
    gap: "gap",
    gap_shot: "gap",
    dropout: "release",
  };
  const LANE_KEYS = {
    1: ["KeyD"],
    2: ["KeyD", "KeyK"],
    3: ["KeyD", "KeyF", "KeyJ"],
    4: ["KeyD", "KeyF", "KeyJ", "KeyK"],
    5: ["KeyD", "KeyF", "KeyJ", "KeyK", "KeyL"],
    6: ["KeyS", "KeyD", "KeyF", "KeyJ", "KeyK", "KeyL"],
    7: ["KeyS", "KeyD", "KeyF", "KeyJ", "KeyK", "KeyL", "Semicolon"],
    8: ["KeyA", "KeyS", "KeyD", "KeyF", "KeyJ", "KeyK", "KeyL", "Semicolon"],
    9: ["KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyJ", "KeyK", "KeyL", "Semicolon"],
    10: ["KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyH", "KeyJ", "KeyK", "KeyL", "Semicolon"],
  };
  const KEY_LABEL = {
    KeyA: "A", KeyS: "S", KeyD: "D", KeyF: "F", KeyG: "G", KeyH: "H",
    KeyJ: "J", KeyK: "K", KeyL: "L", Semicolon: ";",
  };

  function uid(prefix) {
    return prefix + ":" + Date.now().toString(36) + ":" + Math.random().toString(36).slice(2, 7);
  }

  function laneTags(chart) {
    return (chart && chart.lanes ? chart.lanes : []).map((lane) => (lane && typeof lane === "object" ? String(lane.tag || "") : String(lane)));
  }

  function emptyChart(id, name, tags, keys, lanes, route, stem) {
    const tagList = (lanes || []).map((lane) => (lane && typeof lane === "object" ? String(lane.tag || "") : String(lane)));
    const use = tagList.length ? tagList : Array.from({ length: Math.max(1, keys || 1) }, (_, i) => "lane" + (i + 1));
    return {
      id: id,
      name: name,
      tags: tags,
      tag: (tags && tags[0]) || "other",
      tag_text: "",
      stem: stem || "",
      route: route,
      source: route,
      keys: use.length,
      lanes: use,
      notes: [],
      comment: "",
      collapsed: false,
      hidden: false,
      muted: false,
      visible: true,
      mute: false,
    };
  }

  function normalizeChart(chart) {
    const out = JSON.parse(JSON.stringify(chart || {}));
    let tags = laneTags(out);
    if (!tags.length) {
      const keys = Math.max(1, Number(out.keys) || 1);
      tags = Array.from({ length: keys }, (_, i) => "lane" + (i + 1));
    }
    const notes = out.notes || [];
    if (notes.some((n) => Number(n.lane || 0) >= tags.length || Number(n.lane || 0) < 0)) {
      if (tags.indexOf("unassigned") < 0) tags.push("unassigned");
      const dest = tags.indexOf("unassigned");
      notes.forEach((n) => {
        const lane = Number(n.lane || 0);
        if (lane >= tags.length || lane < 0) n.lane = dest;
      });
    }
    out.lanes = tags;
    out.keys = tags.length;
    out.notes = notes;
    if (!out.tag) out.tag = (out.tags && out.tags[0]) || "other";
    if (!out.tags || !out.tags.length) out.tags = [out.tag];
    if (!out.source) out.source = out.route || "auto";
    out.collapsed = !!out.collapsed;
    out.hidden = !!(out.hidden || out.visible === false);
    out.visible = !out.hidden;
    out.muted = !!(out.muted || out.mute);
    out.mute = out.muted;
    return out;
  }

  function laneFor(event, chart) {
    const typ = String(event.type || "");
    const lanes = laneTags(chart);
    const mapped = TYPE_LANE[typ] || typ;
    const idx = lanes.indexOf(mapped);
    if (idx >= 0) return idx;
    const raw = lanes.indexOf(typ);
    if (raw >= 0) return raw;
    if (typ === "crash" && lanes.indexOf("cymbal") >= 0) return lanes.indexOf("cymbal");
    if (typ === "untranscribed_vocal" && lanes.length > 1) return 1;
    if (typ === "chart_kiai") return Math.min(1, lanes.length - 1);
    if (typ === "chart_stream") return Math.min(2, lanes.length - 1);
    const hz = Number(event.hz || event.freq || 0);
    const keys = Math.max(1, lanes.length || chart.keys || 1);
    if (hz > 0) {
      const band = Math.max(0, Math.min(keys - 1, Math.floor(Math.log2(Math.max(40, hz) / 40))));
      return band % keys;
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
        flag: event.flag,
        source: event.source || "auto",
      });
    });
    return [drums, chops, osu, fills, gaps].filter((c) => c.notes.length).map(normalizeChart);
  }

  function chartForType(charts, typ) {
    typ = String(typ || "");
    let wanted = "";
    if (["kick", "snare", "hat", "tom", "crash", "hit"].indexOf(typ) >= 0) wanted = "chart:drums";
    else if (typ === "vocal_chop" || typ === "untranscribed_vocal") wanted = "chart:chops";
    else if (typ.indexOf("chart") === 0) wanted = "chart:osu";
    else if (typ === "fill_hit" || typ === "burst" || typ === "fill_release") wanted = "chart:fills";
    else if (typ === "gap" || typ === "gap_shot" || typ === "dropout") wanted = "chart:gaps";
    return (charts || []).find((c) => c.id === wanted) || (charts && charts[0]) || null;
  }

  function migrateEventOps(charts, ops) {
    charts = (charts || []).map(normalizeChart);
    const index = {};
    charts.forEach((chart) => {
      (chart.notes || []).forEach((note) => {
        index[note.id] = { chart: chart, note: note };
      });
    });
    (ops || []).forEach((op) => {
      const kind = op.kind || op.target || "event";
      if (kind !== "event" && kind !== "") return;
      const id = String(op.id || "");
      if (op.op === "add") {
        const data = Object.assign({}, op.data || {});
        data.id = data.id || id;
        if (index[data.id]) return;
        let target = chartForType(charts, data.type);
        if (!target) {
          target = emptyChart("chart:drums", "Drums", ["drums"], 5, DRUM_LANES.slice(), "manual", "drums");
          charts.push(target);
        }
        const note = {
          id: data.id,
          t: Number(data.t || 0),
          lane: laneFor(data, target),
          end: data.end == null ? null : Number(data.end),
          strength: data.strength,
          tier: data.tier,
          tag: data.type || data.tag,
          flag: data.flag,
          source: "human",
        };
        target.notes.push(note);
        index[note.id] = { chart: target, note: note };
      } else if (op.op === "remove" || (op.op === "flag" && op.flag === "false_positive")) {
        const found = index[id];
        if (found) {
          found.chart.notes = found.chart.notes.filter((n) => n.id !== id);
          delete index[id];
        }
      } else if (op.op === "modify" && index[id]) {
        Object.assign(index[id].note, op.fields || {}, { source: "human" });
        if (op.fields && op.fields.type && !op.fields.tag) index[id].note.tag = op.fields.type;
      } else if (op.op === "flag" && index[id]) {
        index[id].note.flag = op.flag;
        index[id].note.source = "human";
      }
    });
    charts.forEach((c) => {
      c.notes = (c.notes || []).sort((a, b) => a.t - b.t || a.lane - b.lane);
      c.keys = laneTags(c).length;
    });
    return charts;
  }

  function applyOps(charts, ops) {
    charts = (charts || []).map(normalizeChart);
    const byId = {};
    charts.forEach((c) => {
      byId[c.id] = c;
    });
    (ops || []).forEach((op) => {
      if (op.op === "add_chart") {
        const data = normalizeChart(Object.assign({}, op.data || {}));
        data.id = data.id || op.id;
        if (!byId[data.id]) {
          charts.push(data);
          byId[data.id] = data;
        }
        return;
      }
      if (op.op === "remove_chart") {
        const id = op.id || op.chart;
        charts = charts.filter((c) => c.id !== id);
        delete byId[id];
        return;
      }
      if (op.op === "reorder_charts") {
        const order = op.ids || [];
        charts.sort((a, b) => {
          const ia = order.indexOf(a.id);
          const ib = order.indexOf(b.id);
          return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib);
        });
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
        const next = normalizeChart(chart);
        Object.keys(chart).forEach((k) => delete chart[k]);
        Object.assign(chart, next);
      } else if (op.op === "add_lane") {
        chart.lanes = laneTags(chart);
        chart.lanes.push(op.tag || "lane" + (chart.lanes.length + 1));
        chart.keys = chart.lanes.length;
      } else if (op.op === "remove_lane") {
        const tags = laneTags(chart);
        const lane = Number(op.lane || 0);
        if (lane < 0 || lane >= tags.length || tags.length <= 1) return;
        const moveTo = op.move_to;
        const kept = [];
        (chart.notes || []).forEach((note) => {
          let noteLane = Number(note.lane || 0);
          if (noteLane === lane) {
            if (moveTo == null) return;
            let dest = Number(moveTo);
            if (dest > lane) dest -= 1;
            note.lane = Math.max(0, dest);
            kept.push(note);
          } else {
            if (noteLane > lane) note.lane = noteLane - 1;
            kept.push(note);
          }
        });
        tags.splice(lane, 1);
        chart.lanes = tags;
        chart.keys = tags.length;
        chart.notes = kept;
      } else if (op.op === "move_lane") {
        const tags = laneTags(chart);
        const src = Number(op.from || 0);
        const dst = Number(op.to || 0);
        if (src < 0 || src >= tags.length || dst < 0 || dst >= tags.length || src === dst) return;
        const tag = tags.splice(src, 1)[0];
        tags.splice(dst, 0, tag);
        (chart.notes || []).forEach((note) => {
          const lane = Number(note.lane || 0);
          if (lane === src) note.lane = dst;
          else if (src < dst && src < lane && lane <= dst) note.lane = lane - 1;
          else if (dst < src && dst <= lane && lane < src) note.lane = lane + 1;
        });
        chart.lanes = tags;
        chart.keys = tags.length;
      }
    });
    charts = charts.map(normalizeChart);
    charts.forEach((c) => (c.notes || []).sort((a, b) => a.t - b.t || a.lane - b.lane));
    return charts;
  }

  function chartsToEvents(charts) {
    const events = [];
    (charts || []).forEach((chart) => {
      const lanes = laneTags(chart);
      const tags = chart.tags || [chart.tag || "other"];
      (chart.notes || []).forEach((note) => {
        const lane = Number(note.lane || 0);
        const laneTag = lanes[lane] || "lane" + (lane + 1);
        events.push({
          id: note.id,
          t: Number(note.t || 0),
          end: note.end,
          type: note.tag || laneTag,
          tags: [note.tag, laneTag, chart.tag_text].filter(Boolean),
          stem: chart.stem || tags[0],
          strength: note.strength == null ? 0.7 : note.strength,
          tier: note.tier == null ? 2 : note.tier,
          chart_id: chart.id,
          chart_tags: tags,
          lane: lane,
          lane_tag: laneTag,
          source: note.source || chart.route || chart.source || "auto",
          flag: note.flag,
        });
      });
    });
    events.sort((a, b) => a.t - b.t || String(a.id).localeCompare(String(b.id)));
    return events;
  }

  function serialize(charts, route, timingPoints) {
    return {
      schema_version: 2,
      route: route,
      timing_points: timingPoints || [],
      charts: (charts || []).map((chart) => {
        const item = normalizeChart(chart);
        item.keys = laneTags(item).length;
        item.lanes = laneTags(item).map((tag) => ({ tag: tag }));
        return item;
      }),
    };
  }

  function columnX(lane, keys) {
    return Math.floor((lane + 0.5) * 512 / Math.max(1, keys));
  }

  function writeOsu(chart, bpm, audioName, title, points) {
    const keys = chart.keys || laneTags(chart).length || 4;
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
    return normalizeChart(chart);
  }

  function mapLane(note, fromChart, toChart) {
    const fromTags = laneTags(fromChart);
    const toTags = laneTags(toChart);
    const fromTag = fromTags[note.lane];
    if (fromTag) {
      const idx = toTags.indexOf(fromTag);
      if (idx >= 0) return idx;
    }
    return Math.max(0, Math.min((toChart.keys || toTags.length || 1) - 1, note.lane || 0));
  }

  function laneKey(keys, lane) {
    const map = LANE_KEYS[keys] || LANE_KEYS[4];
    return map[lane] || "";
  }

  function laneKeyLabel(keys, lane) {
    return KEY_LABEL[laneKey(keys, lane)] || "";
  }

  window.EditorCharts = {
    uid: uid,
    emptyChart: emptyChart,
    normalizeChart: normalizeChart,
    laneTags: laneTags,
    chartsFromEvents: chartsFromEvents,
    migrateEventOps: migrateEventOps,
    applyOps: applyOps,
    chartsToEvents: chartsToEvents,
    serialize: serialize,
    writeOsu: writeOsu,
    parseOsu: parseOsu,
    mapLane: mapLane,
    laneKey: laneKey,
    laneKeyLabel: laneKeyLabel,
    LANE_KEYS: LANE_KEYS,
  };
})();
