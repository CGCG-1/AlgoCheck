"""A bounded set of semantic relations, selected by problem meaning, not input shape."""
from itertools import accumulate, combinations
import re
from .cases import parse, render, valid, size
from .executor import failure_kind, integer_token

RELATION_INPUTS = {"pairs": "array_k", "subarray": "array", "unique": "string", "segments": "array_k"}

ANCHORS = {
    "pairs": [{"a": [-2, 1], "k": -1}, {"a": [0, 1], "k": 1}],
    "subarray": [{"a": [-2]}, {"a": [-1, 3, 2]}],
    "unique": [{"s": "abba"}, {"s": "abca"}],
    "segments": [],
}


def variants(profile, p, c):
    key = "s" if profile == "unique" else "a"
    yield "反转顺序", "整体反转，答案不变", {**c, key: c[key][::-1]}, 1, 0, 0
    if profile == "pairs":
        a, k = c["a"], c["k"]
        yield "整体平移", "元素全部 +2，K 同步 +4，配对数不变", {
            "a": [x + 2 for x in a], "k": k + 4}, 1, 0, 0
        x = k - a[0]
        count = sum(y + x <= k for y in a)
        yield "追加配对", f"追加 {x}，合法配对数应增加 {count}", {
            "a": a + [x], "k": k}, 1, count, count
    elif profile in ("subarray", "segments"):
        a = c["a"]
        yield "正倍缩放", "元素全部 ×2，最大和也应 ×2", {**c, "a": [x * 2 for x in a]}, 2, 0, 0
        if profile == "subarray" and len(a) == 1:
            yield "单项平移", "非空单元素数组加 1，最大和应增加 1", {"a": [a[0] + 1]}, 1, 1, 1
    else:
        alphabet = "".join(dict.fromkeys(p.alphabet))
        rename = str.maketrans(alphabet, alphabet[1:] + alphabet[:1])
        yield "字符重命名", "字符一一映射，最长长度不变", {"s": c["s"].translate(rename)}, 1, 0, 0
        yield "追加字符", "追加一字符，最长长度不减且至多增加 1", {
            "s": c["s"] + alphabet[0]}, 1, 0, 1


def plan_relations(profile, p, cases):
    # At most two distinct pairs per law; reject out-of-domain transformations.
    plan, used = [], {}
    for source in ANCHORS[profile] + [row["case"] for row in cases]:
        if not valid(p, source) or size(source) > 32:
            continue
        for name, law, dest, factor, lo, hi in variants(profile, p, source):
            if dest == source or not valid(p, dest) or size(dest) > 32:
                continue
            raw, other = render(p, source), render(p, dest)
            seen = used.setdefault(name, set())
            key = frozenset((raw, other))
            if len(seen) >= 2 or key in seen:
                continue
            seen.add(key)
            plan.append(dict(name=name, law=law, factor=factor, lo=lo, hi=hi,
                             source=raw, input=other, case=dest))
    return plan


def enumerate_answer(profile, case):
    """Small, independent definitions. Never consult either generated program."""
    if profile == "pairs":
        return sum(x + y <= case["k"] for x, y in combinations(case["a"], 2))
    if profile == "unique":
        s = case["s"]
        return max(j - i for i in range(len(s) + 1) for j in range(i, len(s) + 1)
                   if len(set(s[i:j])) == j - i)
    prefix = list(accumulate(case["a"], initial=0))
    n = len(case["a"])
    if profile == "subarray":
        return max(prefix[j] - prefix[i] for i, j in combinations(range(n + 1), 2))
    if profile == "segments":
        # [i,j) and [u,v) leave at least one element between them because j < u.
        k = case["k"]
        return max(prefix[j] - prefix[i] + prefix[v] - prefix[u]
                   for i, j, u, v in combinations(range(n + 1), 4) if j - i <= k and v - u <= k)
    raise ValueError("没有可用的枚举模板")


def matches_statement(profile, p):
    """Conservative cue check in addition to Tester's semantic choice and example audit."""
    text = re.sub(r"\s+", "", p.statement)
    if profile == "segments" and (p.min_n < 3 or p.k_min < 1 or re.search(
            r"(?:总长度|长度之和|长度和)(?:必须|为|恰好|等于|=|不超过|至多|≤)", text)):
        return False
    required = {
        "segments": (r"(?:两|2)(?:个|段)", r"非空|长度至少为?1", "连续", r"最大|尽可能大",
                     r"(?:每|各|单)[^。；]{0,20}(?:不超过|至多|≤|<=|不大于)K",
                     r"至少[^。；]{0,8}(?:间隔|空|隔开|留|未选)|(?:间隔|空出|留出)至少一"),
        "pairs": (r"下标对|数对|配对|i<j|索引对", r"(?:不超过|至多|≤|<=|不大于)K"),
        "subarray": ("非空|不能选择空", "子数组|子段|连续区间", "和", "最大|尽可能大"),
        "unique": ("子串|连续", "最长|最大长度|长度最大", "重复|互不相同|各不相同"),
    }
    return all(re.search(cue, text, flags=re.I) for cue in required[profile])


def checked_relations(profile, p, cases, plan):
    """Require a matching template and independent checks before a rule can affect verdicts."""
    automatic = profile == "auto"
    selected = plan.get("relation_template", "off") if automatic else profile
    audit = dict(source="tester" if automatic else "manual", template=selected,
                 reason=plan.get("relation_reason", "") if automatic else "",
                 rules=[], enabled=False, samples_checked=0, pairs_checked=0)

    def skip(message):
        return [], {**audit, "message": message}

    if selected == "off":
        return skip("没有匹配题意的变形规则，继续常规测试。")
    if RELATION_INPUTS.get(selected) != p.input_kind:
        return skip("变形模板的输入格式与题面不符。")
    if not matches_statement(selected, p):
        return skip("题面中没有找到模板所需的完整约束，跳过变形测试。")
    for index, example in enumerate(p.examples, 1):
        case = parse(p, example.input)
        if size(case) > 32:
            return skip(f"样例 {index} 的长度超过 32，跳过枚举与变形测试。")
        if str(enumerate_answer(selected, case)) != integer_token(example.output):
            return skip(f"模板枚举结果与样例 {index} 不符，跳过变形测试。")
        audit["samples_checked"] += 1
    # Start with examples so that the pairs can be traced directly to the statement.
    rows = plan_relations(selected, p, sorted(cases, key=lambda row: row.get("expected") is None))
    if not rows:
        return skip("给定取值范围内没有可用的变形输入。")
    for row in rows:
        before = enumerate_answer(selected, parse(p, row["source"]))
        after = enumerate_answer(selected, row["case"])
        if not row["lo"] <= after - row["factor"] * before <= row["hi"]:
            return skip(f"“{row['name']}”未通过独立枚举，跳过变形测试。")
        audit["pairs_checked"] += 1
    audit.update(enabled=True, rules=list(dict.fromkeys(row["name"] for row in rows)),
                 message=f"独立枚举核对了 {len(p.examples)} 个样例和 {len(rows)} 对变形输入。")
    return rows, audit


def evaluate(plan, outputs, round_index=0):
    rows = []
    for item in plan:
        before, after = outputs[item["source"]], outputs[item["input"]]
        invalid = None
        violations = []
        for role in ("candidate", "reference"):
            a, b = before[role], after[role]
            if failure_kind(a, a) or failure_kind(b, b):
                invalid = "relation_execution"
                continue
            x, y = integer_token(a["stdout"]), integer_token(b["stdout"])
            if max(len(x), len(y)) > 256:
                invalid = "relation_output_limit"
                continue
            if not item["lo"] <= int(y) - int(x) * item["factor"] <= item["hi"]:
                violations.append(role)
        kind = invalid or ("relation_violation" if violations else None)
        kind = kind or failure_kind(**before) or failure_kind(**after)
        meta = {k: v for k, v in item.items() if k not in ("case", "input")}
        rows.append({"input": item["input"], "case": item["case"], **after,
                     "relation": {**meta, "before": before, "violations": violations},
                     "category": "变形测试", "phase": "变形测试", "round": round_index,
                     "failure_kind": kind, "passed": kind is None})
    return rows


def run_relations(plan, executor, candidate, reference, round_index, seen_inputs):
    inputs = list(dict.fromkeys(x for item in plan for x in (item["source"], item["input"])))
    seen_inputs.update(inputs)
    outputs = {}
    for raw, a, b in zip(inputs, executor.run(candidate, inputs), executor.run(reference, inputs), strict=True):
        outputs[raw] = {"candidate": a, "reference": b}
    return evaluate(plan, outputs, round_index)
