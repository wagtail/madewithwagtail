import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { gunzipSync } from 'node:zlib';
import { parse } from 'yaml';
import { metricsFile, readMetrics, writeMetrics } from './metrics-file.mjs';

const source =
  'https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/current.csv.gz';
const content = fileURLToPath(new URL('../src/content/developers/', import.meta.url));

export function originFor(url) {
  if (!url || !URL.canParse(url)) return null;
  const parsed = new URL(url);
  return ['http:', 'https:'].includes(parsed.protocol) ? parsed.origin : null;
}

export function siteUrls() {
  const sites = {};
  for (const company of readdirSync(content).sort()) {
    const directory = join(content, company);
    if (company !== 'unattributed' && !existsSync(join(directory, 'index.md'))) continue;
    for (const name of readdirSync(directory).sort()) {
      const file = join(directory, name, 'index.md');
      if (!existsSync(file)) continue;
      const frontmatter = readFileSync(file, 'utf8').split(/^---\s*$/m)[1];
      const id = `${company}/${name}`.normalize('NFC');
      sites[id] = parse(frontmatter).site_url ?? null;
    }
  }
  return sites;
}

// The upstream list uses two unquoted fields and one row per origin.
// Keep only matching origins in memory. Never approximate a www or scheme match.
export function ranksFor(csv, origins, expectedRows = 1_000_000) {
  const ranks = new Map();
  let rows = 0;
  const lines = csv.matchAll(/[^\r\n]+/g);
  if (lines.next().value?.[0] !== 'origin,rank') throw new Error('Expected origin,rank CSV');
  for (const [line] of lines) {
    const comma = line.lastIndexOf(',');
    const origin = line.slice(0, comma);
    const rank = Number(line.slice(comma + 1));
    if (
      !/^https?:\/\/[^,\s]+$/.test(origin) ||
      !Number.isInteger(rank) ||
      rank < 1 ||
      rank > 1_000_000
    ) {
      throw new Error(`Invalid CrUX row ${rows + 2}`);
    }
    if (origins.has(origin)) ranks.set(origin, rank);
    rows++;
  }
  if (rows !== expectedRows) throw new Error(`Expected ${expectedRows} CrUX origins, got ${rows}`);
  return ranks;
}

// The dashboard's first three columns are unquoted. Ignore the remaining
// columns, which include quoted numbers with thousands separators.
export function dashboardRanks(csv) {
  const [header, ...rows] = csv.replace(/^\uFEFF/, '').split(/\r?\n/);
  const gaad = header.startsWith('page,rank,');
  if (!gaad && !header.startsWith(',origin,rank,')) throw new Error('Unexpected dashboard columns');
  const ranks = new Map();
  let expected;
  for (const row of rows) {
    const [url, second, third] = row.split(',', 3);
    if (!gaad && url === 'Total') expected = Number(second);
    const value = gaad ? second : third;
    if (!value) continue;
    const origin = originFor(url);
    const rank = Number(value);
    if (!origin || !Number.isSafeInteger(rank) || rank < 1 || ranks.has(origin))
      throw new Error(`Invalid dashboard row for ${url}`);
    ranks.set(origin, rank);
  }
  if (!ranks.size || (expected !== undefined && ranks.size !== expected))
    throw new Error('Incomplete dashboard CSV');
  return ranks;
}

export function mergeMetrics(sites, ranks, previous, dashboard) {
  // Keep the older bucket for overlapping origins so it remains available
  // if a future top-million list drops that origin.
  const fallback = dashboard ?? new Map();
  if (!dashboard) {
    for (const site of Object.values(previous)) {
      const rank = site.cruxRankSource === 'fallback' ? site.cruxRank : site.olderCruxRank;
      if (rank) fallback.set(site.origin, rank);
    }
  }
  return Object.fromEntries(
    Object.entries(sites).map(([id, origin]) => {
      const old = previous[id];
      const site = old?.origin === origin ? { ...old } : { origin };
      const current = ranks.get(origin);
      const older = fallback.get(origin);
      site.cruxRank = current ?? older ?? null;
      if (site.cruxRank) site.cruxRankSource = current ? 'current' : 'fallback';
      else delete site.cruxRankSource;
      if (current && older) site.olderCruxRank = older;
      else delete site.olderCruxRank;
      site.lighthouse ??= null;
      return [id, site];
    }),
  );
}

async function download() {
  const response = await fetch(source, { signal: AbortSignal.timeout(120000) });
  if (!response.ok) throw new Error(`CrUX download failed (HTTP ${response.status})`);
  return Buffer.from(await response.arrayBuffer());
}

async function sync(file, dashboardFile) {
  const data = file ? readFileSync(file) : await download();
  const csv = data[0] === 0x1f && data[1] === 0x8b ? gunzipSync(data) : data;
  const sites = Object.fromEntries(
    Object.entries(siteUrls()).map(([id, url]) => [id, originFor(url)]),
  );
  const ranks = ranksFor(csv.toString('utf8'), new Set(Object.values(sites)));
  if (!ranks.size) throw new Error('No matching origins. Keeping the existing metrics.');
  const previous = existsSync(metricsFile) ? readMetrics() : { sites: {} };
  const dashboard = dashboardFile ? dashboardRanks(readFileSync(dashboardFile, 'utf8')) : undefined;
  if (dashboard && !Object.values(sites).some((origin) => dashboard.has(origin)))
    throw new Error('No matching dashboard origins. Keeping the existing metrics.');
  const snapshot = {
    source,
    csvSha256: createHash('sha256').update(csv).digest('hex'),
    fallbackSource: dashboardFile ? basename(dashboardFile) : previous.fallbackSource,
    sites: mergeMetrics(sites, ranks, previous.sites, dashboard),
  };
  writeMetrics(snapshot);
  const all = Object.values(snapshot.sites);
  const primary = all.filter((site) => site.cruxRankSource === 'current').length;
  const extra = all.filter((site) => site.cruxRankSource === 'fallback').length;
  console.log(
    `Matched ${primary} sites via current CrUX and ${extra} via older CrUX out of ${all.length}.`,
  );
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { values, positionals } = parseArgs({
    options: { dashboard: { type: 'string' } },
    allowPositionals: true,
  });
  if (positionals.length > 1) throw new Error('Expected one CrUX CSV and optional --dashboard CSV');
  await sync(positionals[0], values.dashboard);
}
