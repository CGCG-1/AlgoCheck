import copy
import json
from pathlib import Path
import threading
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)


def now():
    return datetime.now(timezone.utc).isoformat()


class Job:
    def __init__(self, job_id, initial, folder=None):
        self.folder = folder or DATA
        self.id = job_id
        self.lock = threading.RLock()
        self.data = {"id": job_id, "created_at": now(), "status": "queued", "stage": "queued", "events": [],
                     "tests": [], "shrinks": [], "repairs": [], "metrics": {}, **initial}
        self.save()

    def save(self):
        with self.lock:
            temp = self.folder / f"{self.id}.tmp"
            temp.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
            # On Windows, readers can briefly block atomic replacement.
            for delay in (0.02, 0.05, 0.1, 0.2, None):
                try:
                    temp.replace(self.folder / f"{self.id}.json")
                    break
                except PermissionError:
                    if delay is None:
                        raise
                    time.sleep(delay)

    def update(self, **kwargs):
        with self.lock:
            self.data.update(kwargs)
            self.save()

    def append(self, key, value):
        self.extend(key, [value])

    def extend(self, key, values):
        with self.lock:
            self.data.setdefault(key, []).extend(values)
            self.save()

    def event(self, agent, status, message):
        with self.lock:
            self.data["events"].append({"id": len(self.data["events"]) + 1, "at": now(), "agent": agent,
                                        "status": status, "message": message})
            self.save()

    def snapshot(self, *fields):
        with self.lock:
            return copy.deepcopy({k: self.data.get(k) for k in fields} if fields else self.data)


def load_history(folder=None):
    folder = folder or DATA
    jobs = {}
    for path in folder.glob("*.json"):
        if path.stem.startswith("draft-"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("status") in ("queued", "running"):
                data.update(status="interrupted", error="服务重启中断了任务，请重新运行")
            job = Job.__new__(Job)
            job.folder = folder
            job.id, job.lock, job.data = data["id"], threading.RLock(), data
            jobs[job.id] = job
        except (ValueError, KeyError):
            continue
    return jobs
