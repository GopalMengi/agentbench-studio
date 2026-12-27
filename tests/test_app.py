import unittest
from fastapi.testclient import TestClient
from src.api import app
from src.pipeline import tasks,run,benchmark
class AppTests(unittest.TestCase):
    def test_ui(self):
        c=TestClient(app);self.assertEqual(c.get("/").status_code,200);self.assertEqual(c.get("/health").status_code,200)
    def test_fault_recovery(self):
        task=next(t for t in tasks() if t["fault"]=="timeout")
        self.assertEqual(run(task,"reactive")["answer"],"unknown");self.assertTrue(run(task,"planner")["success"])
    def test_stale(self):
        task=next(t for t in tasks() if t["fault"]=="stale")
        self.assertFalse(run(task,"planner")["success"]);self.assertTrue(run(task,"verifier")["success"])
    def test_api(self):
        c=TestClient(app);self.assertEqual(c.post("/api/run",json={"task_id":"bad"}).status_code,404);self.assertTrue(c.post("/api/run",json={"task_id":"T01"}).json()["success"])
    def test_bench(self):
        r=benchmark()["results"];self.assertGreater(r[3]["success"],r[2]["success"]);self.assertEqual(r[3]["n"],60)

    def test_custom_fault(self):
        c=TestClient(app);p={"task_id":"custom","warehouse":"B","qty":9,"stock":3,"fault":"stale"}
        a=c.post("/api/run",json={**p,"strategy":"reactive"}).json()
        b=c.post("/api/run",json={**p,"strategy":"verifier"}).json()
        self.assertFalse(a["success"]);self.assertTrue(b["success"]);self.assertEqual(b["expected"],"unavailable")
    def test_adaptive_tradeoff(self):
        c=TestClient(app);r=c.get("/api/paired").json();self.assertEqual(len(r["trials"]),900)
        by={x["method"]:x for x in r["results"]}
        self.assertEqual(by["adaptive"]["success"],by["verifier"]["success"])
        self.assertLess(by["adaptive"]["mean_calls"],by["verifier"]["mean_calls"])
        s={x["method"]:x for x in c.get("/api/silent-stale").json()["results"]}
        self.assertEqual(s["adaptive"]["success"],0);self.assertEqual(s["verifier"]["success"],1)
