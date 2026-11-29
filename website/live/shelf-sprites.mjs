export async function decodeShelfSvg(markup) {
  const url = URL.createObjectURL(new Blob([markup], { type: 'image/svg+xml' }));
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function iconDescriptions(icons) {
  return icons.map(([key, width, height, a, b, c, d, x, y, ...extra]) => {
    const matrix = [a, b, c, d, x, y];
    if (!/^docking-image:\d+$/.test(key) || !Number.isFinite(width) || !Number.isFinite(height) ||
        width <= 0 || height <= 0 || matrix.some(v => !Number.isFinite(v)) || extra.length) {
      throw new Error('Invalid Docking icon operation');
    }
    return {key, width, height, matrix: matrix.map(value => Number(value.toPrecision(6)))};
  });
}

export function loadIconOps(svg, icons, assets, decoded) {
  return loadSpriteShelf(svg, iconDescriptions(icons), assets, decoded);
}

export function assembleIconSvg(svg, icons) {
  const identifiers = new Map();
  const definitions = [];
  const uses = iconDescriptions(icons).map(({key, width, height, matrix}) => {
    if (!identifiers.has(key)) {
      const id = `docking-op-${definitions.length}`;
      identifiers.set(key, id);
      definitions.push(`<image id="${id}" width="${width}" height="${height}" href="${key}"/>`);
    }
    return `<use href="#${identifiers.get(key)}" transform="matrix(${matrix.join(' ')})"/>`;
  });
  return svg.replace('</svg>', `<defs>${definitions.join('')}</defs>${uses.join('')}</svg>`);
}

async function loadSpriteShelf(background, references, assets, decoded) {
  const load = references.map(async ({key, matrix, width, height}) => {
    if (!decoded.has(key)) {
      if (!assets.has(key)) throw new Error(`Missing shelf image ${key}`);
      const image = new Image();
      image.src = `data:image/png;base64,${assets.get(key)}`;
      decoded.set(key, image.decode().then(() => image));
      if (decoded.size > 256) decoded.delete(decoded.keys().next().value);
    }
    return {key, image: await decoded.get(key), matrix, width, height};
  });
  const [image, sprites] = await Promise.all([decodeShelfSvg(background), Promise.all(load)]);
  return { image, sprites };
}

function ratio(frame, now) {
  return frame.from ? Math.min(1, (now - frame.started + 12) / frame.duration) : 1;
}

function at(frame, i, progress) {
  const {matrix} = frame.sprites[i];
  if (progress >= 1) return matrix;
  return matrix.map((target, j) => frame.from[i][j] + progress * (target - frame.from[i][j]));
}

export function iconDisplacement(from, {matrix, width, height}) {
  const [a, b, c, d, x, y] = matrix.map((value, i) => value - from[i]);
  return Math.max(Math.hypot(x, y), Math.hypot(x + a * width, y + b * width),
    Math.hypot(x + c * height, y + d * height),
    Math.hypot(x + a * width + c * height, y + b * width + d * height));
}

export function nativeIconMatrix(pose, i, {width, height}) {
  const offset = 6 + i * 3;
  const x = pose[offset], y = pose[offset + 1], size = pose[offset + 2];
  return [size / width, 0, 0, size / height, x, y];
}

export function beginSpriteMotion(frame, previous, now, adaptive = false) {
  if (!frame.sprites || frame.sprites.length !== previous?.sprites?.length || frame.height !== previous.height) return;
  const progress = ratio(previous, now);
  const from = frame.sprites.map((_, i) => at(previous, i, progress));
  if (from.some((matrix, i) => Math.hypot(matrix[4] - frame.sprites[i].matrix[4], matrix[5] - frame.sprites[i].matrix[5]) > 40)) return;
  if (from.every((matrix, i) => matrix.every((value, j) => value === frame.sprites[i].matrix[j]))) return;
  let duration = 64;
  if (adaptive) {
    const distance = Math.max(...from.map((matrix, i) => iconDisplacement(matrix, frame.sprites[i])));
    if (distance < 1) return;
    duration = Math.min(108, Math.max(36, 24 + 7 * distance));
  }
  frame.from = from;
  frame.started = now;
  frame.duration = duration;
}

export function drawShelfSprites(context, frame, top, now, nativePose, replay) {
  const progress = ratio(frame, now);
  let poses, catchingUp = false;
  if (replay) {
    poses = frame.sprites.map((sprite, i) => nativePose ? nativeIconMatrix(nativePose, i, sprite) : at(frame, i, progress));
    const previous = replay.poses;
    const target = nativePose ? poses : null;
    if ((nativePose || replay.catchingUp) && previous?.length === poses.length) {
      const distance = Math.max(...frame.sprites.map(({width, height}, i) =>
        iconDisplacement(previous[i], {width, height, matrix: poses[i]})));
      let step = 3;
      if (replay.adapt && target && replay.target?.length === target.length) {
        const motion = Math.max(...frame.sprites.map(({width, height}, i) =>
          iconDisplacement(replay.target[i], {width, height, matrix: target[i]})));
        step = Math.max(3, Math.min(5, motion + 1));
        if (motion < 0.01) {
          // Ease into a stationary pose and finish the last pixel exactly.
          step = Math.min(3.5, Math.max(1, distance * 0.65));
        }
      }
      if (distance > step) {
        const fraction = step / distance;
        poses = poses.map((pose, i) => pose.map((value, j) => previous[i][j] + fraction * (value - previous[i][j])));
        catchingUp = true;
      }
    }
    replay.poses = poses;
    replay.target = target;
    replay.catchingUp = Boolean(nativePose) || catchingUp;
  }
  for (let i = 0; i < frame.sprites.length; i++) {
    const {image, width, height} = frame.sprites[i];
    const [a, b, c, d, x, y] = poses?.[i] ?? at(frame, i, progress);
    context.setTransform(a, b, c, d, x, y + top);
    context.drawImage(image, 0, 0, width, height);
  }
  context.resetTransform();
  return catchingUp || (!nativePose && progress < 1);
}
