import { execFile } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { gunzipSync } from 'node:zlib';
import { summarize, updateSite } from './lighthouse-scores.mjs';
import { readMetrics, writeMetrics } from './metrics-file.mjs';
import { originFor, siteUrls } from './sync-crux.mjs';

const { values: args } = parseArgs({
  options: {
    all: { type: 'boolean' },
    site: { type: 'string', multiple: true },
    'max-age-days': { type: 'string', default: '90' },
    'crux-top': { type: 'string' },
    limit: { type: 'string' },
    jobs: { type: 'string', default: '1' },
    runs: { type: 'string', default: '1' },
    resume: { type: 'string' },
    'reports-only': { type: 'boolean' },
  },
});
for (const key of ['limit', 'max-age-days', 'crux-top', 'jobs', 'runs']) {
  if (args[key] !== undefined && (!Number.isSafeInteger(+args[key]) || +args[key] < 1))
    throw new Error(`Invalid --${key}`);
}
if (args['reports-only'] && !args.resume) throw new Error('--reports-only requires --resume');
const batch = args.resume ?? new Date().toISOString().replaceAll(':', '-');
if (!/^[a-zA-Z0-9][\w.-]*$/.test(batch)) throw new Error('Invalid batch name');
const dir = join('local', 'lighthouse', batch);
if (args.resume && !existsSync(dir)) throw new Error('Unknown batch');
mkdirSync(dir, { recursive: true });
const metrics = readMetrics();
const urls = siteUrls();
const ids = Object.keys(urls);
const selected = args.site?.map((name) => {
  const matches = ids.filter((id) => id === name || id.endsWith(`/${name}`));
  if (matches.length !== 1) throw new Error(`Unknown or ambiguous site: ${name}`);
  return matches[0];
});
const cutoff = Date.now() - Number(args['max-age-days']) * 86400000;
const pending = [...new Set(selected ?? ids)].filter((id) => {
  const site = metrics.sites[id];
  const rank = site?.cruxRank;
  if (args['crux-top'] && (!rank || rank > Number(args['crux-top']))) return false;
  const score = site?.lighthouse;
  return (
    selected ||
    args.all ||
    site?.lighthouseError ||
    score?.url !== urls[id] ||
    !(Date.parse(score?.checkedAt) >= cutoff)
  );
});
if (args.limit) pending.splice(Number(args.limit));
const worker = fileURLToPath(new URL('./lighthouse-audit.mjs', import.meta.url));
const run = promisify(execFile);
let done = 0,
  success = 0,
  skipped = 0;
const total = pending.length;
const summaryFile = join(dir, 'summary.json');
const log = existsSync(summaryFile) ? JSON.parse(readFileSync(summaryFile, 'utf8')) : {};
let stopping = false;
process.on('SIGINT', () => {
  stopping = true;
});
process.on('SIGTERM', () => {
  stopping = true;
});
function save(path, value) {
  writeFileSync(`${path}.tmp`, `${JSON.stringify(value, null, 2)}\n`);
  renameSync(`${path}.tmp`, path);
}
async function processSite(id) {
  const url = urls[id];
  let checkedAt = new Date().toISOString();
  const scores = [];
  const issues = [];
  for (let i = 1; i <= Number(args.runs); i++) {
    if (stopping) return;
    const path = join(dir, `${id.replace('/', '__')}.${i}.json.gz`);
    if (!existsSync(path)) {
      if (args['reports-only']) continue;
      try {
        await run(process.execPath, [worker, url, path], { timeout: 100000 });
      } catch (error) {
        issues.push(
          error.killed
            ? 'timeout'
            : (error.stderr?.match(/^(?:\w*Error|LHError): .+/m)?.[0]?.slice(0, 180) ??
                'audit failed'),
        );
        continue;
      }
    }
    let report;
    try {
      report = JSON.parse(gunzipSync(readFileSync(path)));
    } catch {
      console.warn(`Cannot read ${path}. Skipping this report.`);
      continue;
    }
    const { lhr, title } = report ?? {};
    if (
      !lhr ||
      !URL.canParse(url) ||
      !Number.isFinite(Date.parse(lhr.fetchTime)) ||
      lhr.requestedUrl !== new URL(url).href
    ) {
      console.warn(`Ignoring invalid or outdated report: ${path}`);
      continue;
    }
    try {
      checkedAt = lhr.fetchTime;
      scores.push(summarize(url, lhr, title));
    } catch (error) {
      issues.push(error.message);
    }
  }
  if (stopping) return;
  if (!scores.length && !issues.length) {
    skipped++;
    return;
  }
  const origin = originFor(url);
  const latest = readMetrics();
  const record = updateSite(latest.sites[id], url, origin, scores, {
    checkedAt,
    reason: issues[0],
  });
  if (record === latest.sites[id]) {
    skipped++;
    console.log(`Keeping existing assessment for ${id}`);
    return;
  }
  const score = scores.length ? record.lighthouse : null;
  if (score) success++;
  latest.sites[id] = record;
  log[id] = { url, successfulRuns: scores.length, issues };
  save(summaryFile, log);
  writeMetrics(latest);
  console.log(
    new Date().toISOString(),
    ++done,
    '/',
    total,
    id,
    score ? [score.accessibility, score.performance, score.seo].join('/') : '-',
    issues.join(', '),
  );
}
console.log(`Batch ${batch}: ${total} sites, ${args.jobs} workers, ${args.runs} run(s) per site`);
async function drain() {
  while (!stopping && pending.length) await processSite(pending.shift());
}
await Promise.all(Array.from({ length: Math.min(total, Number(args.jobs)) }, drain));
console.log(
  `${success} measured, ${done - success} unsuccessful, ${skipped} skipped. See ${dir}/summary.json`,
);

if (stopping) process.exitCode = 130;
