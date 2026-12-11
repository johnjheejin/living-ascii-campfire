const button = document.querySelector("#campfire");
const canvas = button.querySelector("canvas");
const hint = document.querySelector("#hint");
const ctx = canvas.getContext("2d");
const motion = matchMedia("(prefers-reduced-motion: reduce)");
const assets = new Map();
const sparks = [];
const start = performance.now();
let scene, currentLayout, lastPoke = -Infinity, lean = 0;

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
    lastPoke = -Infinity;
    fit();
  } catch {
    hint.textContent = "Could not load the campfire.";
  }
}

function drawGlyph(id, x, y, dot) {
  const shape = metadata.glyphs[id];
  for (let row = 0; row < shape.length; row++) {
    for (let col = 0; col < 5; col++) {
      if ((shape[row] >> (4 - col)) & 1) {
        ctx.fillRect(Math.round(x + col * dot), Math.round(y + row * dot), dot, dot);
      }
    }
  }
}

function draw(now) {
  requestAnimationFrame(draw);
  if (!scene) return;
  const {width, height, cols, rows, cellW, cellH, dot, base, pixels, stride} = scene;
  const frame = motion.matches ? 0 : Math.floor((now - start) * metadata.fps / 1000) % metadata.frames;
  const tile = Math.floor(frame / metadata.tiles) * rows * stride + (frame % metadata.tiles) * cols * 8;
  const age = (now - lastPoke) / 1000;
  const flare = age < 1.25 ? Math.exp(-age * 3.8) : 0;
  const radius = width * (currentLayout === "phone" ? .27 : .17);
  const bg = ctx.createRadialGradient(width / 2, base - radius * .28, 0, width / 2, base - radius * .28, radius * 1.6);
  bg.addColorStop(0, `rgb(${18 + 16 * flare} 13 18)`);
  bg.addColorStop(1, "#050811");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      const offset = tile + row * stride + col * 4;
      const id = pixels[offset + cols * 4];
      if (!id) continue;
      const r = pixels[offset], g = pixels[offset + 1], b = pixels[offset + 2];
      let x = col * cellW + Math.floor((cellW - 5 * dot) / 2);
      let y = row * cellH + Math.floor((cellH - 7 * dot) / 2);
      const isFire = y < base && y > base - radius * 2.1 && Math.abs(x - width / 2) < radius &&
        r > 155 && r > b + 42;
      const boost = isFire ? flare : 0;
      if (boost && !motion.matches) {
        const span = (base - y) / radius;
        x += lean * span * boost * radius * .23;
        y -= (base - y) * boost * .32;
      }
      ctx.fillStyle = `rgb(${Math.min(255, r + 40 * boost)} ${Math.min(255, g + 28 * boost)} ${b})`;
      drawGlyph(id, x, y, dot);
    }
  }
  for (let i = sparks.length - 1; i >= 0; i--) {
    const spark = sparks[i];
    const t = (now - spark.birth) / 1000;
    if (t >= spark.life) {
      sparks.splice(i, 1);
      continue;
    }
    const progress = motion.matches ? 0 : t;
    ctx.globalAlpha = 1 - t / spark.life;
    ctx.fillStyle = spark.color;
    drawGlyph(spark.id, spark.x + spark.vx * progress, spark.y - spark.vy * progress, dot);
  }
  ctx.globalAlpha = 1;
}

button.addEventListener("click", (event) => {
  if (!scene) return;
  const {width, base, cellW, cellH} = scene;
  const box = canvas.getBoundingClientRect();
  const tap = event.detail && box.width ? (event.clientX - box.left) / box.width : .5;
  lean = Math.min(1, Math.max(-1, (tap - .5) * 4));
  const origin = width * (.5 + .085 * lean);
  lastPoke = performance.now();
  for (let i = 0; i < 34; i++) {
    sparks.push({
      birth: lastPoke, life: .39 + Math.random() * .83,
      x: origin + (Math.random() - .5) * 8 * cellW,
      y: base - (2 + Math.random() * (motion.matches ? 17 : 10)) * cellH,
      vx: (Math.random() - .5 + lean * .16) * 18 * cellW,
      vy: (7 + Math.random() * 19) * cellH,
      id: [1, 4, 7, 10][i % 4],
      color: ["#fff1ae", "#ffc768", "#ff943e", "#ed6f2c"][i % 4],
    });
  }
  if (sparks.length > 170) sparks.splice(0, sparks.length - 170);
});

let metadata;
try {
  const response = await fetch(new URL("./scene.json", import.meta.url));
  if (!response.ok) throw new Error("Missing scene metadata");
  metadata = await response.json();
  window.addEventListener("resize", resize);
  await resize();
  requestAnimationFrame(draw);
} catch {
  hint.textContent = "Could not load the campfire. Serve the web folder over HTTP.";
}
