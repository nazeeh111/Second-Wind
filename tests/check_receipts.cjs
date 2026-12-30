"use strict";
const E = require("../secondwind/static/early.js");
const V = require("../secondwind/static/verify.js");
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path");
const folder = path.resolve(__dirname, "..", ".work", "arrival");
const parse = V.parse;
const text =
  "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13";
async function unit() {
  const table = E.parse(text),
    first = E.analyze(table);
  const screen = await E.receipt(table, first);
  const shape = await E.mapReceipt(table, first, E.region(table, [0, 1]));
  const design = await E.designReceipt(table, first, E.design(table));
  const verify = (doc) => V.verify(table, parse(JSON.stringify(doc)));
  assert.equal((await verify(screen)).state, "open");
  assert.equal((await verify(shape)).inner, 4);
  assert.equal((await verify(design)).rule_out.cost, 1);
  for (const [original, change] of [
    [screen, (r) => (r.prior.tests[0][2] = "0")],
    [screen, (r) => (r.worst.tests[0][0] = 30)],
    [screen, (r) => (r.input = "wrong")],
    [screen, (r) => (r.question.possible.low = "0")],
    [screen, (r) => (r.question.guaranteed.at_low.weights = ["1", "0"])],
    [screen, (r) => (r.question.possible.cuts = [])],
    [shape, (r) => r.possible.vertices.reverse()],
    [shape, (r) => (r.guaranteed.cuts = [])],
    [shape, (r) => (r.guaranteed.cuts[0].mass = ["0"])],
    [shape, (r) => (r.guaranteed.vertices[0].at[2] = "-1")],
    [shape, (r) => r.ids.reverse()],
    [design, (r) => (r.reopen.readings[0][1] = "55")],
    [design, (r) => (r.rule_out.readings[0][1] = "48")],
    [design, (r) => (r.rule_out.cost = 1)],
    [design, (r) => (r.blends[0].weights = ["1", "0"])],
  ]) {
    const bad = structuredClone(original);
    change(bad);
    await assert.rejects(verify(bad));
  }
  assert.throws(() => parse('{"a":2,"\\u0061":3}'));
  assert.throws(() => parse('{"number":1.0000000000000000001}'));
  for (const [v, s] of [
    ["48", "reopened"],
    ["53", "blocked"],
    ["49..50", "open"],
  ]) {
    const t = E.update(table, [["A7", v]]);
    assert.equal((await V.verify(t, await E.receipt(t, E.analyze(t)))).state, s);
  }
  const prior = E.parse(text.replace(",54,", ",50,").replace(",8,", ",10,"));
  assert.equal((await V.verify(prior, await E.receipt(prior, E.analyze(prior)))).state, "already");
  console.log("Independent reader accepted all verdicts and rejected 17 malformed proofs.");
}
async function study() {
  const log = (name) =>
    fs
      .readFileSync(path.join(folder, name + ".jsonl"), "utf8")
      .trimEnd()
      .split("\n");
  let n = 0;
  for (const prefix of ["", "transfer-"]) {
    for (const line of log(prefix + "browser-proofs")) {
      const obj = JSON.parse(line);
      const out = await V.verify(E.parse(obj.csv), parse(JSON.stringify(obj.certificate)));
      assert.equal(out.state, obj.certificate.state);
      n++;
    }
  }
  const maps = log("map-proofs");
  for (const [i, line] of log("maps").entries()) {
    const src = JSON.parse(line),
      cert = parse(maps[i]);
    const out = await V.verify(E.parse(src.csv), cert);
    assert.equal(out.inner, src.shape.guaranteed.length);
    assert.equal(out.outer, src.shape.possible.length);
    n++;
  }
  for (const line of log("designs")) {
    const item = JSON.parse(line),
      record = await V.verify(E.parse(item.csv), parse(JSON.stringify(item.proof)));
    for (const field of ["reopen", "rule_out"]) assert.deepEqual(record[field], item.result[field]);
    n++;
  }
  assert.equal(n, 2190);
  console.log(n, "certificates checked without calling an optimizer.");
}
unit()
  .then(() => (process.argv.includes("--study") ? study() : null))
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
