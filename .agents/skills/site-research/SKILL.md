---
name: site-research
description: Discover and recheck Wagtail sites for the Made with Wagtail showcase. Use for candidate URLs or intake IDs, agency portfolio audits, Wappalyzer or GAAD follow-ups, duplicate and redirect checks, developer attribution, and maintaining docs/site-research.jsonl.
---

# Made with Wagtail site research

Start with [the research guide](../../../docs/site-research.md) and the relevant records in `docs/site-research.jsonl`. The ledger preserves prior decisions. Current listings under `src/content/developers/<developer>/<site>/index.md` establish what is in the showcase.

Match the task to the requested outcome. For a lookup, report recorded findings with their dates. For fresh research, check public sources and the live deployment. For a ledger pass, record the decisions as well. Respect report-only and offline requests. Research alone does not authorize changing listings, opening submissions or contacting anyone.

## Establish identity before searching

Run the [read-only helper](scripts/ledger.py) from the repository root with the relevant IDs or full URLs. It uses `uv` with a pinned PyYAML dependency. These are example lookups.

```sh
ledger=.agents/skills/site-research/scripts/ledger.py
"$ledger" lookup gaad:295
"$ledger" lookup 'https://www.jisc.ac.uk/'
"$ledger" lookup agency-profile:agencia-ego
```

- The first output line describes the comparison. A null `pinned_count` means the historical catalog was unavailable. Subsequent lines show research records and listing paths with the `site_url` at the header's `catalog_commit` (`pinned`) and in the working tree (`current`). A missing side means the path was absent there if that catalog was available.
- `selected` includes the requested profile's candidates. `url` matches an input or destination, treating an omitted root slash as `/`. Rows without a URL can use linked listing URLs for lookup. `host` groups possible overlaps, ignoring leading `www.`. `catalog` finds shared listing links. None of these proves equivalence. Repeat lookup for newly discovered destinations, old domains and alternate spellings. Search titles and slugs separately for moves.
- For manual lookup, use `rg -F '"id":"wappalyzer:2"' docs/site-research.jsonl` and search both URL fields and current `site_url` values. A hit in `sources` alone is an evidence reference. With the reported commit and listing path, inspect a historical entry with `git show "${commit}:src/content/developers/${listing}/index.md"`.
- Keep each intake ID. Preserve the original path, edition, query and subdomain until you verify what redirects and what each page publishes. Trace a duplicate to its canonical URL and listing. A historical “prepared”, “listed” or “referred” status can be stale. For example, `gaad:295` links to the Digital Services department, while SF.gov's homepage has its own entry. The submission validator checks scheme and hostname, so flag separately published sections on the same origin for maintainer review.

For a batch, save the ID list and order before starting. Track outcomes per ID and count distinct deployments separately. Use CrUX rank only as a snapshot ordering hint. Resume from the unresolved question for each record. Retry ordinary access for a transport hold, inspect capture failures separately, and prioritize missing evidence or build continuity for sites already reachable.

## Decide what the evidence supports

### Find independent evidence

Read saved sources and identify the exact site, publisher, developer and dates. For `agency:B01/agencia-ego/001`, consult `agency-profile:agencia-ego` and the developer's `company_url`. A profile can summarize many projects. Resolve missing candidate URLs from official sources.

Use the guide's [search patterns](../../../docs/site-research.md#search-patterns-used) to address gaps. Start with the quoted host and Wagtail, then try the local brand, old domain, launch or migration, publisher documentation and build credits. For implementation searches run separate GitHub and GitLab queries and verify both the deployment link and actual Wagtail code. For agency discovery inspect Work, Case Studies and Portfolio indexes including pagination, filters and sitemaps. Open individual projects and look up each candidate in the ledger. Treat snippets and technology indexes as leads.

### Verify the current deployment

Follow [Sites management](../../../docs/sites-management.md). Inspect the exact public page and final URL. Check for challenges, parked domains and unrelated redirects even on HTTP 200. If a check fails, try another ordinary public source or browser where appropriate, respect access controls and report any gap.

For a submission render, use a disposable, credential-free sandbox with the browser setup in `.github/workflows/submission.yml`. Set `url` to the verified public URL and `out` to a fresh scratch directory per attempt.

```sh
uv run scripts/submissions/process_submission.py render --url "$url" --out-dir "$out"
```

Inspect `detection.json` and `screenshot.webp` together. Check the final URL, individual signals and `technologies.incompatible`. Record HTTP status only if observed separately. If rendering is unavailable, document the public checks you could perform and leave capture unverified.

Compare public content with `scripts/submissions/pipeline/detection.py`. Look for native Wagtail rendition URLs, rich text `data-block-key`, StreamField `w-block-*` classes or a same-origin static manifest containing Wagtail entries tied to assets the page loads. Inspect their context. A login, shared service, copied image, loose filename match or positive detector flag alone cannot establish which CMS publishes the page. A JavaScript frontend can use headless Wagtail. Resolve conflicting CMS evidence against the exact deployment and date.

### Separate corroboration from creator credit

For HTTP Archive or Wappalyzer intake, require corroboration before recommending inclusion. Look for a public claim about the site, a reference on an existing listed developer's website, or a deployment-linked Wagtail repository. Publisher-level Wagtail work can corroborate only with strong independent Wagtail evidence on this exact site. Verify the connection to a shared platform. A case study for a previous build needs evidence of continuity.

Credit an implementer only with explicit build evidence. A publisher profile (`profile_role: publisher`) does not confer creator credit. Leave an unknown creator unattributed.

### Report the decision

Give the intake IDs, UTC review date, original and final URLs, current listing match, recommendation, exact sources and what each establishes. State what would resolve any hold. Only claim checks actually completed. For a batch, reconcile the assigned IDs with completed, blocked and unreviewed IDs.

| Observation | Decision |
| --- | --- |
| Same deployment already listed | Identify the canonical listing and any aliases. |
| Blocked, timeout or challenge page | Record an access hold. Leave the current CMS unresolved. |
| Public content verified but capture unusable | Keep the evidence and identify the capture problem separately. |
| Public content loads without decisive signals | Record an inconclusive check. Check continuity if a prior build was documented. |
| Strong signals but required corroboration missing | Record both findings and identify the evidence still needed. |
| Positive evidence of another CMS or migration | Scope the finding to that exact deployment and date. Retain historical evidence. |
| Current Wagtail use and required corroboration established | Recommend for review if distinct and eligible. State creator credit separately. |

## Record a ledger pass

Before editing, preserve a baseline including any existing local edits. For resumable work keep the scope, starting Git revision, per-ID progress, search terms, failed queries and coverage gaps in the ignored run directory. Reuse that directory and baseline on resume. Keep credentials and session data out of all artifacts.

```sh
mkdir -p local
run=$(mktemp -d local/site-research.XXXXXX)
cp docs/site-research.jsonl "$run/before.jsonl"
git rev-parse HEAD > "$run/revision"
echo "$run"
```

- Update only reassessed rows in place. Preserve source IDs, intake URLs, rank types, historical catalog links, other fields and relevant evidence. Existing profile and legacy rows may omit `url`, and catalog rows may lack `checked`. For a genuinely new lead use a stable source-qualified ID, public URL, status and UTC `checked` date (`YYYY-MM-DD`). Insert by lexical ID order.
- Write a concise `status` with the decision, reason and any limitation. Record a verified `destination` separately. Keep `http` numeric when observed. Reconcile stale `access`, `signals` and `wagtail` findings so earlier observations cannot be mistaken for fresh checks. A failed search is a coverage gap. A completed search without corroboration says nothing definitive about CMS absence.
- In `sources` use exact public URLs or `[URL, label]` pairs. Use the guide's labels `Wagtail confirmed`, `build credit only`, `publisher-level Wagtail`, `historical deployment` and `different deployment` where scope matters. A label describes what that source establishes. Put uncertainty about the current deployment in `status`. Keep meaningful fragments. Exclude tokens, query logs, counts, raw responses, HTML, screenshots, unrelated hits and local paths.
- Preserve the header byte for byte and leave unrelated lines untouched. Use compact UTF-8 JSON, one object per line with a final LF. In Python use `json.dumps(row, ensure_ascii=False, separators=(",", ":"))`.

```sh
"$ledger" check --before "$run/before.jsonl"
git diff --check -- docs/site-research.jsonl
git diff -- docs/site-research.jsonl
```

Compare the reported added and updated IDs with the intended set and inspect the actual diff against the baseline if other edits were present. The helper checks schema 7 structure and common accidental changes. Review evidence quality, public URL safety, attribution and decision accuracy yourself.
