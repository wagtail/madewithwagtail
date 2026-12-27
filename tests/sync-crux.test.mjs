import assert from 'node:assert/strict';
import test from 'node:test';
import { dashboardRanks, mergeMetrics, originFor, ranksFor } from '../scripts/sync-crux.mjs';

test('match exact origins including scheme and non-default ports', () => {
  const origin = originFor('https://WWW.example.org:443/a/b?demo=1');
  assert.equal(origin, 'https://www.example.org');
  assert.equal(originFor('https://example.org:8443/test/'), 'https://example.org:8443');
  assert.equal(originFor(null), null);
  assert.equal(originFor('not a URL'), null);
  const csv = [
    'origin,rank',
    'http://www.example.org,5000',
    'https://example.org,50000',
    'https://www.example.org,500000',
  ].join('\r\n');
  assert.deepEqual(ranksFor(csv, new Set([origin]), 3), new Map([[origin, 500000]]));
});

test('reject incomplete or malformed lists before writing', () => {
  const origins = new Set(['https://example.org']);
  assert.throws(() => ranksFor('origin,rank\nhttps://example.org,1000', origins), /Expected/);
  assert.throws(() => ranksFor('<html>', origins), /Expected/);
  assert.throws(() => ranksFor('origin,rank\nhttps://example.org,NaN', origins, 1), /Invalid/);
});

test('update all listings, clear stale ranks, preserve other metrics for unchanged origins', () => {
  const origin = 'https://example.org';
  const previous = {
    old: { origin, cruxRank: 5000, lighthouse: { performance: 99 }, reviews: 2 },
    moved: { origin, cruxRank: 5000, lighthouse: { performance: 90 } },
    deleted: { origin },
  };
  const sites = { old: origin, moved: 'https://new.org', second: origin, missing: null };
  const synced = mergeMetrics(sites, new Map([[origin, 50000]]), previous);
  assert.equal(synced.old.cruxRank, 50000);
  assert.equal(synced.second.cruxRank, 50000);
  assert.equal(synced.old.lighthouse.performance, 99);
  assert.equal(synced.old.reviews, 2);
  assert.equal(synced.moved.lighthouse, null);
  assert.equal(synced.missing.cruxRank, null);
  assert.ok(!('deleted' in synced));
  assert.deepEqual(mergeMetrics(sites, new Map([[origin, 50000]]), synced), synced);
  assert.equal(mergeMetrics(sites, new Map(), synced).old.cruxRank, null);
});

test('dashboard is a persistent fallback for exact origins, even after CrUX changes', () => {
  const csv = [
    ',origin,rank,total_kbytes',
    'Total,2,,"2,905"',
    'Median,,,"1,200"',
    'https://example.org/,example.org,500000,"1,234"',
    'http://example.org/,http://example.org,50000000,850',
  ].join('\r\n');
  const dashboard = dashboardRanks(csv);
  const sites = {
    main: 'https://example.org',
    http: 'http://example.org',
    other: 'https://www.example.org',
  };
  const current = new Map([[sites.main, 1000000]]);
  const synced = mergeMetrics(sites, current, {}, dashboard);
  assert.equal(synced.main.cruxRank, 1000000);
  assert.equal(synced.main.cruxRankSource, 'current');
  assert.equal(synced.http.cruxRank, 50000000);
  assert.equal(synced.http.cruxRankSource, 'fallback');
  assert.equal(synced.other.cruxRank, null);
  const next = mergeMetrics(sites, new Map(), synced);
  assert.equal(next.main.cruxRank, 500000);
  assert.equal(next.main.cruxRankSource, 'fallback');
  assert.deepEqual(mergeMetrics(sites, current, next), synced);
  assert.equal(mergeMetrics({ main: sites.other }, current, next).main.cruxRank, null);
  assert.throws(() => dashboardRanks(csv.replace('Total,2', 'Total,3')), /Incomplete/);
  assert.throws(() => dashboardRanks(csv.replace('500000,', 'invalid,')), /Invalid/);
});

test('GAAD exports use page and rank, ignoring summary rows and Lighthouse scores', () => {
  const csv = [
    'page,rank,accessibility_score,performance_score',
    'MEDIAN,,0.85,0.67',
    ',,,',
    'https://example.org/,5000000,1,0.75',
  ].join('\r\n');
  assert.deepEqual(dashboardRanks(csv), new Map([['https://example.org', 5000000]]));
  assert.throws(() => dashboardRanks(csv.replace('5000000', 'invalid')), /Invalid/);
});
