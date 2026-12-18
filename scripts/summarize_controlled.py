"""Audit and summarize every planned controlled run, including failures."""

import argparse
import csv
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from controlled_comparison import ROOT, GROUPS, MODELS, sha
from ecnu_hard import answer

answer = lru_cache(None)(answer)


def summarize(name):
    folder = ROOT / "data" / name
    m = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    assert sha({k: v for k, v in m.items() if k != "manifest_hash"}) == m["manifest_hash"]
    gen = {
        p.stem: json.loads(p.read_text(encoding="utf8")) for p in (folder / "generations").glob("*.json")
    }
    records = {}
    rows = []
    round_rows = []
    usage = Counter()
    for g in gen.values():
        usage.update(
            {k: g["usage"][k] for k in ("calls", "reported_calls", "input_tokens", "output_tokens")}
        )
        assert g["problem_hash"] == sha(next(b["problem"] for b in m["blocks"] if b["id"] == g["block"]))
        if g["status"] == "complete":
            assert sha(g["artifact"]["code"]) == g["code_hash"]
    for b in m["blocks"]:
        for group, (a, z) in GROUPS.items():
            path = folder / "jobs" / f'{b["id"]}-{group}.json'
            if not path.exists():
                rows.append(dict(block=b["id"], group=group, status="not_started"))
                continue
            d = json.loads(path.read_text(encoding="utf8"))
            assert d["suite_hash"] == sha([b["train"], b["holdout"]])
            assert not any(d["request"][k] for k in ("candidate", "inject_fault", "shared_fault"))
            if d.get("original_candidate"):
                assert d["original_candidate"] == gen[d["candidate_generation"]]["artifact"]["code"]
            for r in d["tests"]:
                expected = next(
                    t
                    for t in (b["holdout"] if r["phase"] == "独立复检" else b["train"])
                    if t["input"] == r["input"]
                )
                assert r["case"] == expected["case"]
            stages = {}
            for r in d["tests"]:
                g = stages.setdefault((r["phase"], r["round"]), [0, 0, 0, 0, 0])
                gold = str(answer(d["title"], r["input"]))
                bad = [
                    r[k]["status"] != "ok" or r[k]["stdout"].strip() != gold
                    for k in ("candidate", "reference")
                ]
                g[0] += 1
                g[1] += r["passed"]
                g[2] += bad[0]
                g[3] += bad[1]
                g[4] += all(bad) and r["passed"]
            for (phase, turn), counts in stages.items():
                round_rows.append([b["id"], group, phase, turn, *counts])
            # Recompute all reported independent counts from actual captured stdout.
            if d.get("oracle_audit"):
                initial = [r for r in d["tests"] if r["round"] == 0 and r["phase"] == "验证"]
                final = [r for r in d["tests"] if r["phase"] != "独立复检" and r["round"] == d["round"]]
                held = [r for r in d["tests"] if r["phase"] == "独立复检"]

                def correct(r, k):
                    return r[k]["status"] == "ok" and r[k]["stdout"].strip() == str(
                        answer(d["title"], r["input"])
                    )

                for stage, suite in [("initial", initial), ("final", final), ("holdout", held)]:
                    for role in ("candidate", "reference"):
                        assert d["oracle_audit"][stage + "_" + role] == sum(
                            correct(r, role) for r in suite
                        )
                assert (d["status"] == "passed") == all(
                    correct(r, k) for r in final + held for k in ("candidate", "reference")
                )
            audit = d.get("oracle_audit", {}).copy()
            # Repair-stage errors still belong in the initial-error denominator.
            if not audit:
                first = [r for r in d["tests"] if r["phase"] == "验证" and r["round"] == 0]
                if first:
                    for role in ("candidate", "reference"):
                        audit["initial_" + role] = sum(
                            r[role]["status"] == "ok"
                            and r[role]["stdout"].strip() == str(answer(d["title"], r["input"]))
                            for r in first
                        )
                    audit["initial_detected"] = any(not r["passed"] for r in first)
            row = dict(
                block=b["id"],
                group=group,
                status=d["status"],
                title=d["title"],
                initial_candidate=audit.get("initial_candidate", ""),
                initial_reference=audit.get("initial_reference", ""),
                final_candidate=audit.get("final_candidate", ""),
                final_reference=audit.get("final_reference", ""),
                holdout_candidate=audit.get("holdout_candidate", ""),
                holdout_reference=audit.get("holdout_reference", ""),
                repairs=d.get("metrics", {}).get("repair_rounds", ""),
                detected=audit.get("initial_detected", ""),
                shared_wrong=audit.get("shared_wrong_passes", ""),
                error=d.get("error", ""),
                file=str(path.relative_to(ROOT)),
            )
            rows.append(row)
            records[(b["id"], group)] = row
            usage.update(
                {
                    k: d.get("repair_usage", {}).get(k, 0)
                    for k in ("calls", "reported_calls", "input_tokens", "output_tokens")
                }
            )
    for profile, v in json.loads((folder / "preflight.json").read_text(encoding="utf8")).items():
        usage.update(
            {k: v["usage"][k] for k in ("calls", "reported_calls", "input_tokens", "output_tokens")}
        )
    totals = {}
    for group in GROUPS:
        gs = [r for r in rows if r["group"] == group]
        valid = [r for r in gs if isinstance(r.get("initial_candidate"), int)]
        wrong = [r for r in valid if r["initial_candidate"] < 51]
        totals[group] = dict(
            planned=len(gs),
            finished=sum(r["status"] not in ("not_started", "running", "queued") for r in gs),
            passed=sum(r["status"] == "passed" for r in gs),
            initial_correct=sum(r["initial_candidate"] == 51 for r in valid),
            initial_reference_correct=sum(r["initial_reference"] == 51 for r in valid),
            final_candidate_correct=sum(
                r.get("final_candidate") == 51 and r.get("holdout_candidate") == 30 for r in gs
            ),
            initial_evaluated=len(valid),
            initial_wrong=len(wrong),
            detected_wrong=sum(r["detected"] for r in wrong),
            repaired=sum(r["status"] == "passed" for r in wrong),
            candidate_repaired=sum(
                r.get("final_candidate") == 51 and r.get("holdout_candidate") == 30 for r in wrong
            ),
            errors=sum(r["status"] == "error" for r in gs),
            degraded=sum(
                isinstance(r["final_candidate"], int) and r["final_candidate"] < r["initial_candidate"]
                for r in valid
            ),
            shared_wrong=sum(
                r.get("shared_wrong", 0) for r in valid if isinstance(r.get("shared_wrong"), int)
            ),
        )
    pairs = {}
    for x, y in [("QQ", "QD"), ("DD", "DQ")]:
        a = b = ties = 0
        for block in m["blocks"]:
            left = records.get((block["id"], x), {}).get("status")
            right = records.get((block["id"], y), {}).get("status")
            if left in (None, "running", "queued") or right in (None, "running", "queued"):
                continue
            if (left == "passed") == (right == "passed"):
                ties += 1
            elif right == "passed":
                a += 1
            else:
                b += 1
        pairs[x + " vs " + y] = dict(heterogeneous_only_success=a, homogeneous_only_success=b, tied=ties)
    summary = dict(
        run=name,
        protocol_hash=m["manifest_hash"],
        groups=totals,
        paired=pairs,
        actual_usage=dict(usage),
        actual_generation_calls=sum(g["usage"]["calls"] for g in gen.values()),
        generation_records=len(gen),
        prompt_hashes={
            p: sorted({c["prompt_hash"] for g in gen.values() if g["profile"] == p for c in g["calls"]})
            for p in MODELS
        },
    )
    prefix = ROOT / "docs" / name
    fields = [
        "block",
        "group",
        "status",
        "title",
        "initial_candidate",
        "initial_reference",
        "final_candidate",
        "final_reference",
        "holdout_candidate",
        "holdout_reference",
        "repairs",
        "detected",
        "shared_wrong",
        "error",
        "file",
    ]
    with prefix.with_suffix(".csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with prefix.with_name(prefix.name + "-rounds").with_suffix(".csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        w = csv.writer(f)
        w.writerow(
            [
                "block",
                "group",
                "phase",
                "round",
                "tests",
                "pair_passed",
                "candidate_wrong",
                "reference_wrong",
                "both_wrong_pair_passed",
            ]
        )
        w.writerows(round_rows)
    summary["audited_test_records"] = sum(r[4] for r in round_rows)
    prefix.with_suffix(".json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="controlled-20261213-r1")
    args = p.parse_args()
    summarize(args.run)
