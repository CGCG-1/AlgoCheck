from types import SimpleNamespace

import pytest

from algocheck import metamorphic, performance, pipeline, store
from algocheck.cases import generate, parse
from algocheck.fixtures import fixture_problem
from algocheck.models import Problem, RunRequest, TestPlan as Plan


def segments():
    return Problem(title="双区间", input_kind="array_k", min_n=3, k_min=1,
                   statement="恰选两段非空连续区间，每段长度不超过 K，中间至少留一个未选元素，求最大和。",
                   examples=[dict(input="6 2\n1 -2 3 4 -1 2\n", output="9"),
                             dict(input="3 1\n-5 -2 -3\n", output="-8")])


@pytest.mark.parametrize("profile", ["pairs", "subarray", "unique", "segments"])
def test_tester_recommendation_is_checked(profile):
    p = segments() if profile == "segments" else fixture_problem(profile)
    rows, check = metamorphic.checked_relations("auto", p, generate(p, 42, 50), {"relation_template": profile})
    assert check["enabled"] and check["source"] == "tester"
    assert check["samples_checked"] == len(p.examples)
    assert len(rows) == check["pairs_checked"] == (4 if profile == "segments" else 6)
    if profile == "segments":
        assert set(check["rules"]) == {"反转顺序", "正倍缩放"}
        for row in rows:
            assert parse(p, row["source"])["k"] == row["case"]["k"]


@pytest.mark.parametrize("problem", ["different_semantics", "sample_error", "invalid_n", "invalid_k",
                                     "wrong_kind", "undecided", "no_template", "large_sample",
                                     "wrong_rule", "no_valid_pair", "manual_mismatch"])
def test_template_rejection(problem, monkeypatch):
    p, plan, profile = segments(), {"relation_template": "segments"}, "auto"
    if problem == "different_semantics":
        p.statement += "两段总长度恰好为 K。"
    if problem == "sample_error":
        p.examples[1].output = "0"
    if problem == "invalid_n":
        p.min_n = 1
    if problem == "invalid_k":
        p.k_min = 0
    if problem == "wrong_kind":
        p = fixture_problem("unique")
    if problem == "undecided":
        plan["relation_template"] = "off"
    if problem == "no_template":
        plan = {}
    if problem == "large_sample":
        p.examples[0].input = "33 1\n" + "0 " * 33
        p.examples[0].output = "0"
    if problem == "no_valid_pair":
        p.min_value = p.max_value = 0
        p.examples[0].input = p.examples[1].input = "3 1\n0 0 0\n"
        p.examples[0].output = p.examples[1].output = "0"
    if problem == "wrong_rule":
        def bad_rule(profile, p, c):
            yield "整体平移", "任意长度平移不改变和", {**c, "a": [x + 1 for x in c["a"]]}, 1, 0, 0
        monkeypatch.setattr(metamorphic, "variants", bad_rule)
    if problem == "manual_mismatch":
        profile = "pairs"
    rows, check = metamorphic.checked_relations(profile, p, generate(p, 42, 20), plan)
    assert not rows and not check["enabled"] and check["message"]


@pytest.mark.parametrize("requested,fail_holdout", [(True, False), (False, False), (True, True)])
def test_performance_does_not_change_correctness(requested, fail_holdout, tmp_path, monkeypatch):
    p = segments()
    job = store.Job("check", {}, folder=tmp_path)

    class Runner:
        calls = 0

        def __init__(self, **kwargs):
            pass

        def run(self, code, inputs):
            self.calls += len(inputs)
            extra = int(fail_holdout and code == "solver" and job.data["stage"] == "独立复检")
            return [dict(status="ok", stdout=str(extra + metamorphic.enumerate_answer("segments", parse(p, raw))))
                    for raw in inputs]

    monkeypatch.setattr(pipeline, "Executor", Runner)
    monkeypatch.setattr(pipeline.Agents, "solve",
                        lambda *args, reference=False: SimpleNamespace(code="reference" if reference else "solver"))
    monkeypatch.setattr(pipeline.Agents, "plan", lambda *_: Plan(
        categories=["边界"], rationale="检查负数", relation_template="segments"))
    calls = []

    def benchmark(problem, code, seed):
        calls.append((problem, code, seed))
        return dict(status="failed", rows=[], executions=1)

    monkeypatch.setattr(performance, "benchmark", benchmark)
    req = RunRequest(draft_id="trial", problem=p, performance=requested, test_count=15)
    pipeline.run_pipeline(job, req, {"provider": "live", "preset": "pairs"})
    d = job.snapshot()
    assert d["status"] == ("needs_review" if fail_holdout else "passed")
    assert d["relation_check"]["enabled"] and d["metrics"]["relation_total"] == 4
    if requested and not fail_holdout:
        assert d["metrics"]["performance"]["status"] == "failed"
        assert calls == [(p, "solver", req.seed)]
    else:
        assert not calls and "performance" not in d["metrics"]
