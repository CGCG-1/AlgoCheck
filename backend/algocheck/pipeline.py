import difflib
import logging
import time
import traceback
from .agents import Agents
from .cases import generate, render, parse, mutations, size
from .executor import Executor, failure_kind
from .fixtures import FIXTURES, SHARED_PAIR
from .metamorphic import checked_relations, plan_relations, run_relations
from .models import RunRequest, Problem, Diagnosis


def execution_diagnosis(row):
    """A one-sided execution failure must be resolved before comparing answers."""
    if row["failure_kind"] == "relation_execution":
        return None
    for role, other, label in (("candidate", "reference", "待检程序"), ("reference", "candidate", "参考程序")):
        result = row[role]
        if result["status"] != "ok" and row[other]["status"] == "ok":
            return Diagnosis(target=role, summary=f"{label}执行失败，先修复运行错误再核对答案。",
                             evidence=result.get("stderr", "").strip()[-1000:] or result["status"])
    return None


def diagnostic_evidence(primary, failures):
    """Keep the reduced case and include up to two distinct failures from this round."""
    extra = []
    seen = {primary["input"]}
    for row in sorted(failures, key=lambda r: (r.get("expected") is None, len(r["input"]))):
        if row["input"] in seen:
            continue
        seen.add(row["input"])
        extra.append({key: row[key] for key in ("input", "expected", "candidate", "reference") if key in row})
        if len(extra) == 2:
            break
    return {**primary, "other_failures": extra} if extra else primary


def resume_fields(previous):
    """Preserve finished rounds only. The unfinished round is rechecked in Docker."""
    repairs = previous.get("repairs", [])
    completed = len(repairs)
    state = {k: previous[k] for k in ("original_candidate", "candidate", "original_reference",
             "reference", "plan", "reviewed_candidate", "resume_diagnosis") if previous.get(k)}
    state.update(resumed_from=previous["id"], resumed_rounds=completed, repairs=repairs,
                 tests=[r for r in previous.get("tests", []) if r["round"] < completed],
                 shrinks=[r for r in previous.get("shrinks", []) if r["round"] < completed])
    # Earlier jobs stored the diagnosis separately from its round.
    if (previous.get("diagnosis") and previous.get("round") == completed
            and (previous.get("failure") or {}).get("round") == completed):
        state["resume_diagnosis"] = {"result": previous["diagnosis"],
                                     "case": previous.get("minimal_failure") or previous["failure"]}
    if previous.get("strategy") == "single" and previous.get("tests"):
        state["reviewed_candidate"] = previous["candidate"]
    if repairs:
        last = repairs[-1]
        state.update(diagnosis=last["diagnosis"], failure=last["evidence"])
    return state


def same_failure(a, b):
    # Durations can change on re-execution. A new input or changed answer needs a fresh diagnosis.
    return (a["input"] == b["input"] and a.get("failure_kind") == b.get("failure_kind")
            and all(a[role].get(k) == b[role].get(k)
                    for role in ("candidate", "reference") for k in ("status", "stdout")))


def run_pipeline(job, request: RunRequest, draft: dict):
    start = time.monotonic()
    demo = draft["provider"] == "demo"
    p = request.problem
    executor = Executor(trusted=demo)
    profile = draft.get("model_profile","school")
    agents = Agents(job.event) if profile == "school" else Agents(job.event, profile=profile)
    fixture = FIXTURES[draft["preset"]]
    saved = job.snapshot() if draft.get("resumed_from") else {}
    repairs = saved.get("repairs", [])
    rounds = len(repairs)
    shrink_seconds = 0.0
    try:
        job.update(status="running", stage="solve", problem=p.model_dump(), seed=request.seed)
        job.event("author", "complete", "已读取题面和样例")
        if demo:
            candidate = fixture["bad"] if request.inject_fault else fixture["good"]
            reference = fixture["ref"]
            if request.shared_fault:
                candidate, reference = SHARED_PAIR
            job.event("solver", "complete", "已载入有错误的示例代码" if request.inject_fault or request.shared_fault else "已载入示例代码")
            job.event("reference", "complete", "参考解也忽略了负号" if request.shared_fault else "参考解用枚举法计算答案")
            plan = {"categories": ["边界", "小域枚举", "随机", "样例", "独立随机复检"], "rationale": "固定种子，覆盖重复值、极值和最小规模；参考解只在小规模运行。"}
        else:
            if saved:
                job.event("system", "complete", f"继续任务 #{saved['resumed_from'][:8]}，沿用 {rounds} 轮修改，重新执行当前轮测试")
            if saved.get("candidate"):
                candidate = saved["candidate"]
                job.event("solver", "complete", "沿用已保存的待检程序")
            elif request.candidate.strip():
                candidate = request.candidate
                job.event("solver", "complete", "已读取你提交的代码")
            else:
                candidate = agents.solve(p).code
            job.update(original_candidate=saved.get("original_candidate", candidate), candidate=candidate)
            reference = saved.get("reference") or agents.solve(p, reference=True).code
            job.update(original_reference=saved.get("original_reference", reference), reference=reference)
            if saved.get("reference"):
                job.event("reference", "complete", "沿用已保存的参考程序")
            plan = saved.get("plan") or agents.plan(p).model_dump()
        original = saved.get("original_candidate", candidate)
        original_reference = saved.get("original_reference", reference)
        job.update(candidate=candidate, original_candidate=original, reference=reference,
                   original_reference=original_reference, plan=plan)
        job.event("tester", "complete", "测试类型 · " + "、".join(plan["categories"]))
        if request.strategy == "single":
            job.event("solver", "running", "正在检查代码")
            if saved.get("reviewed_candidate"):
                candidate = saved["reviewed_candidate"]
                job.event("solver", "complete", "沿用已完成的自查")
            elif not demo:
                candidate = agents.self_review(p, candidate).code
            else:
                job.event("solver", "complete", "跳过模型自查")
            job.update(candidate=candidate, reviewed_candidate=candidate)

        targeted = []
        for raw in plan.get("targeted_inputs", []):
            try:
                c = parse(p, raw)
            except (ValueError, IndexError):
                continue
            if size(c) <= 32:
                targeted.append(c)
        samples = {}
        for example in p.examples:
            c = parse(p, example.input)
            raw = render(p, c)
            samples[raw] = {"case": c, "input": raw, "category": "样例", "expected": example.output}
        cases = generate(p, request.seed, request.test_count, exclude=samples, targeted=targeted)
        cases.extend(samples.values())
        seen_inputs = {c["input"] for c in cases}
        profile = request.relation_profile
        relations, audit = [], None
        if profile != "off":
            if demo:
                profile = draft["preset"] if profile == "auto" else profile
                # Reserve a reversal pair for the string example shown in the demo.
                sources = [{"case": {"s": "aab"}}, *cases] if profile == "unique" else cases
                relations = plan_relations(profile, p, sources)
            else:
                relations, audit = checked_relations(profile, p, cases, plan)
                profile = audit["template"] if relations else "off"
                job.event("tester", "complete", audit["message"])
        job.update(relation_profile=profile, relation_count=len(relations), relation_check=audit)
        used = sum(c["category"] == "定向测试" for c in cases)
        job.event("tester", "complete", f"首轮 {len(cases)} 组用例，含 {len(samples)} 个样例、{used} 个定向用例")
        for repair in repairs:
            seen_inputs.update(repair.get("shrink_inputs", []))
            evidence = repair["evidence"]
            seen_inputs.add(evidence["input"])
            if evidence["category"] == "缩减反例" and all(c["input"] != evidence["input"] for c in cases):
                cases.append({"case": evidence["case"], "input": evidence["input"], "category": "历史反例"})

        def check_suite(suite, phase, round_index):
            rows = []
            job.update(stage=phase)
            for offset in range(0, len(suite), 10):
                batch = suite[offset:offset + 10]
                inputs = [x["input"] for x in batch]
                a, b = executor.run(candidate, inputs), executor.run(reference, inputs)
                batch_rows = []
                for case, ca, re in zip(batch, a, b, strict=True):
                    kind = failure_kind(ca, re, case.get("expected"))
                    row = {**case, "candidate": ca, "reference": re,
                           "passed": kind is None, "failure_kind": kind, "phase": phase, "round": round_index}
                    batch_rows.append(row)
                rows.extend(batch_rows)
                job.extend("tests", batch_rows)
                job.event("tester", "running", f"{'首轮测试' if phase == '验证' else phase} · {min(offset + 10, len(suite))}/{len(suite)}")
            return rows

        while True:
            rows = check_suite(cases, "验证" if rounds == 0 else "回归", rounds)
            if relations:
                job.update(stage="变形测试")
                job.event("relation", "running", f"常规测试通过 {sum(r['passed'] for r in rows)}/{len(rows)}，开始变形测试")
                extra = run_relations(relations, executor, candidate, reference, rounds, seen_inputs)
                job.extend("tests", extra)
                rows.extend(extra)
                bad = [r for r in extra if not r["passed"]]
                job.event("relation", "error" if bad else "complete",
                          f"变形测试 {len(extra)-len(bad)}/{len(extra)} 通过" +
                          (" · " + bad[0]["relation"]["law"] if bad else ""))
            failed = [r for r in rows if not r["passed"]]
            first = failed[0] if failed else None
            execution_error = None
            if not demo:
                for row in failed:
                    execution_error = execution_diagnosis(row)
                    if execution_error:
                        first = row
                        break
            job.update(round=rounds, current_passed=len(rows) - len(failed), current_total=len(rows),
                       current_failure=first)
            if not failed:
                job.event("tester", "complete", f"{len(rows)} 组用例全部通过，开始独立复检")
                break
            job.event("tester", "error", f"{len(failed)} 组用例未通过")
            job.update(failure=first, minimal_failure=None, diagnosis=None)
            if rounds >= 2 or request.strategy == "single":
                break
            evidence = first
            tried = set()
            if request.strategy == "shrink" and first["failure_kind"] == "disagreement":
                shrink_start = time.monotonic()
                job.update(stage="缩减反例")
                current = first["case"]
                trace = [{"input": first["input"], "size": size(current), "attempt": 0, "round": rounds}]
                job.append("shrinks", trace[0])
                attempts = 0
                while attempts < 48:
                    accepted = False
                    for smaller in mutations(p, current):
                        raw = render(p, smaller)
                        if raw in tried:
                            continue
                        tried.add(raw)
                        seen_inputs.add(raw)
                        attempts += 1
                        ca = executor.run(candidate, [raw])[0]
                        re = executor.run(reference, [raw])[0]
                        if failure_kind(ca, re) == "disagreement":
                            current = smaller
                            evidence = {"input": raw, "case": smaller, "candidate": ca, "reference": re,
                                        "category": "缩减反例", "round": rounds, "failure_kind": "disagreement"}
                            entry = {"input": raw, "size": size(current), "attempt": attempts, "round": rounds}
                            trace.append(entry)
                            job.append("shrinks", entry)
                            previous = trace[-2]["size"]
                            change = (f"输入长度 {previous} → {size(current)}" if previous != size(current)
                                      else f"简化数值，长度仍为 {size(current)}")
                            job.event("shrinker", "running", change)
                            accepted = True
                            break
                        if attempts >= 48:
                            break
                    if not accepted:
                        break
                job.update(minimal_failure=evidence, shrink_attempts=attempts)
                job.event("shrinker", "complete", f"尝试了 {attempts} 次，反例长度为 {size(current)}")
                if evidence is not first and all(c["input"] != evidence["input"] for c in cases):
                    cases.append({"case": evidence["case"], "input": evidence["input"], "category": "历史反例"})
                shrink_seconds += time.monotonic() - shrink_start
            job.update(stage="诊断修复")
            if demo and request.shared_fault:
                diagnosis = Diagnosis(target="candidate" if rounds == 0 else "reference",
                                      summary="两份代码都取了绝对值，先去掉待检程序里的 abs。" if not rounds else "参考解里还有一处 abs，负数会被当成正数。",
                                      evidence="内置同源故障，分两轮替换为审核版本并重新执行。")
                job.event("critic", "complete", diagnosis.summary)
            elif demo:
                diagnosis = Diagnosis(target="candidate", summary=fixture["diagnosis"],
                                      evidence="基于人工核验的预置故障标签；反例和双方输出来自本次真实执行。")
                job.event("critic", "complete", diagnosis.summary)
            else:
                evidence = diagnostic_evidence(evidence, failed)
                prior = saved.pop("resume_diagnosis", None)
                if prior and same_failure(prior["case"], evidence):
                    diagnosis = Diagnosis.model_validate(prior["result"])
                    job.event("critic", "complete", "反例与输出一致，沿用上次诊断")
                elif execution_error:
                    diagnosis = execution_error
                    job.event("critic", "complete", diagnosis.summary)
                else:
                    diagnosis = agents.diagnose(p, candidate, reference, evidence)
            job.update(diagnosis=diagnosis.model_dump(), resume_diagnosis=None)
            if not request.auto_repair:
                job.event("critic", "complete", "已关闭自动修复")
                break
            if diagnosis.target in ("uncertain", "spec"):
                job.event("critic", "error", "暂时无法定位错误，请检查题面和样例")
                break
            old = reference if diagnosis.target == "reference" else candidate
            if demo:
                new = fixture["ref" if diagnosis.target == "reference" else "good"]
            else:
                new = agents.repair(p, old, diagnosis, evidence, diagnosis.target == "reference").code
            if diagnosis.target == "reference":
                reference = new
            else:
                candidate = new
            rounds += 1
            diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile="before.py", tofile="after.py"))
            repairs = [*repairs, {"round": rounds, "target": diagnosis.target, "diagnosis": diagnosis.model_dump(),
                                   "before": old, "after": new, "diff": diff, "evidence": evidence,
                                   "shrink_inputs": sorted(tried)}]
            job.update(candidate=candidate, reference=reference, repairs=repairs)
            job.event("solver" if diagnosis.target == "candidate" else "reference", "complete", f"第 {rounds} 次修改已保存，重新测试")

        # Holdout cases are not exposed to any repair Agent or reused for repairs.
        hidden = generate(p, request.seed ^ 0x5A17C9, 30, holdout=True, exclude=seen_inputs)
        held_rows = check_suite(hidden, "独立复检", rounds) if hidden else []
        held_failed = sum(not r["passed"] for r in held_rows)
        final_failed = sum(not r["passed"] for r in rows)
        success = final_failed == 0 and held_failed == 0 and len(held_rows) > 0
        unresolved = first or next((r for r in held_rows if not r["passed"]), None)
        job.event("tester", "complete" if held_rows and not held_failed else "error",
                  f"独立复检 {len(held_rows) - held_failed}/{len(held_rows)} 通过" if held_rows else "没有新用例可供复检")
        initial = [r for r in job.snapshot("tests")["tests"] if r["round"] == 0 and r["phase"] != "独立复检"]
        metrics = {"initial_passed": sum(r["passed"] for r in initial), "initial_total": len(initial),
                   "final_passed": len(rows) - final_failed, "final_total": len(rows),
                   "holdout_passed": len(held_rows) - held_failed, "holdout_total": len(held_rows),
                   "repair_rounds": rounds, "executions": executor.calls,
                   "relation_total": len(relations),
                   "relation_initial_failed": sum(not r["passed"] and "relation" in r for r in initial),
                   "relation_final_failed": sum(not r["passed"] and "relation" in r for r in rows),
                   "validation_seconds": round(time.monotonic() - start, 3), "llm": agents.usage,
                   "batch_seconds": round(getattr(executor, "batch_seconds", 0), 3),
                   "process_seconds": round(getattr(executor, "process_seconds", 0), 3),
                   "shrink_seconds": round(shrink_seconds, 3),
                   "reference_max_n": max(size(r["case"]) for r in rows + held_rows),
                   "coverage_note": "已执行" + "、".join(dict.fromkeys(r["category"] for r in rows + held_rows)) + "。"}
        if success and request.performance and not demo:
            from .performance import benchmark
            job.update(stage="规模测试")
            job.event("tester", "running", "正确性测试已通过，单独测量待检程序的时间和内存")
            perf_start = time.monotonic()
            perf = benchmark(p, candidate, request.seed)
            metrics["performance"] = perf
            metrics["performance_seconds"] = round(time.monotonic() - perf_start, 3)
            job.event("tester", "complete", {"ok": "规模测试完成", "failed": "规模测试中有程序未正常结束",
                                             "error": "未能完成规模测试"}[perf["status"]])
        metrics["seconds"] = round(time.monotonic() - start, 2)
        job.update(status="passed" if success else "needs_review", stage="完成", metrics=metrics,
                   current_failure=unresolved,
                   verdict="通过当前测试" if success else "仍有异常，需要人工检查" if unresolved else "没有新用例可供复检")
    except Exception as exc:
        # Log locations only; model messages and submitted programs may contain private data.
        frames = traceback.extract_tb(exc.__traceback__)
        logging.getLogger("uvicorn.error").error(
            "AlgoCheck %s %s: %s", job.id, type(exc).__name__,
            " > ".join(f"{f.name}:{f.lineno}" for f in frames))
        # All external-service exceptions are sanitized in adapters.
        message = str(exc) if isinstance(exc, (RuntimeError, ValueError)) else "任务异常中止，请查看服务端日志或重新运行"
        job.event("system", "error", message)
        job.update(status="error", stage="异常", error=message,
                   metrics={"seconds": round(time.monotonic() - start, 2), "llm": agents.usage, "executions": executor.calls})
