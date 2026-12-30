"use strict";
// Review arbitrary exports before giving them to the exact engine. Keep the
// source fields as text. Unknown columns are never executed as expressions.
(function (root) {
  const E = root.WindScreen;
  const roles = {
    id: "Case ID",
    group: "Group",
    observed: "Observed value",
    budget: "Error limit",
    reference: "Reference prediction",
    cost: "Reading cost",
    old: "Earlier method",
    trial: "New method",
    ignore: "Ignore",
  };
  const aliases = {
    id: [
      "id",
      "case",
      "case id",
      "key",
      "sample",
      "sample id",
      "identifier",
      "jid",
      "specimen",
      "run id",
      "record id",
    ],
    group: ["group", "group id", "batch", "stratum", "regime", "condition", "site", "cohort", "split"],
    observed: [
      "observed",
      "observation",
      "outcome",
      "target",
      "actual",
      "truth",
      "ground truth",
      "measured",
      "measured value",
      "label",
      "y",
      "y true",
    ],
    budget: [
      "budget",
      "limit",
      "error limit",
      "max mae",
      "tolerance",
      "allowance",
      "mae limit",
      "error budget",
    ],
    reference: ["reference", "reference prediction", "reference value"],
    cost: ["cost", "price", "reading cost", "effort"],
  };
  function infer(grid) {
    const [header, ...body] = grid;
    const norm = (s) =>
      s
        .toLowerCase()
        .replace(/[_.-]+/g, " ")
        .trim();
    const guess = header.map((name, k) => {
      const field = Object.keys(aliases).find((v) => aliases[v].includes(norm(name)));
      if (field) return field;
      try {
        const data = body.slice(0, 100).map((r) => E.interval(r[k]));
        return data.some((x) => !x || x[0] !== x[1]) ? "trial" : "old";
      } catch {
        return "ignore";
      }
    });
    // Most standalone sheets put the incoming estimates at the right.
    // These guesses are editable before the table is accepted.
    if (!guess.includes("trial") && guess.filter((x) => x === "old").length > 1)
      guess[guess.lastIndexOf("old")] = "trial";
    return guess;
  }
  function fromGrid(grid, assigned, { numbered = false, flat = "", arrival = "" } = {}) {
    const [header, ...body] = grid;
    const indexes = (key) => assigned.flatMap((v, i) => (v === key ? [i] : []));
    const ensure = (ok, msg) => {
      if (!ok) throw Error(msg);
    };
    for (const name of ["id", "observed", "group", "budget", "reference", "cost", "trial"])
      ensure(indexes(name).length < 2, "Choose only one column for " + roles[name].toLowerCase() + ".");
    ensure(assigned.includes("observed"), "Choose which column contains the observed values.");
    ensure(assigned.includes("id") || numbered, "Choose a case ID column or agree to number the rows.");
    ensure(
      !(assigned.includes("budget") && assigned.includes("reference")),
      "Use a reference or an error limit, one at a time.",
    );
    ensure(assigned.includes("old"), "Choose at least one earlier method.");
    ensure(assigned.includes("trial") || arrival.trim(), "Choose a new method or give it a name.");
    const goal = assigned.includes("reference") ? "reference" : "budget";
    if (!assigned.includes(goal)) {
      ensure(
        flat.trim() && E.integer(flat.trim()) >= 0n,
        "Enter a nonnegative mean error limit or choose a reference.",
      );
    }
    const incoming = indexes("trial")[0],
      previous = indexes("old");
    const names = [...previous.map((i) => header[i]), incoming == null ? arrival.trim() : header[incoming]];
    for (const name of names)
      ensure(
        ![
          "id",
          "case",
          "observed",
          "actual",
          "outcome",
          "target",
          "group",
          "budget",
          "cost",
          "reference",
        ].includes(name.toLowerCase()),
        "Rename the method “" + name + "” to distinguish it from a required field.",
      );
    const get = (row, role, alt) => row[assigned.indexOf(role)] ?? alt;
    const rows = body.map((r, k) => [
      get(r, "id", "Row-" + (k + 1)),
      get(r, "group", "All"),
      get(r, "observed"),
      get(r, goal, flat.trim()),
      get(r, "cost", "1"),
      ...previous.map((i) => r[i]),
      incoming == null ? "?" : r[incoming],
    ]);
    const line = (row) => row.map((s) => '"' + s.replaceAll('"', '""') + '"').join(",");
    return E.parse([["id", "group", "observed", goal, "cost", ...names], ...rows].map(line).join("\n"));
  }
  function warnings(table) {
    const rows = table.rows,
      messages = [];
    if (rows.length < 20) return messages;
    const seen = new Map([[rows.map((r) => r.observed).join(","), "the observations"]]);
    const ref = rows.map((r) => r.target).join(",");
    if (table.target === "reference" && !seen.has(ref)) seen.set(ref, "the reference");
    const cmp = (a, b) => (a > b ? 1 : a < b ? -1 : 0);
    table.methods.forEach((name, i) => {
      const trial = i === table.methods.length - 1;
      const subset = trial ? rows.filter(E.known) : rows,
        n = subset.length;
      if (n < 20) return;
      const values = subset.map((r) => (trial ? r.trial[0] : r.old[i]));
      if (n === rows.length) {
        const key = values.join(",");
        if (seen.has(key)) {
          messages.push(name + " exactly matches " + seen.get(key) + ". Check the columns.");
          return;
        }
        seen.set(key, name);
      }
      const obs = subset.map((r) => r.observed).sort(cmp),
        trim = Math.floor(n / 100);
      values.sort(cmp);
      const width = values[n - 1 - trim] - values[trim];
      if (width * 10000n <= obs[n - 1] - obs[0])
        messages.push(
          name +
            " spans only " +
            E.show(width) +
            " across the middle " +
            (n - 2 * trim) +
            " of " +
            n +
            " known values. Check the source and units.",
        );
    });
    return messages;
  }
  root.WindColumns = Object.freeze({ roles, infer, fromGrid, warnings });
})(globalThis);
