// Read the released data, independently score the new repair order and verify each displayed fit.
const assert = require("node:assert/strict");
const fs = require("node:fs");
require("../secondwind/static/policy.js");
const dir = "results/chronological/";
const read = (path) => JSON.parse(fs.readFileSync(path, "utf8"));
const edition = read("secondwind/data/chronology.json");
const rows = edition.rows;
const { columns } = read("inputs/packets.json");
const { stations } = read("inputs/years.json").later;
const bytes = fs.readFileSync("inputs/later.i16");
const [fields, ...csv] = fs
  .readFileSync(dir + "repair-scores.csv", "utf8")
  .trim()
  .split("\n")
  .map((s) => s.split(","));
const names = fields.slice(1);
assert.equal(names.length, 14);
assert.equal(rows.length, csv.length);
const models = names.map((name) => read(dir + "weights/" + name + ".json"));
let count = 0;
for (const [index, r] of rows.entries()) {
  assert.equal(csv[index][0], r.signature);
  const number = Number(r.id.split(" · ").at(-1));
  const start =
    ((stations.indexOf(r.site) * columns.length + columns.indexOf(r.channel)) * 68 + number) * 256;
  const words = Array.from({ length: 128 }, (_, i) => bytes.readInt16LE(start + 2 * i));
  for (const [m, name] of names.entries()) {
    const actual = WindPolicy.score(models[m], words, r.old);
    const reviewed = Number(csv[index][m + 1]);
    assert.ok(Math.abs(actual.repair - reviewed) < 1.1e-7);
    ++count;
    const view = name === "initial" ? r : r.updates[name];
    if (view) {
      assert.equal(view.repair, reviewed);
      assert.ok(Math.abs(actual.interaction - view.interaction) < 1.1e-7);
    }
  }
  assert.equal(r.actual_joint, Number(r.combined <= 96 && r.position > 96 && r.scale > 96));
  assert.equal(r.actual_repair, Number(r.first <= 96));
}
const checks = read(dir + "neighbor-control.json").methods;
for (const [name, v] of Object.entries(edition.controls)) {
  for (const [pct, hit] of Object.entries(v)) {
    assert.equal(hit, checks[name].budgets[pct].neighbors.joint_only);
  }
}
console.log("Verified", count, "repair predictions and the feedback controls shown by the reader.");
