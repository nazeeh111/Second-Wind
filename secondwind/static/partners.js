"use strict";
// Independent exact solver for the offline notebook. Each absolute residual
// contributes a straight line until it changes sign. Sweep those changes in
// order to recover the full admissible interval for every operating group.
(() => {
  const abs = (x) => (x < 0n ? -x : x);
  const sign = (x) => (x < 0n ? -1n : x > 0n ? 1n : 0n);
  const requireValue = (ok, message) => {
    if (!ok) throw Error(message);
  };
  const cmp = (a, b) => Number(sign(a[0] * b[1] - a[1] * b[0]));
  const zero = [0n, 1n],
    one = [1n, 1n];
  function frac(a, b) {
    requireValue(b !== 0n, "Undefined mixing fraction.");
    if (b < 0n) return frac(-a, -b);
    let u = abs(a),
      v = b;
    while (v) [u, v] = [v, u % v];
    return [a / u, b / u];
  }
  const add = (x, y) => frac(x[0] * y[1] + y[0] * x[1], x[1] * y[1]);
  const sub = (x, y) => add(x, [-y[0], y[1]]);
  const midpoint = (x, y) => {
    const [n, d] = add(x, y);
    return frac(n, 2n * d);
  };
  const show = ([n, d]) => (d === 1n ? String(n) : String(n) + "/" + String(d));
  const number = ([n, d]) => Number(n) / Number(d);
  const scale = 1000000n;
  const safeLabel = /^[A-Za-z0-9][A-Za-z0-9 ._:+/-]{0,79}$/;
  function units(s, line) {
    const match = /^([+-]?)([0-9]{1,12})(?:\.([0-9]{1,6}))?$/.exec(s);
    requireValue(match, "Row " + line + " needs ordinary decimals with at most six fractional digits.");
    return (
      (match[1] === "-" ? -1n : 1n) * (BigInt(match[2]) * scale + BigInt((match[3] || "").padEnd(6, "0")))
    );
  }

  function table(text) {
    requireValue(typeof text === "string" && text.length <= 8000000, "Use a table of at most 8 MB.");
    const lines = text
      .replace(/^\uFEFF/, "")
      .replace(/\r\n?/g, "\n")
      .replace(/\n+$/, "")
      .split("\n");
    requireValue(lines.length >= 2 && lines.length <= 20001, "Use 1 to 20,000 observations.");
    const cells = (line) => line.split(",").map((s) => s.trim());
    const header = cells(lines.shift());
    const methods = header.slice(4);
    const target = header[3];
    requireValue(
      header.slice(0, 3).join(",") === "id,group,observed" && ["reference", "budget"].includes(target),
      "Begin with id,group,observed,reference or id,group,observed,budget.",
    );
    requireValue(
      methods.length >= 2 &&
        methods.length <= 16 &&
        new Set(header).size === header.length &&
        methods.every((m) => safeLabel.test(m)),
      "Name 2 to 16 distinct methods. Use short plain labels.",
    );
    const ids = new Set(),
      groups = new Map();
    for (const [i, line] of lines.entries()) {
      const row = cells(line),
        k = i + 2;
      const [id, key] = row;
      requireValue(
        row.length === header.length && safeLabel.test(id) && safeLabel.test(key) && !ids.has(id),
        "Row " + k + " needs a unique ID, a group and every column. Use plain text without quotes.",
      );
      ids.add(id);
      const [y, r, ...values] = row.slice(2).map((s) => units(s, k));
      requireValue(target === "reference" || r >= 0n, "Use nonnegative error budgets.");
      if (!groups.has(key))
        groups.set(key, { name: key, count: 0, limit: 0n, errors: methods.map(() => []) });
      requireValue(groups.size <= 24, "Use at most 24 groups.");
      const g = groups.get(key);
      g.count++;
      g.limit += target === "reference" ? abs(r - y) : r;
      values.forEach((x, i) => g.errors[i].push(x - y));
    }
    return { ids, methods, target, groups: [...groups.values()] };
  }

  function range(group, a, b) {
    const left = group.errors[a],
      right = group.errors[b];
    const changes = [];
    let slope = 0n,
      intercept = 0n;
    for (let i = 0; i < left.length; i++) {
      const x = left[i],
        y = right[i],
        d = x - y;
      intercept += abs(y);
      slope += y === 0n ? abs(d) : sign(y) * d;
      if (x * y < 0n) changes.push([abs(y), abs(d)]);
    }
    let lo = zero,
      hi = one,
      impossible = false;
    function tighten() {
      const distance = group.limit - intercept;
      if (!slope) {
        if (distance < 0n) impossible = true;
      } else if (slope > 0n && distance * hi[1] < slope * hi[0]) hi = frac(distance, slope);
      else if (slope < 0n && distance * lo[1] < slope * lo[0]) lo = frac(distance, slope);
    }
    tighten();
    changes.sort(cmp);
    for (const [y, d] of changes) {
      if (impossible || cmp(lo, hi) > 0) break;
      intercept -= 2n * y;
      slope += 2n * d;
      tighten();
    }
    return { name: group.name, lo, hi, ok: !impossible && cmp(lo, hi) <= 0 };
  }
  function score(group, a, b = a, w = one) {
    const [n, d] = w;
    let total = 0n;
    for (let i = 0; i < group.count; i++)
      total += abs(n * group.errors[a][i] + (d - n) * group.errors[b][i]);
    return {
      name: group.name,
      ok: total <= group.limit * d,
      mean: Number(total) / Number(d * scale) / group.count,
      limit: Number(group.limit) / Number(scale) / group.count,
      gap: Number(total - d * group.limit) / Number(d * scale) / group.count,
    };
  }
  function search(panel) {
    const singles = panel.methods.map((method, i) => {
      const scores = panel.groups.map((group) => score(group, i));
      return { method, i, scores, ok: scores.every((s) => s.ok) };
    });
    const rejected = singles.filter((s) => !s.ok);
    const pairs = [];
    let best = null;
    for (const { i: a } of rejected)
      for (const { i: b } of rejected) {
        if (b <= a) continue;
        const regions = panel.groups.map((g) => range(g, a, b));
        const low = regions.reduce((p, r) => (cmp(p.lo, r.lo) >= 0 ? p : r));
        const high = regions.reduce((p, r) => (cmp(p.hi, r.hi) <= 0 ? p : r));
        const lo = low.lo,
          hi = high.hi;
        const bad = regions.find((r) => !r.ok);
        const ok = !bad && cmp(lo, hi) <= 0;
        const pair = {
          a,
          b,
          ok,
          lo,
          hi,
          regions,
          blockers: ok ? [] : bad ? [bad.name] : [low.name, high.name],
        };
        if (ok) {
          pair.width = sub(hi, lo);
          pair.w = midpoint(lo, hi);
          if (!best || cmp(pair.width, best.width) > 0) best = pair;
        }
        pairs.push(pair);
      }
    return { panel, singles, pairs, best };
  }

  function evaluate(result, later) {
    const { panel, best } = result;
    requireValue(best, "No pair passed the earlier tests.");
    requireValue(
      panel.target === later.target &&
        panel.groups.length === later.groups.length &&
        panel.groups.every((g) => later.groups.some((h) => h.name === g.name)),
      "Keep the same groups and target definition.",
    );
    requireValue(![...later.ids].some((k) => panel.ids.has(k)), "The later test repeats earlier row IDs.");
    const a = later.methods.indexOf(panel.methods[best.a]),
      b = later.methods.indexOf(panel.methods[best.b]);
    requireValue(a >= 0 && b >= 0, "Include both selected methods by name.");
    const scores = later.groups.map((group) => [
      score(group, a),
      score(group, b),
      score(group, a, b, best.w),
    ]);
    const pass = [0, 1, 2].map((k) => scores.every((row) => row[k].ok));
    return { scores, pass, recovered: pass[2] && !pass[0] && !pass[1] };
  }
  const api = { table, range, score, search, evaluate, number, show, sub, one };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.SecondWindPartners = api;
})();
