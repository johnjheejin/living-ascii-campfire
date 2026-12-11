import unittest

import numpy as np

from campfire import Campfire, FRAMES, SIZES


class LoopTest(unittest.TestCase):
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
