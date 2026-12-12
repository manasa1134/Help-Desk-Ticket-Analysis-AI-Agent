# Column schema (read from `cleaned_issues.csv`, 66,691 rows x 58 columns)

Identifiers and descriptive fields:
`id` (float in CSV, e.g. 11887.0), `started`, `ended`, `issue_num` (float), `issue_proj`, `issue_reporter`, `issue_assignee`, `issue_contr_count`, `issue_type`, `issue_priority`, `issue_created`, `issue_resolution_date`, `issue_resolution`, `issue_status`, `issue_comments_count`, `last_change_date`

Workflow time-in-status columns (float days) and event counts (integer), one pair per status:
`wf_<status>` / `wfe_<status>` for: in_review, deployment, resolved, open, monitoring, done, pending_customer_approval, rejected, testing_monitoring, in_progress, reopened, to_do, validation, resolved_under_monitoring, closed, waiting, cancelled, under_review, approved, pending_deployment

Totals: `wf_total_time`, `processing_steps`

## Facts verified against the file
- Date format: `2016-01-06 08:23:43+00:00` (UTC). Earliest `issue_created` 2007-04-15, latest 2023-03-14.
- `issue_priority`: unknown (33,965), Medium (24,788), High (4,554), Highest (2,084), Blocker (656), Low (560), Lowest (84). Note lowercase `unknown`.
- `issue_assignee` has the value `Unassigned` (31,047 rows).
- `issue_type` top values: Ticket 45,275, Service 5,300, Subtask 4,746, Story 4,538, HD Service 1,686.
- `issue_status` top values: closed 56,344, done 9,714, waiting 218.
- 29,231 rows have an `issue_resolution_date`; 28,496 of them give a valid non-negative duration (the figure behind avg 79.28 / median 11.1 / max 3,831.97 days).
- `id` is unique (66,691). `issue_proj` has 358 distinct values.

After importing into NocoDB, confirm the data type NocoDB chose for each column (see SETUP_GUIDE step 1.6). Date columns should be DateTime, or at minimum text in the format above.

## Name change when loading into NocoDB
NocoDB adds its own primary key called `Id`, which collides with the CSV column `id`. `python/upload_to_nocodb.py` therefore loads `id` as **`ticket_id`**. All workflows use `ticket_id`.

## Data quality findings (checked on the CSV)
- 16,595 rows have no parseable `issue_created`; they show up as "missing" in monthly/yearly trends.
- Tickets per creation year: 2007 457, 2008 1,103, 2009 2,157, 2010 3,133, 2011 2,966, 2012 3,071, 2013 2,442, 2014 2,845, 2015 5,543, 2016 7,053, 2017 5,524, 2018 1,212, **2019 2, 2020 7**, 2021 4,284, 2022 6,542, 2023 1,755. The 2019-2020 gap is a data gap.
