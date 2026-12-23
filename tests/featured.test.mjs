import assert from 'node:assert/strict';
import test from 'node:test';
import { readMetrics } from '../scripts/metrics-file.mjs';
import { siteUrls } from '../scripts/sync-crux.mjs';
import { featured, spotlightId } from '../src/featured.ts';

test('homepage has three distinct groups and excludes stale or unsuccessful audits', () => {
  const metrics = readMetrics();
  const sites = Object.entries(siteUrls()).map(([id, site_url]) => ({
    id,
    data: { site_url },
  }));
  const groups = featured(sites, metrics.sites);
  assert.deepEqual(
    groups.map((group) => group.sites.length),
    [6, 6, 6],
  );
  const used = new Set([metrics.sites[spotlightId].origin]);
  for (const [i, group] of groups.entries()) {
    for (const site of group.sites) {
      const { origin, lighthouse, lighthouseError } = metrics.sites[site.id];
      const rank = metrics.sites[site.id].cruxRank;
      assert.ok(!used.has(origin), site.id);
      used.add(origin);
      assert.ok(!lighthouseError && lighthouse, site.id);
      assert.equal(lighthouse.url, site.data.site_url);
      if (i < 2) assert.ok(rank && rank <= (i === 0 ? 100_000 : 1_000_000), site.id);
      if (i === 2) {
        const { accessibility, performance, seo, bestPractices } = lighthouse;
        assert.ok(bestPractices >= 90, site.id);
        assert.ok(accessibility + performance + seo + bestPractices >= 390, site.id);
      }
      if (i > 0)
        assert.ok(
          Math.min(lighthouse.accessibility, lighthouse.performance, lighthouse.seo) >= 90,
          site.id,
        );
    }
  }
  assert.ok(
    featured(
      sites.map(({ id }) => ({
        id,
        data: { site_url: 'https://changed.example/' },
      })),
      metrics.sites,
    ).every((group) => !group.sites.length),
  );
});
