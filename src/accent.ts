import sharp from 'sharp';
import { lookupImagePath, screenshotPaths } from './images';

const cache = new Map<string, Promise<string>>();
const logoBackingChannel = 82;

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

export async function logoAppearance(id: string, displayLogo: boolean) {
  const path = lookupImagePath(id, '.max-120x120.webp');
  if (!path) return { color: null, backing: null };
  const pixels = await sharp(path)
    .resize(48, 48, { fit: 'inside', withoutEnlargement: true })
    .toColourspace('srgb')
    .ensureAlpha()
    .raw()
    .toBuffer();
  return {
    color: dominantColor(pixels, 4) ?? '#808080',
    backing:
      displayLogo && needsDarkBacking(pixels)
        ? `rgb(${logoBackingChannel} ${logoBackingChannel} ${logoBackingChannel})`
        : null,
  };
}

function linearChannel(channel: number) {
  const value = channel / 255;
  return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

function needsDarkBacking(pixels: Buffer) {
  // Target very low contrast against the pale card (approximately #eee).
  const lightLimit = (linearChannel(238) + 0.05) / 1.5 - 0.05;
  const darkLimit = (linearChannel(logoBackingChannel) + 0.05) * 3 - 0.05;
  let transparent = 0;
  let visible = 0;
  let benefitsFromBacking = 0;

  for (let i = 0; i < pixels.length; i += 4) {
    const alpha = pixels[i + 3];
    if (alpha < 128) transparent++;
    if (alpha < 230) continue;
    const luminance =
      0.2126 * linearChannel(pixels[i]) +
      0.7152 * linearChannel(pixels[i + 1]) +
      0.0722 * linearChannel(pixels[i + 2]);
    visible++;
    if (luminance > lightLimit && luminance >= darkLimit) benefitsFromBacking++;
  }

  // A dark backing must help at least three quarters of the visible mark.
  return (
    transparent >= (pixels.length / 4) * 0.1 && visible > 0 && benefitsFromBacking >= visible * 0.75
  );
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
