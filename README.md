# Living ASCII: Campfire

An eight-second ASCII campfire loop: tongues of flame curl upward from glowing
logs, and embers drift up and fade against a dark background.

| Layout | Resolution |
| --- | --- |
| Phone | 1290 × 2796 |
| Desktop | 1920 × 1080 (16:9) |

## Render

With Python 3.10+ and FFmpeg (including `libx264`) on your PATH:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python campfire.py phone
python campfire.py desktop
```

The silent 30 fps H.264 MP4s go in `out/`. Set your wallpaper app or player to
repeat. To render a single PNG instead, use e.g. `python campfire.py phone --still 0`.
Run `python -m unittest` to check the seam.

The renderer traces rising hot gas back to several fuel sources along the log
bed. The sources pulse out of sync, the gas cools as it rises, and repeating
turbulence breaks the flow into curling tongues and detached wisps. Temperature
and flow direction determine the colour and density of the 5×7 bitmap glyphs.
A soft bloom from the moving heat field lights the crossed logs and nearby
ground. Embers drift upward and fade before respawning; every ember makes a
whole number of trips per loop.
The frame at 8 seconds is the frame at 0 seconds, so the MP4 includes only frames
0–239 and does not duplicate the first frame at the end.

Inspired by [Yusen's living-ascii](https://github.com/yusen-dev/living-ascii).
This standalone renderer adapts its 5×7 glyph ramp and periodic motion approach
for a procedural fire. The original is MIT-licensed; see [LICENSE](LICENSE).
