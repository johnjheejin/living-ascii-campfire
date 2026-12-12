export const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

export function ease(lo, hi, x) {
  const t = clamp((x - lo) / (hi - lo), 0, 1);
  return t * t * (3 - 2 * t);
}

export function pressLevel(from, elapsed) {
  return from + (1 - from) * ease(0, 200, elapsed);
}

export function releaseLevel(from, elapsed) {
  return from * (1 - ease(0, 350, elapsed));
}

export function tonguePop(now, tongue) {
  const t = now / [68, 79, 61][tongue];
  const step = Math.floor(t);
  const noise = i => {
    const value = Math.sin(i * 12.9898 + tongue * 4.1414) * 43758.5453;
    return value - Math.floor(value);
  };
  const a = noise(step);
  return a + (noise(step + 1) - a) * ease(0, 1, t - step);
}
