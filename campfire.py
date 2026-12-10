import argparse
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageFilter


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
    (30, 10, 12), (113, 26, 15), (198, 44, 16), (248, 82, 20),
    (255, 133, 34), (255, 180, 63), (255, 219, 123), (255, 249, 217),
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
        bed_height = -0.035 + 0.030 * np.sin(8 * x + 0.6) + 0.035 * x
        z = np.maximum(y - bed_height, 0)
        # Backtrace into the fuel bed; travel time grows more slowly as hot gas accelerates.
        travel = 0.24 * np.log1p(1.8 * z)
        advect = 32 * (travel - phase)
        roll = self.noise(x * 6 + 9, advect)
        eddy = self.noise(x * 15 - 7, 2 * advect + 5)
        sway = 0.15 + 0.19 * np.sin(TAU * phase + 0.7)
        bend = z * (sway + 0.92 * (roll - 0.5) + 0.36 * (eddy - 0.5))
        source_x = (x - bend) / (1 + 0.24 * z)
        fuel = np.zeros_like(x)
        for root, width, strength, rhythm, offset in (
            (-0.42, 0.082, 0.93, 6, 0.72),
            (-0.25, 0.112, 1.28, 7, 0.08),
            (-0.04, 0.090, 0.96, 5, 0.51),
            (0.17, 0.133, 1.25, 6, 0.32),
            (0.38, 0.084, 0.99, 6, 0.93),
        ):
            pulse = 0.63 + 0.37 * np.sin(TAU * (rhythm * (phase - travel) + offset))
            fuel += strength * np.exp(-((source_x - root) / width) ** 2) * mix(1, pulse, smooth(-0.17, 0.35, z))
        cooling = np.exp(-z * (1.44 + 0.51 * eddy))
        fine = self.noise(source_x * 30 + 4, 3 * advect + 17)
        oxygen = 0.65 + 0.48 * roll + 0.34 * eddy + 0.16 * fine
        heat = fuel * cooling * oxygen * smooth(-0.033, 0.049, y - bed_height)
        heat *= smooth(0.07, 0.24, heat)
        smoke = np.exp(-((source_x - 0.03) / (0.32 + 0.14 * z)) ** 2)
        smoke *= smooth(0.42, 0.95, z) * (1 - smooth(0.92, 1.65, z)) * roll * eddy
        tilt = -np.gradient(bend, axis=0) * self.scale
        return heat, tilt, fine, smoke

    def logs(self, glyph, ink, heat, light, phase):
        x, y = self.x, self.y
        for cx, cy, angle, length, radius in (
            (0.05, -0.070, 0.16, 0.56, 0.044),
            (-0.09, -0.094, 0.29, 0.51, 0.063),
            (0.09, -0.137, -0.24, 0.54, 0.072),
        ):
            u = (x - cx) * math.cos(angle) + (y - cy) * math.sin(angle)
            v = -(x - cx) * math.sin(angle) + (y - cy) * math.cos(angle)
            cap = np.maximum(0, np.abs(u) - length + 0.045) / 0.052
            shape = (v / radius) ** 2 + cap ** 2 < 1
            bark = self.noise(u * 13, v * 102 + cy * 100)
            edge = smooth(-0.05, radius, v)
            char = np.exp(-(u / 0.37) ** 2)
            fissure = 1 - smooth(0.04, 0.19, np.abs(bark - 0.52))
            glow = char * fissure * smooth(-radius, radius, v) * (0.82 + 0.18 * np.sin(TAU * phase * 7 + u * 23))
            cut = (u > length - 0.06) | (u < 0.055 - length)
            log_ink = np.array([27, 21, 21]) + (bark * 0.55 + edge * 0.45)[..., None] * [65, 40, 25]
            log_ink += light[..., None] * [56, 25, 8] + glow[..., None] * [147, 51, 12]
            log_ink += cut[..., None] * [37, 20, 10]
            log_glyph = np.where(cut, 6, np.where(glow > 0.25, 4, np.where(bark > 0.59, 5, 3)))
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
        heat, tilt, fine, smoke = self.flames(phase)
        bed = np.exp(-((x / 0.49) ** 4 + ((y + 0.125) / 0.067) ** 2))
        ash = np.exp(-((x / 0.72) ** 2 + ((y + 0.205) / 0.093) ** 2))
        coal = self.noise(x * 51, y * 36) ** 1.9
        coal *= 0.86 + 0.14 * np.sin(TAU * (5 * phase + fine))
        heat = np.maximum(heat, bed * (0.15 + 0.64 * coal))
        glyph = np.clip(np.floor(heat * 9 + 1.05 * self.grain), 0, len(RAMP) - 1).astype(int)
        edge = (heat < 0.15) & (self.grain > smooth(0.03, 0.15, heat))
        glyph[edge] = 0
        strand = (heat > 0.105) & (heat < 0.48) & (y > 0.035) & (self.grain > 0.39) & ~edge
        glyph[strand] = np.where(tilt < -0.24, 12, np.where(tilt > 0.24, 10, 11))[strand]
        v = np.clip(heat * 6.9, 0, len(PALETTE) - 1.001)
        step = v.astype(int)
        ink = mix(PALETTE[step], PALETTE[step + 1], (v - step)[..., None])
        ground = (ash * (0.3 + 0.7 * self.grain) > 0.18) & (heat < 0.105)
        haze = (smoke > 0.16) & (self.grain > 0.65) & (heat < 0.08)
        light = np.asarray(Image.fromarray((np.clip(heat, 0, 1) * 255).astype(np.uint8))
                           .filter(ImageFilter.GaussianBlur(self.scale * 0.13))) / 255
        glyph[ground] = np.where(self.grain[ground] > 0.8, 3, 1)
        ink[ground] = np.array([30, 23, 22]) + ash[ground, None] * [22, 11, 6] + light[ground, None] * [125, 62, 19]
        glyph[haze] = 1
        ink[haze] = np.array([20, 20, 23]) + smoke[haze, None] * [49, 43, 42]
        self.logs(glyph, ink, heat, light, phase)
        self.sparks(phase, glyph, ink)

        halo = np.exp(-((x / 0.81) ** 2 + ((y - 0.06) / 0.53) ** 2))
        halo *= 0.85 + 0.15 * math.sin(TAU * phase * 3)
        paper = np.array([7, 7, 10]) + halo[..., None] * [13, 5, 2] + light[..., None] * [48, 19, 5]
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
