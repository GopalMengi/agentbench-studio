"""Opt-in bounded local LLM policy evaluation, paired with deterministic baselines."""
import argparse,json,os
from pathlib import Path
from src.pipeline import tasks,run
from src.llm import enabled
def evaluate(limit):
    if not enabled():raise RuntimeError("Configure ALLOW_LLM=1, LLM_MODEL, LLM_BASE_URL first")
    rows=[]
    for t in tasks()[:limit]:
        for m in ("reactive","verifier","adaptive","llm"):
            try:
                r=run(t,m);r["error"]=None
            except (RuntimeError,ValueError) as e:
                r={"id":t["id"],"strategy":m,"fault":t["fault"],"answer":"unknown","expected":t["expected"],"success":False,"calls":None,"latency_ms":None,"error":str(e)}
            rows.append(r)
    return {"model":os.environ["LLM_MODEL"],"n":limit,"note":"Controlled simulation, not external LLM benchmark; failures count as incorrect. Do not compare model runtime with local rule timing as equal compute.","results":[{"strategy":m,"success":sum(r["success"] for r in rows if r["strategy"]==m)/limit,"errors":sum(bool(r["error"]) for r in rows if r["strategy"]==m)} for m in ("reactive","verifier","adaptive","llm")],"trials":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--limit",type=int,default=6);p.add_argument("--out",type=Path,default=Path("results/local_model.json"));a=p.parse_args()
    if not 1<=a.limit<=60:p.error("limit 1–60; each trial may make up to five model requests")
    r=evaluate(a.limit);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2));print(json.dumps(r["results"],indent=2))
