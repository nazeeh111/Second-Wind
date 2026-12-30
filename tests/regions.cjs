"use strict";
// Run the browser projection on the measured cases. The machine verifier
// then recomputes all supporting lines without using the browser solver.
const w = require("../secondwind/static/early.js");
const fs = require("node:fs"),
  path = require("node:path");
const assert = require("node:assert/strict");
const base = path.join(__dirname, "..", ".work/arrival");
const raw =
  "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13\n";
const t = w.parse(raw),
  d = w.region(t, [0, 1]);
assert.equal(w.region(t, [0, 1], 0), null);
assert.throws(() => w.region(t, [0, 0]));
assert.deepEqual(w.slice(d.guaranteed, 50000000n), [11000000n, 12000000n]);
for (let x = 25n; x <= 55n; x++)
  for (let y = 110n; y <= 130n; y++) {
    const a = x * 1000000n,
      b = y * 100000n;
    const predicted = x * 10n + 5n * y >= 940n && x * 10n + y <= 620n ? "reopened" : "blocked";
    assert.equal(w.predict(d, a, b), predicted);
    const s = w.slice(d.guaranteed, a);
    assert.equal(Boolean(s && s[0] <= b && b <= s[1]), predicted === "reopened");
  }
for (const [extra, n] of [
  ["", 2],
  ["C,Z,0,0,1,-1\n", 1],
  ["C,Z,0,0,1,-1..1\n", 0],
]) {
  const p = w.parse("id,group,observed,budget,Old,New\nA,X,0,0,1,-2..2\nB,Y,0,0,-1,-2..2\n" + extra);
  assert.equal(w.vertices(w.region(p, [0, 1]).guaranteed).length, n);
}
console.log("All 651 analytic decisions and slices, degeneracies and solver limits passed.");
async function verify() {
  const cases = fs.readFileSync(path.join(base, "maps.jsonl"), "utf8").trim().split("\n").map(JSON.parse);
  const proofs = [];
  for (const c of cases) {
    const table = w.parse(c.csv);
    const initial = w.analyze(table, null, false);
    assert.deepEqual(initial.order.slice(0, 2), c.indices);
    const region = w.region(table, c.indices);
    for (const key of ["possible", "guaranteed"])
      assert.deepEqual(
        region[key].vertices.map((k) => k.at),
        c.shape[key],
      );
    assert.equal(w.predict(region, ...c.values.map(BigInt)), c.result);
    proofs.push(JSON.stringify(await w.mapReceipt(table, initial, region)));
  }
  assert.equal(cases.length, 136);
  fs.writeFileSync(path.join(base, "map-proofs.jsonl"), proofs.join("\n") + "\n", { mode: 0o600 });
  console.log(proofs.length, "real-data maps and classifications agreed.");
}
if (process.argv.includes("--study"))
  verify().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
