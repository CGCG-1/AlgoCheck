"""Paired ablation of checks. Every arm reads the same cached, immutable executions."""
import csv
import io
import json
import time
import uuid
from typing import Literal
from fastapi import HTTPException, Response
from pydantic import BaseModel, Field
from .cases import generate
from .executor import Executor, failure_kind
from .fixtures import FIXTURES, SHARED_PAIR, fixture_problem
from .metamorphic import evaluate, plan_relations
from .store import Job, DATA, load_history

ARMS = ["仅样例", "样例 + 双解对拍", "对拍 + 变形测试"]
TASKS = {"pairs": "漏掉等号", "shared": "双解丢失负号", "subarray": "误选空数组", "unique": "窗口左界回退"}
FOLDER = DATA / "experiments"


class ExperimentRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=2147483647)
    count: int = Field(default=20, ge=10, le=60)
    tasks: list[Literal["pairs", "shared", "subarray", "unique"]] = Field(
        default_factory=lambda: list(TASKS), min_length=1, max_length=4)


def compare(task, control, req, executor, cache):
    key = "pairs" if task == "shared" else task
    p, fixture = fixture_problem(key), FIXTURES[key]
    a, b = fixture["good" if control else "bad"], fixture["ref"]
    if task == "shared" and not control:
        a, b = SHARED_PAIR
    sample, expected = fixture["example"]
    cases = generate(p, req.seed, req.count, exclude=[sample])
    plan = plan_relations(key, p, cases)
    inputs = list(dict.fromkeys([sample] + [r["input"] for r in cases] +
                                [x for item in plan for x in (item["source"], item["input"])]))
    outputs = {}
    for role, code in (("candidate", a), ("reference", b)):
        if (key, code) not in cache:
            cache[key, code] = dict(zip(inputs, executor.run(code, inputs), strict=True))
        for raw in inputs:
            result = cache[key, code][raw]
            if failure_kind(result, result):
                raise RuntimeError("预置程序执行异常，已停止统计，请重试")
            outputs.setdefault(raw, {})[role] = result
    diffs = [raw for raw in inputs if failure_kind(**outputs[raw])]
    sample_failed = failure_kind(**outputs[sample], expected=expected) is not None
    relations = evaluate(plan, outputs)
    broken = [r for r in relations if r["relation"]["violations"]]
    detected = sample_failed or bool(diffs)
    return dict(task=task, title=fixture["title"], label="正确对照" if control else TASKS[task],
                control=control, flags=[sample_failed, detected, detected or bool(broken)],
                sample=sample, expected=expected, outputs=outputs, differences=diffs,
                relations=relations, broken=len(broken), inputs=len(inputs))


def summarize(rows):
    faults = [r for r in rows if not r["control"]]
    controls = [r for r in rows if r["control"]]
    return [dict(name=name, hits=sum(r["flags"][i] for r in faults), faults=len(faults),
                 false_alarms=sum(r["flags"][i] for r in controls), controls=len(controls),
                 inputs=sum(1 if not i else r["inputs"] for r in rows),
                 relations=sum(len(r["relations"]) for r in rows) if i == 2 else 0)
            for i, name in enumerate(ARMS)]


def run_experiment(job, req):
    start = time.monotonic()
    executor, cache, rows = Executor(trusted=True), {}, []
    try:
        job.update(status="running")
        for task, control in job.snapshot("schedule")["schedule"]:
            job.update(stage=FIXTURES["pairs" if task == "shared" else task]["title"] + " · " +
                       ("正确对照" if control else TASKS[task]))
            rows.append(compare(task, control, req, executor, cache))
            job.update(rows=rows, summary=summarize(rows), executions=executor.calls)
        job.update(status="passed", stage="实验完成", seconds=round(time.monotonic() - start, 2))
    except Exception as exc:
        job.update(status="error", stage="实验中止", error=str(exc) if isinstance(exc, RuntimeError)
                   else "实验执行失败，请检查本地执行环境")


def install_experiments(app, pool, gate, jobs):
    FOLDER.mkdir(exist_ok=True)
    experiments = load_history(FOLDER)

    def occupied():
        return any(j.snapshot("status")["status"] in ("queued", "running")
                   for j in (*jobs.values(), *experiments.values()))

    @app.post("/api/experiments")
    def create(req: ExperimentRequest):
        if len(set(req.tasks)) != len(req.tasks):
            raise HTTPException(422, "同一故障只能选择一次")
        with gate:
            if occupied():
                raise HTTPException(409, "已有任务在运行，请等它完成后再启动实验")
            schedule = [(t, False) for t in req.tasks]
            schedule += [(t, True) for t in dict.fromkeys("pairs" if t == "shared" else t for t in req.tasks)]
            job = Job(uuid.uuid4().hex, dict(request=req.model_dump(), schedule=schedule,
                      rows=[], summary=[], version=1), FOLDER)
            experiments[job.id] = job
            pool.submit(run_experiment, job, req)
        return {"id": job.id}

    @app.get("/api/experiments")
    def history():
        with gate:
            rows = [j.snapshot("id", "status", "created_at", "request") for j in experiments.values()]
        return sorted(rows, key=lambda x: x["created_at"], reverse=True)

    @app.get("/api/experiments/{eid}")
    def detail(eid: str):
        if eid not in experiments:
            raise HTTPException(404, "实验不存在")
        return experiments[eid].snapshot()

    @app.get("/api/experiments/{eid}/export")
    def export(eid: str, fmt: Literal["json", "csv"] = "csv"):
        d = detail(eid)
        if d["status"] != "passed":
            raise HTTPException(409, "仅可导出已完成的实验")
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["题目", "案例", "是否对照", *ARMS, "总输入", "双解分歧", "违反关系", "种子", "生成数量"])
            for r in d["rows"]:
                writer.writerow([r["title"], r["label"], int(r["control"]), *map(int, r["flags"]),
                                 r["inputs"], len(r["differences"]), r["broken"], d["request"]["seed"], d["request"]["count"]])
            content = buf.getvalue().encode("utf-8-sig")
        else:
            content = json.dumps(d, ensure_ascii=False, indent=2).encode()
        return Response(content, media_type="text/csv" if fmt == "csv" else "application/json",
                        headers={"Content-Disposition": f'attachment; filename="experiment-{eid[:8]}.{fmt}"'})
    return occupied
