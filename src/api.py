from fastapi import HTTPException
from pydantic import BaseModel,Field
from typing import Literal
from src.common import create_app
from src.pipeline import tasks,run,benchmark,paired_benchmark,STRATEGIES,silent_stale_benchmark
from src.llm import enabled
app=create_app("AgentBench Studio")
class Req(BaseModel):
    task_id:str=Field(default="custom",max_length=30)
    warehouse:Literal["A","B","C"]|None=None
    stock:int|None=Field(default=None,ge=0,le=500)
    qty:int|None=Field(default=None,ge=1,le=500)
    fault:Literal["clean","timeout","stale","silent_stale"]|None=None
    strategy:Literal["direct","reactive","planner","verifier","adaptive","llm"]="verifier"
@app.get("/api/tasks")
def task_list():
    return {"tasks":[{k:t[k] for k in ("id","query","fault","target","qty")} for t in tasks()],"llm_enabled":enabled()}
@app.post("/api/run")
def trial(body:Req):
    task=next((x for x in tasks() if x["id"]==body.task_id),None)
    if body.task_id=="custom":
        if None in (body.warehouse,body.stock,body.qty,body.fault):
            raise HTTPException(422,"Provide warehouse, stock, quantity and fault")
        task={"id":"custom","target":body.warehouse,"qty":body.qty,"fault":body.fault,
              "truth":{"A":0,"B":0,"C":0,body.warehouse:body.stock},
              "query":f"Can warehouse {body.warehouse} fulfill an order of {body.qty} units?",
              "expected":"available" if body.stock>=body.qty else "unavailable"}
    if not task:raise HTTPException(404,"Unknown task")
    try:
        result=run(task,body.strategy)
        result.update({"query":task["query"],"target":task["target"],"quantity":task["qty"],"ground_truth_stock":task["truth"][task["target"]]})
        return result
    except (RuntimeError,ValueError) as e:raise HTTPException(503,str(e))
@app.get("/api/benchmark")
def bench():return benchmark()

@app.get("/api/paired")
def paired():return paired_benchmark()

@app.get("/api/silent-stale")
def silent_stale():return silent_stale_benchmark()
