const button = document.querySelector("#campfire");
const canvas = button.querySelector("canvas");
const hint = document.querySelector("#hint");
const ctx = canvas.getContext("2d");
const motion = matchMedia("(prefers-reduced-motion: reduce)");
const assets = new Map();
const sparks = [];
const pokes = [];
const start = performance.now();
const sparkColors = ["#fff3ad", "#ffaf49", "#f47132", "#bf4937"];
const sparkChars = ["*", "+", "'", "."];
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
let scene, currentLayout, tip, glyphs, glyphIds;

function ease(lo, hi, x) {
  const t = clamp((x - lo) / (hi - lo), 0, 1);
  return t * t * (3 - 2 * t);
}

async function readSheet(layout) {
  const image = new Image();
  image.src = new URL(`./${layout}.png`, import.meta.url);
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
}

async function resize() {
  const layout = button.clientHeight > button.clientWidth ? "phone" : "desktop";
  if (layout === currentLayout) {
    fit();
    return;
  }
  currentLayout = layout;
  try {
    if (!assets.has(layout)) assets.set(layout, readSheet(layout));
    const sheet = await assets.get(layout);
    if (layout !== currentLayout) return;
    scene = {...metadata.layouts[layout], ...sheet, base: metadata.layouts[layout].height * (layout === "phone" ? .715 : .745)};
    canvas.width = scene.width;
    canvas.height = scene.height;
    sparks.length = 0;
    pokes.length = 0;
    tip = null;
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
  const {width, height, cols, rows, cellW, cellH, base, pixels, stride} = scene;
  const frame = motion.matches ? 0 : Math.floor((now - start) * metadata.fps / 1000) % metadata.frames;
  const tile = Math.floor(frame / metadata.tiles) * rows * stride + (frame % metadata.tiles) * cols * 8;
  let flare = 0, sway = 0;
  for (let i = pokes.length - 1; i >= 0; i--) {
    const age = (now - pokes[i].birth) / 1000;
    if (age >= 1.5) {
      pokes.splice(i, 1);
      continue;
    }
    const energy = ease(0, .10, age) * (1 - ease(.19, 1.5, age));
    flare += energy;
    sway += energy * pokes[i].lean;
  }
  flare = Math.min(1.55, flare);
  const radius = width * (currentLayout === "phone" ? .27 : .17);
  const baseRow = Math.floor(base / cellH);
  const center = (cols - 1) / 2;
  const radiusCols = radius / cellW;
  const flameRows = radius * 1.72 / cellH;
  const stretch = motion.matches ? 0 : flare;
  const widthScale = 1 + .19 * stretch;
  const heightScale = 1 + .36 * stretch;
  const bg = ctx.createRadialGradient(width / 2, base - radius * .28, 0, width / 2, base - radius * .28, radius * 1.6);
  bg.addColorStop(0, "#120d12");
  bg.addColorStop(1, "#050811");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);
  const offsetAt = (col, row) => tile + row * stride + col * 4;
  const isFire = (col, row, offset) => row < baseRow && baseRow - row < flameRows &&
    Math.abs(col - center) < radiusCols && pixels[offset + cols * 4] &&
    pixels[offset] > 174 && pixels[offset] > pixels[offset + 2] + 42;
  let nextTip = null;
  for (let row = 0; row < rows; row++) {
    const reach = (baseRow - row) / flameRows;
    const sourceRow = Math.round(baseRow - (baseRow - row) / heightScale);
    const bend = clamp(sway, -1, 1) * radiusCols * .09 * reach;
    for (let col = 0; col < cols; col++) {
      let offset = offsetAt(col, row);
      const originalFlame = isFire(col, row, offset);
      let fire = originalFlame;
      if (stretch && reach > 0 && reach < heightScale && Math.abs(col - center) < radiusCols * 1.55) {
        const sourceCol = Math.round(center + (col - center - bend) / widthScale);
        const source = offsetAt(sourceCol, sourceRow);
        fire = isFire(sourceCol, sourceRow, source);
        if (fire) offset = source;
        else if (originalFlame) continue;
      }
      let id = pixels[offset + cols * 4];
      if (!id) continue;
      let r = pixels[offset], g = pixels[offset + 1], b = pixels[offset + 2];
      if (fire && Math.abs(col - center) < radiusCols * .64 && g > 107) {
        if (!nextTip) nextTip = {row, first: col, last: col};
        else if (nextTip.row === row) nextTip.last = col;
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
  tip = nextTip ? {col: (nextTip.first + nextTip.last) / 2, row: nextTip.row} : null;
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

button.addEventListener("click", (event) => {
  if (!scene) return;
  const {width, height, cols, base, cellW, cellH} = scene;
  const box = canvas.getBoundingClientRect();
  const tap = event.detail && box.width && box.height ? {
    col: (event.clientX - box.left) * width / box.width / cellW,
    row: (event.clientY - box.top) * height / box.height / cellH,
  } : null;
  const origin = tip ?? {col: cols / 2, row: base / cellH - 13};
  const near = tap && Math.abs(tap.col - cols / 2) < cols * .14 &&
    tap.row > origin.row - 2 && tap.row < base / cellH + 1;
  const lean = near ? clamp((tap.col - cols / 2) / (cols * .13), -1, 1) : 0;
  const birth = performance.now();
  pokes.push({birth, lean});
  if (pokes.length > 8) pokes.shift();
  for (let i = 0; i < (near ? 21 : 16); i++) {
    const from = i < 16 ? origin : tap;
    sparks.push({
      birth: birth + Math.random() * 145, life: .56 + Math.random() * .71,
      col: from.col + (Math.random() - .5) * 4.5,
      row: from.row - Math.random() * 2.8,
      drift: (Math.random() - .5) * 13 + lean * 2,
      rise: 5 + Math.random() * 14,
      phase: Math.random() * Math.PI * 2,
    });
  }
  if (sparks.length > 85) sparks.splice(0, sparks.length - 85);
});

let metadata;
try {
  const response = await fetch(new URL("./scene.json", import.meta.url));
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
