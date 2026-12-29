// Check the score file without importing the forecasting script or reading the outcomes.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { createHash } = require("node:crypto");
require("../secondwind/static/policy.js");
const base = "results/chronological/";
const read = (file) => JSON.parse(fs.readFileSync(file, "utf8"));
const { columns } = read("inputs/packets.json");
const { stations } = read("inputs/years.json").later;
const frozen = read(base + "frozen.json");
const block = fs.readFileSync("inputs/later.i16");
const [names, ...lines] = fs
  .readFileSync(base + "scores.csv", "utf8")
  .trim()
  .split("\n")
  .map((v) => v.split(","));
assert.equal(lines.length, 898);
const records = lines.map((parts) => Object.fromEntries(parts.map((v, j) => [names[j], v])));
const models = Object.fromEntries(
  fs
    .readdirSync(base + "weights")
    .filter((s) => s.endsWith(".json"))
    .sort()
    .map((name) => [name.slice(0, -5), read(base + "weights/" + name)]),
);
assert.equal(Object.keys(models).length, 14);
let n = 0;
for (const row of records) {
  const ix =
    ((stations.indexOf(row.site) * columns.length + columns.indexOf(row.channel)) * 68 + Number(row.packet)) *
    256;
  const payload = block.subarray(ix, ix + 256);
  assert.equal(createHash("sha256").update(payload).digest("hex"), row.signature);
  const words = Array.from({ length: 128 }, (_, j) => payload.readInt16LE(2 * j));
  for (const [name, model] of Object.entries(models)) {
    const pred = WindPolicy.score(model, words, Number(row.old));
    const columns = name === "initial" ? ["interaction", "repair"] : [name];
    for (const k of columns) {
      const diff = Math.abs(Number(row[k]) - pred[k === "repair" ? "repair" : "interaction"]);
      assert.ok(diff < 1.1e-7, [row.site, row.channel, row.packet, k, diff].join(" "));
      n++;
    }
  }
}
for (const method of frozen.methods) {
  const order = [...records].sort(
    (a, b) =>
      Number(b[method]) - Number(a[method]) ||
      (method === "divisor" ? Number(a.old) - Number(b.old) : 0) ||
      (a.signature < b.signature ? -1 : a.signature > b.signature ? 1 : 0),
  );
  assert.deepEqual(
    order.slice(0, Math.ceil(0.1 * order.length)).map((e) => e.signature),
    frozen.selections[method],
  );
}
console.log(
  "Independent verification of",
  n,
  "chronological model scores and",
  frozen.methods.length,
  "top lists.",
);
