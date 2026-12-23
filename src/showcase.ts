import type { CollectionEntry } from 'astro:content';
import { FACETS, type FacetKey } from './facets';
import { facetSlug } from './helpers';

export type Site = CollectionEntry<'sites'>;
export const PAGE_SIZE = 18;

export function latestFirst(a: Site, b: Site) {
  return (
    (Date.parse(b.data.first_published_at) || 0) - (Date.parse(a.data.first_published_at) || 0) ||
    a.id.localeCompare(b.id)
  );
}

export type Filters = Partial<Record<FacetKey, string>>;
export const keys = Object.keys(FACETS) as FacetKey[];
export function filterPath(filters: Filters) {
  return keys
    .filter((key) => filters[key])
    .map((key) => `${key}/${filters[key]}`)
    .join('/');
}

export function matching(sites: Site[], filters: Filters) {
  return sites.filter((site) =>
    keys.every(
      (key) => !filters[key] || site.data[FACETS[key]].some((v) => facetSlug(v) === filters[key]),
    ),
  );
}

// Only emit combinations present in the collection. Capability retains its standalone archive.
export function archives(sites: Site[]) {
  const paths = new Map<string, Filters>();
  for (const { data } of sites) {
    let combinations: Filters[] = [{}];
    for (const key of keys) {
      const bases = key === 'capability' ? [{}] : combinations;
      const additions = data[FACETS[key]].flatMap((v) =>
        bases.map((base) => ({ ...base, [key]: facetSlug(v) })),
      );
      for (const filters of additions) paths.set(filterPath(filters), filters);
      if (key !== 'capability') combinations = combinations.concat(additions);
    }
  }
  return paths;
}

// This directory has site entries but deliberately has no developer profile.
export function isUnattributed(site: Site) {
  return site.id.startsWith('unattributed/');
}

export function sitePath(site: Site) {
  return isUnattributed(site) ? `/sites/${site.id.split('/')[1]}/` : `/developers/${site.id}/`;
}
