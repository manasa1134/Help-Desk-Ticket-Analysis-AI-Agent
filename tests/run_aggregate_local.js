// Runs workflows/code/aggregate.js outside n8n against rows exported from the real CSV.
// Usage: node tests/run_aggregate_local.js rows.json '{"group_by":"issue_priority","top_n":20}'
const fs = require('fs');
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const params = JSON.parse(process.argv[3] || '{}');
const code = fs.readFileSync(__dirname + '/../workflows/code/aggregate.js', 'utf8');
// emulate pagination: 1000 rows per "page" item, like the HTTP Request node
const pages = [];
for (let i = 0; i < rows.length; i += 1000) pages.push({ json: { list: rows.slice(i, i + 1000) } });
const $ = (name) => ({ first: () => ({ json: params }) });
const $input = { all: () => pages };
const fn = new Function('$', '$input', code);
console.log(JSON.stringify(fn($, $input)[0].json, null, 2));
