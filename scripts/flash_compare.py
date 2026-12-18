"""Opt-in paired Flash experiments. Credentials stay in .envqwds."""

import argparse
import json
import os
import ecnu_mixed as mixed

PROVIDERS = {
    "qwen": ("QWEN", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen3.8-flash"),
    "deepseek": ("DEEPSEEK", "https://api.deepseek.com", "deepseek-flash"),
}
ROUTES = {
    "qd": {"reference": "qwen", "critic": "deepseek", "solver": "deepseek"},
    "dq": {"reference": "deepseek", "critic": "qwen", "solver": "qwen"},
}


class Routed(mixed.Agents):
    def __init__(self, route, keys, deepseek_max_tokens=6500):
        super().__init__(lambda role, status, msg: print(role, status, msg, flush=True))
        self.route = route
        self.keys = keys
        self.routing = {role: PROVIDERS[name][2] for role, name in route.items()}
        self.calls_by_role = []
        self.deepseek_max_tokens = deepseek_max_tokens

    def ask(self, role, instruction, payload, schema, model_role=None):
        key, base, model = PROVIDERS[self.route[role]]
        env = {
            "LLM_API_KEY": self.keys[key],
            "LLM_BASE_URL": base,
            "LLM_MODEL_ID": model,
            "LLM_TIMEOUT": "180",
        }
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        before = self.usage.copy()
        previous_budget = self.max_tokens
        self.max_tokens = self.deepseek_max_tokens if model == "deepseek-flash" else 6500
        try:
            return super().ask(role, instruction, payload, schema)
        finally:
            self.calls_by_role.append(
                dict(
                    role=role,
                    model=model,
                    max_tokens=self.max_tokens,
                    usage={k: self.usage[k] - before[k] for k in before},
                )
            )
            self.max_tokens = previous_budget
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--deepseek-max-tokens", type=int, default=6500)
    p.add_argument("route", choices=ROUTES)
    p.add_argument("cases", nargs="+", choices=mixed.CASES)
    args = p.parse_args()
    mixed.OUT = mixed.ROOT / "tmp" / "ecnu-mixed" / args.route
    if args.deepseek_max_tokens != 6500:
        mixed.OUT = mixed.OUT.with_name(args.route + "-ds" + str(args.deepseek_max_tokens))
    if not args.live:
        for case in args.cases:
            mixed.show(case)
        return
    keys = {}
    for line in (mixed.ROOT / ".envqwds").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            keys[k.strip()] = v.strip().strip('"').strip("'")
    assert all(keys.get(v[0]) for v in PROVIDERS.values())
    assert mixed.docker_status()["ready"]
    mixed.OUT.mkdir(parents=True, exist_ok=True)
    os.environ["LLM_MODEL_ID"] = "role-routing"
    for case in args.cases:
        path = mixed.OUT / (case + ".json")
        if path.exists():
            print(case, "saved experiment exists, skipping")
            continue
        model = Routed(ROUTES[args.route], keys, args.deepseek_max_tokens)
        try:
            mixed.replay(case, model)
        except RuntimeError as exc:
            print(case, type(exc).__name__, str(exc), flush=True)
        finally:
            if path.exists():
                data = json.loads(path.read_text(encoding="utf8"))
                data["calls_by_role"] = model.calls_by_role
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
