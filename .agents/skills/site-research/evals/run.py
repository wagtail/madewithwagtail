#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = [
#   "pyyaml==6.0.3", "httpx==0.28.1", "pydantic==2.12.5", "pillow==12.1.0",
#   "python-slugify==8.0.4", "jsonschema==4.26.0", "tldextract==5.3.0",
# ]
# ///
"""Live Codex replay. Run from the repository root."""

import argparse
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import cache
from itertools import batched
from pathlib import Path

from dataset import ROOT, build_cases, dataset_hash, git, load_snapshot
from jsonschema import ValidationError
from observe import observe
from score import report
from tldextract import TLDExtract
from worker import TASK, execute, parse_events

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from ledger import host_key, pinned_catalog

# Use only the pinned package's suffix snapshot. Include private hosting suffixes.
extract = TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
)


@cache
def domain(url: str) -> str:
    host = host_key(url)
    return extract(host).top_domain_under_public_suffix or host


PILOT = ["gaad:136", "gaad:1864", "gaad:103", "gaad:980", "gaad:2853", "gaad:935"]


def write(path: Path, value: object) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def select(cases: list[dict], args: argparse.Namespace) -> list[dict]:
    if args.ids or args.suite == "pilot":
        by_id = {key: c for c in cases for key in c["ids"]}
        wanted = args.ids or PILOT
        if set(wanted) - by_id.keys():
            raise ValueError("unknown intake ID")
        cases = [by_id[key] for key in wanted]
        if len({c["id"] for c in cases}) != len(cases):
            raise ValueError("duplicate deployment")
    elif args.suite == "added":
        cases = [c for c in cases if c["label"] == "added"]
    random.Random(args.seed).shuffle(cases)
    return cases[: args.limit]


@cache
def catalog(parent: str) -> dict:
    data = pinned_catalog(parent)
    if not data:
        raise RuntimeError("cannot reconstruct historical catalog")
    return data


@cache
def developer_urls(parent: str) -> list[str]:
    """The pinned batches use plain HTTP(S) scalars for company_url."""
    lines = git(
        "grep",
        "-h",
        "^company_url:",
        parent,
        "--",
        ":(glob)src/content/developers/*/index.md",
    ).splitlines()
    urls = {line.removeprefix("company_url: ").strip() for line in lines}
    if any(not re.fullmatch(r"https?://[^\s]+", url) for url in urls):
        raise ValueError("unexpected company_url in historical developer directory")
    return sorted(urls)


def prompt_for(
    case: dict, observation: dict, config: dict, skill_text: str | None = None
) -> str:
    context = {
        "url": case["url"],
        "intake": case["id"].split(":")[0],
        "live_public_check": observation,
    }
    hosts = {domain(url) for url in (case["url"], observation.get("final_url")) if url}
    context["existing_listings_on_related_hosts"] = {
        k: u for k, u in catalog(case["parent"]).items() if u and domain(u) in hosts
    }
    if not config.get("omit_developers"):
        context["listed_developer_websites"] = developer_urls(case["parent"])
    if config["warm"]:
        context["prior_records"] = case["input"]
    sections = [TASK, git("show", case["parent"] + ":docs/sites-management.md")]
    if not config["baseline"]:
        sections += [
            skill_text if skill_text is not None else (SKILL / "SKILL.md").read_text(),
            git("show", case["parent"] + ":docs/site-research.md"),
        ]
    return "\n\n".join(
        [*sections, "Candidate data", json.dumps(context, ensure_ascii=False)]
    )


def trial(folder: Path, case: dict, config: dict) -> None:
    folder.mkdir(exist_ok=True)
    attempt = folder / f"attempt-{len(list(folder.glob('attempt-*'))) + 1}"
    attempt.mkdir()
    start = time.monotonic()
    print("Starting", case["id"], flush=True)
    try:
        run = folder.parent
        if config.get("paired_with"):
            observation = json.loads((folder / "paired-observation.json").read_text())
        else:
            observation = observe(case["url"])
        write(attempt / "observation.json", observation)
        prompt = prompt_for(case, observation, config, (run / "skill.md").read_text())
        (attempt / "prompt.txt").write_text(prompt)
        result = execute(prompt, config, attempt)
        result.update(
            id=case["id"],
            attempt=attempt.name,
            seconds=round(time.monotonic() - start, 2),
        )
        write(folder / "result.json", result)
        print(case["id"], result["answer"]["decision"], flush=True)
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        RuntimeError,
        ValidationError,
    ) as error:
        write(attempt / "error.json", {"error": str(error)})
        print(case["id"], "failed", error, flush=True)


def summarize(run: Path, cases: list[dict]) -> dict:
    results = {}
    audit = {}
    for i, case in enumerate(cases):
        path = run / str(i) / "result.json"
        if path.exists():
            result = json.loads(path.read_text())
            if result["id"] != case["id"]:
                raise ValueError("result ID mismatch")
            trace = parse_events(path.parent / result["attempt"] / "events.jsonl")
            if trace.pop("answer") != result["answer"]:
                raise ValueError("result differs from the Codex trace")
            results[case["id"]] = result["answer"]
            audit[case["id"]] = trace | {"seconds": result["seconds"]}
    reviews = json.loads((run / "reviews.json").read_text())
    if reviews.keys() - results.keys():
        raise ValueError("unknown review ID")
    for review in reviews.values():
        if not review.get("notes") or any(
            review[k] is not None and type(review[k]) is not bool
            for k in ("eligible", "supported")
        ):
            raise ValueError("expected eligible, supported and nonempty notes")
    summary = report(cases, results, reviews)
    summary["audit"] = audit
    summary["ids"]["possible_leak"] = [
        key for key, v in audit.items() if v["possible_leak"]
    ]
    summary["ids"]["no_open_event"] = [
        key for key, v in audit.items() if not v["opens"]
    ]
    summary["ids"]["without_sources"] = [
        key
        for key, v in results.items()
        if v["decision"] == "recommend" and not v["sources"]
    ]
    write(run / "answers.json", results)
    write(run / "report.json", summary)
    print(json.dumps(summary["historical"]))
    return summary


def fingerprint() -> str:
    digest = hashlib.sha256()
    paths = [
        SKILL / "scripts/ledger.py",
        *Path("scripts/submissions/pipeline").glob("*.py"),
    ]
    paths.extend(
        p for p in Path(__file__).parent.glob("*.py") if not p.name.startswith("test_")
    )
    for path in sorted(paths):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def environment() -> dict:
    return {
        "fingerprint": fingerprint(),
        "codex": subprocess.check_output(["codex", "--version"], text=True).strip(),
    }


def check_environment(config: dict, current: dict) -> None:
    if any(config[k] != v for k, v in current.items()):
        raise ValueError("evaluator or CLI changed, start a new run")


def prepare(run: Path, args: argparse.Namespace) -> tuple[dict, list[dict]]:
    current = environment()
    observations = []
    if args.paired_with:
        parent = run.parent / args.paired_with
        source, cases = load_snapshot(parent)
        check_environment(source, current)
        if args.omit_developers and not source["omit_developers"]:
            raise ValueError("reference run included developer websites")
        # Preserve all research settings except the requested skill condition.
        config = source | {
            k: vars(args)[k]
            for k in ("action", "name", "paired_with", "baseline", "jobs")
        }
        for i, case in enumerate(cases):
            folder = parent / str(i)
            result = folder / "result.json"
            if not result.exists():
                raise ValueError("complete the reference run first")
            record = json.loads(result.read_text())
            if record["id"] != case["id"]:
                raise ValueError("reference result ID mismatch")
            observations.append(folder / record["attempt"] / "observation.json")
    else:
        config = vars(args).copy()
        cases = select(build_cases(), args)

    skill = (SKILL / "SKILL.md").read_bytes()
    config.update(
        skill_sha256=hashlib.sha256(skill).hexdigest(),
        dataset_sha256=dataset_hash(cases),
        created=datetime.now(UTC).isoformat(),
        **current,
        executable=shutil.which("codex"),
    )
    run.mkdir(parents=True, exist_ok=False)
    (run / "skill.md").write_bytes(skill)
    for i, observation in enumerate(observations):
        folder = run / str(i)
        folder.mkdir()
        shutil.copyfile(observation, folder / "paired-observation.json")
    write(run / "config.json", config)
    write(run / "cases.json", cases)
    write(run / "reviews.json", {})
    return config, cases


def execute_pending(run: Path, cases: list[dict], config: dict, jobs: int) -> None:
    for parent in {c["parent"] for c in cases}:
        catalog(parent)
        if not config.get("omit_developers"):
            developer_urls(parent)
    pending = [
        (run / str(i), case)
        for i, case in enumerate(cases)
        if not (run / str(i) / "result.json").exists()
    ]
    # Stop a broken CLI or exhausted account before launching the entire suite.
    failures = 0
    with ThreadPoolExecutor(jobs) as pool:
        for batch in batched(pending, jobs):
            futures = [
                pool.submit(trial, folder, case, config) for folder, case in batch
            ]
            for future in futures:
                future.result()
            if any((folder / "result.json").exists() for folder, _ in batch):
                failures = 0
            else:
                failures += len(batch)
                if failures >= 3:
                    print(
                        "Repeated execution failures. Inspect the attempts before resuming."
                    )
                    break


def main() -> None:
    if sys.argv[1:] == ["test"]:
        suite = unittest.TestSuite(
            unittest.TestLoader().discover(str(SKILL / folder))
            for folder in ("scripts", "evals")
        )
        sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Run offline regression tests with run.py test"
    )
    parser.add_argument("action", choices=["start", "resume", "report", "plan"])
    parser.add_argument("name")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--suite", choices=["pilot", "added", "all"], default="pilot")
    group.add_argument("--ids", nargs="+")
    group.add_argument(
        "--paired-with",
        help="reuse the cases and public observations of a completed run",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--warm", action="store_true")
    parser.add_argument(
        "--omit-developers",
        action="store_true",
        help="withhold the historical developer URL index",
    )
    parser.add_argument("--model")
    parser.add_argument(
        "--effort", default="high", choices=["low", "medium", "high", "xhigh"]
    )
    args = parser.parse_args()
    if Path.cwd() != ROOT or any(
        not re.fullmatch(r"[a-zA-Z0-9_-]+", name)
        for name in (args.name, args.paired_with)
        if name is not None
    ):
        parser.error("use a simple run name from the repository root")
    if min(args.jobs, args.timeout, args.limit if args.limit is not None else 1) < 1:
        parser.error("jobs, timeout and limit must be positive")
    run = ROOT / "local/site-research-evals" / args.name
    try:
        if args.action in ("start", "plan"):
            config, cases = prepare(run, args)
        else:
            config, cases = load_snapshot(run)
            if args.action == "resume":
                check_environment(config, environment())
        print(run, len(cases), "cases", flush=True)
        if args.action == "plan":
            return
        if args.action != "report":
            execute_pending(run, cases, config, args.jobs)
        if summarize(run, cases)["ids"]["missing"] and args.action != "report":
            sys.exit(1)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
