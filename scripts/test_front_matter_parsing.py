"""
Regression tests for front-matter parsing in the index builder (17 Dec 2026).

Paper 2026-628 has an abstract containing the text '---'/'+++'. The old
index_builder._fm_and_body used text.split("---", 2), which ended the front
matter at the first "---" inside the abstract. The YAML then failed to parse,
the regenerator dropped 2026-628 from agent-index.json, and the Build & Deploy
"Check indexes match committed versions" step failed on every run from
15 Dec 2026.
"""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "_review_agent"))

from index_builder import _fm_and_body, parse_front_matter, split_front_matter  # noqa: E402

ABSTRACT_WITH_DELIMS = (
    'Every parser but go-gitdiff reads `---`/`+++` lines in a commit message as a file.'
)


def _paper(abstract=ABSTRACT_WITH_DELIMS, delim="---"):
    return (
        f"{delim}\n"
        'title: "What a Patch Touches"\n'
        'paper_id: "2026-628"\n'
        f'abstract: "{abstract}"\n'
        'category: "se/testing"\n'
        f"{delim}\n"
        "\n## Body\n\nText.\n"
    )


def _write(tmp_path, text):
    p = tmp_path / "index.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_abstract_containing_delimiter_text_is_parsed(tmp_path):
    fm, body = _fm_and_body(_write(tmp_path, _paper()))
    assert fm is not None
    assert fm["paper_id"] == "2026-628"
    assert fm["abstract"] == ABSTRACT_WITH_DELIMS
    assert fm["category"] == "se/testing"
    assert body.strip().startswith("## Body")


def test_real_paper_2026_628_front_matter_parses():
    matches = list((REPO_ROOT / "papers").glob("*/*/*patch-touches*/index.md"))
    if not matches:
        pytest.skip("paper 2026-628 not in this checkout")
    fm, _ = _fm_and_body(matches[0])
    assert fm is not None
    assert fm["paper_id"] == "2026-628"
    assert "---" in fm["abstract"]


def test_toml_front_matter_with_delimiters_in_value(tmp_path):
    text = (
        "+++\n"
        'title = "T"\n'
        'paper_id = "2026-001"\n'
        'abstract = "reads --- and +++ lines"\n'
        "+++\n"
        "Body\n"
    )
    fm, body = _fm_and_body(_write(tmp_path, text))
    assert fm is not None
    assert fm["paper_id"] == "2026-001"
    assert fm["abstract"] == "reads --- and +++ lines"
    assert body == "Body\n"


def test_closes_only_on_same_delimiter():
    text = "---\ntitle: T\n+++\ntitle2: U\n---\nBody\n"
    delim, fm_text, body = split_front_matter(text)
    assert delim == "---"
    assert "title2: U" in fm_text
    assert body == "Body\n"


def test_delimiter_line_with_trailing_whitespace_closes():
    fm, body = parse_front_matter("---\ntitle: T\n---  \t\nBody\n")
    assert fm == {"title": "T"}
    assert body == "Body\n"


@pytest.mark.parametrize("text", [
    "\n---\ntitle: T\n---\nBody\n",       # blank line before the opening delimiter
    " ---\ntitle: T\n---\nBody\n",       # leading space on the opening line
    "----\ntitle: T\n----\nBody\n",      # not exactly the delimiter
    "---\ntitle: T\nBody\n",             # never closed
    "# Title\n---\n",                    # no front matter
])
def test_not_front_matter(text):
    fm, body = parse_front_matter(text)
    assert fm is None
    assert body == text


def test_horizontal_rule_in_body_is_not_front_matter():
    text = "---\ntitle: T\n---\nIntro\n\n---\n\nMore\n"
    fm, body = parse_front_matter(text)
    assert fm == {"title": "T"}
    assert body == "Intro\n\n---\n\nMore\n"


def test_closing_line_with_extra_text_does_not_close():
    text = '---\ntitle: T\nabstract: "a"\n--- not a delimiter\ncategory: c\n---\nBody\n'
    fm, body = split_front_matter(text)[1:]
    assert "category: c" in fm
    assert body == "Body\n"
