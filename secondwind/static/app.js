"use strict";
(() => {
  const $ = (q, root = document) => root.querySelector(q);
  const el = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[m],
    );
  const offline = window.EDITION;
  const bridge = window.webkit?.messageHandlers?.secondwind;
  const content = el("view"),
    dialog = el("dialog");
  let screenDesk;
  function measurementWorkspace(initial) {
    if (initial) {
      screenDesk?.destroy();
      screenDesk = null;
    }
    if (!screenDesk) {
      const keep = canWrite() && state.space === "private";
      screenDesk = WindDesk.create({
        initial,
        archive: keep ? async (name, text, test=null) => {
          if (pending || state.space !== "private" || !canWrite())
            throw Error("Return to My research to save this study.");
          pending = true;
          try {
            await commit("import", { file: test || name + ".screen.csv", text });
          } finally {
            pending = false;
          }
        } : null,
      });
    }
    return screenDesk.el;
  }
  const icons = {
    measure: "M3 6h18v12H3zM7 6v4m5-4v7m5-7v4",
    book: "M5 3h14a1 1 0 0 1 1 1v16H6a3 3 0 0 1-3-3V5a2 2 0 0 1 2-2Zm-2 14a3 3 0 0 1 3-3h14M8 3v11",
    weights: "M3 6h17M3 12h17M3 18h17M7 4v4m9 2v4M9 16v4",
    lab: "M9 3h6M10 3v6l-6 10a1.4 1.4 0 0 0 1.3 2h13.4a1.4 1.4 0 0 0 1.3-2L14 9V3M7.5 14H16",
    library: "M4 4v16M8 5v15M12 4v16M16 4l4 15",
    history: "M3 11a9 9 0 1 1 3 8M3 4v7h7M12 7v6l4 2",
    plus: "M5 12h14M12 5v14",
    close: "M6 6l12 12M6 18 18 6",
    down: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    up: "M12 15V3M7 8l5-5 5 5M4 15v5h16v-5",
    arrow: "M4 12h16m-6-6 6 6-6 6",
    ext: "M9 5H4v15h15v-5M13 4h7v7M20 4 9 15",
    chevron: "m9 6 6 6-6 6",
    back: "M20 12H4m6-6-6 6 6 6",
    check: "m5 12 5 5 9-10",
    more: "M6 12h.1M12 12h.1M18 12h.1",
    reset: "M3 9a9 9 0 1 1 1 8M3 3v6h6",
    info: "M12 21a9 9 0 1 0 0-18 9 9 0 1 0 0 18ZM12 11v5M12 7.5v.5",
    search: "M11 18a7 7 0 1 0 0-14 7 7 0 1 0 0 14Zm5-2 5 5",
    source: "M12 7v10m-4-5 4-5 4 5M3 4v16h18V4z",
    file: "M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 16h6",
  };
  function icon(name) {
    return `<svg width="17" height="17" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
  }
  const statuses = {
    cell_missing: "Incomplete controls",
    pair_open: "Awaiting joint test",
    cell_conflict: "Conflicting results",
    joint_only: "Both required",
    single_fits: "Simpler route fits",
    none_fit: "No fit",
    base_fits: "Already fits",
    waiting: "Waiting",
    partial: "Partly supported",
    testable: "Ready to test",
    passed: "Test passed",
    failed: "Test failed",
    disputed: "Disputed",
    noted: "Watching",
    incomplete: "Search incomplete",
    absent: "Outside view",
  };
  const labels = {
    contrast: "Comparison",
    idea: "Project",
    evidence: "Evidence",
    trial: "Test",
    withdraw: "Withdrawal",
    challenge: "Challenge",
    review: "Feedback",
  };
  const actions = { notebook: "Notebook", lab: "Retry lab", evidence: "Evidence", activity: "Activity" };
  const quality = {
    reported: "Reported measurement",
    measured: "Local measurement",
    lead: "Literature lead",
  };
  const why = {
    context: "Different conditions",
    unit: "Incompatible unit",
    miss: "Target missed",
    uncertain: "Uncertain result",
    missing: "No measurement yet",
    "conflicting measurements": "Reports disagree on this system",
    challenged: "Source challenged",
    cycle: "Circular support",
    incompatible: "Incompatible parts",
    "different system": "Different device",
  };
  const state = {
    space: "examples",
    page: "case",
    id: null,
    through: null,
    query: "",
    book: null,
    latest: null,
    lab: null,
    labKey: "rescue",
    localRun: null,
    preview: null,
    focus: null,
    lastAlert: null,
  };
  let epoch = 0,
    pending = false,
    toastTimer,
    draft;
  const isHistory = () => state.through !== null;
  const canWrite = () => !offline && !isHistory() && !state.preview;
  const compact = (d) =>
    new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const nameOf = (r) =>
    r?.title ||
    (r?.type === "contrast" ? r.study + " · " + r.case + " · " + r.arm : null) ||
    (r?.type === "trial" ? "Test of " + (record(r.idea)?.title || r.idea) : labels[r?.type] || "Record");
  const lookup = (id, b = state.book) => b?.history.find((h) => h.record.id === id);
  const record = (id) => lookup(id)?.record;
  const item = (id) => state.book?.ideas.find((x) => x.idea.id === id);
  const preferred = (a) =>
    (state.space === "examples" &&
      (a.find((x) => x.idea.id === "hip-98505") || a.find((x) => x.idea.id === "stars"))) ||
    a.find((x) => x.idea.id === state.lab?.recovery?.id) ||
    a.find((x) => x.idea.packet || x.idea.id === "packet") ||
    a.at(-1);
  const button = (a, text, id = "", cls = "", attrs = "") =>
    `<button type="button" data-act="${a}" data-id="${esc(id)}" class="${cls}" ${attrs}>${text}</button>`;
  const pill = (s, t) => `<span class="pill ${esc(s)}">${esc(t || statuses[s] || s)}</span>`;
  const mood = (r) =>
    r.timing_outcomes?.length
      ? "Timing dependent"
      : r.idea.photometry && r.status === "passed"
        ? "Review signal"
        : r.status === "passed" && r.plans[0]?.trials.some((t) => /^https?:/.test(t.source))
          ? "Reported pass"
          : null;
  const badge = (r) => pill(r.status, mood(r));
  const source = (s, title = "Open source") =>
    !s
      ? ""
      : /^https?:\/\/[^\s]+$/i.test(s)
        ? `<a class="source" target="_blank" rel="noopener noreferrer" href="${esc(s)}">${esc(title)} ${icon("ext")}</a>`
        : `<span class="micro wrap">${esc(s)}</span>`;
  const lower = (s) => String(s || "").toLowerCase();
  const time = (s) => `<time datetime="${esc(s)}">${compact(s)}</time>`;
  const unit = (m) =>
    `${Array.isArray(m.value) ? m.value.map(esc).join("–") : esc(m.value)}${m.unit === "%" ? "" : " "}${esc(m.unit)}`;
  const metric = (m) =>
    String(m.metric)
      .replaceAll("_", " ")
      .replace(/^./, (x) => x.toUpperCase());
  const value = (m) => `${m.op ? { "<=": "≤", ">=": "≥", "=": "=" }[m.op] + " " : ""}${unit(m)}`;
  const conditions = (m) =>
    Object.entries(m.where || {})
      .map(([k, v]) => `${esc(k.replaceAll("_", " "))} · ${esc(v)}`)
      .join(" / ");
  const human = (m) => `${esc(metric(m))} ${value(m)}`;
  const format = (n) => Number(n).toLocaleString("en-US");
  const fmt = (n) => Number(n.toFixed(1)).toString();
  function toast(message) {
    clearTimeout(toastTimer);
    el("toast").textContent = message;
    el("toast").hidden = false;
    toastTimer = setTimeout(() => (el("toast").hidden = true), 4200);
  }
  function notifyError(error) {
    const box = dialog.open ? $("#error", dialog) : el("notice");
    if (box) {
      box.textContent = error.message || String(error);
      box.className = "warning";
    } else toast(error.message || String(error));
  }
  function offlineFetch(endpoint, params) {
    if (endpoint === "examples") return offline.laboratory;
    if (endpoint === "since") return offline.differences[params.revision];
    if (endpoint === "agenda") {
      if (params.through !== offline.history.length)
        throw Error("Return to the latest revision to plan across projects.");
      return offline.agenda;
    }
    if (endpoint === "brief") return offline.briefs[params.id];
    if (endpoint === "download") return offline.archive;
    if (endpoint === "without") {
      const row = offline.without[params.id];
      return { ...row, ideas: row.ideas.map((index) => offline.registry[index]) };
    }
    if (endpoint === "state") {
      const head = offline.history.length,
        n = params.through ?? head;
      return {
        head,
        revision: n,
        as_of: offline.day,
        history: offline.history.slice(0, n),
        ideas: offline.states[n].map((index) => offline.registry[index]),
        combinations: offline.contrasts[n],
        notices: [],
        health: { today: offline.day, errors: {} },
      };
    }
    throw Error("This action needs the live notebook. Open the Mac launcher or run python3 -m secondwind.");
  }
  async function api(path, body = null, extra = {}, space = state.space) {
    if (offline) return offlineFetch(path, extra);
    const url = "/api/" + path + "?" + new URLSearchParams({ space, ...extra });
    if (bridge) {
      const r = JSON.parse(await bridge.postMessage({ url, body }));
      if (r.error) throw Error(r.error);
      return r.value;
    }
    const opts = body
      ? {
          method: "POST",
          body: JSON.stringify(body),
          headers: { "Content-Type": "application/json", "X-Second-Wind": "1" },
        }
      : {};
    const response = await fetch(url, opts);
    if (!response.headers.get("content-type")?.includes("application/json"))
      throw Error("The notebook did not return a record.");
    const data = await response.json();
    if (!response.ok) throw Error(data.error || "The request failed.");
    return data;
  }
  async function refresh(full = true) {
    const ticket = ++epoch;
    if (full || !state.latest) {
      const latest = await api("state");
      if (epoch !== ticket) return;
      state.latest = latest;
    }
    const current = isHistory() ? await api("state", null, { through: state.through }) : state.latest;
    if (epoch !== ticket) return;
    state.book = current;
    if (state.page === "case" && !item(state.id)) {
      state.id = preferred(current.ideas)?.idea.id;
      if (!state.id) state.page = "notebook";
    }
    render();
  }
  function navigate(page, id = null) {
    state.page = page;
    state.id = id;
    state.preview = null;
    state.query = "";
    skySettings = { ...skySettings, strict: false, source: "", phase: true };
    el("menu").classList.remove("open");
    el("toggle").setAttribute("aria-expanded", "false");
    if (dialog.open) dialog.close();
    if (isHistory()) {
      state.through = null;
      refresh(false).catch(notifyError);
    } else render();
    window.scrollTo(0, 0);
  }
  function linkRecord(id, content) {
    return button("record", content || esc(nameOf(record(id))), id, "link");
  }
  function alertLine(c) {
    if(c.followup)return `<span>${esc(c.title)} · ${esc(c.followup)}</span>`;
    return `<span>${esc(c.title)} · ${esc(statuses[c.before])} → ${esc(statuses[c.after])}${c.leads.length ? ` · ${c.leads.length} new lead${c.leads.length === 1 ? "" : "s"}` : ""}</span>`;
  }
  function nav() {
    const current = state.latest;
    let group = current.ideas.filter((r) => !r.idea.salvage?.length);
    if (state.space === "examples") {
      const order = (k) =>
        k === "hip-98505"
          ? -4
          : k === state.lab?.recovery?.id
            ? -3
            : k === "stars"
              ? -2
              : k === "hip-7562"
                ? -1
                : ["mount", "station"].includes(k)
                  ? 1
                  : 0;
      group.sort((a, b) => order(a.idea.id) - order(b.idea.id));
    }
    const navButton = (p, title, ico) =>
      button("nav", icon(ico) + esc(title), p, "nav " + (state.page === p ? "active" : ""));
    const shortLabels = {
      "hip-98505": "Transit in old starlight",
      "hip-7562": "WASP-18 b timings",
      stars: "Stellar diameters",
      squeeze: "Quantum noise",
      solar: "Solar module",
      timing: "Seismic clocks",
      packet: "A 96-byte link",
      [state.lab?.recovery?.id]: "Air sensor packet",
    };
    const labelOf = (i) =>
      state.space === "examples" && Object.hasOwn(shortLabels, i.id) ? shortLabels[i.id] : i.title;
    const pin = group
      .slice(0, 8)
      .map((r) =>
        button(
          "case",
          `<span class="dot ${r.status}"></span><span class="navtitle">${esc(labelOf(r.idea))}</span>`,
          r.idea.id,
          "nav project " + (state.id === r.idea.id && state.page === "case" ? "active" : ""),
          `title="${esc(r.idea.title)}"`,
        ),
      )
      .join("");
    el("nav").innerHTML = `${
      offline
        ? '<div class="archiveLabel">Example archive</div>'
        : `<select aria-label="Choose notebook" id="space">
    <option value="private" ${state.space === "private" ? "selected" : ""}>My research</option>
    <option value="examples" ${state.space === "examples" ? "selected" : ""}>Examples</option></select>`
    }
    <nav aria-label="Research tools">${navButton("notebook", "Notebook", "book")}${navButton("pairs", "Combinations", "source")}${navButton("partners", "Estimates", "weights")}${navButton("next", "Next measurement", "measure")}${navButton("priority", "Trial priorities", "file")}${navButton("lab", "Retry lab", "lab")}
    ${navButton("evidence", "Evidence", "library")}${navButton("activity", "Activity", "history")}</nav>
    ${pin ? `<div class="group">Projects</div><nav aria-label="Projects">${pin}</nav>` : ""}
    ${group.length > 8 ? button("nav", "All projects", "notebook", "nav") : ""}`;
    el("meta").innerHTML = `${!offline ? button("import", icon("up") + "Import records", "", "nav") : ""}
    ${state.page === "case" && item(state.id) && !state.preview && !isHistory() ? button("brief", icon("file") + "Project brief", "", "nav") : ""}
    ${button("export", icon("down") + "Export notebook", "", "nav")}
    ${button("about", icon("info") + (offline ? "Open the live notebook" : "How it works"), "", "nav")}
    <div class="micro local">${offline ? "Offline edition" : state.space === "private" ? "On this device" : "Example notebook"}</div>`;
  }
  function top(title, sub = "", actions = "") {
    return `<header class="title"><div><h1>${esc(title)}</h1>${sub ? `<div class="muted subtitle">${sub}</div>` : ""}</div>
    <div class="actions">${actions}</div></header>`;
  }
  const create = () =>
    button("capture", icon("plus") + (offline ? "Try an idea" : "New project"), "idea", "main");
  const addEvidence = () => (canWrite() ? button("capture", "Add evidence", "evidence") : "");
  function render() {
    if (!state.book) return;
    nav();
    const notice = el("notice"),
      health = state.latest.health;
    const alerts = Object.entries(health.errors || {}).map(([k, v]) => esc(k) + " · " + esc(v));
    notice.className = alerts.length ? "warning" : "";
    notice.innerHTML = alerts.join("<br>");
    if (isHistory())
      notice.innerHTML += `<div class="history-notice">Reading through record ${state.through} of ${state.latest.head}
     ${button("since", "Compare with latest", "", "link")} ${button("now", "Return to latest", "", "link")}</div>`;
    if (state.preview)
      notice.innerHTML += `<div class="history-notice">Preview without ${esc(nameOf(record(state.preview.without)))}
     ${button("restore", "Restore view", "", "link")}</div>`;
    const pages = {
      case: casePage,
      lab: labPage,
      partners: partnerPage,
      pairs: pairView,
      priority: queuePage,
      sky: skyPage,
      activity,
      notebook: () => listing(true),
      evidence: () => listing(false),
    };
    if (state.page === "next") {
      const view = measurementWorkspace();
      if (view.parentElement !== content) content.replaceChildren(view);
    } else content.innerHTML = pages[state.page]();
    document.body.dataset.ready = "true";
  }
  function empty(title, copy, action = "") {
    return `<section class="panel blank"><h2>${esc(title)}</h2><p class="muted">${esc(copy)}</p><div class="actions">${action}</div></section>`;
  }
  let planned = null;
  function agendaDialog(budget = 2, scope = "wide") {
    const data = planned;
    const modes = `<div class="segments">
    ${showOption("agendaMode", "1", "One reading", budget === 1)}
    ${showOption("agendaMode", "2", "Up to two", budget === 2 && scope === "wide")}
    ${showOption("agendaMode", "joint", "Needed together", scope === "joint")}
  </div>`;
    const eligible = data.options.filter(
      (x) => x.readings.length <= budget && (scope !== "joint" || x.only_together.length),
    );
    const header = `${modes}<p>These hypothetical readings could open routes to testing. Each project still needs its own successful trial. Nothing here has been saved.</p>`;
    const blocks = eligible
      .slice(0, 8)
      .map((x, idx) => {
        const readings = x.readings
          .map((k) => {
            const a = data.readings[k];
            return `<div class="planread"><div><strong>${esc(metric(a.fact))} · ${unit(a.fact)}</strong>
           <div class="micro">${esc(a.system || "New setup")}${conditions(a.fact) ? " · " + conditions(a.fact) : ""}</div></div>
           ${canWrite() ? button("recordPlanned", "Record actual value", k, "compact") : ""}</div>`;
          })
          .join("");
        const projects = x.projects
          .map(
            (q) => `<div class="planproject">
      <div>${button("case", esc(q.title), q.id, "link")}</div>
      <span class="micro">${x.only_together.includes(q.id) ? "Needs both" : q.uses.map((k) => esc(metric(data.readings[k].fact))).join(" + ")}</span>
    </div>`,
          )
          .join("");
        const evidence = [...new Set(x.projects.flatMap((q) => q.existing))];
        const body = `${readings}<div class="plancases">${projects}</div>
      ${evidence.length ? `<div class="micro">Also relies on ${evidence.map((k) => linkRecord(k)).join(", ")}</div>` : ""}`;
        const title = `${x.count} ${x.count === 1 ? "project" : "projects"} · ${x.readings.length} ${x.readings.length === 1 ? "reading" : "readings"}${x.only_together.length ? " · " + x.only_together.length + (x.only_together.length === 1 ? " needs both" : " need both") : ""}`;
        return idx === 0
          ? `<section class="divider"><h3>${title}</h3>${body}</section>`
          : `<details class="divider"><summary>${title} · ${x.readings.map((k) => esc(metric(data.readings[k].fact))).join(" + ")}</summary>${body}</details>`;
      })
      .join("");
    const context = `<p class="micro divider">${data.eligible} waiting or partial projects · ${data.candidates} candidate readings · ${data.checks} checks.
    ${data.bounded ? "Search limit reached. Some options were skipped." : ""} Showing up to eight options in the selected group. A pair assumes one setup unless stated otherwise. Assumes the displayed values can actually be measured under these conditions.</p>`;
    modal(
      "Plan measurements",
      header +
        (blocks ||
          '<p class="muted">No tested scenario in this group opens a route. Add an explicit measurement target to a project or check another group.</p>') +
        context,
    );
  }
  async function planMeasurements() {
    const data = await api("agenda", null, { through: state.book.revision });
    planned = data;
    agendaDialog();
  }

  function decisionLine(c, bookmark) {
    const book = state.latest;
    const titles = (ids) =>
      ids
        .map((id) => lookup(id, book)?.record)
        .filter(Boolean)
        .map((e) => (e.type === "trial" ? e.text : nameOf(e)))
        .join(" · ");
    const project = book.ideas.find((r) => r.idea.id === c.id);
    const comparison = book.combinations?.find((row) => row.id === c.id);
    const cause =
      titles(c.trials || []) ||
      (c.support?.length ? "Added support · " + titles(c.support) : "") ||
      (c.lost?.length ? "Lost support · " + titles(c.lost) : "") ||
      (c.leads?.length ? "Possible lead · " + titles(c.leads) : "") ||
      (c.inactive_trials?.length ? "A recorded test lost its support." : "The evidence changed.");
    const headline = project
      ? button("case", esc(c.title), c.id, "link")
      : comparison
        ? button("nav", esc(c.title), "pairs", "link")
        : esc(c.title);
    const tag = (code) =>
      code === "passed" && project?.idea.photometry
        ? "Review signal"
        : code === "absent"
          ? "Not in view"
          : statuses[code] || code;
    const transit = c.before === c.after ? tag(c.after) : tag(c.before) + " → " + tag(c.after);
    return `<article class="decision">
    <div class="spread"><strong>${headline}</strong><span class="micro">${esc(transit)}</span></div>
    <div class="micro wrap">${esc(cause.slice(0, 270))}${cause.length > 270 ? "…" : ""}
      ${bookmark ? button("through", "Record " + bookmark, bookmark, "link micro") : ""}</div>
    </article>`;
  }
  function recentDecisions() {
    if (state.space !== "private" || isHistory() || state.preview) return "";
    const taken = new Set(),
      items = [];
    for (const group of state.book.notices) {
      for (const change of group.changes) {
        const r = item(change.id);
        if (!r || r.status !== change.after || taken.has(change.id) || change.before === "absent") continue;
        const decision = change.before !== change.after || change.trials?.length || change.lost?.length;
        if (
          !decision &&
          !change.leads?.some((k) => lookup(k)?.active) &&
          !change.support?.some((k) => lookup(k)?.active)
        )
          continue;
        taken.add(change.id);
        items.push({ change, revision: group.revision, decision: !!decision });
      }
    }
    if (!items.length) return "";
    items.sort((a, b) => Number(b.decision) - Number(a.decision) || b.revision - a.revision);
    return `<section class="panel inset recent"><div class="spread"><h2>Recent changes</h2>
      ${button("nav", "All activity " + icon("arrow"), "activity", "link")}</div>
    ${items
      .slice(0, 3)
      .map((g) => decisionLine(g.change, g.revision))
      .join("")}
  </section>`;
  }
  async function differences() {
    const from = state.through,
      to = state.latest.head;
    const rows = await api("since", null, { revision: from, through: to });
    if (!isHistory() || from !== state.through) return;
    const previous = rows
      .filter((c) => c.before !== "absent")
      .sort(
        (a, b) =>
          Number(b.id === state.id) - Number(a.id === state.id) ||
          Number(a.before === a.after) - Number(b.before === b.after),
      );
    const fresh = rows.filter((c) => c.before === "absent");
    modal(
      "What changed since record " + from + "?",
      `<p class="micro">Comparing record ${from} with record ${to}. Each view uses the same availability date. Open a project to see its latest evidence.</p>
    ${previous.map((c) => decisionLine(c)).join("") || "<p>No earlier decisions changed.</p>"}
    ${
      fresh.length
        ? `<details class="divider"><summary>${fresh.length} added since then</summary>
      ${fresh.map((c) => decisionLine(c)).join("")}</details>`
        : ""
    }
    <footer>${button("now", "Return to latest", "", "main")}</footer>`,
    );
  }

  function listing(ideas) {
    const list = ideas
      ? state.book.ideas
      : state.book.history.filter((h) => h.record.type === "evidence" && h.active);
    const context = ideas
      ? "Keep a stopped project and the conditions that could change it."
      : "A paper can suggest a test. Only reviewed measurements can support a requirement.";
    const rows = list.map((x) => {
      const i = ideas ? x.idea : x.record;
      const line = ideas ? i.observation : i.text;
      return `<button type="button" data-act="${ideas ? "case" : "record"}" data-id="${esc(i.id)}" class="listrow" data-match="${esc(lower([i.title, i.field, line, i.cause].join(" ")))}">
      <span class="rowtext"><strong>${esc(i.title)}</strong><span class="trunc muted">${esc(line)}</span></span>
      <span class="muted">${esc(i.field)}</span>
      <span>${ideas ? badge(x) : esc(x.challenged ? "Challenged" : quality[i.grade])}</span>
      ${time(i.date)}${icon("chevron")}</button>`;
    });
    const agenda =
      ideas && list.length && !isHistory() && !state.preview ? button("agenda", "Plan measurements") : "";
    return (
      top(
        actions[state.page],
        context,
        ideas
          ? agenda + create()
          : (canWrite() && list.some((h) => h.record.grade === "lead" && !h.challenged)
              ? button("passages", "Find unfinished work")
              : "") + addEvidence(),
      ) +
      (ideas ? recentDecisions() : "") +
      (rows.length
        ? `<section class="panel plain"><header class="panelheading"><h2>${list.length} ${ideas ? "projects" : "sources"}</h2>
      <label class="search">${icon("search")}<input type="search" id="search" placeholder="Search this notebook" aria-label="Search records"></label></header>
      <div class="list">${rows.join("")}<p id="noResults" class="muted" hidden>Nothing matches this search</p></div></section>`
        : empty(
            ideas ? "Keep your first unfinished idea" : "Add a research result",
            ideas
              ? "Your observations stay in this notebook. Switch to Examples to explore a completed case."
              : "Import a feed or add a measurement with its source and conditions.",
            ideas ? button("import", "Import a file") : button("about", "How to import sources"),
          ))
    );
  }
  function activity() {
    const changes = state.book.notices.flatMap((g) =>
      g.changes.map(
        (c) => `<div class="activity"><span class="micro">Record ${g.revision}</span>${alertLine(c)}</div>`,
      ),
    );
    const rows = [...state.book.history].reverse().map(
      (h) => `<button type="button" class="listrow log" data-act="record" data-id="${esc(h.record.id)}">
      <span class="micro">${h.seq}</span><span class="rowtext"><strong>${esc(nameOf(h.record))}</strong>
      <span class="trunc muted">${esc(h.record.text || h.record.observation)}</span></span>
      <span>${esc(labels[h.record.type])}${h.active ? "" : h.record.type === "withdraw" ? "" : " · inactive"}</span>${time(h.record.date)}${icon("chevron")}</button>`,
    );
    return (
      top(
        "Activity",
        "The notebook keeps arrival order. Dates show when a result was available.",
        addEvidence(),
      ) +
      (state.latest.health.inbox
        ? `<section class="panel inset"><h2>Watched folder</h2><p class="wrap">${esc(state.latest.health.inbox)}</p>
      <p class="micro">Drop a .partners.csv table, .wind.md project, text PDF, lab CSV, plain note, JSON, JSONL, RIS, RSS or Atom file here. Imported files stay on disk. ${state.latest.health.feeds.length ? "Also reading " + esc(state.latest.health.feeds.join(", ")) + "." : "No remote feeds are enabled."}</p>${state.latest.health.timings ? `<p class="micro">Schedule · ${esc(state.latest.health.timings.date)} · ${state.latest.health.timings.matched} matched · ${state.latest.health.timings.flagged.length} flagged · ${state.latest.health.timings.absent.length} absent</p>` : ""}</section>`
        : "") +
      (changes.length
        ? `<section class="panel inset"><h2>Decision changes</h2>${changes.join("")}</section>`
        : "") +
      (rows.length
        ? `<section class="panel plain"><header class="panelheading"><h2>Record history</h2>${button("export", "Export JSON")}</header>${rows.join("")}</section>`
        : empty("No entries yet", "Changes will appear here as the notebook receives evidence."))
    );
  }

  const namesOfArms = (row) => [
    ["base", "Original"],
    ["a", row.method_a],
    ["b", row.method_b],
    ["both", "Together"],
  ];
  let queueMode = "interaction",
    share = 10,
    ownQueue = null,
    shown = 10,
    channel = "All sensors";
  function selectedOrder(list, key) {
    return [...list].sort(
      (a, b) => b[key] - a[key] || (a.signature < b.signature ? -1 : a.signature > b.signature ? 1 : 0),
    );
  }
  function rankingInputs() {
    return ownQueue.eligible.filter((r) => queueMode !== "interaction" || r.canScale);
  }
  let laterYear = false,
    yearFit = "initial";
  const strategies = {
    initial: "No update",
    by_repair: "Likely repairs",
    by_interaction: "Likely interactions",
    uncertain: "Uncertain interactions",
    conditional: "Uncertain cause of a fit",
    all_feedback: "Every outcome",
  };
  function researchRows() {
    if (!laterYear) return state.lab.allocation.rows;
    return state.lab.chronology.rows.map((r) =>
      yearFit === "initial" ? r : { ...r, ...r.updates[yearFit] },
    );
  }
  function yearlyControls() {
    if (ownQueue || !state.lab.chronology) return "";
    const d = state.lab.chronology;
    const choices = Object.entries(strategies)
      .map(([k, v]) => `<option value="${k}" ${yearFit === k ? "selected" : ""}>${esc(v)}</option>`)
      .join("");
    return `<div class="spread annual">
    <div class="segments">${showOption("cohort", "original", "Original comparison", !laterYear)}${showOption("cohort", "later", "Forward replay", laterYear)}</div>
    ${laterYear ? `<div class="actions"><label class="micro">Learn from <select aria-label="Feedback strategy" id="yearFit">${choices}</select></label>${button("yearSummary", "All strategies", "", "compact")}</div>` : ""}
    </div>
    <div class="cohortnote micro">${laterYear ? `Trained on ${d.training} failures from 2014. ${yearFit === "initial" ? "No feedback added." : `Both rankings add the same ${d.feedback[yearFit].reviewed} tests from 2015. The updated repair comparison is exploratory.`} Scored on 2016 observations.` : "This held-out sample is from 2015. Its priority model learned from 2016 observations."} Each year starts in March.</div>`;
  }
  function yearSummary() {
    const d = state.lab.chronology;
    const group = d.budgets[String(share)];
    const selected = group.policies;
    const display = [
      ["interaction", "No update"],
      ["by_repair", "Likely repairs"],
      ["by_interaction", "Likely interactions"],
      ["uncertain", "Uncertain interactions"],
      ["conditional", "Uncertain cause of a fit"],
      ["all_feedback", "Every outcome"],
    ];
    const rows = display
      .map(([key, name]) => {
        const a = d.feedback[key];
        return `<tr><td>${name}</td><td>${a?.reviewed ?? 0}</td><td>${a?.interaction ?? "—"}</td>
      <td>${selected[key].repair}</td><td>${selected[key].interaction}</td></tr>`;
      })
      .join("");
    const r = group.uniform_updates.interaction;
    modal(
      "Which trials help the next year?",
      `<p>All ${group.eligible} cases in the later year · ${group.slots} review slots. The starting model learned from ${d.training} older failures. Each update uses only the labels that its policy selected in the middle year.</p>
    <div class="tablewrap"><table class="yearsTable"><thead><tr><th>Earlier choice</th><th>Tests</th><th>Both in 2015</th><th>Fits in 2016</th><th>Both in 2016</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="micro">“Both” counts cases that could only fit after both changes. “Fits” counts the first selected pair that worked in each case. The final row has a larger feedback budget.</p>
    <div class="divider"><h3>Did selected feedback help?</h3>
      <p>Eight random updates of ${d.slots} cases each found ${r.low}–${r.high} later interactions, averaging ${Number(r.mean.toFixed(2))}. The rule that asks about the cause of a likely fit found ${selected.conditional.interaction}, compared with ${selected.interaction.interaction} without an update.</p>
      <p>Before feedback, nearest neighbors on all measures found ${selected.neighbors.interaction}. Neighbors using only three features found ${selected.three_features.interaction}. Ranking for repairs found ${selected.repair.interaction}.</p>
      <h3 class="divider">After seeing the results</h3>
      <p>We gave the three-feature method the same ${d.slots} earlier tests as the likely-interaction strategy. It then found ${d.controls.by_interaction[share]} cases needing both changes, compared with ${selected.by_interaction.interaction} for the updated model. Choosing its own earlier tests gave it ${d.controls.neighbor_selected[share]}.</p>
      <p class="micro">The table counts the interaction list across all stations, even when a sensor filter is active. We froze these lists before testing the later representations. These are historical data from one sensor archive. The design had already seen data from other stations in the same year.</p>
    </div>`,
    );
  }
  function queuePage() {
    const bench = { rows: ownQueue ? [] : researchRows() };
    const keys = ["interaction", "repair"];
    const filter = ownQueue ? "All sensors" : channel;
    const data = ownQueue
      ? rankingInputs()
      : bench.rows.filter((r) => filter === "All sensors" || r.channel === filter);
    const n = data.length,
      k = Math.ceil((share * n) / 100);
    const current = selectedOrder(data, queueMode).slice(0, k);
    const alternative = selectedOrder(
      data,
      keys.find((a) => a !== queueMode),
    ).slice(0, k);
    const selected = new Set(alternative.map((r) => r.id));
    const overlap = current.filter((r) => selected.has(r.id)).length;
    const switches = `<div class="segments">${[
      ["interaction", "Find interactions"],
      ["repair", "Find repairs"],
    ]
      .map(([key, title]) =>
        button(
          "order",
          title,
          key,
          "segment " + (queueMode === key ? "chosen" : ""),
          `aria-pressed="${key === queueMode}"`,
        ),
      )
      .join("")}</div>`;
    const controls = `<div class="spread filters">${switches}<div class="actions">
      ${!ownQueue ? `<select id="sensor" aria-label="Choose sensor">${["All sensors", ...new Set(bench.rows.map((r) => r.channel))].map((k) => `<option ${channel === k ? "selected" : ""}>${esc(k)}</option>`).join("")}</select>` : ""}
      <select id="share" aria-label="Share to review">${[5, 10, 20, 50].map((a) => `<option value="${a}" ${share === a ? "selected" : ""}>Review ${a}%</option>`).join("")}</select></div></div>`;
    const head = top(
      "Trial priorities",
      ownQueue
        ? `${n} unique eligible packets · ${ownQueue.skipped + ownQueue.eligible.length - n} repeated, outside scope or unable to use this change. This file stays in memory until cleared or closed.`
        : `Choose what to look for among ${n} previously unresolved packets with missing readings.`,
      ownQueue
        ? button("clearQueue", "Clear my file") + button("downloadQueue", "Export selection", "", "main")
        : button("openQueue", icon("up") + "Rank my packets", "", "main"),
    );
    if (!n)
      return (
        head +
        switches +
        empty(
          "No eligible packets",
          "Use 128 signed words with a gap and an original minimum over 96 bytes. If no exact scale change is possible, choose Find repairs.",
        )
      );
    const hits = (arr, k) => arr.filter((x) => x[k] === 1).length;
    const counts = (arr) => [hits(arr, "actual_joint"), hits(arr, "actual_repair")];
    const plot = (values, mode) => {
      const [both, fixed] = counts(values);
      const selected = mode === queueMode;
      return `<section class="panel inset queuePanel ${selected ? "current" : ""}"><h2>${mode === "interaction" ? "Prioritize interactions" : "Prioritize repairs"}</h2>
        <div class="figures"><span class="measure">${both} <span>of ${k}</span></span><span>needed both changes</span></div>
        <div class="matrix" role="group" aria-label="${both} cases required both changes. ${fixed} were repaired on the first attempt.">
        ${values
          .map(
            (
              row,
              index,
            ) => `<button type="button" class="pixel ${row.actual_joint ? "joint" : row.actual_repair ? "simple" : "miss"}"
          aria-label="${esc(row.id)}" title="${esc(row.id)}" data-act="packetInfo" data-id="${esc(row.id)}"></button>`,
          )
          .join("")}</div>
        <div class="spread micro"><span>${fixed} first attempts fit</span><span>${k - fixed} missed</span></div></section>`;
    };
    const plotGrid = `<div class="plot-grid">${keys.map((mode) => plot(mode === queueMode ? current : alternative, mode)).join("")}</div>
   <div class="spread legendrow"><div class="legend"><span><i class="joint"></i>Needed both</span><span><i class="simple"></i>Other first fit</span>
   <span><i class="miss"></i>No first fit</span></div><span class="micro">${overlap} shared cases in the two selections</span></div>`;
    const table = `<section class="panel inset queueList"><div class="spread"><h2>${queueMode === "interaction" ? "Interaction" : "Repair"} selection</h2><small>First ${Math.min(k, shown)} of ${k} · Higher score first</small></div>
    <div class="tablewrap"><table class="${ownQueue ? "ownPackets" : "packetTable"}"><thead><tr><th>Packet</th><th>Score</th><th>Old best</th>
       ${ownQueue ? "" : "<th>Both changes</th><th>Needed both</th>"}</tr></thead><tbody>
       ${current
         .slice(0, shown)
         .map(
           (r) => `<tr><td>${ownQueue ? esc(r.id) : button("packetInfo", esc(r.id), r.id, "link")}</td>
           <td>${r[queueMode].toFixed(3)}</td><td>${r.old} B</td>
           ${ownQueue ? "" : `<td>${r.combined} B</td><td>${r.actual_joint ? "Yes" : "No"}</td>`}</tr>`,
         )
         .join("")}</tbody>
     </table></div>${k > shown ? button("showMore", "Show more") : ""}<p class="micro">${ownQueue ? "" : "Open a packet for all four measurements. "}Scores rank cases for review. They are not calibrated probabilities.</p></section>`;
    return (
      head +
      yearlyControls() +
      controls +
      (ownQueue ? "" : plotGrid) +
      table +
      `<section class="panel inset"><h2>Why the order matters</h2>
       <p class="copy">A repair is a first attempt that fits 96 bytes after both changes. A case needs both changes when the joint version fits but neither change ever fits by itself across all 20 predictor and coder pairs.</p>
       <p>Scope matters. Two independent sensor archives had zero cases needing both changes among 471 unresolved packets at native precision. The method can only help jointly when an exact common divisor exists.</p>
    <p>The model sees the original failure and the readings. It can prioritize the chance of a working solution or the chance that only the combination works. Confirming the second claim takes a full comparison.</p>
       ${
         ownQueue
           ? "<p>No new experiments have run on this file. Export a selection, then check the original inputs in the live lab.</p>"
           : `<p class="micro divider">This is a retrospective engineering experiment with an imposed byte budget. Each square shows a selected case in rank order. Select one to inspect the actual measurements.</p>
          <p class="micro">${source("https://doi.org/10.24432/C5RK5G", "UCI Beijing Multi-Site Air Quality")} · See the research report for controls and transfer limits.</p>`
       }</section>`
    );
  }
  function queueDetails(id) {
    const r = researchRows().find((t) => t.id === id);
    const rows = [
      ["Original", r.old],
      ["Positions only", r.position],
      ["Scale only", r.scale],
      ["Both changes", r.combined],
    ];
    modal(
      r.id,
      `<p>${r.actual_joint ? "Both changes were necessary among the tested methods." : r.actual_repair ? "A simpler intervention also worked." : "The first repair attempt did not fit."}</p>
    <div class="copy">Original gaps · ${r.gaps}</div>
    ${bars(
      rows.map(([name, bytes], i) => ({ name, bytes, accent: i === 3 })),
      96,
    )}
    <p>Each bar shows the smallest result for that representation. The first choice using both changes took ${r.first} bytes.</p>
    <p class="micro">Interaction score ${r.interaction.toFixed(3)} · Repair score ${r.repair.toFixed(3)}</p>`,
    );
  }
  function queueForm() {
    form(
      "Rank your packets",
      "priorityForm",
      `<p>Choose a local JSON array or JSON Lines file. No input leaves this window. Generate an illustrative queue with <code>python3 -m lab.demo_queue</code>.</p>
     <label>Packet file<input name="file" type="file" accept=".json,.jsonl,.ndjson" required></label>
     <p class="micro">Each row needs id, words, budget and old_minimum. Use the smallest byte count from all original 30 attempts. Qualifying packets have 128 signed 16-bit words, at least one −32768 marker, and no original fit within 96 bytes. Interaction ranking skips signals with no usable common divisor.</p>`,
      "Rank locally",
    );
  }

  function pairView() {
    const rows = state.book.combinations || [];
    const actions = canWrite()
      ? button("import", "Import trials") + button("newPair", icon("plus") + "Compare methods", "", "main")
      : "";
    const head = top("Combinations", "What worked together after each change failed alone?", actions);
    if (!rows.length)
      return (
        head +
        empty(
          "Start with three measurements",
          "Record the original result and each intervention separately. Add the combined trial now or leave it open. You can also import a .trials.csv file.",
          canWrite() ? button("newPair", "Enter a comparison") : "",
        )
      );
    return (
      head +
      rows
        .map((row) => {
          const cells = namesOfArms(row);
          const completed = row.values.both.length > 0;
          const m = (v) => esc(v) + " " + esc(row.unit);
          const direction = row.op === "<=" ? "no more than" : "at least";
          const advice = row.advice;
          const explanation =
            row.status === "joint_only"
              ? "Both individual changes missed. Only their combination met the target."
              : row.status === "none_fit"
                ? "The combination also missed the target."
                : row.status === "pair_open"
                  ? "Neither individual change passed. The combined measurement is still missing."
                  : row.status === "cell_conflict"
                    ? "Repeated measurements disagree. Review them separately before pooling."
                    : row.status === "single_fits"
                      ? "One change already meets the target. The pair is unnecessary for this threshold."
                      : row.status === "base_fits"
                        ? "The starting measurement already meets the target."
                        : "Some comparison measurements are missing.";
          return `<section class="panel inset pair-study">
      <div class="spread"><h2>${esc(row.title)}</h2>${pill(row.status === "joint_only" ? "passed" : row.status === "cell_conflict" ? "disputed" : "waiting", row.label)}</div>
      <p class="copy">${explanation}</p>
      <p class="micro">${esc(row.field)} · ${esc(row.protocol)} · Target ${direction} ${m(row.target)}</p>
      <div class="tablewrap"><table><thead><tr><th>Attempt</th><th>${esc(metric(row))}</th><th>Sources</th></tr></thead><tbody>
      ${cells
        .map(([key, name]) => {
          const refs = row.sources.filter((id) => record(id)?.arm === key);
          return `<tr><td>${esc(name)}</td><td>${row.values[key].length ? row.values[key].map(m).join(" / ") : "Missing"}</td>
           <td>${refs.length ? refs.map((id, j) => linkRecord(id, "Record " + lookup(id).seq)).join(", ") : "—"}</td></tr>`;
        })
        .join("")}</tbody></table></div>
      ${
        row.additive === undefined
          ? ""
          : `<div class="pairline"><span>Separate effects</span><p>Adding the two changes to the original result gives ${m(row.additive)}.
      ${row.extra === undefined ? "The joint effect has not been measured." : row.extra === 0 ? "The joint result matches that estimate." : `The measured combination is ${m(Math.abs(row.extra))} ${row.extra > 0 ? "better" : "worse"} than that estimate.`}</p></div>`
      }
      ${
        advice
          ? `<div class="pairline"><span>Similar controls</span><div><p>${advice.wins} of ${advice.count} nearest complete cases from this protocol needed both changes. This only informs trial order.</p>
        <details><summary>See the comparisons</summary>${advice.neighbors.map((k) => `<p>${esc(rows.find((r) => r.id === k)?.title)}</p>`).join("")}</details></div></div>`
          : ""
      }
      ${!completed && row.status === "pair_open" && canWrite() ? button("finishPair", "Record the combined test", row.id) : ""}
      <p class="micro divider">The comparison depends on holding the input and protocol fixed. Passing a threshold does not establish a physical mechanism.</p>
    </section>`;
        })
        .join("")
    );
  }
  function pairForm(id) {
    const row = state.book.combinations.find((c) => c.id === id);
    const data = field("source", "Source", "File name or notebook reference", true) + dated();
    draft = { id: newId("pair"), revision: state.latest.head, comparison: row };
    if (row) {
      form(
        "Record the combined test",
        "pairForm",
        `<p>${esc(row.title)} · ${esc(row.method_a)} and ${esc(row.method_b)}</p>
     ${field("both", "Measured " + metric(row) + " (" + row.unit + ")", "", true, "", "number")}${data}`,
        "Save result",
      );
    } else {
      form(
        "Compare two changes",
        "pairForm",
        `<p class="micro">Use the same input and protocol for every measurement. Keep study and case IDs short and lower-case.</p>
      <div class="formgrid">${field("study", "Study ID", "cooling", true)}${field("case", "Case ID", "rotor-1", true)}</div>
      ${field("field", "Field", "Thermal engineering", true)}
      ${field("protocol", "Protocol shared across cases", "Same load, duration and ambient conditions", true)}
      <div class="formgrid">${field("method_a", "Change A", "Fan geometry", true)}${field("method_b", "Change B", "Heat spreader", true)}</div>
      <div class="formgrid">${field("metric", "Metric", "temperature", true)}${field("unit", "Unit", "°C", true)}</div>
      <div class="formgrid">${select("op", "Target direction", [
        ["<=", "At most"],
        [">=", "At least"],
      ])}${field("target", "Target", "", true, "", "number")}</div>
      <div class="formgrid">${field("base", "Original", "", true, "", "number")}${field("a", "A alone", "", true, "", "number")}
      ${field("b", "B alone", "", true, "", "number")}${field("both", "Both together", "Leave open if untested", false, "", "number")}</div>
      ${data}`,
        "Save measurements",
      );
    }
    for (const input of dialog.querySelectorAll('input[type="number"]')) input.step = "any";
  }
  function comparisonEvents(f) {
    const input = new FormData(f);
    const value = (k) => String(input.get(k) || "").trim();
    const common = { type: "contrast", date: value("date"), source: value("source") };
    for (const k of [
      "study",
      "case",
      "field",
      "method_a",
      "method_b",
      "protocol",
      "metric",
      "unit",
      "op",
      "target",
    ]) {
      common[k] = draft.comparison ? draft.comparison[k] : value(k);
    }
    common.metric = common.metric.toLowerCase().replace(/\s+/g, "_");
    common.target = Number(common.target);
    return ["base", "a", "b", "both"]
      .filter((k) => value(k) !== "")
      .map((k) => ({ ...common, id: draft.id + "." + k, arm: k, value: Number(value(k)) }));
  }

  function amounts(t) {
    const tried = t.attempts
      .filter((row) => row.component)
      .map((x) => ({ name: x.name + " alone", bytes: x.bytes }));
    return [...tried, { name: "Combined", bytes: t.bytes, accent: true }];
  }
  function bars(rows, cap) {
    const max = Math.ceil(Math.max(...rows.map((r) => r.bytes), cap * 1.15) / 20) * 20;
    const percent = (n) => +((n * 100) / max).toFixed(3);
    return `<div class="comparison" role="img" aria-label="${esc(rows.map((r) => r.name + " " + r.bytes + " bytes").join(", "))}. Budget ${cap} bytes.">
    <div class="ruler"><span class="budget" style="left:${percent(cap)}%">${cap} B limit</span></div>
    ${rows
      .map(
        (r) => `<div class="barrow ${r.accent ? "picked" : ""}"><span class="barname">${esc(r.name)}</span>
    <span class="track"><span class="bar" style="width:${percent(r.bytes)}%"></span><span class="cut" style="left:${percent(cap)}%"></span></span>
    <span class="bytes">${r.bytes} B</span></div>`,
      )
      .join("")}
    <div class="scale"><span>0</span><span>${max} bytes</span></div></div>`;
  }
  function waveform(words) {
    const vals = words.filter((x) => x !== -32768);
    if (!vals.length) return '<div class="micro">All readings missing</div>';
    const lo = Math.min(...vals),
      hi = Math.max(...vals);
    let next = "M",
      path = "";
    for (const [i, v] of words.entries()) {
      if (v === -32768) {
        next = "M";
        continue;
      }
      path += next + i * 5 + " " + (hi === lo ? 24 : 44 - ((v - lo) / (hi - lo)) * 40).toFixed(2) + " ";
      next = "L";
    }
    return `<svg viewBox="0 0 635 48" class="wave" role="img" aria-label="Values from ${lo} to ${hi}. Missing readings appear as breaks." preserveAspectRatio="none">
    <path d="M0 24H635" stroke="#e2e6ea" vector-effect="non-scaling-stroke"/>
    <path d="${path}" fill="none" stroke="#1d5fbf" stroke-width="1.65" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`;
  }
  function signalChart(t, words, context) {
    const delta = t.budget - t.bytes;
    const result = delta >= 0 ? fmt(delta) + " B to spare" : fmt(-delta) + " B over budget";
    return `<div class="chart-head spread"><h2>Packet size</h2><span class="micro">Including headers and padding</span></div>
     <div class="figures"><span class="measure">${t.bytes} <span>bytes</span></span>
     <span class="result ${delta >= 0 ? "good" : "bad"}">${result}</span></div>
     ${bars(amounts(t), t.budget)}
     <div class="signal"><div class="spread"><span>${esc(context)}</span><span>${words.length} readings</span></div>${waveform(words)}</div>`;
  }
  function tableProof(proof, gaps = []) {
    return `<div class="proof">${[...proof, ...gaps.map((need) => ({ need }))]
      .map(
        (e) =>
          `<div class="proofrow"><span class="rowtext"><span class="strong">${esc(metric(e.need))}</span>
       <span class="micro">${conditions(e.need) || "No extra conditions"}${e.need.same ? " · Same " + esc(e.need.same) : ""}</span></span>
       <span class="val"><small>Target</small>${value(e.need)}</span>
       <span class="val"><small>Evidence</small>${e.id ? linkRecord(e.id, value(e.offer)) : "Missing"}</span></div>`,
      )
      .join("")}</div>`;
  }
  function stepsFor(report) {
    const idea = report.idea,
      current = state.latest.ideas.find((r) => r.idea.id === idea.id) || report;
    const matches = new Set([idea.id]);
    const want = new Set([...(idea.needs || []), ...(idea.alternatives || []).flat()].map((m) => m.metric));
    for (const p of current.plans) {
      p.ids.forEach((i) => matches.add(i));
      p.trials.forEach((t) => matches.add(t.id));
    }
    current.partial?.ids.forEach((i) => matches.add(i));
    const first = lookup(idea.id, state.latest).seq;
    const rows = state.latest.history.filter(({ record: e, seq }) => {
      if (seq < first) return false;
      if (idea.photometry && e.orbit && e.orbit.target !== idea.photometry.target) return false;
      if (
        matches.has(e.id) ||
        (e.idea === idea.id && e.type === "trial") ||
        (e.target && matches.has(e.target) && e.type !== "review")
      )
        return true;
      return [...(e.offers || []), ...(e.salvage || [])].some(
        (m) =>
          want.has(m.metric) &&
          (current.issues.some((t) => t.id === e.id) || current.essential.includes(e.id)),
      );
    });
    if (rows.length < 2) return "";
    const steps = rows.length > 7 ? [rows[0], ...rows.slice(-6)] : rows;
    const cursor = state.through ?? state.latest.head;
    const selected = steps.filter((h) => h.seq <= cursor).at(-1)?.seq;
    return `<section class="panel inset replay">
    <div class="spread"><h2>Replay the decision</h2><span class="micro">Select a record to see what was known</span></div>
    <div class="timeline">${steps
      .map((s, i) => {
        const e = s.record,
          sameDay = steps[0].record.date === steps.at(-1).record.date;
        const label =
          i === 0
            ? "Project filed"
            : e.type === "trial"
              ? "Trial result"
              : e.type === "withdraw"
                ? "Withdrawal"
                : e.type === "challenge"
                  ? "Challenge"
                  : e.title;
        return button(
          "through",
          `<span class="timepoint"></span>
         <span class="micro">${sameDay ? "Record " + s.seq : compact(e.date)}</span><span class="steplabel">${esc(label)}</span>`,
          s.seq,
          "tick " + (s.seq === selected ? "here" : s.seq < cursor ? "past" : ""),
          `title="${esc(nameOf(e))}" aria-pressed="${s.seq === selected}"`,
        );
      })
      .join("")}</div></section>`;
  }
  function supportCard(r, p, trial) {
    const ids = p?.ids || [],
      gap = p?.gaps?.length ?? 0;
    const path = ids
      .map((k) => {
        const s = record(k);
        const reused = s?.type === "idea";
        return `<div class="step"><div class="micro">${reused ? "From a failed attempt" : esc(s?.field)} · ${esc(s?.date?.slice(0, 4))}</div>
     <div class="stepname">${linkRecord(k)}</div>
     ${!isHistory() && !state.preview ? button("remove", "Test without this", k, "link micro") : ""}
     </div>`;
      })
      .join("");
    let final = "";
    if (trial)
      final = `<div class="step final"><div class="micro">${time(trial.date)} · ${linkRecord(trial.id, "Trial record")}</div>
   <div>${esc(trial.text)}</div></div>`;
    else if (gap)
      final = `<div class="step final"><div class="micro">Still needed</div>
      ${p.gaps.map((m) => `<div>${human(m)}</div>`).join("")}</div>`;
    else if (!ids.length)
      final = '<p class="muted">File a measurable condition to distinguish a discovery from a lead.</p>';
    else
      final = `<div class="step final"><div class="micro">Next test</div>${esc(r.idea.test || "Verify all requirements on the assembled design.")}</div>`;
    return `<section class="panel inset side"><div class="spread"><h2>Evidence path</h2>${badge(r)}</div>
    <div class="path">${path}${final}</div>
    ${canWrite() && r.plans.length ? button("capture", "Record a test", "trial", "") : r.plans.length && r.essential.length ? `<p class="micro">${r.essential.length === 1 ? "One source is" : r.essential.length + " sources are"} required across all viable paths</p>` : ""}</section>`;
  }
  function finding(r) {
    if (r.replications?.some(x=>x.current&&!x.passed))return "The original check passed. The frozen recipe missed a limit on other cases.";
    if(r.replications?.some(x=>x.current&&x.passed))return "The same recipe passed a follow-up on other case IDs.";
    if (r.bounded) return "Search limit reached. Some combinations may be missing.";
    const p = r.plans[0] || r.partial;
    const pass = p?.trials?.find((x) => x.verdict === "pass");
    if (r.status === "disputed")
      return "Reports conflict. Resolve the discrepancy before relying on this result.";
    if (r.status === "failed")
      return "The reported combination failed its test. Its component results remain available.";
    if (pass) return pass.text;
    if (r.status === "testable")
      return "The supporting conditions are met. The combined result still needs a test.";
    if (p?.gaps?.length === 1)
      return (
        "Still needed · " +
        metric(p.gaps[0]).toLowerCase() +
        " " +
        { ">=": "≥", "<=": "≤", "=": "=" }[p.gaps[0].op] +
        " " +
        p.gaps[0].value +
        (p.gaps[0].unit === "%" ? "" : " ") +
        p.gaps[0].unit
      );
    return r.idea.observation;
  }

  function connectionLists(r) {
    const make = (l) => `<div class="leadrow">
     <div class="micro">${esc(l.field)} · ${esc(l.date.slice(0, 4))}${l.review ? " · Kept" : ""}</div>
     ${button("lead", esc(l.title), l.id, "link")}
     <div class="micro">${esc(l.kind === "experience" ? (l.reason === "review" ? "From feedback" : "From a passed trial") : l.kind === "analogy" ? l.role : l.terms.join(", ") || "From feedback")}</div>
  </div>`;
    return `<section class="panel inset side"><h2>Possible connections</h2>
   <p class="micro">Based on shared terms. A lead alone cannot pass a test.</p>
   ${r.leads.length ? r.leads.slice(0, 3).map(make).join("") : '<p class="muted copy">No matching text in the notebook yet.</p>'}
   ${r.leads.length > 3 ? `<details><summary>More matches</summary>${r.leads.slice(3).map(make).join("")}</details>` : ""}
   ${
     r.experience?.length
       ? `<div class="divider"><h3>Learned connections</h3>
      <p class="micro">From related projects and the evidence that helped them</p>
      ${r.experience.map(make).join("")}</div>`
       : ""
   }
   ${
     r.analogies?.length
       ? `<div class="divider"><h3>Across fields</h3><p class="micro">Shared mechanisms suggested by the model</p>
      ${r.analogies.map(make).join("")}</div>`
       : ""
   }</section>`;
  }
  function questionCard(r) {
    if (!r.questions?.length && !r.mentions?.length) return "";
    return `<section class="panel inset needed">
    ${
      r.questions?.length
        ? `<h2>What would change the decision?</h2>
     <p class="micro">We checked these hypothetical measurements against every requirement. Each option would open a route to testing.</p>
     ${r.questions
       .map(
         (q, j) => `<div class="possibility">
        <div>${q.measure
          .map(
            (m) => `<div class="subneed">
           <span class="strong">${human(m.need)}</span> <span class="micro">${conditions(m.need)}${m.system ? " · On " + esc(m.system) : ""}</span>
           ${m.owner !== r.idea.id ? `<div>Required by ${linkRecord(m.owner)}</div>` : ""}
           ${m.nearest.length ? `<div class="muted">Nearest comparison · ${linkRecord(m.nearest[0].id, unit(m.nearest[0].observed))}. The limiting edge is ${esc(Number(m.nearest[0].gap.toPrecision(4)))} ${esc(m.need.unit)} from the target.</div>` : ""}
        </div>`,
          )
          .join("")}
        ${q.existing.length ? `<span class="micro">Uses ${q.existing.map((k) => linkRecord(k)).join(" + ")}</span>` : ""}</div>
        ${canWrite() ? button("measurePlan", "Record a measurement", j, "compact") : ""}</div>`,
       )
       .join("")}`
        : ""
    }
    ${
      r.mentions?.length
        ? `<div class="divider"><h3>Numbers to verify</h3>
      <p class="micro">The text mentions a compatible value. Check the source and its conditions. These have no effect on the decision.</p>
      ${r.mentions
        .map(
          (l) => `<div class="leadrow">${button("lead", esc(l.title), l.id, "link")}
        ${l.mentions
          .map(
            (cue) => `<p class="muted">${esc(cue.context)}</p>
         <p class="micro">${esc(cue.span)} near ${esc(metric(cue.need))}${cue.cautioned ? " · Check uncertainty or a possible qualification" : ""}</p>`,
          )
          .join("")}</div>`,
        )
        .join("")}</div>`
        : ""
    }
  </section>`;
  }
  function story(r) {
    const s = state.lab.recovery;
    const active = state.preview?.without;
    const recorded = s.steps.map((x, i) => ({ ...x, i, seq: lookup(x.id, state.latest)?.seq }));
    const rows = recorded.filter(
      (x) => lookup(x.id)?.active && r.plans.some((p) => p.trials.some((t) => t.id === x.id)),
    );
    if (!rows.length) return null;
    const winner = rows.reduce((a, b) => (a.chosen <= b.chosen ? a : b));
    const ready = r.status === "passed";
    const best = winner.chosen;
    const compactRows = rows.map((x) => ({ name: x.title, bytes: x.chosen, accent: x.id === winner.id }));
    const right = `<section class="panel inset side">
    <div class="spread"><h2>What changed</h2>${badge(r)}</div>
    <div class="path">
    ${[
      [
        "positions",
        "Track the missing reading",
        "A separate position list keeps the missing marker out of the predictor.",
      ],
      [
        "scale",
        "Keep the exact scale",
        "Every valid value divides by ten. Store the divisor once and restore it on decode.",
      ],
    ]
      .map(([key, title, text]) => {
        const id = "method." + key + ".v1",
          ok = lookup(id)?.active && active !== id && !lookup(id)?.challenged;
        return `<div class="step ${ok ? "" : "muted"}">
        <div class="micro">${key === "positions" ? "Columnar storage" : "Measurement systems"}${ok ? "" : " · Unavailable"}</div>
        <div class="stepname">${ok ? linkRecord(id, esc(title)) : esc(title)}</div>
        ${ok ? `<p class="short">${text}</p>` : ""}
        ${ok && !state.preview && !isHistory() ? button("remove", "Test without this", id, "link micro") : ""}</div>`;
      })
      .join("")}
    <div class="step final"><div class="micro">${ready ? "Rechecked together" : "Decision"}</div>
     <div>${ready ? `All 128 words matched, including the missing marker. ${linkRecord(winner.id, "See trial")}` : esc(finding(r))}</div>
    </div></div>
    ${canWrite() && state.space === "examples" ? button("rerun", "Run on these readings", r.idea.id, "compact") : ""}
    </section>`;
    const timeline = `<section class="panel inset replay">
    <div class="spread"><h2>Replay the decision</h2><span class="micro">Select an experiment to rewind the notebook</span></div>
    <div class="timeline">${recorded
      .map((x) => {
        if (!x.seq) return "";
        const cursor = state.through ?? state.latest.head;
        const current = recorded.filter((k) => k.seq <= cursor).at(-1);
        return button(
          "through",
          `<span class="timepoint"></span><span class="micro">Record ${x.seq}</span>
         <span class="steplabel">${esc(x.title)}</span>`,
          x.seq,
          "tick " + (x.seq === current?.seq ? "here" : x.seq < cursor ? "past" : ""),
          `aria-pressed="${x.seq === current?.seq}"`,
        );
      })
      .join("")}</div></section>`;
    return (
      `<div class="crumb">${button("nav", "Notebook", "notebook", "link")}${icon("chevron")}<span>Sensor telemetry</span> · <span>Measured replay</span></div>` +
      top(
        r.idea.title,
        ready
          ? "Both changes missed the 96-byte limit alone. Together they preserved every reading."
          : "The packet is still over budget. Check the attempts available at this point.",
        offline || canWrite() ? create() : "",
      ) +
      `<div class="columns"><section class="panel inset primary">
      <div class="spread"><h2>Best available result</h2><span class="micro">Headers and side information included</span></div>
      <div class="figures"><span class="measure">${best} <span>bytes</span></span>
       <span class="result ${best <= 96 ? "good" : "bad"}">${best <= 96 ? 96 - best + " B to spare" : best - 96 + " B over budget"}</span></div>
      ${bars(compactRows, 96)}
      <div class="signal"><div class="spread"><span>Shunyi · PM2.5 · 20–25 May 2016</span><span>127 readings and 1 missing</span></div>${waveform(s.words)}</div>
      <div class="spread chart-foot">${source("https://doi.org/10.24432/C5RK5G", "Source measurements")}
        ${button("compare", "Inspect results " + icon("arrow"), "", "compact")}</div></section>${right}</div>
      ${timeline}
      <div class="columns lower"><section class="panel inset primary">
       <div class="spread"><h2>Why it stopped</h2>${linkRecord(r.idea.id, "Original record")}</div>
       <p class="copy">${esc(r.idea.observation)}</p>
       <div class="pairline"><span class="muted">Possible cause</span><p>${esc(r.idea.cause)}</p></div>
       <div class="pairline"><span class="muted">Alternative</span><p>${esc(r.idea.rival)}</p></div>
       <div class="pairline"><span class="muted">Deciding test</span><p>${esc(r.idea.test)}</p></div>
       <div class="divider actions">${button("case", "Explore the telescope revival " + icon("arrow"), "stars", "compact")}${button("nav", "Compare trial priorities", "priority", "compact")}</div>
      </section>${connectionLists(r)}</div>`
    );
  }
  function compareStory() {
    const s = state.lab.recovery;
    const r = state.preview?.ideas?.find((x) => x.idea.id === state.id) || item(state.id);
    const rows = s.steps
      .map((t, j) => {
        const active = r.plans.find((p) => p.trials.find((x) => x.id === t.id));
        if (!active) return "";
        return `<tr><td>${linkRecord(t.id, esc(t.title))}</td><td>${t.chosen} B</td><td>${t.best} B</td><td>${t.chosen <= 96 ? "Yes" : "No"}</td></tr>`;
      })
      .join("");
    modal(
      "The same 128 words in every trial",
      `<p>Column 2 shows the model’s first choice. Column 3 checks every one of the 20 predictor and coder pairs for that representation. The original search also checked ten individual attempts.</p>
    <div class="tablewrap"><table><thead><tr><th>Representation</th><th>First choice</th><th>Best</th><th>Fits</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p>Each input is a signed 16-bit word in tenths of the source unit. Word 53 is a missing reading coded as −32768. A successful trial must restore that value at the same position.</p>
    <details><summary>View raw input</summary><div class="words">${s.words.join(", ")}</div></details>
    <footer>${button("nav", "View the wider evaluation", "lab", "main")}</footer>`,
    );
  }
  function methodPanel() {
    if (!canWrite() || state.space !== "private") return "";
    return `<section class="panel inset"><h2>Recheck archived failures</h2>
    <p class="copy">Enable either local operation to revisit failed packets when it applies. The reader checks both together once both are available. No code runs from papers or imports.</p>
    ${state.book.methods
      .map(
        (m) => `<div class="spread leadrow"><span>${esc(m.title)}</span>
       ${m.registered ? linkRecord(m.id, m.active ? "Enabled" : "Review source") : button("enable", "Enable method", m.key, "compact")}</div>`,
      )
      .join("")}
    <div class="divider">${button("exampleRun", state.lab.recovery ? "Try the Shunyi packet" : "Try a simulated packet")}${state.lab.sky ? button("nav", "Compare nine stars", "sky", "compact") : ""}</div></section>`;
  }
  let skySettings = { phase: true, strict: false, source: "", star: 7 };
  const percentSky = (x) => (x == null ? "—" : (100 * x).toFixed(2) + "%");
  const verdictSky = (x) =>
    ({ pass: "Review signal", miss: "Below threshold", insufficient: "Too little coverage" })[x.verdict];
  const statusSky = (x) =>
    pill(x.verdict === "pass" ? "testable" : x.verdict === "miss" ? "failed" : "waiting", verdictSky(x));
  const showOption = (k, v, text, active) =>
    button(k, text, v, "segment " + (active ? "chosen" : ""), `aria-pressed="${active}"`);
  function starChart(light, orbit, fit) {
    const folded = !!fit && skySettings.phase,
      small = window.innerWidth < 560;
    const samples = light.points,
      low = samples[0][0],
      high = samples.at(-1)[0];
    const med = WindTransit.median(samples.map((p) => p[1]));
    const diff = samples.map((p) => (p[1] - med) * 1000);
    const max = Math.max(1, ...diff.map(Math.abs));
    const scale = 10 ** Math.floor(Math.log10(max)),
      step = (Math.ceil((max / scale) * 2) * scale) / 2;
    const h = small ? 194 : 216,
      W = small ? 362 : 676,
      L = small ? 46 : 56,
      R = W - 12,
      T = 14,
      B = h - 31;
    const xpos = (t) => L + t * (R - L),
      ypos = (v) => T + (B - T) * (0.5 + v / (2 * step));
    const selected = new Set(fit?.indices || []);
    const points = samples.map(([t, v], i) => {
      const a = folded ? fit.phases[i] + 0.5 : (t - low) / (high - low);
      const inside = selected.has(i);
      return `<circle class="${inside ? "during" : "sample"}" cx="${xpos(a).toFixed(2)}" cy="${ypos(diff[i]).toFixed(2)}" r="${inside ? 5 : small ? 2.3 : 3}"><title>BJD ${t} · ${v} mag${inside ? " · In predicted transit" : ""}</title></circle>`;
    });
    const width = folded ? ((R - L) * orbit.duration) / orbit.period : 0;
    return `<div class="orbitPlot">
    <div class="spread micro"><span>Brighter ↑</span><span>Change from median · millimagnitudes</span></div>
    <svg role="img" aria-label="${samples.length} brightness readings by ${folded ? "orbital phase" : "date"}${fit ? `. ${selected.size} readings inside the predicted windows` : ""}." viewBox="0 0 ${W} ${h}">
      ${folded ? `<rect x="${xpos(0.5) - width / 2}" y="${T}" width="${width}" height="${B - T}" fill="#dbeaff"></rect>` : ""}
      ${[-1, -0.5, 0, 0.5, 1]
        .map(
          (
            q,
          ) => `<line x1="${L}" y1="${ypos(q * step)}" x2="${R}" y2="${ypos(q * step)}" stroke="${q === 0 ? "#abb4be" : "#e1e7ed"}" />
        <text x="${L - 9}" y="${ypos(q * step) + 4}" text-anchor="end">${Number((q * step).toPrecision(3))}</text>`,
        )
        .join("")}
      ${[0, 0.25, 0.5, 0.75, 1].map((f, k) => `<text x="${xpos(f)}" y="${h - 9}" text-anchor="${k === 0 ? "start" : k === 4 ? "end" : "middle"}">${folded ? (f === 0.5 ? "Transit" : (f - 0.5).toFixed(2)) : Math.round(low + f * (high - low) - 2400000)}</text>`).join("")}
      ${points.filter((_, i) => !selected.has(i)).join("")}${points.filter((_, i) => selected.has(i)).join("")}
    </svg>
    <div class="spread micro">
      <span>${folded ? "Fraction of an orbit from transit" : "Barycentric Julian date − 2,400,000"}</span>
      <span class="plotlegend">${fit ? "<i></i> Predicted window" : "No orbit applied"}</span>
    </div>
  </div>`;
  }
  function observationList(light, fit) {
    const inside = new Set(fit?.indices || []);
    return `<details class="archivePoints"><summary>Inspect the ${light.points.length} measurements</summary>
    <div class="tablewrap"><table><thead><tr><th>Date · BJD</th><th>Magnitude</th><th>In window</th></tr></thead><tbody>
    ${light.points.map(([t, v], i) => `<tr><td>${t}</td><td>${v}</td><td>${!fit ? "—" : inside.has(i) ? "Yes" : "No"}</td></tr>`).join("")}</tbody></table></div></details>`;
  }
  function starPlot(light, orbit, fit, allowCut = false) {
    const s = skySettings;
    const inWindow = fit?.indices.length;
    const figures =
      fit?.depth_mmag != null
        ? `<span class="measure">${fit.depth_mmag.toFixed(2)} <span>mmag</span></span>
    <span class="result">${inWindow} readings · ${fit.visits} ${fit.visits === 1 ? "orbit" : "orbits"}</span>`
        : `<span class="measure">${light.points.length} <span>readings</span></span><span class="result">${fit ? "No measured contrast" : "Awaiting a test"}</span>`;
    return `<section class="panel inset primary"><div class="spread"><h2>${fit ? "Mean dimming" : "Archived starlight"}</h2>
    ${fit ? `<div class="segments compactset">${showOption("projection", "calendar", "By date", !s.phase)}${showOption("projection", "phase", "By orbit", s.phase)}</div>` : pill("waiting", "By date")}</div>
    <div class="figures">${figures}</div>
    ${starChart(light, orbit, fit)}
    <div class="spread chart-foot">
      <span class="micro">${esc(light.target)} · ${esc(light.band)} · ${light.points.length} samples</span>
      ${allowCut ? button("quality", s.strict ? "Restore accepted data" : "Use unflagged only", "", "compact", `aria-pressed="${s.strict}"`) : ""}
    </div>
    ${allowCut && s.strict ? '<p class="micro">Sensitivity check using only accepted points with no quality flags. The saved trial is unchanged.</p>' : ""}
    ${observationList(light, fit)}
  </section>`;
  }
  window.matchMedia?.("(max-width:559px)")?.addEventListener?.("change", () => {
    if (!pending && !dialog.open && $(".orbitPlot")) render();
  });
  function transitNotes(fit) {
    if (!fit) return "";
    if (fit.tail === null)
      return "A comparison requires at least three readings across two separate orbits.";
    return `<strong>${percentSky(fit.tail)}</strong> of adequately sampled timings show a signal this strong or stronger. The review cutoff is 5%.`;
  }
  function transitStory(r) {
    const i = r.idea,
      data = state.lab.sky;
    const isExample = state.space === "examples";
    const example =
      isExample &&
      data?.stars.find(
        (e) =>
          e.light.target === i.photometry.target &&
          JSON.stringify(e.light.points) === JSON.stringify(i.photometry.points),
      );
    const active = r.plans
      .filter((p) => p.ids.length === 1 && record(p.ids[0])?.orbit)
      .sort((a, b) => {
        const x = record(a.ids[0]),
          y = record(b.ids[0]);
        return x.date.localeCompare(y.date) || lookup(x.id).seq - lookup(y.id).seq;
      });
    const selected = active.find((p) => p.ids[0] === skySettings.source) || active.at(-1);
    const sourceID = selected?.ids[0],
      e = sourceID && record(sourceID);
    const test = selected?.trials.find(
      (t) => t.id.startsWith("fold.") && t.source.startsWith("Local phase screen"),
    );
    const light =
      example && skySettings.strict && test
        ? { ...i.photometry, points: example.good.map((j) => i.photometry.points[j]) }
        : i.photometry;
    const z = test ? WindTransit.sweep(light, e.orbit) : null;
    const imp = selected?.standing === "disputed";
    const repeat = z && !imp && z.verdict === "pass";
    const sub = imp
      ? "The evidence is disputed. Resolve that issue before relying on this screen."
      : !e
        ? "The observations survive. A matching transit time, duration and period would let us check them."
        : !z
          ? "The orbit is available. A local comparison is still required."
          : z.verdict === "insufficient"
            ? "Too few visits remain to test a recurring dip."
            : repeat
              ? "The star was fainter when the planet was expected to cross it. Check whether the signal survives stricter data selection."
              : "The observations missed the screening threshold. Keep the result for the next timing update.";
    const controls =
      active.length > 1
        ? `<div class="segments">${active.map((p) => showOption("chooseOrbit", p.ids[0], esc(active.some((q) => q !== p && record(q.ids[0]).date.slice(0, 4) === record(p.ids[0]).date.slice(0, 4)) ? compact(record(p.ids[0]).date) + " · " + (active.indexOf(p) + 1) : record(p.ids[0]).date.slice(0, 4)), sourceID === p.ids[0])).join("")}</div>`
        : "";
    const conflict = r.timing_checks?.find((c) => [c.first, c.second].includes(sourceID));
    const difference = r.timing_outcomes?.find((v) => v.planet === e?.planet);
    const dependent = difference
      ? `<div class="warning"><strong>The result depends on the timing source.</strong>
    <p>${difference.results.map((v) => esc(compact(v.date)) + " · " + { pass: "Review signal", fail: "Below threshold", uncertain: "Too little coverage" }[v.verdict]).join("<br>")}</p>
    ${button("liveClocks", "Compare the changes", e.id, "compact")}</div>`
      : "";
    const notice = conflict
      ? `<p class="warning">The predictions differ by ${Math.abs(conflict.offset_hours).toFixed(2)} hours at the earlier reference date. Their transit windows do not overlap.</p>`
      : "";
    const checkVisible = example && i.id === "hip-7562" && conflict && !state.preview && !isHistory();
    return (
      `<div class="crumb">${button("nav", "Notebook", "notebook", "link")}${icon("chevron")}<span>Stellar photometry</span> · <span>${example ? "Historical replay" : "Local screen"}</span></div>` +
      top(i.title, sub, offline || canWrite() ? create() : "") +
      `<div class="columns">${starPlot(light, e?.orbit, z, example && !!z)}
      <section class="panel inset side">
        <div class="spread"><h2>What changed</h2>${imp ? badge(r) : z ? statusSky(z) : badge(r)}</div>
        <div class="path"><div class="step"><div class="micro">${compact(i.date)} · Archival data</div>
          <div class="stepname">${linkRecord(i.id, esc(light.target) + " · " + i.photometry.points.length + " readings")}</div>
          <p class="short">The observations are sparse. The dates alone give no reference for a transit.</p></div>
        <div class="step"><div class="micro">${e ? compact(e.date) + " · Transit timing" : "Still needed"}</div>
          ${
            e
              ? `${controls}<div class="stepname">${linkRecord(e.id, esc(e.planet))}</div>
              <p class="short">Every ${e.orbit.period} days, for ${(24 * e.orbit.duration).toFixed(2)} hours.</p>
              ${!state.preview && !isHistory() ? button("remove", "Test without this", e.id, "link micro") : ""}`
              : "<p>Supply a timing solution for this star.</p>"
          }</div>
        <div class="step final"><div class="micro">${z ? linkRecord(test.id, "Screening result") : "Next test"}</div>
          <div>${z ? transitNotes(z) : esc(i.test)}</div></div></div>
        ${notice}
        ${dependent}
        ${checkVisible ? button("anchor", "Isolate the timing change " + icon("arrow"), "", "compact") : example && !isHistory() && !state.preview ? button("nav", "Compare all nine stars " + icon("arrow"), "sky", "compact") : ""}
      </section></div>
    ${stepsFor(r)}
    <div class="columns lower"><section class="panel inset primary">
     <div class="spread"><h2>What the data can tell us</h2>${source(i.source, "Source observations")}</div>
     <p class="copy">${esc(i.observation)}</p>
     ${z ? `<div class="pairline"><span class="muted">Timing check</span><p>${percentSky(z.coverage)} of possible offsets have enough measurements. Within five minutes of the supplied time, ${percentSky(z.robust5)} of offsets meet the screen.</p></div>` : ""}
     <div class="pairline"><span class="muted">Alternative</span><p>${esc(i.rival)}</p></div>
     <div class="pairline"><span class="muted">How to read it</span><p>Positive dimming means fainter than the observations outside the window. The review flag is a reason to inspect the data. A false match can also pass.</p></div>
     ${example && !isHistory() && !state.preview ? `<div class="divider actions">${button("case", "Try the engineering example " + icon("arrow"), state.lab.recovery.id, "compact")}${button("nav", "See the trial queues", "priority", "compact")}</div>` : ""}</section>
     ${connectionLists(r)}</div>`
    );
  }
  function anchorStory() {
    const data = state.lab.sky;
    const choices = data.solutions;
    const labels = {
      base: "Printed timing",
      period: "Period only",
      reference: "Reference time only",
      both: "Both values",
    };
    modal(
      "Which change restores the dip?",
      `<p>The printed transit time and later predictions differ by more than two full transit durations. These checks hold the same 130 readings and the same duration fixed.</p>
    ${choices
      .map(
        (
          c,
        ) => `<div class="spread divider"><h3>${esc(c.name)}</h3>${source(c.source, "Paper")}</div><p class="micro">Nearest predicted center · ${c.offset.toFixed(3)} hours later</p>
    <div class="tablewrap"><table><thead><tr><th>Replace</th><th>Readings</th><th>Mean dip</th><th>Upper tail</th></tr></thead><tbody>
    ${Object.entries(c.checks)
      .map(
        ([k, row]) =>
          `<tr><td>${labels[k]}</td><td>${row.result.indices.length}</td><td>${row.result.depth_mmag.toFixed(2)} mmag</td><td>${percentSky(row.result.tail)}</td></tr>`,
      )
      .join("")}</tbody></table></div>`,
      )
      .join("")}
    <p>Changing the reference time alone recovers a mean close to the reported 14.6 mmag. Every upper tail remains above 5%. This follow-up was chosen after a miss. It cannot establish which timings the original analysis actually used.</p>
    <footer>${button("nav", "See all nine stars", "sky", "main")}</footer>`,
    );
  }
  function sourceClock() {
    const d = state.lab.sky;
    const star = d.stars[skySettings.star],
      name = star.name;
    const check = d.reference[name],
      group = check[skySettings.strict ? "flag_zero" : "accepted"];
    const known = check.old,
      other = check.alternative,
      comparison = check.compared_to_printed;
    const body = group.bounds
      .map(
        (row) =>
          `<tr><td>${row.offset_minutes ? "3× + 10 min" : row.multiple === 0 ? "Nominal" : row.multiple + "× quoted errors"}</td><td>${row.checked_windows}</td><td>${row.conservative_minimum_gap_hours.toFixed(3)} h</td></tr>`,
      )
      .join("");
    const ref = name === "HAT-P-2 b" ? "Pál et al. (2010)" : "Hellier et al. (2009)";
    const describe = (r) =>
      `${r.indices.length} points in ${r.visits} ${r.visits === 1 ? "visit" : "visits"} · ${verdictSky(r)}`;
    modal(
      "Do these clocks agree?",
      `<p><strong>${esc(name)}</strong> · Both sources use the same period of ${known.period} days. Their nearest predicted centers differ by ${Math.abs(comparison.offset_hours).toFixed(3)} hours.</p>
    <div class="divider"><h3>${source("https://arxiv.org/pdf/1803.06187#page=2", "2018 table")} · ${known.epoch}</h3><p>${describe(group.screens.printed)}</p>
    <h3 class="divider">${source(check.url, ref)} · ${other.epoch}</h3><p>${describe(group.screens.earlier)}</p></div>
    <div class="divider"><h3>Could measurement uncertainty explain the gap?</h3>
    <p>The 2018 window stays fixed. Expand the earlier reference, period and duration by the quoted errors. The final check allows ten extra minutes of clock shift in either direction.</p>
    <div class="tablewrap"><table class="yearsTable"><thead><tr><th>Allowed variation</th><th>Transits</th><th>Minimum gap</th></tr></thead><tbody>${body}</tbody></table></div>
    <p>Even the widest windows stay separate across the archived dates. This checks the printed numbers assuming constant periods. It cannot tell us which inputs the authors used.</p>
    <p class="micro">Times in full Julian days, treated as comparable for this check. Gaps are conservative lower bounds. The error ranges are sensitivity tests.</p></div>`,
    );
  }
  function timingComparison(light, first, last, title) {
    const report = WindTransit.contrast(light, first, last);
    const names = { epoch: "Reference time", period: "Period", duration: "Duration" };
    const method = (t) => t.fields.map((k) => names[k]).join(" + ") || "Original";
    const list = report.tests
      .map((t, j) => {
        const a = t.result;
        return `<tr><td>${j === 7 ? "All three" : esc(method(t))}</td>
      ${a ? `<td>${a.indices.length}</td><td>${a.visits}</td><td>${percentSky(a.tail)}</td><td>${statusSky(a)}</td>` : '<td colspan="4">Incompatible inputs</td>'}</tr>`;
      })
      .join("");
    const minimal = report.minimal.map((i) => method(report.tests[i])).join(" or ");
    const seconds = (last.period - first.period) * 86400;
    modal(
      "Which timing mattered?",
      `<p><strong>${esc(title)}</strong> · ${light.points.length} observations. The reference times differ by ${Math.abs(report.offset_hours).toFixed(3)} hours after matching orbit numbers. The period changes by ${seconds.toFixed(4)} seconds per orbit. The duration changes from ${(first.duration * 24).toFixed(3)} to ${(last.duration * 24).toFixed(3)} hours.</p>
    <div class="tablewrap"><table class="clocktable"><thead><tr><th>Replace</th><th>Points</th><th>Visits</th><th>Upper tail</th><th>Decision</th></tr></thead><tbody>${list}</tbody></table></div>
    <p>${report.minimal.includes(0) ? "The two complete solutions give the same decision." : "Smallest change that reproduces the later decision"}${report.minimal.includes(0) ? "" : `<br><strong>${esc(minimal)}</strong>`}</p>
    <p class="micro">Only the original and complete update are source predictions. The six intermediate combinations are sensitivity checks at the earlier reference date. They do not change the notebook or establish an underlying cause.</p>`,
    );
  }
  function skyPage() {
    const d = state.lab.sky,
      s = skySettings,
      star = d.stars[s.star],
      rows = d.stars;
    const light = s.strict
      ? { ...star.light, points: star.good.map((j) => star.light.points[j]) }
      : star.light;
    const updated = !!s.schedule;
    const orbit = updated ? star.schedule.orbit : star.orbit;
    const z = WindTransit.sweep(light, orbit);
    const stats = (updated ? d.schedule : d.stats)[s.strict ? "flag_zero" : "accepted"];
    const now = updated ? star.schedule : star,
      previous = updated ? star : star.schedule;
    const other = s.strict ? previous.clean : previous.result;
    const diff = other.verdict !== z.verdict;
    const choices = `<div class="spread clockchoices"><div class="segments compactset">${showOption("timingSet", "paper", "2018 paper", !updated)}${showOption("timingSet", "schedule", "2026 schedule", updated)}</div>
    <span class="micro">Same observations · Two timing sources</span></div>`;
    return (
      top(
        "Revisit nine stars",
        "A later orbit picks out a few observations from the Hipparcos archive. Select a star below to inspect them.",
        button("skyMethod", "How this works"),
      ) +
      choices +
      `<div class="columns">${starPlot(light, orbit, z, true)}
    <section class="panel inset side">
      <div class="spread"><h2>${esc(star.name)}</h2>${statusSky(z)}</div>
      <p class="copy">${transitNotes(z)}</p>
      <p>${source(star.source, "Measurements")} · ${source(updated ? now.source : "https://arxiv.org/pdf/1803.06187#page=2", updated ? "Schedule CSV" : "2018 paper")}</p>
      <div class="divider"><h3>${diff ? "Decision changed" : "Same decision"}</h3><p>${updated ? "2018 paper" : "2026 schedule"} · ${esc(verdictSky(other))}. ${other.visits} visits.</p><div class="actions timingactions">${button("clockDiff", "Which timing mattered?", "", "compact")}${d.reference?.[star.name] ? button("sourceClock", "Check the printed times", "", "compact") : ""}</div></div>
      <div class="divider"><h3>How often did a match appear?</h3><p>${stats.matched.pass ?? 0} of 9 matched timings passed. So did ${stats.mismatched.pass ?? 0} of 72 deliberately mismatched pairs.</p>
        <p class="muted">These are known planets. This screen can miss real events and flag unrelated variations.</p></div>
      ${button("anchor", "Investigate the WASP-18 b miss " + icon("arrow"), "", "compact")}
    </section></div>
    <section class="panel inset">
      <div class="spread"><h2>${updated ? "Observing schedule · 28 Dec 2026" : "Published orbital timings"}</h2><span class="micro">${s.strict ? "Only unflagged observations" : "Accepted observations"}</span></div>
      <div class="tablewrap"><table class="starstable"><thead><tr><th>Planet</th><th>In window</th><th>Visits</th><th>Mean dip</th><th>Upper tail</th><th>Decision</th></tr></thead><tbody>
        ${rows
          .map((r, j) => {
            const shown = updated ? r.schedule : r;
            const a = s.strict ? shown.clean : shown.result;
            const differs = r.name in d.schedule[s.strict ? "flag_zero" : "accepted"].changes;
            return `<tr class="${j === s.star ? "currentStar" : ""}"><td>${button("star", esc(r.name), j, "link", `aria-pressed="${j === s.star}"`)}${differs ? `<div class="micro">Decision changed</div>` : ""}</td>
            <td>${a.indices.length} of ${a.points}</td><td>${a.visits}</td><td>${a.depth_mmag == null ? "—" : a.depth_mmag.toFixed(2) + " mmag"}</td><td>${percentSky(a.tail)}</td><td>${statusSky(a)}</td></tr>`;
          })
          .join("")}</tbody></table></div>
      <p class="micro">Nine of eleven catalog entries had public observation files in the selected mirror. All nine are shown. ${updated ? "The second set uses an ExoClock-derived schedule. Check time standards and long-term drift separately." : "The original screen uses the printed timing table."}</p>
    </section>`
    );
  }
  function skyMethod() {
    modal(
      "How to read the screen",
      `<p>A transit is the brief dimming when a planet crosses a star. The later paper supplies the expected time of one transit, the time between transits and their duration. The calculation holds these values fixed.</p>
  <p>In the orbital view, dates one full period apart share a horizontal position. Blue dots fall in the predicted window. One millimagnitude is one thousandth of a magnitude. An increase means less light.</p>
  <p>We require three readings from at least two orbits. We limit the influence of outliers and give each visit one vote. We compare the supplied time with every possible offset across an orbit, keeping the real sampling gaps. The upper tail measures the share of adequately sampled offsets scoring at least as high.</p>
  <p>At 5% or less with a positive score, the result merits inspection. The brighter and fainter points, including ordinary fluctuations, remain in place throughout. The upper tail cannot tell us whether a planet exists.</p>
  <p>${source("https://arxiv.org/abs/1803.06187", "McDonald & Kerins (2018)")}</p>`,
    );
  }

  function casePage() {
    let r = item(state.id);
    if (!r) return listing(true);
    const i = r.idea;
    if (state.preview) r = state.preview.ideas.find((a) => a.idea.id === i.id) || r;
    if (i.photometry) return transitStory(r);
    if (state.space === "examples" && state.lab?.recovery?.id === i.id) {
      const view = story(r);
      if (view) return view;
    }
    const p = r.plans[0] || r.partial,
      test =
        p?.trials?.find((t) => t.verdict === { passed: "pass", failed: "fail" }[r.status]) ||
        p?.trials?.at(-1);
    const study = r.screen_id && record(r.screen_id)?.screen;
    const packet =
      i.id === "packet" &&
      state.space === "examples" &&
      r.status === "passed" &&
      state.lab?.examples?.rescue;
    const measured = packet?.trial;
    const sub = packet
      ? `Both methods exceeded the limit alone. Combined, they preserved all ${packet.words.length} readings.`
      : esc(finding(r));
    const changes = state.preview?.changes.find((c) => c.id === i.id);
    const objectives = i.accept || [];
    const uniqueIssues = r.issues.filter((a) => a.id && !(p?.ids || []).includes(a.id));
    const report = study
      ? `<h2>Latest measurement check</h2><p class="lead">${esc(record(r.screen_id).text)}</p>
         <p class="muted">${esc(i.observation)}</p>
         ${canWrite() ? `<div class="actions">${button("continueStudy", "Open measurements " + icon("arrow"), r.screen_id, "main")}</div>` : ""}
         <p class="micro">The saved proof refers to this table. Validate any blend on fresh cases.</p>
         ${r.replications?.length?`<div class="divider"><h2>Checks on different cases</h2>
             ${r.replications.map(x=>`<p>${linkRecord(x.id,x.current?"Current recipe":"Earlier recipe")} · ${esc(record(x.id)?.text)}</p>`).join("")}</div>`:""}
         ${r.followup_filename?`<details><summary>Watch for a follow-up</summary><p>Place a complete table of new cases in the private inbox with this name. It identifies this exact recipe.</p><code>${esc(r.followup_filename)}</code></details>`:""}`
      : packet
      ? signalChart(measured, packet.words, packet.site + " · Temperature")
      : `<div class="spread"><h2>${r.status === "noted" ? "Original observation" : "Requirements"}</h2><span class="micro">${r.plan_count ? r.plan_count + " viable or tested " + (r.plan_count === 1 ? "path" : "paths") : ""}</span></div>
     ${p ? tableProof(p.proof, p.gaps) : `<p class="lead">${esc(i.observation)}</p>`}
     ${objectives.length ? `<div class="divider"><h3>What the trial must show</h3>${objectives.map((m) => `<p>${human(m)} <span class="micro">${conditions(m)}</span></p>`).join("")}</div>` : ""}
     ${r.status === "noted" && r.suggestion ? `<p class="muted">Possible mechanism · ${esc(r.suggestion.mechanism)}</p>` : ""}`;
    return (
      `<div class="crumb">${button("nav", "Notebook", "notebook", "link")}${icon("chevron")}<span>${esc(i.field)}</span>
   <span class="bullet">·</span>${time(i.date)}</div>` +
      top(i.title, sub, (canWrite() ? addEvidence() : "") + (offline || canWrite() ? create() : "")) +
      (state.preview
        ? `<section class="history-notice">${changes ? alertLine(changes) : "The current decision survives without this source."}</section>`
        : "") +
      (i.origin
        ? `<div class="${r.origin_state === "active" ? "micro cohortnote" : "warning"}">Drafted from ${linkRecord(i.origin)}${r.origin_state === "active" ? " · Original lead" : " · Source " + esc(r.origin_state) + ". Check the original observation again."}</div>`
        : "") +
      (r.bounded
        ? `<div class="warning">The search stopped at its safety limit. Review any omitted paths manually.</div>`
        : "") +
      (r.orphan_trials.length
        ? `<p class="warning">A previous result no longer has all its support. ${r.orphan_trials.map((t) => linkRecord(t, "Review test")).join(" · ")}</p>`
        : "") +
      `<div class="columns"><section class="panel inset primary">
       ${report}
       ${
         packet
           ? `<div class="spread chart-foot"><span class="micro">Best single method · ${measured.best_single} bytes with headers</span>
         ${button("lab", "Inspect trial " + icon("arrow"), "rescue", "compact")}</div>`
           : ""
       }
       ${p && p.proof.some((x) => x.owner !== i.id) ? '<p class="micro">This table includes prerequisites supplied by other sources.</p>' : ""}
       ${
         r.plans.length > 1
           ? `<details><summary>Other paths (${r.plans.length - 1})</summary>${r.plans
               .slice(1)
               .map(
                 (plan) =>
                   `<h3>${esc(statuses[plan.standing])}</h3>${tableProof(plan.proof)}${plan.trials.map((t) => linkRecord(t.id, "View test")).join(" ")}`,
               )
               .join("")}</details>`
           : ""
       }
    </section>${supportCard(r, p, test)}</div>
    ${stepsFor(r)}
    ${questionCard(r)}
    <div class="columns lower">
       <section class="panel inset primary"><div class="spread"><h2>Why it stopped</h2>${linkRecord(i.id, "Original record")}</div>
        <p class="copy">${esc(i.observation)}</p>
        ${[
          ["Possible cause", i.cause],
          ["Rival explanation", i.rival || r.suggestion?.rival],
          ["Deciding test", i.test || r.suggestion?.test],
        ]
          .map(([k, v]) =>
            v
              ? `<div class="pairline"><span class="muted">${k}${(k === "Rival explanation" && !i.rival) || (k === "Deciding test" && !i.test) ? " · suggested" : ""}</span><p>${esc(v)}</p></div>`
              : "",
          )
          .join("")}
        ${i.salvage?.length ? `<div class="divider"><h3>Reusable result</h3>${i.salvage.map((m) => `<p>${human(m)}</p>`).join("")}</div>` : ""}
        ${
          uniqueIssues.length
            ? `<details><summary>Why other evidence falls short (${uniqueIssues.length})</summary>
          ${uniqueIssues.map((x) => `<div class="pairline"><span>${linkRecord(x.id)}</span><div>${esc(why[x.reason] || x.reason)}<div class="micro">${esc(metric(x.need))} · ${x.offer ? value(x.offer) + " " + conditions(x.offer) : "No applicable result"}</div></div></div>`).join("")}</details>`
            : ""
        }
        ${i.source ? `<div class="divider">${source(i.source)}</div>` : ""}
        ${i.packet && canWrite() ? button("rerun", "Run on these readings", i.id) : ""}
       </section>
       ${connectionLists(r)}
     </div>`
    );
  }
  function extension(t) {
    if (!t) return "";
    return `<section class="panel inset"><div class="spread"><h2>Second attempt with a new representation</h2>
      ${pill(t.only_joint ? "passed" : t.recovered ? "testable" : "waiting", t.only_joint ? "Only together" : t.recovered ? "A new fit" : "No extra fit")}</div>
      <p class="copy">Save missing positions separately and divide exact multiples by a common factor. Both operations are reversed on decode. All extra bytes count.</p>
      <p class="micro">${t.missing} missing · Scale factor ${t.scale} · ${t.budget} B limit</p>
      ${bars(
        t.arms.map((r, i) => ({ name: r.name, bytes: r.bytes, accent: i === 3 })),
        t.budget,
      )}
      <p class="micro">Best of 20 pairs per row. The first choice was ${esc(t.choice.toLowerCase())} with ${esc(t.method)} at ${t.bytes} bytes.</p>
      </section>`;
  }
  function researchBox() {
    const m = state.lab.summary;
    if (!m) return "";
    const r = m.primary,
      s = r.scores,
      z = m.extension?.confirmation?.gaps;
    const rows = [
      ["Fixed pair", "fixed"],
      ["First 32 readings", "prefix"],
      ["Separate effects added", "add"],
      ["Failure traces", "interaction"],
      ["Signal descriptors", "signal"],
      ["Try all 20 pairs", "oracle"],
    ];
    return `<section class="panel inset"><div class="spread"><h2>What held up in testing</h2>
    <span class="micro">${format(r.packets)} packets · Four later stations</span></div>
    <p class="copy">At ${r.budget} bytes, every single method failed on ${format(r.stranded)} packets. The model using failure traces recovered ${s.interaction.hits}. The simpler signal model recovered ${s.signal.hits}.</p>
    <div class="tablewrap"><table><thead><tr><th>Selection rule</th><th>Recovered</th><th>Of all stranded</th><th>Extra bytes over best</th></tr></thead><tbody>
    ${rows.map(([title, k]) => `<tr><td>${title}</td><td>${s[k].hits}</td><td>${(100 * s[k].rate).toFixed(1)}%</td><td>${s[k].regret_bytes.toFixed(2)}</td></tr>`).join("")}
    </tbody></table></div>
    <p class="micro">The last column averages the chosen size minus the best size across all stranded packets. Trying everything sets the ceiling.</p>
    ${z ? `<div class="divider"><h3>What the failures suggested next</h3><p>On a different year of data, ${z.n} packets with missing readings defeated the full original search. Separating missing positions and restoring exact scales opened a fit for ${z.possible} under at least one change. ${z.joint_only} required both.</p></div>` : ""}
    <div class="divider">${source("https://doi.org/10.24432/C5RK5G", "Source measurements · Song Chen, UCI")}</div></section>`;
  }
  let partnerStudy = 0,
    partnerStage = 1,
    ownEstimates = null;
  const exampleEstimates =
    "id,group,observed,budget,Optical,Thermal\nA1,Cold,10,0.6,11,10\nA2,Warm,10,0.6,10,11";
  const exampleCheck =
    "id,group,observed,budget,Optical,Thermal\nB1,Cold,12,0.6,13,12\nB2,Warm,12,0.6,12,13";
  const proportion = (v) => (v * 100).toLocaleString("en-US", { maximumFractionDigits: 3 }) + "%";
  const shortValue = (n) =>
    n === 0
      ? "0"
      : Math.abs(n) < 0.0001 || Math.abs(n) >= 1000000
        ? n.toExponential(3)
        : n.toLocaleString("en-US", { maximumFractionDigits: 6 });
  const period = (days) =>
    days
      .map((v) =>
        new Date(v + "T00:00:00Z").toLocaleDateString("en-GB", {
          day: "numeric",
          month: "short",
          year: "numeric",
          timeZone: "UTC",
        }),
      )
      .join(" – ");

  function differenceChart(c, stage) {
    const future = stage === 2,
      s = future ? c.later : c.original;
    const rows = future
      ? []
      : c.methods.slice(0, stage === 0 ? -1 : undefined).map((m, i) => [m, c.singles[i]]);
    if (stage) rows.push(["Four together", s.measured]);
    if (future) rows.push(["All eight", s.eight]);
    const largest = Math.max(...rows.flatMap(([, v]) => v.map((x, i) => Math.abs(x - s.target[i]))));
    const graph = ([label, values]) => {
      const cell = (x, i) => {
        const gap = x - s.target[i],
          amount = (50 * Math.abs(gap)) / (largest || 1);
        const side = gap > 0 ? "over" : "under";
        const val = (gap > 0 ? "+" : "") + gap.toFixed(4);
        return `<div class="errBar ${side}"><div class="errTrack" aria-hidden="true"><b style="width:${amount}%"></b></div><span title="Mean error ${x.toFixed(8)}">${val}</span></div>`;
      };
      return `<div class="gapRow ${label === "Four together" ? "heroMix" : ""}"><span>${esc(label)}</span>${values.map(cell).join("")}</div>`;
    };
    return `<figure class="gapPlot"><figcaption><h2>Mean absolute error against the limit</h2><p class="micro">${period(future ? c.following : c.days)} · 672 hours</p></figcaption>
      <div class="gapRow gapHead"><span>Method</span><span>First 12 hours</span><span>Last 12 hours</span></div>
      ${rows.map(graph).join("")}
      <div class="gapRow gapBase"><span>Limit</span><span>${s.target[0].toFixed(4)}</span><span>${s.target[1].toFixed(4)}</span></div>
      <p class="micro">Bars start at zero. A minus sign means lower error than the reference. Positive values miss the limit. Both halves must pass.</p>
      </figure>`;
  }
  function studyStory(c) {
    const stage = partnerStage,
      incoming = c.methods.at(-1),
      sum = c.weights.reduce((a, b) => a + b, 0);
    const mix = c.weights
      .map((weight, i) =>
        weight
          ? `<div class="shareRow"><span>${esc(c.methods[i])}</span><div><b style="width:${(100 * weight) / sum}%"></b></div><span>${weight} / ${sum}</span></div>`
          : "",
      )
      .join("");
    const headline =
      stage === 0
        ? "No mixture can pass"
        : stage === 1
          ? "Four methods needed"
          : c.later.passed
            ? "Both halves passed"
            : "The recipe missed";
    const text =
      stage === 0
        ? `Even the best fixed combination of the first ${c.methods.length - 1} methods must exceed at least one limit by about ${shortValue(c.prior_gap)} or more. The test applies to the recorded hours.`
        : stage === 1
          ? `${esc(incoming)} misses at least one limit on its own. With that method available, this recipe works. Every smaller combination fails.`
          : `We kept the recipe fixed and moved forward 28 days. The average of all eight forecasts ${c.later.eight_passed ? "passed both limits." : "missed at least one limit."}`;
    const proofRows = c.triples
      .map(
        (t) =>
          `<tr><td>${t.methods.map((i) => esc(c.methods[i])).join(" + ")}</td><td>+${shortValue(t.lower_bound)}</td></tr>`,
      )
      .join("");
    return `<div class="segments stages" aria-label="Observation period">${["Before arrival", "Add " + incoming, "Next 28 days"].map((v, i) => showOption("partnerStage", String(i), v, stage === i)).join("")}</div>
       <div class="columns partnerColumns">
         <section class="panel inset primary">${differenceChart(c, stage)}</section>
         <section class="panel inset side"><p class="micro">Step ${stage + 1} of 3</p>
           <h2 class="mixResult">${headline}</h2><p>${text}</p>
           ${stage ? `<div class="divider"><h3>Parts in the fixed mixture</h3>${mix}</div>` : ""}
           ${stage === 1 ? `<p class="micro copy">The earlier failure requires at least about ${proportion(c.at_least)} from the new method. This recipe uses ${proportion(c.weights.at(-1) / sum)}.</p>` : ""}
           <div class="actions copy">${button("partnerStage", stage === 2 ? "Return to the failure" : "Continue " + icon("arrow"), String((stage + 1) % 3), "compact")}</div>
         </section>
       </div>
       <section class="panel inset">
       <h2>Why four is the minimum</h2>
       <p class="copy">Each method estimates the same hourly price. We set the error limit to the published LEAR ensemble’s mean absolute error in each half of the day. One set of nonnegative weights must sum to one and work for every hour.</p>
       <details class="boundsTable"><summary>Inspect the ${c.triples.length} excluded triples</summary>
       <p class="copy">Each number is a proven lower bound on the extra error in the worse half, rounded for display. Each bound covers all possible weights, including zero. That covers all pairs and single methods too.</p>
       <div class="tablewrap"><table><thead><tr><th>Available methods</th><th>Excess of at least</th></tr></thead><tbody>${proofRows}</tbody></table></div>
       <p class="micro">The proof assigns signs to the recorded errors. A signed sum can never exceed the sum of their absolute values. If each method already exceeds the allowance with the same signed test, every weighted average must exceed it too.</p></details>
       <details><summary>What the experiment establishes</summary>
       <p class="copy">These are the three cases that needed four methods in one replay of five electricity markets. Arrival follows file order. Only one recipe passed its next 28 days. This is a retrospective check on a specified collection of methods.</p>
       <p>In a separate comparison, two failed forecasts passed together in 12 of 65 later blocks while both still failed alone. Equal pairs selected for low error did this in 9. Averaging all eight forecasts passed 58 blocks overall. Use the full average as a serious alternative.</p>
       <p class="micro">Run <code>python3 -m lab.verify_four --download</code> from the source directory to check the original decimal data. ${source("https://doi.org/10.1016/j.apenergy.2021.116983", "Forecast benchmark · Lago et al.")}</p>
       </details></section>`;
  }
  function estimatesForm() {
    form(
      "Test estimates on the same rows",
      "estimatesForm",
      `<p>Use a single unit throughout. Put a reference estimate or a nonnegative error budget in the fourth column. Each group must meet its own average error limit.</p>
       ${field("label", "Study name", "Bench calibration", true, ownEstimates?.label || "Calibration")}
       <label>Earlier estimates · CSV<input type="file" accept=".csv" name="earlierFile"></label>
       ${field("earlier", "Or paste the earlier table", exampleEstimates, false, ownEstimates?.text || "", "area")}
       <label>Later test · optional CSV<input type="file" accept=".csv" name="laterFile"></label>
       ${field("later", "Or paste a later table with different row IDs", "Use the same group labels", false, ownEstimates?.later || "", "area")}
       <p class="micro">Use a file or paste each table. Keep all columns complete. Use up to six decimal places and plain labels without commas. Row IDs must be unique. Confirm that later observations are independent.</p>
       <div class="actions copy">${button("fillEstimates", "Load a worked example", "", "compact")}</div>`,
      "Find combinations",
    );
  }
  async function runEstimates(data) {
    const value = async (key) => {
      const file = data.get(key + "File"),
        pasted = String(data.get(key) || "").trim();
      if (!file?.size) return pasted;
      if (pasted) throw Error("Choose a file or paste the table, one per section.");
      if (file.size > 8000000) throw Error("Use files of at most 8 MB.");
      return file.text();
    };
    const label = String(data.get("label")).trim();
    if (!/^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,69}$/.test(label))
      throw Error("Use a short study name beginning with a letter or number.");
    const text = await value("earlier"),
      later = await value("later");
    const P = window.SecondWindPartners;
    const panel = P.table(text);
    if (panel.ids.size * panel.methods.length * (panel.methods.length - 1) > 2000000)
      throw Error(
        "Use fewer methods for the interactive check. The partners command handles larger tables.",
      );
    const result = P.search(panel);
    const next = later ? P.table(later) : null;
    const test = next && result.best ? P.evaluate(result, next) : null;
    if (next && !result.best && offline)
      throw Error("No qualifying pair. Remove the later table to inspect the earlier failures.");
    let full = null;
    if (!offline) {
      full = await api("partners", { text });
      if (next && full.status === "feasible") full = await api("partners", { text, later });
    }
    ownEstimates = { label, text, later, result, test, full };
    dialog.close();
    navigate("partners");
  }
  function userStory(own) {
    const { label, result, test, full } = own,
      { panel, best, pairs, singles } = result;
    const P = window.SecondWindPartners,
      pairName = (p) => esc(panel.methods[p.a]) + " + " + esc(panel.methods[p.b]);
    const interval = (p) =>
      p.ok
        ? proportion(P.number(p.lo)) + " – " + proportion(P.number(p.hi))
        : p.blockers.map(esc).join(" / ");
    const selected = best ? pairName(best) : "No qualifying pair";
    const scoreline = (n) =>
      `<td class="${n.ok ? "good" : "bad"}">${shortValue(n.mean)} · ${n.ok ? "pass" : "miss"}</td>`;
    const comparison = (rows) =>
      `<div class="tablewrap"><table><thead><tr><th>Group</th><th>Limit</th><th>${esc(panel.methods[best.a])}</th><th>${esc(panel.methods[best.b])}</th><th>Pair</th></tr></thead><tbody>${rows.map((cells) => `<tr><td>${esc(cells[0].name)}</td><td>${shortValue(cells[0].limit)}</td>${cells.map(scoreline).join("")}</tr>`).join("")}</tbody></table></div>`;
    return `<div class="spread partnerSummary"><h2>${esc(label)} · ${panel.ids.size} earlier rows</h2>${button("clearEstimates", "Clear my tables", "", "compact")}</div>
      <section class="panel inset">
      <h2>${selected}</h2>
      ${
        best
          ? `<p class="copy">The first method may contribute ${interval(best)}. This is the widest passing range among pairs where both methods failed. We fixed its share at <strong>${P.show(best.w)}</strong> (${proportion(P.number(best.w))}) before checking any later rows.</p>
      ${comparison(panel.groups.map((g) => [P.score(g, best.a), P.score(g, best.b), P.score(g, best.a, best.b, best.w)]))}
      ${test ? `<div class="divider"><h3>${test.recovered ? "Both needed on later rows" : test.pass[2] ? "Pair passed, a member also passed" : "Pair missed on later rows"}</h3>${comparison(test.scores)}</div>` : ""}`
          : `<p class="copy">No two rejected methods passed every group together. Methods that already pass are excluded from the pair search.</p>`
      }
      <details><summary>See all ${singles.length} methods and ${pairs.length} eligible pairs</summary>
      ${singles
        .map(
          (s) =>
            `<p class="copy"><strong>${esc(s.method)}</strong> · ${
              s.ok
                ? "Passed"
                : "Missed " +
                  s.scores
                    .filter((c) => !c.ok)
                    .map((c) => esc(c.name))
                    .join(", ")
            }</p>`,
        )
        .join("")}
      ${pairs.map((p) => `<div class="pairline"><span>${pairName(p)}</span><span>${p.ok ? "First share" : "Blocked by"} · ${interval(p)}</span></div>`).join("")}
      </details></section>
      <section class="panel inset">
      <h2>Minimum across all methods</h2>
      ${
        !full
          ? `<p class="copy">This offline reader checks pairs. To test the complete library and remember future arrivals, open the local notebook and import <code>${esc(label)}.partners.csv</code>.</p>`
          : full.status === "feasible"
            ? `<p class="copy">The earlier rows need at least ${full.minimum} method${full.minimum === 1 ? "" : "s"}. The first solution of that size can differ from the widest pair above.</p>
      <div class="wrap copy">${full.mixture.map((m) => `<p><strong>${esc(m.method)}</strong> × ${esc(m.weight)}</p>`).join("")}</div>
      ${full.later ? `<p class="copy">The minimum recipe ${full.later.pass ? "passed" : "missed"} on ${full.later.observations} later rows. Each member was also checked on its own. ${full.later.passing_members.length} passed individually.</p>` : ""}`
            : `<p class="copy">${full.status === "blocked" ? "Every fixed mixture must miss at least one group by about " + shortValue(full.excess) + " or more on these rows." : "The search stopped at its limit. The result is undecided."}</p>`
      }
      ${
        canWrite() && state.space === "private" && full && full.status !== "undecided"
          ? `<div class="actions divider">${button("archiveEstimates", "Record earlier test", "", "main")}</div><p class="micro copy">Saves the minimum or rejection with its proof. The original table stays in your file. Append methods in ${esc(label)}.partners.csv and import again to recheck it.</p>`
          : ""
      }
      </section>`;
  }
  function partnerPage() {
    const cases = state.lab?.four || [];
    return (
      top(
        "Combining estimates",
        ownEstimates
          ? "A fixed blend must meet every group’s mean absolute error limit."
          : "Can several methods that missed a target still meet it together?",
        button("estimates", ownEstimates ? "Edit my tables" : "Use my estimates", "", "main"),
      ) +
      (ownEstimates
        ? userStory(ownEstimates)
        : cases.length
          ? `<div class="spread caseChoice"><label>Archived test <select id="partnerCase" aria-label="Archived test">${cases.map((c, i) => `<option value="${i}" ${partnerStudy === i ? "selected" : ""}>${c.market === "FR" ? "France" : "PJM"} · ${period(c.days)}</option>`).join("")}</select></label>
        <span class="micro">Retrospective · archived forecasts</span></div>` +
            studyStory(cases[partnerStudy])
          : empty("No saved study", "Test your own estimates here."))
    );
  }
  function labPage() {
    if (!state.lab) return empty("No lab data", "Run the evaluation to build the examples.");
    const labels = {
      rescue: "Recovered",
      miss: "Missed opportunity",
      blocked: "Still blocked",
      already: "Already fits",
    };
    const controls = Object.keys(labels)
      .filter((k) => state.lab.examples[k])
      .map((k) =>
        button(
          "lab",
          labels[k],
          k,
          "segment " + (k === state.labKey ? "chosen" : ""),
          `aria-pressed="${k === state.labKey}"`,
        ),
      )
      .join("");
    const record = state.localRun || state.lab.examples[state.labKey];
    const x = record.trial,
      budget = state.budget ?? x.budget;
    const t = { ...x, budget };
    const already = t.best_single <= budget,
      fit = t.bytes <= budget,
      recoverable = t.grid.some((c) => c.bytes <= budget);
    const summary = already
      ? "An individual method already fits"
      : fit
        ? "The first combination fits"
        : recoverable
          ? "Another pair fits"
          : "No tested pair fits";
    const context = record.site
      ? record.site + " · " + record.channel + " · Packet " + record.index
      : record.name || "Local readings";
    const follow = state.lab.followup;
    return (
      top(
        "Retry lab",
        "Can two failed methods together fit 128 readings in one packet?",
        offline ? button("about", "Run your own data") : button("custom", "Use my readings", "", "main"),
      ) +
      `<div class="segments">${controls}</div><div class="columns"><section class="panel inset primary">
    ${signalChart(t, record.words, context)}
    <label class="slider">Byte limit<input type="range" id="budget" min="8" max="${Math.max(320, budget)}" step="1" value="${budget}"><output id="budgetValue">${budget} B</output></label>
    <p class="micro">Moving the limit tests the same measured outputs against a different constraint.</p>
    </section><section class="panel inset side"><h2>${summary}</h2>
      <div class="copy">${esc(t.method)}</div><div class="facts">
      ${[
        ["Best single method", t.best_single + " B"],
        ["Predicted pair", fmt(t.predicted) + " B"],
        ["Measured pair", t.bytes + " B"],
        ["Exact readings", t.roundtrip ? "128 / 128" : "Mismatch"],
      ]
        .map(
          ([key, value]) =>
            `<div class="spread"><span class="muted">${key}</span><span>${value}</span></div>`,
        )
        .join("")}</div>
      <p class="micro">The model ranks pairs by predicted size. Every result here was encoded, decoded and compared with the input.</p>
      ${!offline && state.localRun && !already ? button("saveRun", "Archive this test", "", "main") : ""}
      <details><summary>View input words</summary><div class="words">${record.words.join(", ")}</div></details>
     </section></div>
     <section class="panel inset"><details><summary>All 20 combinations in predicted order</summary>
       <div class="tablewrap"><table><thead><tr><th>Combination</th><th>Predicted</th><th>Measured</th><th>Fits</th></tr></thead>
        <tbody>${t.grid.map((v) => `<tr><td>${esc(v.name)}</td><td>${fmt(v.predicted)} B</td><td>${v.bytes} B</td><td>${v.bytes <= budget ? "Yes" : "No"}</td></tr>`).join("")}</tbody></table></div>
     </details></section>
     ${state.localRun ? (budget === x.budget ? extension(t.followup) : '<p class="micro">The additional representation test used the original byte limit. Restore that limit to see it.</p>') : ""}
     ${!state.localRun && follow ? `<h2 class="divider">A separate case from the confirmation year</h2><p class="micro">${esc((follow.joint || follow.retry).site)} · ${esc((follow.joint || follow.retry).channel)} · Packet ${(follow.joint || follow.retry).index} · 96-byte test</p>${extension((follow.joint || follow.retry).trial)}` : ""}
     ${methodPanel()}${researchBox()}`
    );
  }

  function modal(title, body) {
    dialog.innerHTML = `<header><h2 id="heading">${esc(title)}</h2>${button("close", icon("close"), "", "ghost square", 'aria-label="Close"')}</header>
    <div id="error" role="alert"></div><div class="inside">${body}</div>`;
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
  }
  function form(title, act, fields, label) {
    modal(
      title,
      `<form id="${act}">${fields}<footer>${button("close", "Cancel")}<button class="main" type="submit">${esc(label)}</button></footer></form>`,
    );
  }
  function field(name, desc, placeholder = "", required = false, val = "", type = "text") {
    const attr = `name="${name}" ${required ? "required" : ""} placeholder="${esc(placeholder)}"`;
    const control =
      type === "area"
        ? `<textarea ${attr} rows="3" maxlength="4000">${esc(val)}</textarea>`
        : `<input ${attr} type="${type}" value="${esc(val)}" maxlength="${name === "field" ? 100 : 400}">`;
    return `<label>${esc(desc)}${control}</label>`;
  }
  function select(name, desc, options, selected) {
    return `<label>${esc(desc)}<select name="${name}">${options.map(([k, v]) => `<option value="${esc(k)}" ${String(k) === String(selected) ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
  }
  const dated = () => field("date", "Available on", "", true, state.latest.health.today, "date");
  function newId(type) {
    const bytes = crypto.getRandomValues(new Uint8Array(10));
    return type + "." + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  }
  function measureInput(kind, seed = {}) {
    const need = ["needs", "accept", "requires"].includes(kind);
    const c = Object.entries(seed.where || {})
      .map(([a, b]) => a + "=" + b)
      .join(" | ");
    return `<div class="measure-input ${need ? "need" : ""}">
    ${field("metric", "Measure", "latency", true, seed.metric)}
    ${
      need
        ? select(
            "op",
            "Rule",
            [
              [">=", "≥"],
              ["<=", "≤"],
              ["=", "="],
            ],
            seed.op,
          )
        : ""
    }
    ${field("number", need ? "Target" : "Reading", need ? "50" : "45 or 42..48", true)}
    ${field("unit", "Unit", "ms", true, seed.unit)}
    ${button("delete", icon("close"), "", "ghost square", 'aria-label="Remove measurement"')}
    <details class="conditions" ${c || seed.same ? "open" : ""}><summary>Conditions${need ? " and same-device checks" : ""}</summary>
      ${field("conditions", "Match these conditions exactly", "setup=field | load=full", false, c)}
      ${need ? field("same", "Require the same system for this group", "device", false, seed.same) : ""}
    </details>
  </div>`;
  }
  function measurements(kind, desc, rows = [], hint = "") {
    return `<fieldset data-kind="${kind}"><legend>${esc(desc)}</legend>
      ${hint ? `<p class="micro">${esc(hint)}</p>` : ""}<div class="inputs">${rows.map((x) => measureInput(kind, x)).join("")}</div>
      ${button("measure", icon("plus") + "Add measure", kind, "compact")}</fieldset>`;
  }
  function readMeasures(f) {
    return [...f.querySelectorAll(".measure-input")].map((row) => {
      const val = (k) => $("[name=" + k + "]", row)?.value.trim();
      const key = (s) => lower(s).replace(/\s+/g, "_");
      const metric = key(val("metric"));
      if (!/^[a-z0-9][a-z0-9_.:-]{0,119}$/.test(metric))
        throw Error("Use a short metric name with letters, spaces or numbers.");
      let value = val("number")
        .split("..")
        .map((s) => {
          if (!s.trim() || !Number.isFinite(Number(s)))
            throw Error("Enter a number or an interval such as 10..12.");
          return Number(s);
        });
      if (value.length === 1) value = value[0];
      else if (value.length !== 2 || value[0] > value[1] || val("op"))
        throw Error("Targets need one number. Use low..high for an uncertain reading.");
      const where = Object.create(null);
      if (val("conditions"))
        for (const s of val("conditions").split("|")) {
          const pos = s.indexOf("="),
            name = key(s.slice(0, pos).trim()),
            v = s.slice(pos + 1).trim();
          if (pos <= 0 || !name || !v || Object.hasOwn(where, name))
            throw Error("Enter unique conditions such as setup=field | load=full.");
          where[name] = v;
        }
      const m = { metric, unit: val("unit"), value, where };
      if (val("op")) m.op = val("op");
      if (val("same")) m.same = key(val("same"));
      return m;
    });
  }
  function capture(kind, question) {
    const target = item(state.id),
      i = target?.idea;
    const title = field(
      "title",
      "Title",
      kind === "idea" ? "What were you trying to do?" : "Name this finding",
      true,
    );
    const header = `<div class="formgrid">${field("field", "Field", "Optics", true)}${dated()}</div>`;
    const text = field(
      "text",
      kind === "trial" ? "What happened?" : "Result",
      "Describe the observation and its limits.",
      true,
      "",
      "area",
    );
    const ref = field("source", "Source", "Paper, URL or notebook page", kind !== "idea");
    const where = offline
      ? "Download a file to import into the live notebook. Your text stays on this device."
      : state.space === "private"
        ? "Saving in My research"
        : "Saving in Examples. Switch to My research for private work.";
    let fields = `<p class="micro">${esc(where)}</p>`;
    let label, submit;
    if (kind === "idea") {
      label = "New project";
      submit = offline ? "Download project" : "Save project";
      fields +=
        title +
        header +
        select("kind", "What did you leave unfinished?", [
          ["experiment", "Failed experiment"],
          ["design", "Rejected design"],
          ["discovery", "Unfinished discovery"],
          ["question", "Unresolved question"],
        ]) +
        field(
          "observation",
          "What stopped you?",
          "Keep the measurement, failure or unanswered question.",
          true,
          "",
          "area",
        ) +
        `<div class="actions">${button("suggest", "Look for connections")}</div><div id="hints" aria-live="polite"></div>` +
        field("cause", "Possible explanation", "What would have to change?") +
        measurements(
          "needs",
          "Conditions for a retry",
          [],
          "Leave blank to watch for related work. Set a measurement to detect a change in feasibility.",
        ) +
        `<details><summary>Rival explanation, deciding test and reusable results</summary>
      ${field("rival", "Alternative explanation") + field("test", "What test would decide it?")}
      ${measurements("accept", "Targets for the test", [], "Defaults to the conditions above.")}
      ${measurements("salvage", "What still worked?", [], "A measured result can help a different project. Include its source.")}</details>` +
        ref;
    } else if (kind === "evidence") {
      label = "Add evidence";
      submit = "Save evidence";
      const gaps = question?.measure.map((m) => m.need) || target?.partial?.gaps || [];
      fields +=
        title +
        header +
        text +
        ref +
        select(
          "grade",
          "Evidence level",
          [
            ["lead", "Lead only"],
            ["reported", "Reported measurement"],
            ["measured", "Local measurement"],
          ],
          gaps.length ? "reported" : "lead",
        ) +
        `<div id="supported" ${gaps.length ? "" : "hidden"}>
        ${measurements("offers", "Measurements", gaps, gaps.length ? "Targets from this project are named below. Enter what was actually measured." : "Use the same measure names and conditions as the project.")}
        ${field("system", "System ID", "Optional shared device or assembly ID", false, question?.measure[0]?.system || "")}
        <details><summary>Prerequisites, incompatibilities and expiry</summary>
          ${measurements("requires", "Conditions this result depends on")}
          ${field("excludes", "Incompatible record IDs", "Separate with commas")}
          ${field("until", "Valid through", "", false, "", "date")}
        </details></div>`;
    } else {
      if (!target?.plans.length) throw Error("First choose a supported project.");
      label = "Record a test";
      submit = "Save test";
      const plan = target.plans[0];
      const end = i.accept?.length
        ? i.accept
        : plan.proof.filter((x) => x.owner === i.id).map((x) => x.need);
      fields +=
        select(
          "using",
          "Components",
          target.plans.map((p, j) => [j, p.ids.map((k) => nameOf(record(k))).join(" + ")]),
        ) +
        dated() +
        text +
        ref +
        measurements(
          "observed",
          "Observed outcomes",
          end,
          "The notebook checks your verdict against the recorded targets.",
        ) +
        select("verdict", "Result", [
          ["pass", "Passed"],
          ["fail", "Failed"],
          ["uncertain", "Uncertain"],
        ]);
    }
    draft = { kind, id: newId(kind), revision: state.latest.head };
    form(label, "capture", fields, submit);
  }
  let foundPassages = [];
  async function unfinished() {
    const space = state.space;
    const data = await api("passages", null, { through: state.latest.head });
    if (space !== state.space || !canWrite()) return;
    foundPassages = data;
    modal(
      "Unfinished work in your sources",
      `<p>Review the language in context. A passage can start an editable project. It cannot certify a measurement.</p>
    ${
      data
        .map((row) => {
          const p = row.sentence.indexOf(row.cue);
          const text =
            p < 0
              ? esc(row.sentence)
              : esc(row.sentence.slice(0, p)) +
                "<mark>" +
                esc(row.cue) +
                "</mark>" +
                esc(row.sentence.slice(p + row.cue.length));
          return `<section class="divider"><h3>${linkRecord(row.id, esc(row.title))}</h3><p>${text}</p>
      ${row.context !== row.sentence ? `<details><summary>Read in context</summary><p>${esc(row.context)}</p></details>` : ""}
      ${row.suggestion ? `<p class="micro">Possible explanation · ${esc(row.suggestion.mechanism)}. ${esc(row.suggestion.test)}</p>` : ""}
      <div class="actions timingactions">${button("fromPassage", "Draft a project", row.id, "compact")}</div></section>`;
        })
        .join("") ||
      "<p>No additional passages matched. Open any unreviewed source to start a project from it.</p>"
    }
    <p class="micro divider">Up to 40 recent sources. The reader looks for explicit English phrases such as “failed to” and “remains unclear”. It can miss or misread a result.</p>`,
    );
  }
  function fromPassage(id, row) {
    const h = lookup(id);
    if (!canWrite() || !h?.active || h.challenged || h.record.grade !== "lead")
      throw Error("Choose an active source.");
    const lead = h.record;
    capture("idea");
    draft.origin = id;
    const f = $("#capture", dialog);
    $("#heading", dialog).textContent = "Project from a source";
    $('[name="field"]', f).value = lead.field === "Paper" ? "" : lead.field;
    $('[name="kind"]', f).value = row?.kind || "question";
    $('[name="observation"]', f).value = row?.context || lead.text.slice(0, 1100);
    $('[name="source"]', f).value = lead.source;
    $('[name="date"]', f).min = lead.date;
    const salvage = $('[data-kind="salvage"]', f);
    if (salvage) salvage.hidden = true;
    f.insertAdjacentHTML(
      "afterbegin",
      `<p class="hint"><strong>${esc(lead.title)}</strong><br>Read the source, name the project and check the observation. Proposed conditions stay empty until you select them.</p>`,
    );
    $('[name="title"]', f).focus();
  }
  function reviewSource(id) {
    const h = lookup(id);
    if (!h?.active || h.challenged || h.record.grade !== "lead")
      throw Error("Open an active, unchallenged source first.");
    const lead = h.record,
      r = item(state.id);
    const cue = r?.mentions?.find((m) => m.id === id)?.mentions?.[0];
    const formTarget = cue?.need || r?.partial?.gaps?.[0];
    // A proposed metric is a prompt. Never copy an ideal value or desired conditions
    // into an observation or convert an extracted sentence into a verified fact.
    const fields = formTarget ? { metric: formTarget.metric, unit: formTarget.unit } : {};
    capture("evidence", { measure: [{ need: fields }] });
    draft.fromLead = id;
    const f = $("#capture", dialog);
    $("#heading", dialog).textContent = "Record a reported measurement";
    $('[name="title"]', f).value = lead.title.slice(0, 400);
    $('[name="field"]', f).value = lead.field;
    $('[name="source"]', f).value = lead.source;
    $('[name="grade"]', f).disabled = true;
    $('[name="date"]', f).min = lead.date;
    const hint = cue ? cue.context : lead.text;
    f.insertAdjacentHTML(
      "afterbegin",
      `<div class="hint">
      <p>${esc(hint.slice(0, 560))}</p>
      <p>${source(lead.source, "Inspect the source")}</p>
      <p class="micro">Check the measured value, units, uncertainty and setup. A target, simulation or unsuccessful attempt is not a reported success. A challenge or withdrawal of this source will suspend the measurement.</p>
    </div>`,
    );
    $('[name="text"]', f).focus();
  }

  function readDraft(f) {
    const body = { type: draft.kind, id: draft.id };
    const data = new FormData(f);
    for (const [k, s] of data.entries()) {
      if (s.trim() && !["metric", "unit", "conditions", "op", "number", "same"].includes(k))
        body[k] = s.trim();
    }
    for (const box of f.querySelectorAll("fieldset")) {
      if (box.closest("[hidden]")) continue;
      const values = readMeasures(box);
      if (values.length) body[box.dataset.kind] = values;
    }
    if (body.type === "trial") {
      body.idea = state.id;
      const selected = item(state.id).plans[Number(body.using)];
      body.using = selected.ids;
      body.route = selected.route;
    }
    if (draft.origin) body.origin = draft.origin;
    if (draft.fromLead) {
      body.from_lead = draft.fromLead;
      body.grade = "reported";
    }
    if (body.grade === "lead") {
      for (const k of ["offers", "system", "excludes", "requires", "until"]) delete body[k];
    }
    if (body.system) body.system = lower(body.system).replace(/\s+/g, "_");
    if (body.excludes)
      body.excludes = body.excludes
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
    if (body.salvage && !body.source) throw Error("Add the source for the reusable results.");
    if (!body.observation && body.type === "idea") throw Error("Provide an observation.");
    return body;
  }
  function recordModal(id, link) {
    const h = lookup(id),
      e = h.record;
    const heading = nameOf(e);
    const r = item(state.id);
    const lead = link
      ? [...r.leads, ...r.analogies, ...r.experience, ...r.mentions].find((l) => l.id === id)
      : null;
    const rows = [
      ["needs", "Conditions for a retry"],
      ["salvage", "Reusable results"],
      ["accept", "Test targets"],
      ["offers", "Measurements"],
      ["requires", "Prerequisites"],
      ["observed", "Observed outcomes"],
    ];
    const why = lead
      ? `<div class="hint"><h3>Why it surfaced</h3>
    <p>${lead.role ? "Shared mechanism · " + esc(lead.role) : "Overlapping research language"}${lead.terms.length ? " · " + esc(lead.terms.join(", ")) : ""}
    ${lead.learned ? " · Includes your feedback" : ""}</p>
    ${
      lead.kind === "experience"
        ? `<p>The earlier project ${linkRecord(lead.from_idea)} used ${linkRecord(lead.from_evidence)}. Its ${lead.reason === "review" ? "review" : "trial evidence"} is available here.</p>
        <p>${lead.receipts.map((k) => linkRecord(k, lead.reason === "review" ? "View review" : "View test")).join(" · ")}</p>`
        : ""
    }
    <p class="micro">Check operating conditions before applying a result from another field.</p>
    ${canWrite() ? `<div class="actions">${button("keep", lead.review ? "Already kept" : "Useful", id, "", lead.review ? "disabled" : "")}${button("skip", "Not relevant", id)}</div>` : ""}</div>`
      : "";
    const measured = rows
      .filter(([k]) => e[k]?.length)
      .map(
        ([k, title]) => `<div class="divider"><h3>${title}</h3>
    ${e[k].map((m) => `<div class="spread"><span>${human(m)}</span><small>${conditions(m)}</small></div>`).join("")}</div>`,
      )
      .join("");
    const next = e.type === "idea" ? button("case", "View project", id) : "";
    const change = canWrite()
      ? `${["trial", "evidence", "contrast"].includes(e.type) && h.active && !h.challenged ? button("challenge", "Challenge", id) : ""}
       ${h.active ? button("withdraw", e.type === "withdraw" ? "Reverse withdrawal" : "Withdraw", id) : ""}`
      : "";
    modal(
      heading,
      `<div class="micro wrap">${esc(quality[e.grade] || labels[e.type])} · ${time(e.date)} · ${esc(e.id)}</div>
    <p class="copy">${esc(e.observation || e.text || "")}</p>
    ${e.from_lead ? `<p>Reviewed from ${linkRecord(e.from_lead)}. ${h.active ? "" : "This measurement is currently inactive."}</p>` : ""}
    ${e.type === "contrast" ? `<p>${esc(metric(e))} · ${unit(e)} · ${esc(e.protocol)}</p>` : ""}
    ${e.cause ? `<p>${esc(e.cause)}</p>` : ""}
    ${e.source ? `<div class="copy">${source(e.source, "View original source")}</div>` : ""}${why}
    ${h.challenged ? '<p class="warning">A challenge is open against this record.</p>' : ""}
    ${e.type === "trial" ? `<p>${pill(e.verdict === "pass" ? "passed" : "waiting", e.verdict)} · ${e.using.map((k) => linkRecord(k)).join(" + ")}</p>` : ""}
    ${measured}
    <details><summary>Record data</summary><pre>${esc(JSON.stringify(e, null, 2))}</pre></details>
    ${canWrite() && e.grade === "lead" && h.active && !h.challenged ? `<div class="divider">${button("draftFromSource", "Draft a project", id)}</div>` : ""}
    ${canWrite() && e.type === "evidence" && h.active && !h.challenged && state.book.ideas.length ? `<div class="divider">${button("associate", "Link to a project", id)} ${e.grade === "lead" ? button("reviewSource", "Record measurement", id, "main") : ""}</div>` : ""}
    <footer>${next}${change}${button("through", "Replay here", h.seq)}</footer>`,
    );
  }
  function justify(id, act) {
    const e = record(id);
    const text =
      act === "challenge"
        ? "Pause use of the result until the challenge is withdrawn."
        : "This appends a correction. The original remains in the history.";
    form(
      act === "challenge" ? "Challenge evidence" : "Withdraw record",
      "justify",
      `<p>${esc(nameOf(e))}</p><p class="micro">${text}</p>
    ${field("text", "Reason", "What changed?", true, "", "area")}
    ${act === "challenge" ? field("source", "Supporting source", "URL or notebook page", true) : ""}`,
      act === "challenge" ? "Save challenge" : "Save withdrawal",
    );
    draft = { kind: act, id: newId(act), target: id, revision: state.latest.head };
  }
  function about() {
    modal(
      "Working with Second Wind",
      `<p>Preserve an observation and name what would change your decision. Each new record is checked against the open conditions, even across different fields.</p>
  <div class="divider"><h3>Start your own notebook</h3>
   <p>${offline ? "This standalone edition replays measured examples. Try an idea to search the embedded evidence and download a project file. For a persistent notebook open <b>Open Second Wind.command</b> in the project folder, then choose My research and import that file." : "Choose My research in the sidebar. Save a project and add a result with matching measure names. Your changes are stored locally."}</p>
   <p>On a computer with Python 3.11 or later you can also run <code>python3 -m secondwind</code> in the project folder.</p></div>
  <div class="divider"><h3>What the statuses mean</h3><p>Waiting means no supported route is complete. Partial means some conditions hold. Ready to test requires a compatible set for every condition on a route. A pass requires a trial on the named set. Source quality still needs human review.</p></div>
  <div class="divider"><h3>Keep the evidence separate</h3><p>Historical gates are retrospective reconstructions. Suggested links use the current text model. The publication dates do not turn those suggestions into past predictions.</p></div>
  <div class="divider"><h3>Continuous checks</h3><p>While running, the live app reads new files from the folder shown in Activity. Internet feeds are opt-in. No server is required in the Mac window.</p></div>
  <div class="divider"><h3>Inputs and credit</h3>
    <p>Sensor excerpts were converted to device words from Song Chen’s ${source("https://doi.org/10.24432/C5RK5G", "Beijing Multi-Site Air Quality")} and ${source("https://doi.org/10.24432/C5JS49", "Beijing PM2.5")} and S. De Vito’s ${source("https://doi.org/10.24432/C59K5F", "Air Quality")}. UCI Machine Learning Repository, ${source("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0")}.</p>
    <p>Stellar brightness data come from ESA Hipparcos, SP-1200 (1997), via NStED. Transit parameters are from ${source("https://arxiv.org/abs/1803.06187", "McDonald & Kerins")} and the cited follow-up studies. Timing screens only flag candidates for human review.</p>
    <p>The original Second Wind 0.1 weight files and authored vocabulary are available under ${source("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0")}.</p>
    ${el("fontLicense") ? `<details><summary>Geist font license</summary><pre>${esc(el("fontLicense").content.textContent)}</pre></details>` : '<a href="/OFL.txt">Geist font license</a>'}
    </div>`,
    );
  }

  function embeddedSearch(input) {
    // Query the two vocabularies of the exported model in the file edition.
    const model = offline.model,
      stop = new Set(offline.stop);
    function features(text, side) {
      const bag = new Map();
      for (let w of text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []) {
        if (w.length < 3 || stop.has(w) || /^\d+$/.test(w)) continue;
        if (w.length > 6 && w.endsWith("ing")) w = w.slice(0, -3);
        else if (w.length > 5 && w.endsWith("ed")) w = w.slice(0, -2);
        else if (w.length > 4 && w.endsWith("s") && !/(ss|is|us)$/.test(w)) w = w.slice(0, -1);
        if (w && !stop.has(w)) bag.set(w, (bag.get(w) || 0) + 1);
      }
      const roles = new Map(),
        terms = new Map();
      let max = 0,
        norm = 0;
      for (const [k, n] of bag) {
        const v = (1 + Math.min(n - 1, 2) * 0.18) * (Object.hasOwn(model.idf, k) ? model.idf[k] : 4);
        terms.set(k, v);
        norm += v * v;
      }
      for (const [name, role] of Object.entries(model.roles)) {
        let hit = 0,
          cues = 0;
        for (const [w, n] of bag) {
          const val = Object.hasOwn(role[side], w) ? role[side][w] : 0;
          hit += Math.sqrt(Math.min(2, n)) * val;
          if (val >= 0.5) cues++;
        }
        if (cues >= 2) {
          const v = hit / (1 + 0.012 * bag.size);
          roles.set(name, v);
          max = Math.max(max, v);
        }
      }
      for (const [k, v] of roles) if (v < Math.max(1.25, 0.42 * max)) roles.delete(k);
      return { roles, terms, n: Math.sqrt(norm) || 1 };
    }
    const a = features(input, "failure"),
      first = [...a.roles].sort((a, b) => b[1] - a[1])[0];
    const result =
      first && first[1] >= 1.45
        ? { mechanism: first[0], rival: model.roles[first[0]].rival, test: model.roles[first[0]].test }
        : null;
    const matches = [],
      extra = [];
    for (const { record: e } of state.book.history.filter(
      (h) => h.record.type === "evidence" && h.active,
    )) {
      const b = features(e.title + " " + e.text, "remedy");
      let lex = 0,
        role = 0,
        hits = 0;
      for (const [k, v] of a.terms)
        if (b.terms.has(k)) {
          lex += (v * b.terms.get(k)) / a.n / b.n;
          hits++;
        }
      for (const [k, v] of a.roles) {
        const w = b.roles.get(k) || 0;
        role = Math.max(role, ((v / (2 + v)) * w) / (2 + w));
      }
      if (hits > 0) matches.push({ e, score: lex });
      if (0.85 * role >= 0.18) extra.push({ e, score: role });
    }
    const top = (items) =>
      items
        .sort((x, y) => y.score - x.score || x.e.id.localeCompare(y.e.id))
        .slice(0, 3)
        .map((m) => m.e);
    const direct = top(matches);
    return { result, matches: direct, analogies: top(extra.filter((x) => !direct.includes(x.e))) };
  }
  async function suggest() {
    const f = el("capture"),
      data = new FormData(f),
      text = ["title", "observation", "cause"]
        .map((k) => data.get(k))
        .join(" ")
        .trim();
    if (!text) throw Error("Describe what stopped the project.");
    let result,
      matches,
      analogies = [],
      needs = [];
    if (offline) ({ result, matches, analogies } = embeddedSearch(text));
    else ({ result, matches, analogies, needs } = await api("suggest", { text }));
    if (el("capture") !== f) return;
    draft.proposed = needs;
    el("hints").innerHTML =
      `<div class="hint"><h3>${result ? esc(result.mechanism) : "No clear mechanism yet"}</h3>
    ${result ? `<p>Possible test · ${esc(result.test)}</p><p>Rival · ${esc(result.rival)}</p>` : ""}
    ${needs.length ? `<h3>Proposed targets</h3><div class="actions">${needs.map((m, i) => button("applyTarget", "Add " + human(m), i, "compact")).join("")}</div>` : ""}
    ${analogies.length ? `<h3>Possible analogies</h3>${analogies.map((e) => `<p>${esc(e.title)} · ${source(e.source)}</p>`).join("")}` : ""}
    ${matches.length ? `<h3>Direct matches</h3>${matches.map((e) => `<div><p>${esc(e.title)}</p><span class="micro">${source(e.source)}</span></div>`).join("")}` : `<p>No strong match in these sources. Save the observation for future evidence.</p>`}
    </div>`;
  }
  function inputsRun() {
    form(
      "Try a sensor packet",
      "packetForm",
      `<p class="muted">Paste 128 signed 16-bit integers separated by spaces, commas or line breaks. The follow-up test treats −32768 as missing and restores every occurrence.</p>
      ${field("name", "Series name", "Instrument and time window", true)}
      ${field("budget", "Byte limit", "96", true, String(state.budget || 96), "number")}
      ${field("readings", "Input readings", "128 integers", true, "", "area")}`,
      "Run and check",
    );
  }
  async function runPacket(words, budget, name) {
    const t = await api("trial", { words, budget, followup: true });
    state.localRun = { name, words, trial: t };
    state.labKey = "custom";
    state.budget = budget;
    if (dialog.open) dialog.close();
    navigate("lab");
  }
  async function saveFile(data, file) {
    const markdown = file.endsWith(".md");
    const text = markdown ? data : JSON.stringify(data, null, 2) + "\n";
    if (bridge && !offline) {
      await bridge.postMessage({ url: "save", text, file });
      return;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([text], { type: markdown ? "text/markdown;charset=utf-8" : "application/json" }),
    );
    link.download = file;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 3000);
  }
  async function commit(endpoint, obj, focus = null, revision = state.latest.head) {
    // A reader can finish a recheck while someone fills a form. Refresh the
    // precondition for independent additions only. Never change a selected test path.
    if (endpoint === "append" && dialog.open && obj.events?.length) {
      const health = await api("status");
      if (health.revision !== revision) {
        const fresh = await api("state");
        const newer = fresh.history.filter((h) => h.seq > revision).map((h) => h.record);
        const conflict = obj.events.some((e) => newer.some((prev) => prev.id === e.id));
        const affected = obj.events.some((e) => {
          if (e.type === "contrast") return newer.some((x) => x.study === e.study && x.case === e.case);
          if (e.type === "idea") {
            if (e.origin && (!lookup(e.origin, fresh)?.active || lookup(e.origin, fresh).challenged))
              throw Error("The original source is no longer active. Review it before saving.");
            return false;
          }
          if (e.type === "evidence") {
            if (e.from_lead) {
              const active = lookup(e.from_lead, fresh);
              if (!active?.active || active.challenged)
                throw Error(
                  "The source is no longer active. Resolve the change before saving a measurement.",
                );
            }
            return newer.some((x) => x.system && x.system === e.system);
          }
          return true;
        });
        if (!conflict && affected) {
          const summary = newer
            .slice(-3)
            .map((e) => esc(e.title || e.text || e.id))
            .join(" · ");
          const box = el("error");
          box.className = "warning";
          box.innerHTML =
            "New records arrived. Your draft is preserved. Review before saving again.<br>" + summary;
          if (draft) draft.revision = fresh.head;
          return;
        }
        if (!conflict) revision = fresh.head;
      }
    }
    const result = await api(endpoint, { ...obj, revision });
    if (dialog.open) dialog.close();
    state.preview = null;
    state.through = null;
    if (focus || result.idea) {
      state.id = focus || result.idea;
      state.page = "case";
    }
    if (state.page === "case" && obj.events?.[0]?.target === state.id && obj.events[0].type === "withdraw")
      state.page = "notebook";
    await refresh();
    const n = result.added.length;
    if (!result.paper)
      toast(
        n
          ? `Saved ${n} record${n === 1 ? "" : "s"} · ${result.changes.length} project${result.changes.length === 1 ? "" : "s"} changed`
          : "Already recorded",
      );
    if (result.paper) {
      const missing = result.paper.no_text;
      toast(
        `${n ? "Saved " + n + " page record" + (n === 1 ? "" : "s") : "Already recorded"} · ${result.paper.pages} PDF pages${missing.length ? " · No text on pages " + missing.join(", ") : ""}`,
      );
    }
  }
  async function submit(f) {
    const data = new FormData(f);
    switch (f.id) {
      case "estimatesForm":
        return runEstimates(data);
      case "priorityForm": {
        const file = data.get("file");
        if (!file?.size || file.size > 8000000) throw Error("Use a packet file up to 8 MB.");
        ownQueue = await WindPolicy.order(state.lab.priorities, await file.text());
        channel = "All sensors";
        shown = 10;
        dialog.close();
        render();
        return;
      }
      case "associateForm": {
        const text = String(data.get("text")).trim();
        return commit(
          "append",
          {
            events: [
              {
                type: "review",
                id: draft.id,
                date: state.latest.health.today,
                idea: data.get("project"),
                target: draft.target,
                useful: true,
                ...(text ? { text } : {}),
              },
            ],
          },
          data.get("project"),
          draft.revision,
        );
      }
      case "pairForm":
        return commit("append", { events: comparisonEvents(f) }, null, draft.revision);
      case "capture": {
        const e = readDraft(f);
        if (offline) {
          await saveFile(e, "second-wind-project.json");
          dialog.close();
          toast("Import your file into My research in the live notebook.");
          return;
        }
        return commit("append", { events: [e] }, e.type === "idea" ? e.id : null, draft.revision);
      }
      case "justify": {
        const e = {
          id: draft.id,
          type: draft.kind,
          date: state.latest.health.today,
          target: draft.target,
          text: data.get("text").trim(),
        };
        if (data.has("source")) e.source = data.get("source").trim();
        return commit("append", { events: [e] }, null, draft.revision);
      }
      case "packetForm": {
        const raw = data.get("readings").trim(),
          words = raw.startsWith("[") ? JSON.parse(raw) : raw.split(/[,\s]+/).map(Number);
        return runPacket(words, Number(data.get("budget")), data.get("name").trim());
      }
      case "importForm": {
        const file = data.get("file");
        if (!file?.size || file.size > 8000000) throw Error("Choose a nonempty file up to 8 MB.");
        if (file.name.toLowerCase().endsWith(".pdf")) {
          const encoded = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result).split(",")[1]);
            reader.onerror = () => reject(Error("The PDF could not be read."));
            reader.readAsDataURL(file);
          });
          return commit("import", { file: file.name, pdf: encoded }, null, draft.revision);
        }
        return commit("import", { file: file.name, text: await file.text() }, null, draft.revision);
      }
    }
  }
  async function act(a, id, b) {
    if (a === "case" || a === "nav") {
      navigate(a === "case" ? "case" : id, a === "case" ? id : null);
      return;
    }
    if (a === "continueStudy" && canWrite() && record(id)?.screen) {
      const owner = state.book.ideas.find(r=>r.screen_id===id);
      measurementWorkspace({...record(id).screen, laterFile: owner?.followup_filename});
      return navigate("next");
    }
    if (a === "estimates") return estimatesForm();
    if (a === "partnerStage") {
      partnerStage = Number(id);
      render();
      el("view").querySelector(".stages [aria-pressed=true]")?.focus({ preventScroll: true });
      return;
    }
    if (a === "fillEstimates") {
      const f = el("estimatesForm").elements;
      f.earlierFile.value = f.laterFile.value = "";
      f.earlier.value = exampleEstimates;
      f.later.value = exampleCheck;
      f.label.value = "Example estimates";
      return;
    }
    if (a === "clearEstimates") {
      ownEstimates = null;
      return navigate("partners");
    }
    if (a === "archiveEstimates" && ownEstimates && canWrite() && state.space === "private")
      return commit("import", { file: ownEstimates.label + ".partners.csv", text: ownEstimates.text });
    if (a === "passages") return unfinished();
    if (a === "fromPassage")
      return fromPassage(
        id,
        foundPassages.find((x) => x.id === id),
      );
    if (a === "draftFromSource") return fromPassage(id);
    if (a === "since") return differences();
    if (a === "agenda") return planMeasurements();
    if (a === "agendaMode") {
      agendaDialog(id === "1" ? 1 : 2, id === "joint" ? "joint" : "wide");
      return;
    }
    if (a === "recordPlanned") {
      const m = planned.readings[Number(id)];
      capture("evidence", { measure: [{ need: m.fact, system: m.system }] });
      return;
    }
    if (a === "projection") {
      skySettings.phase = id === "phase";
      render();
      return;
    }
    if (a === "timingSet") {
      skySettings.schedule = id === "schedule";
      render();
      return;
    }
    if (a === "sourceClock") {
      sourceClock();
      return;
    }
    if (a === "clockDiff") {
      const star = state.lab.sky.stars[skySettings.star];
      const light = skySettings.strict
        ? { ...star.light, points: star.good.map((i) => star.light.points[i]) }
        : star.light;
      timingComparison(light, star.orbit, star.schedule.orbit, star.name);
      return;
    }
    if (a === "liveClocks") {
      const v = item(state.id);
      const outcomes = v.timing_outcomes.find((x) => x.planet === record(id).planet).results;
      const first = outcomes[0],
        last = [...outcomes].reverse().find((x) => x.verdict !== first.verdict);
      timingComparison(
        v.idea.photometry,
        record(first.id).orbit,
        record(last.id).orbit,
        record(id).planet + " · " + compact(first.date) + " to " + compact(last.date),
      );
      return;
    }
    if (a === "quality") {
      skySettings.strict = !skySettings.strict;
      render();
      return;
    }
    if (a === "star") {
      skySettings.star = Number(id);
      render();
      window.scrollTo(0, 0);
      return;
    }
    if (a === "anchor") {
      anchorStory();
      return;
    }
    if (a === "chooseOrbit") {
      skySettings.source = id;
      render();
      return;
    }
    if (a === "skyMethod") {
      skyMethod();
      return;
    }
    if (a === "cohort") {
      laterYear = id === "later";
      yearFit = "initial";
      channel = "All sensors";
      shown = 10;
      share = 10;
      render();
      return;
    }
    if (a === "yearSummary") {
      yearSummary();
      return;
    }
    if (a === "order") {
      queueMode = id;
      shown = 10;
      render();
      return;
    }
    if (a === "packetInfo") {
      queueDetails(id);
      return;
    }
    if (a === "showMore") {
      shown += 20;
      render();
      return;
    }
    if (a === "openQueue") {
      queueForm();
      return;
    }
    if (a === "clearQueue") {
      ownQueue = null;
      shown = 10;
      render();
      return;
    }
    if (a === "downloadQueue") {
      const rows = selectedOrder(rankingInputs(), queueMode).slice(
        0,
        Math.ceil((share * rankingInputs().length) / 100),
      );
      return saveFile(
        rows.map((r) => ({ id: r.id, budget: 96, words: r.words, old_minimum: r.old })),
        "selected-packets.json",
      );
    }
    if (a === "compare") {
      compareStory();
      return;
    }
    if (a === "newPair" || a === "finishPair") {
      pairForm(id);
      return;
    }
    if (a === "enable") return commit("enable", { key: id });
    if (a === "exampleRun")
      return state.lab.recovery
        ? runPacket(state.lab.recovery.words, 96, "Shunyi PM2.5")
        : runPacket(state.lab.examples.blocked.words, 96, "Simulated stream");
    if (a === "measurePlan") {
      const q = item(state.id).questions[Number(id)];
      capture("evidence", q);
      return;
    }
    if (a === "applyTarget") {
      const box = $('[data-kind="needs"] .inputs', dialog);
      const m = draft.proposed[Number(id)];
      if (box.children.length >= 10) throw Error("Keep up to ten measurements per group.");
      box.insertAdjacentHTML("beforeend", measureInput("needs", m));
      $('[name="number"]', box.lastElementChild).value = String(m.value);
      b.disabled = true;
      return;
    }
    if (a === "brief") {
      if (state.preview || isHistory()) throw Error("Restore the saved project to export its brief.");
      const brief = await api("brief", null, { id: state.id, through: state.book.revision });
      modal(
        "Project brief",
        `<p>This record includes linked evidence and your observations. It leaves out raw data arrays, unsaved filters and unrelated projects. Review the text before sharing it.</p>
      <pre class="projectbrief">${esc(brief)}</pre><footer>${button("close", "Cancel") + button("saveBrief", "Save Markdown", "", "main")}</footer>`,
      );
      return;
    }
    if (a === "saveBrief") {
      const raw = $(".projectbrief", dialog).textContent;
      await saveFile(raw, "project-brief.md");
      dialog.close();
      return;
    }
    if (a === "export") return saveFile(await api("download"), "second-wind.json");
    if (a === "about") {
      about();
      return;
    }
    if (a === "close") {
      dialog.close();
      return;
    }
    if (a === "lab") {
      state.labKey = id;
      state.localRun = null;
      state.budget = null;
      navigate("lab");
      return;
    }
    if (a === "record" || a === "lead") {
      recordModal(id, a === "lead");
      return;
    }
    if (a === "custom") {
      inputsRun();
      return;
    }
    if (a === "rerun") {
      const e = record(id);
      return runPacket(e.packet.words, e.packet.budget, e.title);
    }
    if (a === "saveRun") {
      const r = state.localRun;
      return commit("archive-trial", {
        words: r.words,
        name: r.name,
        budget: state.budget || r.trial.budget,
      });
    }
    if (a === "remove") {
      const q = state.id,
        space = state.space;
      const res = await api("without", null, { id });
      if (q === state.id && space === state.space) {
        state.preview = res;
        render();
      }
      return;
    }
    if (a === "restore") {
      state.preview = null;
      render();
      return;
    }
    if (a === "through" || a === "now") {
      if (dialog.open) dialog.close();
      state.preview = null;
      state.through = a === "now" || Number(id) === state.latest.head ? null : Number(id);
      await refresh(false);
      return;
    }
    if (a === "import") {
      draft = { revision: state.latest.head };
      form(
        "Import records",
        "importForm",
        `<p>Import a project, notebook export or literature feed. Use a different ID for corrected records.</p><label>File
    <input type="file" name="file" required accept=".json,.jsonl,.ndjson,.xml,.atom,.rss,.md,.txt,.csv,.ris,.pdf"></label><p class="micro">Up to 8 MB. Each file is saved in one transaction. Screening tables and follow-ups stay in the private notebook and are included in backups. A text PDF becomes unreviewed page references. Check the original before using its numbers.</p>`,
        "Import",
      );
      return;
    }
    if (a === "capture") {
      capture(id);
      return;
    }
    if (a === "reviewSource") {
      reviewSource(id);
      return;
    }
    if (a === "associate") {
      draft = { id: newId("review"), target: id, revision: state.latest.head };
      form(
        "Link a useful source",
        "associateForm",
        `<p>${esc(record(id).title)}</p>
      ${select(
        "project",
        "Which project does this help?",
        state.book.ideas.map((r) => [r.idea.id, r.idea.title]),
        state.id,
      )}
      ${field("text", "Why it might transfer", "Name the shared mechanism or test")}
      <p class="micro">This changes local suggestions. It cannot satisfy a measurement.</p>`,
        "Keep link",
      );
      return;
    }
    if (a === "suggest") return suggest();
    if (a === "delete") {
      b.closest(".measure-input").remove();
      return;
    }
    if (a === "measure") {
      const box = b.closest("fieldset");
      if (box.querySelectorAll(".measure-input").length >= 10)
        throw Error("Up to ten measurements are supported per group.");
      $(".inputs", box).insertAdjacentHTML("beforeend", measureInput(id));
      $(".measure-input:last-child input", box).focus();
      return;
    }
    if (["challenge", "withdraw"].includes(a)) {
      justify(id, a);
      return;
    }
    if (["keep", "skip"].includes(a)) {
      return commit("append", {
        events: [
          {
            type: "review",
            id: newId("review"),
            idea: state.id,
            target: id,
            useful: a === "keep",
            date: state.latest.health.today,
          },
        ],
      });
    }
  }
  async function guarded(fn) {
    if (pending) return;
    pending = true;
    try {
      if (el("error")) {
        el("error").textContent = "";
        el("error").className = "";
      }
      await fn();
    } catch (error) {
      notifyError(error);
    } finally {
      pending = false;
    }
  }
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-act]");
    if (!b) return;
    ev.preventDefault();
    guarded(() => act(b.dataset.act, b.dataset.id, b));
  });
  $(".brand").addEventListener("click", (e) => {
    e.preventDefault();
    navigate("notebook");
  });
  el("toggle").addEventListener("click", () => {
    const open = el("menu").classList.toggle("open");
    el("toggle").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guarded(() => submit(ev.target));
  });
  document.addEventListener("change", (ev) => {
    const f = ev.target;
    if (f.id === "partnerCase") {
      partnerStudy = Number(f.value);
      partnerStage = 1;
      render();
      el("partnerCase")?.focus({ preventScroll: true });
      return;
    }
    if (f.id === "yearFit") {
      yearFit = f.value;
      shown = 10;
      queueMode = "interaction";
      render();
      el("yearFit")?.focus({ preventScroll: true });
      return;
    }
    if (f.id === "share" || f.id === "sensor") {
      if (f.id === "share") share = Number(f.value);
      else channel = f.value;
      shown = 10;
      render();
      el(f.id)?.focus({ preventScroll: true });
      return;
    }
    if (f.id === "space")
      guarded(async () => {
        ownQueue = null;
        ownEstimates = null;
        screenDesk?.destroy();
        screenDesk = null;
        state.space = f.value;
        state.latest = null;
        state.through = null;
        state.id = null;
        state.page = "case";
        state.preview = null;
        state.localRun = null;
        state.labKey = "rescue";
        state.budget = null;
        skySettings = { phase: true, strict: false, source: "", star: 7 };
        await refresh();
      });
    if (f.name === "grade" && el("supported")) {
      el("supported").hidden = f.value === "lead";
      for (const x of el("supported").querySelectorAll("input,select,button"))
        x.disabled = f.value === "lead";
    }
    if (f.name === "using" && draft?.kind === "trial") {
      const r = item(state.id),
        p = r.plans[Number(f.value)];
      const end = r.idea.accept?.length
        ? r.idea.accept
        : p.proof.filter((x) => x.owner === state.id).map((x) => x.need);
      $('[data-kind="observed"] .inputs').innerHTML = end.map((m) => measureInput("observed", m)).join("");
    }
    if (f.id === "budget") {
      state.budget = Number(f.value);
      render();
      el("budget")?.focus({ preventScroll: true });
    }
  });
  document.addEventListener("input", (ev) => {
    if (ev.target.id === "budget") el("budgetValue").textContent = ev.target.value + " B";
    if (ev.target.id === "search") {
      let count = 0;
      for (const row of document.querySelectorAll("[data-match]")) {
        row.hidden = !row.dataset.match.includes(lower(ev.target.value.trim()));
        if (!row.hidden) count++;
      }
      el("noResults").hidden = !!count;
    }
  });
  async function poll() {
    if (
      !state.latest ||
      pending ||
      isHistory() ||
      state.preview ||
      dialog.open ||
      document.hidden ||
      el("search")?.value ||
      document.activeElement?.id === "budget"
    )
      return;
    const space = state.space;
    try {
      const s = await api("status");
      if (space !== state.space || dialog.open || pending || !state.latest) return;
      if (el("notice").textContent.startsWith("Connection lost")) el("notice").textContent = "";
      if (
        s.revision !== state.latest.head ||
        s.today !== state.latest.health.today ||
        JSON.stringify(s.errors) !== JSON.stringify(state.latest.health.errors)
      ) {
        await refresh();
        toast("The notebook changed. Check Activity for new evidence.");
      }
    } catch {
      el("notice").textContent = "Connection lost. Your saved records are on this device. Reconnecting…";
    }
  }
  async function start() {
    if (!offline && (await api("status", null, {}, "private")).revision > 0) {
      state.space = "private";
      state.page = "notebook";
    }
    state.lab = await api("examples");
    await refresh();
    if (!offline) setInterval(poll, 4000);
  }
  start().catch((e) => {
    content.innerHTML = empty("Notebook unavailable", e.message);
  });
})();
