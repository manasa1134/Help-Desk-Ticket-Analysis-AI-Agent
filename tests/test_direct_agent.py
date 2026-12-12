"""Offline tests: run with  python tests/test_direct_agent.py path/to/cleaned_issues.csv"""
import sys, os, json, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "direct_agent"))
import tools, agent

df = tools.load_data(sys.argv[1])
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))

r = tools.query_tickets(df)
ok(r["total_rows_matched"] == 66691, "total rows 66,691")
ro = r["resolution_overall"]
ok((ro["rows_with_valid_duration"], ro["avg_days"], ro["median_days"], ro["max_days"]) == (28496, 79.28, 11.1, 3831.97), "resolution stats 28,496 / 79.28 / 11.10 / 3,831.97")
r = tools.query_tickets(df, group_by="issue_priority")
got = {g["key"]: g["count"] for g in r["groups"]}
ok(got == {"unknown": 33965, "Medium": 24788, "High": 4554, "Highest": 2084, "Blocker": 656, "Low": 560, "Lowest": 84}, "priority distribution")
r = tools.query_tickets(df, priority="high")
ok(r["total_rows_matched"] == 4554, "filter priority=high (case-insensitive) = 4,554")
r = tools.query_tickets(df, group_by="issue_proj", top_n=1)
ok(r["distinct_groups"] == 358 and r["groups"][0]["key"] == "t.n2" and r["groups"][0]["count"] == 2213, "358 projects, top t.n2 = 2,213")
r = tools.query_tickets(df, group_by="month_created")
ok(r["distinct_groups"] == 172 and sum(g["count"] for g in r["groups"]) == 66691, "172 months sum to 66,691")
r = tools.query_tickets(df, created_from="2020-01-01", created_to="2020-12-31")
exp = int(((df.created >= "2020-01-01") & (df.created < "2021-01-01")).sum())
ok(r["total_rows_matched"] == exp, f"date range 2020 = {exp} (independent pandas check)")
ok("error" in tools.query_tickets(df, group_by="bogus"), "bad group_by returns error")
r = tools.query_tickets(df, priority="nope")
ok(r["total_rows_matched"] == 0 and r["resolution_overall"]["avg_days"] is None, "zero-row filter handled")

# chart config + fake QuickChart
cfg = tools.build_chart_config("horizontalBar", "T", ["a", "b"], [1, 2], x_label="n")
ok(cfg["type"] == "bar" and cfg["options"]["indexAxis"] == "y", "horizontalBar -> bar + indexAxis y")
json.dumps(cfg)
class R:  status_code = 200; text = ""; json = lambda s: {"url": "https://quickchart.io/chart/render/test"}
out = tools.create_chart("bar", "Priority", ["High", "Medium"], [4554, 24788], post=lambda u, p: R())
ok(out["markdown"].startswith("![Priority](https://quickchart.io/chart/render/"), "create_chart returns markdown (fake HTTP)")
try: tools.build_chart_config("bar", "T", ["a"], [1, 2]); ok(False, "mismatch should raise")
except ValueError: ok(True, "labels/values length mismatch rejected")

# agent loop with a fake Claude client: tool call -> tool result -> final text; then a follow-up turn
B = types.SimpleNamespace
class FakeClient:
    def __init__(self): self.calls = []; self.messages = self
    def create(self, **kw):
        self.calls.append(kw["messages"])
        last = kw["messages"][-1]
        if isinstance(last["content"], str):
            if "follow" in last["content"]:
                return B(stop_reason="end_turn", content=[B(type="text", text="followup ok")])
            return B(stop_reason="tool_use", content=[B(type="tool_use", id="t1", name="query_tickets", input={"group_by": "issue_priority"})])
        res = json.loads(last["content"][0]["content"])
        return B(stop_reason="end_turn", content=[B(type="text", text=f"total {res['total_rows_matched']}")])
c = FakeClient(); hist = []
ok(agent.answer(c, df, hist, "how many?") == "total 66691", "agent loop executes tool and returns final text")
ok(agent.answer(c, df, hist, "follow up") == "followup ok" and len(c.calls[-1]) == 3, "memory: previous turn included in next request")
print("ALL PASSED")
