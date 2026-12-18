"""Run reproducible fixture workflows through the real pipeline; no LLM claims."""
import argparse
import json
from pathlib import Path
import sys
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from algocheck.fixtures import fixture_problem
from algocheck.models import RunRequest
from algocheck.pipeline import run_pipeline
from algocheck.store import Job

parser = argparse.ArgumentParser()
parser.add_argument('--preset', choices=['pairs', 'subarray', 'unique'], default='pairs')
parser.add_argument('--mode', choices=['generate', 'diagnose'], default='diagnose')
args = parser.parse_args()
p = fixture_problem(args.preset)
job = Job(uuid.uuid4().hex, {'provider':'demo','mode':args.mode,'preset':args.preset,'title':p.title,'strategy':'shrink'})
run_pipeline(job, RunRequest(draft_id='local-demo', problem=p, inject_fault=True), {'provider':'demo','preset':args.preset})
result = job.snapshot()
print(json.dumps({'id':job.id,'status':result['status'],'metrics':result['metrics']}, ensure_ascii=True, indent=2))
if result['status'] != 'passed':
    print(result.get('error', 'Needs review'))
    sys.exit(1)
