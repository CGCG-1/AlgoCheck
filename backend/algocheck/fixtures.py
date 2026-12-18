"""Reviewed deterministic fixtures. Demo mode uses these, never a simulated LLM."""
from .models import Problem, Example

PAIR_GOOD = '''import sys
n, k = map(int, sys.stdin.readline().split())
a = sorted(map(int, sys.stdin.readline().split()))
i, j, answer = 0, n - 1, 0
while i < j:
    if a[i] + a[j] <= k:
        answer += j - i
        i += 1
    else:
        j -= 1
print(answer)
'''
PAIR_BAD = PAIR_GOOD.replace("<= k", "< k")
PAIR_REF = '''import sys
n, k = map(int, sys.stdin.readline().split())
a = list(map(int, sys.stdin.readline().split()))
print(sum(1 for i in range(n) for j in range(i + 1, n) if a[i] + a[j] <= k))
'''
def ignore_sign(code):
    read = "map(int, sys.stdin.readline().split())"
    return code.replace(f"({read})", f"(map(abs, {read}))")


SHARED_PAIR = (ignore_sign(PAIR_GOOD), ignore_sign(PAIR_REF))

SUB_GOOD = '''import sys
n = int(sys.stdin.readline())
a = list(map(int, sys.stdin.readline().split()))
current = best = a[0]
for value in a[1:]:
    current = max(value, current + value)
    best = max(best, current)
print(best)
'''
SUB_BAD = SUB_GOOD.replace("current = best = a[0]", "current = best = 0").replace("a[1:]", "a")
SUB_REF = '''import sys
n = int(sys.stdin.readline())
a = list(map(int, sys.stdin.readline().split()))
best = a[0]
for left in range(n):
    total = 0
    for right in range(left, n):
        total += a[right]
        best = max(best, total)
print(best)
'''
UNIQUE_GOOD = '''import sys
s = sys.stdin.readline().rstrip("\\n")
last = {}
left = best = 0
for right, ch in enumerate(s):
    left = max(left, last.get(ch, -1) + 1)
    last[ch] = right
    best = max(best, right - left + 1)
print(best)
'''
UNIQUE_BAD = UNIQUE_GOOD.replace("max(left, last.get(ch, -1) + 1)", "last.get(ch, -1) + 1")
UNIQUE_REF = '''import sys
s = sys.stdin.readline().rstrip("\\n")
best = 0
for i in range(len(s)):
    seen = set()
    for j in range(i, len(s)):
        if s[j] in seen:
            break
        seen.add(s[j])
        best = max(best, j - i + 1)
print(best)
'''

FIXTURES = {
    "pairs": {
        "title": "星际补给配对",
        "statement": "空间站有 n 箱补给，第 i 箱重量为 a[i]。选择两箱不同的补给，要求重量之和不超过承载上限 K。请统计满足 i < j 且 a[i] + a[j] ≤ K 的下标对数量。重量允许为负，表示对净载荷的抵消；相同重量的不同箱子分别计数。输出一个整数。\n输入：第一行 n K，第二行 n 个整数。",
        "kind": "array_k", "example": ("5 5\n1 2 3 4 5\n", "4"),
        "good": PAIR_GOOD, "bad": PAIR_BAD, "ref": PAIR_REF,
        "complexity": "O(n log n)", "topic": "排序 / 双指针 / 计数",
        "diagnosis": "边界比较遗漏等于阈值的合法数对。将严格小于改为小于等于，保留双指针结构。",
    },
    "subarray": {
        "title": "能量航段",
        "statement": "给定长度为 n 的整数数组，元素可以为负。选择一个非空连续子数组，使元素之和最大，输出这个最大和。不能选择空子数组。\n输入：第一行 n，第二行 n 个整数。",
        "kind": "array", "example": ("5\n-2 3 -1 4 -5\n", "6"),
        "good": SUB_GOOD, "bad": SUB_BAD, "ref": SUB_REF,
        "complexity": "O(n)", "topic": "动态规划 / 最大子数组",
        "diagnosis": "把最优值初始化为 0，相当于允许选择空子数组；全负输入会错误返回 0。应从第一个元素初始化。",
    },
    "unique": {
        "title": "无重复通讯窗口",
        "statement": "给定一个仅由 a、b、c 组成的字符串，求不含重复字符的最长连续子串长度，输出一个整数。允许空字符串，此时答案为 0。\n输入：一行字符串。",
        "kind": "string", "example": ("abcabcbb\n", "3"),
        "good": UNIQUE_GOOD, "bad": UNIQUE_BAD, "ref": UNIQUE_REF,
        "complexity": "O(n)", "topic": "字符串 / 滑动窗口",
        "diagnosis": "左边界回退到了已移出窗口的字符之后，重新引入重复字符。左边界必须单调不减。",
    },
}


def fixture_problem(key: str, scale: int = 100) -> Problem:
    f = FIXTURES[key]
    return Problem(title=f["title"], statement=f["statement"], input_kind=f["kind"],
                   min_n=0 if key == "unique" else 1, max_n=scale,
                   target_complexity=f["complexity"],
                   examples=[Example(input=f["example"][0], output=f["example"][1])],
                   review_notes=["样例已人工核验；演示使用已审核的固定题目与程序。", "双解一致和有限测试不构成正确性证明。"])


def trusted_codes() -> set[str]:
    return {f[k] for f in FIXTURES.values() for k in ("good", "bad", "ref")} | set(SHARED_PAIR)
