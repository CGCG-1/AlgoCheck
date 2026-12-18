"""Run --live to spend model quota. With job IDs only, audit offline."""

import json, sys, time
from pathlib import Path
from functools import lru_cache
import httpx

tasks = [
    (
        "环形中位数",
        "数组首尾相接。每个起点和长度（1 到 n，含 n）确定一个区间，即使长度为 n 也按不同起点分别计数。统计下中位数恰好为 K 的区间个数。长度 m 的下中位数是升序排列后第 (m+1)//2 个数（从1计）。",
        -3,
        3,
        "5 1\n2 1 -2 1 3\n",
        "O(n log n)",
    ),
    (
        "双段限长",
        "选两个非空连续子数组，按原序排列，中间至少留一个未选元素。两段长度之和恰好为 K。求选中元素总和最大值，无解输出 -1000000000。",
        2,
        12,
        "7 4\n3 -2 2 -3 3 -1 2\n",
        "O(nK)",
    ),
    (
        "不同子数组",
        "统计含恰好 K 个负数的非空连续子数组中有多少种不同的元素序列。长度相同且逐项相等时只算一种。",
        0,
        5,
        "6 1\n1 -1 1 -1 1 2\n",
        "O(n log n)",
    ),
    (
        "奇偶回文",
        "统计长度为偶数、非空且互不相同的回文子序列个数，对 1000000007 取模。子序列可以不连续，字符序列相同只算一次。",
        0,
        0,
        "abacaba\n",
        "O(n²)",
    ),
    (
        "单调修剪",
        "删除长度至少为 K 的一个连续区间后，余下元素按原顺序拼接，必须严格递增。空数组、单元素数组都视为严格递增，允许删掉整个数组。求合法删除区间的数目，不同下标区间分别计数，无解输出 0。",
        1, 6, "5 2\n1 3 2 2 3\n", "O(n log n)",
    ),
]


def answer(name, raw):
    if name == "奇偶回文":

        @lru_cache(None)
        def count(t):
            return sum(1 + count(t[t.index(c) + 1 : t.rindex(c)]) for c in set(t) if t.count(c) > 1)

        return count(raw.strip()) % 1000000007
    n, k, *a = map(int, raw.split())
    assert len(a) == n
    if name == "单调修剪":
        return sum(
            all(x < y for x, y in zip(rest, rest[1:]))
            for start in range(n)
            for end in range(start + k, n + 1)
            for rest in [a[:start] + a[end:]]
        )
    if name == "环形中位数":
        return sum(
            sorted((a + a)[i : i + m])[(m - 1) // 2] == k for i in range(n) for m in range(1, n + 1)
        )
    if name == "双段限长":
        return max(
            (
                sum(a[i : i + b]) + sum(a[j : j + k - b])
                for b in range(1, k)
                for i in range(n)
                for j in range(i + b + 1, n - k + b + 1)
            ),
            default=-1000000000,
        )
    assert name == "不同子数组"
    return len(
        {tuple(a[i:j]) for i in range(n) for j in range(i + 1, n + 1) if sum(x < 0 for x in a[i:j]) == k}
    )


def check(d):
    assert not any(d["request"][k] for k in ("candidate", "inject_fault", "shared_fault"))
    print(d["title"], d["id"], d["status"], d["metrics"].get("llm"))
    groups = {}
    for t in d["tests"]:
        key = (t["round"], t["phase"])
        ans = answer(d["title"], t["input"])
        g = groups.setdefault(key, [0, 0, 0])
        g[0] += 1
        for i, role in enumerate(("candidate", "reference"), 1):
            r = t[role]
            if r["status"] != "ok" or r["stdout"].strip() != str(ans):
                if not g[i]:
                    print(key, role, repr(t["input"]), r["status"], r["stdout"][:40], ans)
                g[i] += 1
    print(groups, flush=True)


def run(c, name, desc, lo, hi, raw, cost, compact=False):
    out = str(answer(name, raw))
    if compact:
        cost = "O(n²)" if name == "不同子数组" else "O(n·2^n)"
    p = dict(title=name, target_complexity=cost, min_n=1, examples=[dict(input=raw, output=out)])
    if name == "奇偶回文":
        p.update(input_kind="string", max_n=14 if compact else 500, alphabet="abc")
        fmt = f"输入一行只含 abc 三种小写字母的字符串，长度 1 到 {p['max_n']}。"
    else:
        p.update(
            input_kind="array_k",
            max_n=200 if compact else 10000,
            min_value=-3,
            max_value=3,
            k_min=lo,
            k_max=hi,
        )
        fmt = f"输入第一行 n K，第二行 n 个整数。1≤n≤{p['max_n']}，-3≤a[i]≤3，{lo}≤K≤{hi}。"
    p["statement"] = desc + fmt + "输出一个整数。"
    if name != "奇偶回文":
        n, k, *a = map(int, raw.split())
        assert n == len(a) and lo <= k <= hi and all(-3 <= v <= 3 for v in a)
    print("draft", name, flush=True)
    r = c.post(
        "drafts",
        json=dict(
            provider="live",
            mode="diagnose",
            difficulty="进阶",
            statement=name
            + "。"
            + p["statement"]
            + "目标复杂度"
            + cost
            + "。\n样例输入\n"
            + raw
            + "样例输出\n"
            + out,
        ),
    )
    if r.status_code == 422 or not r.raise_for_status().json()["problem"]["supported"]:
        print("draft rejected", name)
        return
    job = (
        c.post(
            "jobs",
            json=dict(
                draft_id=r.json()["id"],
                problem=p,
                relation_profile="off",
                strategy="shrink",
                test_count=50,
                auto_repair=True,
                seed=42,
            ),
        )
        .raise_for_status()
        .json()["id"]
    )
    print("job", job, flush=True)
    for _ in range(360):
        time.sleep(2)
        d = c.get("jobs/" + job).raise_for_status().json()
        if d["status"] not in ("queued", "running"):
            return check(d)
    raise TimeoutError(job)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--live"]:
        with httpx.Client(base_url="http://127.0.0.1:8000/api/", trust_env=False, timeout=210) as c:
            health = c.get("health").json()
            assert health["docker"]["ready"] and health["model"] == "ecnu-plus"
            compact = sys.argv[2:] == ["--compact"]
            selected = (
                tasks[2:4]
                if compact
                else tasks if len(sys.argv) == 2 else [tasks[int(i)] for i in sys.argv[2:]]
            )
            for task in selected:
                try:
                    run(c, *task, compact=compact)
                except httpx.HTTPStatusError as exc:
                    print(task[0], exc.response.status_code, exc.response.json().get("detail", ""))
    else:
        for job in sys.argv[1:]:
            check(
                json.loads(
                    (Path(__file__).resolve().parents[1] / "data" / f"{job}.json").read_text(
                        encoding="utf8"
                    )
                )
            )
