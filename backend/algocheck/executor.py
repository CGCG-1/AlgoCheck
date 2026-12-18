import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
from .fixtures import trusted_codes

WORKER = Path(__file__).with_name("worker.py")


def docker_status() -> dict:
    image = os.getenv("DOCKER_IMAGE", "python:3.13-slim")
    try:
        r = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, timeout=5)
        if r.returncode:
            return {"ready": False, "message": "Docker 引擎未启动", "image": image}
        r = subprocess.run(["docker", "image", "inspect", image], capture_output=True, timeout=5)
        return {"ready": r.returncode == 0, "message": "隔离执行就绪" if r.returncode == 0 else "请先拉取执行镜像", "image": image}
    except (OSError, subprocess.TimeoutExpired):
        return {"ready": False, "message": "Docker 不可用", "image": image}


class Executor:
    def __init__(self, trusted: bool = False):
        self.trusted = trusted
        self.calls = 0
        self.batch_seconds = 0.0
        self.process_seconds = 0.0

    def run(self, code: str, inputs: list[str]) -> list[dict]:
        start = time.perf_counter()
        try:
            rows = self._execute(code, inputs)
            self.process_seconds += sum(row["ms"] for row in rows) / 1000
            return rows
        finally:
            self.batch_seconds += time.perf_counter() - start

    def _execute(self, code: str, inputs: list[str]) -> list[dict]:
        self.calls += len(inputs)
        if self.trusted and code not in trusted_codes():
            raise ValueError("本地演示执行器仅接受逐字匹配的已审核程序；自定义代码必须使用 Docker")
        with tempfile.TemporaryDirectory(prefix="algocheck-") as folder:
            path = Path(folder)
            (path / "solution.py").write_text(code, encoding="utf-8")
            if self.trusted:
                command = [sys.executable, "-I", str(WORKER), str(path / "solution.py")]
            else:
                (path / "worker.py").write_bytes(WORKER.read_bytes())
                name = "algocheck-" + uuid.uuid4().hex
                command = ["docker", "run", "--rm", "--pull=never", "-i", "--name", name,
                           "--network=none", "--read-only", "--memory=256m", "--memory-swap=256m",
                           "--cpus=1", "--pids-limit=32", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                           "--user=65534:65534", "--tmpfs=/tmp:rw,noexec,nosuid,size=32m",
                           "--mount", f"type=bind,source={path.resolve()},target=/work,readonly",
                           "--workdir=/tmp", os.getenv("DOCKER_IMAGE", "python:3.13-slim"),
                           "python", "-I", "/work/worker.py", "/work/solution.py"]
            # Never forward model credentials to subprocesses.
            env = {k: v for k, v in os.environ.items() if k.upper() in
                   {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC", "USERPROFILE", "LOCALAPPDATA", "PROGRAMDATA", "DOCKER_HOST", "DOCKER_CONTEXT"}}
            try:
                r = subprocess.run(command, input=json.dumps({"inputs": inputs}).encode(),
                                   capture_output=True, timeout=min(80, 8 + 2 * len(inputs)), cwd=path, env=env)
                if r.returncode:
                    raise RuntimeError("代码执行环境异常，请检查 Docker 镜像、挂载及资源限制")
                rows = json.loads(r.stdout)
                if not isinstance(rows, list) or len(rows) != len(inputs):
                    raise RuntimeError("执行结果数量不完整，本批次无法判定")
                return rows
            except subprocess.TimeoutExpired:
                raise RuntimeError("批次执行超时，任务已停止") from None
            finally:
                if not self.trusted:
                    subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)


def normalize(s: str) -> str:
    return " ".join(s.split())


def integer_token(s: str) -> str:
    token = normalize(s)
    digits = token.lstrip("+-").lstrip("0") or "0"
    return ("-" if token.startswith("-") and digits != "0" else "") + digits


def failure_kind(candidate: dict, reference: dict, expected: str | None = None) -> str | None:
    for role, result in (("candidate", candidate), ("reference", reference)):
        if result["status"] != "ok":
            return f"{role}_{result['status']}"
        if not re.fullmatch(r"[+-]?[0-9]+", normalize(result["stdout"])):
            return f"{role}_invalid_output"
    if integer_token(candidate["stdout"]) != integer_token(reference["stdout"]):
        return "disagreement"
    if expected is not None and integer_token(candidate["stdout"]) != integer_token(expected):
        return "sample_conflict"
    return None


def mismatch(candidate: dict, reference: dict, expected: str | None = None) -> bool:
    return failure_kind(candidate, reference, expected) is not None
