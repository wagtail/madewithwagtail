"""Observe a public page with the submission pipeline, without a browser or login checks."""

import json
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts/submissions"))
from pipeline.detection import detect_wagtail
from pipeline.net import fetch_page


class Assets(HTMLParser):
    """Collect asset references, excluding ordinary links."""

    def __init__(self, url: str) -> None:
        super().__init__()
        self.page = urlsplit(url)
        self.paths: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "link":
            if not set((values.get("rel") or "").lower().split()) & {
                "stylesheet",
                "icon",
                "apple-touch-icon",
                "preload",
                "modulepreload",
            }:
                return
            src = values.get("href")
        elif tag in {"img", "script", "source"}:
            src = values.get("src")
        else:
            return
        if src:
            asset = urlsplit(urljoin(self.page.geturl(), src))
            if asset[:2] == self.page[:2] and asset.path.startswith("/static/"):
                self.paths.add(asset.path.removeprefix("/static/"))


def manifest(client: httpx.Client, url: str, html: str) -> dict | None:
    assets = Assets(url)
    assets.feed(html)
    if not assets.paths:
        return None
    target = urljoin(url, "/static/staticfiles.json")
    result: dict = {"url": target}

    def require_success(response: httpx.Response) -> None:
        result["http"] = response.status_code
        # Reject redirects before fetch_page can request another origin or path.
        response.raise_for_status()

    client.event_hooks["response"] = [require_success]
    try:
        _, text = fetch_page(client, target)
        paths = json.loads(text)["paths"]
        if not isinstance(paths, dict):
            raise TypeError("invalid manifest")
        matched = sorted(assets.paths.intersection(paths.values()))
        result.update(
            wagtail_paths=sum(
                key.startswith("wagtail") and "/" in key for key in paths
            ),
            matched_asset=matched[0] if matched else None,
        )
    except (
        httpx.HTTPError,
        ValueError,
        TypeError,
        LookupError,
        RecursionError,
    ) as exc:
        result["error"] = type(exc).__name__
    return result


def observe(url: str) -> dict:
    result: dict = {
        "checked_at": datetime.now(UTC).isoformat(),
        "http": None,
        "final_url": None,
        "signals": [],
        "error": None,
    }

    def response_hook(response: httpx.Response) -> None:
        result["http"] = response.status_code

    try:
        with httpx.Client(
            trust_env=False, event_hooks={"response": [response_hook]}
        ) as client:
            final, html = fetch_page(client, url)
            result["final_url"] = (
                urlsplit(final)._replace(query="", fragment="").geturl()
            )
            if result["http"] == 200:
                result["signals"] = detect_wagtail(html)
                result["manifest"] = manifest(client, final, html)
    except (httpx.HTTPError, ValueError, LookupError, OSError) as exc:
        result["error"] = type(exc).__name__
    return result
