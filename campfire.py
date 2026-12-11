import argparse
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from cozy_scene import Clearing, smooth


FPS = 30
SECONDS = 8
FRAMES = FPS * SECONDS
SIZES = {"phone": (1290, 2796), "desktop": (1920, 1080)}
CELL_W, CELL_H = 10, 14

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


class Campfire:
    def __init__(self, layout):
        self.width, self.height = SIZES[layout]
        self.cols = math.ceil(self.width / CELL_W)
        self.rows = math.ceil(self.height / CELL_H)
        scale = 500 if layout == "phone" else 385
        base = self.height * (.715 if layout == "phone" else .745)
        x, y = np.meshgrid(
            ((np.arange(self.cols) + .5) * CELL_W - self.width / 2) / scale,
            (base - (np.arange(self.rows) + .5) * CELL_H) / scale,
        )
        self.clearing = Clearing(x, y, np.random.default_rng(37))

    def frame(self, index, *, raw=False):
        ink, flame = self.clearing.colors((index % FRAMES) / FRAMES)
        if raw:
            raw_image = Image.fromarray(ink.astype(np.uint8))
            return np.asarray(raw_image.resize((self.width, self.height), Image.Resampling.BICUBIC))
        brightness = ink @ np.array([.27, .61, .12])
        grain = self.clearing.grain
        glyph = np.clip(np.floor(1 + brightness / 29 + .86 * grain), 1, len(RAMP) - 1).astype(int)
        glyph[(brightness < 36) & (grain < .23)] = 0
        outline = (flame < .009) & (flame > -.029)
        glyph[outline] = np.where(grain[outline] < .44, 11, 4)
        contrast = .80 - .19 * smooth(45, 105, brightness)
        paper = ink * np.where(flame < 0, .56, contrast)[..., None]
        dim = (ink - paper).astype(np.uint8)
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
    parser.add_argument("--raw", action="store_true", help="save the pre-ASCII scene with --still")
    parser.add_argument("--both", action="store_true", help="also render the other layout")
    args = parser.parse_args()
    if args.raw and args.still is None:
        parser.error("--raw requires --still")
    if args.both and args.still is not None:
        parser.error("--both is only for video export")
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


if __name__ == "__main__":
    main()
