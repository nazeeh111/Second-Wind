"use strict";
const w = require("../secondwind/static/early.js");
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path");
const root = path.join(__dirname, "..", ".work", "arrival");
const sample =
  "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13\n";

async function exercises() {
  const t = w.parse(sample);
  assert.equal(w.csv(t), sample);
  const result = w.analyze(t);
  assert.equal(result.index, 0);
  assert.equal(result.state, "open");
  assert.equal(result.q.possible.low, "29000000");
  assert.equal(result.q.possible.high, "51000000");
  assert.equal(result.q.guaranteed.low, "39000000");
  assert.equal(result.q.guaranteed.high, "49000000");
  assert.deepEqual(result.effort, { pass: { cost: 1, count: 1 }, block: { cost: 1, count: 1 } });
  for (const [value, state] of [
    ["28.999999", "blocked"],
    ["29", "open"],
    ["38.999999", "open"],
    ["39", "reopened"],
    ["49", "reopened"],
    ["49.000001", "open"],
    ["51", "open"],
    ["51.000001", "blocked"],
  ]) {
    const after = w.update(t, [["A7", value]]);
    assert.equal(w.analyze(after).state, state);
  }
  const receipt = await w.receipt(t, result);
  assert.equal(receipt.input, "1a9f9953a14f9dd36139152db7125f8c61544c73be5d61ac67aa49428f8200b9");
  const collision = w.parse(sample.replace("Laser", "Panel"));
  const redo = await w.request(collision, [0]);
  assert.ok(redo.startsWith("id,Panel,panel_code\n"));
  assert.equal((await w.responses(collision, redo.replace("A7,,", "A7,48,"))).rows[0].trial[0], 48000000n);
  const req = await w.request(t, [0]);
  assert(req.startsWith("id,Laser,panel\nA7,,"));
  assert.equal(w.analyze(await w.responses(t, req.replace("A7,,", "A7,48,"))).state, "reopened");
  await assert.rejects(w.responses(t, req.replace("A7,,", "A7,48,x")), /another/);
  assert.throws(() => w.update(t, [["A7", "56"]]), /contradict/);
  assert.throws(() => w.parse(sample.replace("B2", "A7")), /Repeated/);
  assert.throws(() => w.parse(sample.replace("54,", "?, ")));
  const wildcard = w.parse(sample.replace("25..55", "?").replace("11..13", "?"));
  assert.equal(w.analyze(wildcard).q.guaranteed.kind, "unbounded");
  const point = w.parse("id,actual,budget,A,B\nid1,0,0,1,-2");
  assert.deepEqual(w.analyze(point).extra.weights, [2n, 1n]);
  const big = w.parse(
    "id,observed,budget,A,B\nlong,999999999999.999998,0,999999999999.999997,999999999999.999999",
  );
  assert.equal(w.analyze(big).state, "reopened");
  assert.equal(w.csv(w.parse(w.csv(big))), w.csv(big));
  console.log("Browser arithmetic, integrity checks, handoff and decision endpoints passed.");
}

async function audit() {
  const transfer = process.argv.includes("--transfer");
  const prefix = transfer ? "transfer-" : "";
  const list = fs
    .readFileSync(path.join(root, prefix + "browser.jsonl"), "utf8")
    .trimEnd()
    .split("\n");
  const proofs = [];
  let trials = 0,
    exits = 0,
    questions = 0,
    consumed = 0;
  for (const line of list) {
    const { csv, actual, expected } = JSON.parse(line);
    const t = w.parse(csv);
    const initial = w.analyze(t);
    const certificate = await w.receipt(t, initial);
    proofs.push(JSON.stringify({ certificate, csv }));
    if (initial.q) questions++;
    const reveal = (panel, picks) =>
      w.update(
        panel,
        picks.map((i) => [t.rows[i].id, actual[i]]),
      );
    const full = reveal(
      t,
      t.rows.map((r, i) => i),
    );
    assert.equal(w.decide(w.setup(full)).state, expected.state);
    if (expected.state === "already") {
      assert.equal(initial.state, "already");
      continue;
    }
    for (const [name, score] of Object.entries(expected.scores)) {
      let next = t;
      const policy = name === "proof";
      for (let k = 0; k < score.rows.length; k += 4) {
        const problem = w.setup(next),
          d = w.decide(problem);
        assert.equal(d.state, "open", name + " stopped too late");
        const picks = score.rows.slice(k, k + 4);
        assert.equal(picks.length, Math.min(4, problem.pending.length));
        if (policy) {
          assert.deepEqual(w.rank(problem, d).order.slice(0, 4), picks);
          consumed += picks.length;
        }
        next = reveal(next, picks);
        trials++;
      }
      const outcome = w.decide(w.setup(next));
      assert.equal(outcome.state, expected.state, name + " stopped too early");
      exits++;
    }
  }
  assert.equal(list.length, transfer ? 1024 : 228);
  fs.writeFileSync(path.join(root, prefix + "browser-proofs.jsonl"), proofs.join("\n") + "\n", {
    mode: 0o600,
  });
  console.log({ panels: list.length, trials, exits, questions, consumed });
}
exercises()
  .then(() => (process.argv.some((x) => ["--study", "--transfer"].includes(x)) ? audit() : null))
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
