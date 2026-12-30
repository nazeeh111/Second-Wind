"use strict";
// All values that affect a decision use BigInt. Floating point is only for
// displaying ratios and never decides which side of a threshold a case is on.
(function (root) {
  function createEngine() {
    const scale = 1000000n,
      edge = 10n ** 18n - 1n;
    const abs = (x) => (x < 0n ? -x : x);
    const min = (a, b) => (a < b ? a : b),
      max = (a, b) => (a > b ? a : b);
    const sum = (v) => v.reduce((x, y) => x + y, 0n);
    const smaller = (xs) => xs.reduce(min),
      larger = (xs) => xs.reduce(max);
    const gcd = (a, b) => {
      a = abs(a);
      b = abs(b);
      while (b) [a, b] = [b, a % b];
      return a;
    };
    const lcm = (a, b) => (a / gcd(a, b)) * b;
    const divided = (a, b) => {
      if (b < 0n) return divided(-a, -b);
      return a / b - (a % b < 0n ? 1n : 0n);
    };
    const ceiling = (a, b) => -divided(-a, b);
    function near(a, b) {
      const n = divided(a, b),
        r = (a - n * b) * 2n;
      return n + (r > b || (r === b && n % 2n !== 0n) ? 1n : 0n);
    }
    const ensure = (v, msg) => {
      if (!v) throw Error(msg);
    };
    const ratio = (a, b) => {
      const d = gcd(a, b);
      return b === d ? String(a / d) : String(a / d) + "/" + String(b / d);
    };
    const reduced = (a) => {
      const divisor = a.reduce(gcd, 0n);
      ensure(divisor > 0n && smaller(a) >= 0n, "Invalid weights.");
      return a.map((x) => x / divisor);
    };
    const idx = (n) => Array.from({ length: n }, (_, i) => i);
    const dot = (v, w) => v.reduce((total, x, i) => total + x * w[i], 0n);
    const known = (r) => r.trial !== null && r.trial[0] === r.trial[1];
    const show = (x) =>
      (x < 0n ? "-" : "") +
      String(abs(x) / scale) +
      ("." + String(abs(x) % scale).padStart(6, "0")).replace(/0+$/, "").replace(/\.$/, "");
    const pairText = (v) =>
      v === null ? "?" : v[0] === v[1] ? show(v[0]) : show(v[0]) + ".." + show(v[1]);
    function integer(text) {
      const m = /^([+-]?)([0-9]{1,12})(?:\.([0-9]{1,6}))?$/.exec(text);
      ensure(m, "Use ordinary numbers with at most six decimal places.");
      return (m[1] === "-" ? -1n : 1n) * (BigInt(m[2]) * scale + BigInt((m[3] || "").padEnd(6, "0")));
    }
    function interval(s) {
      s = s.trim();
      if (["", "?", "na", "n/a"].includes(s.toLowerCase())) return null;
      const a = s.split("..").map((k) => integer(k.trim()));
      ensure(a.length <= 2 && a[0] <= a.at(-1), "Write a value or an ordered range such as 6..8.");
      return [a[0], a.at(-1)];
    }
    const label = (x) =>
      ensure(
        /^[A-Za-z0-9][A-Za-z0-9 ._:+/()%-]{0,95}$/.test(x),
        "Use short labels starting with a letter or number. Avoid formulas or commas.",
      );
    const aliases = { case: "id", target: "observed", actual: "observed", outcome: "observed" };
    const role = (k) => (Object.hasOwn(aliases, k) ? aliases[k] : k);
    // Conventional quoted single-line CSV, semicolon or spreadsheet paste.
    function split(text) {
      ensure(
        typeof text === "string" && text.length > 0 && text.length <= 8000000,
        "Choose a table up to 8 MB.",
      );
      const lines = text
        .replace(/^\uFEFF/, "")
        .replace(/\r\n?/g, "\n")
        .replace(/^\n+|\n+$/g, "")
        .split("\n");
      ensure(lines.length > 1 && lines.length <= 20001, "Use one header and up to 20,000 observations.");
      const sep = lines[0].includes("\t")
        ? "\t"
        : lines[0].includes(";") && !lines[0].includes(",")
          ? ";"
          : ",";
      let size;
      const grid = lines.map((s, i) => {
        let cells = [],
          v = "",
          quotes = false,
          closed = false;
        for (let j = 0; j < s.length; j++) {
          const c = s[j];
          if (c === '"') {
            if (quotes && s[j + 1] === '"') {
              v += '"';
              j++;
              continue;
            }
            if (quotes) {
              quotes = false;
              closed = true;
            } else {
              ensure(!closed && !v, "Unexpected quote on line " + (i + 1));
              quotes = true;
            }
          } else if (c === sep && !quotes) {
            cells.push(v.trim());
            v = "";
            closed = false;
            ensure(cells.length < 24, "Use up to 24 columns.");
          } else {
            ensure(!closed, "Check quoting on line " + (i + 1));
            v += c;
          }
        }
        ensure(!quotes, "Unclosed quote on line " + (i + 1));
        cells.push(v.trim());
        size ??= cells.length;
        ensure(
          size === cells.length,
          "Row " + (i + 1) + " needs " + size + " cells. Use ? for a missing estimate.",
        );
        return cells;
      });
      ensure(
        new Set(grid[0].map((v) => v.toLowerCase())).size === size && grid[0].every(Boolean),
        "Give each column a different name.",
      );
      return grid;
    }
    function parse(text) {
      const [header, ...rows] = split(text);
      const keys = header.map((s) => role(s.toLowerCase()));
      ensure(new Set(keys).size === keys.length, "Two columns have the same role.");
      const [id, group, observed, cost, budget, reference] = [
        "id",
        "group",
        "observed",
        "cost",
        "budget",
        "reference",
      ].map((k) => keys.indexOf(k));
      ensure(
        id >= 0 && observed >= 0 && budget >= 0 !== reference >= 0,
        "Choose case IDs, observations and one error limit or reference.",
      );
      const indices = idx(keys.length).filter(
        (i) => ![id, group, observed, cost, budget, reference].includes(i),
      );
      ensure(
        indices.length >= 2 && indices.length <= 12,
        "Choose 1–11 earlier methods and one new method.",
      );
      const methods = indices.map((i) => header[i]);
      methods.forEach(label);
      const items = [],
        used = new Set(),
        names = new Set();
      for (const [i, cells] of rows.entries()) {
        try {
          const key = cells[id],
            tag = group >= 0 ? cells[group] : "All";
          label(key);
          label(tag);
          ensure(!used.has(key), "Repeated case ID " + key + ".");
          used.add(key);
          names.add(tag);
          ensure(names.size <= 24, "Use at most 24 groups.");
          const amount = cost < 0 ? "1" : cells[cost],
            target = integer(cells[max(budget, reference)]);
          ensure(
            /^[0-9]{1,7}$/.test(amount) && Number(amount) > 0 && Number(amount) <= 1000000,
            "Use a positive whole cost up to one million.",
          );
          ensure(budget < 0 || target >= 0n, "Error limits must be nonnegative.");
          const old = indices.slice(0, -1).map((k) => integer(cells[k]));
          items.push({
            id: key,
            group: tag,
            observed: integer(cells[observed]),
            target,
            cost: Number(amount),
            old,
            trial: interval(cells[indices.at(-1)]),
          });
        } catch (e) {
          throw Error("Row " + (i + 2) + ". " + e.message);
        }
      }
      return { methods, target: budget >= 0 ? "budget" : "reference", rows: items };
    }
    function csv(panel) {
      return (
        [
          ["id", "group", "observed", panel.target, "cost", ...panel.methods],
          ...panel.rows.map((r) => [
            r.id,
            r.group,
            show(r.observed),
            show(r.target),
            r.cost,
            ...r.old.map(show),
            pairText(r.trial),
          ]),
        ]
          .map((r) => r.join(","))
          .join("\n") + "\n"
      );
    }
    function canonical(panel, history = false) {
      const rows = panel.rows.map((r) => {
        const nums = [r.observed, r.target, r.cost, ...r.old].join(",");
        const trial = history || !r.trial ? "null" : "[" + r.trial.join(",") + "]";
        return "[" + [JSON.stringify(r.id), JSON.stringify(r.group), nums, trial].join(",") + "]";
      });
      return (
        "[" +
        JSON.stringify(panel.methods) +
        "," +
        JSON.stringify(panel.target) +
        ",[" +
        rows.join(",") +
        "]]"
      );
    }
    async function digest(panel, history = false) {
      // A sandboxed native web view can lack a secure-context Web Crypto API.
      // Only the in-process desktop bridge can request this fallback.
      const bridge = globalThis.webkit?.messageHandlers?.secondwind;
      if (!globalThis.crypto?.subtle && bridge) {
        const data = JSON.parse(
          await bridge.postMessage({
            url: "/api/screen-id?space=private",
            body: { table: csv(panel), history },
          }),
        );
        ensure(!data.error && /^[a-f0-9]{64}$/.test(data.value), data.error || "Panel code unavailable.");
        return data.value;
      }
      ensure(
        globalThis.crypto?.subtle && typeof TextEncoder !== "undefined",
        "Open in a recent browser for proof export. You can still save the CSV.",
      );
      const data = new TextEncoder().encode(canonical(panel, history));
      const raw = await globalThis.crypto.subtle.digest("SHA-256", data);
      return Array.from(new Uint8Array(raw), (b) => b.toString(16).padStart(2, "0")).join("");
    }
    function update(panel, changes) {
      ensure(changes.length, "Supply at least one new measurement.");
      const order = new Map(panel.rows.map((r, i) => [r.id, i])),
        seen = new Set(),
        rows = panel.rows.slice();
      for (const [name, text] of changes) {
        ensure(order.has(name) && !seen.has(name), "Each ID must exist and appear once.");
        seen.add(name);
        const i = order.get(name),
          r = rows[i],
          v = interval(text);
        ensure(v, "Enter a value or a narrower range.");
        ensure(
          !r.trial || (v[0] >= r.trial[0] && v[1] <= r.trial[1]),
          "That reading contradicts the saved bounds for " +
            name +
            ". Check the source, or undo the earlier entry.",
        );
        rows[i] = { ...r, trial: v };
      }
      return { ...panel, rows };
    }
    const codeField = (panel) => (panel.methods.at(-1).toLowerCase() === "panel" ? "panel_code" : "panel");
    async function responses(panel, text) {
      const [headers, ...rows] = split(text);
      const ticket = headers.length === 3;
      ensure(
        (headers.length === 2 || ticket) &&
          headers[0].toLowerCase() === "id" &&
          headers[1] === panel.methods.at(-1) &&
          (!ticket || headers[2] === codeField(panel)),
        "Return the same request columns or use id," + panel.methods.at(-1) + ".",
      );
      if (ticket) {
        const key = await digest(panel, true);
        ensure(
          rows.every((r) => r[2] === key),
          "This request belongs to another set of observations.",
        );
      }
      const ids = new Set(panel.rows.map((r) => r.id));
      ensure(
        rows.every((r) => ids.has(r[0])) && new Set(rows.map((r) => r[0])).size === rows.length,
        "Check the returned case IDs.",
      );
      return update(
        panel,
        rows.filter((r) => r[1]),
      );
    }
    async function request(panel, indices) {
      const key = await digest(panel, true);
      return (
        [
          "id," + panel.methods.at(-1) + "," + codeField(panel),
          ...indices.map((i) => panel.rows[i].id + ",," + key),
        ].join("\n") + "\n"
      );
    }
    // Positive matrix game, solved by fraction-free pivots with Bland ordering.
    function game(matrix) {
      const m = matrix.length,
        n = matrix[0].length,
        cap = larger(matrix.map(larger)) + 1n;
      const cols = idx(n);
      const a = cols.map((i) => [
        ...matrix.map((row) => cap - row[i]),
        ...cols.map((j) => (i === j ? 1n : 0n)),
        1n,
      ]);
      a.push([...Array(m).fill(-1n), ...Array(n + 1).fill(0n)]);
      return pivots(a, m, n);
    }
    function pivots(a, m, n) {
      const basis = idx(n).map((i) => m + i);
      let divisor = 1n;
      for (let k = 0; k < 2000; k++) {
        const entering = a[n].findIndex((x, j) => j < n + m && x < 0n);
        if (entering < 0) {
          const dual = Array(m).fill(0n);
          for (let i = 0; i < n; i++) if (basis[i] < m) dual[basis[i]] = a[i].at(-1);
          return [reduced(a[n].slice(m, -1)), reduced(dual)];
        }
        let r = -1;
        for (let i = 0; i < n; i++)
          if (a[i][entering] > 0n) {
            if (r === -1) {
              r = i;
              continue;
            }
            const gap = a[i].at(-1) * a[r][entering] - a[r].at(-1) * a[i][entering];
            if (gap < 0n || (gap === 0n && basis[i] < basis[r])) r = i;
          }
        ensure(r !== -1, "Could not bound this comparison.");
        const pivot = a[r],
          p = pivot[entering];
        for (let i = 0; i <= n; i++)
          if (i !== r) {
            const q = a[i][entering];
            a[i] = a[i].map((x, j) => (p * x - q * pivot[j]) / divisor);
          }
        basis[r] = entering;
        divisor = p;
      }
      return null;
    }
    function follow(original, weights, later) {
      ensure(
        weights && [original.methods.length, original.methods.length - 1].includes(weights.length),
        "A follow-up needs a fixed blend.",
      );
      ensure(
        JSON.stringify(later.methods) === JSON.stringify(original.methods) &&
          later.target === original.target,
        "Use the same methods in order and the same kind of limit.",
      );
      const names = (table) => JSON.stringify([...new Set(table.rows.map((r) => r.group))].sort());
      ensure(names(original) === names(later), "Use every original group name and no new groups.");
      const ids = new Set(original.rows.map((r) => r.id));
      ensure(
        later.rows.every((r) => !ids.has(r.id)),
        "Follow-up cases must have different IDs.",
      );
      ensure(later.rows.every(known), "All follow-up readings must be exact.");
      const p = setup(later);
      const score = (w) => {
        const groups = p.groups.map((g) => {
          const allowance = g.cap * sum(w);
          const total = sum(g.ids.map((k) => loss(p, k, w, "worst")[0]));
          return { name: g.name, n: g.ids.length, total, allowance };
        });
        return { weights: w, groups, passed: groups.every((g) => g.total <= g.allowance) };
      };
      const frozen = score(weights.length === p.n ? weights : [...weights, 0n]);
      const individual = idx(p.n).map((i) => ({
        ...score(idx(p.n).map((j) => BigInt(i === j))),
        method: later.methods[i],
      }));
      return { frozen, individual, equal: score(Array(p.n).fill(1n)) };
    }
    function setup(table) {
      const groups = new Map(),
        old = [],
        bounds = [],
        pending = [];
      for (const [i, r] of table.rows.entries()) {
        if (!groups.has(r.group)) groups.set(r.group, { name: r.group, ids: [], cap: 0n });
        const g = groups.get(r.group);
        g.ids.push(i);
        g.cap += table.target === "budget" ? r.target : abs(r.target - r.observed);
        old.push(r.old.map((x) => x - r.observed));
        bounds.push(r.trial?.map((x) => x - r.observed) ?? null);
        if (!known(r)) pending.push(i);
      }
      const all = [...groups.values()],
        multiple = all.reduce((p, g) => lcm(p, BigInt(g.ids.length)), 1n);
      for (const g of all) g.factor = multiple / BigInt(g.ids.length);
      return {
        table,
        old,
        bounds,
        groups: all,
        n: table.methods.length,
        pending,
        unknown: bounds.includes(null),
      };
    }
    function loss(p, i, w, mode) {
      if (mode !== "old" && !p.bounds[i]) {
        ensure(mode === "best", "The next estimate has no known bound.");
        return [0n, "."];
      }
      const z = dot(p.old[i], w);
      let a = z,
        b = -z;
      if (mode !== "old") {
        const [l, h] = p.bounds[i],
          t = w.at(-1);
        a += t * (mode === "best" ? l : h);
        b -= t * (mode === "best" ? h : l);
      }
      return max(a, b) <= 0n ? [0n, "."] : a >= b ? [a, "+"] : [b, "-"];
    }
    function cut(p, j, signs, mode) {
      const g = p.groups[j],
        scores = Array(p.n - Number(mode === "old")).fill(-g.cap);
      for (let k = 0; k < g.ids.length; k++) {
        const index = g.ids[k],
          letter = signs[k];
        if (letter === ".") continue;
        const s = letter === "+" ? 1n : -1n;
        for (let v = 0; v < p.n - 1; v++) scores[v] += s * p.old[index][v];
        if (mode !== "old") scores[p.n - 1] += s * p.bounds[index][Number(s < 0n !== (mode === "worst"))];
      }
      return { group: j, signs, scores };
    }
    const totals = (result) =>
      idx(result.proof[0][0].scores.length).map((j) => sum(result.proof.map(([t, m]) => t.scores[j] * m)));
    function solve(p, mode, warm = []) {
      if (mode === "worst" && p.unknown) return { kind: "unbounded" };
      const n = p.n - Number(mode === "old"),
        seen = new Set(),
        planes = [],
        matrix = [];
      const probe = (w) => {
        let ok = true;
        const amount = sum(w);
        for (let j = 0; j < p.groups.length; j++) {
          const g = p.groups[j],
            signs = [];
          let value = 0n;
          for (const i of g.ids) {
            const [term, s] = loss(p, i, w, mode);
            value += term;
            signs.push(s);
          }
          if (value <= amount * g.cap) continue;
          ok = false;
          const code = signs.join(""),
            key = j + ":" + code;
          if (seen.has(key)) continue;
          seen.add(key);
          const plane = cut(p, j, code, mode);
          if (smaller(plane.scores) > 0n) return { kind: "block", proof: [[plane, 1n]] };
          planes.push(plane);
          matrix.push(plane.scores.map((v) => v * g.factor));
        }
        return ok ? { kind: "pass", weights: w } : null;
      };
      const simple = idx(n)
        .reverse()
        .map((j) => idx(n).map((i) => (i === j ? 1n : 0n)));
      for (const w of [...warm, ...simple, Array(n).fill(1n)]) {
        const verdict = probe(w);
        if (verdict) return verdict;
      }
      for (let k = 0; k < 96; k++) {
        const trial = game(matrix);
        if (!trial) break;
        const [w, masses] = trial;
        const fail = {
          kind: "block",
          proof: planes.map((t, i) => [t, masses[i] * p.groups[t.group].factor]).filter((v) => v[1] !== 0n),
        };
        if (smaller(totals(fail)) > 0n) return fail;
        const count = matrix.length;
        const checked = probe(w);
        if (checked) return checked;
        ensure(matrix.length > count, "An uncertain result cannot settle this table.");
      }
      return { kind: "limit" };
    }
    function decide(p) {
      const d = { prior: solve(p, "old"), state: "limit", best: null, worst: null };
      if (d.prior.kind === "pass") return { ...d, state: "already" };
      if (d.prior.kind !== "block") return d;
      d.best = solve(p, "best");
      if (d.best.kind === "block") return { ...d, state: "blocked" };
      if (d.best.kind !== "pass") return d;
      d.worst = p.pending.length ? solve(p, "worst", [d.best.weights]) : d.best;
      if (d.worst.kind === "pass") d.state = "reopened";
      else if (d.worst.kind !== "limit") d.state = "open";
      return d;
    }
    function pack(r) {
      if (!r) return null;
      if (r.kind === "pass") return { kind: r.kind, weights: r.weights.map(String) };
      if (r.kind === "block")
        return { kind: r.kind, tests: r.proof.map(([t, m]) => [t.group, t.signs, String(m)]) };
      return { kind: r.kind };
    }
    function range(p, index, mode) {
      if (mode === "worst" && p.pending.some((k) => k !== index && p.bounds[k] === null))
        return { kind: "unbounded" };
      const r = p.table.rows[index];
      let [lo, hi] = r.trial || [-edge, edge],
        left = null,
        right = null;
      const cuts = new Map();
      const g = p.groups.find((g) => g.ids.includes(index)),
        pos = g.ids.indexOf(index);
      for (let iter = 0; iter < 196; iter++) {
        if (lo > hi) return { kind: "empty", cuts: [...cuts.values()] };
        if (left && left[0] === lo && right[0] === hi)
          return {
            kind: "range",
            low: String(lo),
            high: String(hi),
            at_low: left[1],
            at_high: right[1],
            cuts: [...cuts.values()],
          };
        const x =
          iter === 0
            ? lo
            : iter === 1
              ? hi
              : !left
                ? divided(lo + hi, 2n)
                : left[0] > lo
                  ? divided(lo + left[0] - 1n, 2n)
                  : divided(hi + right[0] + 1n, 2n);
        const next = p.bounds.slice();
        next[index] = [x - r.observed, x - r.observed];
        const proposal = solve({ ...p, bounds: next, unknown: next.includes(null) }, mode);
        if (proposal.kind === "pass") {
          const w = proposal.weights,
            t = w.at(-1);
          let first = lo,
            last = hi;
          if (t !== 0n) {
            let margin = g.cap * sum(w);
            for (const k of g.ids) if (k !== index) margin -= loss(p, k, w, mode)[0];
            const mid = r.observed * t - dot(p.old[index], w);
            first = max(first, ceiling(mid - margin, t));
            last = min(last, divided(mid + margin, t));
          }
          ensure(first <= x && x <= last, "The nominal estimate failed the endpoint check.");
          if (!left || first < left[0]) left = [first, pack(proposal)];
          if (!right || last > right[0]) right = [last, pack(proposal)];
          continue;
        }
        if (proposal.kind !== "block") return { kind: "limit" };
        const effect = sum(
          proposal.proof.map(([t, a]) =>
            p.groups[t.group] === g ? a * { "+": 1n, "-": -1n, ".": 0n }[t.signs[pos]] : 0n,
          ),
        );
        const item = { at: String(x), proof: pack(proposal) };
        if (!effect) return { kind: "empty", cuts: [item] };
        const y = effect * x - totals(proposal).at(-1);
        if (effect < 0n) {
          lo = max(lo, ceiling(y, effect));
          cuts.set("low", item);
        } else {
          hi = min(hi, divided(y, effect));
          cuts.set("high", item);
        }
        ensure(
          (x < lo || x > hi) && (!left || (left[0] >= lo && right[0] <= hi)),
          "Inconsistent interval constraints.",
        );
      }
      return { kind: "limit" };
    }
    function effort(points, gain) {
      const ordered = points.filter(([v]) => v > 0n);
      let left = gain,
        count = 0;
      for (const [v] of ordered.sort(([a], [b]) => (a === b ? 0 : a > b ? -1 : 1))) {
        left -= v;
        count++;
        if (left <= 0n) break;
      }
      if (left > 0n) return null;
      const cheapest = ordered
        .map((row) => row[1])
        .sort((a, b) => a - b)
        .slice(0, count)
        .reduce((a, b) => a + b, 0);
      let cost = 0;
      left = gain;
      for (const [v, c] of ordered.sort(([a, b], [x, y]) => {
        const z = a * BigInt(y) - x * BigInt(b);
        return z > 0n ? -1 : z < 0n ? 1 : 0;
      })) {
        cost += Number(ceiling(min(left, v) * BigInt(c), v));
        left -= v;
        if (left <= 0n) break;
      }
      return { count, cost: Math.max(cost, cheapest) };
    }
    function floors(p, d) {
      if (d.state !== "open") return null;
      const rows = p.table.rows,
        unknown = rows.filter((r) => !r.trial);
      if (unknown.length)
        return {
          pass: { count: unknown.length, cost: unknown.reduce((s, r) => s + r.cost, 0) },
          block: null,
        };
      const credit = rows.map(() => [0n, 0n]);
      for (const [plane, mass] of d.worst.proof) {
        p.groups[plane.group].ids.forEach((i, k) => {
          if (plane.signs[k] !== ".") credit[i][Number(plane.signs[k] === "+")] += mass;
        });
      }
      const necessary = effort(
        rows.map((r, i) => [max(...credit[i]) * (r.trial[1] - r.trial[0]), r.cost]),
        totals(d.worst).at(-1),
      );
      const w = d.best.weights,
        choices = [];
      for (const g of p.groups) {
        let allowance = g.cap * sum(w);
        const changes = g.ids.map((i) => {
          const a = loss(p, i, w, "best")[0];
          allowance -= a;
          return [loss(p, i, w, "worst")[0] - a, rows[i].cost];
        });
        const cost = effort(changes, allowance + 1n);
        if (cost) choices.push(cost);
      }
      ensure(necessary && choices.length, "The bounds disagree. Check the input.");
      return {
        pass: necessary,
        block: {
          cost: Math.min(...choices.map((x) => x.cost)),
          count: Math.min(...choices.map((x) => x.count)),
        },
      };
    }
    function surrogate(p) {
      const rows = p.table.rows,
        errors = Array(p.n - 1).fill(0n);
      rows.forEach((r, i) => {
        if (known(r)) r.old.forEach((x, j) => (errors[j] += abs(r.trial[0] - x)));
      });
      const reg =
        1n + [...errors].sort((u, v) => (u > v ? 1 : u < v ? -1 : 0))[Math.floor((errors.length - 1) / 2)];
      const denominators = errors.map((x) => x + reg),
        common = denominators.reduce(lcm, 1n);
      const weights = denominators.map((x) => common / x),
        total = sum(weights);
      return rows.map((r) => (r.trial ? divided(sum(r.trial), 2n) : near(dot(r.old, weights), total)));
    }
    function rank(p, d) {
      if (d.state !== "open") return { order: [], approach: "done" };
      const guesses = surrogate(p),
        rows = p.table.rows;
      const fake = {
        ...p,
        bounds: rows.map((r, i) => [guesses[i] - r.observed, guesses[i] - r.observed]),
        pending: [],
        unknown: false,
      };
      const projected = solve(fake, "best");
      const value = rows.map(() => 0n),
        backup = [],
        cost = rows.map((r) => BigInt(r.cost));
      let approach = "disagreement";
      for (const g of p.groups)
        for (const i of g.ids) {
          backup[i] = [(1n + sum(p.old[i].map(abs))) * BigInt(g.ids.length), max(1n, g.cap) * cost[i]];
        }
      if (projected.kind === "block") {
        const gain = new Map(p.pending.map((i) => [i, Array(p.n).fill(0n)]));
        for (const [plane, mass] of projected.proof) {
          p.groups[plane.group].ids.forEach((i, k) => {
            const code = plane.signs[k];
            if (!gain.has(i) || code === ".") return;
            const score = code === "+" ? mass : -mass;
            const v = gain.get(i),
              row = rows[i];
            if (!row.trial) {
              for (let j = 0; j < p.n - 1; j++) v[j] += score * p.old[i][j];
              v[p.n - 1] += score * (guesses[i] - row.observed);
            } else {
              v[p.n - 1] += score * (guesses[i] - row.trial[Number(code === "-")]);
            }
          });
        }
        const current = totals(projected);
        for (const v of gain.values()) v.forEach((x, i) => (current[i] -= x));
        for (const [row, v] of gain.entries())
          value[row] = sum(
            v.map((change, i) =>
              current[i] <= 0n ? min(change, 1n - current[i]) : min(0n, current[i] + change - 1n),
            ),
          );
        approach = "challenge";
      } else if (projected.kind === "pass" && !p.unknown) {
        const w = projected.weights;
        for (const g of p.groups) {
          const gap = sum(g.ids.map((i) => loss(p, i, w, "worst")[0])) - g.cap * sum(w);
          for (const i of g.ids)
            value[i] = max(0n, min(gap, loss(p, i, w, "worst")[0] - loss(fake, i, w, "best")[0]));
        }
        approach = "confirm";
      }
      const order = p.pending.slice().sort((i, j) => {
        const main = value[i] * cost[j] - value[j] * cost[i],
          other = backup[i][0] * backup[j][1] - backup[j][0] * backup[i][1];
        if (main !== 0n) return main > 0n ? -1 : 1;
        return other > 0n ? -1 : other < 0n ? 1 : i - j;
      });
      return { order, approach };
    }
    function question(p, i) {
      ensure(p.pending.includes(i), "That case has already been measured.");
      const q = { id: p.table.rows[i].id, possible: range(p, i, "best"), guaranteed: range(p, i, "worst") };
      if (q.possible.kind === "range" && q.guaranteed.kind === "range")
        ensure(
          BigInt(q.possible.low) <= BigInt(q.guaranteed.low) &&
            BigInt(q.possible.high) >= BigInt(q.guaranteed.high),
          "The indicated bounds disagree.",
        );
      return q;
    }
    function restore(table, proof) {
      const p = setup(table);
      const old = proof.state === "already";
      const w = (old ? proof.prior : proof.worst).weights.map(BigInt);
      const groups = p.groups.map((g) => {
        const total = sum(g.ids.map((i) => loss(p, i, w, old ? "old" : "worst")[0]));
        const allowance = g.cap * sum(w);
        ensure(total <= allowance, "The saved recipe did not verify.");
        return { name: g.name, n: g.ids.length, total, allowance };
      });
      return {
        state: proof.state,
        prior: proof.prior,
        best: proof.best,
        worst: proof.worst,
        order: [],
        extra: { weights: w, groups },
      };
    }
    function analyze(table, selected = null, needRange = true) {
      const p = setup(table),
        d = decide(p);
      const { order, approach } = rank(p, d);
      const i = order.includes(selected) ? selected : order[0];
      const q = needRange && d.state === "open" ? question(p, i) : null;
      const solved = d.state === "reopened" ? d.worst : d.state === "already" ? d.prior : null;
      let extra = null;
      if (solved) {
        const w = solved.weights,
          mode = d.state === "already" ? "old" : "worst";
        const groups = p.groups.map((g) => {
          const score = sum(g.ids.map((i) => loss(p, i, w, mode)[0]));
          return { name: g.name, n: g.ids.length, total: score, allowance: g.cap * sum(w) };
        });
        ensure(
          groups.every((g) => g.total <= g.allowance),
          "The recipe did not verify.",
        );
        extra = { weights: w, groups };
      } else if (d.state === "blocked") {
        const excess = smaller(totals(d.best));
        const divisor = sum(d.best.proof.map(([s, k]) => BigInt(p.groups[s.group].ids.length) * k));
        ensure(excess > 0n, "Unconfirmed rejection.");
        extra = {
          excess,
          divisor,
          tests: d.best.proof.map(([s]) => ({
            group: p.groups[s.group].name,
            points: [...s.signs].filter((x) => x !== ".").length,
          })),
        };
      }
      return {
        state: d.state,
        prior: pack(d.prior),
        best: pack(d.best),
        worst: pack(d.worst),
        q,
        order,
        approach,
        index: i,
        effort: floors(p, d),
        extra,
      };
    }

    // Projection for two bounded outputs of the same incoming method.
    // All points use homogeneous integer coordinates [x,y,d] in millionths.
    function tighten(answer) {
      const planes = answer.proof.map(([cut]) => cut);
      const n = planes[0].scores.length,
        m = planes.length;
      if (m === 1) return [answer, [1n]];
      const rows = idx(n).map((i) => [
        ...planes.map((t) => (i === n - 1 ? 1n : -t.scores[i])),
        ...idx(n).map((j) => BigInt(i === j)),
        BigInt(i === n - 1),
      ]);
      rows.push([...planes.map((p) => -p.scores.at(-1)), ...Array(n + 1).fill(0n)]);
      const data = pivots(rows, m, n);
      if (!data) return [null, null];
      const mass = data[1];
      const strict = { kind: "block", proof: planes.map((p, i) => [p, mass[i]]).filter(([, w]) => w > 0n) };
      const scores = totals(strict);
      ensure(scores.at(-1) > 0n && smaller(scores.slice(0, -1)) >= 0n, "Inconsistent map edge.");
      return [strict, mass];
    }
    const triple = (x, y, d) => {
      ensure(d !== 0n, "Invalid map point.");
      const g = gcd(gcd(x, y), d) * (d < 0n ? -1n : 1n);
      return [x / g, y / g, d / g];
    };
    function clip(pts, side) {
      const found = new Map();
      for (let i = 0; i < pts.length; i++) {
        const p = pts.at(i - 1),
          q = pts[i],
          a = dot(p, side),
          b = dot(q, side);
        if (a * b < 0n) {
          const v = triple(...q.map((x, j) => a * x - b * p[j]));
          found.set(v.join(","), v);
        }
        if (b <= 0n) found.set(q.join(","), q);
      }
      return [...found.values()];
    }
    function shape(p, indices, mode, limit = 64) {
      if (mode === "worst" && p.unknown) return { kind: "unbounded" };
      const [[l, r], [b, t]] = indices.map((i) => p.table.rows[i].trial);
      let corners = [
        [l, b, 1n],
        [r, b, 1n],
        [r, t, 1n],
        [l, t, 1n],
      ];
      const fits = new Map(),
        cuts = [];
      const axes = indices.map((i) => {
        const g = p.groups.findIndex((v) => v.ids.includes(i));
        return [g, p.groups[g].ids.indexOf(i)];
      });
      for (;;) {
        const v = corners.find((point) => !fits.has(point.join(",")));
        if (!v) return { kind: "shape", cuts, vertices: corners.map((x) => fits.get(x.join(","))) };
        const [x, y, d] = v;
        const scaled = {
          ...p,
          old: p.old.map((a) => a.map((k) => k * d)),
          groups: p.groups.map((g) => ({ ...g, cap: g.cap * d })),
          bounds: p.bounds.map((ab) => (ab ? ab.map((k) => k * d) : null)),
        };
        indices.forEach((i, j) => {
          const z = v[j] - p.table.rows[i].observed * d;
          scaled.bounds[i] = [z, z];
        });
        const result = solve(scaled, mode);
        const item = { at: v.map(String), proof: pack(result) };
        if (result.kind === "pass") {
          fits.set(v.join(","), item);
          continue;
        }
        if (result.kind !== "block" || cuts.length >= limit) return { kind: "limit" };
        const [strong, mass] = tighten(result);
        if (!strong) return { kind: "limit" };
        item.mass = mass.map(String);
        const [a, b] = axes.map(([group, k]) =>
          sum(
            strong.proof.map(([plane, w]) =>
              plane.group === group ? w * { "+": 1n, "-": -1n, ".": 0n }[plane.signs[k]] : 0n,
            ),
          ),
        );
        const c = totals(strong).at(-1) - a * x - b * y;
        corners = clip(corners, [d * a, d * b, c]);
        ensure(!corners.some((z) => z.join(",") === v.join(",")), "Rejected point retained.");
        cuts.push(item);
      }
    }
    function region(table, indices, limit = 64) {
      ensure(
        indices.length === 2 &&
          indices[0] !== indices[1] &&
          indices.every((i) => table.rows[i]?.trial && !known(table.rows[i])),
        "Choose two different cases with finite ranges.",
      );
      const p = setup(table);
      const possible = shape(p, indices, "best", limit);
      const guaranteed = shape(p, indices, "worst", limit);
      if ([possible, guaranteed].some((r) => r.kind === "limit")) return null;
      return { ids: indices.map((i) => table.rows[i].id), possible, guaranteed };
    }
    async function mapReceipt(table, initial, regions) {
      ensure(initial.state === "open" && regions, "No joint map was proved.");
      return { format: "second-wind/region/1", initial: await receipt(table, initial), ...regions };
    }
    const vertices = (piece) => (piece.vertices || []).map((it) => it.at.map(BigInt));
    function contains(piece, x, y) {
      const pts = vertices(piece);
      if (!pts.length) return false;
      for (const [k, v] of [
        [0, x],
        [1, y],
      ]) {
        if (pts.every((p) => p[k] > v * p[2]) || pts.every((p) => p[k] < v * p[2])) return false;
      }
      return pts.every(([u, v, w], i) => {
        const [a, b, c] = pts.at(i - 1);
        return (b * w - c * v) * x + (c * u - a * w) * y + (a * v - b * u) >= 0n;
      });
    }
    function predict(region, x, y) {
      return contains(region.guaranteed, x, y)
        ? "reopened"
        : contains(region.possible, x, y)
          ? "open"
          : "blocked";
    }
    // Intersect a vertical through x with the polygon. Round inward at the
    // end only, since inputs must be multiples of a millionth.
    function slice(piece, x) {
      const pts = vertices(piece),
        values = [];
      pts.forEach(([u, v, w], i) => {
        const [a, b, c] = pts.at(i - 1),
          left = a - x * c,
          right = u - x * w;
        if (right === 0n) values.push([v, w]);
        if (left * right < 0n) values.push([left * v - right * b, left * w - right * c]);
      });
      if (!values.length) return null;
      const lo = smaller(values.map(([v, w]) => ceiling(v, w)));
      const hi = larger(values.map(([v, w]) => divided(v, w)));
      return lo <= hi ? [lo, hi] : null;
    }

    function mapBlend(table, region, x, y) {
      // Recover a valid fixed recipe directly from the proved corners.
      // Projective barycentric weights, followed by scaling by 1 / entrant share.
      const face = region.guaranteed;
      ensure(contains(face, x, y), "The point is outside the guaranteed region.");
      const pts = vertices(face),
        r = [x, y, 1n];
      const det = ([a, b, c], [s, t, u], [l, m, n]) =>
        a * (t * n - u * m) + b * (u * l - s * n) + c * (s * m - t * l);
      let indices = [0],
        masses = [1n];
      if (pts.length === 2) {
        const [p, q] = pts,
          axis = p[0] * q[2] === q[0] * p[2] ? 1 : 0;
        indices = [0, 1];
        masses = [abs(q[axis] - r[axis] * q[2]) * p[2], abs(p[axis] - r[axis] * p[2]) * q[2]];
      }
      if (pts.length > 2) {
        let found = false;
        for (let i = 2; i < pts.length; i++) {
          const [a, b, c] = [pts[0], pts[i - 1], pts[i]];
          masses = [det(r, b, c) * a[2], det(a, r, c) * b[2], det(a, b, r) * c[2]];
          if (smaller(masses) >= 0n && sum(masses) > 0n) {
            indices = [0, i - 1, i];
            found = true;
            break;
          }
        }
        ensure(found, "Could not locate the certified triangle.");
      }
      const w = indices.map((i) => face.vertices[i].proof.weights.map(BigInt));
      const m = w.map((v) => v.at(-1)).reduce(lcm, 1n);
      const weights = reduced(
        idx(table.methods.length).map((j) => sum(w.map((v, k) => v[j] * masses[k] * (m / v.at(-1))))),
      );
      const current = setup(
        update(table, [
          [region.ids[0], show(x)],
          [region.ids[1], show(y)],
        ]),
      );
      const total = sum(weights);
      for (const g of current.groups)
        ensure(
          sum(g.ids.map((k) => loss(current, k, weights, "worst")[0])) <= total * g.cap,
          "Recipe did not verify.",
        );
      return weights;
    }
    function mapExclusion(table, region, x, y) {
      // Reconstruct a violated inequality from the exported signed tests.
      const p = setup(table);
      for (const item of region.possible.cuts) {
        const coeff = [0n, 0n, 0n];
        for (const [k, [j, signs]] of item.proof.tests.entries()) {
          const mass = BigInt(item.mass[k]),
            g = p.groups[j];
          coeff[2] -= g.cap * mass;
          for (const [l, i] of g.ids.entries()) {
            const sign = mass * { "+": 1n, "-": -1n, ".": 0n }[signs[l]];
            if (!sign) continue;
            const row = table.rows[i],
              dim = region.ids.indexOf(row.id);
            if (dim >= 0) {
              coeff[dim] += sign;
              coeff[2] -= sign * row.observed;
            } else coeff[2] += sign * p.bounds[i][Number(sign < 0n)];
          }
        }
        if (dot(coeff, [x, y, 1n]) > 0n) {
          const div = coeff.reduce(gcd, 0n);
          return coeff.map((v) => v / div);
        }
      }
      return null;
    }

    // A support derived for one request can settle many other requests for
    // free. Reuse only algebraic consequences of a checked cut or blend.
    function priceCut(p, result) {
      const credit = p.bounds.map(() => [0n, 0n]);
      const scores = Array(p.n).fill(0n);
      for (const [plane, mass] of result.proof) {
        const all = cut(p, plane.group, plane.signs, "worst");
        all.scores.forEach((s, j) => (scores[j] += s * mass));
        p.groups[plane.group].ids.forEach((i, k) => {
          const s = plane.signs[k];
          if (s !== ".") credit[i][Number(s === "+")] += mass;
        });
      }
      ensure(smaller(scores) > 0n, "The supporting signs did not verify.");
      return { need: scores.at(-1), gains: p.bounds.map(([l, h], i) => max(...credit[i]) * (h - l)) };
    }
    function priceBlend(p, w) {
      const cost = [],
        spare = p.groups.map((g, k) => {
          let limit = sum(w) * g.cap;
          for (const i of g.ids) {
            const before = loss(p, i, w, "best")[0],
              offset = dot(p.old[i], w);
            limit -= before;
            cost[i] = [k, p.bounds[i].map((v) => abs(offset + w.at(-1) * v) - before)];
          }
          ensure(limit >= 0n, "A blend failed the optimistic test.");
          return limit;
        });
      return { spare, cost };
    }
    function knownCorner(blends, ids, edges) {
      return blends.some(({ cost, spare }) => {
        const [k, a] = cost[ids[0]],
          first = a[edges[0]];
        if (first > spare[k]) return false;
        if (ids.length === 1) return true;
        const [g, b] = cost[ids[1]];
        return b[edges[1]] + (g === k ? first : 0n) <= spare[g];
      });
    }
    function design(table, limit = 512) {
      const p = setup(table);
      ensure(
        !p.unknown && p.pending.length <= 64 && p.table.rows.length <= 2048,
        "Use bounded ranges and up to 64 unresolved cases in 2,048 rows.",
      );
      const d = decide(p);
      ensure(d.state === "open", "Choose a study with an open decision.");
      const order = rank(p, d).order;
      const choices = [
        ...order.map((i) => [i]),
        ...order.flatMap((i, k) => order.slice(k + 1).map((j) => [i, j])),
      ];
      const price = (ids) => ids.reduce((s, i) => s + table.rows[i].cost, 0);
      choices.sort((a, b) => price(a) - price(b) || a.length - b.length);
      const doc = { cuts: [pack(d.worst)], blends: [pack(d.best)], reopen: null, rule_out: null };
      const cuts = [priceCut(p, d.worst)],
        blends = [priceBlend(p, d.best.weights)];
      const ruled = (ids) => cuts.some((c) => sum(ids.map((i) => c.gains[i])) < c.need);
      const corners = (ids) =>
        ids.length === 1
          ? [[0], [1]]
          : [
              [0, 0],
              [0, 1],
              [1, 0],
              [1, 1],
            ];
      const examples = (ids, values) => ids.map((i, k) => [table.rows[i].id, show(values[k])]);
      let steps = 0;
      for (const ids of choices) {
        if (steps >= limit || (doc.reopen && doc.rule_out)) break;
        if (!doc.reopen && !ruled(ids)) {
          const mixed = solve(
            { ...p, bounds: p.bounds.map((b, i) => (ids.includes(i) ? b : [b[1], b[0]])) },
            "best",
          );
          steps++;
          if (mixed.kind === "block" && cuts.length < 512) {
            cuts.push(priceCut(p, mixed));
            doc.cuts.push(pack(mixed));
          } else if (mixed.kind === "pass" && steps < limit) {
            const w = mixed.weights;
            ensure(w.at(-1) > 0n, "No entrant share.");
            const values = ids.map((i) => {
              const r = table.rows[i];
              return max(r.trial[0], min(r.trial[1], r.observed - near(dot(p.old[i], w), w.at(-1))));
            });
            const readings = examples(ids, values);
            steps++;
            const seen = solve(setup(update(table, readings)), "worst", [w]);
            if (seen.kind === "pass") doc.reopen = { readings, proof: pack(seen) };
          }
        }
        if (doc.rule_out) continue;
        for (const sides of corners(ids)) {
          if (steps >= limit || knownCorner(blends, ids, sides)) continue;
          const readings = examples(
            ids,
            ids.map((i, k) => table.rows[i].trial[sides[k]]),
          );
          steps++;
          const result = solve(setup(update(table, readings)), "best");
          if (result.kind === "block") {
            doc.rule_out = { readings, proof: pack(result) };
            break;
          }
          if (result.kind === "pass" && blends.length < 512) {
            blends.push(priceBlend(p, result.weights));
            doc.blends.push(pack(result));
          }
        }
      }
      function quote(goal) {
        const witness = doc[goal];
        const keySet = new Map(table.rows.map((r, i) => [r.id, i]));
        const cases = witness?.readings.map(([id]) => id);
        const cost = cases ? price(cases.map((c) => keySet.get(c))) : null;
        let minimum = null;
        for (const ids of choices) {
          if (cost !== null && price(ids) >= cost) {
            minimum = cost;
            break;
          }
          const excluded =
            goal === "reopen" ? ruled(ids) : corners(ids).every((sides) => knownCorner(blends, ids, sides));
          if (!excluded) {
            minimum = price(ids);
            break;
          }
        }
        const status =
          minimum === null
            ? "excluded"
            : !witness
              ? "incomplete"
              : minimum === cost
                ? "minimum"
                : "candidate";
        return {
          status,
          lower_bound: minimum,
          ...(witness ? { cost, cases, example: Object.fromEntries(witness.readings) } : {}),
        };
      }
      return {
        doc,
        report: {
          options: choices.length,
          scope: "One or two bounded readings",
          reopen: quote("reopen"),
          rule_out: quote("rule_out"),
          additional_solves: steps,
        },
      };
    }
    async function designReceipt(table, initial, proposal) {
      ensure(initial.state === "open" && proposal.doc, "No supported design.");
      return { format: "second-wind/design/1", initial: await receipt(table, initial), ...proposal.doc };
    }

    async function receipt(table, d) {
      ensure(d.state !== "limit", "No decision was proved.");
      return {
        format: "second-wind/screen/1",
        input: await digest(table),
        state: d.state,
        prior: d.prior,
        best: d.best,
        worst: d.worst,
        ...(d.q ? { question: d.q } : {}),
      };
    }
    return {
      integer,
      interval,
      show,
      scale,
      edge,
      known,
      ratio,
      pairText,
      sum,
      parse,
      split,
      csv,
      canonical,
      update,
      responses,
      request,
      digest,
      receipt,
      setup,
      decide,
      rank,
      question,
      analyze,
      restore,
      region,
      mapReceipt,
      follow,
      mapBlend,
      design,
      designReceipt,
      mapExclusion,
      vertices,
      slice,
      predict,
    };
  }
  const api = createEngine();
  // Only static code goes into a worker. Data arrive as structured messages.
  function background() {
    if (!root.Worker || !root.URL?.createObjectURL) return null;
    const code =
      "const engine=(" +
      createEngine.toString() +
      ")();\n" +
      "onmessage=({data:{id,table,index}})=>{try{postMessage({id,result:index==='design'?engine.design(table):Array.isArray(index)?engine.region(table,index):engine.analyze(table,index)})}catch(e){postMessage({id,error:e.message})}};";
    const url = root.URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
    try {
      return new Worker(url);
    } catch {
      return null;
    } finally {
      root.URL.revokeObjectURL(url);
    }
  }
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.WindScreen = Object.freeze({ ...api, background });
})(globalThis);
