import assert from 'node:assert/strict';
import test from 'node:test';
import { aggregate, summarize, updateSite } from '../scripts/lighthouse-scores.mjs';

const url = 'https://www.example.com/project/';
const origin = new URL(url).origin;
function report() {
  return {
    requestedUrl: url,
    finalDisplayedUrl: url,
    fetchTime: '2026-12-23T01:00:00Z',
    configSettings: { formFactor: 'mobile' },
    environment: { hostUserAgent: 'HeadlessChrome/159.0.0.0' },
    lighthouseVersion: '13.9.1',
    categories: {
      performance: { score: 0.97 },
      accessibility: { score: 1 },
      seo: { score: 0.91 },
      'best-practices': { score: 0.83 },
    },
    audits: {
      'network-requests': {
        details: {
          items: [
            {
              resourceType: 'Document',
              experimentalFromMainFrame: true,
              statusCode: 301,
            },
            {
              resourceType: 'Document',
              experimentalFromMainFrame: true,
              statusCode: 200,
            },
            {
              resourceType: 'Document',
              experimentalFromMainFrame: false,
              statusCode: 403,
            },
          ],
        },
      },
      'http-status-code': { score: 1 },
      'largest-contentful-paint': { numericValue: 1515.8 },
      'total-blocking-time': { numericValue: 0 },
      'cumulative-layout-shift': { numericValue: 0.052111 },
      'total-byte-weight': { numericValue: 350201 },
    },
  };
}

test('extract category scores and timing units from the main document', () => {
  const lhr = report();
  lhr.finalDisplayedUrl = 'https://example.com/project/en/';
  const data = summarize(url, lhr, 'Demo');
  assert.equal(data.performance, 97);
  assert.equal(data.accessibility, 100);
  assert.equal(data.bestPractices, 83);
  assert.equal(data.seo, 91);
  assert.equal(data.tbt, 0);
  assert.equal(data.lcp, 1516);
  assert.equal(data.cls, 0.052);
  assert.equal(data.transferSize, 350201);
  assert.equal(data.url, url);
  assert.ok(!('placeholder' in data));
});

test('reject interstitials, redirects to unrelated sites, failed and incomplete reports', () => {
  assert.throws(() => summarize(url, report(), 'Just a moment...'), /interstitial/);
  assert.throws(
    () =>
      summarize(url, {
        ...report(),
        finalDisplayedUrl: 'https://example.org/',
      }),
    /Redirect/,
  );
  assert.throws(() => summarize(url, { runtimeError: { code: 'NO_FCP' } }), /NO_FCP/);
  assert.throws(() => summarize(origin, report()), /changed/);
  const failed = report();
  failed.audits['network-requests'].details.items[1].statusCode = 403;
  assert.throws(() => summarize(url, failed), /403/);
  const parked = report();
  parked.audits['network-requests'].details.items.push({
    url: 'https://img1.wsimg.com/parking-lander/static/js/main.js',
  });
  assert.throws(() => summarize(url, parked), /Parked domain/);
  const incomplete = report();
  incomplete.categories.accessibility.score = null;
  assert.throws(() => summarize(url, incomplete), /accessibility/);
});

test('aggregate each metric independently without storing run counts', () => {
  const data = summarize(url, report());
  const scores = [
    data,
    { ...data, performance: 10, seo: 100 },
    { ...data, performance: 95, seo: 99 },
  ];
  const result = aggregate(scores);
  assert.equal(result.performance, 95);
  assert.equal(result.seo, 99);
  assert.ok(!('runs' in result));
  assert.equal(aggregate([data, scores[2]]).performance, 96);
  assert.equal(aggregate([]), null);
});

test('preserve real measurements after failure, clear outdated URLs', () => {
  const failure = { checkedAt: '2026-12-23T01:02:03Z', reason: 'NO_FCP' };
  const sample = { origin, cruxRank: 5000, lighthouse: null };
  assert.equal(updateSite(sample, url, origin, [], failure).lighthouse, null);
  const measured = updateSite(sample, url, origin, [summarize(url, report())]);
  assert.equal(
    updateSite(measured, url, origin, [], {
      checkedAt: report().fetchTime,
      reason: 'Parked domain',
    }).lighthouse,
    null,
  );
  const failed = updateSite(measured, url, origin, [], failure);
  assert.equal(failed.cruxRank, 5000);
  assert.equal(failed.lighthouse.performance, 97);
  assert.deepEqual(failed.lighthouseError, failure);
  assert.equal(
    updateSite(failed, url, origin, [
      summarize(url, { ...report(), fetchTime: '2026-12-23T01:05:00Z' }),
    ]).lighthouseError,
    undefined,
  );
  assert.equal(updateSite(measured, origin, origin, [], failure).lighthouse, null);
});

test('replaying old reports cannot roll back a median or erase a newer failure', () => {
  const score = summarize(url, report());
  const newer = { ...score, checkedAt: '2026-12-23T01:01:00Z' };
  const current = updateSite(null, url, origin, [score, newer, newer]);
  const failure = { checkedAt: score.checkedAt, reason: 'timeout' };
  assert.equal(updateSite(current, url, origin, [score]), current);
  assert.equal(updateSite(current, url, origin, [newer]), current);
  const rejected = updateSite(null, url, origin, [], failure);
  assert.equal(updateSite(rejected, url, origin, [score]), rejected);
  assert.equal(updateSite(current, url, origin, [], failure), current);
  const failed = updateSite(current, url, origin, [], {
    ...failure,
    checkedAt: '2026-12-23T02:00:00Z',
  });
  assert.equal(updateSite(failed, url, origin, [newer]), failed);
});

test('reject non-mobile or undated reports', () => {
  assert.throws(
    () =>
      summarize(url, {
        ...report(),
        configSettings: { formFactor: 'desktop' },
      }),
    /mobile/,
  );
  assert.throws(() => summarize(url, { ...report(), fetchTime: 'bad' }), /date/);
});
