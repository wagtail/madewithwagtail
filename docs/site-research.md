# Site research ledger

Start with the [research ledger](site-research.jsonl) when resuming Wagtail discovery or rechecking a candidate. It records the input URL, reviewed evidence, and the last recorded decision. The showcase listings remain the source of truth for what is published.

The December 2026 snapshot includes 20,412 Wappalyzer intake rows, 7,487 GAAD spreadsheet rows, 1,103 developer-audit candidates, and 284 developer research records. It also links the live catalog entries. The same deployment can occur in more than one intake. Keep each source ID and use the catalog links and explicitly recorded destinations to find overlaps. Distinct paths can belong to independent deployments.

## Read a record

The file is plain UTF-8 JSON Lines, with one record per line for direct search and readable Git diffs. The first line contains the format version, source identifiers, and catalog revision. Every following line contains one research record.

This example finds Wappalyzer intake ID 2. Substitute another ID to look up a different record.

```sh
rg -F '"id":"wappalyzer:2"' docs/site-research.jsonl
```

## Interpret a record

| Field                        | Meaning                                                                                                                                                                                                                  |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`                         | Stable key within the original source. Wappalyzer uses its intake ID, GAAD uses its CSV line number, and developer-audit IDs retain their batch and candidate identifiers. Catalog keys use the developer and site slug. |
| `url`, `destination`         | Original public URL and the recorded redirect or separately verified production destination, when available.                                                                                                             |
| `status`, `checked`          | Last recorded research decision and UTC date at day precision. The import uses the archived review snapshot date when a decision lacks a timestamp. A catalog-only link can have no research date.                       |
| `catalog`                    | Matching listing paths at the pinned catalog revision, written relative to `src/content/developers/` without `/index.md`.                                                                                                |
| `sources`                    | Public evidence URLs. Most are bare strings. When scope matters, a pair contains the URL and a short label. A URL by itself does not imply corroboration.                                                                |
| `wagtail`, `http`, `signals` | Available findings about Wagtail use from source review and public page checks.                                                                                                                                          |

An agency candidate ID embeds the developer slug. For example, `agency:B01/agencia-ego/001` belongs to the research record `agency-profile:agencia-ego`. To find that profile’s candidates, match the developer slug in the middle segment of the agency IDs.

Source labels distinguish `Wagtail confirmed`, `build credit only`, `publisher-level Wagtail`, `historical deployment`, and `different deployment`. Use a bare URL when no label is needed.

The status records the outcome directly. Where an agency decision remained open, it includes the documented review reason, such as unresolved Wagtail use or unresolved attribution. No qualifying external evidence means the search did not establish an independent source that meets the listing criteria. Where the receipts explicitly show Wagtail signals, the status can preserve that finding separately from the lack of corroboration. Access and screenshot holds identify a retrieval or capture problem. An alternate-platform result applies to the deployment and date tested. An alias or duplicate should lead back to its canonical listing. A prepared listing is a historical intake result. Use `catalog` to check whether it matches an entry at the pinned revision.

The bulk Wappalyzer recheck recorded 138,684 distinct successful new searches across all 13,824 assigned IDs, with separate GitHub and GitLab scopes for each ID.

The export stores reviewed source URLs and findings. Individual query strings and per-record search counts, raw search responses, unrelated hits, screenshots, HTML, and local receipt paths stay outside it.

## Search patterns used

Replace `HOST` with the candidate hostname and `SITE`, `PUBLISHER`, or `AGENCY` with the names shown by the candidate or its official sources. Derive the hostname from the recorded URL. For the same spelling used in the original intake, strip a leading `www.` and keep any other subdomains.

| What to look for                        | Search patterns                                                                                                                                                                                                                                                                                     |
| --------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| An explicit Wagtail claim               | `"HOST" "Wagtail"`, `"HOST" "built with Wagtail"`, `"HOST" "powered by wagtail"`, and `"SITE" "Wagtail" CMS`                                                                                                                                                                                        |
| First-party or project documentation    | `site:HOST Wagtail`, `site:wagtail.org "HOST"`, and `"PUBLISHER" "Wagtail" publishing platform`                                                                                                                                                                                                     |
| A public implementation                 | Run separate queries for `site:github.com "HOST" wagtail` and `site:gitlab.com "HOST" wagtail`. Broaden either to just the quoted host, or try the project name and terms such as `pyproject`, `requirements`, or `WAGTAIL_SITE_NAME`. Check that the repository actually points to the deployment. |
| A build or migration case study         | `"HOST" "Wagtail" launch migration`, `"HOST" website redesign developer case study CMS`, and `"HOST" "Wagtail" developer portfolio`                                                                                                                                                                 |
| Public-sector or institutional evidence | `"HOST" "Wagtail" procurement request for proposals` and `"HOST" "Wagtail" conference talk`. For public bodies, also check local-language legal notices such as `Mentions légales` for implementation credit.                                                                                       |
| Agency portfolios                       | Read the agency’s Work, Case Studies and Portfolio indexes directly, including later pages, filters and sitemap entries. Then try `site:AGENCY-DOMAIN "SITE"` or `"SITE" "AGENCY" Wagtail` for individual cases.                                                                                    |

Repeat the promising patterns with the brand’s local spelling, earlier domain or parent publisher. For a publisher family or a hosted platform, use the platform’s own documentation and record how it connects to the specific public site. Generic technology-index hits can guide the search. A first-party case study, deployment repository, or explicit client build credit can corroborate it.

## Start the next pass

1. Read the ledger and compare catalog links with current content. Resolve exact duplicates and redirects before searching, keeping separately published sections and editions distinct.
2. Prioritize holds by the question still open. Retry ordinary public access for access failures, review capture problems separately, and reserve searches for cases that lack qualifying sources. Treat CrUX rank as a snapshot hint for ordering.
3. Read the saved sources and findings. Choose the patterns above that address the open question, and prioritize source types or aliases that the earlier review did not resolve.
4. Record exact source URLs and use a short label when the scope matters. For HTTP Archive or Wappalyzer leads, corroboration can come from a public claim about the site, a reference to the site from an existing developer listing’s website, or the deployment’s repository with Wagtail code. Documented Wagtail work at the same publisher can corroborate the candidate when independent checks find strong Wagtail evidence on that exact site. Credit an implementer only when a source establishes their build role.
5. Confirm the current exact deployment with the submission workflow in [Sites management](sites-management.md). Useful public signals include native Wagtail rendition URLs, Wagtail-specific markup, and Wagtail entries in a same-origin static manifest tied to assets the page loads. Ignore standalone login or shared-platform signals when they do not establish that Wagtail publishes the candidate’s public content. Preserve the distinction between a failed check and an inconclusive successful response.
6. Update the existing record with the latest decision, date and relevant sources. Put any qualification needed to interpret the outcome in the status itself. Record failed queries separately when the failure explains a coverage gap. Keep only public URLs and avoid storing credentials, session data, raw responses or duplicate listings.

For a new record, use a stable source-qualified ID, a public URL, a status, and the date assessed. Sort records by ID and preserve the schema header for stable diffs. Use the catalog revision in the header when evaluating publication matches.
