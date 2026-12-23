import { readFileSync, renameSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { parse, stringify } from 'yaml';

export const metricsFile = fileURLToPath(new URL('../src/data/site-metrics.yaml', import.meta.url));

export function readMetrics() {
  return parse(readFileSync(metricsFile, 'utf8'));
}

export function writeMetrics(snapshot) {
  const tmp = `${metricsFile}.tmp`;
  writeFileSync(tmp, stringify(snapshot, { lineWidth: 0 }));
  renameSync(tmp, metricsFile);
}
