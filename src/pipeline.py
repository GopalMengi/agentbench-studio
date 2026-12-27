"""Reproducible tool-policy benchmark with controlled transient and stale responses."""
import random,time
from src import llm
STRATEGIES=["direct","reactive","planner","verifier","adaptive"]
FAULTS=["clean","timeout","stale"]
def tasks():
    res=[]
    for i in range(60):
        rand=random.Random(310+i); target=rand.choice(["A","B","C"]); fault=FAULTS[i%3]
        inventory={k:rand.randrange(0,12) for k in ("A","B","C")}
        # Decision grounded in tool state, not visible in natural language request.
        qty=rand.randrange(1,8)
        res.append({"id":f"T{i+1:02d}","query":f"Can warehouse {target} fulfill an order of {qty} units?","target":target,"qty":qty,"truth":inventory,
           "fault":fault,"expected":"available" if inventory[target]>=qty else "unavailable"})
    return res
class Tools:
    def __init__(self,task):self.task=task;self.trace=[];self.calls=0;self.primary_calls=0
    def call(self,name,warehouse):
        if name not in ("inventory","verify_inventory") or warehouse not in ("A","B","C"):raise ValueError("Invalid tool or warehouse")
        if self.calls>=4:raise RuntimeError("Tool call budget exhausted")
        self.calls+=1;t=self.task;value=t["truth"][warehouse]
        if name=="inventory":
            self.primary_calls+=1
            if t["fault"]=="timeout" and self.primary_calls==1:
                result={"status":"timeout"}
            elif t["fault"] in {"stale","silent_stale"}:
                # Stale quantity may lead to the opposite availability decision.
                result={"status":"ok","stock":0 if value>=t["qty"] else t["qty"]+1,"revision":"cached" if t["fault"]=="stale" else "current"}
            else:result={"status":"ok","stock":value,"revision":"current"}
        else:result={"status":"ok","stock":value,"revision":"authoritative"}
        self.trace.append({"tool":name,"warehouse":warehouse,"result":result})
        return result
def run(task,strategy):
    t0=time.perf_counter();tools=Tools(task);target=task["target"];qty=task["qty"];answer="unknown"
    if strategy=="direct":answer="available" # deliberately no access to inventory
    elif strategy in {"reactive","planner","verifier","adaptive"}:
        r=tools.call("inventory",target)
        if r["status"]=="timeout" and strategy in {"planner","verifier","adaptive"}:r=tools.call("inventory",target)
        if strategy=="verifier" or (strategy=="adaptive" and (r["status"]!="ok" or r.get("revision")!="current")):
            check=tools.call("verify_inventory",target)
            if check["status"]=="ok":r=check
        if r["status"]=="ok":answer="available" if r["stock"]>=qty else "unavailable"
    elif strategy=="llm":
        # Model proposes validated read-only tools or a final answer. Four calls max.
        for _ in range(5):
            out=llm.ask("You are evaluating inventory availability. JSON only: either {action:'inventory'|'verify_inventory', warehouse:'A'|'B'|'C'} or {action:'answer', answer:'available'|'unavailable'|'unknown'}. Use observations; never invent stock.",
              str({"request":task["query"],"observations":tools.trace,"remaining_calls":4-tools.calls}))
            if not isinstance(out,dict):raise RuntimeError("Invalid model response")
            if out.get("action")=="answer":
                answer=out.get("answer","unknown")
                if answer not in ("available","unavailable","unknown"):raise RuntimeError("Invalid answer")
                break
            if tools.calls>=4:break
            if out.get("warehouse")!=target:raise RuntimeError("Tool target outside requested warehouse")
            tools.call(out.get("action"),out.get("warehouse"))
    else:raise ValueError("Unknown strategy")
    return {"id":task["id"],"strategy":strategy,"fault":task["fault"],"answer":answer,"expected":task["expected"],
      "success":answer==task["expected"],"calls":tools.calls,"trace":tools.trace,"latency_ms":round((time.perf_counter()-t0)*1000,3)}
def benchmark():
    suite=tasks();report=[]
    for strategy in STRATEGIES:
        r=[run(t,strategy) for t in suite]
        by={f:sum(x["success"] for x in r if x["fault"]==f)/sum(x["fault"]==f for x in r) for f in FAULTS}
        report.append({"method":strategy,"n":len(r),"success":sum(x["success"] for x in r)/len(r),"mean_calls":round(sum(x["calls"] for x in r)/len(r),2),"by_fault":by,"mean_latency_ms":round(sum(x["latency_ms"] for x in r)/len(r),4)})
    return {"dataset":"60 seeded synthetic inventory tasks; 20 clean, 20 transient timeout, 20 stale cache. Deterministic policies, not LLM benchmarks.","results":report}

def paired_benchmark():
    """Repeat each seeded state under all faults; policy sees only tool observations."""
    suite=[dict(t,fault=f,id=t["id"]+"-"+f) for t in tasks() for f in FAULTS]
    rows=[run(t,s) for s in STRATEGIES for t in suite]
    report=[]
    for s in STRATEGIES:
        a=[r for r in rows if r["strategy"]==s]
        report.append({"method":s,"n":len(a),"success":sum(r["success"] for r in a)/len(a),
                       "mean_calls":sum(r["calls"] for r in a)/len(a),
                       "unknown_rate":sum(r["answer"]=="unknown" for r in a)/len(a),
                       "by_fault":{f:sum(r["success"] for r in a if r["fault"]==f)/60 for f in FAULTS}})
    return {"dataset":"180 paired task-condition variants (60 seeded inventory states × 3 faults); each policy sees identical states and faults. Cache revision metadata and authoritative verification are trustworthy by design.","results":report,
        "trials":[{k:r[k] for k in ("id","strategy","fault","answer","expected","success","calls","latency_ms")} for r in rows]}

def silent_stale_benchmark():
    suite=[dict(t,fault="silent_stale") for t in tasks()]
    return {"dataset":"60 seeded states with a stale response incorrectly marked current. This violates adaptive policy assumptions; authoritative verification still works by design.",
        "results":[{"method":s,"n":len(suite),"success":sum(run(t,s)["success"] for t in suite)/len(suite)} for s in STRATEGIES]}
