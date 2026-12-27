# [Made with Wagtail](https://madewithwagtail.org)

> A showcase of sites and apps made with [Wagtail](https://wagtail.org/): an easy to use, open source content management system.

_Check out [Awesome Wagtail](https://github.com/wagtail/awesome-wagtail) for more awesome packages and resources from the Wagtail community._

## About this project

This repository powers [madewithwagtail.org](https://madewithwagtail.org). It uses [Astro](https://astro.build) to generate the whole site at build time from Markdown content collections.

## Site submissions

See our guidance on [sites management](./docs/sites-management.md) for details about how to submit new sites.

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for installation instructions, how the site works, coding standards, and code review guidelines.

## Credits

Thank you to the [contributors](https://github.com/wagtail/madewithwagtail/graphs/contributors) who started the site at a [Springload](https://springload.co.nz) hackathon in [Wellington, New Zealand](https://en.wikipedia.org/wiki/Wellington) back in 2015. And to all other contributors who have helped maintain and improve the site over the years. Thank you to the hundreds of site submitters who have shared their Wagtail projects with the community.

## Refreshing site metrics

Run `just sync-crux` (or `pnpm run sync:crux`) to download the latest
[global CrUX top million](https://github.com/zakird/crux-top-lists) and refresh
[src/data/site-metrics.yaml](src/data/site-metrics.yaml). For a saved snapshot, use
`just sync-crux local/current.csv.gz` or pass an uncompressed CSV. Review and commit
the YAML diff. Regular builds use the checked-in snapshot offline.

The file is keyed by the Astro site ID (`developer/site`). The SHA-256 identifies
the uncompressed source CSV. Each entry records the exact URL origin and its
CrUX rank bucket in `cruxRank`. For example, `100000` means top 100,000. A null rank means no
match. Different schemes, subdomains and non-default ports count separately.

Both snapshots contain CrUX ranks. The newer top-million list takes precedence.
When it has no match, `cruxRank` falls back to the older, broader CrUX snapshot
in the April 2026 Wagtail GAAD Lighthouse export. `cruxRankSource` identifies
the snapshot used. For overlapping origins, `olderCruxRank` keeps the fallback
available if a site drops out of the top million on a later sync.
To refresh them or match newly added sites, supply the GAAD CSV
alongside the usual CrUX sync, for example:

```sh
pnpm run sync:crux local/current.csv.gz --dashboard "/path/to/gaad.csv"
```

Omit the CrUX filename to download the latest list. Only the URL and rank
columns are imported. The older carbon footprint dashboard format also works.
Sync removes deleted listings and clears stale CrUX buckets while preserving
other metrics for unchanged origins.

## Refreshing Lighthouse scores

Use the Node version in `.node-version` (Lighthouse requires Node 22.19 or later)
and an installed copy of Chrome. Set `CHROME_PATH` to choose a particular
executable. Use a disposable environment without credentials or access to
internal services when running audits on third-party pages.

```sh
just refresh-lighthouse                          # new, failed or 90+ days old
just refresh-lighthouse --all                    # every listing
just refresh-lighthouse --max-age-days 30 --limit 20
just refresh-lighthouse --crux-top 1000000 --all
just refresh-lighthouse --site gov-ie --runs 3
```

The equivalent pnpm command is `pnpm run refresh:lighthouse`. Repeat `--site`
to select several entries by slug or `developer/site` ID, regardless of age.
Audits run one at a time by default. Use `--jobs 2` for a bulk pass. To compare
finalists, rerun on the same machine with one worker and three or five runs.
Competing workloads and network conditions can affect performance scores.

Each audit opens the listed URL (including its path) in a fresh headless Chrome
profile using Lighthouse's simulated mobile throttling. It records the four
category scores on a 0–100 scale, LCP and TBT in milliseconds, unitless CLS,
and total transfer size in bytes. Repeated runs use the median for each metric.
The results describe one page at the time of the test. Accessibility scores
only cover automated checks. CrUX supplies popularity buckets separately.

The runner saves `src/data/site-metrics.yaml` after each listing. Review changes
before committing. A failed audit leaves the last real measurement for the same
URL intact and adds `lighthouseError`. A new success clears the error. Check
the failures for redirects, blocked requests and sites that have moved.

Compressed reports and `summary.json` stay in the ignored
`local/lighthouse/<batch>/` directory. To continue an interrupted batch, repeat
the original flags with `--resume <batch>`. This reuses saved reports, including
failed navigations. Omit `--resume` for fresh measurements. Use `--reports-only`
with `--resume` to reprocess those files without opening any websites.
Replay skips unreadable files and mismatched URLs. Older reports cannot replace
newer assessments. A rejected report needs a fresh audit to clear its error.

[Homepage selection](src/featured.ts) takes up to three sites from the CrUX
top 50,000, then up to six more from the top 500,000 and six more from the
top million. Cards need a successful audit of the listed URL with a Lighthouse
accessibility score of at least 99. The cards appear in one list, which
can be shorter than 15 if too few sites qualify.

The first two selections favour better CrUX ranks, breaking ties by the
combined Lighthouse score for accessibility, performance, SEO and best
practices out of 400. The final six favour higher totals,
breaking ties by CrUX rank. Site IDs break any remaining ties alphabetically.

The “In focus” spotlight features NASA Jet Propulsion Laboratory regardless
of its scores. Its origin is excluded from the cards so each origin appears
at most once.

After a bulk refresh, rerun likely winners with `--site` and `--runs 3`
and check their local reports for unexpected content before publishing.

Run `pnpm test` to check the metrics tooling and homepage selection.
