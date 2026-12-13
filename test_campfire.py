import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from campfire import Campfire, FRAMES, GLYPHS, SIZES


class LoopTest(unittest.TestCase):
    def test_browser_assets_match_renderer_grid(self):
        root = Path(__file__).resolve().parent / "web"
        metadata = json.loads((root / "scene.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["frames"], FRAMES)
        self.assertEqual(metadata["glyphs"], [[char, list(shape)] for char, shape in GLYPHS.items()])
        for layout, cols in [("phone", 54), ("desktop", 120)]:
            with self.subTest(layout=layout):
                scene = Campfire(layout)
                self.assertEqual(scene.cols, cols)
                self.assertEqual(metadata["layouts"][layout]["cols"], cols)
                self.assertEqual(metadata["layouts"][layout]["center"], scene.center)
                self.assertEqual(metadata["layouts"][layout]["base"], scene.base)
                self.assertEqual(metadata["layouts"][layout]["scale"], scene.scale)
                with Image.open(root / f"{layout}.png") as image:
                    pixels = np.asarray(image)
                for index in (0, 105, FRAMES - 1):
                    row, col = divmod(index, metadata["tiles"])
                    top, left = row * scene.rows, col * cols * 2
                    tile = pixels[top:top + scene.rows, left:left + cols * 2]
                    glyph, ink = scene.grid(index)
                    np.testing.assert_array_equal(tile[:, cols:, 0], glyph)
                    np.testing.assert_array_equal(tile[:, :cols], np.where(glyph[..., None], ink, 0))

    def test_desktop_flame_is_compact_and_left_of_center(self):
        scene = Campfire("desktop")
        for index in range(0, FRAMES, 12):
            with self.subTest(frame=index):
                _, flame = scene.clearing.colors(index / FRAMES)
                rows, cols = np.where(flame < -.022)
                self.assertLess((rows.max() - rows.min() + 1) * scene.cell_h, .23 * scene.height)
                self.assertLess(cols.mean() * scene.cell_w, .49 * scene.width)
                self.assertGreater((rows.max() + .5) * scene.cell_h, .70 * scene.height)

    def test_scene_is_periodic_without_frame_wrapping(self):
        clearing = Campfire("desktop").clearing
        phase = .371
        for start, repeated in zip(clearing.colors(phase), clearing.colors(phase + 1)):
            np.testing.assert_allclose(start, repeated, rtol=0, atol=1e-10)

    def test_wrapped_frames_match_and_loop_is_animated(self):
        for layout, (width, height) in SIZES.items():
            with self.subTest(layout=layout):
                scene = Campfire(layout)
                first = scene.frame(0)
                last = scene.frame(FRAMES - 1)
                wrapped = scene.frame(FRAMES)
                self.assertEqual(first.shape, (height, width, 3))
                np.testing.assert_array_equal(first, wrapped)
                seam_change = np.abs(first.astype(np.int16) - last).sum()
                next_change = np.abs(first.astype(np.int16) - scene.frame(1)).sum()
                self.assertGreater(seam_change, 0)
                self.assertGreater(next_change, 0)
                self.assertLess(seam_change, next_change * 2)
