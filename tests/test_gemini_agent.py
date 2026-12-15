"""Offline test of direct_agent/gemini_agent.py. No API key, no internet.

Run:  python tests/test_gemini_agent.py path/to/cleaned_issues.csv

It drives the real google-genai SDK against a tiny fake Gemini server on your own computer:
the fake model asks for a tool, the SDK runs our Python function on your CSV, the result goes back,
and the fake model answers. This checks the wiring (tool schemas, tool execution, memory),
not the quality of Gemini's answers. Needs:  pip install google-genai
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "direct_agent"))
import tools
import gemini_agent

try:
    from google import genai
    from google.genai import types
except ImportError:
    sys.exit("google-genai is not installed. Run: pip install google-genai")

seen = []  # request bodies received by the fake server


class FakeGemini(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        seen.append(body)
        contents = body["contents"]
        last = contents[-1]
        results = [p["functionResponse"] for p in last.get("parts", []) if "functionResponse" in p]
        if results:
            resp = results[0]["response"]
            payload = resp.get("result", resp)
            parts = [{"text": f"TOTAL={payload['total_rows_matched']} TOP={payload['groups'][0]['key']}"}]
        elif "follow" in last["parts"][0].get("text", ""):
            parts = [{"text": f"followup saw {len(contents)} messages"}]
        else:
            parts = [{"functionCall": {"name": "query_tickets",
                                       "args": {"group_by": "issue_priority", "top_n": 3}}}]
        data = json.dumps({
            "candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        sys.exit(1)


server = HTTPServer(("127.0.0.1", 0), FakeGemini)
threading.Thread(target=server.serve_forever, daemon=True).start()

df = tools.load_data(sys.argv[1])
client = genai.Client(api_key="fake-key", http_options=types.HttpOptions(
    base_url=f"http://127.0.0.1:{server.server_port}"))
chat = gemini_agent.new_chat(client, df)

answer = gemini_agent.ask(chat, "how many tickets by priority?")
ok(answer == "TOTAL=66691 TOP=unknown", f"SDK ran the tool on the CSV and returned the answer ({answer!r})")
ok(len(seen) == 2, "one question = 2 requests (tool call, then tool result)")

decls = seen[0]["tools"][0]["functionDeclarations"]
schema = lambda d: d.get("parameters_json_schema") or d.get("parametersJsonSchema") or d["parameters"]
by_name = {d["name"]: d for d in decls}
ok(set(by_name) == {"query_tickets", "create_chart"}, "both tools declared to the model")
ok(set(schema(by_name["query_tickets"])["properties"]) >= {"group_by", "top_n", "priority", "created_from", "created_to"},
   "query_tickets parameters inferred from type hints")
ok(schema(by_name["create_chart"])["required"] == ["chart_type", "title", "labels", "values"],
   "create_chart required arguments")
ok("Help Desk Data Analyst" in json.dumps(seen[0]["systemInstruction"]), "shared system prompt is sent")

followup = gemini_agent.ask(chat, "follow up please")
ok(followup.startswith("followup saw") and int(followup.split()[2]) >= 4,
   f"memory: earlier turns are sent with the next question ({followup!r})")

query_tickets, create_chart = gemini_agent.make_tools(df)
ok(query_tickets(group_by="none", priority="high")["total_rows_matched"] == 4554,
   "tool wrapper: priority=high gives 4,554 tickets")
ok("error" in query_tickets(group_by="bogus"), "bad group_by comes back as error data, not a crash")
ok("error" in create_chart(chart_type="bar", title="t", labels=["a"], values=[1.0, 2.0]),
   "chart with mismatched labels/values comes back as error data")
print("ALL PASSED")
