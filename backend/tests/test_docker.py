"""Opt-in integration checks against the real Linux container runtime."""
import os
import pytest
from algocheck.executor import Executor

pytestmark = pytest.mark.skipif(os.getenv('ALGOCHECK_DOCKER_TESTS') != '1', reason='Set ALGOCHECK_DOCKER_TESTS=1 to test real Docker')


def test_container_runs_custom_code_and_enforces_timeout():
    runner = Executor()
    assert runner.run('print(sum(map(int, input().split())))', ['1 2 3\n'])[0]['stdout'].strip() == '6'
    assert runner.run('while True: pass', [''])[0]['status'] == 'timeout'


def test_container_has_no_credentials_and_cannot_write_root():
    runner = Executor()
    result = runner.run('import os\nprint("LLM_API_KEY" in os.environ)\nopen("/forbidden.txt", "w").write("x")', [''])[0]
    assert result['stdout'].strip() == 'False'
    assert result['status'] == 'runtime_error'
    assert 'Read-only' in result['stderr'] or 'Permission denied' in result['stderr']


def test_large_output_is_bounded():
    result = Executor().run('print("x" * 1000000)', [''])[0]
    assert result['status'] in ('runtime_error', 'output_limit')
    assert len(result['stdout']) <= 8192


def test_peak_memory_and_timing_are_measured_per_process():
    runner = Executor()
    high, low = runner.run('print(len(bytearray(int(input()) * 1024 * 1024)))', ['40', '1'])
    assert high["status"] == low["status"] == "ok"
    assert high["peak_kib"] > low["peak_kib"] + 20000
    assert runner.batch_seconds > runner.process_seconds > 0
    assert runner.process_seconds == pytest.approx((high["ms"] + low["ms"]) / 1000)
