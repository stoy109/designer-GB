/* Virtualized scene shot list. Classic script. */
(function (global) {
  "use strict";

  const ROW_H = 28;
  const COLS = [
    ["id", "ID"],
    ["range", "Start-end"],
    ["dur", "Duration"],
    ["intent", "Intent"],
    ["lyric", "Lyric"],
    ["layout", "Layout"],
    ["camera", "Camera"],
    ["effects", "Effects"],
    ["transition", "In/out"],
    ["triggers", "Triggers"],
    ["flags", "Flags"],
  ];

  function beatLen(amap, t) {
    const beats = (amap && amap.beats) || [];
    if (beats.length < 2) return 0.5;
    let k = 0;
    for (let i = 0; i < beats.length; i++) {
      if (beats[i] <= t) k = i;
      else break;
    }
    k = Math.min(Math.max(k, 0), beats.length - 2);
    return Math.max(0.001, beats[k + 1] - beats[k]);
  }

  function burstSpans(amap) {
    const spans = [];
    ((amap && (amap.fills || amap.drum_bursts)) || []).forEach((fill) => {
      const start = Number(fill.start || fill.start_s || 0);
      const end = Number(fill.end || fill.end_s || start);
      const dur = fill.duration_s != null ? Number(fill.duration_s) : Math.max(0, end - start);
      if (String(fill.kind || "") === "burst" || dur <= 1.2 + 1e-6) spans.push([start, end]);
    });
    return spans;
  }

  function inBurst(t, spans) {
    return spans.some((s) => t >= s[0] - 1e-6 && t <= s[1] + 1e-6);
  }

  function camText(cam) {
    if (!cam) return "";
    if (typeof cam === "string") return cam;
    return [cam.move, cam.easing, cam.framing].filter(Boolean).join(" / ");
  }

  function listText(v) {
    if (Array.isArray(v)) return v.join(", ");
    return v ? String(v) : "";
  }

  function transText(tr) {
    if (!tr) return "";
    if (typeof tr === "string") return tr;
    return (tr.in || "cut") + " / " + (tr.out || "cut");
  }

  global.ShotList = {
    ROW_H: ROW_H,
    COLS: COLS,
    beatLen: beatLen,
    burstSpans: burstSpans,
    inBurst: inBurst,
    camText: camText,
    listText: listText,
    transText: transText,
  };
})(window);
