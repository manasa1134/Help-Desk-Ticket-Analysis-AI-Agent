"""Generates the three n8n workflow JSON files from the prompt/code files in this repo.
Run:  python3 tools/build_workflows.py
Credentials are NOT embedded. After import, open each node that shows a red credential
warning and select your own credential. Node typeVersions may need a bump if your n8n is newer
(n8n shows a notice); treat these files as starter templates and run the tests in docs/TEST_PLAN.md.
"""
import json, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
read = lambda p: (R / p).read_text()
MODEL = "claude-sonnet-5-5"   # change in the model node if your n8n/Anthropic list differs

def anthropic(name, pos):
    return {"id": name.lower().replace(" ", "-"), "name": name, "type": "@n8n/n8n-nodes-langchain.lmChatAnthropic",
            "typeVersion": 1.3, "position": pos,
            "parameters": {"model": {"__rl": True, "mode": "id", "value": MODEL}, "options": {"temperature": 0}},
            "credentials": {"anthropicApi": {"id": "", "name": "Anthropic account"}}}

def wf(name, nodes, conns):
    return {"name": name, "nodes": nodes, "connections": conns, "active": False,
            "settings": {"executionOrder": "v1"}, "pinData": {}}

# ---------- Workflow 2: Query Help Desk Data (sub-workflow used as a tool) ----------
query_nodes = [
 {"id": "q1", "name": "Tool Input", "type": "n8n-nodes-base.executeWorkflowTrigger", "typeVersion": 1.1, "position": [0, 0],
  "parameters": {"inputSource": "workflowInputs", "workflowInputs": {"values": [
      {"name": "where", "type": "string"}, {"name": "group_by", "type": "string"}, {"name": "top_n", "type": "number"}]}}},
 {"id": "q2", "name": "Config", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [220, 0],
  "parameters": {"assignments": {"assignments": [
      {"id": "a1", "name": "baseUrl", "type": "string", "value": "https://REPLACE-WITH-YOUR-NOCODB-HOST"},
      {"id": "a2", "name": "tableId", "type": "string", "value": "REPLACE-WITH-TABLE-ID (starts with m)"}]}, "options": {}}},
 {"id": "q3", "name": "Fetch All Pages From NocoDB", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [440, 0],
  "parameters": {
   "method": "GET",
   "url": "={{ $('Config').first().json.baseUrl }}/api/v2/tables/{{ $('Config').first().json.tableId }}/records",
   "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
   "sendQuery": True,
   "queryParameters": {"parameters": [
     {"name": "where", "value": "={{ $('Tool Input').first().json.where || '' }}"},
     {"name": "fields", "value": "ticket_id,issue_proj,issue_type,issue_priority,issue_assignee,issue_status,issue_resolution,issue_created,issue_resolution_date"},
     {"name": "limit", "value": "1000"}]},
   "options": {"pagination": {"pagination": {
     "paginationMode": "updateAParameterInEachRequest",
     "parameters": {"parameters": [{"type": "qs", "name": "offset", "value": "={{ $pageCount * 1000 }}"}]},
     "paginationCompleteWhen": "other",
     "completeExpression": "={{ $response.body.pageInfo.isLastPage }}",
     "limitPagesFetched": True, "maxRequests": 100}}}},
  "credentials": {"httpHeaderAuth": {"id": "", "name": "NocoDB xc-token"}}},
 {"id": "q4", "name": "Aggregate Tickets", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [660, 0],
  "parameters": {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": read("workflows/code/aggregate.js")}},
]
query_conn = {"Tool Input": {"main": [[{"node": "Config", "type": "main", "index": 0}]]},
              "Config": {"main": [[{"node": "Fetch All Pages From NocoDB", "type": "main", "index": 0}]]},
              "Fetch All Pages From NocoDB": {"main": [[{"node": "Aggregate Tickets", "type": "main", "index": 0}]]}}

# ---------- Workflow 3: Create Visual Chart ----------
chart_schema = read("prompts/chart_output_schema.json")
chart_nodes = [
 {"id": "c1", "name": "Chart Request", "type": "n8n-nodes-base.executeWorkflowTrigger", "typeVersion": 1.1, "position": [0, 0],
  "parameters": {"inputSource": "workflowInputs", "workflowInputs": {"values": [{"name": "chart_request", "type": "string"}]}}},
 {"id": "c2", "name": "Chart Config Agent", "type": "@n8n/n8n-nodes-langchain.agent", "typeVersion": 1.7, "position": [240, 0],
  "parameters": {"promptType": "define", "text": "={{ $json.chart_request }}", "hasOutputParser": True,
                 "options": {"systemMessage": read("prompts/chart_agent_system_prompt.md")}}},
 anthropic("Claude Chart Model", [200, 220]),
 {"id": "c4", "name": "Structured Output Parser", "type": "@n8n/n8n-nodes-langchain.outputParserStructured", "typeVersion": 1.2, "position": [400, 220],
  "parameters": {"schemaType": "manual", "inputSchema": chart_schema}},
 {"id": "c5", "name": "Build QuickChart Body", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [560, 0],
  "parameters": {"assignments": {"assignments": [
     {"id": "b1", "name": "body", "type": "object",
      "value": "={{ { chart: $json.output.chart, width: $json.output.width || 700, height: $json.output.height || 420, backgroundColor: 'white', version: '4', format: 'png' } }}"},
     {"id": "b2", "name": "title", "type": "string", "value": "={{ $json.output.chart_title }}"}]}, "options": {}}},
 {"id": "c6", "name": "QuickChart Create", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [780, 0],
  "parameters": {"method": "POST", "url": "https://quickchart.io/chart/create", "sendBody": True,
                 "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json.body) }}", "options": {}}},
 {"id": "c7", "name": "Return Chart Markdown", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [1000, 0],
  "parameters": {"assignments": {"assignments": [
     {"id": "r1", "name": "chart_url", "type": "string", "value": "={{ $json.url }}"},
     {"id": "r2", "name": "markdown", "type": "string", "value": "=![{{ $('Build QuickChart Body').item.json.title }}]({{ $json.url }})"}]}, "options": {}}},
]
chart_conn = {
 "Chart Request": {"main": [[{"node": "Chart Config Agent", "type": "main", "index": 0}]]},
 "Chart Config Agent": {"main": [[{"node": "Build QuickChart Body", "type": "main", "index": 0}]]},
 "Claude Chart Model": {"ai_languageModel": [[{"node": "Chart Config Agent", "type": "ai_languageModel", "index": 0}]]},
 "Structured Output Parser": {"ai_outputParser": [[{"node": "Chart Config Agent", "type": "ai_outputParser", "index": 0}]]},
 "Build QuickChart Body": {"main": [[{"node": "QuickChart Create", "type": "main", "index": 0}]]},
 "QuickChart Create": {"main": [[{"node": "Return Chart Markdown", "type": "main", "index": 0}]]}}

# ---------- Workflow 1: Main chat agent ----------
def tool_wf(node_id, name, tool_name, desc, inputs, pos):
    return {"id": node_id, "name": name, "type": "@n8n/n8n-nodes-langchain.toolWorkflow", "typeVersion": 2.2, "position": pos,
            "parameters": {"name": tool_name, "description": desc,
                           "workflowId": {"__rl": True, "mode": "list", "value": "", "cachedResultName": "SELECT WORKFLOW AFTER IMPORT"},
                           "workflowInputs": {"mappingMode": "defineBelow", "value": inputs, "matchingColumns": [], "schema": [], "attemptToConvertTypes": False, "convertFieldsToString": False}}}
main_nodes = [
 {"id": "m1", "name": "When chat message received", "type": "@n8n/n8n-nodes-langchain.chatTrigger", "typeVersion": 1.1, "position": [0, 0],
  "parameters": {"public": False, "options": {}}},
 {"id": "m2", "name": "Add Context", "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [220, 0],
  "parameters": {"assignments": {"assignments": [
     {"id": "x1", "name": "chatInput", "type": "string", "value": "={{ $json.chatInput }}"},
     {"id": "x2", "name": "sessionId", "type": "string", "value": "={{ $json.sessionId }}"},
     {"id": "x3", "name": "today", "type": "string", "value": "={{ $now.toISODate() }}"}]}, "options": {}}},
 {"id": "m3", "name": "Help Desk Analyst Agent", "type": "@n8n/n8n-nodes-langchain.agent", "typeVersion": 1.7, "position": [440, 0],
  "parameters": {"promptType": "define", "text": "=Today's date: {{ $json.today }}\n\n{{ $json.chatInput }}",
                 "options": {"systemMessage": read("prompts/main_agent_system_prompt.md"), "maxIterations": 15}}},
 anthropic("Claude Chat Model", [380, 240]),
 {"id": "m5", "name": "Window Buffer Memory", "type": "@n8n/n8n-nodes-langchain.memoryBufferWindow", "typeVersion": 1.3, "position": [560, 240],
  "parameters": {"sessionIdType": "customKey", "sessionKey": "={{ $('When chat message received').item.json.sessionId }}", "contextWindowLength": 10}},
 tool_wf("m6", "Query Help Desk Data", "query_helpdesk_data",
   "Fetches the full NocoDB issues table (optionally filtered), aggregates it and returns counts, percentages and resolution-time statistics. Use for every database question.",
   {"where": "={{ $fromAI('where', 'NocoDB where filter such as (issue_priority,eq,High), or empty string for all rows', 'string') }}",
    "group_by": "={{ $fromAI('group_by', 'one of: none, issue_priority, issue_type, issue_proj, issue_assignee, issue_status, issue_resolution, month_created, year_created', 'string') }}",
    "top_n": "={{ $fromAI('top_n', 'number of groups to return, default 20, max 100', 'number') }}"}, [700, 240]),
 tool_wf("m7", "Create Visual Chart", "create_visual_chart",
   "Creates a chart image. Input is a plain-English request that includes the chart type, title and the exact labels and values taken from query_helpdesk_data. Returns markdown for the chart image.",
   {"chart_request": "={{ $fromAI('chart_request', 'Chart type, title, labels and exact numeric values to plot', 'string') }}"}, [860, 240]),
]
main_conn = {
 "When chat message received": {"main": [[{"node": "Add Context", "type": "main", "index": 0}]]},
 "Add Context": {"main": [[{"node": "Help Desk Analyst Agent", "type": "main", "index": 0}]]},
 "Claude Chat Model": {"ai_languageModel": [[{"node": "Help Desk Analyst Agent", "type": "ai_languageModel", "index": 0}]]},
 "Window Buffer Memory": {"ai_memory": [[{"node": "Help Desk Analyst Agent", "type": "ai_memory", "index": 0}]]},
 "Query Help Desk Data": {"ai_tool": [[{"node": "Help Desk Analyst Agent", "type": "ai_tool", "index": 0}]]},
 "Create Visual Chart": {"ai_tool": [[{"node": "Help Desk Analyst Agent", "type": "ai_tool", "index": 0}]]}}

out = R / "workflows"
for fname, name, nodes, conns in [
    ("1_main_help_desk_agent.json", "Help Desk Analyst - Main Chat Agent", main_nodes, main_conn),
    ("2_query_help_desk_data.json", "Query Help Desk Data", query_nodes, query_conn),
    ("3_create_visual_chart.json", "Create Visual Chart", chart_nodes, chart_conn)]:
    (out / fname).write_text(json.dumps(wf(name, nodes, conns), indent=2))
    print("wrote", fname)
