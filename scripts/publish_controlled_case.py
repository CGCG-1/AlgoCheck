"""Expose an audited, fresh successful experimental run in the local history."""

import argparse
import copy
import json
import uuid
from pathlib import Path
from controlled_comparison import ROOT, sha
from ecnu_hard import answer


def publish(run, source):
    folder = ROOT / "data" / run
    d = json.loads((folder / "jobs" / (source + ".json")).read_text(encoding="utf8"))
    assert d["status"] == "passed" and d["oracle_audit"]["initial_candidate"] < 51
    assert d["oracle_audit"]["final_candidate"] == 51 and d["oracle_audit"]["holdout_candidate"] == 30
    assert not d["request"]["candidate"] and not d["request"]["inject_fault"]
    gen = [
        json.loads((folder / "generations" / (d[k] + ".json")).read_text(encoding="utf8"))
        for k in ("candidate_generation", "reference_generation")
    ]
    assert gen[0]["artifact"]["code"] == d["original_candidate"]
    assert gen[0]["code_hash"] == sha(d["original_candidate"])
    final = [r for r in d["tests"] if r["round"] == d["round"]]
    assert len(final) == 81 and len({r["input"] for r in final}) == 81
    assert all(
        r[k]["status"] == "ok" and r[k]["stdout"].strip() == str(answer(d["title"], r["input"]))
        for r in final
        for k in ("candidate", "reference")
    )
    index = folder / "published.json"
    published = json.loads(index.read_text(encoding="utf8")) if index.exists() else {}
    if source in published:
        print(published[source])
        return
    d = copy.deepcopy(d)
    d["id"] = uuid.uuid4().hex
    d["controlled_source"] = str((folder / "jobs" / (source + ".json")).relative_to(ROOT))
    d["generation_records"] = gen
    d["model_profile"] = {
        "QQ": "qwen",
        "DD": "deepseek",
        "QD": "qd",
        "DQ": "dq",
        "EE": "school",
        "MM": "ecnu_max",
    }[d["group"]]
    d["request"]["draft_id"] = "benchmark-" + source
    d["request"]["strategy"] = "dual"
    d["request"]["seed"] = d["seed"]
    d["request"]["problem"] = d["problem"]
    (ROOT / "data" / (d["id"] + ".json")).write_text(
        json.dumps(d, ensure_ascii=False, indent=2), encoding="utf8"
    )
    published[source] = d["id"]
    index.write_text(json.dumps(published), encoding="utf8")
    print(d["id"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--run", default="controlled-20261213-r1")
    a = p.parse_args()
    publish(a.run, a.source)
