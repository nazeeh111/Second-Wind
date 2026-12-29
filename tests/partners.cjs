// The browser solves the same selection by sorting all sign changes. These
// checks also rebuild the calibration and holdout counts directly from CSVs.
"use strict";
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const W = require("../secondwind/static/partners.js");
const root = path.resolve(__dirname, "..");
const read = (f) => fs.readFileSync(path.resolve(root, f), "utf8");
const json = (f) => JSON.parse(read(f));
const sha = (s) => crypto.createHash("sha256").update(s).digest("hex");
const abs = (x) => (x < 0n ? -x : x);
const compare = ([u, v], [x, y]) => (u * y < x * v ? -1 : u * y === x * v ? 0 : 1);
function ratio(s) {
  const [n, d = 1n] = s.split("/").map(BigInt);
  return [n, d];
}
function exactSum(g, i, j = i, [u, v] = [1n, 1n]) {
  let total = 0n;
  for (let k = 0; k < g.count; k++) total += abs(u * g.errors[i][k] + (v - u) * g.errors[j][k]);
  return [total, v];
}
function prove(panel, pair, record) {
  const { methods, groups } = panel;
  assert.deepEqual(record.pair, [methods[pair.a], methods[pair.b]]);
  assert.deepEqual(record.interval, pair.ok ? [W.show(pair.lo), W.show(pair.hi)] : null);
  assert.equal(record.weight, pair.ok ? W.show(pair.w) : null);
  assert(record.proof.length > 0 && record.proof.length <= 2);
  let lower = [0n, 1n],
    upper = [1n, 1n],
    blocked = false;
  for (const cut of record.proof) {
    const group = groups.find((g) => g.name === cut.group);
    const [left, right, mix] = cut.from;
    const [u, v] = ratio(mix);
    assert(0n <= u && u <= v);
    const aa = group.errors[methods.indexOf(left)],
      bb = group.errors[methods.indexOf(right)];
    let original = 0n,
      first = 0n,
      second = 0n;
    for (let h = 0; h < group.count; h++) {
      const z = u * aa[h] + (v - u) * bb[h];
      original += abs(z);
      const s = z < 0n ? -1n : z > 0n ? 1n : 0n;
      first += s * group.errors[pair.a][h];
      second += s * group.errors[pair.b][h];
    }
    assert(original > v * group.limit);
    assert.deepEqual([first, second, group.limit], [cut.first, cut.second, cut.limit].map(BigInt));
    if (first > group.limit && second > group.limit) blocked = true;
    else if (first > second) {
      const r = [group.limit - second, first - second];
      if (compare(r, upper) < 0) upper = r;
    } else if (first < second) {
      const r = [second - group.limit, second - first];
      if (compare(r, lower) > 0) lower = r;
    }
  }
  assert.equal(!blocked && compare(lower, upper) <= 0, pair.ok);
  if (pair.ok) {
    assert.equal(compare(lower, pair.lo), 0);
    assert.equal(compare(upper, pair.hi), 0);
    for (const w of [lower, upper])
      for (const group of groups) {
        const [num, den] = exactSum(group, pair.a, pair.b, w);
        assert(num <= group.limit * den);
      }
  }
}

function round(s) {
  // Parse the decimal directly. No binary floating point or Math.round.
  const m = /^(-?)([0-9]+)(?:\.([0-9]+))?(?:[eE]([+-]?[0-9]+))?$/.exec(s);
  assert(m, s);
  const f = m[3] || "",
    exp = Number(m[4] || 0) + 6 - f.length;
  let val = BigInt(m[2] + f);
  if (exp >= 0) val *= 10n ** BigInt(exp);
  else {
    const pow = 10n ** BigInt(-exp),
      rem = val % pow;
    val /= pow;
    if (rem * 2n > pow || (rem * 2n === pow && val % 2n === 1n)) val += 1n;
  }
  return m[1] ? -val : val;
}
function panel(rows, names) {
  const groups = ["first", "last"].map((name) => ({
    name,
    count: 0,
    limit: 0n,
    errors: names.map(() => []),
    dnn: 0n,
  }));
  for (const row of rows) {
    const g = groups[row.hour < 12 ? 0 : 1];
    g.count++;
    g.limit += abs(row.ref);
    g.dnn += abs(row.dnn);
    row.errors.forEach((e, k) => g.errors[k].push(e));
  }
  return { methods: names, groups };
}
function risk(groups, i, j = i, w = [1n, 1n]) {
  return groups
    .map((g) => {
      const [n, d] = exactSum(g, i, j, w);
      return g.limit ? [n, d * g.limit] : n ? [1n, 0n] : [1n, 1n];
    })
    .sort(compare)
    .at(-1);
}
const half = [1n, 2n];
function controls(result, d) {
  const { groups, methods } = result.panel;
  const ranked = methods.map((_, i) => [i, risk(groups, i)]).sort((a, b) => compare(a[1], b[1]));
  assert.equal(d.single, ranked[0][0]);
  assert.deepEqual(
    d.failed,
    ranked
      .filter(([, r]) => compare(r, W.one) > 0)
      .map((p) => p[0])
      .sort((a, b) => a - b),
  );
  const fixed = result.pairs
    .map((p) => [p, risk(groups, p.a, p.b, half)])
    .sort((a, b) => compare(a[1], b[1]));
  const chosen = fixed[0];
  assert.deepEqual(
    d.equal,
    chosen && compare(chosen[1], W.one) <= 0 ? [chosen[0].a, chosen[0].b, "1/2"] : null,
  );
  const p = result.best;
  assert.deepEqual(d.pick, p ? [p.a, p.b, W.show(p.w)] : null);
}
function score(groups, d) {
  const pass = (...args) => compare(risk(groups, ...args), W.one) <= 0;
  const single = Array.from({ length: 8 }, (_, i) => pass(i));
  const out = {
    best_single: single[d.single],
    dnn: groups.every((g) => g.dnn <= g.limit),
    none_individual: !single.some(Boolean),
    all_eight: groups.every((g) => {
      let total = 0n;
      for (let k = 0; k < g.count; k++) total += abs(g.errors.reduce((s, col) => s + col[k], 0n));
      return total <= 8n * g.limit;
    }),
  };
  for (const [name, choice] of Object.entries({
    interval: d.pick,
    equal: d.equal,
    same_pair_half: d.pick && [d.pick[0], d.pick[1], "1/2"],
  })) {
    if (!choice) continue;
    const [a, b, w] = choice;
    const ok = pass(a, b, ratio(w)),
      failed = !single[a] && !single[b];
    out[name] = { pass: ok, both_failed: failed, recovered: ok && failed };
  }
  return out;
}
function auditCounts(rows, stats) {
  assert.equal(rows.length, stats.blocks);
  const count = (f) => rows.filter(f).length;
  for (const name of ["interval", "equal", "same_pair_half"]) {
    assert.equal(
      count((c) => c[name]),
      stats[name].attempted,
    );
    for (const k of ["pass", "both_failed", "recovered"])
      assert.equal(
        count((c) => c[name]?.[k]),
        stats[name][k],
      );
  }
  for (const name of ["dnn", "best_single", "none_individual", "all_eight"])
    assert.equal(
      count((c) => c[name]),
      stats[name],
    );
  assert.equal(
    count((c) => c.interval?.recovered && !c.equal?.recovered),
    stats.interval_only,
  );
  assert.equal(
    count((c) => c.equal?.recovered && !c.interval?.recovered),
    stats.equal_only,
  );
  assert.equal(
    count((c) => c.interval?.pass && c.none_individual),
    stats.interval_no_single,
  );
}
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  return value && typeof value === "object"
    ? Object.fromEntries(
        Object.keys(value)
          .sort()
          .map((k) => [k, canonical(value[k])]),
      )
    : value;
}
function study(folder) {
  const check = json("docs/partners-lock.json"),
    frozen = json("results/partners-frozen.json"),
    report = json("results/partners.json");
  assert.equal(sha(read("results/partners-frozen.json")), check.decisions);
  for (const [file, d] of Object.entries(check.files)) assert.equal(sha(read(file)), d);
  const totals = { annual: [], rolling: [] };
  let queries = 0,
    proofs = 0,
    early = 0,
    admissible = 0;
  for (const m of json("docs/partners-inputs.json").files) {
    const raw = read(path.join(folder, path.basename(m.path)));
    assert.equal(sha(raw), frozen.files[m.id]);
    const source = raw.trimEnd().split(/\r?\n/);
    const header = source.shift().split(",");
    const names = header.filter((k) => /^(DNN|LEAR) \d+$/.test(k));
    assert.deepEqual(frozen.methods, names);
    const data = source.map((line, i) => {
      const row = line.split(",");
      const hour = Number(row[0].slice(11, 13));
      assert.equal(hour, i % 24);
      const observed = round(row[1]),
        error = (id) => round(row[header.indexOf(id)]) - observed;
      return { hour, errors: names.map(error), ref: error("LEAR Ensemble"), dnn: error("DNN Ensemble") };
    });
    assert.equal(data.length, 17472);
    for (const [run, n, look, span] of [
      ["rolling", 13, 84, 28],
      ["annual", 1, 364, 364],
    ]) {
      const outcomes = [];
      for (let i = 0; i < n; i++) {
        const split = 364 + i * span;
        const d = frozen.decisions.find((k) => k.market === m.id && k.run === run && k.split === split);
        assert.deepEqual([d.start, d.stop], [split - look, split + span]);
        const before = panel(data.slice(d.start * 24, d.split * 24), names);
        const result = W.search(before);
        const records = json(".work/partners/" + m.id + "-" + run + "-" + split + ".json");
        assert.equal(sha(JSON.stringify(canonical(records))), d.proof_sha256);
        assert.equal(records.length, d.pairs);
        assert.equal(result.pairs.length, d.pairs);
        assert.equal(result.pairs.filter((p) => p.ok).length, d.feasible);
        assert.equal(records.filter((p) => p.probes === 0).length, d.ruled_out);
        result.pairs.forEach((p, k) => prove(before, p, records[k]));
        controls(result, d);
        outcomes.push(score(panel(data.slice(split * 24, d.stop * 24), names).groups, d));
        proofs += records.length;
        early += d.ruled_out;
        admissible += d.feasible;
        queries++;
      }
      auditCounts(outcomes, report[run].markets[m.id]);
      totals[run].push(...outcomes);
    }
  }
  assert.equal(frozen.decisions.length, queries);
  for (const run of Object.keys(totals)) auditCounts(totals[run], report[run].total);
  console.log({ queries, proofs, early, admissible });
}
const parse = (t) => W.search(W.table(t));
const header = "id,group,observed,budget,Left,Right\n";
const point = parse(header + "01,A,0,0,1,-2");
assert.equal(W.show(point.best.w), "2/3");
assert.equal(W.show(point.best.width), "0");
const impossible = parse(header + "01,A,0,1,0,3\n02,B,0,1,3,0");
assert.deepEqual(impossible.pairs[0].blockers, ["A", "B"]);
assert.equal(impossible.best, null);
assert.throws(() => W.evaluate(point, point.panel), /repeats/);
assert.throws(() => W.table(header + "a,A,0,1,2,2\na,A,0,1,2,3"), /unique/);
assert.throws(() => W.table(header + "a,A,0,1,2,1.0000001"), /decimal/);
assert.throws(() => W.table(header + "a,A,0,-1,2,0"), /nonnegative/);
assert.throws(() => W.table(header + "a,A,0,1,2,NaN"), /decimal/);
assert.equal(round("-1.2345665"), -1234566n);
assert.equal(round("0.0000015"), 2n);
const liveTrial = W.evaluate(point, W.table("id,group,observed,budget,Right,Left\n02,A,10,0,8,11"));
assert(liveTrial.recovered);
console.log(
  "Partner limits, exact points, overlapping keys, altered methods and decimal precision checked.",
);
if (process.argv[2] === "--study") study(process.argv[3] || ".work/partners/data");
