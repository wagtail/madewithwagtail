"""Live observation invariants with no network access."""

import unittest
from unittest.mock import patch

import httpx
from observe import observe

HOME = "https://example.org/"
CSS = '<link rel="stylesheet" href="/static/site.123.css?v=1">'
MANIFEST = {"paths": {"site.css": "site.123.css", "wagtailadmin/css/a.css": "a.42.css"}}


class ObservationTests(unittest.TestCase):
    def observe_page(self, html: str, manifest: httpx.Response | None = None) -> dict:
        def handle(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/":
                return httpx.Response(200, text=html)
            self.assertEqual(str(request.url), HOME + "static/staticfiles.json")
            if manifest is None:
                self.fail("unexpected manifest fetch")
            return manifest

        client = httpx.Client
        with (
            patch("pipeline.net.check_public_url", side_effect=lambda url: url),
            patch(
                "observe.httpx.Client",
                side_effect=lambda **opts: client(
                    transport=httpx.MockTransport(handle), **opts
                ),
            ),
        ):
            return observe(HOME)

    def test_same_origin_asset(self) -> None:
        result = self.observe_page(CSS, httpx.Response(200, json=MANIFEST))
        self.assertEqual(result["manifest"]["wagtail_paths"], 1)
        self.assertEqual(result["manifest"]["matched_asset"], "site.123.css")

    def test_foreign_asset_and_anchor_do_not_trigger_manifest(self) -> None:
        html = CSS.replace("/static/", "https://cdn.example.org/static/")
        self.assertIsNone(
            self.observe_page(html + '<a href="/static/other">')["manifest"]
        )

    def test_unrelated_manifest_cannot_supply_a_match(self) -> None:
        result = self.observe_page(
            CSS.replace(".123.", ".789."), httpx.Response(200, json=MANIFEST)
        )
        self.assertIsNone(result["manifest"]["matched_asset"])

    def test_manifest_redirect_does_not_change_page_status(self) -> None:
        result = self.observe_page(
            CSS,
            httpx.Response(302, headers={"Location": "https://cdn.example.org/assets"}),
        )
        self.assertEqual(result["http"], 200)
        self.assertEqual(result["manifest"]["http"], 302)
        self.assertNotIn("matched_asset", result["manifest"])
