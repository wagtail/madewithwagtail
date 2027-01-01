import unittest

from score import report

URL = "https://old.example"
SITE = "https://new.example/news"


def case(key: str, label: str = "added", manifest: bool = False) -> dict:
    return {
        "id": key,
        "label": label,
        "commit": "A" if manifest else "B",
        "url": URL,
        "site_url": SITE,
        "reviewed": [{"status": "Same-origin manifest" if manifest else "Review"}],
    }


def recommend(url: str = SITE) -> dict:
    return {"decision": "recommend", "final_url": url}


class ScoreTests(unittest.TestCase):
    def test_missed_and_failed_runs_count_against_recall(self) -> None:
        cases = [case("good", manifest=True), case("absent"), case("blocked")]
        result = report(cases, {"good": recommend(), "blocked": {"decision": "hold"}})
        self.assertEqual(result["coverage"], 2 / 3)
        self.assertEqual(result["historical"]["recall"], 1 / 3)
        self.assertEqual(result["ids"]["missing"], ["absent"])
        self.assertEqual(result["ids"]["misses"], ["absent", "blocked"])
        self.assertEqual(result["by_commit"]["B"]["recall"], 0)
        self.assertEqual(result["by_evidence"]["manifest"]["recall"], 1)

    def test_wrong_target_is_a_miss_and_false_positive(self) -> None:
        for url in [
            SITE + "/",
            SITE + "?lang=en",
            SITE.upper(),
            URL + "/dept",
            URL + ":8000",
            "",
        ]:
            with self.subTest(url=url):
                result = report([case("x")], {"x": recommend(url)})
                self.assertEqual(result["ids"]["wrong_target"], ["x"])
                self.assertEqual(result["historical"]["false_positives"], 1)
                self.assertEqual(result["historical"]["recall"], 0)

    def test_holds_are_unjudged_and_manual_precision_is_independent(self) -> None:
        cases = [case("x"), case("y", "negative"), case("z", "hold")]
        answers = {k: recommend(URL.upper() + "/") for k in "xyz"}
        reviews = {
            "x": {"eligible": True, "supported": False},
            "y": {"eligible": None, "supported": True},
            "z": {"eligible": True, "supported": True},
        }
        result = report(cases, answers, reviews)
        self.assertEqual(result["historical"]["precision_lower"], 1 / 3)
        self.assertEqual(result["historical"]["precision_upper"], 2 / 3)
        self.assertEqual(result["ids"]["false_positives"], ["y"])
        self.assertEqual(result["ids"]["manual_pending"], ["y"])
        self.assertEqual(result["manual"]["precision"], 1 / 2)
        self.assertEqual(result["manual"]["coverage"], 2 / 3)

    def test_undefined_rates_and_duplicate_input(self) -> None:
        result = report([case("x", "negative")], {"x": {"decision": "duplicate"}})
        self.assertIsNone(result["historical"]["precision_lower"])
        self.assertIsNone(result["historical"]["recall"])
        self.assertIsNone(result["manual"]["precision"])
        with self.assertRaises(ValueError):
            report([case("x"), case("x")], {})


if __name__ == "__main__":
    unittest.main()
