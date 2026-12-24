import sharp from 'sharp';
import { lookupImagePath, screenshotPaths } from './images';

const cache = new Map<string, Promise<string>>();

export function accent(id: string) {
  let color = cache.get(id);
  if (!color) {
    color = screenshotAccent(id);
    cache.set(id, color);
  }
  return color;
}

async function screenshotAccent(id: string) {
  const path = screenshotPaths.get(id);
  if (!path) return '#678398';
  const pixels = await sharp(path).resize(48, 40).removeAlpha().raw().toBuffer();
  return dominantColor(pixels, 3) ?? '#678398';
}

export async function logoAccent(id: string) {
  const path = lookupImagePath(id, '.max-120x120.webp');
  if (!path) return null;
  const pixels = await sharp(path)
    .resize(48, 48, { fit: 'inside', withoutEnlargement: true })
    .toColourspace('srgb')
    .ensureAlpha()
    .raw()
    .toBuffer();
  return dominantColor(pixels, 4) ?? '#808080';
}

// Ignore low-chroma pixels so white margins and grey text don't drive the color.
function dominantColor(pixels: Buffer, channels: 3 | 4) {
  const bins = new Map<string, number>();
  for (let i = 0; i < pixels.length; i += channels) {
    if (channels === 4 && pixels[i + 3] < 128) continue;
    const rgb = Array.from(pixels.subarray(i, i + 3));
    if (Math.max(...rgb) - Math.min(...rgb) < 30) continue;
    const color = rgb.map((c) => Math.floor(c / 32) * 32 + 16).join(' ');
    bins.set(color, (bins.get(color) ?? 0) + 1);
  }
  const winner = [...bins].sort((a, b) => b[1] - a[1])[0];
  return winner ? `rgb(${winner[0]})` : null;
}
