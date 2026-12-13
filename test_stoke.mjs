import assert from "node:assert/strict";
import test from "node:test";
import {flameScale, springLevel, tonguePop} from "./web/stoke.mjs";

const idle = {level: 0, velocity: 0};
const held = {level: 1, velocity: 0};

test("press stretches upward, overshoots near 100 ms, then settles at the held size", () => {
  const rising = flameScale(springLevel(idle, 1, 30));
  const overshoot = springLevel(idle, 1, 100);
  assert.ok(rising.height > 1.23 && rising.width < 1);
  assert.ok(overshoot.level > 1.07 && overshoot.level < 1.12);
  assert.ok(flameScale(overshoot).height > 1.35);
  assert.deepEqual(springLevel(idle, 1, 400), held);
});

test("release squashes down, bounces below idle near 145 ms, then settles", () => {
  const dropping = flameScale(springLevel(held, 0, 55));
  const undershoot = springLevel(held, 0, 145);
  assert.ok(dropping.height < 1 && dropping.width > 1);
  assert.ok(undershoot.level < -.07 && undershoot.level > -.12);
  assert.ok(flameScale(undershoot).height < .9 && flameScale(undershoot).width > 1);
  assert.deepEqual(springLevel(held, 0, 450), idle);
  assert.ok(springLevel({level: .33, velocity: 0}, 0, 145).level < 0);
});

test("the spring preserves position and velocity across retargeting and frame intervals", () => {
  function close(actual, expected) {
    assert.ok(Math.abs(actual.level - expected.level) < 1e-10);
    assert.ok(Math.abs(actual.velocity - expected.velocity) < 1e-10);
  }
  const rising = springLevel(idle, 1, 37);
  close(springLevel(rising, 0, 0), rising);
  for (const interval of [7, 16, 33]) {
    let state = rising, elapsed = 0;
    for (; elapsed + interval <= 143; elapsed += interval) {
      state = springLevel(state, 0, interval);
    }
    close(springLevel(state, 0, 143 - elapsed), springLevel(rising, 0, 143));
  }
});

test("the three tongues pop independently and stay bounded", () => {
  const samples = [0, 1, 2].map(tongue =>
    Array.from({length: 20}, (_, i) => tonguePop(i * 31, tongue)));
  for (const values of samples) {
    assert.ok(values.every(value => 0 <= value && value <= 1));
    assert.ok(Math.max(...values) - Math.min(...values) > .5);
  }
  assert.notDeepEqual(samples[0], samples[1]);
  assert.notDeepEqual(samples[1], samples[2]);
});
