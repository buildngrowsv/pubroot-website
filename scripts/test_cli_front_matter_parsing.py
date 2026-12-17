"""
Regression tests for front-matter parsing in the submit CLI (17 Dec 2026).

_parse_frontmatter in src/pubroot/cli.py and _cli/pubroot_cli.py used
content.find("---", 3), so a "---" inside a value, such as the ---/+++ text in
paper 2026-628's abstract, cut the front matter short. Both now use the rule
from PR #633: front matter opens only when the first line is exactly "---" and
closes only at the next line that is exactly "---".
"""

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

CLI_FILES = {
    "src": REPO_ROOT / "src" / "pubroot" / "cli.py",
    "_cli": REPO_ROOT / "_cli" / "pubroot_cli.py",
}

ABSTRACT_WITH_DELIMS = (
    "Every parser but go-gitdiff reads `---`/`+++` lines in a commit message as a file."
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(f"pubroot_cli_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PARSERS = {name: _load(name, path)._parse_frontmatter for name, path in CLI_FILES.items()}


@pytest.fixture(params=sorted(PARSERS))
def parse(request):
    return PARSERS[request.param]


def _submission(abstract=ABSTRACT_WITH_DELIMS, nl="\n"):
    lines = [
        "---",
        'title: "What a Patch Touches"',
        "category: se/testing",
        f'abstract: "{abstract}"',
        "---",
        "",
        "## Body",
        "",
        "Text.",
        "",
    ]
    return nl.join(lines)


def test_abstract_containing_delimiter_text_is_parsed(parse):
    fm, body = parse(_submission())
    assert fm is not None
    assert fm["title"] == '"What a Patch Touches"'
    assert fm["category"] == "se/testing"
    assert fm["abstract"] == f'"{ABSTRACT_WITH_DELIMS}"'
    assert body == "## Body\n\nText."


def test_real_paper_2026_628_front_matter_parses(parse):
    matches = list((REPO_ROOT / "papers").glob("*/*/*patch-touches*/index.md"))
    if not matches:
        pytest.skip("paper 2026-628 not in this checkout")
    fm, body = parse(matches[0].read_text(encoding="utf-8"))
    assert fm is not None
    assert fm["paper_id"] == '"2026-628"'
    assert "---" in fm["abstract"]
    assert "category" in fm
    assert not body.startswith("---")


def test_normal_case(parse):
    fm, body = parse("---\ntitle: T\nabstract: A\nCategory: AI/Agents\n---\n\nBody text.\n")
    assert fm == {"title": "T", "abstract": "A", "category": "AI/Agents"}
    assert body == "Body text."


def test_no_front_matter(parse):
    text = "# Title\n\nBody with --- in it.\n"
    assert parse(text) == (None, text.strip())


def test_horizontal_rule_in_body_stays_in_body(parse):
    fm, body = parse("---\ntitle: T\n---\nIntro\n\n---\n\nMore\n")
    assert fm == {"title": "T"}
    assert body == "Intro\n\n---\n\nMore"


def test_unclosed_front_matter(parse):
    text = "---\ntitle: T\nBody\n"
    assert parse(text) == (None, text.strip())


def test_delimiter_lines_with_trailing_whitespace(parse):
    fm, body = parse("---  \ntitle: T\n--- \t\nBody\n")
    assert fm == {"title": "T"}
    assert body == "Body"


def test_crlf_line_endings(parse):
    fm, body = parse(_submission(nl="\r\n"))
    assert fm is not None
    assert fm["abstract"] == f'"{ABSTRACT_WITH_DELIMS}"'
    assert fm["category"] == "se/testing"
    assert body == "## Body\r\n\r\nText."


def test_crlf_normal_case(parse):
    fm, body = parse("---\r\ntitle: T\r\nabstract: A\r\n---\r\nBody\r\n")
    assert fm == {"title": "T", "abstract": "A"}
    assert body == "Body"


def test_leading_blank_lines_still_tolerated(parse):
    # The CLI strips the whole content first; that behavior is unchanged.
    fm, body = parse("\n\n---\ntitle: T\n---\nBody\n")
    assert fm == {"title": "T"}
    assert body == "Body"


@pytest.mark.parametrize("text", [
    "----\ntitle: T\n----\nBody\n",   # not exactly the delimiter
    "--- title\nabstract: A\n---\n",  # opening line has extra text
    "+++\ntitle = 'T'\n+++\nBody\n",  # TOML front matter is not supported by the CLI
])
def test_opening_line_must_be_exactly_dashes(parse, text):
    assert parse(text) == (None, text.strip())


def test_both_cli_copies_behave_identically():
    src, cli = PARSERS["src"], PARSERS["_cli"]
    samples = [
        _submission(),
        _submission(nl="\r\n"),
        "---\ntitle: T\n---\nBody\n",
        "# Title\n",
        "---\ntitle: T\n",
        "",
    ]
    for s in samples:
        assert src(s) == cli(s)
