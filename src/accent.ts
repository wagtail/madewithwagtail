import sharp from 'sharp';
import { screenshotPaths } from './images';

const cache = new Map<string, Promise<string>>();

export function accent(id: string) {
  let color = cache.get(id);
  if (!color) {
    color = dominant(id);
    cache.set(id, color);
  }
  return color;
}

// Sample a small RGB thumbnail, ignoring white backgrounds and grey text.
async function dominant(id: string) {
  const path = screenshotPaths.get(id);
  if (!path) return '#678398';
  const pixels = await sharp(path).resize(48, 40).removeAlpha().raw().toBuffer();
  const bins = new Map<string, number>();
  for (let i = 0; i < pixels.length; i += 3) {
    const rgb = Array.from(pixels.subarray(i, i + 3));
    if (Math.max(...rgb) - Math.min(...rgb) < 30) continue;
    const color = rgb.map((c) => Math.floor(c / 32) * 32 + 16).join(' ');
    bins.set(color, (bins.get(color) ?? 0) + 1);
  }
  const winner = [...bins].sort((a, b) => b[1] - a[1])[0];
  return winner ? `rgb(${winner[0]})` : '#678398';
}
