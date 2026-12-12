import assert from "node:assert/strict";
import test from "node:test";
import {pressLevel, releaseLevel, tonguePop} from "./web/stoke.mjs";

test("a hold ramps up within 200 ms and stays at full intensity", () => {
  assert.equal(pressLevel(0, 0), 0);
  assert.equal(pressLevel(0, 100), .5);
  assert.equal(pressLevel(0, 200), 1);
  assert.equal(pressLevel(0, 2400), 1);
  assert.equal(pressLevel(.45, 0), .45);
});

test("releasing a full hold or a quick tap settles in 350 ms", () => {
  for (const level of [1, .33]) {
    assert.equal(releaseLevel(level, 0), level);
    assert.equal(releaseLevel(level, 175), level / 2);
    assert.equal(releaseLevel(level, 350), 0);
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
