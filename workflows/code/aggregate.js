// n8n Code node: "Aggregate Tickets"  (Mode: Run Once for All Items, Language: JavaScript)
// Input : one item per NocoDB page, shape { list: [...rows], pageInfo: {...} }
// Params: read from the node named "Tool Input" (the Execute Workflow Trigger)
const params = $('Tool Input').first().json;
const groupBy = (params.group_by || 'none').trim();
const topN = Math.min(Math.max(parseInt(params.top_n || 20, 10) || 20, 1), 100);
const where = params.where || '';

// ---- 1. flatten all pages into one array of rows ----
const rows = [];
for (const item of $input.all()) {
  const list = item.json.list || [];
  for (const r of list) rows.push(r);
}

// ---- helpers ----
const parseDate = (s) => {
  if (s === null || s === undefined || s === '') return null;
  const t = Date.parse(String(s).replace(' ', 'T'));
  return Number.isNaN(t) ? null : t;
};
const DAY = 86400000;
const median = (a) => {
  if (!a.length) return null;
  const s = [...a].sort((x, y) => x - y);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};
const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null);
const r2 = (x) => (x === null ? null : Math.round(x * 100) / 100);

const keyOf = (r) => {
  if (groupBy === 'none') return 'ALL';
  if (groupBy === 'month_created') {
    const t = parseDate(r.issue_created);
    return t === null ? 'missing' : new Date(t).toISOString().slice(0, 7);
  }
  if (groupBy === 'year_created') {
    const t = parseDate(r.issue_created);
    return t === null ? 'missing' : new Date(t).toISOString().slice(0, 4);
  }
  const v = r[groupBy];
  return v === null || v === undefined || v === '' ? 'missing' : String(v);
};

// ---- 2. aggregate ----
const groups = new Map();
const allDurations = [];
const longest = [];
let unresolved = 0;
let minCreated = null, maxCreated = null;

for (const r of rows) {
  const c = parseDate(r.issue_created);
  const e = parseDate(r.issue_resolution_date);
  if (c !== null) {
    if (minCreated === null || c < minCreated) minCreated = c;
    if (maxCreated === null || c > maxCreated) maxCreated = c;
  }
  if (e === null) unresolved++;
  let days = null;
  if (c !== null && e !== null && e >= c) days = (e - c) / DAY;

  const k = keyOf(r);
  if (!groups.has(k)) groups.set(k, { count: 0, durations: [] });
  const g = groups.get(k);
  g.count++;
  if (days !== null) {
    g.durations.push(days);
    allDurations.push(days);
    longest.push({ id: (r.ticket_id ?? r.id), project: r.issue_proj, priority: r.issue_priority, days });
  }
}

let out = [...groups.entries()].map(([key, g]) => ({
  key,
  count: g.count,
  pct_of_total: rows.length ? r2((g.count / rows.length) * 100) : null,
  resolved_with_duration: g.durations.length,
  avg_resolution_days: r2(avg(g.durations)),
  median_resolution_days: r2(median(g.durations)),
}));
// time series sorted chronologically, everything else by count desc
if (groupBy === 'month_created' || groupBy === 'year_created') out.sort((a, b) => a.key.localeCompare(b.key));
else out.sort((a, b) => b.count - a.count);
const distinct = out.length;
if (groupBy !== 'month_created' && groupBy !== 'year_created') out = out.slice(0, topN);

longest.sort((a, b) => b.days - a.days);

return [{
  json: {
    filter_used: where || '(none: whole table)',
    group_by: groupBy,
    total_rows_matched: rows.length,
    distinct_groups: distinct,
    groups_returned: out.length,
    groups: out,
    unresolved_rows_no_resolution_date: unresolved,
    resolution_overall: {
      rows_with_valid_duration: allDurations.length,
      avg_days: r2(avg(allDurations)),
      median_days: r2(median(allDurations)),
      max_days: allDurations.length ? r2(Math.max(...allDurations)) : null,
    },
    longest_10: longest.slice(0, 10).map((x) => ({ ...x, days: r2(x.days) })),
    first_created: minCreated === null ? null : new Date(minCreated).toISOString(),
    last_created: maxCreated === null ? null : new Date(maxCreated).toISOString(),
    note: 'Durations use issue_resolution_date minus issue_created; rows without a valid resolution date are excluded from duration stats and counted as unresolved.',
  },
}];
