import {clamp, ease, flameScale, springLevel, tonguePop} from "./stoke.mjs";

const button = document.querySelector("#campfire");
const canvas = button.querySelector("canvas");
const hint = document.querySelector("#hint");
const ctx = canvas.getContext("2d");
const motion = matchMedia("(prefers-reduced-motion: reduce)");
const assets = new Map();
const sparks = [];
const start = performance.now();
const sparkColors = ["#fff3ad", "#ffaf49", "#f47132", "#bf4937"];
const sparkChars = ["*", "+", "'", "."];
const random = (lo, hi) => lo + Math.random() * (hi - lo);
let scene, requestedLayout, tips = [], glyphs, glyphIds;
let held, released, coal;

function fireLevel(now) {
  const transition = held ?? released;
  return transition ? springLevel(transition.from, held ? 1 : 0, now - transition.since) :
    {level: 0, velocity: 0};
}

async function readSheet(layout) {
  const image = new Image();
  image.src = new URL(`./${layout}.png${layout === "desktop" ? "?v=2" : ""}`, import.meta.url);
  await image.decode();
  const data = document.createElement("canvas");
  data.width = image.width;
  data.height = image.height;
  const reader = data.getContext("2d");
  reader.drawImage(image, 0, 0);
  return { stride: data.width * 4, pixels: reader.getImageData(0, 0, data.width, data.height).data };
}

function fit() {
  if (!scene) return;
  const {width, height} = scene;
  const scale = Math.min(button.clientWidth / width, button.clientHeight / height);
  canvas.style.width = `${Math.floor(width * scale)}px`;
  canvas.style.height = `${Math.floor(height * scale)}px`;
  canvas.style.top = scene.desktop ? `${(button.clientHeight - height * scale) * (scene.base / height - .5)}px` : "";
}

async function resize() {
  const layout = button.clientWidth / button.clientHeight >= 1.2 ? "desktop" : "phone";
  fit();
  if (layout === requestedLayout) return;
  requestedLayout = layout;
  try {
    if (!assets.has(layout)) assets.set(layout, readSheet(layout));
    const sheet = await assets.get(layout);
    if (layout !== requestedLayout) return;
    scene = {...metadata.layouts[layout], ...sheet, desktop: layout === "desktop"};
    canvas.width = scene.width;
    canvas.height = scene.height;
    sparks.length = 0;
    held = released = coal = null;
    tips = [];
    fit();
  } catch {
    hint.textContent = "Could not load the campfire.";
  }
}

function drawGlyph(id, col, row) {
  const {cellW, cellH, dot} = scene;
  const x = col * cellW + Math.floor((cellW - 5 * dot) / 2);
  const y = row * cellH + Math.floor((cellH - 7 * dot) / 2);
  const shape = glyphs[id];
  for (let gy = 0; gy < shape.length; gy++) {
    for (let gx = 0; gx < 5; gx++) {
      if ((shape[gy] >> (4 - gx)) & 1) {
        ctx.fillRect(x + gx * dot, y + gy * dot, dot, dot);
      }
    }
  }
}

function draw(now) {
  requestAnimationFrame(draw);
  if (!scene) return;
  const {width, height, cols, rows, cellW, cellH, base, desktop, pixels, stride} = scene;
  const frame = motion.matches ? 0 : Math.floor((now - start) * metadata.fps / 1000) % metadata.frames;
  const tile = Math.floor(frame / metadata.tiles) * rows * stride + (frame % metadata.tiles) * cols * 8;
  const spring = fireLevel(now);
  const flare = Math.max(0, spring.level);
  if (held && now >= held.nextBurst) {
    burst(now);
    held.nextBurst = now + random(105, 260);
  }
  const radius = desktop ? scene.scale * .95 : width * .27;
  const baseRow = Math.floor(base / cellH);
  const center = scene.center / cellW - .5;
  const radiusCols = radius / cellW;
  const flameRows = radius * 1.72 / cellH;
  const stretch = motion.matches ? 0 : flare;
  const {width: widthScale, height: stillHeight} = motion.matches ?
    {width: 1, height: 1} : flameScale(spring);
  const deform = widthScale !== 1 || stillHeight !== 1;
  const pops = stretch && held ? [0, 1, 2].map(i => tonguePop(now, i)) : released?.pops ?? [0, 0, 0];
  const sway = (held ?? released)?.lean ?? 0;
  const glowX = desktop ? scene.center : width / 2;
  const bg = ctx.createRadialGradient(glowX, base - radius * .28, 0, glowX, base - radius * .28, radius * 1.6);
  bg.addColorStop(0, "#120d12");
  bg.addColorStop(1, "#050811");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);
  const offsetAt = (col, row) => tile + row * stride + col * 4;
  const isFire = (col, row, offset) => row < baseRow && baseRow - row < flameRows &&
    Math.abs(col - center) < radiusCols && pixels[offset + cols * 4] &&
    pixels[offset] > 174 && pixels[offset] > pixels[offset + 2] + 42;
  const nextTips = [null, null, null];
  for (let row = 0; row < rows; row++) {
    const reach = (baseRow - row) / flameRows;
    const bend = clamp(sway, -1, 1) * radiusCols * .09 * reach;
    for (let col = 0; col < cols; col++) {
      let offset = offsetAt(col, row);
      const originalFlame = isFire(col, row, offset);
      let fire = originalFlame;
      const lateral = (col - center) / radiusCols;
      if (deform && reach > 0 && reach < Math.max(1, stillHeight + .30 * stretch) &&
          Math.abs(lateral) < Math.max(1, widthScale) + .12) {
        const side = ease(.13, .66, Math.abs(lateral));
        const pop = pops[1] * (1 - side) + pops[lateral < 0 ? 0 : 2] * side;
        const heightScale = desktop ? Math.min(1.54, stillHeight + .30 * stretch * pop) :
          stillHeight + .30 * stretch * pop;
        const sourceRow = Math.round(baseRow - (baseRow - row) / heightScale);
        const sourceCol = Math.round(center + (col - center - bend * stretch) / widthScale);
        const source = offsetAt(sourceCol, sourceRow);
        fire = isFire(sourceCol, sourceRow, source);
        if (fire) offset = source;
        else if (originalFlame) continue;
      }
      let id = pixels[offset + cols * 4];
      if (!id) continue;
      let r = pixels[offset], g = pixels[offset + 1], b = pixels[offset + 2];
      if (fire && Math.abs(lateral) < 1.25 && g > 107) {
        const tongue = lateral < -.31 ? 0 : lateral > .31 ? 2 : 1;
        const tip = nextTips[tongue];
        if (!tip) nextTips[tongue] = {row, first: col, last: col};
        else if (tip.row === row) tip.last = col;
      }
      if (fire && flare) {
        const hot = ease(115, 219, g);
        r = Math.min(255, r + 21 * flare);
        g = Math.min(255, g + (17 + 17 * hot) * flare);
        b = Math.min(242, b + (7 + 37 * hot) * flare);
        const density = hot + .25 * flare;
        if (density > .99) id = glyphIds["@"];
        else if (density > .77) id = glyphIds["#"];
        else if (density > .58) id = glyphIds["*"];
      }
      ctx.fillStyle = `rgb(${r} ${g} ${b})`;
      drawGlyph(id, col, row);
    }
  }
  tips = nextTips.filter(Boolean).map(({row, first, last}) => ({row, col: (first + last) / 2}));
  if (coal) {
    const age = now - coal.birth;
    if (age >= 128) coal = null;
    else {
      ctx.fillStyle = age < 50 ? "#ffe39c" : "#ff8b39";
      ctx.globalAlpha = 1 - ease(48, 128, age);
      drawGlyph(glyphIds[age < 50 ? "*" : "+"], coal.col, coal.row);
    }
  }
  for (let i = 0; i < sparks.length;) {
    const spark = sparks[i];
    const t = (now - spark.birth) / 1000;
    if (t >= spark.life) {
      sparks.splice(i, 1);
      continue;
    }
    i++;
    if (t < 0) continue;
    const life = t / spark.life;
    const stage = Math.min(3, Math.floor(life * 4));
    const progress = motion.matches ? .33 : life;
    const col = Math.round(spark.col + spark.drift * progress + Math.sin(spark.phase + progress * 7) * progress);
    const row = Math.round(spark.row - spark.rise * (1 - (1 - progress) ** 1.6));
    if (col < 0 || col >= cols || row < 0 || row >= rows) continue;
    ctx.globalAlpha = 1 - ease(.48, 1, life);
    ctx.fillStyle = sparkColors[stage];
    drawGlyph(glyphIds[sparkChars[stage]], col, row);
  }
  ctx.globalAlpha = 1;
}

function burst(now, first = false) {
  const {cols, base, cellW, cellH, desktop} = scene;
  const center = scene.center / cellW - .5;
  const baseRow = base / cellH;
  const spreadScale = desktop ? .56 : 1;
  const from = tips[Math.floor(Math.random() * tips.length)] ?? {col: center, row: baseRow - 13 * spreadScale};
  const count = first ? 7 : Math.floor(random(3, 8));
  const spread = Math.sign(from.col - center) || (Math.random() < .5 ? -1 : 1);
  const side = first || Math.random() < .58;
  for (let i = 0; i < count; i++) {
    const tip = first && held.near && i < 2 ? held.near : from;
    sparks.push({
      birth: now + random(0, 48), life: random(.46, .95),
      col: tip.col + random(-1.4, 1.4),
      row: tip.row + (side ? random(0, 3) : random(-1, 1)),
      drift: (side ? spread * random(4, 13) + random(-3, 3) : random(-5, 5)) * spreadScale,
      rise: (side ? random(3, 11) : random(8, 17)) * spreadScale,
      phase: random(0, Math.PI * 2),
    });
  }
  if (sparks.length > 85) sparks.splice(0, sparks.length - 85);
  if (first || Math.random() < .35) {
    coal = {birth: now, col: Math.round(center + random(-.09, .09) * cols * spreadScale),
      row: Math.round(baseRow + random(1, 3))};
  }
}

function beginHold(control, event) {
  if (!scene || held) return;
  const {width, height, cols, base, cellW, cellH, desktop} = scene;
  const center = desktop ? scene.center / cellW : cols / 2;
  const pokeWidth = desktop ? scene.scale / cellW : cols * .14;
  const box = canvas.getBoundingClientRect();
  const tap = event && box.width && box.height ? {
    col: (event.clientX - box.left) * width / box.width / cellW,
    row: (event.clientY - box.top) * height / box.height / cellH,
  } : null;
  const nearestTip = tips.length ? Math.min(...tips.map(tip => tip.row)) : base / cellH - (desktop ? 7 : 13);
  const near = tap && Math.abs(tap.col - center) < pokeWidth &&
    tap.row > nearestTip - 2 && tap.row < base / cellH + 1 ? tap : null;
  const now = performance.now();
  held = {control, since: now, from: fireLevel(now), nextBurst: now + random(95, 165), near,
    lean: near ? clamp((near.col - center) / (desktop ? pokeWidth : cols * .13), -1, 1) : 0};
  released = null;
  burst(now, true);
}

function endHold(control, cancelled = false) {
  if (!held || (control != null && control !== held.control)) return;
  const now = performance.now();
  const current = fireLevel(now);
  const from = !cancelled && current.level < .33 ? {level: .33, velocity: 0} : current;
  released = {since: now, from, lean: held.lean,
    pops: [0, 1, 2].map(i => tonguePop(now, i))};
  held = null;
}

button.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || !event.isPrimary) return;
  beginHold(event.pointerId, event);
});
window.addEventListener("pointerup", (event) => endHold(event.pointerId));
window.addEventListener("pointercancel", (event) => endHold(event.pointerId, true));
button.addEventListener("pointerleave", (event) => endHold(event.pointerId, true));
button.addEventListener("contextmenu", (event) => event.preventDefault());
window.addEventListener("blur", () => endHold(null, true));
button.addEventListener("keydown", (event) => {
  if (![" ", "Enter"].includes(event.key)) return;
  event.preventDefault();
  if (!event.repeat) beginHold(event.key);
});
button.addEventListener("keyup", (event) => {
  if (![" ", "Enter"].includes(event.key)) return;
  event.preventDefault();
  endHold(event.key);
});
button.addEventListener("blur", () => {
  if (typeof held?.control === "string") endHold(held.control, true);
});

let metadata;
try {
  const response = await fetch(new URL("./scene.json?v=2", import.meta.url));
  if (!response.ok) throw new Error("Missing scene metadata");
  metadata = await response.json();
  glyphs = metadata.glyphs.map(([, shape]) => shape);
  glyphIds = Object.fromEntries(metadata.glyphs.map(([char], id) => [char, id]));
  window.addEventListener("resize", resize);
  await resize();
  requestAnimationFrame(draw);
} catch {
  hint.textContent = "Could not load the campfire. Serve the web folder over HTTP.";
}
