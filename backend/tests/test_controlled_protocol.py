"""Offline checks for the experiment design, no model calls."""

import importlib.util
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import controlled_comparison as experiment


def test_suites_are_frozen_valid_and_disjoint():
    for index in experiment.TASK_INDEXES:
        for seed in experiment.SEEDS:
            b = experiment.block(index, seed)
            assert b == experiment.block(index, seed)
            assert len(b["train"]) == 51 and len(b["holdout"]) == 30
            train = {r["input"] for r in b["train"]}
            held = {r["input"] for r in b["holdout"]}
            assert len(train) == 51 and len(held) == 30 and train.isdisjoint(held)
            assert sum("expected" in r for r in b["train"]) == 1
            assert all("expected" not in r for r in b["holdout"])
        assert experiment.block(index, 42)["train"] != experiment.block(index, 73)["train"]


def test_crossed_assignments_and_common_budget():
    assert experiment.GROUPS["QQ"][0] == experiment.GROUPS["QD"][0] == "qwen"
    assert experiment.GROUPS["DD"][0] == experiment.GROUPS["DQ"][0] == "deepseek"
    for model in experiment.MODELS:
        agent = experiment.Controlled(model)
        assert agent.output_budget == 24000
    assert experiment.Controlled("qwen").request_options("qwen3.8-flash") == {"enable_thinking": False}
    assert experiment.Controlled("deepseek").request_options("deepseek-flash") == {
        "thinking": {"type": "disabled"}
    }
