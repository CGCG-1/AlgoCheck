import json
from pathlib import Path
import pytest
from algocheck.cases import generate, mutations, parse, render, score, valid
from algocheck.executor import Executor, mismatch
from algocheck.fixtures import FIXTURES, fixture_problem
from algocheck.models import RunRequest
from algocheck.pipeline import run_pipeline
from algocheck.store import Job


@pytest.mark.parametrize("preset", list(FIXTURES))
def test_generators_and_shrink_candidates_preserve_contract(preset):
    p = fixture_problem(preset)
    cases = generate(p, 42, 60)
    assert cases == generate(p, 42, 60)
    assert len(cases) >= 30
    for row in cases:
        assert valid(p, row["case"])
        assert render(p, parse(p, row["input"])) == row["input"]
        for smaller in mutations(p, row["case"]):
            assert valid(p, smaller)
            assert score(smaller) < score(row["case"])


@pytest.mark.parametrize("preset", list(FIXTURES))
def test_known_faults_are_found_by_real_execution(preset):
    f, p = FIXTURES[preset], fixture_problem(preset)
    runner = Executor(trusted=True)
    inputs = [r["input"] for r in generate(p, 42, 25)]
    good = runner.run(f["good"], inputs)
    bad = runner.run(f["bad"], inputs)
    ref = runner.run(f["ref"], inputs)
    assert all(not mismatch(a, b) for a, b in zip(good, ref))
    assert any(mismatch(a, b) for a, b in zip(bad, ref))
    assert all(r["status"] == "ok" for r in good + ref)


def test_local_executor_rejects_even_small_changes_to_trusted_code():
    with pytest.raises(ValueError, match="审核程序"):
        Executor(trusted=True).run(FIXTURES["pairs"]["good"] + "\n", ["1 0\n0\n"])


def test_sample_expected_is_checked_even_if_both_programs_agree():
    result = {"status": "ok", "stdout": "3\n"}
    assert not mismatch(result, result)
    assert mismatch(result, result, expected="4")
    bad_output = {"status": "ok", "stdout": "not an integer"}
    assert mismatch(bad_output, bad_output)
    assert not mismatch({"status":"ok", "stdout":"+003\n"}, result)


def test_end_to_end_fault_shrink_repair_and_holdout(tmp_path, monkeypatch):
    import algocheck.store as store
    monkeypatch.setattr(store, "DATA", tmp_path)
    p = fixture_problem("pairs")
    req = RunRequest(draft_id="test", problem=p, inject_fault=True, test_count=20)
    job = Job("test-integration", {"provider": "demo", "mode": "diagnose", "title": p.title})
    run_pipeline(job, req, {"provider": "demo", "preset": "pairs"})
    d = job.snapshot()
    assert d["status"] == "passed", d
    assert d["metrics"]["initial_passed"] < d["metrics"]["initial_total"]
    assert d["metrics"]["holdout_total"] > 0
    assert d["metrics"]["holdout_passed"] == d["metrics"]["holdout_total"]
    assert d["shrinks"][-1]["size"] < d["shrinks"][0]["size"]
    assert d["original_candidate"] == FIXTURES["pairs"]["bad"]
    assert d["candidate"] == FIXTURES["pairs"]["good"]
    known = {r["input"] for r in d["tests"] if r["phase"] != "独立复检"}
    assert not known.intersection(r["input"] for r in d["tests"] if r["phase"] == "独立复检")
    loaded = json.loads((tmp_path / "test-integration.json").read_text(encoding="utf-8"))
    assert loaded["status"] == "passed"


def test_no_auto_repair_keeps_failure(tmp_path, monkeypatch):
    import algocheck.store as store
    monkeypatch.setattr(store, "DATA", tmp_path)
    p = fixture_problem("subarray")
    req = RunRequest(draft_id="test", problem=p, inject_fault=True, auto_repair=False, test_count=10)
    job = Job("test-stop", {})
    run_pipeline(job, req, {"provider": "demo", "preset": "subarray"})
    d = job.snapshot()
    assert d["status"] == "needs_review"
    assert not d["repairs"]
    assert d["candidate"] == d["original_candidate"]
