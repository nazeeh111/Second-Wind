"use strict";
// Independent implementation of the sparse transit screen. Sweep each observation's
// entry/exit events instead of folding the whole series at every interval midpoint.
const WindTransit = (() => {
  const day = 1e9;
  function median(a) {
    const v = [...a].sort((x, y) => x - y);
    return (v[Math.floor((v.length - 1) / 2)] + v[Math.floor(v.length / 2)]) / 2;
  }
  function sweep(light, orbit) {
    if (light.target !== orbit.target) throw Error("Timing and observations are from different stars.");
    const epoch = Math.round(orbit.epoch * day);
    const p = 2 * Math.round(orbit.period * day),
      half = Math.round(orbit.duration * day);
    const samples = light.points.map(([time, v]) => [
      2 * (Math.round(time * day) - epoch),
      Math.round(v * 1e6),
    ]);
    const mid = median(samples.map((r) => r[1]));
    const cap = 3 * 1.4826 * Math.max(1, median(samples.map((r) => Math.abs(r[1] - mid))));
    const signal = samples.map((r) => Math.max(-cap, Math.min(cap, r[1] - mid)) / 1000);
    const events = new Map([
      [0, []],
      [p, []],
    ]);
    const insert = (x, i, n, add) => {
      if (x < 0 || x > p) return;
      if (!events.has(x)) events.set(x, []);
      events.get(x).push([i, n, add]);
    };
    const visits = new Map(),
      current = new Map();
    const change = (i, n, add) => {
      if (add) {
        const members = visits.get(n) || new Set();
        members.add(i);
        visits.set(n, members);
        current.set(i, n);
      } else {
        const members = visits.get(n);
        if (!members?.has(i)) throw Error("Inconsistent observation boundary");
        members.delete(i);
        if (!members.size) visits.delete(n);
        current.delete(i);
      }
    };
    const score = () => {
      if (current.size < 3 || visits.size < 2) return null;
      let sum = 0;
      for (const members of visits.values()) {
        let v = 0;
        for (const i of members) v += signal[i];
        sum += v / members.size;
      }
      return sum / Math.sqrt(visits.size);
    };
    const phases = [];
    for (const [i, [v]] of samples.entries()) {
      const n = Math.floor((v + p / 2) / p);
      const delta = v - n * p;
      phases.push(delta / p);
      if (delta >= -half && delta < half) change(i, n, true);
      for (const [d, k] of [
        [delta, n],
        [delta + p, n - 1],
      ]) {
        insert(d - half, i, k, true);
        insert(d + half, i, k, false);
      }
    }
    const indices = [...current.keys()],
      count = visits.size,
      original = score();
    const means = [0, 0],
      nums = [0, 0];
    samples.forEach((r, i) => {
      const inside = Number(current.has(i));
      means[inside] += r[1];
      nums[inside]++;
    });
    const depth = nums[0] && nums[1] ? (means[1] / nums[1] - means[0] / nums[0]) / 1000 : null;
    const cuts = [...events.keys()].sort((a, b) => a - b);
    let coverage = 0,
      upper = 0;
    const bands = [];
    for (let j = 0; j + 1 < cuts.length; j++) {
      const x = cuts[j],
        width = cuts[j + 1] - x;
      for (const args of events.get(x)) change(...args);
      const s = score();
      if (s === null) continue;
      coverage += width;
      if (original !== null && s >= original - 1e-9) upper += width;
      bands.push({ x, width, score: s });
    }
    const tail = original === null || !coverage ? null : upper / coverage;
    const verdict = tail === null ? "insufficient" : original > 0 && 20 * upper <= coverage ? "pass" : "miss";
    const sorted = bands.sort((a, b) => b.score - a.score);
    const radius = (2 * day) / 288;
    let shifted = 0,
      larger = 0;
    for (let j = 0; j < sorted.length;) {
      const first = sorted[j].score;
      let k = j;
      while (k < sorted.length && first - sorted[k].score < 1e-9) larger += sorted[k++].width;
      if (first > 0 && 20 * larger <= coverage) {
        for (let m = j; m < k; m++)
          for (const off of [0, -p]) {
            const a = sorted[m].x + off,
              b = a + sorted[m].width;
            shifted += Math.max(0, Math.min(radius, b) - Math.max(-radius, a));
          }
      }
      j = k;
    }
    return {
      indices,
      phases,
      visits: count,
      depth_mmag: depth,
      score: original,
      tail,
      coverage: coverage / p,
      robust5: shifted / (2 * radius),
      verdict,
      points: samples.length,
    };
  }
  // Diagnostic substitutions are never written to a notebook or used to select a timing.
  function contrast(light, first, last) {
    if (first.target !== last.target || light.target !== first.target) throw Error("Choose one star.");
    const a = Math.round(first.epoch * day),
      b = Math.round(last.epoch * day),
      p = Math.round(last.period * day);
    const quotient = (a - b) / p;
    const lo = Math.floor(quotient);
    const rest = a - b - lo * p;
    const cycles = 2 * rest < p || (2 * rest === p && lo % 2 === 0) ? lo : lo + 1;
    const shifted = { ...last, epoch: (b + cycles * p) / day };
    const names = ["epoch", "period", "duration"];
    const tests = Array.from({ length: 8 }, (_, mask) => {
      const fields = names.filter((v, j) => mask & (1 << j));
      const orbit = { ...first };
      for (const key of fields) orbit[key] = shifted[key];
      const ok = orbit.duration < orbit.period;
      return { fields, orbit, result: ok ? sweep(light, orbit) : null };
    });
    const matches = tests
      .map((t, i) => (t.result?.verdict === tests[7].result.verdict ? i : null))
      .filter((i) => i !== null);
    const minimal = matches.filter((i) => !matches.some((j) => i !== j && (j & i) === j));
    return { tests, minimal, cycles, offset_hours: (24 * (b + cycles * p - a)) / day };
  }
  return { sweep, median, contrast };
})();
if (typeof module !== "undefined" && module.exports) module.exports = WindTransit;
