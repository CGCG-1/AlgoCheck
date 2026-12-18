"""Small opt-in real-model + Docker integration run. Requires configured .env."""
import json
import argparse
from pathlib import Path
import sys
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from algocheck.main import create_draft
from algocheck.models import DraftRequest, Problem, RunRequest
from algocheck.fixtures import FIXTURES, fixture_problem
from algocheck.executor import docker_status
from algocheck.pipeline import run_pipeline
from algocheck.store import Job

parser = argparse.ArgumentParser()
parser.add_argument('--mode', choices=['generate', 'diagnose'], default='diagnose')
args = parser.parse_args()
if not docker_status()['ready']:
    raise SystemExit('Docker image / engine not ready')
p = fixture_problem('pairs')
statement = (p.statement + '\n范围：1<=n<=100；-10<=a[i]<=20；-10<=K<=40。\n'
             '样例输入：5 5\\n1 2 3 4 5\\n；样例输出：4。')
draft = create_draft(DraftRequest(mode=args.mode, provider='live', statement=statement,
                                topic='排序与双指针：统计数组中 i<j 且 a[i]+a[j]<=K 的数对；输入 n K 和数组；单个整数输出', scale=100))
print('Real model reviewed problem:', draft['id'], flush=True)
req = RunRequest(draft_id=draft['id'], problem=Problem.model_validate(draft['problem']),
                 candidate=FIXTURES['pairs']['bad'] if args.mode == 'diagnose' else '', test_count=20)
job = Job(uuid.uuid4().hex, {'provider':'live','mode':args.mode,'preset':'pairs',
                          'title':req.problem.title,'strategy':'shrink','draft_usage':draft['draft_usage'],
                          'request':req.model_dump()})
original_event = job.event
def log(agent, status, message):
    original_event(agent,status,message)
    print(json.dumps({'agent':agent,'status':status,'message':message},ensure_ascii=True),flush=True)
job.event = log
run_pipeline(job, req, draft)
d=job.snapshot()
print(json.dumps({'id':job.id,'status':d['status'],'metrics':d['metrics'],'error':d.get('error')},ensure_ascii=True),flush=True)
if d['status'] != 'passed':
    raise SystemExit(1)
