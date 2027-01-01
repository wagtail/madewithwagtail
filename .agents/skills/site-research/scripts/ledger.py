#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Read-only checks and candidate lookup. Run from the repository root."""

import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import yaml

LEDGER = Path("docs/site-research.jsonl")
SITES = Path("src/content/developers")


def host_key(url: str) -> str:
    """Group for review only. Never use this as a deployment identifier."""
    if not isinstance(url, str) or re.search(r"[\s\\]", url):
        raise ValueError("expected an HTTP(S) URL")
    parts = urlsplit(url)
    host = (parts.hostname or "").rstrip(".").removeprefix("www.")
    if (
        parts.scheme not in ("http", "https")
        or "." not in host
        or "@" in parts.netloc
        or parts.port == 0
    ):
        raise ValueError("expected an HTTP(S) URL without userinfo")
    return host


def validate(row: dict) -> None:
    if not re.fullmatch(r"[^:\s]+:\S+", row["id"]):
        raise ValueError("expected a source-qualified ID")
    if row["id"].startswith(("gaad:", "wappalyzer:")) and "url" not in row:
        raise ValueError("missing intake URL")
    if "rank" in row and type(row["rank"]) not in (int, str):
        raise ValueError("expected a rank string or integer")
    for field in ("status", "access", "wagtail"):
        if (field == "status" or field in row) and (
            not isinstance(row[field], str) or not row[field].strip()
        ):
            raise ValueError(f"invalid {field}")
    if ("checked" in row or not row["id"].startswith("catalog:")) and (
        date.fromisoformat(row["checked"]).isoformat() != row["checked"]
    ):
        raise ValueError("expected checked as YYYY-MM-DD")
    for field in ("url", "destination"):
        if field in row:
            host_key(row[field])
    if "http" in row and (
        type(row["http"]) is not int or not 100 <= row["http"] <= 599
    ):
        raise ValueError("invalid HTTP status")
    for field in ("catalog", "signals", "sources"):
        if field in row and not isinstance(row[field], list):
            raise ValueError(f"expected an array for {field}")
    for path in row.get("catalog", []):
        if not re.fullmatch(r"[-\w]+/[-\w]+", path):
            raise ValueError("expected developer/site")
    if not all(isinstance(s, str) and s.strip() for s in row.get("signals", [])):
        raise ValueError("invalid signals")
    for source in row.get("sources", []):
        if isinstance(source, list):
            source, label = source
            if not isinstance(label, str) or not label.strip():
                raise ValueError("expected [URL, label]")
        host_key(source)


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def read_ledger(path: Path) -> tuple[dict, dict[str, dict]]:
    rows = {}
    header = {}
    previous = ""
    with path.open("rb") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line.decode("utf-8"))
                if not isinstance(row, dict) or line != (compact(row) + "\n").encode():
                    raise ValueError(
                        "expected compact UTF-8 JSON object with unique keys and LF"
                    )
                if number == 1:
                    if (
                        row["schema"] != 7
                        or not re.fullmatch("[a-f0-9]{40}", row["catalog_commit"])
                        or not isinstance(row["inputs"], dict)
                    ):
                        raise ValueError("expected schema 7, catalog_commit and inputs")
                    header = row
                    continue
                validate(row)
                if row["id"] <= previous:
                    raise ValueError(f"duplicate or out-of-order ID after {previous}")
                previous = row["id"]
                rows[previous] = row
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    if not rows:
        raise ValueError(f"{path}: no records")
    return header, rows


def changes(before: Path, header: dict, rows: dict[str, dict]) -> dict:
    original, old = read_ledger(before)
    if compact(original) != compact(header):
        raise ValueError("ledger header changed")
    if removed := old.keys() - rows.keys():
        raise ValueError(f"missing original ID {min(removed)}")
    added, updated = [], []
    for key, row in rows.items():
        if key not in old:
            if not {"url", "checked"} <= row.keys():
                raise ValueError(f"{key}: new records need url and checked")
            added.append(key)
        elif compact(old[key]) != compact(row):
            for field in ("url", "rank", "catalog"):
                if field in old[key] and old[key][field] != row.get(field):
                    raise ValueError(f"{key}: changed original {field}")
            if "checked" not in row or row["checked"] < old[key].get("checked", ""):
                raise ValueError(f"{key}: missing or older review date")
            updated.append(key)
    return {"added": added, "updated": updated}


def site_url(markdown: str) -> str | None:
    match = re.match(r"\A---\n(.*?)^---(?:\n|\Z)", markdown, re.DOTALL | re.MULTILINE)
    if not match:
        raise ValueError("missing listing frontmatter")
    data = yaml.load(match[1], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    if not isinstance(data, dict):
        raise TypeError("invalid listing frontmatter")
    return data.get("site_url")


def pinned_catalog(commit: str) -> dict[str, str | None] | None:
    # Read only listing Markdown, including paths with non-ASCII slugs.
    result = subprocess.run(
        ["git", "archive", "--format=tar", commit, f":(glob){SITES}/*/*/index.md"],
        stdout=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        print("Pinned catalog unavailable. Check it separately.", file=sys.stderr)
        return None
    sites = {}
    with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
        for member in archive:
            if member.isfile():
                path = Path(member.name).parent.relative_to(SITES)
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError(f"could not read {path}")
                sites[path.as_posix()] = site_url(stream.read().decode())
    return sites


def url_key(url: str) -> str:
    """An omitted root slash is common across intakes. Keep non-root paths intact."""
    parts = urlsplit(url)
    return parts._replace(netloc=parts.netloc.lower(), path=parts.path or "/").geturl()


def lookup(targets: list[str], commit: str, rows: dict[str, dict]) -> None:
    endpoints = {
        key: {url_key(row[k]) for k in ("url", "destination") if k in row}
        for key, row in rows.items()
    }
    selected = set()
    requested = set()
    for target in targets:
        if target in rows:
            selected.add(target)
            if target.startswith("agency-profile:"):
                slug = target.split(":", 1)[1]
                selected.update(
                    k
                    for k in rows
                    if k.startswith("agency:") and k.split("/")[1:2] == [slug]
                )
        else:
            if not target.startswith(("https://", "http://")):
                raise ValueError(
                    f"unknown ID {target!r}, supply a full URL for new leads"
                )
            host_key(target)
            requested.add(url_key(target))
    pinned = pinned_catalog(commit)
    current = {
        f.parent.relative_to(SITES).as_posix(): site_url(f.read_text(encoding="utf-8"))
        for f in sorted(SITES.glob("*/*/index.md"))
    }
    if not current:
        raise ValueError(f"no listings found in {SITES}")

    for key in selected:
        requested.update(endpoints[key])
        if not endpoints[key]:
            for path in rows[key].get("catalog", []):
                for catalog in (pinned or {}, current):
                    if url := catalog.get(path):
                        requested.add(url_key(url))
    hosts = {host_key(u) for u in requested}

    # Include both ends of explicit redirects, but don't follow unrelated paths.
    for urls in endpoints.values():
        if requested & urls:
            hosts.update(host_key(u) for u in urls)
    links = set()
    matches = {}
    for key, row in rows.items():
        if key in selected:
            matches[key] = "selected"
        elif requested & endpoints[key]:
            matches[key] = "url"
        elif any(host_key(u) in hosts for u in endpoints[key]):
            matches[key] = "host"
        else:
            continue
        links.update(row.get("catalog", []))
    for catalog in (pinned or {}, current):
        links.update(
            path for path, url in catalog.items() if url and host_key(url) in hosts
        )
    for key, row in rows.items():
        if links.intersection(row.get("catalog", [])):
            matches.setdefault(key, "catalog")
    print(
        json.dumps(
            {
                "catalog_commit": commit,
                "pinned_count": len(pinned) if pinned is not None else None,
                "current_count": len(current),
                "record_count": len(matches),
            }
        )
    )
    for key in sorted(matches):
        print(
            json.dumps({"match": matches[key], "record": rows[key]}, ensure_ascii=False)
        )
    for path in sorted(links):
        item = {"listing": path}
        if pinned is not None and path in pinned:
            item["pinned"] = pinned[path]
        if path in current:
            item["current"] = current[path]
        print(json.dumps(item, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "check", help="validate the ledger and optionally compare a pre-edit copy"
    )
    check.add_argument("--before", type=Path)
    find = commands.add_parser(
        "lookup", help="show related records and pinned/current listing URLs"
    )
    find.add_argument("targets", nargs="+", metavar="ID_OR_URL")
    args = parser.parse_args()
    try:
        header, rows = read_ledger(LEDGER)
        if args.command == "lookup":
            lookup(args.targets, header["catalog_commit"], rows)
        else:
            report = changes(args.before, header, rows) if args.before else {}
            print(json.dumps({"records": len(rows), **report}))
    except (OSError, TypeError, ValueError, yaml.YAMLError, tarfile.TarError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
