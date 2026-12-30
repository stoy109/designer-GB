import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame} from 'remotion';

export const CLAMP = {
  extrapolateLeft: 'clamp' as const,
  extrapolateRight: 'clamp' as const,
};

/** Video camera curves. Do not replace UI easing tokens with these. */
export const EZ = {
  relay: Easing.bezier(0.42, 0.0, 0.439, 1.0),
  settle: Easing.bezier(0.42, 0.0, 0.58, 1.0),
};

export const add = (
  f: number,
  start: number,
  end: number,
  delta: number,
  easing: (t: number) => number = EZ.relay
): number => interpolate(f, [start, end], [0, delta], {easing, ...CLAMP});

export type CamMove = {
  s: number; // start frame; for a connected move, start at 65–84% of the previous segment
  e: number;
  dx?: number;
  dy?: number;
  ds?: number;
  dr?: number;
  ez?: (t: number) => number;
};

/** Sum additive camera displacements so connected moves keep momentum. */
export const evalCamChain = (
  f: number,
  moves: CamMove[],
  base: {x?: number; y?: number; s?: number; r?: number} = {}
) => {
  let x = base.x ?? 0;
  let y = base.y ?? 0;
  let s = base.s ?? 1;
  let r = base.r ?? 0;
  for (const m of moves) {
    const ez = m.ez ?? EZ.relay;
    if (m.dx) x += add(f, m.s, m.e, m.dx, ez);
    if (m.dy) y += add(f, m.s, m.e, m.dy, ez);
    if (m.ds) s += add(f, m.s, m.e, m.ds, ez);
    if (m.dr) r += add(f, m.s, m.e, m.dr, ez);
  }
  return {x, y, s, r};
};

export const useF = (sceneStartFrame: number): number => {
  const globalFrame = useCurrentFrame();
  return globalFrame - sceneStartFrame;
};

let _measureCtx: CanvasRenderingContext2D | null = null;
export const measureTextWidth = (text: string, font: string): number => {
  if (typeof document === 'undefined') {
    return text.length * 36;
  }
  if (!_measureCtx) {
    _measureCtx = document.createElement('canvas').getContext('2d');
  }
  if (!_measureCtx) return text.length * 36;
  _measureCtx.font = font;
  return _measureCtx.measureText(text).width;
};

/**
 * Crossfade without a flash: the outgoing scene stays opaque underneath
 * while the incoming scene above fades in. Render incoming after outgoing.
 */
export const Trans: React.FC<{
  f: number;
  dur: number;
  overlap?: number;
  incoming?: boolean;
  children: React.ReactNode;
}> = ({f, dur, overlap = 8, incoming = false, children}) => {
  if (f < -2 || f > dur + overlap + 2) return null;
  const inP = interpolate(f, [0, overlap], [0, 1], {easing: EZ.settle, ...CLAMP});
  const opacity = incoming ? inP : 1;
  return <AbsoluteFill style={{opacity}}>{children}</AbsoluteFill>;
};
