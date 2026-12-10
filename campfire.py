import argparse
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image


FPS = 30
SECONDS = 8
FRAMES = FPS * SECONDS
SIZES = {"phone": (1290, 2796), "desktop": (1920, 1080)}
CELL_W, CELL_H = 10, 14
TAU = 2 * math.pi

# 5×7 bitmaps adapted from living-ascii; added /, \\, and | for hot strands.
GLYPHS = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 4, 0),
    ":": (0, 0, 4, 0, 0, 4, 0),
    "-": (0, 0, 0, 14, 0, 0, 0),
    "+": (0, 0, 4, 14, 4, 0, 0),
    "=": (0, 0, 14, 0, 14, 0, 0),
    "o": (0, 0, 6, 9, 9, 6, 0),
    "*": (0, 4, 21, 14, 21, 4, 0),
    "#": (0, 10, 31, 10, 31, 10, 0),
    "@": (6, 9, 11, 11, 8, 7, 0),
    "/": (0, 1, 2, 4, 8, 16, 0),
    "|": (0, 4, 4, 4, 4, 4, 0),
    "\\": (0, 16, 8, 4, 2, 1, 0),
}
RAMP = " .:-+=o*#@"
ATLAS = (
    (np.array(list(GLYPHS.values()))[:, :, None] >> np.arange(4, -1, -1)) & 1
).astype(np.uint8).repeat(2, axis=1).repeat(2, axis=2)
PALETTE = np.array([
    (27, 11, 12), (77, 24, 21), (153, 39, 26), (219, 67, 30),
    (250, 112, 39), (255, 162, 69), (255, 211, 122), (255, 241, 195),
])


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


class Campfire:
    def __init__(self, layout):
        self.width, self.height = SIZES[layout]
        cols = math.ceil(self.width / CELL_W)
        rows = math.ceil(self.height / CELL_H)
        self.y0 = round(rows * (0.70 if layout == "phone" else 0.77))
        self.scale = 45 if layout == "phone" else 36
        self.x, self.y = np.meshgrid(
            (np.arange(cols) + 0.5 - cols / 2) / self.scale,
            (self.y0 - np.arange(rows)) / self.scale,
        )
        self.rows, self.cols = rows, cols
        rng = np.random.default_rng(37)
        self.grain = rng.random((rows, cols))
        self.lattice = rng.random((32, 48))
        self.embers = rng.random((92, 7))

    def noise(self, x, y):
        ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = x - ix, y - iy
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        h, w = self.lattice.shape
        a = mix(self.lattice[iy % h, ix % w], self.lattice[iy % h, (ix + 1) % w], u)
        b = mix(self.lattice[(iy + 1) % h, ix % w], self.lattice[(iy + 1) % h, (ix + 1) % w], u)
        return mix(a, b, v)

    def flames(self, phase):
        x, y = self.x, self.y
        z = np.maximum(y, 0)
        broad = self.noise(x * 8 + 12, y * 19 - 32 * phase)
        fine = self.noise(x * 21 - 7, y * 47 - 64 * phase + 7)
        wave = TAU * (4 * phase - 1.5 * z)
        lean = (0.05 * np.sin(TAU * phase) + 0.06 * np.sin(wave) + 0.19 * (broad - 0.5)) * z
        flames = np.zeros_like(x)
        for root, span, height, beat, shift in (
            (-0.23, 0.18, 0.66, 4, 0.1),
            (-0.09, 0.20, 1.06, 3, 0.6),
            (0.10, 0.17, 0.89, 5, 0.3),
            (0.24, 0.14, 0.57, 4, 0.8),
        ):
            height *= 1 + 0.14 * np.sin(TAU * (beat * phase + shift))
            lift = z / height
            twist = z * (0.12 * np.sin(wave + TAU * shift) - root * 0.4)
            width = span * np.maximum(0.12, 1 - lift) ** 0.74
            shape = 1 - np.abs(x - root - lean - twist) / width
            shape += 1.02 * (broad - 0.42) + 0.48 * (fine - 0.5)
            shape *= 1 - smooth(0.78, 1.05, lift)
            flames = np.maximum(flames, np.clip(shape, 0, 1.1))
        heat = flames * (1.13 - 0.57 * smooth(0.03, 1, z))
        heat *= (0.62 + 0.37 * broad + 0.23 * fine) * smooth(-0.085, 0.02, y)
        return heat, lean, fine

    def logs(self, glyph, ink, heat, phase):
        x, y = self.x, self.y
        for cx, cy, angle, length, radius in (
            (0.08, -0.028, 0.19, 0.39, 0.043),
            (-0.09, -0.079, 0.33, 0.42, 0.058),
            (0.07, -0.095, -0.265, 0.46, 0.065),
        ):
            u = (x - cx) * math.cos(angle) + (y - cy) * math.sin(angle)
            v = -(x - cx) * math.sin(angle) + (y - cy) * math.cos(angle)
            cap = np.maximum(0, np.abs(u) - length + 0.045) / 0.052
            shape = (v / radius) ** 2 + cap ** 2 < 1
            bark = self.noise(u * 13, v * 102 + cy * 100)
            edge = smooth(-0.05, radius, v)
            char = np.exp(-(u / 0.23) ** 2)
            glow = char * smooth(0.49, 0.86, bark) * (0.8 + 0.2 * np.sin(TAU * phase * 7 + u * 23))
            cut = (u > length - 0.06) | (u < 0.055 - length)
            log_ink = np.array([52, 27, 23]) + (bark * 0.55 + edge * 0.45)[..., None] * [82, 45, 25]
            log_ink += glow[..., None] * [146, 46, 15]
            log_ink += cut[..., None] * [37, 20, 10]
            log_glyph = np.where(cut, 6, np.where(bark > 0.59, 5, 3))
            visible = shape & ((heat < 0.28) | (y < -0.035))
            glyph[visible], ink[visible] = log_glyph[visible], log_ink[visible]

    def sparks(self, phase, glyph, ink):
        for offset, wraps, drift, height, life, tint, wobble in self.embers:
            age = (offset + (2 + int(3 * wraps)) * phase) % 1
            rise = age * (0.47 + 1.0 * height)
            x = (drift - 0.5) * (0.48 + 1.08 * age) + 0.12 * age
            x += 0.10 * age * math.sin(TAU * (2 * age + wobble))
            y = rise + 0.09 * life
            col = math.floor(x * self.scale + self.cols / 2)
            row = round(self.y0 - y * self.scale)
            light = smooth(0.02, 0.16, age) * (1 - smooth(0.22 + 0.33 * life, 0.98, age))
            light *= 0.78 + 0.22 * math.sin(TAU * (9 * age + wobble))
            if light < 0.14 or not (0 <= row < self.rows and 0 <= col < self.cols):
                continue
            spark = np.array([255, 110 + 95 * tint, 42 + 60 * tint]) * light
            if spark[0] > ink[row, col, 0]:
                glyph[row, col] = 4 if light > 0.69 and tint > 0.72 else 2 if light > 0.39 else 1
                ink[row, col] = spark

    def frame(self, index):
        phase = (index % FRAMES) / FRAMES
        x, y = self.x, self.y
        heat, lean, fine = self.flames(phase)
        bed = np.exp(-((x / 0.38) ** 2 + ((y + 0.115) / 0.078) ** 2))
        ash = np.exp(-((x / 0.63) ** 2 + ((y + 0.165) / 0.105) ** 2))
        coal = self.noise(x * 51, y * 36) ** 1.9
        coal *= 0.86 + 0.14 * np.sin(TAU * (5 * phase + fine))
        heat = np.maximum(heat, bed * (0.15 + 0.64 * coal))
        smoke = np.exp(-((x - 0.13 * y - lean) / (0.17 + 0.15 * np.maximum(y, 0))) ** 2)
        smoke *= smooth(0.54, 0.91, y) * (1 - smooth(0.96, 1.58, y)) * fine ** 2
        glyph = np.clip(np.floor(heat * 10 + 0.8 * self.grain + 0.75), 0, len(RAMP) - 1).astype(int)
        strand = (heat > 0.13) & (heat < 0.60) & (y > 0.10) & (self.grain > 0.56)
        tilt = self.noise(x * 10, y * 19 - 32 * phase + 3) + 0.40 * lean
        glyph[strand] = np.where(tilt < 0.37, 12, np.where(tilt > 0.63, 10, 11))[strand]
        v = np.clip(heat * 8.0, 0, len(PALETTE) - 1.001)
        step = v.astype(int)
        ink = mix(PALETTE[step], PALETTE[step + 1], (v - step)[..., None])
        ground = (ash * (0.3 + 0.7 * self.grain) > 0.18) & (heat < 0.105)
        haze = (smoke > 0.23) & (self.grain > 0.66) & (heat < 0.08)
        glyph[ground] = np.where(self.grain[ground] > 0.8, 3, 1)
        ink[ground] = np.array([39, 23, 21]) + ash[ground, None] * [45, 22, 11]
        glyph[haze] = 1
        ink[haze] = np.array([28, 25, 26]) + smoke[haze, None] * [29, 17, 13]
        self.logs(glyph, ink, heat, phase)
        self.sparks(phase, glyph, ink)

        halo = np.exp(-((x / 0.66) ** 2 + ((y - 0.11) / 0.50) ** 2))
        halo *= 0.91 + 0.09 * math.sin(TAU * phase * 3)
        paper = np.array([8, 8, 11]) + halo[..., None] * [15, 5, 1]
        dim = np.clip(ink - paper, 0, 255).astype(np.uint8)
        cells = paper.astype(np.uint8)[:, :, None, None] + ATLAS[glyph][..., None] * dim[:, :, None, None]
        pixels = cells.transpose(0, 2, 1, 3, 4).reshape(self.rows * CELL_H, self.cols * CELL_W, 3)
        return np.ascontiguousarray(pixels[:self.height, :self.width])


def encode(scene, path):
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{scene.width}x{scene.height}",
        "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast",
        "-threads", "4", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
        try:
            for index in range(FRAMES):
                ffmpeg.stdin.write(scene.frame(index).tobytes())
        finally:
            ffmpeg.stdin.close()
        if ffmpeg.wait() != 0:
            raise SystemExit("ffmpeg failed to encode the loop")


def main():
    parser = argparse.ArgumentParser(description="Render a seamless ASCII campfire wallpaper.")
    parser.add_argument("layout", choices=SIZES)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--still", type=int, metavar="FRAME", help="render one frame as PNG instead")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    scene = Campfire(args.layout)
    if args.still is not None:
        path = args.out / f"campfire-{args.layout}-{args.still:03d}.png"
        Image.fromarray(scene.frame(args.still)).save(path)
    else:
        path = args.out / f"campfire-{args.layout}.mp4"
        encode(scene, path)
    print(path.resolve())


if __name__ == "__main__":
    main()
