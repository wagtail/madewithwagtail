# Live Codex evaluation

Measure how many known Made with Wagtail additions Codex recovers from candidate URLs. This tests research decisions. Skill activation, finding new URLs, browser rendering and ledger editing are outside the evaluation.

## Quick start

Run from the repository root with `uv` and the Git history described below. Live runs need an authenticated Codex CLI with live search on `PATH`. Check `codex --version` and `codex login status`. The runner was tested with CLI 0.180.0.

```sh
evals=.agents/skills/site-research/evals
root=local/site-research-evals
"$evals/run.py" test                       # All ledger and evaluation tests, offline
"$evals/run.py" start pilot --jobs 2       # Six live cases
"$evals/run.py" start control --paired-with pilot --baseline
python3 "$evals/compare.py" "$root/pilot" "$root/control"
```

The pilot includes four additions, a duplicate and an unresolved candidate. Use it to check execution. Choose a new name for each run. Pin an available model with `--model` on the first run for repeatability.

```sh
"$evals/run.py" plan recall --suite added --seed 42 --limit 12
"$evals/run.py" resume recall --jobs 3
"$evals/run.py" report recall
```

- `plan` saves the selection and skill snapshot without requesting candidate pages or starting Codex sessions.
- `resume` runs unfinished cases with the saved settings and a configurable worker count. Stop the previous process first. The evaluator checks code, CLI version, cases and the saved skill before resuming.
- `report` rechecks stored answers against the traces and updates scores offline. Inspect `answers.json` and `report.json` under the run directory. For failures, check the numbered attempt's `stderr.log` and `events.jsonl`. Repeated failed batches stop scheduling.

## Choose a cohort and comparison

| Option | Effect |
| --- | --- |
| `--suite added` | All 132 additions. Use for recall only. |
| `--suite all` | 526 cases, one live session each. Use `--limit` to sample first. |
| `--ids gaad:103 gaad:2853` | Specific deployments. Aliases of the same deployment count once and cannot be selected twice. |
| `--warm` | Include historical research rows. Some reveal prior verification. Report separately from cold runs. |
| `--omit-developers` | Withhold the historical developer website index. |
| `--baseline` | Omit both the skill and the research guide. |
| `--paired-with NAME` | Inherit cases, order, model, effort, timeout, warm setting and developer context from a completed reference. Run new searches with the same public observations. |

For a revision comparison, edit the skill after completing the first run and omit `--baseline` on the second. Run the pair close together. Repeat unchanged trials to check variability. The comparison reports gains and losses by ID and recalculates scores excluding pairs with possible search leakage on either side. Use `--exclude` with representative IDs to hold development examples out of the score.

## Method and interpretation

[The dataset](dataset.py) reconciles 531 changed ledger rows with new listing files in commits `cdd02dcd` and `e5be0e5e`. Both commits and their parents must exist locally. Identical URLs and explicitly linked origins are grouped. The first batch contains only additions. The second includes holds and exclusions.

[The runner](run.py) supplies the candidate, observations and related listings from the parent revision. A shared registrable domain is a hint. Aliases on unrelated domains may be missed. [The public check](observe.py) inspects HTML and same-origin manifest entries for referenced assets. It does not confirm browser loading. [The worker](worker.py) receives the skill directly in an ephemeral read-only Codex session with live search. It has no checkout or expected answers. Public search results can still reveal listings.

Keep `local/site-research-evals/` private. Traces can include page snippets and queries. Withhold `cases.json` from reviewers until their decisions are recorded. Inspect the audit flags for showcase references, missing page opens and recommendations without sources.

- **Recall** counts recommendations matching the original or listed URL over all selected additions, including failed runs. Host case and omitted root slashes are normalized. A wrong destination counts as both a miss and a false positive.
- **Historical precision** ranges from confirmed hits divided by recommendations to the same fraction with unresolved recommendations included as hits. Only four candidates were explicitly retired, duplicated or excluded. The other 390 non-additions were unresolved. Empty denominators yield `null`.
- **Current precision** requires independent review of eligibility, duplicate status, evidence and creator credit. Edit `reviews.json` by representative ID, then rerun `report`. Both judgments must be true to verify a recommendation. Either false disqualifies it. Remaining cases stay pending. Report review coverage alongside precision.

```json
{
  "gaad:103": {
    "eligible": true,
    "supported": null,
    "notes": "Current deployment verified. Creator credit still needs checking."
  }
}
```
