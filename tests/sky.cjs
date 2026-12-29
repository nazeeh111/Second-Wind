const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { sweep } = require("../secondwind/static/sky.js");
const read = (p) => JSON.parse(fs.readFileSync(path.join(__dirname, "..", p), "utf8"));
const data = read("secondwind/data/sky.json");
const results = read("results/sky.json"),
  other = read("results/epoch.json");
let count = 0;
function compare(light, orbit, expected) {
  const z = sweep(light, orbit);
  const descr = light.target + " " + orbit.period;
  for (const key of ["visits", "indices", "points", "verdict"])
    assert.deepEqual(z[key], expected[key], descr + " " + key);
  for (const key of ["depth_mmag", "tail", "coverage", "robust5", "score"]) {
    const diff = Math.abs(z[key] - expected[key]);
    assert.ok(
      (z[key] === null) === (expected[key] === null) &&
        diff <= (key === "depth_mmag" ? 5.1e-6 : key === "score" ? 5.1e-7 : 1e-9),
      [descr, key, z[key], expected[key]].join(" "),
    );
  }
  count++;
}
for (const mode of ["accepted", "flag_zero"]) {
  const result = results[mode];
  for (const star of data.stars) {
    const light =
      mode === "accepted"
        ? star.light
        : { ...star.light, points: star.good.map((i) => star.light.points[i]) };
    compare(light, star.orbit, result.cases[star.name]);
    for (const ctrl of result.controls.filter((s) => s.star === star.name)) {
      const fake = { ...data.stars.find((s) => s.name === ctrl.timing).orbit, target: star.light.target };
      compare(light, fake, ctrl);
    }
    if (light.target === "HIP 7562")
      for (const comp of other[mode].comparisons)
        for (const row of Object.values(comp.checks)) compare(light, row.orbit, row.result);
  }
}
assert.equal(count, 186);
const schedules = read("results/schedule.json");
const diagnostic = read("results/clock-diagnostic.json");
for (const mode of ["accepted", "flag_zero"]) {
  const group = schedules[mode];
  for (const star of data.stars) {
    const expected = diagnostic[mode][star.name];
    const light =
      mode === "accepted"
        ? star.light
        : { ...star.light, points: star.good.map((i) => star.light.points[i]) };
    const update = star.schedule.orbit;
    assert.deepEqual(update, schedules.records[star.name].orbit);
    compare(light, update, group.cases[star.name]);
    for (const ctrl of group.controls.filter((c) => c.star === star.name)) {
      const orbit = { ...schedules.records[ctrl.timing].orbit, target: light.target };
      compare(light, orbit, ctrl);
    }
    const c = require("../secondwind/static/sky.js").contrast(light, star.orbit, update);
    assert.deepEqual(c.minimal, expected.minimal);
    assert.equal(c.cycles, expected.cycles);
    assert.ok(Math.abs(c.offset_hours - expected.offset_hours) < 1e-8);
    c.tests.forEach((t, j) => {
      assert.deepEqual(t.orbit, expected.tests[j].orbit);
      compare(light, t.orbit, expected.tests[j].result);
    });
  }
}
assert.equal(count, 492);
assert.throws(() => sweep(data.stars[0].light, data.stars[1].orbit), /different stars/);
console.log("Independent transit sweep agrees on", count, "matched, permuted and follow-up comparisons.");
