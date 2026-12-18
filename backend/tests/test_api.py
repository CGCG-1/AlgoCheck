import io
import json
import zipfile
import pytest
from fastapi.testclient import TestClient
from algocheck.main import app
from algocheck.agents import Agents, extract_json
from algocheck.models import CodeArtifact

client = TestClient(app)


def test_draft_and_custom_code_guard():
    d = client.post('/api/drafts', json={"provider": "demo", "preset": "pairs"}).json()
    payload = {"draft_id": d["id"], "problem": d["problem"], "candidate": "print(123)"}
    assert client.post('/api/jobs', json=payload).status_code == 422
    payload["candidate"] = ""
    payload["problem"]["statement"] += " 修改题意"
    assert client.post('/api/jobs', json=payload).status_code == 422
    assert client.get('/api/jobs/missing').status_code == 404
    assert client.post('/api/jobs', json={"draft_id": "../../.env", "problem": d["problem"]}).status_code == 404


def test_cross_origin_writes_rejected():
    assert client.post('/api/drafts', json={}, headers={"Origin": "https://other.example"}).status_code == 403


def test_live_mode_without_configuration_is_explicit(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert client.post('/api/drafts', json={"provider": "live"}).status_code == 409


def test_model_adapter_structured_output_and_usage(monkeypatch):
    import algocheck.agents as module
    monkeypatch.setenv("LLM_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL_ID", "test-model")
    class Response:
        status_code = 200
        def json(self):
            return {"choices": [{"message": {"content": '```json\n{"code":"print(123)","complexity":"O(1)"}\n```'}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 8}}
    class FakeClient:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs):
            assert url == "https://model.example/v1/chat/completions"
            assert kwargs["headers"]["Authorization"] == "Bearer test-secret"
            return Response()
    monkeypatch.setattr(module.httpx, "Client", FakeClient)
    agents = Agents()
    result = agents.ask("solver", "test", {}, CodeArtifact)
    assert result.code == "print(123)"
    assert agents.usage["calls"] == 1
    assert agents.usage["input_tokens"] == 10


def test_health_does_not_expose_keys(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "private-sentinel")
    response = client.get('/api/health')
    assert response.status_code == 200
    assert "private-sentinel" not in response.text


def test_export_contains_evidence_and_sse_ends(tmp_path, monkeypatch):
    from algocheck import main, store
    from algocheck.store import Job
    monkeypatch.setattr(store, 'DATA', tmp_path)
    job = Job('export-fixture', {'provider':'demo','status':'passed','title':'Export test','strategy':'shrink',
                               'problem':{'title':'Example','statement':'A verified statement'},'candidate':'print(1)',
                               'metrics':{},'verdict':'通过当前测试'})
    job.event('tester','complete','done')
    monkeypatch.setitem(main.jobs, job.id, job)
    response = client.get('/api/jobs/export-fixture/export')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        assert {'README.md','problem.md','run.json','original_candidate.py'} <= set(z.namelist())
        assert json.loads(z.read('run.json'))['verdict'] == '通过当前测试'
        assert 'LLM_API_KEY' not in z.read('run.json').decode()
    stream = client.get('/api/jobs/export-fixture/events')
    assert 'event: done' in stream.text and 'done' in stream.text


def test_revise_creates_linked_editable_draft(tmp_path, monkeypatch):
    from algocheck import main, store
    from algocheck.store import Job
    from algocheck.fixtures import fixture_problem
    monkeypatch.setattr(store, 'DATA', tmp_path)
    monkeypatch.setattr(main, 'DATA', tmp_path)
    job = Job('revise-test', {'provider':'live','status':'needs_review',
                              'problem':fixture_problem('pairs').model_dump()})
    monkeypatch.setitem(main.jobs, job.id, job)
    response = client.post('/api/jobs/revise-test/revise')
    assert response.status_code == 200
    d = response.json()
    assert d['parent_job_id'] == job.id and d['mode'] == 'diagnose'
    assert (tmp_path / (d['id'] + '.json')).exists()
    assert job.snapshot()['status'] == 'needs_review'
