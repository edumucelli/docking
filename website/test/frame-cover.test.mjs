import assert from "node:assert/strict";
import { test } from "node:test";
import { createFrameCover } from "../live/frame-cover.mjs";

test("framebuffer coverage preserves signed coordinates and falls back on an unavailable marker", () => {
  const cover = createFrameCover();
  const seen = [];
  cover.addEventListener("change", () => seen.push(cover.rects));
  const update = rgb => {
    const data = new Uint8Array(cover.width * 4);
    for (let i = 0; i < rgb.length; i++) data[i + Math.floor(i / 3)] = rgb[i];
    return cover.update({
      getImageData: (x, y, width, height) => {
        assert.deepEqual([x, y, width, height], [0, 0, 173, 1]);
        return { data };
      },
    });
  };
  const signature = [68, 79, 67, 75, 1];
  const window = [...signature, 1, 255, 254, 1, 232, 0, 124, 0, 72];

  assert.equal(update([]), false);
  assert.equal(update(window), true);
  assert.equal(update(window), true);
  assert.equal(update([...signature, 255]), true);
  assert.equal(update([...signature, 0]), true);
  assert.deepEqual(seen, [[[-2, 488, 124, 72]], null, []]);
});
