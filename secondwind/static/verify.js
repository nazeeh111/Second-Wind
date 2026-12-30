"use strict";
// Receipt checker. The only shared services are the canonical table digest
// and decimal notation. No solver, ordering rule or clipping code is called.
(function (root) {
  const E = typeof module !== "undefined" && module.exports ? require("./early.js") : root.WindScreen;
  const check = (value, reason = "The arithmetic does not verify.") => {
    if (!value) throw Error(reason);
  };
  const abs = (x) => (x < 0n ? -x : x);
  const min = (a, b) => (a < b ? a : b),
    max = (a, b) => (a > b ? a : b);
  const gcd = (a, b) => {
    a = abs(a);
    b = abs(b);
    while (b) [a, b] = [b, a % b];
    return a;
  };
  const floor = (a, b) => (b < 0n ? floor(-a, -b) : a / b - (a % b < 0n ? 1n : 0n));
  const num = (s) => {
    check(typeof s === "string" && /^(0|-?[1-9][0-9]{0,2047})$/.test(s), "Expected an exact integer.");
    return BigInt(s);
  };
  const sum = (a) => a.reduce((s, x) => s + x, 0n);
  const vec = (items, n) => {
    check(Array.isArray(items) && items.length === n);
    return items.map(num);
  };
  const pos = (items, n) => {
    const w = vec(items, n);
    check(w.every((x) => x >= 0n) && sum(w) > 0n, "Invalid weight.");
    return w;
  };
  const keys = (o, labels) => {
    check(
      Boolean(o) &&
        typeof o === "object" &&
        !Array.isArray(o) &&
        Object.keys(o).length === labels.length &&
        labels.every((k) => Object.hasOwn(o, k)),
      "Unexpected proof fields.",
    );
  };
  const range = (v, n) => check(Array.isArray(v) && v.length <= n, "Incorrect proof length.");
  const fixed = (r) => r.trial && r.trial[0] === r.trial[1];
  const exact = (val, label) => {
    keys(val, ["kind"]);
    check(val.kind === label);
  };
  function parse(text) {
    check(typeof text === "string" && text.length <= 8000000, "Choose a proof up to 8 MB.");
    let depth = 0,
      keyCount = 0;
    // Only indices are JSON numbers. All other integer quantities are strings.
    const stripped = text.replace(/"(?:[^"\\]|\\.)*"(\s*:)?/g, (s, k) => {
      if (k) keyCount++;
      return "";
    });
    check(!/[0-9][.eE]/.test(stripped), "Group indices must be integers.");
    for (const c of stripped) {
      if (c === "{" || c === "[") depth++;
      if (c === "}" || c === "]") depth--;
      check(depth <= 32, "Too many levels in the proof.");
    }
    const doc = JSON.parse(text, (key, value) => {
      if (value && typeof value === "object" && !Array.isArray(value))
        keyCount -= Object.keys(value).length;
      return value;
    });
    check(keyCount === 0, "Duplicate JSON key.");
    return doc;
  }
  async function verify(table, doc) {
    const identity = await E.digest(table);
    const g = new Map(),
      lookup = new Map();
    table.rows.forEach((row, i) => {
      if (!g.has(row.group)) g.set(row.group, []);
      g.get(row.group).push(row);
      lookup.set(row.id, i);
    });
    const groups = [...g.values()],
      n = table.methods.length;
    const cap = (r) => (table.target === "budget" ? r.target : abs(r.target - r.observed));
    const missing = table.rows.some((r) => !r.trial);
    const rowFor = (id) => {
      const r = table.rows[lookup.get(id)];
      check(r && !fixed(r), "Unknown case or fixed reading.");
      return r;
    };
    function fits(proof, mode, values = new Map(), d = 1n) {
      keys(proof, ["kind", "weights"]);
      check(proof.kind === "pass");
      const old = mode === "old",
        w = pos(proof.weights, n - Number(old)),
        mass = sum(w),
        spare = [],
        debits = new Map();
      for (const [h, rows] of groups.entries()) {
        let remaining = 0n;
        for (const r of rows) {
          remaining += d * cap(r) * mass;
          let z = r.old.reduce((s, v, j) => s + w[j] * v, -r.observed * mass) * d;
          if (old) {
            remaining -= abs(z);
            continue;
          }
          const x = values.get(r.id);
          if (x !== undefined) {
            remaining -= abs(z + w.at(-1) * x);
            continue;
          }
          if (!r.trial) {
            check(mode === "best", "Unknown value in a guarantee.");
            continue;
          }
          const [lo, hi] = r.trial.map((v) => z + w.at(-1) * v * d);
          const base = mode === "worst" ? max(abs(lo), abs(hi)) : max(0n, max(lo, -hi));
          remaining -= base;
          debits.set(r.id, [h, abs(lo) - base, abs(hi) - base]);
        }
        check(remaining >= 0n, "The proposed weights miss a group limit.");
        spare.push(remaining);
      }
      return { spare, debits, w };
    }
    // Return the half-plane that remains possible. The final score is an
    // affine function of just the selected coordinates.
    function cut(proof, mode, values = new Map(), d = 1n, masses = null) {
      keys(proof, ["kind", "tests"]);
      check(proof.kind === "block");
      const old = mode === "old",
        s = Array(n - 1).fill(0n),
        slopes = new Map(),
        gain = new Map();
      range(proof.tests, n - Number(old));
      check(proof.tests.length > 0);
      const other = masses && pos(masses, proof.tests.length);
      let c = 0n;
      for (const [j, test] of proof.tests.entries()) {
        range(test, 3);
        check(test.length === 3);
        const [k, signs, factor] = test;
        const rows = groups[k],
          orig = num(factor),
          m = other ? other[j] : orig;
        check(
          orig > 0n &&
            Number.isInteger(k) &&
            rows &&
            typeof signs === "string" &&
            signs.length === rows.length &&
            /^[+.-]+$/.test(signs),
        );
        for (const [i, r] of rows.entries()) {
          const sign = signs[i],
            a = sign === "." ? 0n : sign === "+" ? m : -m,
            allow = m * cap(r);
          s.forEach((v, z) => (s[z] = v - allow + a * (r.old[z] - r.observed)));
          c -= allow;
          if (old || sign === ".") continue;
          if (values.has(r.id)) {
            c -= a * r.observed;
            slopes.set(r.id, (slopes.get(r.id) || 0n) + a);
            continue;
          }
          check(r.trial, "Missing value in a signed constraint.");
          const [l, h] = r.trial.map((v) => a * (v - r.observed));
          c += (mode === "worst" ? max : min)(l, h);
          if (mode === "worst") {
            if (!gain.has(r.id)) gain.set(r.id, [0n, 0n]);
            gain.get(r.id)[+(sign === "+")] += abs(h - l);
          }
        }
      }
      check(
        s.every((v) => (other ? v >= 0n : v > 0n)),
        "An earlier method is not excluded.",
      );
      if (!old)
        check(
          d * c + sum([...slopes].map(([id, z]) => values.get(id) * z)) > 0n,
          "The incoming method was not excluded.",
        );
      return { c, gain, slopes };
    }
    function band(row, item, mode) {
      if (item?.kind === "limit") return exact(item, "limit");
      if (mode === "worst" && table.rows.some((r) => r !== row && !r.trial))
        return exact(item, "unbounded");
      const [a, b] = row.trial || [-E.edge, E.edge];
      let l = a,
        h = b;
      range(item?.cuts, 2);
      for (const v of item.cuts) {
        keys(v, ["at", "proof"]);
        const x = num(v.at);
        check(a <= x && x <= b);
        const { c, slopes } = cut(v.proof, mode, new Map([[row.id, x]]));
        const m = slopes.get(row.id) || 0n;
        if (m > 0n) h = min(h, floor(-c, m));
        else if (m < 0n) l = max(l, -floor(c, m));
        else l = b + 1n;
      }
      if (item.kind === "empty") {
        keys(item, ["kind", "cuts"]);
        check(l > h);
        return;
      }
      keys(item, ["kind", "low", "high", "at_low", "at_high", "cuts"]);
      check(
        item.kind === "range" && num(item.low) === l && num(item.high) === h && l <= h,
        "Unproved range.",
      );
      fits(item.at_low, mode, new Map([[row.id, l]]));
      fits(item.at_high, mode, new Map([[row.id, h]]));
    }
    function initial(item) {
      const fields = ["format", "input", "state", "prior", "best", "worst"];
      if (item && Object.hasOwn(item, "question")) fields.push("question");
      keys(item, fields);
      check(
        item.format === "second-wind/screen/1" && item.input === identity,
        "This proof belongs to a different table.",
      );
      const { state, prior, best, worst } = item;
      check(["already", "blocked", "open", "reopened"].includes(state));
      if (state === "already") {
        fits(prior, "old");
        check(best === null && worst === null);
      } else {
        cut(prior, "old");
        if (state === "blocked") {
          cut(best, "best");
          check(worst === null);
        } else {
          fits(best, "best");
          if (missing) {
            check(state === "open");
            exact(worst, "unbounded");
          } else if (state === "reopened") fits(worst, "worst");
          else cut(worst, "worst");
        }
      }
      if (fields.length === 7) {
        const q = item.question;
        keys(q, ["id", "possible", "guaranteed"]);
        check(state === "open");
        const r = rowFor(q.id);
        band(r, q.possible, "best");
        band(r, q.guaranteed, "worst");
      }
      return state;
    }

    function shape(ids, part, mode) {
      if (mode === "worst" && missing) {
        exact(part, "unbounded");
        return 0;
      }
      keys(part, ["kind", "cuts", "vertices"]);
      check(part.kind === "shape");
      range(part.cuts, 64);
      range(part.vertices, 68);
      const [[a, b], [l, h]] = ids.map((k) => rowFor(k).trial);
      const lines = [
        [-1n, 0n, a],
        [1n, 0n, -b],
        [0n, -1n, l],
        [0n, 1n, -h],
      ];
      function read(item, reject) {
        keys(item, reject ? ["at", "proof", "mass"] : ["at", "proof"]);
        const [x, y, d] = vec(item.at, 3);
        check(d > 0n && gcd(gcd(x, y), d) === 1n && x >= a * d && x <= b * d && y >= l * d && y <= h * d);
        const values = new Map([
          [ids[0], x],
          [ids[1], y],
        ]);
        if (reject) {
          cut(item.proof, mode, values, d);
          const { slopes, c } = cut(item.proof, mode, values, d, item.mass);
          lines.push([slopes.get(ids[0]) || 0n, slopes.get(ids[1]) || 0n, c]);
        } else fits(item.proof, mode, values, d);
        return [x, y, d];
      }
      part.cuts.forEach((v) => read(v, true));
      const vertices = part.vertices.map((v) => read(v, false));
      const valid = new Set();
      const cross = ([a, b, c], [e, f, g]) => [b * g - c * f, c * e - a * g, a * f - b * e];
      const side = ([a, b, c], [x, y, d]) => a * x + b * y + c * d;
      // Verify the whole boundary by intersecting pairs of infinite lines.
      for (const [i, line] of lines.entries()) {
        for (const second of lines.slice(0, i)) {
          const v = cross(line, second);
          if (!v[2]) continue;
          const factor = v.reduce(gcd) * (v[2] < 0n ? -1n : 1n);
          const p = v.map((k) => k / factor);
          if (lines.every((t) => side(t, p) <= 0n)) valid.add(p.join());
        }
      }
      check(valid.size === vertices.length, "Map omits a corner.");
      for (const [i, v] of vertices.entries()) {
        check(valid.delete(v.join()), "Map contains an invalid corner.");
        const edge = cross(vertices.at(i - 1), v);
        check(
          vertices.every((p) => side(edge, p) >= 0n),
          "Map is out of order.",
        );
      }
      return vertices.length;
    }
    function design(item) {
      keys(item, ["format", "initial", "cuts", "blends", "reopen", "rule_out"]);
      range(item.cuts, 512);
      range(item.blends, 512);
      const pending = table.rows.filter((r) => !fixed(r));
      check(!missing && pending.length <= 64 && table.rows.length <= 2048);
      const cuts = item.cuts.map((t) => cut(t, "worst"));
      const mixes = item.blends.map((t) => fits(t, "best"));
      // Convexity allows different witnesses at each corner.
      function covered(request) {
        for (let bits = 0; bits < 1 << request.length; bits++) {
          if (
            !mixes.some(({ spare, debits }) => {
              const remaining = spare.slice();
              for (const [i, r] of request.entries()) {
                const a = debits.get(r.id);
                remaining[a[0]] -= a[1 + ((bits >> i) & 1)];
              }
              return remaining.every((x) => x >= 0n);
            })
          )
            return false;
        }
        return true;
      }
      function excluded(request) {
        return cuts.some(
          ({ c, gain }) => c > sum(request.map((r) => max(...(gain.get(r.id) || [0n, 0n])))),
        );
      }
      function price(goal) {
        const example = item[goal],
          want = goal === "reopen";
        let cost = null;
        const values = new Map();
        if (example !== null) {
          keys(example, ["readings", "proof"]);
          range(example.readings, 2);
          check(example.readings.length > 0);
          cost = 0;
          for (const obs of example.readings) {
            range(obs, 2);
            check(obs.length === 2 && typeof obs[1] === "string");
            const [id, value] = obs,
              r = rowFor(id),
              x = E.integer(value);
            check(!values.has(id) && value === E.show(x) && r.trial[0] <= x && x <= r.trial[1]);
            values.set(id, x);
            cost += r.cost;
          }
          if (want) fits(example.proof, "worst", values);
          else cut(example.proof, "best", values);
        }
        let lower = cost;
        for (const [i, r] of pending.entries()) {
          for (const request of [[r], ...pending.slice(0, i).map((row) => [row, r])]) {
            const budget = request.reduce((a, t) => a + t.cost, 0);
            if (lower !== null && budget >= lower) continue;
            if (!(want ? excluded(request) : covered(request))) lower = budget;
          }
        }
        const status =
          lower === null
            ? "excluded"
            : cost === null
              ? "incomplete"
              : lower === cost
                ? "minimum"
                : "candidate";
        return {
          status,
          lower_bound: lower,
          ...(example
            ? { cost, cases: [...values.keys()], example: Object.fromEntries(example.readings) }
            : {}),
        };
      }
      return { reopen: price("reopen"), rule_out: price("rule_out") };
    }
    const format = doc?.format;
    if (format === "second-wind/screen/1") return { format, state: initial(doc), id: doc.question?.id };
    check(initial(doc?.initial) === "open");
    if (format === "second-wind/design/1") return { format, state: "open", ...design(doc) };
    check(format === "second-wind/region/1", "Choose a Second Wind proof.");
    keys(doc, ["format", "initial", "ids", "possible", "guaranteed"]);
    range(doc.ids, 2);
    check(doc.ids.length === 2 && doc.ids[0] !== doc.ids[1] && doc.ids.every((x) => rowFor(x).trial));
    const outer = shape(doc.ids, doc.possible, "best");
    const inner = shape(doc.ids, doc.guaranteed, "worst");
    return { format, state: "open", ids: doc.ids, outer, inner };
  }
  const api = Object.freeze({ parse, verify });
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.WindCheck = api;
})(globalThis);
