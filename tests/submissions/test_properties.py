import re

import hegel
from hegel import generators as g
from PIL import Image
from pipeline.content import (
    frontmatter_block,
    read_frontmatter,
    update_developer_profile,
)
from pipeline.images import cover_crop
from pipeline.proposal import RESERVED_SLUGS, Proposal, make_slug, parse_issue_form_body
from test_proposal import make_proposal_kwargs

# Mix ordinary Unicode with punctuation that has meaning in YAML and Markdown.
names = g.text(exclude_categories=["C", "Zl", "Zp"], max_size=80)
separators = g.sampled_from(["---", ": ", " #", "\n", "'", '"', " "])


@hegel.test
def test_frontmatter_round_trip(tc, tmp_path):
    data = {
        "title": tc.draw(names) + tc.draw(separators) + tc.draw(names),
        "sector": tc.draw(g.lists(names, max_size=4)),
        "site_url": "https://example.org",
    }
    path = tmp_path / "index.md"
    path.write_text(frontmatter_block({**data, "logo": None}), encoding="utf-8")
    assert read_frontmatter(path) == data


@hegel.test
def test_slug_is_canonical(tc):
    # A fixed prefix ensures even punctuation-only input has a usable slug.
    slug = make_slug("site " + tc.draw(names))
    assert 1 <= len(slug) <= 50
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
    assert slug not in RESERVED_SLUGS
    assert make_slug(slug) == slug


@hegel.test
def test_form_whitespace(tc):
    newline = tc.draw(g.sampled_from(["\n", "\r\n"]))
    pad = tc.draw(g.text(" \t", max_size=5))
    gap = newline * tc.draw(g.integers(1, 3))
    body = gap.join(
        [
            f"### Site URL{pad}",
            f"{pad}https://example.org{pad}",
            f"### Sector{pad}",
            f"{pad}education{pad},{pad}technology{pad}",
            f"### Confirmations{pad}",
            "- [x] Yes",
        ]
    )
    assert parse_issue_form_body(body) == {
        "Site URL": "https://example.org",
        "Sector": ["education", "technology"],
        "Confirmations": [("Yes", True)],
    }


@hegel.test
def test_profile_update_is_idempotent(tc, tmp_path):
    location = tc.draw(names)
    proposal = Proposal(
        **make_proposal_kwargs(developer_exists=True, developer_location=location)
    )
    path = tmp_path / "index.md"
    original = {"title": tc.draw(names), "github_user": "example"}
    # Leading indentation and trailing spaces can change Markdown rendering.
    body = "\n    Profile " + tc.draw(separators) + "text  \n"
    path.write_text(frontmatter_block(original) + body, encoding="utf-8")
    assert update_developer_profile(path, proposal)
    updated = path.read_text(encoding="utf-8")
    assert updated.endswith(body)
    assert read_frontmatter(path) == {
        **original,
        "location": proposal.developer_location,
        "latest_revision_created_at": proposal.submitted_at.isoformat(),
    }
    assert not update_developer_profile(path, proposal)
    assert path.read_text(encoding="utf-8") == updated


@hegel.test
def test_cover_crop_fills_target(tc):
    size = g.tuples(g.integers(1, 48), g.integers(1, 48))
    source = Image.new("L", tc.draw(size), 255)
    target = tc.draw(size)
    cropped = cover_crop(source, target)
    assert cropped.size == target
    assert cropped.getextrema() == (255, 255)  # No padding.
