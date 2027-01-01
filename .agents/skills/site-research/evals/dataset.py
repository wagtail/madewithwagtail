"""Construct historical review cases from Git objects. Keep this out of agent inputs."""

import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
COMMITS = (
    "cdd02dcd02032a0dcdbd51ccbe15f5902ccd324b",
    "e5be0e5e4f34054d34a37c62689c19d74f2ddc4c",
)
LEDGER = "docs/site-research.jsonl"
SITES = "src/content/developers"


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Need the original commits and their parents. {result.stderr.strip()}"
        )
    return result.stdout


def records(revision: str) -> dict[str, dict]:
    lines = git("show", f"{revision}:{LEDGER}").splitlines()
    rows = {row["id"]: row for row in map(json.loads, lines[1:])}
    if len(rows) != len(lines) - 1:
        raise ValueError(f"Duplicate IDs at {revision}")
    return rows


def additions(parent: str, commit: str) -> dict[str, str]:
    """Use actual new site files, excluding developer profiles and amended listings."""
    paths = git(
        "diff",
        "--no-renames",
        "--diff-filter=A",
        "--name-only",
        "-z",
        parent,
        commit,
        "--",
        f":(glob){SITES}/*/*/index.md",
    )
    sites = {}
    for path in paths.rstrip("\0").split("\0"):
        markdown = git("show", f"{commit}:{path}")
        # Both pinned batches use plain YAML scalars for site_url.
        frontmatter = markdown.split("\n---\n", 1)[0]
        match = re.search(r"^site_url: (https?://\S+)$", frontmatter, re.MULTILINE)
        if not match or match[1] in sites:
            raise ValueError(f"Missing or ambiguous site_url in {path}")
        sites[match[1]] = path.removeprefix(f"{SITES}/").removesuffix("/index.md")
    return sites


def batch(commit: str) -> list[dict]:
    parent = git("rev-parse", "--verify", f"{commit}^").strip()
    before, after = records(parent), records(commit)
    if before.keys() != after.keys():
        raise ValueError(f"Unexpected intake changes in {commit}")
    sites = additions(parent, commit)
    groups = defaultdict(list)
    for key, row in after.items():
        if row == before[key]:
            continue
        if row["url"] != before[key]["url"]:
            raise ValueError(f"Original intake URL changed for {key}")
        # Only combine identical URLs or aliases explicitly linked by the reviewers.
        alias = re.match(r"Related origin reviewed at (\S+) — ", row["status"])
        groups[alias[1] if alias else row["url"]].append(key)

    cases = []
    for url, keys in sorted(groups.items()):
        keys.sort(key=lambda k: (before[k]["url"] != url, k))
        primary = after[keys[0]]
        if primary["url"] != url:
            raise ValueError(f"Missing primary record for {url}")
        site_url = primary.get("destination", url)
        listing = sites.pop(site_url, None)
        # Negatives mean "do not add another showcase listing". Both policy
        # exclusions actually have Wagtail signals. Holds have no binary CMS label.
        decision = primary["status"].split(" — ")[0]
        if listing:
            label = "added"
        elif decision in {"Duplicate", "Retired", "Excluded"}:
            label = "negative"
        else:
            label = "hold"
        for key in keys:
            status = after[key]["status"]
            declared = re.search(r"Added as (\S+)", status)
            if declared and declared[1] != listing:
                raise ValueError(f"Conflicting listing for {key}")
            prepared = status == "verified Wagtail, local listing prepared"
            if bool(declared or prepared) != bool(listing):
                raise ValueError(f"Decision and listing disagree for {key}")
        cases.append(
            {
                "id": keys[0],
                "ids": keys,
                "url": url,
                "commit": commit,
                "parent": parent,
                "label": label,
                "listing": listing,
                "site_url": site_url if listing else None,
                "input": [before[k] for k in keys],
                "reviewed": [after[k] for k in keys],
            }
        )
    if sites:
        raise ValueError(f"Unmatched listings in {commit}: {sites}")
    return cases


def build_cases() -> list[dict]:
    """Return all changed rows grouped into independent review units."""
    cases = [case for commit in COMMITS for case in batch(commit)]
    ids = [key for case in cases for key in case["ids"]]
    labels = Counter(case["label"] for case in cases)
    if len(ids) != 531 or len(set(ids)) != len(ids):
        raise ValueError("Incomplete or overlapping intake IDs")
    if labels != {"added": 132, "negative": 4, "hold": 390}:
        raise ValueError(f"Unexpected historical case counts: {labels}")
    return cases


def dataset_hash(cases: list[dict]) -> str:
    return hashlib.sha256(json.dumps(cases).encode()).hexdigest()


def load_snapshot(folder: Path) -> tuple[dict, list[dict]]:
    config = json.loads((folder / "config.json").read_text())
    cases = json.loads((folder / "cases.json").read_text())
    if dataset_hash(cases) != config["dataset_sha256"]:
        raise ValueError("case file changed")
    if "skill_sha256" in config:
        digest = hashlib.sha256((folder / "skill.md").read_bytes()).hexdigest()
        if digest != config["skill_sha256"]:
            raise ValueError("skill snapshot changed")
    # Before the developer index was introduced, no profile URLs were supplied.
    config.setdefault("omit_developers", True)
    return config, cases
