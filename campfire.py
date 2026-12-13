import argparse
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from cozy_scene import Clearing


FPS = 30
SECONDS = 8
FRAMES = FPS * SECONDS
SIZES = {"phone": (1290, 2796), "desktop": (1920, 1080)}
CELLS = {"phone": (24, 32, 3), "desktop": (16, 22, 2)}
COMPOSITION = {"phone": (.5, .715, 500), "desktop": (.46, .765, 168)}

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
RAMP = " .:-=+*#@"
GLYPH_IDS = {ch: i for i, ch in enumerate(GLYPHS)}
RAMP_IDS = np.array([GLYPH_IDS[ch] for ch in RAMP])


class Campfire:
    def __init__(self, layout):
        self.width, self.height = SIZES[layout]
        self.cell_w, self.cell_h, dot = CELLS[layout]
        self.cols = math.ceil(self.width / self.cell_w)
        self.rows = math.ceil(self.height / self.cell_h)
        anchor, base, self.scale = COMPOSITION[layout]
        self.center = self.cols * self.cell_w * anchor
        self.base = self.height * base
        x, y = np.meshgrid(
            ((np.arange(self.cols) + .5) * self.cell_w - self.center) / self.scale,
            (self.base - (np.arange(self.rows) + .5) * self.cell_h) / self.scale,
        )
        sky_grid = None if layout == "phone" else np.meshgrid(
            ((np.arange(self.cols) + .5) * self.cell_w - self.width / 2) / 385,
            (self.base - 45 - (np.arange(self.rows) + .5) * self.cell_h) / 385,
        )
        self.clearing = Clearing(x, y, np.random.default_rng(37), sky_grid)
        mask = ((np.array(list(GLYPHS.values()))[:, :, None] >> np.arange(4, -1, -1)) & 1).astype(bool)
        mask = mask.repeat(dot, axis=1).repeat(dot, axis=2)
        pad_y, pad_x = (self.cell_h - 7 * dot) // 2, (self.cell_w - 5 * dot) // 2
        self.atlas = np.zeros((len(GLYPHS), self.cell_h, self.cell_w), dtype=bool)
        self.atlas[:, pad_y:pad_y + 7 * dot, pad_x:pad_x + 5 * dot] = mask
        glow = np.exp(-(x / .70) ** 2 - ((y - .26) / .66) ** 2)
        paper = np.array([5, 8, 17]) + glow[..., None] * [13, 5, 1]
        size = (self.cols * self.cell_w, self.rows * self.cell_h)
        self.paper = np.asarray(Image.fromarray(paper.astype(np.uint8)).resize(size, Image.Resampling.BILINEAR))

    def characters(self, ink, flame):
        x, y = self.clearing.x, self.clearing.y
        sky = self.clearing.sky
        grain = self.clearing.grain
        brightness = ink @ np.array([.27, .61, .12])
        glyph = np.zeros(brightness.shape, dtype=np.uint8)
        trees = self.clearing.trees > .43
        glyph[trees & (grain > .25)] = GLYPH_IDS[":"]
        glyph[trees & (grain > .77)] = GLYPH_IDS["^"]
        sky_x, sky_y = self.clearing.sky_grid
        stars = (sky[..., 0] > 75) & (sky_y > .48)
        moon = stars & (np.hypot(sky_x - min(sky_x.max() * .58, 1.47), sky_y - sky_y.max() * .73) < .19)
        glyph[stars] = np.where(brightness[stars] > 131, GLYPH_IDS["*"], GLYPH_IDS["."])
        glyph[moon] = GLYPH_IDS["o"]
        ground = (y < -.27) & (grain > .77)
        glyph[ground] = GLYPH_IDS["."]
        ink[ground] *= .83
        glow_delta = ink[..., 0] - sky[..., 0]
        smoke = (y > 1.22) & (abs(x) < .53) & (ink[..., 2] - sky[..., 2] > 10) & ~stars
        glyph[smoke] = GLYPH_IDS["."]
        lit = ((brightness > 67) & (ink[..., 0] > ink[..., 2] + 19)
               & ((y < .24) | (glow_delta > 52)))
        level = np.clip((brightness[lit] / 30 + .56 * grain[lit]).astype(int), 2, len(RAMP) - 1)
        glyph[lit] = RAMP_IDS[level]
        stones = lit & (y < -.15) & (abs(x) > .60) & (ink[..., 1] > ink[..., 0] * .70)
        glyph[stones] = GLYPH_IDS["o"]
        ink[stones] *= 1.18
        core = (flame < -.022) & (y > .025)
        glyph[core] = RAMP_IDS[np.clip((brightness[core] / 30 + .56 * grain[core]).astype(int), 4, len(RAMP) - 1)]
        outline = (flame < .009) & (flame >= -.022) & (y > .025)
        glyph[outline] = np.where(grain[outline] < .44, GLYPH_IDS["|"], GLYPH_IDS["+"])
        ink[trees & ~lit & ~core & ~outline & ~smoke & ~stars] = [31, 64, 58]
        return glyph

    def grid(self, index):
        ink, flame = self.clearing.colors((index % FRAMES) / FRAMES)
        glyph = self.characters(ink, flame)
        return glyph, np.clip(ink, 0, 255).astype(np.uint8)

    def frame(self, index, *, raw=False):
        if raw:
            ink, _ = self.clearing.colors((index % FRAMES) / FRAMES)
            raw_image = Image.fromarray(ink.astype(np.uint8))
            return np.asarray(raw_image.resize((self.width, self.height), Image.Resampling.BICUBIC))
        glyph, ink = self.grid(index)
        size = (self.rows * self.cell_h, self.cols * self.cell_w)
        mask = self.atlas[glyph].transpose(0, 2, 1, 3).reshape(size)
        ink = ink.repeat(self.cell_h, axis=0).repeat(self.cell_w, axis=1)
        pixels = np.where(mask[..., None], ink, self.paper)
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
    parser.add_argument("--raw", action="store_true", help="save the pre-ASCII scene with --still")
    parser.add_argument("--both", action="store_true", help="also render the other layout")
    parser.add_argument("--web", action="store_true", help="export glyph data for the interactive browser version")
    args = parser.parse_args()
    if args.raw and args.still is None:
        parser.error("--raw requires --still")
    if args.both and args.still is not None:
        parser.error("--both is only for video export")
    if args.web and (args.still is not None or args.both):
        parser.error("--web generates both layouts and cannot be combined with --still or --both")
    if args.web:
        export_web(Path(__file__).resolve().parent / "web")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    if args.still is not None:
        suffix = "-raw" if args.raw else ""
        path = args.out / f"campfire-{args.layout}{suffix}-{args.still:03d}.png"
        Image.fromarray(Campfire(args.layout).frame(args.still, raw=args.raw)).save(path)
        print(path.resolve())
    else:
        for layout in SIZES if args.both else [args.layout]:
            path = args.out / f"campfire-{layout}.mp4"
            encode(Campfire(layout), path)
            print(path.resolve())


def export_web(path):
    tiles = 8
    metadata = {"fps": FPS, "frames": FRAMES, "tiles": tiles, "glyphs": list(GLYPHS.items()), "layouts": {}}
    for layout in SIZES:
        scene = Campfire(layout)
        cols, rows = scene.cols, scene.rows
        pixels = np.zeros((math.ceil(FRAMES / tiles) * rows, tiles * cols * 2, 3), dtype=np.uint8)
        for index in range(FRAMES):
            top, left = index // tiles * rows, index % tiles * cols * 2
            glyph, ink = scene.grid(index)
            pixels[top:top + rows, left:left + cols] = np.where(glyph[..., None], ink, 0)
            pixels[top:top + rows, left + cols:left + 2 * cols, 0] = glyph
        Image.fromarray(pixels).save(path / f"{layout}.png", optimize=True)
        metadata["layouts"][layout] = dict(cols=cols, rows=rows, cellW=scene.cell_w, cellH=scene.cell_h,
                                           width=scene.width, height=scene.height, dot=CELLS[layout][2],
                                           center=scene.center, base=scene.base, scale=scene.scale)
    (path / "scene.json").write_text(json.dumps(metadata) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
