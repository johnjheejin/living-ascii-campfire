import argparse
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import map_coordinates

from fire_sim import BACKGROUND, BED, WIDTH, colorize, loop_heat, simulate, smooth


FPS = 30
SECONDS = 8
FRAMES = FPS * SECONDS
SIZES = {"phone": (1290, 2796), "desktop": (1920, 1080)}
CELL_W, CELL_H = 10, 14
TAU = 2 * math.pi

# 5×7 bitmaps adapted from living-ascii, with upright flame-edge marks.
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
    "'": (0, 4, 4, 0, 0, 0, 0),
    "|": (0, 4, 4, 4, 4, 4, 0),
    "`": (0, 8, 4, 0, 0, 0, 0),
    "^": (0, 4, 10, 0, 0, 0, 0),
}
RAMP = " .:-+=o*#@"
ATLAS = (
    (np.array(list(GLYPHS.values()))[:, :, None] >> np.arange(4, -1, -1)) & 1
).astype(np.uint8).repeat(2, axis=1).repeat(2, axis=2)
def mix(a, b, t):
    return a + (b - a) * t


class Campfire:
    def __init__(self, layout, sequence):
        self.width, self.height = SIZES[layout]
        cols = math.ceil(self.width / CELL_W)
        rows = math.ceil(self.height / CELL_H)
        self.y0 = round(rows * (0.72 if layout == "phone" else 0.74))
        self.scale = 64 if layout == "phone" else 43
        self.x, self.y = np.meshgrid(
            (np.arange(cols) + 0.5 - cols / 2) / self.scale,
            (self.y0 - np.arange(rows)) / self.scale,
        )
        self.rows, self.cols = rows, cols
        self.sequence = sequence
        self.sample_points = (
            BED + 4 - self.y * self.scale * CELL_H / (6.65 if layout == "phone" else 2.6),
            WIDTH / 2 + self.x * self.scale * CELL_W / (4.45 if layout == "phone" else 3.05),
        )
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
        heat = map_coordinates(loop_heat(self.sequence, index), self.sample_points, order=1)
        bed = np.exp(-((x / 0.49) ** 4 + ((y + 0.125) / 0.067) ** 2))
        ash = np.exp(-((x / 0.72) ** 2 + ((y + 0.205) / 0.093) ** 2))
        coal = self.noise(x * 51, y * 36) ** 1.9
        coal *= 0.86 + 0.14 * np.sin(TAU * (5 * phase + self.grain))
        heat = np.maximum(heat, bed * (0.15 + 0.64 * coal))
        ink = colorize(heat)
        brightness = (ink - BACKGROUND) @ np.array([.25, .62, .13]) / 238
        glyph = np.clip(np.floor(brightness * 9.8 + 0.60 * self.grain), 0, len(RAMP) - 1).astype(int)
        edge = (brightness > 0.018) & (brightness < 0.35) & (y > 0.025)
        marks = np.where(brightness < .07, 1, np.where(self.grain < .24, 10,
                         np.where(self.grain < .43, 12, np.where(self.grain < .78, 11, 13))))
        glyph[edge] = marks[edge]
        ground = (ash * (0.3 + 0.7 * self.grain) > 0.18) & (heat < 0.105)
        light = np.asarray(Image.fromarray((np.clip(heat, 0, 1) * 255).astype(np.uint8))
                           .filter(ImageFilter.GaussianBlur(self.scale * 0.13))) / 255
        glyph[ground] = np.where(self.grain[ground] > 0.8, 3, 1)
        ink[ground] = np.array([30, 23, 22]) + ash[ground, None] * [22, 11, 6] + light[ground, None] * [125, 62, 19]
        self.logs(glyph, ink, heat, light, phase)
        self.sparks(phase, glyph, ink)

        floor_glow = np.exp(-((x / 0.68) ** 2 + ((y + 0.13) / 0.25) ** 2))
        paper = BACKGROUND + floor_glow[..., None] * [9, 4, 1] + light[..., None] * [15, 7, 2]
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
    parser.add_argument("--raw", action="store_true", help="save the pre-ASCII simulation frame with --still")
    parser.add_argument("--both", action="store_true", help="also render the other layout using the same simulation")
    args = parser.parse_args()
    if args.raw and args.still is None:
        parser.error("--raw requires --still")
    if args.both and args.still is not None:
        parser.error("--both is only for video export")
    args.out.mkdir(parents=True, exist_ok=True)
    sequence = simulate(FRAMES)
    if args.raw:
        path = args.out / f"campfire-raw-{args.still:03d}.png"
        Image.fromarray(colorize(loop_heat(sequence, args.still)).astype(np.uint8)).save(path)
        print(path.resolve())
    elif args.still is not None:
        path = args.out / f"campfire-{args.layout}-{args.still:03d}.png"
        Image.fromarray(Campfire(args.layout, sequence).frame(args.still)).save(path)
        print(path.resolve())
    else:
        for layout in SIZES if args.both else [args.layout]:
            path = args.out / f"campfire-{layout}.mp4"
            encode(Campfire(layout, sequence), path)
            print(path.resolve())


if __name__ == "__main__":
    main()
