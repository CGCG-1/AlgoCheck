import asyncio
import io
import json
import os
from pathlib import Path
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .models import DraftRequest, RunRequest, Problem
from .fixtures import FIXTURES, fixture_problem
from .agents import Agents, configured
from .model_config import ready, profiles, public
from .executor import docker_status, integer_token
from .cases import parse, render
from .metamorphic import RELATION_INPUTS
from .store import ROOT, DATA, Job, load_history
from .pipeline import run_pipeline, resume_fields
from .experiments import install_experiments


def load_env():
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
app = FastAPI(title="AlgoCheck", version="0.1.0")
jobs = load_history()
pool = ThreadPoolExecutor(max_workers=1)
gate = threading.Lock()
occupied = install_experiments(app, pool, gate, jobs)


@app.middleware("http")
async def local_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        allowed = {"http://127.0.0.1:8000", "http://localhost:8000", "http://127.0.0.1:5173", "http://localhost:5173", "http://testserver"}
        if origin and origin not in allowed:
            return JSONResponse({"detail": "仅允许本地工作台提交任务"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/health")
def health():
    return {"ok": True, "model_configured": configured(), "model": os.getenv("LLM_MODEL_ID", ""),
            "docker": docker_status(), "demo_available": True, "profiles": profiles()}


@app.get("/api/presets")
def presets():
    return [{"id": key, "title": f["title"], "topic": f["topic"], "problem": fixture_problem(key).model_dump(),
             "faulty_code": f["bad"]} for key, f in FIXTURES.items()]


@app.post("/api/drafts")
def create_draft(req: DraftRequest):
    if req.provider == "live":
        if not (configured() if req.model_profile == "school" else ready(req.model_profile)):
            raise HTTPException(409, "学校模型未配置，请填写 .env 后重启服务；也可以使用内置演示")
        if req.mode == "diagnose" and len(req.statement.strip()) < 10:
            raise HTTPException(422, "请输入完整题面")
        agent = Agents() if req.model_profile == "school" else Agents(profile=req.model_profile)
        try:
            p = agent.draft(req)
        except RuntimeError as exc:
            raise HTTPException(502, str(exc)) from None
        usage = agent.usage
    else:
        p, usage = fixture_problem(req.preset, req.scale), None
    draft = {"id": "draft-" + uuid.uuid4().hex, "provider": req.provider, "preset": req.preset,
             "mode": req.mode, "problem": p.model_dump(), "difficulty": req.difficulty,
             "draft_usage": usage, "model_profile": req.model_profile}
    (DATA / f"{draft['id']}.json").write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
    return draft


def read_draft(draft_id):
    if not draft_id.startswith("draft-") or len(draft_id) != 38 or not all(c in "0123456789abcdef" for c in draft_id[6:]):
        raise HTTPException(404, "题目草稿不存在")
    try:
        return json.loads((DATA / f"{draft_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise HTTPException(404, "题目草稿不存在") from None


@app.post("/api/jobs")
def start_job(req: RunRequest):
    draft = read_draft(req.draft_id)
    return submit_job(req, draft)


def submit_job(req: RunRequest, draft: dict, saved=None):
    if req.shared_fault and (draft["provider"] != "demo" or draft["preset"] != "pairs"):
        raise HTTPException(422, "同源故障仅适用于内置配对题")
    if req.relation_profile in RELATION_INPUTS and (
            req.problem.input_kind != RELATION_INPUTS[req.relation_profile] or
            (draft["provider"] == "demo" and req.relation_profile != draft["preset"])):
        raise HTTPException(422, "变形规则与当前题目不匹配")
    if draft["mode"] == "generate" and req.candidate.strip():
        raise HTTPException(422, "自动出题模式不接收已有程序，请改用诊断入口")
    if req.strategy == "single" and draft["provider"] == "demo":
        raise HTTPException(422, "单智能体自查需要使用学校模型")
    if not req.problem.supported or not draft["problem"].get("supported", True):
        raise HTTPException(422, "题目超出第一版输入协议，请修改题目后重新审查")
    if draft["provider"] == "demo":
        if req.problem.model_dump() != draft["problem"]:
            raise HTTPException(422, "内置演示题面须与审核程序匹配；自定义题目请选择学校模型模式")
        if req.candidate.strip():
            raise HTTPException(422, "自定义代码需要学校模型模式与 Docker 隔离执行")
    else:
        if not (configured() if draft.get("model_profile","school") == "school" else ready(draft["model_profile"])):
            raise HTTPException(409, "模型配置不可用")
        if not docker_status()["ready"]:
            raise HTTPException(409, "请启动 Docker 并执行 docker pull python:3.13-slim，再运行自定义任务")
        if req.inject_fault:
            raise HTTPException(422, "故障注入只用于已审核的内置挑战")
    expected = {}
    for example in req.problem.examples:
        try:
            raw = render(req.problem, parse(req.problem, example.input))
        except (ValueError, IndexError, KeyError):
            raise HTTPException(422, "样例与输入协议或约束不一致") from None
        if raw in expected and expected[raw] != integer_token(example.output):
            raise HTTPException(422, "同一个样例输入对应不同的期望答案，请修正后再验证")
        expected[raw] = integer_token(example.output)
    with gate:
        if occupied():
            raise HTTPException(409, "已有任务正在执行，请等待结束")
        job_id = uuid.uuid4().hex
        job = Job(job_id, {"provider": draft["provider"], "mode": draft["mode"], "preset": draft["preset"],
                           "title": req.problem.title, "strategy": req.strategy, "draft_usage": draft["draft_usage"],
                           "parent_job_id": draft.get("parent_job_id"),
                           "request": req.model_dump(),
                           "model_profile": draft.get("model_profile","school"),
                           "model_roles": public(draft.get("model_profile","school")),
                           **(saved or {})})
        jobs[job_id] = job
        pool.submit(run_pipeline, job, req, draft)
    return {"id": job_id}


def get_job(job_id):
    if job_id not in jobs:
        raise HTTPException(404, "任务不存在")
    return jobs[job_id]


@app.get("/api/jobs")
def history():
    rows = []
    with gate:
        current = list(jobs.values())
    for job in current:
        rows.append(job.snapshot("id", "title", "created_at", "status", "provider", "mode", "strategy", "metrics",
                                 "model_profile", "model_roles"))
    return sorted(rows, key=lambda r: r["created_at"], reverse=True)[:50]


@app.get("/api/jobs/{job_id}")
def detail(job_id: str):
    return get_job(job_id).snapshot()


@app.post("/api/jobs/{job_id}/resume")
def resume_job(job_id: str):
    old = get_job(job_id).snapshot()
    if old["status"] not in ("error", "interrupted"):
        raise HTTPException(409, "只能继续异常中止的任务")
    if old["provider"] != "live" or not old.get("request"):
        raise HTTPException(422, "这条记录没有可继续的模型任务")
    req = RunRequest.model_validate(old["request"])
    profile = old.get("model_profile", "school")
    if old.get("model_roles") and old["model_roles"] != public(profile):
        raise HTTPException(409, "模型配置已变更，请恢复原设置或选择修订并复检")
    draft = {"provider": "live", "mode": old["mode"], "preset": old["preset"],
             "problem": req.problem.model_dump(), "draft_usage": None, "model_profile": profile,
             "parent_job_id": job_id, "resumed_from": job_id}
    return submit_job(req, draft, resume_fields(old))


@app.post("/api/jobs/{job_id}/revise")
def revise(job_id: str):
    d = get_job(job_id).snapshot()
    if d["status"] in ("running", "queued"):
        raise HTTPException(409, "请等待任务结束")
    if d["provider"] != "live" or not d.get("problem"):
        raise HTTPException(422, "仅真实模型任务可以修订题面")
    draft = {"id": "draft-" + uuid.uuid4().hex, "provider": "live", "preset": d.get("preset", "pairs"),
             "mode": "diagnose", "problem": d["problem"], "difficulty": "中等", "draft_usage": None,
             "parent_job_id": job_id, "model_profile": d.get("model_profile","school")}
    (DATA / f"{draft['id']}.json").write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
    return draft


@app.get("/api/jobs/{job_id}/events")
async def events(job_id: str, after: int = 0):
    job = get_job(job_id)

    async def stream():
        cursor = max(0, after)
        while True:
            d = job.snapshot("events", "status")
            for event in d["events"][cursor:]:
                yield f"id: {event['id']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
            cursor = len(d["events"])
            if d["status"] not in ("queued", "running"):
                yield "event: done\ndata: {}\n\n"
                break
            yield ": heartbeat\n\n"
            await asyncio.sleep(0.7)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def report(d):
    m = d.get("metrics", {})
    perf = m.get("performance")
    scale = "未运行规模测试。"
    if perf:
        lines = [f"规模测试单独执行 {perf['executions']} 次，状态 {perf['status']}。只测待检程序的资源消耗。"]
        for row in perf["rows"]:
            memory = f"{row['peak_kib']} KiB" if row.get("peak_kib") is not None else "未记录"
            lines.append(f"- n={row['n']}，{row['kind']}，{row['status']}，{row['ms']} ms，峰值内存 {memory}")
        scale = "\n".join(lines)
    audit = d.get("relation_check") or {}
    origin = (f"接续任务 {d['resumed_from']}，沿用已有的 {d['resumed_rounds']} 轮修改。"
              "耗时、调用量和执行次数只统计本次续跑。" if d.get("resumed_from") else "")
    return f'''# AlgoCheck 验证报告

题目：{d.get('title')}
运行 ID：{d['id']}
时间（UTC）：{d['created_at']}
来源：{'内置审核案例：固定程序与预置修复，不代表模型表现' if d['provider'] == 'demo' else '真实模型 / 输入代码'}
模型分工：{json.dumps(d.get('model_roles', {}), ensure_ascii=False)}
策略：{d['strategy']}
结论：{d.get('verdict', d.get('error', d['status']))}
{origin}

## 执行统计
初次测试：{m.get('initial_passed', 0)}/{m.get('initial_total', 0)}
最终回归：{m.get('final_passed', 0)}/{m.get('final_total', 0)}
变形测试计入上述统计。每轮 {m.get('relation_total', 0)} 对，首轮异常 {m.get('relation_initial_failed', 0)} 对，末轮异常 {m.get('relation_final_failed', 0)} 对。
{audit.get('reason', '')}{audit.get('message', '')}
独立复检：{m.get('holdout_passed', 0)}/{m.get('holdout_total', 0)}
修复轮数：{m.get('repair_rounds', 0)}
正确性测试执行次数：{m.get('executions', 0)}
确认题面后耗时：{m.get('seconds', 0)} 秒
随机种子：{d.get('seed')}
模型统计：{json.dumps(m.get('llm', {}), ensure_ascii=False)}
题目生成统计：{json.dumps(d.get('draft_usage'), ensure_ascii=False)}

## 规模测试
{scale}

## 测试说明
双解一致不构成证明；参考解也可能错误。样例答案来自题面。
独立复检使用另一种子、移除已见输入，并且不反馈修复。它仍不是真实竞赛隐藏评测。
反例缩减保持结构化输入合法和双方结果分歧，不保证全局最小。
完整执行记录见 run.json，所有实际测试输入与输出见 tests/。
'''


@app.get("/api/jobs/{job_id}/export")
def export(job_id: str):
    d = get_job(job_id).snapshot()
    if d["status"] in ("running", "queued"):
        raise HTTPException(409, "请等待任务结束后导出")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", report(d))
        p = d.get("problem", {})
        z.writestr("problem.md", p.get("title", "") + "\n\n" + p.get("statement", ""))
        z.writestr("run.json", json.dumps(d, ensure_ascii=False, indent=2))
        for name in ["candidate", "original_candidate", "reference", "original_reference"]:
            z.writestr(name + ".py", d.get(name, ""))
        for i, row in enumerate(d["tests"]):
            prefix = f"tests/{i:04d}"
            z.writestr(prefix + ".in", row["input"])
            z.writestr(prefix + ".candidate.out", row["candidate"]["stdout"])
            z.writestr(prefix + ".reference.out", row["reference"]["stdout"])
            if "relation" in row:
                z.writestr(prefix + ".relation.json", json.dumps(row, ensure_ascii=False, indent=2))
            if "expected" in row:
                z.writestr(prefix + ".expected.out", row["expected"])
    return StreamingResponse(iter([buf.getvalue()]), media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="algocheck-{job_id[:8]}.zip"'})


DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
def index():
    if not (DIST / "index.html").exists():
        return JSONResponse({"message": "请先在 frontend 中运行 npm install 与 npm run build，或启动 Vite 开发服务"})
    return FileResponse(DIST / "index.html")
