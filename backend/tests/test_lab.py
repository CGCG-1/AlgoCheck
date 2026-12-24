from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from algocheck import experiments, store
from algocheck.cases import generate, parse, size
from algocheck.executor import Executor
from algocheck.fixtures import FIXTURES, fixture_problem
from algocheck.metamorphic import evaluate, plan_relations, run_relations
from algocheck.models import RunRequest
from algocheck.pipeline import run_pipeline


@pytest.mark.parametrize("key", FIXTURES)
def test_profiles_respect_bounds_and_correct_implementations(key):
    p = fixture_problem(key)
    cases = generate(p, 42, 20)
    plan = plan_relations(key, p, cases)
    assert len({x["name"] for x in plan}) == 3
    assert plan == plan_relations(key, p, cases)
    seen = set()
    f = FIXTURES[key]
    rows = run_relations(plan, Executor(True), f["good"], f["ref"], 0, seen)
    assert all(r["passed"] for r in rows)
    assert all(size(parse(p, x)) <= 32 for x in seen)
    assert all(x["input"] in seen and x["source"] in seen and x["input"] != x["source"] for x in plan)


def test_narrow_constraints_and_huge_answers():
    p = fixture_problem("pairs").model_copy(update={"min_n": 32, "max_n": 32, "max_value": -10})
    assert not plan_relations("pairs", p, generate(p, 42, 10))
    item = plan_relations("pairs", fixture_problem("pairs"), [])[0]
    out = {"status": "ok", "stdout": "9" * 5000}
    result = evaluate([item], {x: dict(candidate=out, reference=out) for x in [item["source"], item["input"]]})
    assert result[0]["failure_kind"] == "relation_output_limit"


def test_joint_failure_and_holdout(tmp_path):
    req = RunRequest(draft_id="demo", problem=fixture_problem("pairs"), shared_fault=True,
                     test_count=10, strategy="dual")
    job = store.Job("test", {}, tmp_path)
    run_pipeline(job, req, {"provider": "demo", "preset": "pairs"})
    d = job.snapshot()
    assert d["status"] == "passed"
    assert all(r["passed"] for r in d["tests"] if r["phase"] == "验证")
    assert [r["target"] for r in d["repairs"]] == ["candidate", "reference"]
    evidence = d["repairs"][0]["evidence"]
    assert evidence["relation"]["violations"] == ["candidate", "reference"]
    assert d["metrics"]["relation_initial_failed"] > 0 and not d["metrics"]["relation_final_failed"]
    fresh = {r["input"] for r in d["tests"] if r["phase"] == "独立复检"}
    for r in d["tests"]:
        if "relation" in r:
            assert {r["input"], r["relation"]["source"]}.isdisjoint(fresh)


def test_unique_demo_rechecks_reversed_window_after_repair(tmp_path):
    req = RunRequest(draft_id="demo", problem=fixture_problem("unique"), inject_fault=True,
                     test_count=10, strategy="dual")
    job = store.Job("test", {}, tmp_path)
    run_pipeline(job, req, {"provider": "demo", "preset": "unique"})
    d = job.snapshot()
    assert d["status"] == "passed"
    rows = [r for r in d["tests"] if r.get("relation", {}).get("source") == "aab\n"
            and r["input"] == "baa\n" and r["relation"]["name"] == "反转顺序"]
    assert [r["round"] for r in rows] == [0, 1]
    assert [r["passed"] for r in rows] == [False, True]
    assert [r["relation"]["violations"] for r in rows] == [["candidate"], []]
    for r, original in zip(rows, ["3", "2"], strict=True):
        assert r["relation"]["before"]["candidate"]["stdout"].strip() == original
        assert r["candidate"]["stdout"].strip() == "2"


def test_experiment_api_and_controls(tmp_path, monkeypatch):
    monkeypatch.setattr(experiments, "FOLDER", tmp_path)
    app = FastAPI()
    with ThreadPoolExecutor(1) as pool:
        occupied = experiments.install_experiments(app, pool, Lock(), {})
        client = TestClient(app)
        url = "/api/experiments"
        assert client.post(url, json={"tasks": ["shared", "shared"]}).status_code == 422
        req = {"tasks": ["shared"], "count": 10}
        eid = client.post(url, json=req).json()["id"]
        assert occupied() and client.post(url, json=req).status_code == 409
    assert not occupied()
    path = f"{url}/{eid}"
    data = client.get(path).json()
    assert [s["hits"] for s in data["summary"]] == [0, 0, 1]
    assert not any(s["false_alarms"] for s in data["summary"])
    assert data["summary"][1]["inputs"] == data["summary"][2]["inputs"]
    assert client.get(path + "/export?fmt=json").json() == data
    assert len(client.get(path + "/export").content.decode("utf-8-sig").splitlines()) == 3
    assert store.load_history(tmp_path)[eid].snapshot() == data
