import {iconDisplacement, nativeIconMatrix} from './shelf-sprites.mjs';

const Svg = 'http://www.w3.org/2000/svg';
const matrix = values => `matrix(${values.join(',')})`;

function node(tag, attrs = {}) {
  const element = document.createElementNS(Svg, tag);
  for (const [name, value] of Object.entries(attrs)) element.setAttribute(name, value);
  return element;
}

export function createSvgIconLayer(parent, width, height) {
  const prefix = `docking-svg-${crypto.randomUUID()}`;
  const root = node('svg', {width, height, viewBox: `0 0 ${width} ${height}`, 'aria-hidden': 'true'});
  root.dataset.browserShelfIcons = '';
  root.style.cssText = 'position:absolute;z-index:2;pointer-events:none;display:none';
  const defs = node('defs');
  const mask = node('mask', {id: `${prefix}-mask`, maskUnits: 'userSpaceOnUse', x: 0, y: 0, width, height});
  const white = node('rect', {width, height, fill: 'white'});
  const clipped = node('g');
  const icons = node('g');
  defs.append(mask);
  clipped.append(icons);
  root.append(defs, clipped);
  parent.append(root);

  const assets = new Map();
  const layers = [];
  let frame = null, coverKey = '', nextAsset = 0;

  function setCover(rectangles) {
    const key = JSON.stringify(rectangles);
    if (key === coverKey) return;
    coverKey = key;
    if (!rectangles.length) {
      clipped.removeAttribute('mask');
      mask.replaceChildren();
      return;
    }
    mask.replaceChildren(white, ...rectangles.map(([x, y, width, height]) => node('rect', {x, y, width, height, fill: 'black'})));
    clipped.setAttribute('mask', `url(#${prefix}-mask)`);
  }

  function imageId(sprite) {
    const {key, image, width, height} = sprite;
    const cached = assets.get(key);
    if (cached) return cached.id;
    const entry = node('image', {id: `${prefix}-${nextAsset++}`, width, height, href: image.src});
    assets.set(key, entry);
    defs.append(entry);
    return entry.id;
  }

  function settle() {
    for (const layer of layers) {
      layer.animation?.cancel();
      layer.animation = null;
    }
  }

  function showContent(next, top, rectangles) {
    setCover(rectangles);
    if (frame === next) return false;
    frame = next;
    icons.setAttribute('transform', `translate(0 ${top})`);
    while (layers.length > frame.sprites.length) layers.pop().element.remove();
    const active = new Set();
    for (let i = 0; i < frame.sprites.length; i++) {
      if (!layers[i]) {
        const element = node('use');
        element.style.transformOrigin = '0 0';
        icons.append(element);
        layers[i] = {element};
      }
      const layer = layers[i];
      const sprite = frame.sprites[i];
      active.add(sprite.key);
      if (layer.key !== sprite.key) {
        layer.element.setAttribute('href', `#${imageId(sprite)}`);
        layer.key = sprite.key;
      }
    }
    if (assets.size > 192) {
      for (const [key, element] of assets) {
        if (active.has(key)) continue;
        element.remove();
        assets.delete(key);
        if (assets.size <= 192) break;
      }
    }
    root.style.display = '';
    return true;
  }

  function showPose(next, top, rectangles, nativePose) {
    const wasVisible = frame !== null;
    showContent(next, top, rectangles);
    for (let i = 0; i < layers.length; i++) {
      const layer = layers[i];
      const sprite = next.sprites[i];
      const to = nativePose ? nativeIconMatrix(nativePose, i, sprite) : sprite.matrix;
      if (wasVisible && layer.target?.every((value, j) => value === to[j])) continue;
      const progress = layer.animation?.effect.getComputedTiming().progress ?? 1;
      const from = wasVisible && layer.target
        ? (progress < 1 ? layer.target.map((v, j) => layer.from[j] + progress * (v - layer.from[j])) : layer.target) : to;
      layer.animation?.cancel();
      layer.animation = null;
      layer.target = to;
      layer.from = from;
      layer.element.setAttribute('transform', matrix(to));
      const distance = iconDisplacement(from, {matrix: to, width: sprite.width, height: sprite.height});
      if (distance > 0.01) {
        const duration = Math.min(106, Math.max(24, 16 + 4 * distance));
        layer.animation = layer.element.animate([{transform: matrix(from)}, {transform: matrix(to)}], {duration});
      }
    }
  }

  function hide() {
    if (!frame) return;
    settle();
    root.style.display = 'none';
    frame = null;
  }

  return {root, showPose, hide, close: () => { hide(); root.remove(); }};
}
