import { assembleIconSvg, beginSpriteMotion, decodeShelfSvg, drawShelfSprites, loadIconOps, nativeIconMatrix } from "./shelf-sprites.mjs";

const frameLimit = 512 * 1024;
const hoverInterval = 45;
const dropPaintLimit = 600;
const seedLifetime = 500;
const pressPreviewLifetime = 420;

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

function containsPoint([left, top, width, height], x, y) {
  return x >= left && x < left + width && y >= top && y < top + height;
}

export async function openShelf(vm, canvas, poses, lifetime, startup, frameCover, getCursor) {
  const search = new URLSearchParams(location.search);
  const localDrag = search.get("localDrag") !== "0";
  const earlySignal = localDrag && search.get("earlySignal") !== "0";
  const rememberSeed = earlySignal && search.get("rememberSeed") !== "0";
  const usePressPreview = earlySignal && search.get("pressPreview") !== "0";
  const firefoxSvg = search.get("ffCanvas") === "0" && navigator.userAgent.includes("Firefox/");
  const svg = firefoxSvg ? await import("./shelf-svg.mjs") : null;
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
  const cursorObserver = new MutationObserver(() => {
    if (pressSource) queuePaint();
  });
  cursorObserver.observe(canvas, {attributes: true, attributeFilter: ["style"]});
  align();

  const screenContext = overlay.getContext("2d", {desynchronized: typeof OffscreenCanvas === "function"});
  const buffer = screenContext.getContextAttributes?.().desynchronized
    ? new OffscreenCanvas(overlay.width, overlay.height)
    : null;
  const context = buffer ? buffer.getContext("2d") : screenContext;
  const images = new Map();
  const decoded = new Map();
  const decoder = new TextDecoder();
  const replay = { adapt: true };
  let received, current, streamCover = [], cover = frameCover?.rects ?? streamCover, readingFrame = false;
  let canDeferCoverage = false, coverControl = 0, awaitingCover = null;
  let pointer, nextPoint, lastWrite = -Infinity, timer, writing = false, sentHover = false;
  let paintRequest, pressed = false, suspended = 0, closed = false;
  let dragPoint, dragVisual, dragCancelled = false, dropPaintUntil = 0, dropTimer;
  let downSeed, initialDragFrame, recentSeed, recentSeedAt;
  let downPoint, dragPress, pressPreviewTimer, pressSource;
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
    clearTimeout(dropTimer);
    clearDragPress();
    cancelAnimationFrame(paintRequest);
    observer.disconnect();
    cursorObserver.disconnect();
    layer?.close();
    overlay.remove();
    canvas.removeAttribute("data-docking-drag");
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

  function paintDrag(frame, top, now) {
    if (!localDrag || (!pressed && (!dragVisual || now >= dropPaintUntil)) || !dragPoint || !frame?.dragPlan ||
        awaitingCover !== null) return false;
    const [index, left, width, centers] = frame.dragPlan;
    const [x, y] = dragPoint;
    const stride = 6 + 3 * centers.length;
    const at = x * stride;
    if (poses.length !== stride * frame.width || x < 0 || x >= frame.width ||
        !insidePose(at, x, y - top) || (pressed && cover.some(rect => containsPoint(rect, x, y)))) return false;
    const pose = poses.subarray(at, at + stride);
    const priorIndex = dragVisual?.index ?? index;
    const insertion = centers.findIndex(center => x < center);
    const gap = insertion < 0 ? centers.length : insertion;
    const destination = pressed ? Math.min(centers.length - 1, gap - Number(gap > priorIndex)) : priorIndex;
    const targets = frame.sprites.map((sprite, i) => nativeIconMatrix(pose, i + Number(i >= destination), sprite));
    const previous = dragVisual?.matrices ?? frame.sprites.map(sprite => sprite.matrix);
    const step = 1 - Math.exp(-Math.max(8, Math.min(35, now - (dragVisual?.at ?? now))) / 22);
    let moving = false;
    const blend = (matrix, from) => matrix.map((value, j) => {
      const origin = from[j];
      if (Math.abs(value - origin) < (j < 4 ? 0.002 : 0.2)) return value;
      moving = true;
      return origin + step * (value - origin);
    });
    const matrices = targets.map((matrix, i) => blend(matrix, previous[i]));
    const cursor = getCursor?.();
    const nativeCursor = cursor?.w >= poses[8] && cursor.h >= poses[8] &&
        cursor.hotx >= cursor.w / 4 && cursor.hoty >= cursor.h / 4;
    if (nativeCursor) pressSource = null;
    else if (frame.pressSprite && !pressSource) pressSource = {sprite: frame.pressSprite, until: now + dropPaintLimit};
    const source = pressed && pressSource && now < pressSource.until ? pressSource.sprite : null;
    const sourceMatrix = source ? blend(nativeIconMatrix(pose, destination, source), dragVisual?.sourceMatrix ?? source.matrix) : null;
    dragVisual = {index: destination, matrices, at: now};
    if (sourceMatrix) dragVisual.sourceMatrix = sourceMatrix;
    context.drawImage(frame.image, left, 0, width, frame.height, pose[0], 0, pose[1], frame.height);
    for (let i = 0; i < matrices.length; i++) {
      const sprite = frame.sprites[i];
      context.setTransform(...matrices[i]);
      context.drawImage(sprite.image, 0, 0, sprite.width, sprite.height);
    }
    if (sourceMatrix) {
      context.setTransform(...sourceMatrix);
      context.drawImage(source.image, 0, 0, source.width, source.height);
    }
    context.resetTransform();
    if (moving) queuePaint();
    return true;
  }

  function present() {
    if (!buffer) return;
    // Publish the shelf and its cutouts together on the low-latency canvas.
    screenContext.globalCompositeOperation = "copy";
    screenContext.drawImage(buffer, 0, 0);
  }

  function paint() {
    if (!current || closed) return;
    const { image, width, height, sprites } = current;
    if (overlay.height !== height) {
      overlay.height = height;
      if (buffer) buffer.height = height;
      align();
    }
    const top = canvas.height - height;
    const now = performance.now();
    const moving = !pressed && !current.dragging && now >= suspended;
    let pose;
    context.clearRect(0, 0, overlay.width, overlay.height);
    const candidate = initialDragFrame ?? pressPreview();
    const dragFrame = current.dragging || candidate?.height !== height ? current : candidate;
    if (paintDrag(dragFrame, top, now)) {
      for (const [left, y, w, h] of cover) context.clearRect(left, y - top, w, h);
      layer?.hide();
      present();
      return;
    }
    dragVisual = null;
    if (moving && pointer && (current.poseX !== undefined || current.dragSeedShelf)) {
      const [x, y] = pointer;
      const stride = 6 + 3 * sprites.length;
      const at = x * stride;
      const baseline = current.poseX * stride;
      if (poses.length === stride * width && insidePose(at, x, y - top)) {
        const verified = current.poseX !== undefined && insidePose(baseline, x, y - top);
        let source;
        if (verified) {
          source = [poses[baseline], current.shelfWidth];
        } else if (current.dragSeedShelf && awaitingCover === null &&
            current.inputRect && containsPoint(current.inputRect, x, y - top) &&
            !cover.some(rect => containsPoint(rect, x, y))) {
          // A moving guest frame can still carry a valid shelf slice and item layout.
          source = current.dragSeedShelf;
        }
        if (source) {
          pose = poses.subarray(at, at + stride);
          context.drawImage(image, source[0], 0, source[1], height, pose[0], 0, pose[1], height);
        }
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
    present();
    ready();
  }

  function syncFrameCover() {
    if (closed || !frameCover) return;
    const available = frameCover.rects !== null;
    if (canDeferCoverage && available !== Boolean(coverControl & 1)) {
      // Match a fresh fallback mask to the loss that requested it.
      coverControl = ((coverControl + 2) & 65534) | Number(available);
      awaitingCover = available ? null : coverControl;
      void writer.write(Uint8Array.of(255, 240, coverControl >> 8, coverControl)).catch(close);
    }
    if (!available && awaitingCover !== null) return;
    cover = frameCover.rects ?? streamCover;
    if (!current) return;
    cancelAnimationFrame(paintRequest);
    paintRequest = null;
    paint();
  }

  frameCover?.addEventListener("change", syncFrameCover, {signal: events.signal});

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

  function canvasPoint(event) {
    const {x, y, width, height} = canvas.getBoundingClientRect();
    return [
      Math.floor((event.clientX - x) * canvas.width / width),
      Math.floor((event.clientY - y) * canvas.height / height),
    ];
  }

  canvas.addEventListener("mousemove", event => {
    if (localDrag && pressed) {
      dragPoint = event.buttons === 1 && !dragCancelled &&
        !event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey
        ? canvasPoint(event) : null;
      queuePaint();
    }
    if (awaitingCover !== null || event.buttons || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return pauseHover();
    const [x, y] = canvasPoint(event);
    if (x < 0 || x >= canvas.width || y < canvas.height - 125 || y >= canvas.height ||
        cover.some(rect => containsPoint(rect, x, y))) {
      pauseHover();
      return;
    }
    if (pointer?.[0] !== x || pointer?.[1] !== y) queuePaint();
    pointer = nextPoint = [x, y];
    sentHover = true;
    queueHover();
  }, options);
  canvas.addEventListener("pointerdown", event => {
    const [x, y] = canvasPoint(event);
    canvas.toggleAttribute("data-docking-drag", awaitingCover === null && event.button === 0 && Boolean(current?.inputRect) &&
      containsPoint(current.inputRect, x, y - (canvas.height - current.height)) &&
      !cover.some(rect => containsPoint(rect, x, y)));
    clearTimeout(dropTimer);
    dropPaintUntil = 0;
    pressed = true;
    clearDragPress();
    downPoint = canvas.hasAttribute("data-docking-drag") ? [x, y] : null;
    downSeed = earlySignal && current?.dragSeeds ? current : null;
    if (!downSeed && rememberSeed && recentSeed && current?.width === recentSeed.width &&
        current.height === recentSeed.height && performance.now() - recentSeedAt <= seedLifetime) {
      downSeed = recentSeed;
    }
    initialDragFrame = null;
    dragPoint = null;
    dragVisual = null;
    dragCancelled = false;
    suspend();
  }, options);
  for (const event of ["mouseleave", "contextmenu"]) canvas.addEventListener(event, pauseHover, options);
  for (const event of ["wheel", "keydown"]) canvas.addEventListener(event, () => {
    dragCancelled = true;
    downPoint = null;
    clearDragPress();
    initialDragFrame = downSeed = null;
    clearTimeout(dropTimer);
    dropPaintUntil = 0;
    dragPoint = null;
    suspend();
  }, options);
  for (const event of ["pointerup", "pointercancel", "blur"]) {
    window.addEventListener(event, detail => {
      // noVNC focuses the canvas after the pointer press.
      if (event === "blur" && detail.target !== window) return;
      pressed = false;
      const nativeDrag = current?.dragging || initialDragFrame;
      downPoint = null;
      clearDragPress();
      initialDragFrame = downSeed = null;
      clearTimeout(dropTimer);
      dropPaintUntil = 0;
      if (nativeDrag && dragVisual && dragPoint && detail.type === "pointerup" && detail.button === 0) {
        const [x, y] = canvasPoint(detail);
        if (Math.abs(x - dragPoint[0]) <= 2 && Math.abs(y - dragPoint[1]) <= 2) {
          // Keep the rendered destination while GTK finishes the same drop.
          dropPaintUntil = performance.now() + dropPaintLimit;
          dropTimer = setTimeout(() => {
            dropPaintUntil = 0;
            dragPoint = null;
            queuePaint();
          }, dropPaintLimit);
        }
      }
      if (!dropPaintUntil) dragPoint = null;
      queuePaint();
      canvas.removeAttribute("data-docking-drag");
    }, options);
  }

  function verifyDragSource(message) {
    if (!earlySignal || !pressed || dragCancelled || !downSeed || current?.dragging ||
        !canvas.hasAttribute("data-docking-drag") || !Array.isArray(message) || message.length !== 3) return null;
    const [index, centers, keys] = message;
    const {sprites, dragSeeds, dragSeedShelf} = downSeed;
    if (!Number.isInteger(index) || index < 0 || index >= sprites.length ||
        !Array.isArray(keys) || keys.length !== dragSeeds.length ||
        !keys.every((key, i) => key === dragSeeds[i]) ||
        !Array.isArray(centers) || centers.length !== sprites.length ||
        !centers.every((value, i) => Number.isFinite(value) && value > (centers[i - 1] ?? 0) && value < canvas.width)) return null;
    return {
      ...downSeed,
      sprites: sprites.filter((_, i) => i !== index),
      dragPlan: [index, ...dragSeedShelf, centers],
    };
  }

  function acceptDragStart(message) {
    const frame = verifyDragSource(message);
    if (!frame) return;
    const matched = dragPress?.frame.dragPlan[0] === frame.dragPlan[0];
    const source = matched ? pressSource : null;
    if (dragPress && !matched) dragVisual = null;
    clearDragPress();
    pressSource = source;
    initialDragFrame = frame;
    queuePaint();
  }

  function acceptDragPress(message) {
    if (!usePressPreview || !downPoint || initialDragFrame || !Array.isArray(message) || message.length !== 6) return;
    const [index, , , x, y, distance] = message;
    if (!Number.isInteger(x) || !Number.isInteger(y) ||
        Math.abs(x - downPoint[0]) > 2 || Math.abs(y - downPoint[1]) > 2 ||
        !Number.isInteger(distance) || distance <= 0 || distance > 80) return;
    const frame = verifyDragSource(message.slice(0, 3));
    if (!frame) return;
    frame.pressSprite = downSeed.sprites[index];
    dragPress = {x, y, distance, frame};
    queuePaint();
  }

  function clearDragPress() {
    dragPress = null;
    pressSource = null;
    clearTimeout(pressPreviewTimer);
    pressPreviewTimer = null;
  }

  function pressPreview() {
    if (!pressed || !dragPress || !dragPoint) return null;
    if (pressPreviewTimer == null) {
      const {x, y, distance} = dragPress;
      if (Math.max(Math.abs(dragPoint[0] - x), Math.abs(dragPoint[1] - y)) <= distance) return null;
      pressPreviewTimer = setTimeout(() => {
        clearDragPress();
        queuePaint();
      }, pressPreviewLifetime);
    }
    return dragPress.frame;
  }

  async function applyFrames() {
    if (readingFrame) return;
    readingFrame = true;
    try {
      while (received && !closed) {
        const { svg, icons, width, height, poseX, shelfWidth, inputRect, dragging, dragPlan, dragSeeds, dragSeedShelf } = received;
        received = null;
        const separate = icons && (dragging || (!pressed && performance.now() >= suspended));
        const parts = separate ? await loadIconOps(svg, icons, images, decoded) : null;
        let frame;
        if (parts) {
          frame = { ...parts, width, height, shelfWidth, dragging };
          if (dragging && Array.isArray(dragPlan) && dragPlan.length === 4) {
            const [index, x, extent, centers] = dragPlan;
            if (Number.isInteger(index) && index >= 0 && index <= parts.sprites.length &&
                Number.isFinite(x) && x >= 0 && Number.isFinite(extent) && extent > 0 &&
                x + extent <= width && Array.isArray(centers) && centers.length === parts.sprites.length + 1 &&
                centers.every((value, i) => Number.isFinite(value) && value > (centers[i - 1] ?? 0) && value < width)) {
              frame.dragPlan = dragPlan;
            }
          }
          if (!layer && !dragging) beginSpriteMotion(frame, current, performance.now(), true);
          if (matchesPose(frame, poses, poseX)) frame.poseX = poseX;
          if (Array.isArray(dragSeeds) && dragSeeds.length === parts.sprites.length &&
              Array.isArray(dragSeedShelf) && dragSeedShelf.length === 2) {
            const [left, extent] = dragSeedShelf;
            if (Number.isFinite(left) && left >= 0 && Number.isFinite(extent) &&
                extent > 0 && left + extent <= width) {
              frame.dragSeeds = dragSeeds;
              frame.dragSeedShelf = dragSeedShelf;
              recentSeed = frame;
              recentSeedAt = performance.now();
            }
          }
        } else {
          const markup = (icons ? assembleIconSvg(svg, icons) : svg).replace(/docking-image:\d+/g, key => {
            if (!images.has(key)) throw new Error(`Missing dock image ${key}`);
            return `data:image/png;base64,${images.get(key)}`;
          });
          frame = { image: await decodeShelfSvg(markup), width, height };
        }
        if (closed) break;
        const firstFrame = !current;
        if (dropPaintUntil && !dragging) {
          clearTimeout(dropTimer);
          dropPaintUntil = 0;
          dragPoint = null;
        }
        if (dragging) {
          const source = initialDragFrame || current?.dragging ? pressSource : null;
          clearDragPress();
          pressSource = source;
          initialDragFrame = downSeed = null;
        }
        current = frame;
        current.inputRect = inputRect;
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
          streamCover = frame.cover || [];
          if (frame.frameCoverageControl === true && !canDeferCoverage) {
            canDeferCoverage = true;
            syncFrameCover();
          }
          if (awaitingCover !== null && frame.coverReply === awaitingCover) awaitingCover = null;
          const usingStreamCover = frameCover?.rects == null && awaitingCover === null;
          if (usingStreamCover) cover = streamCover;
          if (frame.svg === undefined) {
            if (frame.dragPress) acceptDragPress(frame.dragPress);
            if (frame.dragStart) acceptDragStart(frame.dragStart);
            if (current && usingStreamCover) queuePaint();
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
