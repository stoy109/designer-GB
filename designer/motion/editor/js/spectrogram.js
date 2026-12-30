/* Client STFT spectrogram with zoom-level cache and canvas tiles. */
(function (global) {
  "use strict";

  const NFFT = 1024;
  const TILE = 256;

  function hopForZoom(pxPerSec, sampleRate) {
    const samplesPerPx = sampleRate / Math.max(20, pxPerSec);
    let hop = 128;
    while (hop * 2 < samplesPerPx && hop < 2048) hop *= 2;
    return hop;
  }

  function SpectrogramBank() {
    this.tracks = {};
  }

  SpectrogramBank.prototype.setTrack = function (id, samples, sampleRate) {
    this.tracks[id] = {
      samples: samples,
      sampleRate: sampleRate,
      cache: {},
    };
  };

  SpectrogramBank.prototype.ensure = function (id, hop) {
    const track = this.tracks[id];
    if (!track) return null;
    const key = String(hop);
    if (track.cache[key]) return track.cache[key];
    const samples = track.samples;
    const n = samples.length;
    const win = global.EditorFFT.hann(NFFT);
    const bins = NFFT >> 1;
    const frames = Math.max(1, Math.floor((n - NFFT) / hop) + 1);
    const data = new Float32Array(frames * bins);
    const re = new Float32Array(NFFT);
    const im = new Float32Array(NFFT);
    for (let f = 0; f < frames; f++) {
      const off = f * hop;
      for (let i = 0; i < NFFT; i++) {
        const s = off + i < n ? samples[off + i] : 0;
        re[i] = s * win[i];
        im[i] = 0;
      }
      global.EditorFFT.fft(re, im);
      for (let b = 0; b < bins; b++) {
        const mag = Math.sqrt(re[b] * re[b] + im[b] * im[b]) / NFFT;
        data[f * bins + b] = 20 * Math.log10(mag + 1e-12);
      }
    }
    const spec = {
      hop: hop,
      bins: bins,
      frames: frames,
      sampleRate: track.sampleRate,
      data: data,
      tiles: {},
    };
    track.cache[key] = spec;
    return spec;
  };

  function colorAt(db, gain, contrast) {
    const lut = global.INFERNO_RGB;
    let x = (db + 90 + gain) / 90;
    x = (x - 0.5) * contrast + 0.5;
    if (x < 0) x = 0;
    if (x > 1) x = 1;
    const i = Math.max(0, Math.min(255, Math.round(x * 255))) * 3;
    return [lut[i], lut[i + 1], lut[i + 2]];
  }

  function freqToY(hz, h, fMin, fMax) {
    const lo = Math.log(Math.max(20, fMin));
    const hi = Math.log(Math.max(fMin + 1, fMax));
    const v = Math.log(Math.max(fMin, Math.min(fMax, hz)));
    return h - 1 - ((v - lo) / (hi - lo)) * (h - 1);
  }

  function yToFreq(y, h, fMin, fMax) {
    const lo = Math.log(Math.max(20, fMin));
    const hi = Math.log(Math.max(fMin + 1, fMax));
    const t = 1 - y / Math.max(1, h - 1);
    return Math.exp(lo + t * (hi - lo));
  }

  SpectrogramBank.prototype.draw = function (ctx, id, y, h, width, scrollSec, pxPerSec, opts, destX) {
    destX = destX || 0;
    const track = this.tracks[id];
    if (!track) return;
    const hop = hopForZoom(pxPerSec, track.sampleRate);
    const spec = this.ensure(id, hop);
    if (!spec) return;
    const gain = opts.gain;
    const contrast = opts.contrast;
    const fMin = opts.fMin;
    const fMax = Math.min(opts.fMax, track.sampleRate / 2);
    const tileKey = [hop, Math.round(scrollSec * 100), Math.round(pxPerSec), gain, contrast, fMin, fMax, width, h].join(":");
    if (spec.tiles[tileKey]) {
      ctx.putImageData(spec.tiles[tileKey], destX, y);
      return;
    }
    const img = ctx.createImageData(width, h);
    const px = img.data;
    const nyquist = track.sampleRate / 2;
    for (let x = 0; x < width; x++) {
      const t = scrollSec + x / pxPerSec;
      const sample = t * track.sampleRate;
      const frame = Math.max(0, Math.min(spec.frames - 1, Math.floor(sample / hop)));
      for (let row = 0; row < h; row++) {
        const hz = yToFreq(row, h, fMin, fMax);
        const bin = Math.max(0, Math.min(spec.bins - 1, Math.round((hz / nyquist) * (spec.bins - 1))));
        const db = spec.data[frame * spec.bins + bin];
        const rgb = colorAt(db, gain, contrast);
        const o = (row * width + x) * 4;
        px[o] = rgb[0];
        px[o + 1] = rgb[1];
        px[o + 2] = rgb[2];
        px[o + 3] = 255;
      }
    }
    spec.tiles[tileKey] = img;
    const keys = Object.keys(spec.tiles);
    if (keys.length > 12) delete spec.tiles[keys[0]];
    ctx.putImageData(img, destX, y);
  };

  SpectrogramBank.prototype.sampleAt = function (id, t, y, h, pxPerSec, opts) {
    const track = this.tracks[id];
    if (!track) return null;
    const hop = hopForZoom(pxPerSec, track.sampleRate);
    const spec = this.ensure(id, hop);
    if (!spec) return null;
    const sample = t * track.sampleRate;
    const frame = Math.max(0, Math.min(spec.frames - 1, Math.floor(sample / hop)));
    const fMax = Math.min(opts.fMax, track.sampleRate / 2);
    const hz = yToFreq(y, h, opts.fMin, fMax);
    const nyquist = track.sampleRate / 2;
    const bin = Math.max(0, Math.min(spec.bins - 1, Math.round((hz / nyquist) * (spec.bins - 1))));
    return { t: t, hz: hz, db: spec.data[frame * spec.bins + bin] };
  };

  global.EditorSpectrogram = {
    Bank: SpectrogramBank,
    hopForZoom: hopForZoom,
    yToFreq: yToFreq,
    freqToY: freqToY,
    TILE: TILE,
  };
})(window);
