# Architecture

```
USER -> n8n Chat Trigger -> Add Context (Edit Fields) -> AI Agent (Claude)
                                                     |-- Window Buffer Memory (key = chat sessionId)
                                                     |-- Tool: query_helpdesk_data  -> Workflow 2
                                                     |-- Tool: create_visual_chart  -> Workflow 3
Workflow 2: Execute Workflow Trigger -> Config (Edit Fields) -> HTTP Request (NocoDB, paginated 1000/page) -> Code (aggregate)
Workflow 3: Execute Workflow Trigger -> AI Agent (Claude) + Structured Output Parser -> Edit Fields -> HTTP Request (QuickChart /chart/create) -> Edit Fields (markdown image)
```

## Where this differs from the reference-video design (on purpose, explained)
| Reference design | This implementation | Why |
|---|---|---|
| Agent calls a NocoDB tool directly | Agent calls `query_helpdesk_data` (Workflow 2), which calls the NocoDB REST API | NocoDB returns at most 1,000 rows per request. The table has 66,691 rows, so the LLM cannot be trusted to page through them. Workflow 2 pages through everything (about 67 requests) and aggregates in code, so the model only sees summary numbers. This removes the "only first 50 rows" failure. |
| Chart agent "retrieves data" | Chart agent only receives labels and values from the main agent | Numbers always come from Workflow 2's output; the chart agent is told never to invent data. |

All six required technologies are still used: NocoDB, n8n, Claude, QuickChart, Window Buffer Memory, chat interface. No SQL is used.

## Resolution-time definition
`issue_resolution_date - issue_created` in days, for rows where both dates exist and the result is >= 0. On the full dataset this gives 28,496 rows, average 79.28, median 11.10, maximum 3,831.97 days, matching the earlier Python/Power BI analysis. 37,460 rows have no resolution date (unresolved).
