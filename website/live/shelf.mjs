import { assembleIconSvg, beginSpriteMotion, decodeShelfSvg, drawShelfSprites, loadIconOps } from "./shelf-sprites.mjs";

const frameLimit = 512 * 1024;
const hoverInterval = 45;

function matchesPose(frame, poses, x) {
  if (!Number.isInteger(x) || x < 0 || x >= frame.width ||
      !Number.isFinite(frame.shelfWidth) || frame.shelfWidth <= 0 || frame.shelfWidth > frame.width) return false;
  const stride = 6 + 3 * frame.sprites.length;
  if (poses.length !== stride * frame.width) return false;
  const start = x * stride + 6;
  return frame.sprites.every(({ width, height, matrix: [a, b, c, d, tx, ty] }, i) => {
    const at = start + 3 * i;
    return b === 0 && c === 0 && Math.abs(a * width - poses[at + 2]) < 0.002 &&
      Math.abs(d * height - poses[at + 2]) < 0.002 && Math.abs(tx - poses[at]) < 0.002 &&
      Math.abs(ty - poses[at + 1]) < 0.002;
  });
}

export async function openShelf(vm, canvas, poses, lifetime, startup) {
  const firefox = navigator.userAgent.includes("Firefox/");
  const svg = firefox ? await import("./shelf-svg.mjs") : null;
  startup.throwIfAborted();
  const connection = await vm.vsock.connect(5913);
  if (startup.aborted) {
    connection.close();
    startup.throwIfAborted();
  }
  const reader = connection.readable.getReader();
  const writer = connection.writable.getWriter();
  const events = new AbortController();
  const options = { capture: true, signal: events.signal };
  const parent = canvas.parentElement;
  const overlay = document.createElement("canvas");
  overlay.dataset.browserShelf = "";
  overlay.width = canvas.width;
  overlay.height = 1;
  overlay.style.cssText = "position:absolute;z-index:1;pointer-events:none";
  const positioning = parent.style.position;
  parent.style.position = "relative";
  parent.append(overlay);
  const layer = svg?.createSvgIconLayer(parent, canvas.width, canvas.height);
  const observer = new ResizeObserver(align);
  observer.observe(canvas);
  observer.observe(parent);
  align();

  const context = overlay.getContext("2d");
  const images = new Map();
  const decoded = new Map();
  const decoder = new TextDecoder();
  const replay = { adapt: true };
  let received, current, cover = [], readingFrame = false;
  let pointer, nextPoint, lastWrite = -Infinity, timer, writing = false, sentHover = false;
  let paintRequest, pressed = false, suspended = 0, closed = false;
  let ready, fail;
  const first = new Promise((resolve, reject) => { ready = resolve; fail = reject; });
  const abort = () => close(startup.reason || lifetime.reason);
  lifetime.addEventListener("abort", abort, { once: true });
  startup.addEventListener("abort", abort, { once: true });

  function align() {
    const screen = canvas.getBoundingClientRect();
    const bounds = parent.getBoundingClientRect();
    const top = screen.top - bounds.top + parent.scrollTop;
    const croppedHeight = screen.height * overlay.height / canvas.height;
    const horizontal = {
      left: `${screen.left - bounds.left + parent.scrollLeft}px`,
      width: `${screen.width}px`,
    };
    Object.assign(overlay.style, horizontal, {
      top: `${top + screen.height - croppedHeight}px`,
      height: `${croppedHeight}px`,
    });
    if (layer) Object.assign(layer.root.style, horizontal, {
      top: `${top}px`,
      height: `${screen.height}px`,
    });
  }

  function close(error) {
    if (closed) return;
    closed = true;
    lifetime.removeEventListener("abort", abort);
    startup.removeEventListener("abort", abort);
    fail(error || new Error("The dock painting stream closed."));
    events.abort();
    clearTimeout(timer);
    cancelAnimationFrame(paintRequest);
    observer.disconnect();
    layer?.close();
    overlay.remove();
    parent.style.position = positioning;
    void writer.abort().catch(() => {});
    void reader.cancel().catch(() => {});
    connection.close();
  }

  function queuePaint() {
    if (!paintRequest) paintRequest = requestAnimationFrame(() => {
      paintRequest = null;
      paint();
    });
  }

  function insidePose(at, x, y) {
    return x >= poses[at + 2] && x < poses[at + 2] + poses[at + 4] &&
      y >= poses[at + 3] && y < poses[at + 3] + poses[at + 5];
  }

  function paint() {
    if (!current || closed) return;
    const { image, width, height, sprites } = current;
    if (overlay.height !== height) {
      overlay.height = height;
      align();
    }
    const top = canvas.height - height;
    const now = performance.now();
    const moving = !pressed && now >= suspended;
    let pose;
    context.clearRect(0, 0, overlay.width, overlay.height);
    if (moving && pointer && current.poseX !== undefined) {
      const [x, y] = pointer;
      const stride = 6 + 3 * sprites.length;
      const at = x * stride;
      const baseline = current.poseX * stride;
      if (insidePose(at, x, y - top) && insidePose(baseline, x, y - top)) {
        pose = poses.subarray(at, at + stride);
        context.drawImage(image, poses[baseline], 0, current.shelfWidth, height, pose[0], 0, pose[1], height);
      }
    }
    if (!pose) context.drawImage(image, 0, 0, width, height);
    if (layer && sprites && moving) {
      layer.showPose(current, top, cover, pose);
    } else {
      layer?.hide();
      if (!sprites || !moving) {
        replay.poses = null;
        replay.target = null;
      }
      if (current.poseX === undefined || !moving) replay.catchingUp = false;
      if (sprites && drawShelfSprites(context, current, 0, now, pose, moving ? replay : null)) queuePaint();
    }
    for (const [left, y, w, h] of cover) context.clearRect(left, y - top, w, h);
    ready();
  }

  function queueHover() {
    if (closed || !nextPoint || writing || timer) return;
    timer = setTimeout(sendHover, Math.max(0, hoverInterval - (performance.now() - lastWrite)));
  }

  function sendHover() {
    timer = null;
    if (closed || writing || !nextPoint) return;
    const [x, y] = nextPoint;
    nextPoint = null;
    writing = true;
    lastWrite = performance.now();
    void writer.write(Uint8Array.of(x >> 8, x, y >> 8, y)).catch(close).finally(() => {
      writing = false;
      queueHover();
    });
  }

  function pauseHover() {
    if (pointer) {
      pointer = null;
      queuePaint();
    }
    if (!sentHover) return;
    sentHover = false;
    nextPoint = [65535, 65535];
    clearTimeout(timer);
    sendHover();
  }

  function suspend() {
    suspended = performance.now() + 250;
    pauseHover();
    if (!current) return;
    current.from = null;
    paint();
  }

  canvas.addEventListener("mousemove", event => {
    if (event.buttons || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return pauseHover();
    const bounds = canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - bounds.x) * canvas.width / bounds.width);
    const y = Math.floor((event.clientY - bounds.y) * canvas.height / bounds.height);
    if (x < 0 || x >= canvas.width || y < canvas.height - 125 || y >= canvas.height ||
        cover.some(([left, top, w, h]) => x >= left && x < left + w && y >= top && y < top + h)) {
      pauseHover();
      return;
    }
    if (pointer?.[0] !== x || pointer?.[1] !== y) queuePaint();
    pointer = nextPoint = [x, y];
    sentHover = true;
    queueHover();
  }, options);
  canvas.addEventListener("pointerdown", () => { pressed = true; suspend(); }, options);
  for (const event of ["mouseleave", "contextmenu"]) canvas.addEventListener(event, pauseHover, options);
  for (const event of ["wheel", "keydown"]) canvas.addEventListener(event, suspend, options);
  for (const event of ["pointerup", "pointercancel", "blur"]) {
    window.addEventListener(event, () => { pressed = false; }, options);
  }

  async function applyFrames() {
    if (readingFrame) return;
    readingFrame = true;
    try {
      while (received && !closed) {
        const { svg, icons, width, height, poseX, shelfWidth } = received;
        received = null;
        const separate = icons && !pressed && performance.now() >= suspended;
        const parts = separate ? await loadIconOps(svg, icons, images, decoded) : null;
        let frame;
        if (parts) {
          frame = { ...parts, width, height, shelfWidth };
          if (!layer) beginSpriteMotion(frame, current, performance.now(), true);
          if (matchesPose(frame, poses, poseX)) frame.poseX = poseX;
        } else {
          const markup = (icons ? assembleIconSvg(svg, icons) : svg).replace(/docking-image:\d+/g, key => {
            if (!images.has(key)) throw new Error(`Missing dock image ${key}`);
            return `data:image/png;base64,${images.get(key)}`;
          });
          frame = { image: await decodeShelfSvg(markup), width, height };
        }
        if (closed) break;
        const firstFrame = !current;
        current = frame;
        if (firstFrame) paint();
        else queuePaint();
      }
    } catch (error) {
      close(error);
    } finally {
      readingFrame = false;
    }
  }

  void (async () => {
    let buffer = new Uint8Array();
    try {
      // The snapshot's dock drawing channel accepts the same four-byte controls as its pointer updates.
      await writer.write(Uint8Array.from([254, 253, 251, 250, 248, 247, 246, 244, 241].flatMap(code => [255, code, 0, 1])));
      while (!closed) {
        const { value, done } = await reader.read();
        if (done) break;
        if (buffer.length) {
          const combined = new Uint8Array(buffer.length + value.length);
          combined.set(buffer);
          combined.set(value, buffer.length);
          buffer = combined;
        } else buffer = value;
        let offset = 0;
        const header = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
        while (offset + 4 <= buffer.length) {
          const length = header.getUint32(offset);
          if (!length || length > frameLimit) throw new Error("Invalid dock frame length.");
          if (offset + 4 + length > buffer.length) break;
          const frame = JSON.parse(decoder.decode(buffer.subarray(offset + 4, offset + 4 + length)));
          offset += 4 + length;
          cover = frame.cover || [];
          if (frame.svg === undefined) {
            if (current) queuePaint();
            continue;
          }
          if (frame.width !== canvas.width || frame.height <= 0 || frame.height > canvas.height) {
            throw new Error("Invalid dock frame dimensions.");
          }
          for (const [key, value] of Object.entries(frame.images)) images.set(key, value);
          received = frame;
        }
        buffer = buffer.subarray(offset);
        void applyFrames();
      }
    } catch (error) {
      close(error);
    } finally {
      close();
      reader.releaseLock();
    }
  })();
  await first;
  startup.removeEventListener("abort", abort);
}
