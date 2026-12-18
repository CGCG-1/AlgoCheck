"""Pre-registered paired end-to-end model comparison. --live consumes model quota."""

import argparse
import concurrent.futures
import copy
import csv
import hashlib
import json
import os
import random
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from algocheck.agents import Agents, CODE_RULES
from algocheck.cases import generate, parse, render
from algocheck.executor import Executor, docker_status, failure_kind
from algocheck.models import CodeArtifact, Problem
from algocheck.pipeline import diagnostic_evidence, execution_diagnosis
from algocheck.store import Job, now
from ecnu_hard import tasks, answer

GROUPS = {
    "QQ": ("qwen", "qwen"),
    "DD": ("deepseek", "deepseek"),
    "QD": ("qwen", "deepseek"),
    "DQ": ("deepseek", "qwen"),
    "EE": ("school", "school"),
    "MM": ("ecnu_max", "ecnu_max"),
}
MODELS = {
    "qwen": "qwen3.8-flash",
    "deepseek": "deepseek-flash",
    "school": "ecnu-plus",
    "ecnu_max": "ecnu-max",
}
BUDGET = 24000
SEEDS = [42, 73]
TASK_INDEXES = [3, 1, 0]


def dump(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def problem(index):
    name, desc, lo, hi, raw, cost = tasks[index]
    p = dict(
        title=name,
        target_complexity=cost,
        min_n=1,
        examples=[dict(input=raw, output=str(answer(name, raw)))],
    )
    if index == 3:
        p.update(input_kind="string", max_n=500, alphabet="abc")
        fmt = "输入一行仅含 abc 的字符串，长度 1 至 500。"
    else:
        p.update(input_kind="array_k", max_n=10000, min_value=-3, max_value=3, k_min=lo, k_max=hi)
        fmt = f"输入第一行 n K，第二行恰好 n 个整数。1≤n≤10000，-3≤a[i]≤3，{lo}≤K≤{hi}。"
    p["statement"] = desc + fmt + "输出一个整数。"
    return Problem.model_validate(p)


def block(index, seed):
    p = problem(index)
    bounded = p.model_copy(update={"max_n": 14 if index == 3 else 32})
    sample_inputs = {render(p, parse(p, e.input)) for e in p.examples}
    train = generate(bounded, seed, 50, exclude=sample_inputs)
    for e in p.examples:
        train.append(
            dict(
                case=parse(p, e.input),
                input=render(p, parse(p, e.input)),
                category="样例",
                expected=e.output,
            )
        )
    held = generate(bounded, seed ^ 0x5A17C9, 30, holdout=True, exclude={r["input"] for r in train})
    assert len(train) == 51 and len(held) == 30
    assert len({r["input"] for r in train + held}) == 81
    return dict(
        id=f"t{index}-s{seed}", index=index, seed=seed, problem=p.model_dump(), train=train, holdout=held
    )


class Controlled(Agents):
    retry_ecnu_json = False

    def __init__(self, profile, event=lambda *a: None):
        super().__init__(event, profile=profile, output_budget=BUDGET)
        self.calls = []

    def request_options(self, model):
        if model == "qwen3.8-flash":
            return {"enable_thinking": False}
        if model == "deepseek-flash":
            return {"thinking": {"type": "disabled"}}
        return {}

    def ask(self, role, instruction, payload, schema, model_role=None):
        before = self.usage.copy()
        start = now()
        try:
            return super().ask(role, instruction, payload, schema, model_role=model_role)
        finally:
            self.calls.append(
                dict(
                    role=role,
                    model=MODELS[self.profile],
                    started=start,
                    finished=now(),
                    prompt_hash=sha([instruction, payload, schema.model_json_schema()]),
                    usage={k: self.usage[k] - before[k] for k in before},
                )
            )


def make_manifest():
    return dict(
        version=1,
        created=now(),
        models=MODELS,
        groups=GROUPS,
        seeds=SEEDS,
        code_schema=CodeArtifact.model_json_schema(),
        code_rules_hash=sha(CODE_RULES),
        budget=BUDGET,
        temperature=0.2,
        format_attempts=2,
        max_repairs=2,
        network_timeout=180,
        thinking={
            "qwen": "disabled",
            "deepseek": "disabled",
            "school": "not exposed",
            "ecnu_max": "not exposed",
        },
        execution=dict(image="python:3.13-slim", memory="256m", cpu=1, case_timeout=1.5),
        blocks=[block(i, s) for i in TASK_INDEXES for s in SEEDS],
        protocol="Fresh candidate and reference generation per model/block, paired across groups. Fixed suites. No oracle feedback. No shrink or new tests. Holdout runs only after repair ends.",
    )


def generation(folder, b, profile, reference):
    role = "reference" if reference else "solver"
    path = folder / "generations" / f'{b["id"]}-{profile}-{role}.json'
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    model = Controlled(profile)
    d = dict(
        id=path.stem,
        block=b["id"],
        profile=profile,
        model=MODELS[profile],
        role=role,
        problem_hash=sha(b["problem"]),
        created=now(),
    )
    print("GENERATE", d["id"], flush=True)
    try:
        d["artifact"] = model.solve(Problem.model_validate(b["problem"]), reference).model_dump()
        d["code_hash"] = sha(d["artifact"]["code"])
        d["status"] = "complete"
    except RuntimeError as exc:
        d.update(status="error", error=str(exc))
    d.update(usage=model.usage, calls=model.calls, finished=now())
    dump(path, d)
    return d


def execute(code, rows):
    runner = Executor()
    out = []
    for i in range(0, len(rows), 10):
        out.extend(runner.run(code, [r["input"] for r in rows[i : i + 10]]))
    return out, runner.calls


def evaluate(folder, b, group, generated):
    path = folder / "jobs" / f'{b["id"]}-{group}.json'
    if path.exists() and json.loads(path.read_text(encoding="utf8"))["status"] not in (
        "queued",
        "running",
    ):
        return
    a, z = GROUPS[group]
    ca, ref = generated[(a, False)], generated[(z, True)]
    p = Problem.model_validate(b["problem"])
    job = Job(
        path.stem,
        dict(
            provider="live",
            mode="diagnose",
            preset="pairs",
            title=p.title,
            strategy="dual",
            draft_usage=None,
            model_profile=group,
            seed=b["seed"],
            problem=b["problem"],
            request=dict(
                candidate="", inject_fault=False, shared_fault=False, auto_repair=True, test_count=50
            ),
            experiment=folder.name,
            group=group,
            candidate_generation=ca["id"],
            reference_generation=ref["id"],
            model_roles=dict(solver=MODELS[a], reference=MODELS[z], critic=MODELS[z], repair=MODELS[z]),
            suite_hash=sha([b["train"], b["holdout"]]),
            plan=dict(categories=["冻结测试集"], rationale="各组相同输入，测试设计不调用模型"),
        ),
        folder / "jobs",
    )
    start = time.monotonic()
    initial = []
    model = Controlled(z, job.event)
    executions = 0
    budget_usage = copy.deepcopy(model.usage)
    rounds = 0
    current = []
    try:
        for g in (ca, ref):
            if g["status"] != "complete":
                raise RuntimeError(g.get("error", "generation failed"))
        codes = dict(candidate=ca["artifact"]["code"], reference=ref["artifact"]["code"])
        job.update(
            status="running",
            stage="本轮新生成",
            original_candidate=codes["candidate"],
            candidate=codes["candidate"],
            reference=codes["reference"],
            original_reference=codes["reference"],
        )
        job.event("solver", "complete", f"本轮新生成 {ca['model']} · {ca['id']}")
        job.event("reference", "complete", f"本轮新生成 {ref['model']} · {ref['id']}")
        for turn in range(3):
            rounds = turn
            job.update(stage="验证" if turn == 0 else "回归", round=turn)
            output = {}
            for role, code in codes.items():
                output[role], n = execute(code, b["train"])
                executions += n
            current = []
            for t, x, y in zip(b["train"], output["candidate"], output["reference"], strict=True):
                kind = failure_kind(x, y, t.get("expected"))
                current.append(
                    dict(
                        t,
                        candidate=x,
                        reference=y,
                        failure_kind=kind,
                        passed=kind is None,
                        round=turn,
                        phase="验证" if turn == 0 else "回归",
                    )
                )
            job.extend("tests", current)
            if turn == 0:
                initial = current
            fails = [r for r in current if not r["passed"]]
            job.event(
                "tester",
                "error" if fails else "complete",
                f"第 {turn} 轮 {len(current)-len(fails)}/{len(current)}",
            )
            job.update(current_failure=fails[0] if fails else None)
            if not fails or turn == 2:
                break
            first = next(
                (r for r in fails if execution_diagnosis(r)), min(fails, key=lambda r: len(r["input"]))
            )
            evidence = diagnostic_evidence(first, fails)
            diagnosis = execution_diagnosis(first) or model.diagnose(
                p, codes["candidate"], codes["reference"], evidence
            )
            job.update(diagnosis=diagnosis.model_dump(), failure=first)
            if diagnosis.target not in codes:
                job.event("critic", "error", "诊断未确定修复对象")
                break
            target = diagnosis.target
            before = codes[target]
            codes[target] = model.repair(
                p, before, diagnosis, evidence, reference=target == "reference"
            ).code
            import difflib

            job.append(
                "repairs",
                dict(
                    round=turn + 1,
                    target=target,
                    diagnosis=diagnosis.model_dump(),
                    evidence=evidence,
                    before=before,
                    after=codes[target],
                    diff="".join(
                        difflib.unified_diff(before.splitlines(True), codes[target].splitlines(True))
                    ),
                ),
            )
            job.update(candidate=codes["candidate"], reference=codes["reference"])
            job.event(
                "solver" if target == "candidate" else "reference",
                "complete",
                f"自动修复 {turn+1}，模型 {MODELS[z]}",
            )
        job.update(stage="独立复检")
        held_out = {}
        for role, code in codes.items():
            held_out[role], n = execute(code, b["holdout"])
            executions += n
        held = []
        for t, x, y in zip(b["holdout"], held_out["candidate"], held_out["reference"], strict=True):
            kind = failure_kind(x, y)
            held.append(
                dict(
                    t,
                    candidate=x,
                    reference=y,
                    failure_kind=kind,
                    passed=kind is None,
                    round=rounds,
                    phase="独立复检",
                )
            )
        job.extend("tests", held)

        # This independent audit is performed after all model calls have ended.
        def correct(row, role):
            result = row[role]
            return result["status"] == "ok" and result["stdout"].strip() == str(
                answer(p.title, row["input"])
            )

        job.update(
            oracle_audit=dict(
                initial_candidate=sum(correct(r, "candidate") for r in initial),
                initial_reference=sum(correct(r, "reference") for r in initial),
                final_candidate=sum(correct(r, "candidate") for r in current),
                final_reference=sum(correct(r, "reference") for r in current),
                holdout_candidate=sum(correct(r, "candidate") for r in held),
                holdout_reference=sum(correct(r, "reference") for r in held),
                initial_detected=any(not r["passed"] for r in initial),
                shared_wrong_passes=sum(
                    r["passed"] and not correct(r, "candidate") and not correct(r, "reference")
                    for r in current + held
                ),
            )
        )
        verified = all(correct(r, k) for r in current + held for k in ("candidate", "reference"))
        job.update(
            status="passed" if verified else "needs_review",
            verdict="独立复算全部正确" if verified else "当前测试仍有错误",
            stage="完成",
        )
    except RuntimeError as exc:
        job.update(status="error", stage="中止", error=str(exc))
    finally:
        d = job.snapshot()
        for gen in (ca, ref):
            for k, v in gen["usage"].items():
                budget_usage[k] += v
        for k, v in model.usage.items():
            budget_usage[k] += v
        held = [r for r in d["tests"] if r["phase"] == "独立复检"]
        job.update(
            metrics=dict(
                initial_passed=sum(r["passed"] for r in initial),
                initial_total=len(initial),
                final_passed=sum(r["passed"] for r in current),
                final_total=len(current),
                holdout_passed=sum(r["passed"] for r in held),
                holdout_total=len(held),
                repair_rounds=len(d["repairs"]),
                executions=executions,
                seconds=round(time.monotonic() - start, 2),
                llm=budget_usage,
            ),
            repair_usage=model.usage,
            repair_calls=model.calls,
        )
        print("RESULT", path.stem, job.snapshot("status", "oracle_audit"), flush=True)


def run(folder, live):
    from algocheck.main import load_env

    os.environ["LLM_MODEL_ID"] = "ecnu-plus"
    os.environ["LLM_TIMEOUT"] = "180"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("jobs", "generations"):
        (folder / name).mkdir(exist_ok=True)
    manifest = folder / "manifest.json"
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf8"))
    else:
        m = make_manifest()
        m["manifest_hash"] = sha(m)
        dump(manifest, m)
    if not live:
        print("Prepared", len(m["blocks"]) * len(GROUPS), "jobs", m["manifest_hash"])
        return
    assert docker_status()["ready"]
    # Fail early if a provider rejects the common output budget.
    probe = folder / "preflight.json"
    if not probe.exists():
        checks = {}
        for profile in MODELS:
            model = Controlled(profile)
            try:
                model.ask("solver", "只返回一个 CodeArtifact，code 为 print(12345)。", {}, CodeArtifact)
                checks[profile] = dict(ok=True, usage=model.usage)
            except RuntimeError as exc:
                checks[profile] = dict(ok=False, error=str(exc), usage=model.usage)
        dump(probe, checks)
    checks = json.loads(probe.read_text(encoding="utf8"))
    assert all(r["ok"] for r in checks.values()), "Preflight rejected. Inspect preflight.json."
    for b in m["blocks"]:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = {
                (p, r): pool.submit(generation, folder, b, p, r) for p in MODELS for r in (False, True)
            }
            generated = {key: f.result() for key, f in futures.items()}
        order = list(GROUPS)
        random.Random(b["seed"] + b["index"]).shuffle(order)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda group: evaluate(folder, b, group, generated), order))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--run", default="controlled-20261213")
    args = parser.parse_args()
    run(ROOT / "data" / args.run, args.live)
