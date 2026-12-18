"""No live model or container calls. Keep all generated jobs under pytest's tmp_path."""
from collections import Counter
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from algocheck import main, pipeline, store
from algocheck.fixtures import fixture_problem
from algocheck.models import Diagnosis, RunRequest, TestPlan as Plan


@pytest.fixture()
def workbench(tmp_path, monkeypatch):
    calls = Counter()
    fail = set()

    def step(name):
        calls[name] += 1
        if (name, calls[name]) in fail:
            raise RuntimeError("模拟调用中止")

    class LocalAgents:
        def __init__(self, *args, **kwargs):
            self.usage = {"calls": 0}

        def solve(self, p, reference=False):
            step("reference" if reference else "candidate")
            return SimpleNamespace(code="correct" if reference else "wrong")

        def plan(self, p):
            step("plan")
            return Plan(categories=["边界"], rationale="边界")

        def self_review(self, p, code):
            step("review")
            return SimpleNamespace(code="correct")

        def diagnose(self, p, candidate, reference, evidence):
            step("diagnosis")
            return Diagnosis(target="candidate", summary=candidate, evidence=evidence["input"])

        def repair(self, p, old, diagnosis, evidence, reference):
            step("repair")
            assert diagnosis.summary == old
            return SimpleNamespace(code=old + "1" if old == "wrong" else "correct")

    class LocalExecutor:
        def __init__(self, trusted):
            assert not trusted
            self.calls = 0

        def run(self, code, inputs):
            step("run")
            self.calls += len(inputs)
            return [{"status": "ok", "stdout": "4" if code == "correct" else "3",
                     "stderr": ""} for _ in inputs]

    monkeypatch.setattr(pipeline, "Agents", LocalAgents)
    monkeypatch.setattr(pipeline, "Executor", LocalExecutor)
    monkeypatch.setattr(store, "DATA", tmp_path)
    monkeypatch.setattr(main, "jobs", {})
    monkeypatch.setattr(main, "occupied", lambda: False)
    monkeypatch.setattr(main, "configured", lambda: True)
    monkeypatch.setattr(main, "docker_status", lambda: {"ready": True})
    monkeypatch.setattr(main, "pool", SimpleNamespace(submit=lambda f, *args: f(*args)))
    client = TestClient(main.app)

    def start(strategy="dual"):
        req = RunRequest(draft_id="fixture", problem=fixture_problem("pairs"),
                         strategy=strategy, relation_profile="off", test_count=10)
        draft = dict(provider="live", problem=req.problem.model_dump(), draft_usage=None,
                     mode="generate", preset="pairs")
        job_id = main.submit_job(req, draft)["id"]
        return main.jobs[job_id].snapshot()

    def resume(old):
        path = f"/api/jobs/{old['id']}"
        response = client.post(path + "/resume")
        assert response.status_code == 200, response.text
        assert client.get(path).json() == old
        new = client.get("/api/jobs/" + response.json()["id"]).json()
        assert new["id"] != old["id"] and new["resumed_from"] == old["id"]
        assert new["request"] == old["request"]
        return new

    return calls, fail, start, resume, client


@pytest.mark.parametrize("failed", ["candidate", "reference", "plan", "diagnosis"])
def test_skip_successful_steps(workbench, failed):
    calls, fail, start, resume, client = workbench
    fail.add((failed, 1))
    old = start()
    assert old["status"] == "error"
    new = resume(old)
    assert new["status"] == "passed"
    for step in ("candidate", "reference", "plan", "diagnosis"):
        assert calls[step] == 1 + (step == failed) + (step == "diagnosis")
    assert client.post(f"/api/jobs/{new['id']}/resume").status_code == 409


def test_resume_second_repair_without_resetting_rounds(workbench):
    calls, fail, start, resume, _ = workbench
    fail.update({("repair", 2), ("repair", 3)})
    old = start("shrink")
    assert old["status"] == "error" and len(old["repairs"]) == 1
    retry = resume(old)
    assert retry["status"] == "error"
    new = resume(retry)
    assert calls["diagnosis"] == 2 and calls["repair"] == 4
    assert new["status"] == "passed" and new["metrics"]["repair_rounds"] == 2
    assert new["resumed_rounds"] == 1 and new["original_candidate"] == "wrong"
    assert new["repairs"][0] == old["repairs"][0]
    assert len([r for r in new["tests"] if r["round"] == 0]) == new["metrics"]["initial_total"]
    assert any(r["category"] == "历史反例" and r["round"] == 2 for r in new["tests"])
    assert len({(r["round"], r["input"]) for r in new["tests"]}) == len(new["tests"])


def test_interrupted_review_and_busy_guard(workbench, monkeypatch):
    calls, fail, start, resume, client = workbench
    fail.add(("run", 1))
    failed = start("single")
    job = main.jobs[failed["id"]]
    job.update(status="interrupted")
    old = job.snapshot()
    monkeypatch.setattr(main, "occupied", lambda: True)
    assert client.post(f"/api/jobs/{job.id}/resume").status_code == 409
    monkeypatch.setattr(main, "occupied", lambda: False)
    new = resume(old)
    assert new["status"] == "passed" and calls["review"] == 1 and not new["repairs"]
    assert new["original_candidate"] == "wrong" and new["candidate"] == "correct"


def test_interruption_during_last_regression_keeps_two_repairs(workbench):
    calls, fail, start, resume, _ = workbench
    # Each round has 11 cases, two batches per program. Interrupt the third round.
    fail.add(("run", 9))
    old = start()
    assert old["status"] == "error" and len(old["repairs"]) == 2
    new = resume(old)
    assert new["status"] == "passed" and new["repairs"] == old["repairs"]
    assert calls["diagnosis"] == calls["repair"] == 2
    assert new["metrics"]["executions"] == 2 * (11 + 30)


def test_only_live_failures_can_be_resumed(workbench):
    _, _, _, _, client = workbench
    main.jobs["demo"] = store.Job("demo", {"provider": "demo", "status": "error"})
    assert client.post("/api/jobs/demo/resume").status_code == 422
    assert client.post("/api/jobs/missing/resume").status_code == 404
