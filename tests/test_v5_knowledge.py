"""Unit & integration tests for Stage 1 (`v5.0` — `BanglaTau-Knowledge`: `C9` Policy-RAG & `civic_gov`)."""

from __future__ import annotations

import pytest
from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError
from banglatau.domains import load_domain
from banglatau.kb import PolicyKBIndex, build_c9_rag_policy_prompt, load_kb_dir, make_kb_tools
from banglatau.oracle import run_oracle
from banglatau.paths import repo_root
from banglatau.runner import make_agent, make_simulator, run_episode
from banglatau.scoring import Episode, ToolCall, score_episode
from banglatau.tasksets import verify_taskset


def test_civic_gov_kb_count_and_bm25_banglish_retrieval() -> None:
    kb_dir = repo_root() / "domains" / "civic_gov" / "kb"
    docs = load_kb_dir(kb_dir)
    assert len(docs) == 40

    idx = PolicyKBIndex(docs)
    # Banglish query "student songshodhon moukuf" should retrieve NS-CIR-2026-04 via Bangla annex & synonyms
    hits = idx.search("student songshodhon moukuf", lang="bn", top_k=3)
    assert hits
    assert hits[0]["doc_id"] == "NS-CIR-2026-04"
    assert idx.superseded_by("NS-CIR-2024-02") == ["NS-CIR-2026-04"]

    # Effective circulars on 2026-11-28 exclude superseded 2024 circulars
    eff_ids = {c["doc_id"] for c in idx.list_effective("2026-11-28")}
    assert "NS-CIR-2026-04" in eff_ids
    assert "NS-CIR-2026-15" in eff_ids
    assert "NS-CIR-2024-02" not in eff_ids
    assert "NS-CIR-2024-09" not in eff_ids

    tools = make_kb_tools(idx)
    res_search = tools["search_policy_kb"].fn({}, tools["search_policy_kb"].args_model(query="trade license jormana weekend"))
    assert any(h["doc_id"] == "NS-CIR-2026-15" for h in res_search["hits"])

    full_doc = tools["get_policy_doc"].fn({}, tools["get_policy_doc"].args_model(doc_id="NS-CIR-2026-04"))
    assert full_doc["supersedes"] == ["NS-CIR-2024-02"]
    assert any(c["is_annex_bn_only"] for c in full_doc["clauses"])

    eff_tool = tools["list_effective_circulars"].fn({}, tools["list_effective_circulars"].args_model(as_of_date="2026-11-28"))
    assert eff_tool["count"] == 38


def test_c9_grounding_scoring_citations_and_stale_violation() -> None:
    dom = load_domain("civic_gov")
    c9_tasks = [t for t in dom.tasks if t.required_clause_ids]
    assert len(c9_tasks) == 20
    task = c9_tasks[0]

    # 1. MockAgent offline C9 episode passes with 1.0 reward, 1.0 precision/recall, and 0 stale violations
    cond = get_condition("C9")
    prompt = build_c9_rag_policy_prompt("civic_gov", task.as_of_date)
    assert "NOT pre-loaded" in prompt
    assert "get_policy_doc" in dom.tools_for_condition("rag")

    ep_ok = run_episode(
        task,
        dom,
        make_agent("mock/perfect", dom, cond),
        make_simulator("mock/user"),
        cond,
    )
    sc_ok = score_episode(task, ep_ok)
    assert sc_ok.reward == 1
    assert sc_ok.detail["c9_grounding"]["citations_ok"] is True
    assert sc_ok.detail["c9_grounding"]["stale_policy_violation"] is False
    assert sc_ok.detail["c9_grounding"]["retrieval_recall"] == 1.0

    # 2. Citing a superseded clause triggers stale_policy_violation -> reward 0
    bad_stale = task.stale_clause_ids[0]
    ep_stale = Episode(
        task=task,
        transcript=[{"role": "assistant", "content": f"0 BDT per {task.required_clause_ids[0]} and {bad_stale}"}],
        tool_calls=[ToolCall(name="get_policy_doc", args={"doc_id": task.required_doc_ids[0]}, result={}), *ep_ok.tool_calls],
        final_db=ep_ok.final_db,
        expected_script=ep_ok.expected_script,
    )
    sc_stale = score_episode(task, ep_stale)
    assert sc_stale.reward == 0
    assert sc_stale.detail["c9_grounding"]["stale_policy_violation"] is True


def test_v5_knowledge_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v5.0-knowledge")
    assert res["ok"] is True, res["errors"]
    assert res["total_tasks"] == 92

    # Verify total KB circulars >= 180 across the 7 domains
    total_kb = sum(
        len(load_kb_dir(repo_root() / "domains" / d / "kb"))
        for d in ("mfs", "fcommerce", "bank", "telecom", "logistics", "utility", "civic_gov")
    )
    assert total_kb >= 180

    oracle_results = run_oracle("civic_gov")
    assert len(oracle_results) == 50
    assert all(r.ok for r in oracle_results)

    with pytest.raises(ToolError):
        idx = PolicyKBIndex(load_kb_dir(repo_root() / "domains" / "civic_gov" / "kb"))
        idx.get_doc("NONEXISTENT-DOC")
