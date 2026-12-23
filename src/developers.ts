import { getCollection } from 'astro:content';

export const DEVELOPERS_PER_PAGE = 12;

export async function developersBySiteCount() {
  const allDevelopers = await getCollection('developers');
  const allSites = await getCollection('sites');

  // Count owned sites plus collaborations (in_cooperation_with_slug).
  const siteCounts = new Map<string, number>();
  const bump = (slug: string) => siteCounts.set(slug, (siteCounts.get(slug) ?? 0) + 1);
  for (const site of allSites) {
    const owner = site.id.split('/')[0];
    const collaborator = site.data.in_cooperation_with_slug;
    bump(owner);
    if (collaborator && collaborator !== owner) bump(collaborator);
  }

  const developersWithCounts = allDevelopers.map((dev) => ({
    ...dev,
    sitesCount: siteCounts.get(dev.id) ?? 0,
  }));

  const sortedDevelopers = developersWithCounts.sort((a, b) => {
    const countDiff = b.sitesCount - a.sitesCount;
    if (countDiff !== 0) return countDiff;
    return (
      new Date(b.data.latest_revision_created_at).getTime() -
      new Date(a.data.latest_revision_created_at).getTime()
    );
  });

  return sortedDevelopers;
}
