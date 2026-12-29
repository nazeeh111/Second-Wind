/* Independent implementation of the small open allocation model for the file edition.
   Scores use no site, channel, labels or re-encoded sizes. */
(function (root) {
  "use strict";
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const gcd = (a, b) => (b === 0 ? Math.abs(a) : gcd(b, a % b));
  function entropy(values) {
    const hist = new Map();
    for (const v of values) hist.set(v, (hist.get(v) || 0) + 1);
    let n = 0;
    for (const count of hist.values()) {
      const q = count / values.length;
      n -= q * Math.log2(q);
    }
    return n;
  }
  function featureVector(w, old) {
    const mask = w.map((x) => x === -32768),
      gaps = mask.filter(Boolean).length;
    const valid = w.filter((x) => x !== -32768);
    if (!valid.length) valid.push(0);
    const scale = Math.max(1, valid.reduce(gcd, 0));
    const diff = (a) => (a.length > 1 ? a.slice(1).map((v, i) => v - a[i]) : [0]);
    const delta = diff(valid),
      jumps = delta.map(Math.abs).sort((a, b) => a - b);
    const width = (v) => 32 - Math.clz32(Math.abs(v));
    const bits = delta.map(width);
    const med = jumps[Math.floor(jumps.length / 2)],
      tail = jumps[Math.floor(0.9 * jumps.length)];
    const peak = jumps.at(-1),
      spread = Math.max(...valid) - Math.min(...valid);
    const signed = delta.slice(1).filter((d, i) => d * delta[i] < 0).length;
    const zeros = jumps.filter((v) => v === 0).length;
    const cost =
      (jumps.reduce((n, x) => n + 1 + width(Math.floor(x / scale)), 0) + width(valid[0] / scale)) / 8;
    const lag = valid.length > 24 ? valid.slice(24).map((v, i) => Math.abs(v - valid[i])) : [0];
    return [
      old,
      gaps,
      mask.filter((v, i) => v && !mask[i - 1]).length,
      +mask[0] + Number(mask.at(-1)),
      mask.indexOf(true),
      scale,
      Math.log2(scale),
      new Set(valid).size,
      entropy(valid),
      spread,
      Math.max(...valid.map(Math.abs)),
      mean(valid.map(Math.abs)),
      zeros / jumps.length,
      entropy(delta),
      mean(jumps),
      med,
      tail,
      peak,
      mean(jumps) / scale,
      med / scale,
      tail / scale,
      peak / scale,
      mean(bits),
      jumps.filter((x) => x > med * 4).length,
      Math.max(...bits) - Math.min(...bits),
      mean(jumps) / (1 + spread),
      mean(diff(delta).map(Math.abs)),
      mean(lag),
      signed,
      zeros,
      mask.slice(1).filter((v, i) => v !== mask[i]).length,
      entropy(valid.map((v) => v >> 8)),
      cost + Math.min(17, 1 + gaps) + 2 * (scale > 1),
      width(valid[0]),
    ];
  }
  function score(model, words, old) {
    const x = featureVector(words, old);
    if (x.length !== model.features.length) throw Error("Wrong feature count.");
    const heads = model.outcomes.map(() => []);
    for (const tree of model.trees) {
      let node = tree;
      while (node.length === 4) node = node[x[node[0]] <= node[1] ? 2 : 3];
      node.forEach((v, i) => heads[i].push(v));
    }
    return Object.fromEntries(model.outcomes.map((key, i) => [key, Number(mean(heads[i]).toFixed(7))]));
  }
  async function signature(words) {
    if (!root.crypto?.subtle)
      throw Error("This browser cannot check packet identity. Use the Python prioritize command.");
    const buffer = new ArrayBuffer(256),
      view = new DataView(buffer);
    words.forEach((w, i) => view.setInt16(i * 2, w, true));
    return Array.from(new Uint8Array(await root.crypto.subtle.digest("SHA-256", buffer)), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }
  async function order(model, text) {
    const raw = text.trim();
    const rows = raw.startsWith("[")
      ? JSON.parse(raw)
      : raw
          .split(/\r?\n/)
          .filter((s) => s.trim())
          .map((t) => JSON.parse(t));
    if (!Array.isArray(rows) || rows.length > 5000) throw Error("Choose up to 5,000 packets.");
    const ids = new Set(),
      hashes = new Set(),
      eligible = [];
    for (const row of rows) {
      if (
        !row ||
        Object.keys(row).sort().join(",") !== "budget,id,old_minimum,words" ||
        typeof row.id !== "string" ||
        !/^[a-z0-9][a-z0-9_.:-]{0,119}$/.test(row.id) ||
        ids.has(row.id) ||
        !Number.isInteger(row.old_minimum) ||
        row.old_minimum < 1 ||
        row.old_minimum > 260 ||
        !Number.isInteger(row.budget) ||
        !Array.isArray(row.words) ||
        row.words.length !== 128 ||
        row.words.some((v) => !Number.isInteger(v) || v < -32768 || v > 32767)
      )
        throw Error("Check packet IDs, the 128 signed words and original byte counts.");
      ids.add(row.id);
      if (row.budget !== 96 || row.old_minimum <= 96 || !row.words.includes(-32768)) continue;
      const sig = await signature(row.words);
      if (hashes.has(sig)) continue;
      hashes.add(sig);
      eligible.push({
        id: row.id,
        old: row.old_minimum,
        signature: sig,
        words: row.words,
        canScale: row.words.filter((w) => w !== -32768).reduce(gcd, 0) > 1,
        ...score(model, row.words, row.old_minimum),
      });
    }
    return { eligible, skipped: rows.length - eligible.length };
  }
  root.WindPolicy = { featureVector, score, order };
})(globalThis);
