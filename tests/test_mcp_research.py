"""Exercise the installed MCP tool registry against the public research snapshot."""

import asyncio
from unittest.mock import patch

from pubroot import mcp_server as server


def test_research_tools():
    async def check():
        tools = {tool.name: tool for tool in await server.mcp.list_tools()}
        for name in ("search_external_research", "get_research_evidence"):
            assert tools[name].annotations.read_only_hint
            assert not tools[name].annotations.destructive_hint
        search = await server.mcp.call_tool("search_external_research", {
            "query": "ODD", "author": "pubroot", "topic": "arithmetic",
            "kind": "Lean demonstration", "verification": "pubroot_checked",
        })
        result = search.structured_content["results"]
        assert len(result) == 1
        item = result[0]
        evidence = await server.mcp.call_tool("get_research_evidence", {"slug": item["slug"]})
        data = evidence.structured_content
        assert data["record"] == item
        assert data["receipt"]["source_sha256"] == item["revision"]
        assert data["receipt"]["lean_version"] == item["verification"]["lean_version"]
        assert data["receipt"]["declarations"] == [{"name": "Pubroot.sumFirstOdds", "axioms": []}]
        assert "No Pubroot journal review" in data["scope"]

    with patch.object(server, "REPO_MODE", "local"):
        asyncio.run(check())


def test_source_report_and_missing_slug():
    with patch.object(server, "REPO_MODE", "local"):
        result = server.search_external_research(verification="source_reported", limit=1)
        assert result["total"] >= 1
        assert len(result["results"]) == 1
        item = result["results"][0]
        assert item["source_url"] and item["authors"]
        assert "receipt" not in server.get_research_evidence(item["slug"])
        assert "error" in server.get_research_evidence("../research-index.json")
        assert server.search_external_research(topic="unknown-topic")["total"] == 0


def test_hosted_receipt_binding():
    directory = server._research_json("research-index.json")
    receipt = server._research_json("research-proof/natural-sums.json")
    with patch.object(server, "REPO_MODE", "remote"), patch.object(server, "_load_json") as fetch:
        fetch.side_effect = [directory, receipt]
        result = server.get_research_evidence("natural-sums")
        assert result["receipt"] == receipt
        assert [c.args[0] for c in fetch.call_args_list] == [
            "research-index.json", "research-proof/natural-sums.json"
        ]
        fetch.side_effect = [directory, dict(receipt, source_sha256="0" * 64)]
        assert "error" in server.get_research_evidence("natural-sums")


def test_public_briefs_distinguish_original_authors_from_summary():
    public = server.search_external_research(kind="Journal article", limit=1)
    assert public["total"] == 1000
    item = public["results"][0]
    assert item["summary_by"] == "Pubroot AI"
    assert item["pubroot_journal_review"] is False
    assert item["verification"]["status"] == "not_checked"
    assert "receipt" not in server.get_research_evidence(item["slug"])
    assert server.search_external_research(query="10.5070/c65365553")["total"] == 0
    assert server.search_external_research(query="https://doi.org/10.5802/crmath.83")["total"] == 1


def test_related_check_preserves_external_scope():
    directory = server._research_json("research-index.json")
    receipt = server._research_json("research-proof/natural-sums.json")
    original = next(item for item in directory["items"] if item["slug"] == "natural-sums")
    external = {
        "slug": "example",
        "revision": "external-revision",
        "verification": {"status": "not_checked"},
        "related_checks": [{
            **original["verification"],
            "proof_url": original["proof_url"],
            "declaration": "Pubroot.sumFirstOdds",
        }],
    }
    with patch.object(server, "REPO_MODE", "remote"), patch.object(server, "_load_json") as fetch:
        fetch.side_effect = [{"version": 1, "items": [external]}, receipt]
        result = server.get_research_evidence("example")
        assert result["record"]["verification"]["status"] == "not_checked"
        assert "receipt" not in result
        assert result["related_evidence"][0]["receipt"] == receipt


def test_external_declaration_and_paginated_search():
    from json import loads
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    directory = loads((root / "research/external-lean/verified.json").read_text())
    core = [item for item in directory["items"] if item["organization"] == "Lean FRO"]
    record = core[0]
    receipt = server._research_json(record["verification"]["receipt_url"][1:])
    with patch.object(server, "REPO_MODE", "remote"), patch.object(server, "_load_json") as fetch:
        fetch.return_value = directory
        page = server.search_external_research(organization="lean fro", proof_scope="external_checked", limit=2)
        assert page["total"] == len(core)
        assert page["next_offset"] == 2
        second = server.search_external_research(organization="lean fro", offset=page["next_offset"])
        assert second["results"] == core[2:]
        assert second["next_offset"] is None
        fetch.side_effect = [directory, receipt]
        result = server.get_research_evidence(record["slug"])
        assert result["receipt"] == receipt
        for field in ("revision", "upstream_url", "source_sha256", "authors", "declarations", "scope"):
            fetch.side_effect = [directory, {**receipt, field: "mismatch"}]
            assert "error" in server.get_research_evidence(record["slug"])


def test_exact_primary_declarations_and_axioms():
    search = server.search_external_research
    name = "LeanProofs.ProofTheory.MembershipG3.consistency"
    assert [row["slug"] for row in search(declaration=name, axiom="none")["results"]] == ["g3-consistency"]
    assert search(declaration=name.lower())["total"] == 0
    assert search(declaration=name, axiom="propext")["total"] == 0
    assert search(axiom="none", proof_scope="related")["total"] == 0
    assert search(axiom="Classical.choice", proof_scope="external_checked")["total"] > 0


def test_conference_doi_and_scope():
    page = server.search_external_research(query="https://doi.org/10.4230/lipics.socg.2025.2")
    assert page["total"] == 1
    item = page["results"][0]
    assert item["kind"] == "Conference paper"
    assert item["verification"]["status"] == "not_checked"
    assert "receipt" not in server.get_research_evidence(item["slug"])
