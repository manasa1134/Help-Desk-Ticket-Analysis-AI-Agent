# Test plan and status

**Status legend:** PASS (checked by running it), PENDING (not yet run on a live n8n/NocoDB). Nothing below may be marked PASS until you run it.

## Already verified (offline, on the real CSV)
The aggregation code `workflows/code/aggregate.js` was run locally on all 66,691 rows (`tests/run_aggregate_local.js`) and compared with pandas:
- total 66,691, 358 projects, priority counts match, 28,496 rows with valid duration, avg 79.28, median 11.10, max 3,831.97 days, first ticket 2007-04-15, last 2023-03-14, 172 monthly buckets summing to 66,691.

## Live tests (run in n8n chat; expected answers come from the dataset)
| # | Prompt | Expected from data | Status |
|---|---|---|---|
| 1 | How many total tickets are available? | 66,691 | PENDING |
| 2 | Which priority has the highest number of tickets? | unknown (33,965); among set priorities Medium (24,788) | PENDING |
| 3 | Generate a report on High priority tickets. | 4,554 High tickets, 8 report sections | PENDING |
| 4 | Create a bar chart showing ticket distribution by priority. | image with 7 bars matching test 2 numbers | PENDING |
| 5 | Create a line chart showing monthly ticket trends. | line over 172 months, 2007-04 to 2023-03 | PENDING |
| 6 | Which project has the highest number of tickets? | t.n2 with 2,213 | PENDING |
| 7 | What is the average resolution time? | 79.28 days average (median 11.10), based on 28,496 tickets | PENDING |
| 8 | Generate a complete Help Desk Ticket Analysis report with visualizations and actionable recommendations. | all report sections, charts, numbers consistent with above | PENDING |
| 9 | Follow-up: "And what about Medium priority?" right after test 3 | answers about Medium without re-explaining | PENDING |
| 10 | Generate a report for 2016-01-01 to 2016-12-31 (7,053 tickets created that year). | uses a date filter; compare totals with pandas | PENDING |

Test 10 uses a NocoDB date filter such as `(issue_created,gte,exactDate,2016-01-01)~and(issue_created,lte,exactDate,2016-12-31)`. If your column type makes that fail, tell me the error text and I will adjust.

To check any answer yourself: `python3 python/03_Verify_Ticket_IDs.py` and pandas `value_counts()` on the column.
