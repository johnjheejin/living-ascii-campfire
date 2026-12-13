import math

import numpy as np


TAU = math.tau


def smooth(lo, hi, value):
    t = np.clip((value - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def union(a, b, radius):
    h = np.maximum(radius - abs(a - b), 0) / radius
    return np.minimum(a, b) - h * h * radius * .25


class Clearing:
    def __init__(self, x, y, rng, sky_grid=None):
        self.x, self.y = x, y
        self.sky_grid = (x, y) if sky_grid is None else sky_grid
        self.rng = rng
        self.grain = rng.random(x.shape)
        self.sky = self.night()
        self.embers = rng.random((23, 6))
        self.coals = [(rng.uniform(-.34, .34), rng.uniform(-.23, .04),
                       rng.uniform(.025, .065), rng.random()) for _ in range(25)]
        self.stones = []
        for i in range(19):
            a = TAU * (i + rng.uniform(-.2, .2)) / 19
            self.stones.append((.91 * math.cos(a), -.23 + .25 * math.sin(a),
                                rng.uniform(.069, .119), rng.uniform(.051, .087), rng.random()))
        self.stones.sort(key=lambda stone: -stone[1])

    def paint(self, canvas, color, opacity):
        canvas[:] = mix(canvas, color, opacity)

    def night(self):
        x, y = self.sky_grid
        sky = mix([61, 48, 85], [13, 22, 47], smooth(.18, 2.25, y))
        moon_x = min(x.max() * .58, 1.47)
        moon_y = y.max() * .73
        r = np.hypot(x - moon_x, y - moon_y)
        sky += np.exp(-(r / .40) ** 2)[..., None] * [19, 24, 39]
        sky += np.exp(-((x / 1.35) ** 2 + ((y - .45) / .70) ** 2))[..., None] * [12, 4, 9]
        for sx, sy, bright in self.rng.random((76, 3)):
            sx = (2 * sx - 1) * x.max()
            sy = .49 + sy * (y.max() - .52)
            rstar = np.hypot(x - sx, y - sy)
            self.paint(sky, [190, 196, 232], (1 - smooth(.007, .021 + .011 * bright, rstar)) * (.25 + .71 * bright))
            if bright > .94:
                ray = np.minimum(abs(x - sx) + .44 * abs(y - sy), .44 * abs(x - sx) + abs(y - sy))
                self.paint(sky, [162, 173, 222], .53 * (1 - smooth(.005, .027, ray)))
        cut = np.hypot(x - moon_x - .079, y - moon_y - .046)
        self.paint(sky, [213, 230, 245], (1 - smooth(.135, .164, r)) * smooth(.127, .151, cut))

        self.trees = np.zeros_like(x)
        for layer, tint in [(0, [41, 45, 68]), (1, [26, 36, 54]), (2, [15, 29, 40])]:
            spacing = [.18, .28, .48][layer]
            floor = [.02, -.15, -.32][layer]
            tree_mask = np.zeros_like(x)
            for cx in np.arange(-x.max() - spacing, x.max() + spacing, spacing):
                cx += self.rng.uniform(-.36, .36) * spacing
                if layer == 2 and abs(cx) < .84:
                    continue
                base = floor + self.rng.uniform(-.12, .10)
                height = self.rng.uniform(.44, .80) + layer * .14 + min(abs(cx), 2.5) * .13
                z = (y - base) / height
                edge = (.065 + layer * .037 + height * .13) * np.maximum(0, 1 - z)
                boughs = .60 + .40 * (1 - (z * (5 + layer)) % 1)
                dx = abs(x - cx - .04 * z)
                pine = (1 - smooth(-.009, .012, dx - edge * boughs)) * smooth(-.03, .02, z) * (z < 1)
                trunk = (dx < .012 + layer * .007) * (z > -.09) * (z < .41)
                tree_mask = np.maximum(tree_mask, np.maximum(pine, trunk))
            self.paint(sky, tint, tree_mask)
            self.trees = np.maximum(self.trees, tree_mask)

        bank = -.30 + .029 * np.sin(4 * x) + .018 * np.cos(9 * x + 1)
        ground = mix([23, 28, 41], [41, 37, 47], smooth(-1.04, -.29, y))
        ground += (self.grain[..., None] - .5) * [14, 13, 14]
        self.paint(sky, ground, 1 - smooth(bank - .045, bank + .025, y))
        self.trees *= smooth(bank - .045, bank + .025, y)
        return sky

    def teardrop(self, cx, base, width, height, bend):
        z = (self.y - base) / height
        k = np.clip(z, 0, 1)
        belly = 2.3 * np.sqrt(k) * (1 - k) ** 1.22
        center = cx + bend * k ** 1.65 + .10 * np.sin(math.pi * k)
        side = abs(self.x - center) - width * belly
        return np.maximum(side, np.maximum(-z, z - 1) * height)

    def flames(self, phase):
        t = TAU * phase
        sway = .15 * math.sin(2 * t + .2) + .063 * math.sin(5 * t)
        height = 1.24 + .085 * math.sin(3 * t + .5) + .043 * math.sin(7 * t)
        left = .86 + .067 * math.sin(4 * t + 1)
        right = .78 + .080 * math.sin(3 * t - .9)
        distances = []
        for s, base, inset in [(1, -.038, 0), (.74, -.034, .09), (.51, -.028, .21)]:
            a = self.teardrop(.014, base, .51 * s, height * s, sway - .10)
            b = self.teardrop(-.31 + inset, base + .016, .31 * s, left * s, -.17 + sway * .37)
            c = self.teardrop(.33 - inset, base + .006, .30 * s, right * s, .19 + sway * .43)
            distances.append(union(union(a, b, .14 * s), c, .14 * s))
        return distances, height, sway

    def log(self, scene, start, end, radius, cap=True):
        x, y = self.x, self.y
        sx, sy = start
        ex, ey = end
        length = math.hypot(ex - sx, ey - sy)
        ux, uy = (ex - sx) / length, (ey - sy) / length
        u = (x - sx) * ux + (y - sy) * uy
        v = -(x - sx) * uy + (y - sy) * ux
        r = np.hypot(np.maximum(0, np.maximum(-u, u - length)) * 1.62, v) / radius
        shade = smooth(-1, 1, v / radius) * .68 + .25 * (1 - u / length)
        bark = mix([112, 70, 65], [244, 211, 168], np.clip(shade, 0, 1))
        stripe = np.sin(82 * u + 3 * np.sin(26 * v)) + .62 * np.cos(142 * u - 31 * v)
        scar = smooth(.95, 1.41, stripe) * smooth(-.4, .45, np.sin(34 * v + 24 * u))
        bark = mix(bark, [81, 54, 52], scar * .82)
        self.paint(scene, bark, 1 - smooth(.93, 1.045, r))
        if cap:
            ring = np.hypot((u - length) / (radius * .67), v / radius)
            rings = np.cos(29 * ring + .35 * np.sin(112 * u + 60 * v))
            wood = mix([100, 64, 52], [205, 147, 104], .31 + .21 * rings + .35 * smooth(-1, 1, v / radius))
            wood = mix(wood, [110, 72, 55], smooth(.77, .93, ring))
            self.paint(scene, wood, 1 - smooth(.93, 1.035, ring))

    def stone(self, scene, stone):
        x, y = self.x, self.y
        sx, sy, w, h, seed = stone
        tx, ty = (x - sx) / w, (y - sy) / h
        r = np.hypot(tx + .19 * ty, ty) + .07 * np.sin(3 * tx + seed * 7)
        light = smooth(-.71, .85, ty - np.sign(sx) * .31 * tx)
        rock = mix([47, 40, 54], [164, 139, 129], light * (.69 + .31 * seed))
        self.paint(scene, rock, 1 - smooth(.89, 1.05, r))

    def colors(self, phase):
        x, y = self.x, self.y
        scene = self.sky.copy()
        t = TAU * phase
        pulse = .91 + .07 * math.sin(3 * t) + .02 * math.cos(7 * t)
        light = pulse * np.exp(-((x / .93) ** 2 + ((y + .15) / .56) ** 2))
        scene += light[..., None] * [54, 27, 11]
        shadow = np.exp(-((x / .87) ** 4 + ((y + .29) / .20) ** 2))
        self.paint(scene, [51, 36, 42], .65 * shadow)
        for stone in self.stones:
            if stone[1] >= -.25:
                self.stone(scene, stone)
        self.log(scene, (-.11, .02), (-.69, -.18), .107)
        self.log(scene, (.08, .018), (.69, -.16), .105)
        self.log(scene, (.32, .06), (-.28, -.085), .081, cap=False)
        coal_bed = np.hypot(x / .42, (y + .145) / .14)
        self.paint(scene, [94, 40, 39], 1 - smooth(.55, 1.13, coal_bed))
        for cx, cy, r, seed in self.coals:
            coal = np.hypot((x - cx) / 1.2, y - cy)
            glow = .56 + .38 * math.sin(5 * t + seed * TAU)
            self.paint(scene, mix([130, 44, 31], [255, 178, 72], glow), 1 - smooth(r * .59, r, coal))

        layers, height, sway = self.flames(phase)
        smoke_y = y - height + .12
        smoke_x = sway - .07 + .16 * np.sin(7 * smoke_y - 2 * t) + .12 * np.sin(3 * smoke_y - t)
        smoke = np.exp(-((x - smoke_x) / (.065 + .075 * np.maximum(0, smoke_y))) ** 2)
        smoke *= smooth(-.09, .14, smoke_y) * (1 - smooth(.25, .90, smoke_y))
        self.paint(scene, [128, 120, 159], .29 * smoke)
        flame_glow = np.exp(-((x - sway * .42) / .60) ** 2 - ((y - .39) / .70) ** 2) * pulse
        scene += flame_glow[..., None] * [48, 23, 3]
        for d, low, high, reach in zip(layers,
                                      ([251, 107, 34], [255, 185, 58], [255, 245, 164]),
                                      ([230, 122, 42], [255, 207, 104], [255, 244, 192]),
                                      (1.27, .9, .59)):
            color = mix(low, high, smooth(.04, reach, y))
            shine = np.exp(-((x + .12) / .40) ** 2 - ((y - .15) / .46) ** 2)
            color = mix(color, [255, 250, 211], .48 * shine * (1 - smooth(.17, .75, reach)))
            self.paint(scene, color, 1 - smooth(-.014, .014, d))
        for root, delay in [(-.33, .11), (.29, .57)]:
            age = (2 * phase + delay) % 1
            d = self.teardrop(root + .16 * age, .75 + .77 * age, .083 * (1 - .49 * age), .19 - .073 * age, sway * .29)
            alpha = smooth(.02, .13, age) * (1 - smooth(.56, .85, age))
            self.paint(scene, [255, 156, 51], alpha * (1 - smooth(-.014, .017, d)))

        self.log(scene, (.15, -.015), (-.44, -.34), .126)
        self.log(scene, (-.13, -.023), (.43, -.37), .135)
        for stone in self.stones:
            if stone[1] < -.25:
                self.stone(scene, stone)
        for offset, drift, speed, spread, tint, span in self.embers:
            age = (offset + (2 + int(2 * speed)) * phase) % 1
            ey = .14 + age * (1.22 + .98 * span)
            ex = (drift - .5) * (.65 + spread * age) + .16 * np.sin(TAU * age + tint * 5)
            strength = smooth(.04, .16, age) * (1 - smooth(.42 + .28 * span, .97, age))
            r = np.hypot((x - ex) / .022, (y - ey) / (.026 + .019 * speed))
            self.paint(scene, [255, 167 + 54 * tint, 77], strength * np.exp(-r * r))
        return np.clip(scene, 0, 255), layers[0]
