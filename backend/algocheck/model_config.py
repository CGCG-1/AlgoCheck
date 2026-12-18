"""Model routing. Public metadata contains model names only."""

import os
from pathlib import Path

SPECS = {
    "qwen": ("QWEN", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen3.8-flash", 16384),
    "deepseek": ("DEEPSEEK", "https://api.deepseek.com", "deepseek-flash", 24000),
}
PROFILES = {
    "school": {},
    "ecnu_max": dict.fromkeys(
        ["author", "solver", "reference", "tester", "critic", "repair"], "ecnu_max"
    ),
    "hybrid": {
        "author": "qwen",
        "reference": "qwen",
        "tester": "qwen",
        "critic": "deepseek",
        "repair": "deepseek",
    },
    "qwen": dict.fromkeys(["author", "solver", "reference", "tester", "critic", "repair"], "qwen"),
    "deepseek": dict.fromkeys(
        ["author", "solver", "reference", "tester", "critic", "repair"], "deepseek"
    ),
    "qd": {
        "author": "qwen",
        "solver": "qwen",
        "reference": "deepseek",
        "tester": "deepseek",
        "critic": "deepseek",
        "repair": "deepseek",
    },
    "dq": {
        "author": "deepseek",
        "solver": "deepseek",
        "reference": "qwen",
        "tester": "qwen",
        "critic": "qwen",
        "repair": "qwen",
    },
}
LABELS = {
    "school": "全 ECNU（当前学校型号）",
    "ecnu_max": "全 ECNU Max",
    "hybrid": "ECNU 出解 · Qwen 参考 · DeepSeek 修复",
    "qwen": "全 Qwen 3.8 Flash",
    "deepseek": "全 DeepSeek Flash",
    "qd": "Qwen 出解 · DeepSeek 验证修复",
    "dq": "DeepSeek 出解 · Qwen 验证修复",
}


def credentials():
    values = {}
    path = Path(__file__).resolve().parents[2] / ".envqwds"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def config(profile, role):
    name = PROFILES[profile].get(role)
    if name == "ecnu_max":
        return dict(
            key=os.getenv("LLM_API_KEY", ""),
            url=os.getenv("LLM_BASE_URL", ""),
            model="ecnu-max",
            budget=6500,
        )
    if name:
        key, url, model, budget = SPECS[name]
        return dict(key=credentials().get(key, os.getenv(key, "")), url=url, model=model, budget=budget)
    return dict(
        key=os.getenv("LLM_API_KEY", ""),
        url=os.getenv("LLM_BASE_URL", ""),
        model=os.getenv("LLM_MODEL_ID", ""),
        budget=6500,
    )


def ready(profile):
    return all(
        all(config(profile, r)[k].strip() for k in ("key", "url", "model"))
        for r in ("author", "solver", "reference", "tester", "critic", "repair")
    )


def public(profile):
    return {
        r: config(profile, r)["model"]
        for r in ("author", "solver", "reference", "tester", "critic", "repair")
    }


def profiles():
    return [dict(id=p, label=LABELS[p], ready=ready(p), models=public(p)) for p in PROFILES]
