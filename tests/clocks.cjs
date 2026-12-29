// Independent integer-arithmetic check of the two historical phase discrepancies.
// Work in 2,880,000,000,000 units/day. Half-windows and whole minutes are exact.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { sweep } = require("../secondwind/static/sky.js");
const read = (n) => JSON.parse(fs.readFileSync(n, "utf-8"));
function rows(file) {
  const [first, ...body] = fs
    .readFileSync(file, "utf-8")
    .trim()
    .split(/\r?\n/)
    .map((x) => x.split(","));
  return body.map((a) => Object.fromEntries(first.map((k, i) => [k, a[i]])));
}
const old = rows("inputs/orbits.csv"),
  reference = rows("inputs/clock-sources.csv"),
  data = rows("inputs/photometry.csv");
const report = read("results/clock-sources.json"),
  edition = read("secondwind/data/sky.json");
const U = 2880000000000n;
function units(value) {
  const [left, right = ""] = String(value).split(".");
  assert.ok(right.length <= 9);
  return BigInt(left) * U + 2880n * BigInt(right.padEnd(9, "0"));
}
const absolute = (v) => (v < 0n ? -v : v);
const smaller = (x, y) => (x < y ? x : y);
const gap = (t, p) => {
  const r = absolute(t) % p;
  return smaller(r, p - r);
};
let pairs = 0,
  numbers = 0,
  epochs = 0;
for (const r of reference) {
  const k = report.cases[r.name],
    a = old.find((b) => b.hip === r.hip);
  assert.equal(a.name, r.name);
  const e0 = units(a.epoch_bjd),
    period = units(a.period_days),
    width = units(a.duration_days) / 2n;
  const e = units(r.epoch),
    h = units(r.duration) / 2n;
  assert.equal(period, units(r.period));
  assert.equal(k.old.epoch, Number(a.epoch_bjd));
  assert.equal(k.alternative.epoch, Number(r.epoch));
  assert.equal(k.url, r.source);
  const star = edition.stars.find((s) => s.name === r.name);
  const delta = gap(e - e0, period);
  assert.equal(Number(delta * 24n) / Number(U), k.compared_to_printed.offset_hours);
  for (const level of ["accepted", "flag_zero"]) {
    const v = k[level];
    const d = data.filter(
      (row) => row.hip === r.hip && row.accepted === "1" && (level === "accepted" || row.flag === "0"),
    );
    const obs = d.map((row) => units(row.bjd));
    const samples = d.map((row) => [Number(row.bjd), Number(row.magnitude)]);
    for (const [key, o] of [
      ["printed", "old"],
      ["earlier", "alternative"],
      ["epoch_only", "reference_only"],
    ]) {
      const fit = sweep({ target: star.light.target, points: samples }, k[o]),
        expected = v.screens[key];
      assert.deepEqual(fit.indices, expected.indices);
      assert.equal(fit.verdict, expected.verdict);
      assert.equal(fit.visits, expected.visits);
      assert.ok(Math.abs(fit.tail - expected.tail) < 1e-9);
      assert.ok(Math.abs(fit.depth_mmag - expected.depth_mmag) < 0.0000051);
      pairs++;
    }
    for (const z of v.bounds) {
      const m = BigInt(z.multiple);
      const de = units(r.epoch_error) * m + (BigInt(z.offset_minutes) * U) / 1440n;
      const dp = units(r.period_error) * m;
      const dh = (units(r.duration_error) * m) / 2n;
      assert.ok(period > dp + 2n * (h + dh));
      // Explicitly bound all dates outside the 20,001 cycles enumerated below.
      assert.ok(e - 10001n * (period - dp) + de + h + dh < obs[0]);
      assert.ok(e + 10001n * (period - dp) - de - h - dh > obs.at(-1));
      let count = 0,
        minMargin = null;
      const inside = new Set(),
        possible = new Set();
      for (let i = -10000; i <= 10000; i++) {
        const cycle = BigInt(i);
        const center = e + period * cycle;
        const reach = de + dp * absolute(cycle) + dh;
        if (center + h + reach < obs[0] || center - h - reach > obs.at(-1)) continue;
        count++;
        epochs++;
        const margin = gap(center - e0, period) - width - h - reach;
        minMargin = minMargin === null ? margin : smaller(minMargin, margin);
        for (let n = 0; n < obs.length; n++) {
          const offset = absolute(obs[n] - center);
          if (offset <= h + reach) possible.add(n);
          if (offset + reach < h) inside.add(n);
        }
      }
      assert.deepEqual([...inside], z.must_include);
      assert.deepEqual([...possible], z.could_include);
      assert.equal(count, z.checked_windows);
      assert.equal(minMargin > 0n, z.disjoint);
      assert.ok(Math.abs(Number(minMargin * 24n) / Number(U) - z.conservative_minimum_gap_hours) < 1e-12);
      numbers++;
    }
  }
}
assert.equal(numbers, 16);
assert.equal(pairs, 12);
console.log(
  "Independent check of",
  numbers,
  "error ranges across",
  epochs,
  "cycle comparisons and",
  pairs,
  "source screens.",
);
