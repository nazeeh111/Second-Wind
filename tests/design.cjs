"use strict";
// Optional --study replay requires lab.design_study and the private trace.
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path");
const E = require("../secondwind/static/early.js");
const folder = path.join(__dirname, "..", ".work/arrival");
const basic = E.parse(
  "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13",
);
const shape = E.region(basic, [0, 1]);
const two = E.parse("id,group,observed,budget,cost,A,B\na,Warm,0,0,4,1,-2..2\nb,Cold,0,0,3,-1,-2..2");
const planned = E.design(two);
assert.deepEqual(planned.report.reopen.cases.sort(), ["a", "b"]);
assert.equal(planned.report.reopen.status, "minimum");
assert.equal(planned.report.reopen.cost, 7);
assert.equal(planned.report.rule_out.cost, 3);
assert.equal(E.design(basic, 0).report.reopen.status, "incomplete");
assert.throws(() => E.design(E.parse(E.csv(two).replace("-2..2", "?"))));
for (let x = 25n; x <= 55n; x++)
  for (let y = 110n; y <= 130n; y++) {
    const a = x * 1000000n,
      b = y * 100000n;
    if (E.predict(shape, a, b) === "reopened") {
      const [u, v] = E.mapBlend(basic, shape, a, b);
      assert.ok(u >= 0n && v > 0n);
      for (const [before, after, target] of [
        [54n * E.scale, a, 50n * E.scale],
        [8n * E.scale, b, 10n * E.scale],
      ]) {
        const gap = before * u + after * v - target * (u + v);
        assert.ok(gap >= (u + v) * -E.scale && gap <= (u + v) * E.scale);
      }
    } else {
      const [i, j, c] = E.mapExclusion(basic, shape, a, b);
      assert.ok(i * a + j * b + c > 0n);
      for (const [x, y, d] of E.vertices(shape.possible)) assert.ok(i * x + j * y + c * d <= 0n);
    }
  }
const segment = E.region(two, [0, 1]);
assert.deepEqual(E.mapBlend(two, segment, -500000n, 500000n), [1n, 2n]);
console.log("Verified direct recipes and exclusions at 651 points and priced a complementary pair.");
async function verify() {
  const log = fs.readFileSync(path.join(folder, "designs.jsonl"), "utf8").trim().split("\n");
  const proofs = [];
  for (const line of log) {
    const item = JSON.parse(line),
      t = E.parse(item.csv),
      initial = E.analyze(t, null, false);
    const plan = E.design(t);
    assert.deepEqual(plan.report, item.result, item.name + " at " + item.round);
    const proof = await E.designReceipt(t, initial, plan);
    assert.deepEqual(proof, item.proof);
    proofs.push(JSON.stringify(proof));
  }
  assert.equal(proofs.length, 802);
  fs.writeFileSync(path.join(folder, "design-proofs.jsonl"), proofs.join("\n") + "\n", { mode: 0o600 });
  console.log(proofs.length, "independent design computations matched all prices and evidence.");
}
if (process.argv.includes("--study"))
  verify().catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
