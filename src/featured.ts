import type { Site } from './showcase';

interface Metrics {
  origin: string | null;
  cruxRank: number | null;
  lighthouseError?: { reason: string };
  lighthouse: {
    accessibility: number;
    performance: number;
    seo: number;
    bestPractices: number;
    url: string;
  } | null;
}

export function featured(sites: Site[], scores: Record<string, Metrics>) {
  const candidates = sites.flatMap((site) => {
    const record = scores[site.id];
    const audit = record?.lighthouse;
    const rank = record?.cruxRank;
    if (
      !record?.origin ||
      rank === null ||
      !Number.isInteger(rank) ||
      rank < 1 ||
      rank > 1_000_000 ||
      record.lighthouseError ||
      !audit ||
      audit.accessibility < 99 ||
      audit.url !== site.data.site_url
    )
      return [];
    const values = [audit.accessibility, audit.performance, audit.seo, audit.bestPractices];
    if (!values.every((score) => Number.isFinite(score) && score >= 0 && score <= 100)) return [];
    return [
      {
        site,
        origin: record.origin,
        rank,
        total: values.reduce((sum, score) => sum + score, 0),
      },
    ];
  });

  const byPopularity = candidates.toSorted(
    (a, b) => a.rank - b.rank || b.total - a.total || a.site.id.localeCompare(b.site.id),
  );
  const byScore = candidates.toSorted(
    (a, b) => b.total - a.total || a.rank - b.rank || a.site.id.localeCompare(b.site.id),
  );

  const spotlight = sites.find((site) => site.id === 'nasa-jpl/nasa-jet-propulsion-laboratory');
  const used = new Set([spotlight && scores[spotlight.id]?.origin]);
  function pick(ordered: typeof candidates, maxRank: number, limit: number) {
    const group: Site[] = [];
    for (const { origin, rank, site } of ordered) {
      if (rank > maxRank || used.has(origin)) continue;
      group.push(site);
      used.add(origin);
      if (group.length === limit) break;
    }
    return group;
  }

  const cards = [
    ...pick(byPopularity, 50_000, 3),
    ...pick(byPopularity, 500_000, 6),
    ...pick(byScore, 1_000_000, 6),
  ];
  return { cards, spotlight };
}
