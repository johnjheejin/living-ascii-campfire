export const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

export function ease(lo, hi, x) {
  const t = clamp((x - lo) / (hi - lo), 0, 1);
  return t * t * (3 - 2 * t);
}

export function springLevel(from, target, elapsed) {
  const t = Math.max(0, elapsed);
  const frequency = Math.PI / (target ? 100 : 145);
  const decay = .75 * frequency;
  const x = from.level - target;
  const y = (from.velocity + decay * x) / frequency;
  const cos = Math.cos(frequency * t);
  const sin = Math.sin(frequency * t);
  const envelope = Math.exp(-decay * t);
  const offset = envelope * (x * cos + y * sin);
  const velocity = envelope * frequency * (y * cos - x * sin) - decay * offset;
  if (envelope * Math.hypot(x, y) < .002) return {level: target, velocity: 0};
  return {level: target + offset, velocity};
}

export function flameScale({level, velocity}) {
  const shape = 1.55 * (level - clamp(level, 0, 1));
  const stretch = clamp(10 * velocity, -.22, .22);
  return {
    width: 1 + .25 * level - .75 * stretch - shape,
    height: 1 + .23 * level + stretch + shape,
  };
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
