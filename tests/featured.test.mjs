import assert from 'node:assert/strict';
import test from 'node:test';
import { readMetrics } from '../scripts/metrics-file.mjs';
import { siteUrls } from '../scripts/sync-crux.mjs';
import { featured } from '../src/featured.ts';

function select(entries) {
  const scores = {};
  const sites = entries.map((entry) => {
    const { id, rank, origin = `https://${id}.example`, ...audit } = entry;
    const url = `${origin}/${id}`;
    scores[id] = {
      origin,
      cruxRank: rank,
      lighthouse: {
        url,
        accessibility: 100,
        performance: 100,
        seo: 100,
        bestPractices: 100,
        ...audit,
      },
    };
    return { id, data: { site_url: url } };
  });
  const { cards, spotlight } = featured(sites, scores);
  return {
    cards: cards.map((site) => site.id),
    spotlight: spotlight?.id,
  };
}

test('strict CrUX and accessibility cutoffs leave groups short when necessary', () => {
  const result = select([
    { id: 'first', rank: 50_000, accessibility: 99, performance: 60 },
    { id: 'second', rank: 500_000 },
    { id: 'third', rank: 1_000_000 },
    { id: 'below', rank: 5_000, accessibility: 98 },
    { id: 'outside', rank: 5_000_000 },
    { id: 'unranked', rank: null },
  ]);
  assert.deepEqual(result, { cards: ['first', 'second', 'third'], spotlight: undefined });
});

test('the NASA JPL spotlight is independent of scores and reserves its origin', () => {
  const id = 'nasa-jpl/nasa-jet-propulsion-laboratory';
  const origin = 'https://www.jpl.nasa.gov';
  const result = select([
    { id, origin, rank: 500_000, accessibility: 93 },
    { id: 'another-page', origin, rank: 500_000 },
    { id: 'other-site', rank: 500_000 },
  ]);
  assert.deepEqual(result, { cards: ['other-site'], spotlight: id });
});

test('incomplete or invalid metrics cannot qualify for a card', () => {
  const result = select([
    { id: 'missing-accessibility', rank: 5_000, accessibility: undefined },
    { id: 'missing-performance', rank: 5_000, performance: null },
    { id: 'invalid-score', rank: 5_000, seo: 101 },
    { id: 'invalid-rank', rank: -1 },
  ]);
  assert.deepEqual(result, { cards: [], spotlight: undefined });
});

test('order the first nine by CrUX rank, then Lighthouse total and site ID', () => {
  const entries = [
    { id: 'a', rank: 5_000, bestPractices: 90 },
    { id: 'b', rank: 50_000, performance: 99 },
    { id: 'c', rank: 10_000, seo: 99 },
    { id: 'd', rank: 10_000, accessibility: 99 },
    { id: 'e', rank: 50_000, origin: 'https://shared.example' },
    { id: 'duplicate', rank: 50_000, origin: 'https://shared.example', performance: 90 },
  ];
  const expected = ['a', 'c', 'd', 'e', 'b'];
  assert.deepEqual(select(entries).cards, expected);
  assert.deepEqual(select(entries.reverse()).cards, expected);
});

test('switch to Lighthouse totals after nine cards', () => {
  const entries = [
    { id: 'popular', rank: 50_000, performance: 50 },
    { id: 'next', rank: 50_000, performance: 40 },
    { id: 'third', rank: 50_000, performance: 30 },
    { id: 'fourth', rank: 50_000, performance: 20 },
    ...Array.from({ length: 7 }, (_, i) => ({
      id: `medium-${i}`,
      rank: 500_000,
      performance: 60 + i,
    })),
    ...Array.from({ length: 7 }, (_, i) => ({
      id: `large-${i}`,
      rank: 1_000_000,
      performance: 70 + i,
    })),
  ];
  assert.deepEqual(select(entries), {
    cards: [
      'popular',
      'next',
      'third',
      'fourth',
      'medium-6',
      'medium-5',
      'medium-4',
      'medium-3',
      'medium-2',
      'large-6',
      'large-5',
      'large-4',
      'large-3',
      'large-2',
      'large-1',
    ],
    spotlight: undefined,
  });
});

test('homepage cards use distinct origins with successful audits of the listed URLs', () => {
  const scores = readMetrics().sites;
  const sites = Object.entries(siteUrls()).map(([id, site_url]) => ({ id, data: { site_url } }));
  const { cards, spotlight } = featured(sites, scores);
  assert.equal(spotlight.id, 'nasa-jpl/nasa-jet-propulsion-laboratory');
  const used = new Set([scores[spotlight.id].origin]);
  assert.ok(cards.length > 0);
  for (const site of cards) {
    const { origin, lighthouse, lighthouseError } = scores[site.id];
    assert.ok(origin && !used.has(origin), site.id);
    used.add(origin);
    assert.ok(!lighthouseError && lighthouse, site.id);
    assert.equal(lighthouse.url, site.data.site_url);
    assert.ok(lighthouse.accessibility >= 99, site.id);
  }

  const changed = cards.map(({ id }) => ({
    id,
    data: { site_url: 'https://changed.example/' },
  }));
  const stale = featured(changed, scores);
  assert.deepEqual(stale.cards, []);
  assert.equal(stale.spotlight, undefined);

  for (const { id } of cards) scores[id].lighthouseError = { reason: 'Timeout' };
  const failed = featured(cards, scores);
  assert.deepEqual(failed.cards, []);
  assert.equal(failed.spotlight, undefined);
});
