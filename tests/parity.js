const R = require("../web/router.js"), fs = require("fs"), assert = require("assert");
const n = new R.Net(JSON.parse(fs.readFileSync("web/data/network.json"))), cases = JSON.parse(fs.readFileSync("tests/parity_cases.json"));
let bad = 0;
for (const c of cases) { const r = n.plan(c.o, c.d, c.t); if (c.err) { if (!r.error) bad++; continue; }
  for (const k of ["fastest", "fewest", "cheapest"]) { const [a, f, kk] = c[k]; if (Math.abs(r[k].arrive - a) > 1e-6 || r[k].fare !== f || r[k].k !== kk) bad++; } }
console.log(cases.length, "cases, mismatches:", bad); process.exit(bad ? 1 : 0);
