from pathlib import Path

import yaml
from pipeline.content import read_frontmatter
from pipeline.detection import TECHNOLOGY_NAMES, UNREPORTED_TECHNOLOGIES
from pipeline.proposal import CAPABILITY_VALUES, SECTOR_VALUES

ROOT = Path(__file__).resolve().parents[2]


def test_facet_options_match_validator():
    form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/site-submission.yml").read_text())
    sector = next(field for field in form["body"] if field.get("id") == "sector")
    assert sector["attributes"]["options"] == sorted(SECTOR_VALUES)
    capability = next(field for field in form["body"] if field.get("id") == "capability")
    assert capability["attributes"]["options"] == sorted(CAPABILITY_VALUES)


def test_published_facets_are_canonical():
    for path in (ROOT / "src/content/developers").glob("*/*/index.md"):
        data = read_frontmatter(path)
        sectors = data.get("sector", [])
        assert set(sectors) <= SECTOR_VALUES, path
        assert len(set(sectors)) == len(sectors), path
        capabilities = data.get("capability", [])
        assert set(capabilities) <= CAPABILITY_VALUES, path
        assert len(set(capabilities)) == len(capabilities), path
        technologies = data.get("technologies", [])
        assert len(set(technologies)) == len(technologies), path
        for name in technologies:
            assert name.casefold() not in UNREPORTED_TECHNOLOGIES, path
            assert name == TECHNOLOGY_NAMES.get(name.casefold()), (path, name)
