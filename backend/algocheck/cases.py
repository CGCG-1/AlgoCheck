"""Input codecs, deterministic generators, and validity-preserving shrinking."""
import itertools
import random
from .models import Problem


def render(p: Problem, case: dict) -> str:
    if p.input_kind == "string":
        return case["s"] + "\n"
    a = case["a"]
    first = f'{len(a)} {case["k"]}' if p.input_kind == "array_k" else str(len(a))
    return first + "\n" + " ".join(map(str, a)) + "\n"


def valid(p: Problem, c: dict) -> bool:
    if p.input_kind == "string":
        return p.min_n <= len(c["s"]) <= p.max_n and all(ch in p.alphabet for ch in c["s"])
    return (p.min_n <= len(c["a"]) <= p.max_n
            and all(p.min_value <= x <= p.max_value for x in c["a"])
            and (p.input_kind != "array_k" or p.k_min <= c["k"] <= p.k_max))


def parse(p: Problem, raw: str) -> dict:
    if p.input_kind == "string":
        c = {"s": raw.rstrip("\r\n")}
    else:
        values = list(map(int, raw.split()))
        n = values[0]
        c = {"a": values[2:] if p.input_kind == "array_k" else values[1:]}
        if len(c["a"]) != n:
            raise ValueError("输入中的 n 与数组长度不一致")
        if p.input_kind == "array_k":
            c["k"] = values[1]
    if not valid(p, c):
        raise ValueError("样例输入不符合结构化约束")
    return c


def generate(p: Problem, seed: int, count: int, holdout: bool = False,
             exclude=(), targeted=()) -> list[dict]:
    rng = random.Random(seed)
    cases, seen = [], set(exclude)

    def add(c, category):
        if not valid(p, c):
            return
        raw = render(p, c)
        if raw not in seen:
            cases.append({"case": c, "input": raw, "category": category})
            seen.add(raw)

    if not holdout:
        # Long boundary cases first make the effect of shrinking visible.
        n = min(p.max_n, max(p.min_n, 16))
        # Protect a portion of the budget for seeded random cases.
        boundary_limit = max(1, count // 2)
        if p.input_kind == "string":
            a, b = p.alphabet[0], p.alphabet[-1] if len(p.alphabet) == 1 else p.alphabet[1]
            for s in [((a+b+b+a) * n)[:n], a * p.min_n, a * n, (p.alphabet * n)[:n]]:
                add({"s": s}, "边界")
        else:
            def capped_k(k):
                return max(p.k_min, min(k, p.k_max))
            for value in [2, -1, 0, p.min_value, p.max_value]:
                add({"a": [value] * n, "k": capped_k(2 * value)}, "边界")
                add({"a": [value] * p.min_n, "k": capped_k(2 * value)}, "边界")
            add({"a": [p.min_value if i % 2 else p.max_value for i in range(n)], "k": capped_k(0)}, "边界")
        del cases[boundary_limit:]
        seen = set(exclude).union(row["input"] for row in cases)
        for case in targeted:
            if len(cases) >= count * 3 // 4:
                break
            add(case, "定向测试")
        # Bounded exhaustive subdomain, NOT a claim of full-domain exhaustion.
        domain = list(dict.fromkeys([max(p.min_value, min(p.max_value, v)) for v in [-1, 0, 1]]))
        for n in range(p.min_n, min(p.max_n, 3) + 1):
            if len(cases) >= count // 2:
                break
            items = itertools.product(p.alphabet[:2] if p.input_kind == "string" else domain, repeat=n)
            for xs in items:
                if p.input_kind == "string":
                    add({"s": "".join(xs)}, "小域枚举")
                else:
                    for k in ([p.k_min, max(p.k_min, min(0, p.k_max)), p.k_max] if p.input_kind == "array_k" else [0]):
                        add({"a": list(xs), "k": k}, "小域枚举")
                        if len(cases) >= count // 2:
                            break
                if len(cases) >= count // 2:
                    break
            if len(cases) >= count // 2:
                break
    for _ in range(count * 10):
        if len(cases) >= count:
            break
        # Reference solution has a deliberately bounded small-input domain.
        n = rng.randint(p.min_n, min(p.max_n, max(p.min_n, 32)))
        if p.input_kind == "string":
            c = {"s": "".join(rng.choice(p.alphabet) for _ in range(n))}
        else:
            c = {"a": [rng.randint(p.min_value, p.max_value) for _ in range(n)],
                 "k": rng.randint(p.k_min, p.k_max)}
        add(c, "独立随机复检" if holdout else "随机")
    return cases[:count]


def size(c: dict) -> int:
    return len(c["s"]) if "s" in c else len(c["a"])


def score(c: dict) -> tuple:
    if "s" in c:
        return (len(c["s"]), sum(map(ord, c["s"])))
    return (len(c["a"]), sum(abs(x) for x in c["a"]) + abs(c.get("k", 0)))


def mutations(p: Problem, c: dict):
    key = "s" if "s" in c else "a"
    seq = c[key]
    chunk = max(1, len(seq) // 2)
    while chunk:
        for start in range(0, len(seq), chunk):
            smaller = {**c, key: seq[:start] + seq[start + chunk:]}
            if valid(p, smaller) and score(smaller) < score(c):
                yield smaller
        chunk //= 2
    if key == "a":
        for i, x in enumerate(seq):
            for v in [0, -1 if x < 0 else 1, int(x / 2)]:
                a = seq.copy()
                a[i] = v
                smaller = {**c, "a": a}
                if valid(p, smaller) and score(smaller) < score(c):
                    yield smaller
        for k in [0, int(c.get("k", 0) / 2)]:
            smaller = {**c, "k": k}
            if p.input_kind == "array_k" and valid(p, smaller) and score(smaller) < score(c):
                yield smaller
