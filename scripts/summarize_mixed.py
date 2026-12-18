"""Summarize saved experiments with independent answers, without API calls."""
import csv
import json
from pathlib import Path
import ecnu_mixed as mixed

def summarize():
    output=[]
    total={}
    for path in sorted(mixed.OUT.rglob("*.json")):
        d=json.loads(path.read_text(encoding="utf8"))
        if "source" not in d: continue
        source=json.loads((mixed.ROOT/"data"/(d["source"]+".json")).read_text(encoding="utf8"))
        train=[t for t in source["tests"] if t["phase"]=="验证" and t["round"]==0]
        held=[t for t in source["tests"] if t["phase"]=="独立复检"]
        label="max" if path.parent==mixed.OUT else path.parent.name
        totals=total.setdefault(label,dict(calls=0,reported_calls=0,input_tokens=0,output_tokens=0))
        for k in totals: totals[k]+=d["usage"][k]
        for index,r in enumerate(d["rounds"]):
            ca=mixed.audit(source["title"],train,r["candidate"])
            ref=mixed.audit(source["title"],train,r["reference"])
            output.append([label,path.stem,"正式测试",index,len(train),ca,ref,r["passed"],""])
        if "holdout" in d:
            r=d["holdout"]
            ca=mixed.audit(source["title"],held,r["candidate"])
            ref=mixed.audit(source["title"],held,r["reference"])
            output.append([label,path.stem,"独立复检",len(d["rounds"])-1,len(held),ca,ref,"",
                           "当前测试全部正确" if ca==len(held) and ref==len(held) and output[-1][5:7]==[len(train)]*2 else "未全过"])
        else: output.append([label,path.stem,"中止","","","","","",d.get("error","不完整")])
    target=mixed.ROOT/"docs"/"mixed-model-rounds.csv"
    with target.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["分工","题目","阶段","轮次","用例数","待检答案正确","参考答案正确","双解一致且符合样例","最终状态"])
        w.writerows(output)
    print(json.dumps(dict(rows=output,usage=total),ensure_ascii=False,indent=2))

if __name__=="__main__": summarize()
