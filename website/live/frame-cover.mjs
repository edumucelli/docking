const signature = [68, 79, 67, 75, 1];
const limit = 64;
const headerSize = 6;
const rectangleSize = 8;

// The compositor stores coverage beside the desktop in its first framebuffer row.
export function createFrameCover() {
  const source = new EventTarget();
  source.width = Math.ceil((headerSize + limit * rectangleSize) / 3);
  source.rects = null;
  const bytes = new Uint8Array(source.width * 3);
  const packet = new DataView(bytes.buffer);
  let previous;

  source.update = context => {
    const rgba = context.getImageData(0, 0, source.width, 1).data;
    for (let x = 0; x < source.width; x++) {
      bytes[3 * x] = rgba[4 * x];
      bytes[3 * x + 1] = rgba[4 * x + 1];
      bytes[3 * x + 2] = rgba[4 * x + 2];
    }
    const marked = signature.every((value, i) => bytes[i] === value);
    const count = bytes[5];
    if (!marked || count > limit) {
      previous = null;
      if (source.rects !== null) {
        source.rects = null;
        source.dispatchEvent(new Event("change"));
      }
      return marked;
    }
    const size = headerSize + count * rectangleSize;
    if (previous?.length === size && previous.every((value, i) => bytes[i] === value)) return true;

    const rectangles = [];
    for (let offset = headerSize; offset < size; offset += rectangleSize) {
      rectangles.push([
        packet.getInt16(offset), packet.getInt16(offset + 2),
        packet.getUint16(offset + 4), packet.getUint16(offset + 6),
      ]);
    }
    previous = bytes.slice(0, size);
    source.rects = rectangles;
    source.dispatchEvent(new Event("change"));
    return true;
  };
  return source;
}
