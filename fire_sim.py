import numpy as np
from scipy.fft import irfft2, rfft2, rfftfreq, fftfreq
from scipy.ndimage import map_coordinates


WIDTH, HEIGHT = 208, 304
BED = 266
OVERLAP = 24
WARMUP = 105
BACKGROUND = np.array([7, 7, 10], dtype=np.float32)
STOPS = [0, .025, .088, .18, .32, .49, .70, .96, 1.20]
COLORS = np.array([
    [7, 7, 10], [17, 16, 19], [58, 19, 16], [149, 30, 12],
    [227, 57, 11], [255, 115, 22], [255, 189, 66], [255, 230, 149],
    [255, 252, 231],
], dtype=np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def colorize(heat):
    return np.stack([np.interp(heat, STOPS, channel) for channel in COLORS.T], axis=-1)


def dx(a):
    return .5 * (np.roll(a, -1, axis=1) - np.roll(a, 1, axis=1))


def dy(a):
    return .5 * (np.roll(a, -1, axis=0) - np.roll(a, 1, axis=0))


class FireSimulation:
    def __init__(self):
        self.y, self.x = np.mgrid[:HEIGHT, :WIDTH].astype(np.float32)
        self.x -= WIDTH / 2
        self.u = np.zeros_like(self.x)
        self.v = np.zeros_like(self.x)
        self.heat = np.zeros_like(self.x)
        kx = np.sin(2 * np.pi * rfftfreq(WIDTH))[None, :]
        ky = np.sin(2 * np.pi * fftfreq(HEIGHT))[:, None]
        norm = kx * kx + ky * ky
        norm[norm < 1e-12] = 1
        self.project_x = (kx * kx / norm).astype(np.float32)
        self.project_y = (ky * ky / norm).astype(np.float32)
        self.project_xy = (kx * ky / norm).astype(np.float32)
        self.open_edges = (smooth(0, 24, self.y) * smooth(0, 27, WIDTH / 2 - abs(self.x))
                           * smooth(0, 17, HEIGHT - 1 - self.y))
        self.rng = np.random.default_rng(83)
        self.flicker = np.zeros(7)

    def step(self, n):
        x, y = self.x, self.y
        back = [y - self.v, x + WIDTH / 2 - self.u]
        self.u = map_coordinates(self.u, back, order=1, mode="nearest")
        self.v = map_coordinates(self.v, back, order=1, mode="nearest")
        heat = map_coordinates(self.heat, back, order=1, mode="nearest")
        heat *= .950 + .029 * smooth(.28, .82, heat) - .038 * smooth(92, 218, BED - y)
        heat *= self.open_edges

        self.flicker = .87 * self.flicker + .13 * self.rng.standard_normal(7)
        source = np.zeros_like(heat)
        for i, (root, height, width, gain) in enumerate((
            (-51, -1, 10, .78), (-33, 4, 13, 1.30), (-14, 0, 11, 1.20),
            (4, -4, 12, 1.15), (20, 0, 10, 1.20), (35, 5, 10, 1.10),
            (50, 9, 8, .70),
        )):
            flicker = self.flicker[i]
            sway = 4 * np.sin(.095 * n + i * 2.4) + 5 * flicker
            strength = gain * (.82 + .22 * np.sin((.15 + i * .014) * n + i * 3.1) + .48 * flicker)
            r = ((x - root - sway) / width) ** 2 + ((y - BED - height) / 6) ** 2
            source += max(0, strength) * np.exp(-r)
        heat = np.maximum(heat, source)

        curl = dx(self.v) - dy(self.u)
        gx, gy = dx(abs(curl)), dy(abs(curl))
        norm = np.hypot(gx, gy) + 1e-5
        self.u = .976 * self.u + .19 * gy / norm * curl
        self.v = .976 * self.v - .19 * gx / norm * curl
        self.v -= .34 * np.clip(heat, 0, 1.1)
        self.u += (.047 * np.sin(.068 * n + .079 * y) + .071 * np.sin(.11 * n - .06 * x)
                   + .11 * np.tanh(x / 28) * np.exp(-((y - BED + 18) / 31) ** 2)) * self.open_edges
        u, v = rfft2(self.u), rfft2(self.v)
        self.u = irfft2(u * (1 - self.project_x) - v * self.project_xy, s=heat.shape) * self.open_edges
        self.v = irfft2(v * (1 - self.project_y) - u * self.project_xy, s=heat.shape) * self.open_edges
        self.heat = heat
        return heat


def simulate(frames):
    sim = FireSimulation()
    for n in range(WARMUP):
        sim.step(n)
    return np.stack([sim.step(WARMUP + n) for n in range(frames + OVERLAP)])


def loop_heat(sequence, index):
    length = len(sequence) - OVERLAP
    index %= length
    if index >= OVERLAP:
        return sequence[index]
    mix = smooth(0, OVERLAP, index)
    return (1 - mix) * sequence[length + index] + mix * sequence[index]
