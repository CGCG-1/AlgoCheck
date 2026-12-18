from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from algocheck import main, pipeline, store
from algocheck.cases import generate, parse
from algocheck.executor import failure_kind
from algocheck.fixtures import fixture_problem
from algocheck.models import RunRequest


@pytest.mark.parametrize("role", ["candidate", "reference"])
def test_execution_failure_routes_to_broken_program(role):
    row = {"candidate": {"status": "ok"}, "reference": {"status": "ok"}, "failure_kind": "disagreement"}
    assert pipeline.execution_diagnosis(row) is None
    row[role] = {"status": "runtime_error", "stderr": "IndexError"}
    row["failure_kind"] = role + "_runtime_error"
    diagnosis = pipeline.execution_diagnosis(row)
    assert diagnosis.target == role and diagnosis.evidence == "IndexError"
    row["candidate"] = row["reference"] = row[role]
    assert pipeline.execution_diagnosis(row) is None


def test_diagnostic_evidence_keeps_primary_and_prioritizes_sample():
    primary = {"input": "A", "candidate": {}, "reference": {}}
    failures = [dict(primary, input=s) for s in ["A", "DD", "B", "B", "CCC"]]
    failures[-1]["expected"] = "1"
    evidence = pipeline.diagnostic_evidence(primary, failures)
    assert [r["input"] for r in evidence["other_failures"]] == ["CCC", "B"]
    assert "other_failures" not in primary
    assert pipeline.diagnostic_evidence(primary, [primary]) == primary


def test_windows_transient_file_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path)
    job = store.Job("busy-file", {})
    replace = type(tmp_path).replace
    def transient(path, target):
        if not getattr(transient, "retried", False):
            transient.retried = True
            raise PermissionError("sharing violation")
        return replace(path, target)
    monkeypatch.setattr(type(tmp_path), "replace", transient)
    job.event("tester", "running", "checking")
    assert store.load_history()[job.id].snapshot()["events"][0]["message"] == "checking"


def test_valid_targeted_inputs_and_fresh_holdout():
    p = fixture_problem("pairs")
    raw = "3 6\n8 -4 2\n"
    original = generate(p, 42, 20, targeted=[parse(p, raw), {"a": [9999], "k": 8}])
    assert any(r["input"] == raw and r["category"] == "定向测试" for r in original)
    assert all(9999 not in r["case"]["a"] for r in original)
    prior = {r["input"] for r in generate(p, 52, 30, holdout=True)}
    fresh = generate(p, 52, 30, holdout=True, exclude=prior)
    assert len(fresh) == 30 and prior.isdisjoint(r["input"] for r in fresh)


def test_distinguish_invalid_output_from_real_disagreement():
    def ok(x):
        return {"status": "ok", "stdout": x}
    assert failure_kind(ok("bad"), ok("bad")) == "candidate_invalid_output"
    assert failure_kind(ok("2"), ok("2"), "3") == "sample_conflict"
    assert failure_kind(ok("2"), ok("1")) == "disagreement"


def test_mode_and_sample_guards(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    client = TestClient(main.app)
    d = client.post("/api/drafts", json={"mode": "generate"}).json()
    r = client.post("/api/jobs", json={"draft_id": d["id"], "problem": d["problem"], "candidate": "print(1)"})
    assert r.status_code == 422 and "自动出题" in r.json()["detail"]
    d["problem"]["examples"].append({**d["problem"]["examples"][0], "output": "999"})
    monkeypatch.setattr(main, "read_draft", lambda _: {**d, "provider":"live"})
    monkeypatch.setattr(main, "configured", lambda: True)
    monkeypatch.setattr(main, "docker_status", lambda: {"ready":True})
    r = client.post("/api/jobs", json={"draft_id": d["id"], "problem": d["problem"]})
    assert r.status_code == 422 and "期望答案" in r.json()["detail"]


@pytest.mark.parametrize("scenario", ["holdout_only", "sample_after_repair", "inspect_only"])
def test_pipeline_keeps_evidence_attached_to_correct_stage(tmp_path, monkeypatch, scenario):
    monkeypatch.setattr(store, "DATA", tmp_path)
    p = fixture_problem("pairs")
    if scenario == "sample_after_repair":
        p.examples[0].output = "999"
    seen = set()
    class Runner:
        calls = 0
        def __init__(self, **kwargs):
            pass
        def run(self, code, inputs):
            # Scripted outcomes isolate stage selection from OS startup costs.
            rows = []
            for raw in inputs:
                self.calls += 1
                if job.data["stage"] == "独立复检":
                    assert raw not in seen
                    fail = scenario == "holdout_only"
                else:
                    seen.add(raw)
                    fail = scenario != "holdout_only" and job.data.get("round", 0) == 0
                value = 3 if fail and code == "original" else 4
                rows.append({"status":"ok", "stdout":str(value), "stderr":""})
            return rows
    monkeypatch.setattr(pipeline, "Executor", Runner)
    def answer(*args, **kwargs):
        return SimpleNamespace(code="new")
    from algocheck.models import Diagnosis, TestPlan
    monkeypatch.setattr(pipeline.Agents, "solve", answer)
    monkeypatch.setattr(pipeline.Agents, "repair", answer)
    monkeypatch.setattr(pipeline.Agents, "plan", lambda *_: TestPlan(categories=["边界"], rationale="test"))
    monkeypatch.setattr(pipeline.Agents, "diagnose", lambda *args: Diagnosis(
        target="spec" if args[-1].get("expected") else "candidate", summary="test", evidence="test"))
    job = store.Job("run", {})
    req = RunRequest(problem=p, draft_id="test", candidate="original", test_count=10, auto_repair=scenario!="inspect_only")
    pipeline.run_pipeline(job, req, {"provider":"live", "preset":"pairs"})
    d = job.snapshot()
    assert d["status"] == "needs_review", d.get("error")
    if scenario == "holdout_only":
        assert d["current_failure"]["phase"] == "独立复检"
    elif scenario == "sample_after_repair":
        assert d["current_failure"]["expected"] == "999"
        assert d["minimal_failure"] is None and d["diagnosis"]["target"] == "spec"
        assert d["repairs"][0]["evidence"]["category"] == "缩减反例"
    else:
        assert d["shrinks"] and d["diagnosis"] and not d["repairs"]
