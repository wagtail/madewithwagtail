import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as hegel from '@hegeldev/hegel';
import * as g from '@hegeldev/hegel/generators';
import { FACETS, type FacetKey, facetValues } from '../src/facets.ts';
import { facetSlug } from '../src/helpers.ts';

test('technology labels preserve project spelling', () => {
  const sites = [{ data: { technologies: ['htmx', 'GraphQL', 'Nuxt'] } }];
  assert.deepEqual(facetValues('tech', sites), [
    { slug: 'graphql', display: 'GraphQL', count: 1 },
    { slug: 'htmx', display: 'htmx', count: 1 },
    { slug: 'nuxt', display: 'Nuxt', count: 1 },
  ]);
});

test('facet counts include each matching site once regardless of site order', () =>
  hegel.test((tc) => {
    const facet = tc.draw(g.sampledFrom(Object.keys(FACETS) as FacetKey[]));
    const label = g.sampledFrom(['Education', 'education', '3D', 'Public sector', 'public-sector']);
    const rows = tc.draw(g.arrays(g.arrays(label, { maxSize: 6 }), { maxSize: 12 }));
    const sites = rows.map((values) => ({ data: { [FACETS[facet]]: values } }));
    const slugs = rows.map((values) => values.map(facetSlug));
    const expected = new Map(
      [...new Set(slugs.flat())].map((slug) => [
        slug,
        slugs.filter((row) => row.includes(slug)).length,
      ]),
    );
    for (const order of [sites, sites.toReversed()]) {
      const results = facetValues(facet, order);
      assert.equal(results.length, expected.size);
      assert.deepEqual(new Map(results.map(({ slug, count }) => [slug, count])), expected);
    }
  }));

test('aliases count once per site and retain the first spelling', () => {
  const sites = [
    { data: { site_type: ['Public sector', 'public-sector', 'Blog'] } },
    { data: {} },
    { data: { site_type: ['PUBLIC SECTOR'] } },
  ];
  assert.deepEqual(facetValues('type', sites), [
    { slug: 'public-sector', display: 'Public sector', count: 2 },
    { slug: 'blog', display: 'Blog', count: 1 },
  ]);
});
