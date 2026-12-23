import type { Site } from './showcase';

export const spotlightId = 'nasa-jpl/nasa-jet-propulsion-laboratory';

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

// Recognisable names get first choice only while they remain in the top 100k.
const preferred = [
  'nhs-digital/the-nhs-website',
  'wgbh-educational-foundation/nova',
  'twilio-developer-education-team/twilio-documentation',
  'neon-jungle/university-tasmania',
  'ruv/ruv',
  'springload/kiwibank',
];

// Editorial preferences apply only to sites that still clear the score thresholds.
const favourites = [
  'unattributed/gov-ie',
  'siddharth-adelkar/peoples-archive-rural-india',
  'the-developer-society/beat-eating-disorders',
  'vohm/broadway-cinema-theatre',
  'torchbox/leasehold-advisory-service',
];
const standouts = [
  'wagtail/wagtail-cms',
  'instrument/index-ventures',
  'jason-martínez/salud-con-lupa',
  'canelo/canelo',
  'torchbox/torchbox',
];

export function featured(sites: Site[], scores: Record<string, Metrics>) {
  const candidates = sites.flatMap((site) => {
    const record = scores[site.id];
    const audit = record?.lighthouse;
    if (
      site.id === spotlightId ||
      !record?.origin ||
      record.lighthouseError ||
      !audit ||
      audit.url !== site.data.site_url
    )
      return [];
    const values = [audit.accessibility, audit.performance, audit.seo];
    return [
      {
        site,
        origin: record.origin,
        rank: record.cruxRank ?? Infinity,
        minimum: Math.min(...values),
        total: values.reduce((a, b) => a + b, 0),
        bestPractices: audit.bestPractices,
      },
    ];
  });

  const used = new Set([scores[spotlightId]?.origin]);
  function pick(ordered: typeof candidates) {
    const group: Site[] = [];
    for (const { origin, site } of ordered) {
      if (used.has(origin)) continue;
      group.push(site);
      used.add(origin);
      if (group.length === 6) break;
    }
    return group;
  }

  function prioritise(ids: string[]) {
    const order = new Map(ids.map((id, i) => [id, i]));
    return (a: (typeof candidates)[number], b: (typeof candidates)[number]) =>
      (order.get(a.site.id) ?? ids.length) - (order.get(b.site.id) ?? ids.length) ||
      a.rank - b.rank ||
      b.total + b.bestPractices - (a.total + a.bestPractices) ||
      a.site.id.localeCompare(b.site.id);
  }

  return [
    {
      title: 'Popular sites',
      sites: pick(candidates.filter((s) => s.rank <= 100_000).sort(prioritise(preferred))),
    },
    {
      title: 'High-scoring favourites',
      sites: pick(
        candidates
          .filter((s) => s.rank <= 1_000_000 && s.minimum >= 90)
          .sort(prioritise(favourites)),
      ),
    },
    {
      title: 'Lighthouse standouts',
      sites: pick(
        candidates
          .filter(
            (s) => s.minimum >= 90 && s.bestPractices >= 90 && s.total + s.bestPractices >= 390,
          )
          .sort(prioritise(standouts)),
      ),
    },
  ];
}
