import unittest

import numpy as np

from campfire import Campfire, FRAMES, SIZES


class LoopTest(unittest.TestCase):
    def test_heat_field_is_periodic_without_frame_wrapping(self):
        scene = Campfire("desktop")
        start = 0.371
        for first, repeated in zip(scene.flames(start), scene.flames(start + 1)):
            np.testing.assert_allclose(first, repeated, rtol=0, atol=1e-12)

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
