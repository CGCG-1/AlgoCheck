import json
import httpx
from algocheck import model_config
from algocheck.agents import Agents
from algocheck.models import CodeArtifact, Diagnosis, Problem

def test_hybrid_routes_initial_and_repair_separately(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY","offline-school-secret")
    monkeypatch.setenv("LLM_BASE_URL","https://school.example/v1")
    monkeypatch.setenv("LLM_MODEL_ID","ecnu-plus")
    monkeypatch.setattr(model_config,"credentials",lambda:{"QWEN":"offline-q","DEEPSEEK":"offline-d"})
    calls=[]
    def post(client,url,**kw):
        if kw["json"]["model"] == "qwen3.8-flash":
            assert kw["json"]["response_format"] == {"type":"json_object"}
        else:
            assert "response_format" not in kw["json"]
        calls.append((url,kw["headers"]["Authorization"],kw["json"]["model"],kw["json"]["max_tokens"]))
        return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"code":"print(1111)"})}}]})
    monkeypatch.setattr(httpx.Client,"post",post)
    agent=Agents(profile="hybrid")
    for role,route in [("solver",None),("reference",None),("solver","repair")]:
        assert agent.ask(role,"",{},CodeArtifact,model_role=route).code=="print(1111)"
    assert calls==[
        ("https://school.example/v1/chat/completions","Bearer offline-school-secret","ecnu-plus",6500),
        ("https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions","Bearer offline-q","qwen3.8-flash",16384),
        ("https://api.deepseek.com/chat/completions","Bearer offline-d","deepseek-flash",24000)]
    public=json.dumps(model_config.profiles())
    assert "offline-school-secret" not in public and "offline-q" not in public and "offline-d" not in public

def test_uniform_and_swapped_model_assignments(monkeypatch):
    monkeypatch.setattr(model_config,"credentials",lambda:{"QWEN":"q","DEEPSEEK":"d"})
    q=model_config.public("qwen")
    d=model_config.public("deepseek")
    assert set(q.values())=={"qwen3.8-flash"}
    assert set(d.values())=={"deepseek-flash"}
    for profile,initial,other in [("qd","qwen3.8-flash","deepseek-flash"),("dq","deepseek-flash","qwen3.8-flash")]:
        roles=model_config.public(profile)
        assert roles["solver"]==initial
        assert roles["reference"]==roles["critic"]==roles["repair"]==other
