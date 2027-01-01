"""Offline replay checks against both historical batches and synthetic CLI events."""

import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from dataset import COMMITS, build_cases
from run import prompt_for
from worker import parse_events


class ReplayTests(unittest.TestCase):
    cases: dict[str, dict]

    @classmethod
    def setUpClass(cls) -> None:
        cls.cases = {case["id"]: case for case in build_cases()}

    def test_review_units_and_intakes(self) -> None:
        self.assertEqual(len(self.cases), 526)
        ids = [key for case in self.cases.values() for key in case["ids"]]
        self.assertEqual(len(ids), 531)
        self.assertEqual(len(set(ids)), len(ids))
        added = [c for c in self.cases.values() if c["label"] == "added"]
        self.assertEqual(
            Counter(c["commit"] for c in added),
            dict(zip(COMMITS, (54, 78), strict=True)),
        )
        self.assertEqual(len({c["listing"] for c in added}), 132)
        self.assertEqual(self.cases["gaad:421"]["ids"], ["gaad:421", "gaad:2284"])
        self.assertEqual(self.cases["gaad:935"]["label"], "hold")
        self.assertEqual(self.cases["gaad:2853"]["label"], "negative")
        self.assertEqual(self.cases["gaad:427"]["site_url"], "https://odi.org/en/")

    def test_developer_index_excludes_future_profiles(self) -> None:
        case = self.cases["gaad:7435"]
        config = {"baseline": False, "warm": False}

        def context(settings: dict) -> dict:
            return json.loads(
                prompt_for(case, {}, settings).rsplit("Candidate data\n", 1)[1]
            )

        websites = context(config)["listed_developer_websites"]
        self.assertIn("https://www.weserve.ch/", websites)
        self.assertFalse(any("substrakt.com" in u for u in websites))
        self.assertNotIn(
            "listed_developer_websites", context(config | {"omit_developers": True})
        )

    def test_sibling_listing_in_pre_review_context(self) -> None:
        prompt = prompt_for(
            self.cases["gaad:2853"], {"http": 403}, {"warm": False, "baseline": False}
        )
        self.assertIn("https://atwater.caltech.edu/", prompt)
        self.assertNotIn("Duplicate — Daedalus", prompt)

    def test_prompt_discloses_only_pre_review_context(self) -> None:
        for key in ("gaad:136", "gaad:980"):
            case = self.cases[key]
            for warm in (False, True):
                for baseline in (False, True):
                    with self.subTest(key=key, warm=warm, baseline=baseline):
                        config = {"warm": warm, "baseline": baseline}
                        prompt = prompt_for(case, {"http": 200}, config)
                        self.assertIn(case["url"], prompt)
                        self.assertEqual(case["input"][0]["status"] in prompt, warm)
                        self.assertEqual(case["input"][0]["sources"][0] in prompt, warm)
                        self.assertNotIn(case["listing"], prompt)
                        self.assertNotIn(case["commit"], prompt)
                        self.assertNotIn(case["reviewed"][0]["status"], prompt)
                        hidden = dict.fromkeys(
                            ("label", "listing", "site_url", "reviewed", "commit"),
                            "hidden",
                        )
                        if not warm:
                            hidden["input"] = "hidden"
                        self.assertEqual(
                            prompt_for(case | hidden, {"http": 200}, config), prompt
                        )


def complete(item: dict) -> dict:
    return {"type": "item.completed", "item": item}


class TraceTests(unittest.TestCase):
    def parse(self, *items: dict) -> dict:
        answer = {
            "decision": "hold",
            "final_url": "https://example.org/",
            "reason": "No corroboration found",
            "creator": "",
            "signals": [],
            "sources": [],
        }
        events = [
            *items,
            complete({"type": "agent_message", "text": json.dumps(answer)}),
            {"type": "turn.completed", "usage": {"input_tokens": 42}},
        ]
        with TemporaryDirectory() as temp:
            path = Path(temp, "events.jsonl")
            path.write_text("\n".join(map(json.dumps, events)))
            return parse_events(path)

    def test_requires_completed_search_with_results(self) -> None:
        search = {"type": "web_search", "action": {"type": "search"}}
        for items in (
            [],
            [complete(search)],
            [complete({"type": "web_search", "action": {"type": "open_page"}})],
            [{"type": "item.started", "item": search | {"results": []}}],
        ):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.parse(*items)

    def test_preserves_answer_and_search_audit(self) -> None:
        for host in ("example.org", "madewithwagtail.org"):
            result = self.parse(
                complete(
                    {
                        "type": "web_search",
                        "action": {"type": "search"},
                        "results": [{"url": f"https://{host}/"}],
                    }
                ),
                complete({"type": "web_search", "action": {"type": "open_page"}}),
            )
            self.assertEqual(result["answer"]["decision"], "hold")
            self.assertEqual(result["searches"], 1)
            self.assertEqual(result["opens"], 1)
            self.assertEqual(result["usage"]["input_tokens"], 42)
            self.assertEqual(result["possible_leak"], host == "madewithwagtail.org")
