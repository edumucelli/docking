import assert from "node:assert/strict";
import test from "node:test";
import { drawShelfSprites } from "../live/shelf-sprites.mjs";

test("shelf icons slow down as they settle on a stationary target", () => {
  const context = {
    drawImage() {},
    resetTransform() {},
    setTransform() {},
  };
  const frame = { sprites: [{ width: 32, height: 32 }] };
  const replay = { adapt: true };
  const from = [0, 0, 0, 0, 0, 0, 0, 0, 32];
  const target = [0, 0, 0, 0, 0, 0, 20, 0, 32];
  drawShelfSprites(context, frame, 0, 0, from, replay);

  let previous = 0;
  const steps = [];
  for (let tick = 1; tick <= 10; tick++) {
    const moving = drawShelfSprites(context, frame, 0, tick * 16, target, replay);
    const current = replay.poses[0][4];
    steps.push(current - previous);
    previous = current;
    if (!moving) break;
  }

  assert.equal(previous, 20);
  assert.ok(steps.every(step => step > 0 && step <= 5));
  assert.ok(steps.at(-1) < steps.at(-2));
  assert.ok(steps.at(-2) < steps[0]);
});
