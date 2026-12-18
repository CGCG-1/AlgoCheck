"""Optional full-size measurements of the final candidate in the Docker runner."""
from random import Random
from statistics import median
from .cases import render
from .executor import Executor, failure_kind
from .models import Problem


def workloads(p: Problem, seed: int):
    rng = Random(seed)
    for n in sorted({v for v in (100, 1000, p.max_n) if p.min_n <= v <= p.max_n}):
        if p.input_kind == "string":
            random_case = {"s": "".join(rng.choices(p.alphabet, k=n))}
            same_case = {"s": p.alphabet[0] * n}
        else:
            random_case = {"a": [rng.randint(p.min_value, p.max_value) for _ in range(n)],
                           "k": rng.randint(p.k_min, p.k_max)}
            same_case = {"a": [max(p.min_value, min(p.max_value, 0))] * n, "k": p.k_max}
        yield n, "随机", render(p, random_case)
        yield n, "全相同", render(p, same_case)


def benchmark(p: Problem, candidate: str, seed: int):
    runner = Executor()
    rows = []
    try:
        for n, kind, raw in workloads(p, seed):
            trials = runner.run(candidate, [raw] * 3)
            states = [r["status"] if r["status"] != "ok" else
                      ("invalid_output" if failure_kind(r, r) else "ok") for r in trials]
            peaks = [r["peak_kib"] for r in trials if r.get("peak_kib") is not None]
            rows.append(dict(n=n, kind=kind, ms=median(r["ms"] for r in trials),
                             peak_kib=max(peaks, default=None),
                             status=next((s for s in states if s != "ok"), "ok"),
                             runs=[dict(status=s, ms=r["ms"], peak_kib=r.get("peak_kib"))
                                   for s, r in zip(states, trials)]))
    except (OSError, RuntimeError):
        return dict(status="error", executions=runner.calls, rows=rows)
    return dict(status="ok" if all(r["status"] == "ok" for r in rows) else "failed",
                executions=runner.calls, rows=rows, seconds=round(runner.batch_seconds, 3))
