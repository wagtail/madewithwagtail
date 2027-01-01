"""Paired comparisons must count actual deployment matches on a common cohort."""

import unittest
from pathlib import Path
from unittest.mock import patch

from compare import compare, paired


def case(key: str, label: str = "added") -> dict:
    return {
        "id": key,
        "url": "https://example.org/",
        "commit": "A",
        "label": label,
        "reviewed": [],
    }


YES = {"decision": "recommend", "final_url": "https://example.org"}
HOLD = {"decision": "hold"}


class PairTests(unittest.TestCase):
    def test_same_recall_can_hide_regressions(self) -> None:
        result = compare(
            [case("a"), case("b"), case("c", "hold")],
            {"a": YES, "b": HOLD, "c": YES},
            {"a": YES | {"final_url": "https://example.org/news"}, "b": YES, "c": HOLD},
        )
        self.assertEqual(result["before"]["recall"], result["after"]["recall"])
        self.assertEqual(result["lost"], ["a"])
        self.assertEqual(result["recovered"], ["b"])
        self.assertEqual(result["after"]["false_positives"], 1)
        self.assertEqual(result["before"]["unjudged"], 1)

    def test_reject_different_developer_context(self) -> None:
        config = dict.fromkeys(("model", "effort", "timeout", "warm"))
        runs = [
            (dict(config, omit_developers=omit), [], {}, {}, [])
            for omit in (False, True)
        ]
        with (
            patch("compare.load", side_effect=runs),
            self.assertRaisesRegex(ValueError, "omit_developers"),
        ):
            paired(Path("first"), Path("second"), set())

    def test_exclude_either_side_leakage(self) -> None:
        config = dict.fromkeys(
            (
                "model",
                "effort",
                "timeout",
                "warm",
                "omit_developers",
                "fingerprint",
                "codex",
            )
        )
        cases = [case(k) for k in "abcd"]
        results = dict.fromkeys("abcd", YES)

        def run(leaked: str, observed: int = 200) -> tuple:
            audit = {k: {"possible_leak": k == leaked} for k in results}
            return config, cases, results, audit, [observed] * 4

        with patch("compare.load", side_effect=[run("a"), run("b")]):
            result = paired(Path("first"), Path("second"), {"d"})
            self.assertEqual(result["paired"]["before"]["added"], 3)
            self.assertEqual(result["possible_leak_either_run"], ["a", "b"])
            self.assertEqual(result["without_flagged_pairs"]["after"]["added"], 1)
        with (
            patch("compare.load", side_effect=[run("a"), run("b", 403)]),
            self.assertRaises(ValueError),
        ):
            paired(Path("first"), Path("second"), set())


class SnapshotTests(unittest.TestCase):
    def test_plan_copies_successful_observation_and_freezes_skill(self) -> None:
        import json
        import sys
        from contextlib import chdir, redirect_stdout
        from io import StringIO
        from tempfile import TemporaryDirectory

        import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            skill = root / "SKILL.md"
            skill.write_text("original")
            cases = [case("gaad:103") | {"ids": ["gaad:103"]}]
            with (
                chdir(root),
                patch.object(run, "ROOT", root),
                patch.object(run, "SKILL", root),
                patch.object(run, "build_cases", return_value=cases),
                patch.object(run, "fingerprint", return_value="same"),
                patch.object(run.subprocess, "check_output", return_value="codex 1"),
                redirect_stdout(StringIO()),
            ):
                with patch.object(
                    sys,
                    "argv",
                    [
                        "run.py",
                        "plan",
                        "before",
                        "--ids",
                        "gaad:103",
                        "--omit-developers",
                        "--model",
                        "test",
                    ],
                ):
                    run.main()
                runs = root / "local/site-research-evals"
                folder = runs / "before/0"
                (folder / "attempt-2").mkdir(parents=True)
                run.write(folder / "attempt-2/observation.json", {"http": 200})
                run.write(
                    folder / "result.json",
                    {"id": "gaad:103", "attempt": "attempt-2", "answer": "secret"},
                )
                skill.write_text("updated")
                with patch.object(
                    sys, "argv", ["run.py", "plan", "after", "--paired-with", "before"]
                ):
                    run.main()
                self.assertEqual((runs / "before/skill.md").read_text(), "original")
                self.assertEqual((runs / "after/skill.md").read_text(), "updated")
                config = json.loads((runs / "after/config.json").read_text())
                self.assertEqual(config["model"], "test")
                self.assertTrue(config["omit_developers"])
                self.assertEqual(
                    json.loads((runs / "after/0/paired-observation.json").read_text()),
                    {"http": 200},
                )
                self.assertFalse((runs / "after/0/result.json").exists())
