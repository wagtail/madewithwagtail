"""Run with uv run --with pyyaml==6.0.3 .agents/skills/site-research/scripts/test_ledger.py."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import ledger

COMMIT = "a" * 40
HEADER = {"schema": 7, "catalog_commit": COMMIT, "inputs": {"a": 1, "b": 2}}
ROW = {
    "id": "gaad:1",
    "url": "https://old.example/",
    "destination": "https://new.example/",
    "status": "Review pending",
    "checked": "2026-12-01",
    "rank": "5000",
}


class LedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.before = self.base / "before.jsonl"
        self.before.write_text(
            ledger.compact(HEADER) + "\n" + ledger.compact(ROW) + "\n", encoding="utf-8"
        )

    def test_evidence_update_and_new_lead(self) -> None:
        reviewed = ROW | {
            "checked": "2026-12-02",
            "sources": [
                "https://old.example/",
                ["https://agency.example/", "build credit only"],
            ],
        }
        new = ROW | {"id": "example:2", "url": "https://another.example/"}
        ledger.validate(reviewed)
        changes = ledger.changes(
            self.before, HEADER, {new["id"]: new, ROW["id"]: reviewed}
        )
        self.assertEqual(changes, {"added": ["example:2"], "updated": ["gaad:1"]})

    def test_protect_snapshot(self) -> None:
        rows = {ROW["id"]: ROW}
        with self.assertRaises(ValueError):
            ledger.changes(self.before, HEADER | {"inputs": {"b": 2, "a": 1}}, rows)
        with self.assertRaises(ValueError):
            ledger.changes(self.before, HEADER, {})
        for edit in (
            {"url": ROW["destination"]},
            {"rank": 5000},
            {"checked": "2025-01-01"},
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                ledger.changes(self.before, HEADER, {ROW["id"]: ROW | edit})

    def test_reject_bad_rows(self) -> None:
        for edit in (
            {"sources": [["https://old.example/"]]},
            {"url": "https://a@b.example/"},
            {"checked": "2026-02-30"},
            {"http": "200"},
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                ledger.validate(ROW | edit)
        for key in ("gaad:1", "agency:earlier"):
            copy = self.base / "copy.jsonl"
            copy.write_bytes(
                self.before.read_bytes()
                + (ledger.compact(ROW | {"id": key}) + "\n").encode()
            )
            with self.subTest(key=key), self.assertRaises(ValueError):
                ledger.read_ledger(copy)

    def test_catalog_and_redirect_overlap(self) -> None:
        path = "agency/café"
        listing = self.base / path / "index.md"
        listing.parent.mkdir(parents=True)
        listing.write_text(
            "---\nsite_url: 'https://old.example'\n---\n", encoding="utf-8"
        )
        records: list[dict] = [
            {"id": f"catalog:{path}", "catalog": [path], "status": "listed"},
            ROW,
            {"id": "wappalyzer:1", "url": "https://old.example"},
            {"id": "example:1", "url": "https://new.example/section"},
            {"id": "example:2", "sources": [ROW["url"]]},
        ]
        rows = {r["id"]: r for r in records}
        for target in (f"catalog:{path}", "wappalyzer:1"):
            output = io.StringIO()
            with (
                self.subTest(target=target),
                patch.object(ledger, "SITES", self.base),
                patch.object(ledger, "pinned_catalog", return_value={}),
                redirect_stdout(output),
            ):
                ledger.lookup([target], COMMIT, rows)
                lines = list(map(json.loads, output.getvalue().splitlines()))
                matches = {
                    line["record"]["id"]: line["match"]
                    for line in lines
                    if "record" in line
                }
                self.assertEqual(matches["gaad:1"], "url")
                self.assertEqual(matches["example:1"], "host")
                self.assertNotIn("example:2", matches)
                self.assertEqual(
                    lines[-1], {"listing": path, "current": "https://old.example"}
                )


if __name__ == "__main__":
    unittest.main()
