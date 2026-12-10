import unittest

import numpy as np

from campfire import Campfire, FRAMES, SIZES
from fire_sim import OVERLAP, loop_heat, simulate


class LoopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sequence = simulate(FRAMES)

    def test_overlap_bridges_simulation_tail_to_head(self):
        sequence = self.sequence
        np.testing.assert_array_equal(loop_heat(sequence, 0), sequence[FRAMES])
        np.testing.assert_array_equal(loop_heat(sequence, FRAMES), sequence[FRAMES])
        np.testing.assert_array_equal(loop_heat(sequence, OVERLAP), sequence[OVERLAP])
        mid = OVERLAP // 2
        np.testing.assert_allclose(loop_heat(sequence, mid), (sequence[mid] + sequence[FRAMES + mid]) / 2,
                                   atol=np.finfo(sequence.dtype).tiny)
        self.assertGreater(np.abs(sequence[0] - sequence[FRAMES]).sum(), 0)

    def test_wrapped_frames_match_and_loop_is_animated(self):
        for layout, (width, height) in SIZES.items():
            with self.subTest(layout=layout):
                scene = Campfire(layout, self.sequence)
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
