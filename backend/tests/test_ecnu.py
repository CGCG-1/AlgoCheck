"""Offline fault injection for the school model adapter, no credentials or network required."""
import json
import httpx
import pytest
from algocheck import agents
from algocheck.models import CodeArtifact, TestPlan as Plan

GOOD = {"choices": [{"message": {"content": json.dumps({"code": "print(1111)"})}}]}
SENTINEL = "private-error-context"


def test_short_valid_program_is_accepted():
    assert CodeArtifact(code="print(1)").code == "print(1)"


def test_ecnu_code_retry_requests_json_without_changing_the_next_role(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "offline-test")
    monkeypatch.setenv("LLM_MODEL_ID", "ecnu-plus")
    sent = []
    def post(client, url, **kwargs):
        body = kwargs["json"]
        sent.append((body.get("response_format"), body["messages"][-1]["content"]))
        result = {"choices": [{"finish_reason": "length"}]} if len(sent) == 1 else GOOD
        return httpx.Response(200, json=result)
    monkeypatch.setattr(agents.httpx.Client, "post", post)
    model = agents.Agents()
    for role in ("solver", "reference"):
        assert model.ask(role, "solve", {}, CodeArtifact).code == "print(1111)"
    assert [entry[0] for entry in sent] == [None, {"type": "json_object"}, None]
    assert "40 行" in sent[1][1]


@pytest.fixture
def scripted(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "offline-test")
    monkeypatch.setenv("LLM_MODEL_ID", "offline-model")
    monkeypatch.setattr(agents.time, "sleep", lambda _: None)
    calls = []

    def setup(*responses):
        replies = iter(responses)

        def post(client, url, **kwargs):
            assert url == "https://model.example/v1/chat/completions"
            calls.append(kwargs["json"]["messages"][-1]["content"])
            value = next(replies)
            if isinstance(value, Exception):
                raise value
            if isinstance(value, httpx.Response):
                return value
            return httpx.Response(200, content=json.dumps(value))

        monkeypatch.setattr(agents.httpx.Client, "post", post)
        return agents.Agents(), calls

    return setup


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503])
def test_http_errors_are_sanitized(scripted, status):
    n = 1 if status in (401,403) else 3
    model, calls = scripted(*[httpx.Response(status, text=SENTINEL)]*n)
    with pytest.raises(RuntimeError) as exc:
        model.ask("solver", "solve", {}, CodeArtifact)
    assert str(status) in str(exc.value) and SENTINEL not in str(exc.value)
    assert len(calls) == n


@pytest.mark.parametrize("error", [httpx.ReadTimeout, httpx.ConnectError])
def test_network_error(scripted, error):
    model, calls = scripted(*[error(SENTINEL)]*3)
    with pytest.raises(RuntimeError) as exc:
        model.ask("solver", "solve", {}, CodeArtifact)
    assert SENTINEL not in str(exc.value)
    assert len(calls) == model.usage["calls"] == 3
    assert SENTINEL not in str(model.attempts)


def test_retries_have_separate_limits_and_keep_completed_steps(scripted):
    model, calls = scripted(GOOD, httpx.ConnectError(SENTINEL), {}, {},
                            httpx.ReadTimeout(SENTINEL), {}, GOOD)
    first = model.ask("solver", "solve", {"key": 0}, CodeArtifact)
    second = model.ask("reference", "solve", {"key": 1}, CodeArtifact)
    assert first == second
    assert len(calls) == 7 and sum(c == '{"key": 0}' for c in calls) == 1
    assert [r["status"] for r in model.attempts] == [
        "ok", "network", "format", "format", "network", "format", "ok"]


def test_partial_code_and_blank_code_are_not_executed(scripted):
    model, _ = scripted({"choices":[{"message":{"content": '{"code":"  "}'}}]},
                        {"choices":[{"finish_reason":"length", "message":{"content": '{"code":"print(2)"}'}}]},
                        GOOD)
    assert model.ask("solver","solve",{},CodeArtifact).code == "print(1111)"
    assert [r["status"] for r in model.attempts] == ["format","length","ok"]


@pytest.mark.parametrize("bad", [
    httpx.Response(200, text="not JSON"), None, [], {}, {"choices": []},
    {"choices": [{"message": {"content": None}}]},
    {"choices": [{"message": {"content": "not-json"}}]},
    {"choices": [{"message": {"content": "{}"}}]},
])
def test_retry_recovery(scripted, bad):
    model, calls = scripted(bad, GOOD)
    assert model.ask("solver", "solve", {}, CodeArtifact).code == "print(1111)"
    assert len(calls) == model.usage["calls"] == 2
    assert model.usage["reported_calls"] == 0


def test_custom_output_budget(scripted, monkeypatch):
    model, _ = scripted(GOOD)
    model.max_tokens = 24000
    original = agents.httpx.Client.post
    budgets = []
    def post(client, url, **kwargs):
        budgets.append(kwargs["json"]["max_tokens"])
        return original(client, url, **kwargs)
    monkeypatch.setattr(agents.httpx.Client, "post", post)
    assert model.ask("solver", "solve", {}, CodeArtifact).code == "print(1111)"
    assert budgets == [24000]


def test_retry_limit_and_schema(scripted):
    model, calls = scripted({}, {}, {}, {})
    with pytest.raises(RuntimeError, match="4 次"):
        model.ask("tester", "plan", {}, Plan)
    assert len(calls) == 4
    assert "code 字段" not in calls[1]


def test_short_retry_when_code_truncated(scripted):
    model, calls = scripted({"choices": [{"finish_reason": "length"}]}, GOOD)
    assert model.ask("solver", "solve", {}, CodeArtifact).code == "print(1111)"
    assert "长度限制" in calls[1] and '{"code"' in calls[1]


@pytest.mark.parametrize("usage", [None, {}, {"total_tokens": 12}, {"prompt_tokens": None}, "n/a"])
def test_partial_usage_does_not_discard_valid_code(scripted, usage):
    model, calls = scripted({**GOOD, "usage": usage})
    result = model.ask("solver", "solve", {}, CodeArtifact)
    assert result.code == "print(1111)"
    assert len(calls) == 1
    assert model.usage["reported_calls"] == 0


def test_invalid_result_token_cost_counted(scripted):
    usage = {"prompt_tokens": 9, "completion_tokens": 7}
    model, calls = scripted({"usage": usage, "choices": []}, {**GOOD, "usage": usage})
    model.ask("solver", "solve", {}, CodeArtifact)
    assert len(calls) == model.usage["reported_calls"] == 2
    assert model.usage["input_tokens"] == 18
    assert model.usage["output_tokens"] == 14


def draft_response(raw):
    from algocheck.fixtures import fixture_problem
    p = fixture_problem("subarray")
    p.examples[0].input = raw
    return {"choices": [{"message": {"content": p.model_dump_json()}}]}


def test_double_escaped_input_does_not_cost_another_call(scripted):
    from algocheck.models import DraftRequest
    model, calls = scripted(draft_response(r"5\r\n-2 3 -1 4 -5\n"))
    assert model.draft(DraftRequest()).examples[0].input == "5\n-2 3 -1 4 -5\n"
    assert len(calls) == 1


def test_invalid_sample_retried_before_confirmation(scripted):
    from algocheck.models import DraftRequest
    model, calls = scripted(draft_response("2\n1 2 3\n"), draft_response("5\n-2 3 -1 4 -5\n"))
    assert model.draft(DraftRequest()).examples[0].input == "5\n-2 3 -1 4 -5\n"
    assert len(calls) == 2 and "样例 1" in calls[1]


def test_invalid_sample_does_not_loop(scripted):
    from algocheck.models import DraftRequest
    model, calls = scripted(*[draft_response(""), draft_response("2\n1\n")]*2)
    with pytest.raises(RuntimeError, match="样例 1"):
        model.draft(DraftRequest())
    assert len(calls) == 4
