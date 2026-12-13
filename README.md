# Living ASCII: Campfire

An eight-second ASCII campfire loop in a moonlit pine clearing. Golden flames
flicker over crossed birch logs and a ring of stones.

[Play the interactive campfire on GitHub Pages](https://johnjheejin.github.io/living-ascii-campfire/).

| Layout | Resolution | MP4 |
| --- | --- | --- |
| Phone | 1290 × 2796 | [Download](media/campfire-phone.mp4?raw=1) |
| Desktop | 1920 × 1080 (16:9) | [Download](media/campfire-desktop.mp4?raw=1) |

## Render

With Python 3.10+ and FFmpeg (including `libx264`) on your PATH:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python campfire.py phone --both
```

The silent 30 fps H.264 MP4s go in `out/`. Set your wallpaper app or player to
repeat. To render a single PNG instead, use e.g. `python campfire.py phone --still 0`.
Add `--raw` to export the illustrated scene before the ASCII pass.
Run `python -m unittest` to check the seam.

## Interactive campfire

Serve the static `web/` folder and open <http://localhost:8080/>:

```sh
python3 -m http.server 8080 --directory web
```

Press and hold the campfire (or hold Enter or Space with it focused) to make
it crackle and throw bursts of sparks. Release to let it settle; a quick tap
still gives a small crackle. No browser dependencies
are required. To regenerate the browser's glyph sheets after changing the
renderer, run `python campfire.py phone --web`.

Smoothly joined, swaying teardrops form the three flame layers. Their colour
and brightness determine the 5×7 bitmap glyphs on a sparse, dark grid; upright
strokes trace the edges. The phone uses 54 columns and the desktop uses 120.
Flame sway, smoke, and light use whole-number harmonics over the loop, and
embers and flame droplets fade out before repeating their paths.
The frame at 8 seconds is the frame at 0 seconds, so the MP4 includes only frames
0–239 and does not duplicate the first frame at the end.

Inspired by [Yusen's living-ascii](https://github.com/yusen-dev/living-ascii).
This standalone renderer adapts its 5×7 glyph ramp and periodic motion approach
for a procedural fire. The original is MIT-licensed; see [LICENSE](LICENSE).
