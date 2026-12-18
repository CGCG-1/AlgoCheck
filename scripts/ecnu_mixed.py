"""Paired ECNU replay. The --live flag consumes ECNU quota, never edits the app settings."""

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from ecnu_hard import answer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from algocheck.agents import Agents
from algocheck.executor import Executor, docker_status, failure_kind, integer_token
from algocheck.models import Problem
from algocheck.pipeline import diagnostic_evidence, execution_diagnosis

CASES = {
    "pal": "ddaa2cb0e2964f2eaedbd62bc2b0e846",
    "segments": "2165999e5141404292cdb019a311bef3",
    "median": "02425a015c834707a07922c9e3d8a6f9",
}
OUT = ROOT / "tmp" / "ecnu-mixed"


def execute(runner, program, rows):
    out = []
    for i in range(0, len(rows), 10):
        out.extend(runner.run(program, [r["input"] for r in rows[i : i + 10]]))
    return out


def audit(name, rows, results):
    assert len(rows) == len(results)
    return sum(
        r["status"] == "ok"
        and r["stdout"].strip().lstrip("+-").isdigit()
        and integer_token(r["stdout"]) == str(answer(name, t["input"]))
        for t, r in zip(rows, results)
    )


def replay(key, model=None):
    job = json.loads((ROOT / "data" / (CASES[key] + ".json")).read_text(encoding="utf8"))
    assert job["provider"] == "live" and not any(
        job["request"][k] for k in ("candidate", "inject_fault", "shared_fault")
    )
    p = Problem.model_validate(job["problem"])
    rows = [t for t in job["tests"] if t["phase"] == "验证" and t["round"] == 0]
    hidden = [t for t in job["tests"] if t["phase"] == "独立复检"]
    assert len(rows) == 51 and len(hidden) == 30
    assert {t["input"] for t in rows}.isdisjoint(t["input"] for t in hidden)
    runner = Executor()
    model = model or Agents(lambda role, status, msg: print(key, role, status, msg, flush=True))
    data = dict(
        source=job["id"],
        model=getattr(model, "routing", os.environ["LLM_MODEL_ID"]),
        usage=model.usage,
        rounds=[],
        repairs=[],
    )
    path = OUT / (key + ".json")

    def save():
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")

    try:
        codes = {
            "candidate": job["original_candidate"],
            "reference": model.solve(p, reference=True).code,
        }
        data["original"] = codes.copy()
        results = {"candidate": [t["candidate"] for t in rows]}
        role = "reference"
        for turn in range(3):
            results[role] = execute(runner, codes[role], rows)
            failures = []
            for t, a, b in zip(rows, results["candidate"], results["reference"], strict=True):
                kind = failure_kind(a, b, t.get("expected"))
                if kind:
                    failures.append(dict(t, candidate=a, reference=b, failure_kind=kind, passed=False))
            data["rounds"].append(dict(results, passed=len(rows) - len(failures)))
            save()
            print(key, turn, "matched", len(rows) - len(failures), flush=True)
            if not failures or turn == 2:
                break
            first = next((r for r in failures if execution_diagnosis(r)), None)
            if first is None:
                first = min(failures, key=lambda r: len(r["input"]))
            evidence = diagnostic_evidence(first, failures)
            diagnosis = execution_diagnosis(first) or model.diagnose(
                p, codes["candidate"], codes["reference"], evidence
            )
            role = diagnosis.target
            data["repairs"].append(dict(diagnosis=diagnosis.model_dump(), evidence=evidence))
            if role not in codes:
                break
            codes[role] = model.repair(
                p, codes[role], diagnosis, evidence, reference=role == "reference"
            ).code
            data["repairs"][-1]["code"] = codes[role]
            save()
        data["holdout"] = {role: execute(runner, code, hidden) for role, code in codes.items()}
    except RuntimeError as exc:
        data["error"] = str(exc)
        raise
    finally:
        save()
    show(key)


def show(key):
    data = json.loads((OUT / (key + ".json")).read_text(encoding="utf8"))
    job = json.loads((ROOT / "data" / (data["source"] + ".json")).read_text(encoding="utf8"))
    print(key, data["usage"], data.get("error", ""))
    if "holdout" not in data:
        print("Incomplete replay")
        return
    assert data["original"]["candidate"] == job["original_candidate"]
    for phase in ["验证", "独立复检"]:
        rows = [t for t in job["tests"] if t["phase"] == phase]
        stages = data["rounds"] if phase == "验证" else [data["holdout"]]
        history = [rows]
        if phase == "验证":
            for turn in range(1, job["metrics"]["repair_rounds"] + 1):
                by_input = {
                    r["input"]: r for r in job["tests"] if r["phase"] == "回归" and r["round"] == turn
                }
                history.append([by_input[t["input"]] for t in rows])
        for role in ["candidate", "reference"]:
            print(
                phase,
                role,
                "historical",
                [audit(job["title"], rows, [t[role] for t in turn]) for turn in history],
                "mixed",
                [audit(job["title"], rows, r[role]) for r in stages],
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--expected-host", help="Trusted model API hostname for --live (without scheme or path)")
    parser.add_argument("cases", nargs="+", choices=CASES)
    args = parser.parse_args()
    if args.live:
        from algocheck.main import load_env

        endpoint = urlsplit(os.getenv("LLM_BASE_URL", ""))
        if not args.expected_host or endpoint.scheme != "https" or endpoint.hostname != args.expected_host.lower():
            parser.error("--live requires --expected-host matching the HTTPS host in LLM_BASE_URL")
        assert docker_status()["ready"]
        os.environ["LLM_MODEL_ID"] = "ecnu-max"
        OUT.mkdir(exist_ok=True, parents=True)
    for key in args.cases:
        (replay if args.live else show)(key)
