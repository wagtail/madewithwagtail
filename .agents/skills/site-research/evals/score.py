"""Score one live pass per deployment. Fractions use None for empty denominators.

Historical recall counts every selected addition, including missed or failed runs.
Precision bounds treat recommendations on historical holds as unknown. Manual
precision uses only adjudicated recommendations and never changes the replay.
"""

from urllib.parse import urlsplit


def fraction(n: int, total: int) -> float | None:
    return n / total if total else None


def endpoint(url: str | None) -> tuple | None:
    """Allow host case and the empty root slash. Preserve path, port and query."""
    if not url:
        return None
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return (
        parts.scheme,
        parts.netloc.lower(),
        parts.path or "/",
        parts.query,
        parts.fragment,
    )


def matches(case: dict, answer: dict) -> bool:
    final = endpoint(answer.get("final_url"))
    return final is not None and final in (
        endpoint(case["url"]),
        endpoint(case.get("site_url")),
    )


def evidence(case: dict) -> str:
    """Stratify by archived rationale, independent of the current answer."""
    if any("manifest" in row["status"].lower() for row in case["reviewed"]):
        return "manifest"
    return "other"


def report(cases: list[dict], results: dict, reviews: dict | None = None) -> dict:
    reviews = reviews or {}
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("duplicate case IDs would double-count deployments")
    hits, additions, recommendations = set(), set(), set()
    ids = {
        key: []
        for key in (
            "missing",
            "misses",
            "wrong_target",
            "false_positives",
            "unjudged",
            "manual_failed",
            "manual_pending",
        )
    }
    for case in cases:
        key = case["id"]
        answer = results.get(key)
        if answer is None:
            ids["missing"].append(key)
        added = case["label"] == "added"
        if added:
            additions.add(key)
        if answer is None or answer["decision"] != "recommend":
            if added:
                ids["misses"].append(key)
            continue
        recommendations.add(key)
        if case["label"] == "hold":
            ids["unjudged"].append(key)
        elif added and matches(case, answer):
            hits.add(key)
        else:
            ids["false_positives"].append(key)
            if added:
                ids["wrong_target"].append(key)
                ids["misses"].append(key)
        review = reviews.get(key, {})
        # Either disqualifier settles a failure. Success requires both checks.
        checks = review.get("eligible"), review.get("supported")
        if any(value is False for value in checks):
            ids["manual_failed"].append(key)
        elif not all(value is True for value in checks):
            ids["manual_pending"].append(key)

    def historical(group: list[dict]) -> dict:
        keys = {case["id"] for case in group}
        total = len(keys & additions)
        found = len(keys & hits)
        recommended = len(keys & recommendations)
        unknown = len(keys.intersection(ids["unjudged"]))
        return {
            "cases": len(keys),
            "completed": len(keys.difference(ids["missing"])),
            "added": total,
            "recommended": recommended,
            "hits": found,
            "misses": total - found,
            "false_positives": recommended - found - unknown,
            "unjudged": unknown,
            "recall": fraction(found, total),
            "precision_lower": fraction(found, recommended),
            "precision_upper": fraction(found + unknown, recommended),
        }

    summary = historical(cases)
    judged = summary["recommended"] - len(ids["manual_pending"])
    verified = judged - len(ids["manual_failed"])
    return {
        "coverage": fraction(summary["completed"], len(cases)),
        "historical": summary,
        "by_commit": {
            commit: historical([c for c in cases if c["commit"] == commit])
            for commit in sorted({c["commit"] for c in cases})
        },
        "by_evidence": {
            group: historical([c for c in cases if evidence(c) == group])
            for group in ("manifest", "other")
        },
        "manual": {
            "judged": judged,
            "verified": verified,
            "pending": len(ids["manual_pending"]),
            "precision": fraction(verified, judged),
            "coverage": fraction(judged, summary["recommended"]),
        },
        "ids": ids,
    }
