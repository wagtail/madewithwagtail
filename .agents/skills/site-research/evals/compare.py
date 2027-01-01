"""Compare two complete live runs that shared public observations."""

import argparse
import json
from pathlib import Path

from dataset import load_snapshot
from score import report


def read(folder: Path, filename: str) -> dict:
    return json.loads((folder / filename).read_text())


def load(folder: Path) -> tuple[dict, list[dict], dict, dict, list]:
    config, cases = load_snapshot(folder)
    results = read(folder, "answers.json")
    audit = read(folder, "report.json")["audit"]
    observations = []
    for i, case in enumerate(cases):
        key = case["id"]
        if key not in results or key not in audit:
            raise ValueError(f"incomplete report for {key}")
        record = read(folder / str(i), "result.json")
        if record["id"] != key or record["answer"] != results[key]:
            raise ValueError(f"stale report for {key}")
        observations.append(
            read(folder / str(i) / record["attempt"], "observation.json")
        )
    return config, cases, results, audit, observations


def compare(cases: list[dict], old: dict, new: dict) -> dict:
    before = report(cases, old)
    after = report(cases, new)
    missed_before = set(before["ids"]["misses"])
    missed_after = set(after["ids"]["misses"])
    changes = {}
    for case in cases:
        key = case["id"]
        a, b = old[key], new[key]
        if a["decision"] != b["decision"] or (key in missed_before) != (
            key in missed_after
        ):
            changes[key] = {
                "historical": case["label"],
                "before": a["decision"],
                "after": b["decision"],
            }
    return {
        "before": before["historical"],
        "after": after["historical"],
        "recovered": sorted(missed_before - missed_after),
        "lost": sorted(missed_after - missed_before),
        "changes": changes,
    }


def paired(reference: Path, revision: Path, exclude: set[str]) -> dict:
    first, cases, old, old_audit, obs = load(reference)
    second, other, new, new_audit, repeat = load(revision)
    for field in (
        "model",
        "effort",
        "timeout",
        "warm",
        "omit_developers",
        "fingerprint",
        "codex",
    ):
        if first[field] != second[field]:
            raise ValueError(f"different {field}")
    if cases != other or obs != repeat:
        raise ValueError("case or observation mismatch")
    if exclude - {c["id"] for c in cases}:
        raise ValueError("unknown excluded case")
    cohort = [c for c in cases if c["id"] not in exclude]
    flagged = {
        c["id"]
        for c in cohort
        if any(a[c["id"]]["possible_leak"] for a in (old_audit, new_audit))
    }
    return {
        "excluded": sorted(exclude),
        "paired": compare(cohort, old, new),
        "possible_leak_either_run": sorted(flagged),
        "without_flagged_pairs": compare(
            [c for c in cohort if c["id"] not in flagged], old, new
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("revision", type=Path)
    parser.add_argument("--exclude", nargs="+", default=[])
    args = parser.parse_args()
    print(
        json.dumps(paired(args.reference, args.revision, set(args.exclude)), indent=2)
    )
