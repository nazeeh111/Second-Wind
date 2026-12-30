"use strict";
// The same workspace runs from Start.html, the notebook and its offline reader.
// No storage is touched until the investigator explicitly saves a file or record.
(function (root) {
  const E = root.WindScreen,
    C = root.WindColumns;
  const demo =
    "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13\n";
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const count = (n, word) => n.toLocaleString("en-US") + " " + word + (n === 1 ? "" : "s");
  const totalCost = (rows) => rows.reduce((s, r) => s + r.cost, 0);
  const txt = (n) => E.show(BigInt(n));
  const tag = (action, label, attrs = "") =>
    `<button type="button" data-do="${action}" ${attrs}>${label}</button>`;
  const art = {
    up: "M12 17V3m-5 5 5-5 5 5M4 15v5h16v-5",
    down: "M12 3v13m-5-5 5 5 5-5M4 15v5h16v-5",
    undo: "M8 5 3 10l5 5M4 10h10a6 6 0 0 1 0 12h-2",
    arrow: "M4 12h16m-6-6 6 6-6 6",
    plus: "M5 12h14M12 5v14",
    ok: "M4 12l5 5L20 6",
    left: "M20 12H4m6-6-6 6 6 6",
    close: "M6 6l12 12M18 6 6 18",
    scales: "M3 6h18v12H3zM7 6v4m5-4v7m5-7v4",
  };
  const icon = (name) =>
    `<svg width="16" height="16" aria-hidden="true" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"><path d="${art[name]}"/></svg>`;
  const small = (s) => `<span class="wn-small">${s}</span>`;
  const badge = (s, style = "") => `<span class="wn-legend ${style}">${s}</span>`;
  const showPair = (bounds) =>
    bounds === null
      ? "Unknown"
      : bounds[0] === bounds[1]
        ? E.show(bounds[0])
        : E.show(bounds[0]) + " to " + E.show(bounds[1]);
  const inside = (m, b) => b.kind === "range" && BigInt(b.low) <= m && m <= BigInt(b.high);
  const classify = (m, q) =>
    inside(m, q.guaranteed)
      ? "reopened"
      : q.possible.kind === "empty" || (q.possible.kind === "range" && !inside(m, q.possible))
        ? "blocked"
        : q.possible.kind === "limit" || q.guaranteed.kind === "limit"
          ? "limit"
          : "open";
  const bounded = (x, a, b) => (x < a ? a : x > b ? b : x);
  const ratio = (x, y) => Number((x * 1000000n) / y) / 10000;
  function recipe(methods, w) {
    return w
      .map((n, i) => (n ? `<span>${esc(methods[i])} <b>${E.ratio(n, E.sum(w))}</b></span>` : ""))
      .filter(Boolean)
      .join(" + ");
  }
  function mean(x, d) {
    // The ratio can be much larger than a JS Number even for small final means.
    const k = (x * 1000000n) / d;
    return ((x * 1000000n) % d ? "≈ " : "") + E.show(k);
  }
  const hint = (mode) =>
    ({
      confirm:
        "A blend fits at the estimated values. The order favors readings that could close the largest remaining shortfall per unit of cost.",
      challenge:
        "The current estimates suggest a failure. The order favors readings that would best test that suspicion per unit of cost.",
      disagreement: "The order favors large earlier errors relative to the group limit and reading cost.",
    })[mode];
  function zoneText(bound, trial) {
    if (bound.kind === "limit") return "Unresolved";
    if (bound.kind === "unbounded") return "Other values missing";
    if (bound.kind === "empty") return "No single value";
    const a = BigInt(bound.low),
      b = BigInt(bound.high);
    if (!trial && a === -E.edge && b === E.edge) return "All supported values";
    if (!trial && a === -E.edge) return "Up to " + txt(b);
    if (!trial && b === E.edge) return "From " + txt(a);
    return showPair([a, b]);
  }
  function domain(r, q) {
    if (r.trial) return r.trial;
    // The plotted span is a view, never an assumed bound on an unknown.
    const points = [r.observed, ...r.old];
    for (const k of [q.possible, q.guaranteed]) {
      if (k.kind !== "range") continue;
      if (BigInt(k.low) > -E.edge) points.push(BigInt(k.low));
      if (BigInt(k.high) < E.edge) points.push(BigInt(k.high));
    }
    points.sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    const a = points[0],
      b = points.at(-1),
      pad = (b - a) / 6n || E.scale;
    return [bounded(a - pad, -E.edge, E.edge), bounded(b + pad, -E.edge, E.edge)];
  }
  function ruler(r, q) {
    const [a, b] = domain(r, q),
      marks = new Set([a, b]);
    const percent = (x) => ratio(x - a, b - a);
    for (const k of [q.possible, q.guaranteed]) {
      if (k.kind === "range") {
        marks.add(bounded(BigInt(k.low), a, b));
        marks.add(bounded(BigInt(k.high), a, b));
      }
    }
    const ticks = [...marks].sort((x, y) => (x < y ? -1 : 1));
    // One shared transform places the bands, endpoints and preview cursor.
    const band = (k, name) => {
      if (k.kind !== "range") return "";
      const left = percent(bounded(BigInt(k.low), a, b)),
        right = percent(bounded(BigInt(k.high), a, b));
      return `<span class="wn-zone ${name}" style="left:${left}%;width:${right - left}%"></span>`;
    };
    let edge = -1,
      axis = "";
    for (const m of ticks) {
      const pos = percent(m),
        size = txt(m).length;
      const need = 1 + size * 1.25;
      const show = m === a || m === b || (pos > edge + need && pos < 100 - need - txt(b).length / 2);
      if (show) edge = pos;
      const narrow =
        size > 7 ||
        pos < 18 ||
        pos > 82 ||
        (ticks.length > 5 &&
          q.guaranteed.kind === "range" &&
          m !== BigInt(q.guaranteed.low) &&
          m !== BigInt(q.guaranteed.high));
      axis += `<span style="left:${pos}%" class="wn-mark ${m === a ? "wn-first" : m === b ? "wn-last" : narrow ? "wn-fine" : ""}">${show ? "<span>" + txt(m) + "</span>" : ""}</span>`;
    }
    const title = "Preview a result for " + r.id;
    return `<div class="wn-ruler" aria-label="${esc(title)}">
      <div class="wn-track" aria-hidden="true">
      <span class="wn-no"></span>
      ${q.possible.kind === "limit" ? '<span class="wn-zone"></span>' : band(q.possible, "")}
      ${band(q.guaranteed, "wn-fit")}
      ${axis}<span class="wn-marker" hidden><span></span></span></div>
      <input type="range" min="0" max="100000" step="1" value="50000" aria-label="${esc(title)}" aria-valuetext="Move to try a value">
    </div>`;
  }
  function rangeGuide(row, q) {
    const inner = q.guaranteed,
      outer = q.possible;
    const rows = [];
    if (inner.kind === "range") rows.push([badge("Reopens", "wn-blue"), zoneText(inner, row.trial)]);
    else if (inner.kind === "limit") rows.push([badge("Reopens", "wn-blue"), "Search incomplete"]);
    const a = row.trial?.[0] ?? -E.edge,
      b = row.trial?.[1] ?? E.edge;
    if (outer.kind === "range") {
      const low = BigInt(outer.low),
        high = BigInt(outer.high);
      const outside = [low > a ? "Below " + txt(low) : "", high < b ? "above " + txt(high) : ""]
        .filter(Boolean)
        .join(" or ");
      const undecided = [];
      if (inner.kind === "range") {
        if (low < BigInt(inner.low)) undecided.push(txt(low) + " to under " + txt(inner.low));
        if (high > BigInt(inner.high)) undecided.push("over " + txt(inner.high) + " to " + txt(high));
      } else undecided.push(zoneText(outer, row.trial));
      if (undecided.length) {
        const words = undecided.join(" or ");
        rows.push([badge("Needs more data"), words[0].toUpperCase() + words.slice(1)]);
      }
      if (outside)
        rows.push([badge("Rules it out", "wn-dark"), outside[0].toUpperCase() + outside.slice(1)]);
    } else
      rows.push([
        badge("Rules it out", "wn-dark"),
        outer.kind === "empty" ? "Every value" : "Search incomplete",
      ]);
    return `<div class="wn-key">${rows.map(([k, v]) => `<div>${k}<b>${v}</b></div>`).join("")}</div>`;
  }
  function groupTable(d) {
    const { weights, groups } = d.extra;
    return `<table><thead><tr><th>Group</th><th>Cases</th><th>Worst mean error</th><th>Limit</th></tr></thead>
      <tbody>${groups
        .map((g) => {
          const d = E.sum(weights) * E.scale * BigInt(g.n);
          return `<tr><th>${esc(g.name)}</th><td>${g.n}</td><td>${mean(g.total, d)}</td><td>${mean(g.allowance, d)}</td></tr>`;
        })
        .join("")}</tbody></table>`;
  }
  function save(name, body) {
    if (body.length > 8000000) throw Error("File exceeds the 8 MB portable limit. Choose a smaller panel.");
    const bridge = root.webkit?.messageHandlers?.secondwind;
    const file = "study." + name;
    if (bridge) return bridge.postMessage({ url: "save", file, text: body });
    const href = URL.createObjectURL(
      new Blob([body], { type: name.endsWith("csv") ? "text/csv;charset=utf-8" : "application/json" }),
    );
    const a = document.createElement("a");
    a.href = href;
    a.download = file;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 30000);
    return "requested";
  }

  function create({ archive, initial, trial, download = save } = {}) {
    const el = document.createElement("div");
    el.className = "wind-next";
    const $ = (s) => el.querySelector(s),
      $all = (s) => [...el.querySelectorAll(s)];
    let model = {
      name: initial?.name ?? "Camera calibration",
      table: E.parse(initial?.table ?? demo),
      demo: !initial,
      ...(trial ? { stage: 0 } : {}),
    };
    let undo = [],
      page = 0,
      grid = null,
      query = "",
      mode = "study",
      choice = null,
      answer = null,
      busy = false;
    let worker = null,
      ticket = 0,
      delay = null,
      disposed = false,
      previewWorker = null,
      previewId = 0;
    let dialogName = "",
      newName = "",
      response = "",
      original = "";
    const state = () => model;
    const current = () => model.table.rows[answer?.index];
    const method = () => model.table.methods.at(-1);
    const title = () => esc(model.name);
    const nw = () => model.table.rows.filter((r) => !E.known(r));
    function message(s, problem = true, where = "") {
      const entry = $(where || "[data-message]");
      if (!entry) return;
      entry.textContent = s;
      entry.hidden = !s;
      entry.className = problem ? "wn-warning" : "wn-small";
      if (s && problem) entry.scrollIntoView?.({ block: "nearest" });
    }
    function stop() {
      ticket++;
      previewId++;
      clearTimeout(delay);
      worker?.terminate();
      previewWorker?.terminate();
      worker = previewWorker = null;
    }
    function destroy() {
      disposed = true;
      stop();
      el.replaceChildren();
    }
    function choose(next, focus = null) {
      if (next === model) return;
      undo = [model, ...undo.slice(0, 11)];
      model = next;
      query = "";
      page = 0;
      grid = null;
      original = "";
      response = "";
      dialogName = null;
      run(focus);
    }
    function back() {
      if (!undo.length) return;
      model = undo.shift();
      query = "";
      page = 0;
      choice = null;
      run();
    }
    function run(index = choice) {
      stop();
      mode = "study";
      choice = index;
      answer = null;
      const n = ticket;
      const table = model.table;
      el.innerHTML =
        header() +
        `<section class="wn-card wn-pad" role="status"><h2>Checking ${count(table.rows.length, "case")}…</h2>
       <div class="wn-skeleton"></div><p>Searching for a proof and the next decision range.</p>
       ${tag("stop", "Stop search")}</section>`;
      const done = ({ error, result }) => {
        if (disposed || ticket !== n) return;
        worker?.terminate();
        worker = null;
        if (error) {
          el.innerHTML =
            header() +
            `<section class="wn-card wn-pad"><h2>Couldn’t finish the check</h2><p class="wn-warning" role="alert">${esc(error)}</p>
          <div class="wn-actions">${tag("retry", "Try again")}${tag("csv", "Save table")}</div></section>`;
          return;
        }
        answer = result;
        render();
      };
      if (initial?.laterFile && initial.table === E.csv(table)) {
        // Reopen the measured recipe, even if another optimal solution exists.
        WindCheck.verify(table, initial.proof)
          .then(() => {
            if (disposed || ticket !== n) return;
            done({ result: E.restore(table, initial.proof) });
          })
          .catch((e) => done({ error: e.message }));
      } else compute(false, table, index, n, done);
    }
    function compute(whatIf, table, index, n, done) {
      const local = () =>
        setTimeout(() => {
          if (disposed || (whatIf ? previewId : ticket) !== n) return;
          try {
            done({
              result:
                index === "design"
                  ? E.design(table)
                  : Array.isArray(index)
                    ? E.region(table, index)
                    : E.analyze(table, index),
            });
          } catch (err) {
            done({ error: err.message });
          }
        }, 0);
      let thread;
      try {
        thread = E.background();
      } catch {}
      if (!thread) return local();
      if (whatIf) previewWorker = thread;
      else worker = thread;
      thread.onmessage = (e) => {
        thread.terminate();
        if (e.data.id === n) done(e.data);
      };
      thread.onerror = (e) => {
        thread.terminate();
        e.preventDefault();
        local();
      };
      try {
        thread.postMessage({ id: n, table, index });
      } catch {
        thread.terminate();
        local();
      }
    }
    const topNote = () =>
      `<div class="wn-sub">${model.demo ? "Worked example · " : ""}${title()} · ${count(model.table.rows.length, "case")} · ${count(new Set(model.table.rows.map((r) => r.group)).size, "group")}</div>`;
    function header() {
      return `<div class="wn-heading"><div><h1>Next measurement</h1>${topNote()}</div><div class="wn-actions">
      ${undo.length ? tag("undo", icon("undo") + "Undo") : ""}
      ${tag("verify", icon("ok") + "Check proof")}
      ${tag("new", icon("up") + "Use my data")}
      </div></div>
      <div role="status" data-message hidden></div>`;
    }
    const how = () => `<details class="wn-how"><summary>How the decision works</summary>
      <p>Give every method a nonnegative share, with all shares adding to one. Use those same shares for all cases. Each group’s mean absolute error must be at most ${model.table.target === "budget" ? "the average of its error limits" : "the reference prediction’s mean absolute error in that group"}. A single case can exceed its own limit if its group still fits.</p>
      <p>Blue means at least one fixed blend works for every value still allowed in the other rows. The blend can vary with the reading you try. In the striped region no blend can work. In grey there is no conclusion yet. An unknown value can cancel its entire error in the optimistic check, so a grey result may still turn out to be impossible.</p>
      <p>Every value in a stated range is allowed independently. Endpoints are included. Calculations use exact millionths. Search limits never count as a decision. Test any blend on separate data before relying on it.</p>
      ${answer?.state === "open" ? `<p>${hint(answer.approach)} For the order only, missing values use earlier methods weighted by agreement with known readings. Ranges use midpoints. The proof uses neither guess.</p>` : ""}
      </details>`;
    let pairIndex, combined;

    function candidates() {
      const out = answer.order.filter((k) => model.table.rows[k].trial);
      if (out.includes(answer.index)) return [answer.index, ...out.filter((i) => i !== answer.index)];
      return out;
    }
    function openMap(pair = candidates().slice(0, 2)) {
      stop();
      mode = "region";
      pairIndex = pair;
      combined = null;
      const n = ticket;
      const field = (side) =>
        `<label>${side === 0 ? "Horizontal case" : "Vertical case"}<select data-axis="${side}">${candidates()
          .map((i) => {
            const row = model.table.rows[i];
            return `<option value="${i}"${i === pair[side] ? " selected" : ""}${i === pair[1 - side] ? " disabled" : ""}>${esc(row.id)} · ${esc(row.group)}</option>`;
          })
          .join("")}</select></label>`;
      el.innerHTML = `<div class="wn-heading"><div><h1>Two readings together</h1>${topNote()}</div>${tag("cancel", icon("left") + "One reading")}</div>
      <div data-message hidden role="status"></div>
      <section class="wn-card">
        <div class="wn-spread wn-cardtitle"><div><h2>${esc(method())}</h2><p class="wn-muted">Which pairs of readings change the decision?</p></div>
        <div class="wn-actions wn-axes">${field(0)}${field(1)}</div></div>
        <div data-region><div class="wn-pad" role="status">Checking every edge…<div class="wn-skeleton"></div></div></div>
      </section>`;
      compute(false, model.table, pair, n, ({ result, error }) => {
        if (n !== ticket || disposed) return;
        worker?.terminate();
        worker = null;
        if (!result) {
          $("[data-region]").innerHTML =
            `<div class="wn-pad"><h2>Map unavailable</h2><p>${esc(error || "The search stopped before all edges could be proved. Choose another pair or test one reading.")}</p>${tag("cancel", "One reading")}</div>`;
          return;
        }
        combined = result;
        drawMap();
      });
    }
    const axisRows = () => pairIndex.map((i) => model.table.rows[i]);
    const toPlot = (k, n, d = 1n) => {
      const [a, b] = model.table.rows[pairIndex[k]].trial;
      return ratio(n - a * d, d * (b - a));
    };
    function drawMap() {
      const [x, y] = axisRows();
      function face(piece, css) {
        const shape = E.vertices(piece).map(([a, b, d]) => [toPlot(0, a, d), 100 - toPlot(1, b, d)]);
        const coords = shape.map((p) => p.join(",")).join(" ");
        const style = `class="${css}" vector-effect="non-scaling-stroke"`;
        if (!shape.length) return "";
        if (shape.length === 1) return `<circle cx="${shape[0][0]}" cy="${shape[0][1]}" r=".85" ${style}/>`;
        return shape.length === 2
          ? `<polyline points="${coords}" ${style}/>`
          : `<polygon points="${coords}" ${style}/>`;
      }
      const field = (r, i) =>
        `<label for="wn-coord${i}">${esc(r.id)}<input type="text" id="wn-coord${i}" data-coordinate="${i}" value="${txt(E.sum(r.trial) / 2n)}" autocomplete="off" spellcheck="false" maxlength="28"></label>`;
      const figures = combined.guaranteed.vertices?.length || 0;
      const names = `${esc(x.id)} and ${esc(y.id)}`;
      const summary =
        figures === 1
          ? "Only one exact point guarantees success."
          : figures === 2
            ? "Only points on the line guarantee success."
            : figures
              ? "Any point in blue admits a fixed blend for all other allowed values."
              : "No exact pair by itself can guarantee a passing blend.";
      const knownLeft = answer.order.length - 2;
      $("[data-region]").innerHTML = `<div class="wn-work">
        <div class="wn-map">
        <div class="wn-axistitle">${esc(y.id)} ↑</div>
        <div class="wn-plot" style="--label:${Math.max(4, Math.min(23, Math.max(...y.trial.map((v) => txt(v).length)) + 1))}ch" role="img" aria-label="Possible outcomes for ${names}. ${summary}">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        ${face(combined.possible, "wn-outer")}
        ${face(combined.guaranteed, "wn-inner")}
        <path class="wn-cross" vector-effect="non-scaling-stroke" stroke-dasharray="3 3"></path></svg>
        <span class="wn-map-point" hidden></span>
        <span class="wn-x0">${txt(x.trial[0])}</span><span class="wn-x1">${txt(x.trial[1])}</span>
        <span class="wn-y0">${txt(y.trial[0])}</span><span class="wn-y1">${txt(y.trial[1])}</span></div>
        <div class="wn-axistitle wn-xname">${esc(x.id)} →</div>
        <div class="wn-actions wn-plot-key">${figures ? badge("Reopens", "wn-blue") : ""}${knownLeft ? badge("Needs more data") : ""}${badge("Ruled out", "wn-dark")}</div>
        <p class="wn-muted">Select a point or enter both values for an exact check. ${summary}</p>
        </div>
        <div class="wn-try">
          <div><span class="wn-small">Preview only · ${count(x.cost + y.cost, "cost unit")}</span>
          <div class="wn-fields">${field(x, 0)}${field(y, 1)}</div><div data-pair-state aria-live="polite"></div></div>
          <div class="wn-cross-section"></div>
          <div class="wn-actions">${tag("pairAsk", icon("down") + "Request both", 'class="main"')}${tag("pairProof", "Save map proof")}</div>
        </div></div>
        <div class="wn-footnote">
          <div class="wn-spread"><span class="wn-muted">This preview leaves the study unchanged. A request contains both case IDs, the method and a panel code.</span>
          ${tag("reply", "Add returned readings")}</div>
          <details><summary>How to read the map</summary>
          <p>Each point fixes two readings. Second Wind tries one set of weights across every group. The weights may depend on the two readings. Any other unresolved values must stay inside their declared bounds. The map says nothing about which outcome is more likely.</p>
          <p>The verifier checks signed constraints excluding the striped area, then tests a blend at every corner of each remaining region. Lines and isolated points can be valid even when they cover no area. The chart rounds for display, and the numeric check uses exact millionths.</p>
          <p>Keep your table with the map proof. Run <code>python3 -m secondwind screen study.screen.csv --verify study.proof.json</code> to check it independently.</p></details>
        </div>`;
      const plot = $(".wn-plot");
      const locate = (e) => {
        const rect = plot.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const pos = [(e.clientX - rect.left) / rect.width, (rect.bottom - e.clientY) / rect.height];
        axisRows().forEach((row, i) => {
          const [a, b] = row.trial;
          const choice = BigInt(Math.round(Math.max(0, Math.min(1, pos[i])) * 1000000));
          const value = a + (choice * (b - a) + 500000n) / 1000000n;
          $("#wn-coord" + i).value = txt(value);
        });
        showPoint();
      };
      plot.addEventListener("pointerdown", (e) => {
        plot.setPointerCapture?.(e.pointerId);
        locate(e);
      });
      plot.addEventListener("pointermove", (e) => {
        if (plot.hasPointerCapture?.(e.pointerId)) locate(e);
      });
      showPoint();
    }

    function pointReason(state, a, b) {
      if (state === "reopened") {
        const w = E.mapBlend(model.table, combined, a, b),
          amount = E.sum(w);
        const exact = recipe(model.table.methods, w);
        if (String(amount).length < 7) return `<p class="wn-recipe">${exact}</p>`;
        const overview = w
          .map((v, i) =>
            v
              ? esc(model.table.methods[i]) +
                " " +
                (ratio(v, amount) < 0.01 ? "&lt;0.01" : ratio(v, amount).toFixed(2)) +
                "%"
              : "",
          )
          .filter(Boolean);
        return `<p>${overview.join(" · ")} (rounded)</p><details><summary>Exact shares</summary><p>${exact}</p></details>`;
      }
      if (state === "open") return "Other unmeasured cases could still change the result.";
      const plane = E.mapExclusion(model.table, combined, a, b);
      if (!plane) return "The joint outcome violates a required error limit.";
      const [x, y, c] = plane;
      if (x === 0n && y === 0n) return "Every pair misses a limit.";
      const flip = (x || y) < 0n ? -1n : 1n;
      const terms = [x * flip, y * flip]
        .map((v, i) =>
          v === 0n ? "" : (v === 1n ? "" : v === -1n ? "− " : String(v) + " × ") + esc(combined.ids[i]),
        )
        .filter(Boolean);
      const rule =
        terms.join(" + ").replace(" + -", " − ").replace(" + − ", " − ") +
        (flip < 0n ? " ≥ " : " ≤ ") +
        txt(-c * flip);
      return rule.length > 85
        ? "This pair violates a shared error limit. See the map proof for the exact constraint."
        : `<p class="wn-small">A necessary condition fails</p><p>${rule}</p>`;
    }

    function showPoint() {
      const where = $("[data-pair-state]"),
        section = $(".wn-cross-section"),
        point = $(".wn-map-point"),
        rule = $(".wn-cross");
      const [x, y] = axisRows();
      let a, b;
      try {
        [a, b] = [x, y].map((row, i) => {
          const value = E.integer($("#wn-coord" + i).value.trim());
          if (value < row.trial[0] || value > row.trial[1])
            throw Error("Keep " + row.id + " between " + showPair(row.trial) + ".");
          return value;
        });
      } catch (e) {
        point.hidden = true;
        rule.setAttribute("d", "");
        section.textContent = "";
        where.textContent = e.message;
        return;
      }
      const px = toPlot(0, a),
        py = 100 - toPlot(1, b);
      point.hidden = false;
      point.style.left = px + "%";
      point.style.top = py + "%";
      rule.setAttribute("d", `M${px} 0v100M0 ${py}h100`);
      const state = E.predict(combined, a, b);
      const message = {
        reopened: "A fixed blend works",
        blocked: "No blend can pass",
        open: "More readings needed",
      }[state];
      where.innerHTML = `<h3>${message}</h3>${pointReason(state, a, b)}`;
      const good = E.slice(combined.guaranteed, a),
        possible = E.slice(combined.possible, a);
      const alone = answer.q.id === x.id ? classify(a, answer.q) : null;
      section.innerHTML = `<h3>If ${esc(x.id)} reads ${txt(a)}</h3>
        <p>${!possible ? "Every value of " + esc(y.id) + " rules out a blend." : good ? "A reading of " + showPair(good) + " on " + esc(y.id) + " guarantees a blend." : "Only " + showPair(possible) + " on " + esc(y.id) + " stays in play. Other cases still matter."}</p>
        ${good && showPair(good) !== showPair(possible) ? `<p>All values outside ${showPair(possible)} rule it out.</p>` : ""}
        ${alone === "reopened" || alone === "blocked" ? `<p class="wn-small">This first reading alone settles the check. You could skip ${esc(y.id)}.</p>` : ""}`;
    }

    function work() {
      const r = current(),
        q = answer.q,
        n = answer.order.length;
      const name = esc(method()),
        id = esc(r.id);
      const other = n - 1,
        rest = totalCost(nw()) - r.cost;
      const lead = q.guaranteed.kind === "range",
        outer = q.possible.kind === "range";
      const numeric = lead || outer;
      const caption = lead
        ? model.demo
          ? "Values that bring the camera back within tolerance"
          : "Values that guarantee a working blend"
        : outer
          ? "Only values in this range remain possible"
          : q.possible.kind === "empty"
            ? "No reading can meet the limits"
            : "The range search stopped";
      const value = lead ? q.guaranteed : q.possible;
      const main = lead
        ? "One fixed blend works for every remaining value."
        : q.guaranteed.kind === "unbounded"
          ? "Other cases are missing. They must be bounded before a blend can be guaranteed."
          : q.guaranteed.kind === "limit" || q.possible.kind === "limit"
            ? "No conclusion for unresolved values. Try a reading to test it directly."
            : "This reading alone cannot guarantee a blend.";
      const caption2 =
        lead && other
          ? model.demo && other === 1
            ? `Within this range, skip ${esc(nw().find((row) => row.id !== r.id).id)} and save ${count(rest, "cost unit")}.`
            : `A result inside saves ${count(other, "reading")} worth ${count(rest, "cost unit")}.`
          : main;
      const showLabel = answer.order[0] === answer.index ? "Measure next" : "Selected case";
      return `<section class="wn-card">
        <div class="wn-spread wn-cardtitle"><div><div class="wn-small">${showLabel} · ${esc(r.group)}</div><h2>${name} on ${id}</h2></div><div class="wn-end"><b>${count(r.cost, "cost unit")}</b>${small("of " + totalCost(nw()).toLocaleString("en-US") + " remaining")}</div></div>
        <div class="wn-work">
          <div class="wn-map">
            <p class="wn-muted">${caption}</p>
            ${numeric ? `<div class="wn-number">${zoneText(value, r.trial)}</div>` : ""}
            <p>${caption2}</p>
            ${ruler(r, q)}
            ${rangeGuide(r, q)}
            ${!r.trial ? '<p class="wn-small">Unknown reading. The visible scale is only a sample of the number line.</p>' : ""}
            <div class="wn-hover">Drag to preview.${model.demo && r.id === "A7" && E.pairText(r.trial) === "25..55" ? [48, 50, 53].map((k) => tag("example", String(k), 'data-v="' + k + '" class="wn-chip" aria-label="Preview ' + k + '"')).join("") : ""}
            ${candidates().length >= 2 ? tag("pair", icon("scales") + "Map two readings", 'class="wn-pair-action"') : ""}</div>
          </div>
          <div class="wn-try">
            <form data-job="record" autocomplete="off" novalidate>
              <label for="wn-entry">${model.demo ? "Try a reading" : "Reading"} for ${id}</label>
              <div class="wn-fields"><input type="text" id="wn-entry" maxlength="48" autocomplete="off" spellcheck="false" aria-describedby="wn-prompt" placeholder="${r.trial ? esc(showPair(r.trial)) : "Value or range"}"><button class="main" type="submit">${model.demo ? "Apply" : "Record"} ${icon("arrow")}</button></div>
              <div class="wn-small" id="wn-prompt">Enter a number or narrow the range with two dots.</div>
            </form>
            <div data-preview aria-live="polite"></div>
            <div class="wn-actions">${tag("ask", icon("down") + "Request reading", 'title="Save a CSV with the case ID, method name and panel code only"')}${tag("reply", "Add results", 'class="ghost"')}</div>
          </div>
        </div></section>`;
    }

    const onReplay = () => trial && Number.isInteger(model.stage);
    const rowsForReplay = () => trial.cases.map((key) => model.table.rows.findIndex((r) => r.id === key));
    const replayStart = () => ({ name: trial.name, table: E.parse(trial.table), stage: 0, demo: false });
    function story() {
      if (!onReplay()) return "";
      const n = model.stage,
        [a, b] = trial.cases.map(esc);
      const group =
        model.table.target === "budget"
          ? "Both groups must beat their best earlier individual error by at least 10%."
          : "A blend must match or beat " + esc(trial.competitor) + " on the same cases.";
      let heading, text, actions;
      if (n === 0) {
        heading = "Can two readings do what one cannot?";
        text = `The three earlier models failed. ${group} The search found two cases, ${a} and ${b}. See the map, then reveal the archived values one at a time.`;
        actions = tag("replayMap", "Map this pair") + tag("reveal", "Reveal " + a, 'class="main"');
      } else if (n === 1) {
        heading = "One reading still leaves the question open";
        text = `${a} was ${E.pairText(model.table.rows[rowsForReplay()[0]].trial)}. The next decision range now reflects this result.`;
        actions = tag("reveal", "Reveal " + b, 'class="main"');
      } else {
        heading = "Do the same shares work on other materials?";
        text =
          "Both readings are now known. Keep the shares fixed and compare them with every method alone and a simple average.";
        actions = tag("otherIds", "Check other materials", 'class="main"');
      }
      return `<section class="wn-card wn-pad wn-story"><div class="wn-small">Archived comparison · NIST JARVIS · ${esc(trial.panel)}</div>
        <h2>${heading}</h2><p>${text}</p>
        <div class="wn-actions">${actions}${n === 0 ? tag("design", "Check the minimum cost", 'class="ghost"') : tag("restart", "Restart replay", 'class="ghost"')}</div></section>`;
    }
    function reveal() {
      const step = model.stage;
      const key = trial.cases[step];
      const lines = E.split(trial.answers);
      const reading = lines.slice(1).find((r) => r[0] === key);
      if (!reading || lines[0][1] !== method()) throw Error("Missing archived reading.");
      const table = E.update(model.table, [[key, reading[1]]]);
      // Keep the second chosen case visible after revealing its partner.
      choose({ ...model, table, stage: step + 1 }, step === 0 ? rowsForReplay()[1] : null);
    }
    function own(table) {
      return onReplay() ? { table, name: model.name + " variation", demo: false } : { ...model, table };
    }
    function followForm() {
      stop();
      mode = "follow";
      const cols = E.csv(model.table).split("\n")[0];
      const label =
        "Use the original columns and group names with different case IDs. Supply complete predictions. Set the limits before looking at the result.";
      el.innerHTML =
        formStart("follow", "Check on new cases", label) +
        `<p>Keep these shares fixed · ${recipe(model.table.methods, answer.extra.weights)}</p>
         <div class="wn-import"><label class="wn-file">Choose a table or drop it here<input type="file" data-upload accept=".csv,.tsv,.txt"></label>
         <label>Or paste the new table<textarea rows="6" name="source" placeholder="${esc(cols)}" spellcheck="false"></textarea></label></div>
         <p class="wn-small">The comparison leaves your original study intact. Different IDs alone cannot guarantee independence.</p>
         ${model.demo ? tag("laterDemo", "Use the example follow-up") : ""}` +
        formEnd("Compare unchanged shares");
    }
    let latestCheck;
    function followResult(text, archived = false) {
      const next = E.parse(text),
        result = E.follow(model.table, answer.extra.weights, next);
      const { individual, equal, frozen } = result;
      const passing = individual.filter((s) => s.passed).map((s) => esc(s.method));
      const warnings = C.warnings(next);
      const passed = (s) => (s.passed ? "Pass" : "Miss");
      const heading = !frozen.passed
        ? "The original recipe missed on new cases"
        : passing.length
          ? "The recipe passes. A single method also passes."
          : equal.passed
            ? "Both the recipe and equal shares pass"
            : "The recipe passes where every single method misses";
      const comparison = passing.length
        ? "Passed alone · " + passing.join(", ")
        : "No method passed alone.";
      const resultRow = (name, s) =>
        `<tr><th>${name}</th>${s.groups.map((g) => `<td>${mean(g.total, E.scale * E.sum(s.weights) * BigInt(g.n))}</td>`).join("")}<td>${passed(s)}</td></tr>`;
      stop();
      mode = "comparison";
      latestCheck = next;
      el.innerHTML = `<div class="wn-heading"><div><h1>Check on new cases</h1>${topNote()}</div>${tag("cancel", icon("left") + "Back to study")}</div>
        <div data-message hidden role="status"></div>
        <section class="wn-card wn-pad">
        <div class="wn-small">${archived ? "Archived comparison · " : ""}${count(next.rows.length, "different ID")} · Shares unchanged</div>
        <h2 class="wn-answer">${heading}</h2><p>${comparison}</p>
        <p>Original recipe · ${recipe(model.table.methods, answer.extra.weights)}</p>
        ${warnings.length ? `<p class="wn-warning">${warnings.map(esc).join("<br>")}</p>` : ""}
        <div class="wn-scroll"><table><thead><tr><th>Mean absolute error</th>${frozen.groups.map((g) => `<th>${esc(g.name)}${small(count(g.n, "case"))}</th>`).join("")}<th>Result</th></tr></thead>
        <tbody><tr><th>Limit</th>${frozen.groups.map((g) => `<td>${mean(g.allowance, E.scale * E.sum(frozen.weights) * BigInt(g.n))}</td>`).join("")}<td>—</td></tr>
        ${resultRow("Original recipe", frozen)}${individual.map((s) => resultRow(esc(s.method), s)).join("")}${resultRow("Equal shares", equal)}</tbody></table></div>
        <p class="wn-small">Each group has to pass. The check uses exact arithmetic. Display values marked ≈ are truncated to six decimals.</p>
        <p class="wn-muted">A test on distinct IDs can still share sources, training data or sampling biases. A pass here cannot establish performance in a new laboratory.</p>
        <div class="wn-actions">${tag("cancel", "Back to study", 'class="main"')}${tag("follow", "Check another table")}${archive && initial?.proof && initial.table === E.csv(model.table) ? tag("saveCheck", "Save follow-up to notebook") : ""}</div>
        ${archive && initial?.proof && initial.table === E.csv(model.table) ? '<p class="wn-small">Saving includes the complete follow-up table in this private notebook and its backups.</p>' : ""}
        </section>`;
    }

    function outcome() {
      const d = answer,
        good = d.extra?.weights,
        prev = d.state === "already";
      const remaining = nw(),
        k = remaining.length;
      const label = prev
        ? "Earlier methods already pass"
        : good
          ? "A fixed blend meets every limit"
          : d.state === "blocked"
            ? "No blend can meet every limit"
            : "Search incomplete";
      const intro = prev
        ? "There is no need to add " + esc(method()) + "."
        : good
          ? "The earlier methods failed together. With " +
            esc(method()) +
            ", the same shares now work across all groups."
          : d.state === "blocked"
            ? "Even the most favorable remaining values cannot rescue this set of methods."
            : "Try fewer methods or fewer groups. No decision was proved.";
      const worth =
        k && d.extra
          ? `<p class="wn-spare">${count(k, "reading")} can stay unresolved · ${count(totalCost(remaining), "cost unit")} left unspent</p>`
          : "";
      let support = "";
      if (good) {
        support = `<div class="wn-formula">${recipe(model.table.methods, good)}</div><div class="wn-scroll">${groupTable(d)}</div>
          <p class="wn-small">Shares are exact. Errors use the worst case in each interval. Values marked ≈ are truncated to six decimals.</p>`;
      } else if (d.extra) {
        const x = d.extra;
        const gap = mean(x.excess, x.divisor * E.scale);
        support = `<div class="wn-formula">At least one group misses by ${gap}</div><p>Even after allowing the errors to offset each other, the mean absolute error exceeds a limit by at least this much. The proof uses ${esc([...new Set(x.tests.map((t) => t.group))].join(", "))}.</p>`;
      }
      return `<section class="wn-card wn-pad"><div class="wn-small">Decision on this table</div><h2 class="wn-answer">${label}</h2><p>${intro}</p>
        ${support}${worth}<p class="wn-muted">${good ? "Keep these shares fixed and test them on new cases." : "This result applies to these methods, observations and limits only."}</p>
        <div class="wn-actions">${good ? tag("follow", "Check on new cases", onReplay() ? "" : 'class="main"') : ""}${d.extra ? tag("proof", icon("down") + "Save proof", good ? "" : 'class="main"') : ""}${k ? tag("reply", "Add results") : ""}${model.demo ? tag("reset", "Reset example") : ""}</div>
      </section>`;
    }

    function tableBody() {
      const t = model.table,
        open = answer?.state === "open",
        all = t.rows.map((r, i) => i);
      const sorted = open ? [...answer.order, ...all.filter((i) => E.known(t.rows[i]))] : all;
      const needle = query.trim().toLowerCase();
      const hits = needle
        ? sorted.filter((i) =>
            [t.rows[i].id, t.rows[i].group].some((s) => s.toLowerCase().includes(needle)),
          )
        : sorted;
      const size = 8,
        start = page * size,
        end = Math.min(start + size, hits.length);
      return `<div class="wn-scroll"><table><thead><tr>
        <th>Case</th><th>Observed</th><th>${t.target === "budget" ? "Limit" : "Reference"}</th>
        ${t.methods.map((n) => "<th>" + esc(n) + "</th>").join("")}<th>Cost</th>${open ? "<th>Test</th>" : ""}</tr></thead>
        <tbody>${hits
          .slice(start, end)
          .map((i) => {
            const r = t.rows[i],
              selected = open && i === answer.index;
            return `<tr${selected ? ' class="wn-current"' : ""}><th>${esc(r.id)}${small(esc(r.group))}</th><td>${E.show(r.observed)}</td><td>${E.show(r.target)}</td>
            ${r.old.map((v) => "<td>" + E.show(v) + "</td>").join("")}<td>${showPair(r.trial)}</td><td>${r.cost.toLocaleString("en-US")}</td>
            ${open ? "<td>" + (E.known(r) ? small("Known") : selected ? '<span class="wn-point">Selected</span>' : tag("select", "Inspect", 'class="link" data-i="' + i + '" aria-label="Inspect ' + esc(r.id) + '"')) + "</td>" : ""}</tr>`;
          })
          .join("")}</tbody></table></div>
        ${!hits.length ? '<p class="wn-muted">No matching cases.</p>' : hits.length <= size ? "" : `<div class="wn-spread wn-pages">${small(start + 1 + "–" + end + " of " + hits.length)}<div class="wn-actions">${tag("prev", "Previous", page ? "" : "disabled")}${tag("more", "Next", end === hits.length ? "disabled" : "")}</div></div>`}`;
    }
    function ledger() {
      const open = answer?.state === "open",
        n = model.table.rows.length;
      const t = model.table;
      let intro =
        t.target === "budget"
          ? "The mean absolute error in each group must stay within its average limit."
          : "Each group’s mean absolute error must match or beat the reference.";
      if (model.demo)
        intro = "Camera missed both targets. Use one blend with Laser to get within 1 unit of both.";
      return `<section class="wn-card wn-pad wn-ledger">
        <div class="wn-spread"><h2>Case table</h2>
        ${n > 8 ? `<input type="search" data-find placeholder="Find case or group" aria-label="Find case or group" value="${esc(query)}">` : small(count(n - nw().length, "exact " + method() + " value"))}</div>
        <p class="wn-muted">${intro}</p>
        <div data-rows>${tableBody()}</div>
        ${
          open
            ? `<details><summary>Why this order?</summary><p>${hint(answer.approach)} This is a suggestion. Inspect any other row to see its decision range.</p>
          <p>On earlier tests a simple alternative sometimes saved more readings. Compare what happens if you start with the greatest earlier error or widest interval.</p>
          <div class="wn-actions">${tag("preferred", "Suggested first")}${tag("error", "Largest earlier error")}${nw().some((r) => r.trial) ? tag("width", "Widest interval") : ""}</div>
          </details>`
            : ""
        }
        </section>`;
    }

    let proposal = null;
    function priceOption(item, key) {
      const heading = key === "reopen" ? "Find a blend that passes" : "Rule out every blend";
      const proof = {
        minimum: "Lowest possible cost",
        candidate: "Candidate cost",
        incomplete: "Unresolved",
        excluded: "No such test",
      }[item.status];
      const better =
        item.status === "candidate"
          ? `<p>Cheaper choices from ${item.lower_bound} cost units are unresolved.</p>`
          : "";
      const start = `<div class="wn-route"><h2>${heading}</h2><div class="wn-small">${proof}</div>`;
      if (!item.cases)
        return (
          start +
          `<p>${item.status === "excluded" ? "No single test or pair can prove this outcome, even with the most helpful readings." : "The search could not establish a price. Other test sets may work."}</p></div>`
        );
      const args = 'data-goal="' + key + '"';
      const labels = item.cases.map(esc).join(" and ");
      const sample = item.cases.map((id) => esc(id) + " = " + esc(item.example[id])).join(" and ");
      return (
        start +
        `<div class="wn-number">${count(item.cost, "cost unit")}</div><p>Measure <b>${labels}</b> with ${esc(method())}.</p>
        <p class="wn-muted">One possible outcome is ${sample}.</p>${better}
        <div class="wn-actions">${tag("inspectQuote", item.cases.length === 2 ? "Map this pair" : "See decision range", args)}
        ${tag("sendQuote", icon("down") + "Request", args)}</div></div>`
      );
    }
    function priceView() {
      stop();
      mode = "design";
      proposal = null;
      const n = ticket,
        count = answer.order.length;
      const total = (count * (count + 1)) / 2;
      el.innerHTML = `<div class="wn-heading"><div><h1>Lowest-cost tests</h1>${topNote()}</div>
        ${tag("cancel", icon("left") + "Back to study")}</div>
        <div data-message role="status" hidden></div>
        <section class="wn-card">
        <div class="wn-pad"><h2>What could one or two readings settle?</h2>
        <p>Compare ${total.toLocaleString("en-US")} choices across ${count} bounded cases. A price tells you what an outcome could cost if the readings are favorable. It gives no odds of seeing that outcome.</p></div>
        <div data-prices><div class="wn-pad" role="status">Checking lower-cost options…<div class="wn-skeleton"></div></div></div></section>`;
      compute(false, model.table, "design", n, ({ result, error }) => {
        if (n !== ticket || disposed) return;
        worker?.terminate();
        worker = null;
        if (!result) {
          $("[data-prices]").innerHTML =
            `<p class="wn-pad">${esc(error || "The search was inconclusive.")}</p>`;
          return;
        }
        proposal = result;
        const { report, doc } = proposal;
        $("[data-prices]").innerHTML =
          `<div class="wn-both">${priceOption(report.reopen, "reopen")}${priceOption(report.rule_out, "rule_out")}</div>
        <div class="wn-footnote"><div class="wn-spread"><p class="wn-muted">The sample values stay out of your study and the request file.</p>
        ${tag("saveQuote", icon("down") + "Save cost proof")}</div>
        <details><summary>How the prices were checked</summary>
        <p>The search kept ${doc.cuts.length} constraints from failed blends and ${doc.blends.length} examples of feasible blends. It reused them to rule out other choices without fitting each one from scratch.</p>
        <p>To establish a minimum it must show a result that settles the question and exclude every cheaper choice in this search. Three or more low-cost readings could still cost less.</p>
        <p>Save your table and the proof. The independent checker recomputes these conclusions with <code>python3 -m secondwind screen study.screen.csv --verify study.proof.json</code>.</p></details>
        </div>`;
      });
    }
    function priceActions() {
      const open = nw();
      if (open.some((r) => !r.trial))
        return '<p class="wn-small">Give each unknown a range to compare the cost of single readings and pairs.</p>';
      if (open.length > 64 || model.table.rows.length > 2048)
        return '<p class="wn-small">Price comparisons cover up to 64 unresolved readings and 2,048 total cases.</p>';
      return `<div class="wn-actions">${tag("design", icon("scales") + "Find lowest-cost tests")}</div>`;
    }

    function support() {
      const e = answer?.effort;
      function line(label, v) {
        return `<div class="wn-spread wn-row"><span>${label}</span><b>${v ? count(v.count, "reading") + " · " + count(v.cost, "cost unit") : "Unknown"}</b></div>`;
      }
      return `<section class="wn-card wn-pad wn-support">
        ${
          e
            ? `<h2>Minimum effort</h2>
        ${line("To reopen", e.pass)}${line("To rule out", e.block)}
        <p class="wn-small">These are lower bounds. The actual cost can be higher.</p>${priceActions()}`
            : ""
        }
        <h2>${model.demo ? "Keep this example" : "Keep this study"}</h2>
        <p class="wn-small">This tab keeps changes until you leave. The table includes all observations. The proof includes IDs and decision ranges.</p>
        <div class="wn-actions">${tag("csv", icon("down") + "Save table")}
        ${answer?.state === "open" ? tag("proof", icon("down") + "Save proof") : ""}
        ${archive && !model.demo ? tag("archive", "Save to notebook") : ""}</div>
        ${how()}
        ${!model.demo ? tag("reset", "Open worked example", 'class="link"') : ""}
      </section>`;
    }
    function render() {
      const issues = C.warnings(model.table);
      el.innerHTML =
        header() +
        (issues.length
          ? `<div class="wn-warning" role="status">${issues.map((s) => `<p>${esc(s)}</p>`).join("")}</div>`
          : "") +
        story() +
        (answer.state === "open" ? work() : outcome()) +
        `<div class="wn-bottom">${ledger()}${support()}</div>`;
      if (answer.state === "open") preview();
    }
    function preview() {
      const input = $("#wn-entry"),
        panel = $("[data-preview]"),
        r = current(),
        range = $('[type="range"]'),
        mark = $(".wn-marker");
      clearTimeout(delay);
      previewWorker?.terminate();
      previewWorker = null;
      const n = ++previewId;
      mark.hidden = true;
      const key = input.value.trim();
      input.removeAttribute("aria-invalid");
      if (!key) {
        panel.innerHTML = `<span class="wn-small">Before you measure</span>
          <h3>${model.demo && r.id === "A7" && E.pairText(r.trial) === "25..55" ? "Try 48, 50 or 53" : "Explore a possible result"}</h3>
          <p>See what would change without recording anything.</p>`;

        return;
      }
      let table;
      try {
        table = E.update(model.table, [[r.id, key]]);
      } catch (e) {
        input.setAttribute("aria-invalid", "true");
        panel.textContent = e.message;
        return;
      }
      const changed = table.rows[answer.index];
      let now = "Checking the narrower bounds…";
      if (E.known(changed)) {
        const v = changed.trial[0],
          [a, b] = domain(r, answer.q);
        range.setAttribute("aria-valuetext", txt(v));
        const p = ratio(bounded(v, a, b) - a, b - a);
        range.value = String(Math.round(p * 1000));
        if (a <= v && v <= b) {
          mark.style.left = p + "%";
          mark.firstElementChild.textContent = txt(v);
          mark.classList.toggle("wn-close", p < 18);
          mark.classList.toggle("wn-far", p > 82);
          mark.hidden = false;
        }
        now = { reopened: "Reopens", blocked: "Ruled out", open: "Still open", limit: "Checking…" }[
          classify(v, answer.q)
        ];
      }
      panel.innerHTML = `<span class="wn-small">Preview only</span><h3>${now}</h3>`;
      delay = setTimeout(
        () =>
          compute(true, table, null, n, ({ result: d, error }) => {
            if (n !== previewId || disposed) return;
            let result, reason;
            if (error || d.state === "limit") {
              result = "No conclusion";
              reason = esc(error || "Search incomplete.");
            } else if (d.state === "open") {
              const next = table.rows[d.index];
              const interval = d.q.guaranteed;
              result = "Next, measure " + esc(next.id);
              reason =
                interval.kind === "range"
                  ? "A reading of " + zoneText(interval, next.trial) + " would reopen this study."
                  : count(d.order.length, "reading") + " still unresolved.";
            } else {
              const rows = table.rows.filter((r) => !E.known(r));
              if (d.state === "blocked") {
                result = "No blend works";
                reason = "At least one group misses its limit.";
              } else {
                result = "This reopens the study";
                reason = recipe(table.methods, d.extra.weights);
              }
              if (rows.length)
                reason += `<br>Skip ${rows.length === 1 ? esc(rows[0].id) : count(rows.length, "reading")} and save ${count(totalCost(rows), "cost unit")}.`;
            }
            panel.innerHTML = `<span class="wn-small">Preview only · ${showPair(changed.trial)}</span><h3>${result}</h3><p>${reason}</p>`;
          }),
        95,
      );
    }
    function move(s) {
      const [a, b] = domain(current(), answer.q);
      const x = a + ((b - a) * BigInt(s) + 50000n) / 100000n;
      // Snap only the preview to a usable increment. Typed values retain full precision.
      let step = 1n;
      while (b - a > 1000n * step) step *= 10n;
      const y = ((x + (x < 0n ? -1n : 1n) * (step / 2n)) / step) * step;
      $("#wn-entry").value = txt(s === "0" ? a : s === "100000" ? b : bounded(y, a, b));
      preview();
    }
    function alternative(type) {
      const p = E.setup(model.table);
      const values = [];
      for (const g of p.groups) {
        for (const i of g.ids) {
          const r = p.table.rows[i],
            width = r.trial ? r.trial[1] - r.trial[0] : 0n;
          values[i] =
            type === "width"
              ? [width, 1n]
              : [E.sum(p.old[i].map((x) => (x < 0n ? -x : x))) * BigInt(g.ids.length), g.cap || 1n];
        }
      }
      return p.pending.reduce((i, j) =>
        values[j][0] * values[i][1] > values[i][0] * values[j][1] ? j : i,
      );
    }

    function formStart(kind, title, about) {
      return `<div class="wn-heading"><h1>${title}</h1>${tag("cancel", icon("left") + "Back to study")}</div>
        <section class="wn-card wn-pad"><form data-job="${kind}" autocomplete="off">
          <p class="wn-muted">${about}</p>`;
    }
    function formEnd(action) {
      return `<div role="alert" data-message hidden></div>
      <div class="wn-actions"><button type="submit" class="main">${action} ${icon("arrow")}</button>${tag("cancel", "Cancel", 'class="ghost"')}</div></form></section>`;
    }
    const inputName = (name) =>
      `<label>Study name<input type="text" name="study" maxlength="70" required value="${esc(name)}"></label>`;

    function verifier() {
      stop();
      mode = "verify";
      el.innerHTML =
        formStart(
          "verify",
          "Check a proof",
          "Choose the original table and a saved proof. The checker tests the math directly without looking for a new solution.",
        ) +
        `<div class="wn-both wn-check-files"><label>Original study table (.screen.csv)<input type="file" accept=".csv,.tsv,.txt" name="table">${small("Leave empty to use " + title() + " in this tab.")}</label>
        <label>Proof file (.proof.json)<input type="file" accept=".json" name="proof"></label></div>
        <details><summary>Or paste the proof</summary><label>Proof JSON<textarea name="pasted" rows="6" spellcheck="false"></textarea></label></details>` +
        formEnd("Verify proof") +
        `<div role="status" data-checked></div>`;
    }
    async function validateFiles(f) {
      const n = ticket;
      const item = f.proof.files?.[0],
        raw = f.table.files?.[0],
        paste = f.pasted.value.trim();
      const out = $("[data-checked]");
      out.textContent = "";
      if (Boolean(item) === Boolean(paste)) throw Error("Choose a proof file or paste one proof.");
      if ([raw, item].some((v) => v?.size > 8000000)) throw Error("Use files up to 8 MB.");
      const table = raw ? E.parse(await raw.text()) : model.table;
      const doc = WindCheck.parse(item ? await item.text() : paste);
      const checked = await WindCheck.verify(table, doc);
      if (disposed || ticket !== n) return;
      const words = {
        open: "The decision remains open.",
        already: "The earlier methods already pass.",
        reopened: "A fixed recipe meets all limits.",
        blocked: "No fixed recipe can pass.",
      };
      let extra = "";
      if (checked.id) {
        const row = table.rows.find((r) => r.id === checked.id);
        extra = `<p>Case ${esc(row.id)}</p>${rangeGuide(row, doc.question)}`;
      } else if (checked.ids) {
        extra = `<p>Joint map for ${checked.ids.map(esc).join(" and ")}. The outer region has ${count(checked.outer, "corner")} and the guaranteed region has ${count(checked.inner, "corner")}.</p>`;
      } else if (checked.reopen) {
        const result = (key, name) => {
          const row = checked[key];
          const finding = {
            minimum: "Minimum cost of " + row.cost + " for " + (row.cases || []).map(esc).join(" and "),
            excluded: "No single reading or pair can establish this outcome.",
            candidate: "A candidate costs " + row.cost + ". Lower bound of " + row.lower_bound + ".",
            incomplete: "Price unresolved. Lower bound of " + row.lower_bound + ".",
          };
          return `<p><b>${name}</b> · ${finding[row.status]}</p>`;
        };
        extra =
          result("reopen", "Reopen") +
          result("rule_out", "Rule out") +
          "<p>Scope · one or two bounded readings.</p>";
      } else if (checked.state === "already" || checked.state === "reopened") {
        const w = checked.state === "already" ? doc.prior.weights : doc.worst.weights;
        extra = `<p>${recipe(table.methods, w.map(BigInt))}</p>`;
      }
      out.innerHTML = `<h2>Proof verified</h2><p>${words[checked.state]}</p>${extra}
        <p class="wn-small">${count(table.rows.length, "case")} · ${esc(table.methods.at(-1))} · ${esc((doc.initial || doc).input.slice(0, 16))}…</p>
        <p class="wn-muted">The proof matches the supplied numbers. Check their origin, units and uncertainty separately.</p>`;
    }
    function start(kind) {
      stop();
      mode = kind;
      dialogName = "";
      const reply = kind === "reply";
      if (kind === "archive") {
        el.innerHTML =
          formStart(
            "archive",
            "Save to My research",
            "This saves all observations and the proof in your local notebook. Future imports with this name can only narrow its ranges.",
          ) +
          inputName(model.name) +
          `<p class="wn-small">Save follow-up files with this same name before .readings.csv. Changes become new records. Undo here leaves saved notebook records intact.</p>` +
          formEnd("Save to notebook");
        return;
      }
      const ask = reply
        ? "Use the returned request file, or paste two columns with the exact headers id and " +
          esc(method()) +
          ". Only new or narrower values will be applied."
        : "Start with a table of observations and earlier estimates. A new method can have known values, ranges like 6..8 or blanks. You’ll review the columns first.";
      el.innerHTML =
        formStart(kind, reply ? "Add readings for " + esc(method()) : "Use my data", ask) +
        `<div class="wn-import"><label class="wn-file">Choose a file or drop it here<input type="file" accept=".csv,.tsv,.txt,text/csv,text/tab-separated-values,text/plain" data-upload></label>
        <label>Or paste a spreadsheet with its header<textarea rows="7" name="source" spellcheck="false" placeholder="${reply ? "id," + esc(method()) + "\n" + esc(current()?.id ?? nw()[0]?.id) + "," : esc(demo)}">${esc(reply ? response : original)}</textarea></label>
        </div>
        <p class="wn-small">CSV, TSV or semicolon separated · up to 20,000 rows and 8 MB · local processing</p>` +
        (reply
          ? ""
          : `<details><summary>What goes in the table?</summary>
          <p>Each row is one case. Use unique IDs and one observation per case. Earlier methods must be complete. The last estimate column is normally the new method. Use one consistent unit and up to six decimal places. Labels start with a letter or digit.</p>
          <p>Choose a reference prediction to match or give a mean error limit. Optional groups each have to pass. Cost is a positive integer per reading and defaults to 1.</p>
          <pre>${esc(demo)}</pre>${tag("sample", "Fill with example")}</details>`) +
        formEnd(reply ? "Check readings" : "Review columns");
      $("textarea").focus({ preventScroll: true });
    }
    function review(text) {
      const candidate = E.split(text);
      original = text;
      grid = candidate;
      mode = "review";
      const assigned = C.infer(grid),
        header = grid[0];
      const options = (key) =>
        Object.entries(C.roles)
          .map(([k, v]) => `<option value="${k}" ${key === k ? "selected" : ""}>${v}</option>`)
          .join("");
      el.innerHTML =
        formStart(
          "review",
          "Review columns",
          "Choose the observations, the old estimates and the new method. Confirm the suggested roles before testing.",
        ) +
        `<div class="wn-spread wn-formtitle">${inputName(newName || "My study")}${tag("edit", "Edit source table")}</div>
        <div class="wn-scroll"><table class="wn-map-table"><thead><tr><th>Column</th><th>Use as</th><th>First values</th></tr></thead>
        <tbody>${header
          .map(
            (
              s,
              i,
            ) => `<tr><th>${esc(s)}</th><td><select data-role aria-label="Role of ${esc(s)}">${options(assigned[i])}</select></td>
          <td>${grid
            .slice(1, 4)
            .map((r) => esc(r[i].slice(0, 65)) || "—")
            .join(" · ")}</td></tr>`,
          )
          .join("")}</tbody></table></div>
        <div class="wn-missing">
          <label class="wn-check" data-extra="id"><input type="checkbox" name="numbered"> Number these rows as Row-1, Row-2, … in this order</label>
          <label data-extra="budget">Mean absolute error limit for every group<input type="text" name="flat" placeholder="Enter limit"></label>
          <label data-extra="trial">Name of new method with all results missing<input type="text" name="arrival" maxlength="96" placeholder="Method name"></label>
        </div>
        <p class="wn-small">${count(grid.length - 1, "case")}. With no group column, all rows share one limit. Each group must pass on its own. A reference sets the error limit and stays out of the blend.</p>` +
        formEnd("Find next measurement");
      extras();
    }
    const mapping = () => $all("[data-role]").map((s) => s.value);
    function extras() {
      const map = mapping();
      for (const item of $all("[data-extra]")) {
        item.hidden =
          map.includes(item.dataset.extra) ||
          (item.dataset.extra === "budget" && map.includes("reference"));
      }
    }
    async function applyReplies(source) {
      const stamp = ticket,
        prev = model;
      const t = await E.responses(model.table, source);
      if (stamp !== ticket || disposed || model !== prev) return;
      if (E.canonical(t) === E.canonical(model.table))
        throw Error("Those results are already in this study.");
      const updated = t.rows.filter(
        (r, i) => E.pairText(r.trial) !== E.pairText(model.table.rows[i].trial),
      );
      response = source;
      mode = "confirm";
      el.innerHTML =
        formStart(
          "confirm",
          "Confirm " + count(updated.length, "change"),
          "These values will narrow the current study in this tab. You can undo the change.",
        ) +
        `<div class="wn-scroll"><table><thead><tr><th>Case</th><th>Previous</th><th>Incoming</th></tr></thead><tbody>
        ${updated
          .slice(0, 25)
          .map(
            (r) =>
              `<tr><th>${esc(r.id)}</th><td>${showPair(model.table.rows.find((old) => old.id === r.id).trial)}</td><td>${showPair(r.trial)}</td></tr>`,
          )
          .join("")}
        </tbody></table></div>${updated.length > 25 ? small("First 25 shown. All " + updated.length + " changes will be applied.") : ""}
        ${tag("editReply", "Edit responses", 'class="link"')}` +
        formEnd("Apply readings");
      dialogName = t;
    }
    function studyName(s) {
      const text = s.trim();
      if (!/^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,69}$/.test(text))
        throw Error(
          "Use a short study name starting with a letter or digit. Spaces, periods, underscores, plus and minus signs are allowed.",
        );
      return text;
    }
    async function submit(form) {
      const f = form.elements;
      switch (form.dataset.job) {
        case "verify":
          return validateFiles(f);
        case "follow":
          return followResult(f.source.value);
        case "new":
          return review(f.source.value);
        case "reply":
          return applyReplies(f.source.value);
        case "confirm":
          return choose(own(dialogName));
        case "review": {
          const name = studyName(f.study.value);
          const table = C.fromGrid(grid, mapping(), {
            numbered: f.numbered.checked,
            flat: f.flat.value,
            arrival: f.arrival.value,
          });
          return choose({ table, name, demo: false });
        }
        case "archive": {
          const name = studyName(f.study.value),
            table = model.table;
          await archive(name, E.csv(table));
          if (!disposed) {
            model = { ...model, name };
            run();
          }
          return;
        }
        case "record": {
          const text = $("#wn-entry").value;
          const t = E.update(model.table, [[current().id, text]]);
          if (E.pairText(t.rows[answer.index].trial) === E.pairText(current().trial))
            throw Error("Enter a narrower range or one exact reading.");
          return choose(own(t));
        }
      }
    }
    async function fileInput(file) {
      if (!file || file.size > 8000000) throw Error("Choose one text table up to 8 MB.");
      const request = ticket;
      if (!(mode === "verify" && /\.json$/i.test(file.name)) && !/\.(csv|tsv|txt)$/i.test(file.name))
        throw Error("Save the spreadsheet as CSV or TSV first.");
      const text = await file.text();
      if (disposed || request !== ticket) return;
      if (mode === "verify") {
        if (file.name.toLowerCase().endsWith(".json")) {
          $("[name=pasted]").value = text;
          $("[name=proof]").value = "";
          message("Proof loaded. Choose its matching table and verify.", false);
          return;
        }
        throw Error("Select the table with the Original study table field.");
      }
      if (mode === "follow") {
        $("textarea").value = text;
        return followResult(text);
      }
      if (mode === "reply" || file.name.toLowerCase().endsWith(".readings.csv")) {
        if (mode !== "reply") start("reply");
        $("textarea").value = text;
        return applyReplies(text);
      }
      newName = file.name.replace(/(?:\.screen)?\.(csv|tsv|txt)$/i, "").slice(0, 70);
      if (mode !== "new") start("new");
      $("textarea").value = text;
      review(text);
    }
    async function handle(b) {
      const a = b.dataset.do;
      switch (a) {
        case "verify":
          return verifier();
        case "new":
          newName = "";
          original = "";
          return start("new");
        case "edit":
          newName = $("[name=study]").value;
          return start("new");
        case "editReply":
          return start("reply");
        case "reply":
          response = "";
          return start("reply");
        case "archive":
          return start("archive");
        case "stop":
          stop();
          el.innerHTML =
            header() +
            `<section class="wn-card wn-pad"><h2>Search stopped</h2><div class="wn-actions">${tag("retry", "Resume")}${tag("csv", "Save table")}</div></section>`;
          return;
        case "undo":
          return back();
        case "cancel":
          grid = null;
          dialogName = "";
          response = "";
          original = "";
          return run();
        case "retry":
          return run();
        case "example":
          $("#wn-entry").value = b.dataset.v;
          preview();
          return;
        case "sample":
          $("textarea").value = demo;
          newName = "Camera calibration";
          return;
        case "select":
          return run(Number(b.dataset.i));
        case "design":
          return priceView();
        case "inspectQuote":
        case "sendQuote": {
          const recommended = proposal.report[b.dataset.goal].cases;
          const ids = recommended.map((id) => model.table.rows.findIndex((r) => r.id === id));
          if (a === "inspectQuote") return ids.length === 2 ? openMap(ids) : run(ids[0]);
          const n = ticket;
          const payload = await E.request(model.table, ids);
          if (n !== ticket || disposed) return;
          if ((await download("readings.csv", payload)) !== "cancelled")
            message("The request contains only the case IDs, method name and panel code.", false);
          return;
        }
        case "saveQuote": {
          const n = ticket;
          const payload = JSON.stringify(await E.designReceipt(model.table, answer, proposal)) + "\n";
          if (n !== ticket || disposed) return;
          if ((await download("proof.json", payload)) !== "cancelled")
            message("Use the cost proof with the original table.", false);
          return;
        }
        case "restart":
          return choose(replayStart());
        case "replayMap":
          return openMap(rowsForReplay());
        case "reveal":
          return reveal();
        case "saveCheck":
          return archive(initial.name, E.csv(latestCheck), initial.laterFile);
        case "otherIds":
          return followResult(trial.later, true);
        case "follow":
          return followForm();
        case "laterDemo":
          $("textarea").value =
            "id,group,observed,budget,cost,Camera,Laser\nB8,Warm,50,1,1,54,49\nA3,Cold,10,1,3,7,11\n";
          return;
        case "pair":
          return openMap();
        case "pairProof":
        case "pairAsk": {
          const isProof = a === "pairProof",
            modelKey = ticket;
          const text = isProof
            ? JSON.stringify(await E.mapReceipt(model.table, answer, combined), null, 2) + "\n"
            : await E.request(model.table, pairIndex);
          if (disposed || modelKey !== ticket) return;
          const saved = await download(isProof ? "proof.json" : "readings.csv", text);
          if (saved !== "cancelled")
            message(
              isProof
                ? "Keep the map proof with the current table."
                : "The request has a blank for each of the two case IDs.",
              false,
            );
          return;
        }
        case "preferred":
          return run(null);
        case "error":
        case "width":
          return run(alternative(a));
        case "more":
        case "prev":
          page += a === "more" ? 1 : -1;
          $("[data-rows]").innerHTML = tableBody();
          return;
        case "reset":
          return choose({ name: "Camera calibration", table: E.parse(demo), demo: true });
        case "proof":
        case "csv":
        case "ask": {
          const table = model.table,
            result = answer,
            stamp = ticket;
          const kind = { proof: "proof.json", csv: "screen.csv", ask: "readings.csv" }[a];
          const body =
            a === "proof"
              ? JSON.stringify(await E.receipt(table, result), null, 2) + "\n"
              : a === "csv"
                ? E.csv(table)
                : await E.request(table, [result.index]);
          if (disposed || stamp !== ticket) return;
          const saved = await download(kind, body);
          if (saved !== "cancelled")
            message(
              a === "ask"
                ? "The request includes the case ID, method and panel code. Have the reader fill in the blank and return the same file."
                : "File " + (saved === "saved" ? "saved." : "sent to your browser."),
              false,
            );
          return;
        }
      }
    }
    async function act(fn) {
      if (disposed || busy) return;
      busy = true;
      message("", false);
      try {
        await fn();
      } catch (err) {
        message(err.message);
      } finally {
        busy = false;
      }
    }
    el.addEventListener("click", (e) => {
      const b = e.target.closest("[data-do]");
      if (!b) return;
      e.preventDefault();
      e.stopPropagation();
      const escalate = ![
        "example",
        "more",
        "prev",
        "sample",
        "ask",
        "proof",
        "csv",
        "pairProof",
        "pairAsk",
      ].includes(b.dataset.do);
      act(() => handle(b));
      if (escalate && el.getBoundingClientRect().top < 0) el.scrollIntoView?.({ block: "start" });
    });
    el.addEventListener("submit", (e) => {
      e.preventDefault();
      e.stopPropagation();
      act(() => submit(e.target));
    });
    el.addEventListener("input", (e) => {
      const f = e.target;
      if (mode === "verify") $("[data-checked]").textContent = "";
      if (f.id === "wn-entry") preview();
      if (f.type === "range") move(f.value);
      if (f.hasAttribute("data-coordinate")) showPoint();
      if (f.hasAttribute("data-find")) {
        page = 0;
        query = f.value;
        $("[data-rows]").innerHTML = tableBody();
      }
    });
    el.addEventListener("change", (e) => {
      if (mode === "verify") $("[data-checked]").textContent = "";
      if (e.target.hasAttribute("data-role")) extras();
      if (e.target.hasAttribute("data-axis")) {
        const next = pairIndex.slice();
        next[Number(e.target.dataset.axis)] = Number(e.target.value);
        openMap(next);
      }
      if (e.target.hasAttribute("data-upload") && e.target.files?.length)
        act(() => fileInput(e.target.files[0]));
    });
    el.addEventListener("dragover", (e) => {
      if (e.dataTransfer?.types.includes("Files")) {
        e.preventDefault();
        el.classList.add("wn-drag");
      }
    });
    el.addEventListener("dragleave", () => el.classList.remove("wn-drag"));
    el.addEventListener("drop", (e) => {
      if (!e.dataTransfer?.files?.length) return;
      e.preventDefault();
      el.classList.remove("wn-drag");
      act(() => fileInput(e.dataTransfer.files.length === 1 ? e.dataTransfer.files[0] : null));
    });
    if (document.getElementById("measurement") && root.location?.hash === "#check") verifier();
    else run();
    return { el, destroy, state };
  }
  root.WindDesk = Object.freeze({ create, demo });
  const host = document.getElementById("measurement");
  if (host) host.replaceChildren(create({ initial: root.ARCHIVED_SCREEN, trial: root.ARCHIVED_SCREEN }).el);
})(globalThis);
