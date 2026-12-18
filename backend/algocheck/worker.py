"""Batch supervisor. Code runs in separate processes, never in API process."""
import json
import os
import select
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def limits():
    if os.name == "posix":
        import resource
        resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))


def run_child(raw, out, err, timeout):
    cmd = [sys.executable, "-I", "-B", sys.argv[1]]
    if not hasattr(os, "pidfd_open"):
        result = subprocess.run(cmd, input=raw.encode(), stdout=out, stderr=err,
                                timeout=timeout, preexec_fn=limits if os.name == "posix" else None)
        return result.returncode, None
    # Linux reports the individual child's high-water mark via wait4. Aggregated
    # RUSAGE_CHILDREN would incorrectly carry the largest earlier run forward.
    with tempfile.TemporaryFile() as inp:
        inp.write(raw.encode())
        inp.seek(0)
        with subprocess.Popen(cmd, stdin=inp, stdout=out, stderr=err, preexec_fn=limits) as proc:
            try:
                fd = os.pidfd_open(proc.pid)
            except OSError:
                try:
                    return proc.wait(timeout=timeout), None
                except subprocess.TimeoutExpired:
                    proc.kill()
                    raise
            try:
                if not select.select([fd], [], [], timeout)[0]:
                    proc.kill()
                    raise subprocess.TimeoutExpired(cmd, timeout)
                _, status, usage = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)
                return proc.returncode, usage.ru_maxrss
            finally:
                os.close(fd)


def main():
    request = json.load(sys.stdin)
    results = []
    for raw in request["inputs"]:
        start = time.perf_counter()
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            try:
                code, peak = run_child(raw, out, err, request.get("timeout", 1.5))
                out.seek(0)
                err.seek(0)
                stdout, stderr = out.read(8193), err.read(4096)
                status = "ok" if code == 0 else "runtime_error"
                if len(stdout) > 8192:
                    status = "output_limit"
                results.append({"status": status, "stdout": stdout[:8192].decode(errors="replace"),
                                "stderr": stderr.decode(errors="replace"),
                                "peak_kib": peak, "ms": round((time.perf_counter() - start) * 1000, 2)})
            except subprocess.TimeoutExpired:
                results.append({"status": "timeout", "stdout": "", "stderr": "单用例执行超时", "ms": 1500})
    print(json.dumps(results, ensure_ascii=True))


if __name__ == "__main__":
    main()
