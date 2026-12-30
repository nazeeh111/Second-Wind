"use strict";
// Exercise the generated replay on the exact archived table. Supply --all
// after building every case. The reports below never contain predictions.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM, VirtualConsole } = require("jsdom");
const ROOT = path.resolve(__dirname, "..");
const folder = process.env.SCREEN_REPLAY || path.join(ROOT, ".work", "arrival");
const expected = JSON.parse(fs.readFileSync(path.join(ROOT, "results", "precision.json"))).cases;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
async function run(number) {
  const entry = expected[number - 1];
  const html = fs.readFileSync(path.join(folder, "replay-" + number, "Open replay.html"), "utf8");
  const errors = [],
    vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(e.message));
  const dom = new JSDOM(html, { runScripts: "dangerously", virtualConsole: vc });
  const w = dom.window,
    d = w.document;
  const find = (q) => d.querySelector(q),
    has = (x) => find("#measurement").textContent.includes(x);
  const wait = async (pred) => {
    const end = Date.now() + 60000;
    do {
      assert.deepEqual(errors, []);
      if (pred()) return;
      await pause(15);
    } while (Date.now() < end);
    throw Error("Timeout on replay " + number + " · " + d.querySelector("h1")?.textContent);
  };
  const click = async (name) => {
    const key = '[data-do="' + name + '"]';
    await wait(() => find(key));
    find(key).click();
    await pause(10);
  };
  try {
    await wait(() => find("#wn-entry"));
    assert.equal(d.querySelectorAll("script[src],link[rel=stylesheet]").length, 0);
    assert.ok(has(entry.case));
    await click("design");
    await wait(() => find('[data-do="saveQuote"]'));
    assert.ok(has("2 cost units") && entry.ids.every(has));
    await click("cancel");
    await click("replayMap");
    await wait(() => find("#wn-coord0"));
    const results = w.WindScreen.split(w.ARCHIVED_SCREEN.answers).slice(1);
    for (const [i, [key, x]] of results.entries()) {
      assert.equal(key, entry.ids[i]);
      const f = find("#wn-coord" + i);
      f.value = x;
      f.dispatchEvent(new w.Event("input", { bubbles: true }));
    }
    assert.ok(has("A fixed blend works"));
    await click("cancel");
    await click("reveal");
    await wait(() => has("still leaves the question open"));
    assert.ok(has(entry.ids[1]));
    await click("reveal");
    await wait(() => find(".wn-answer"));
    assert.ok(has("meets every limit"));
    await click("otherIds");
    await wait(() => has("Shares unchanged"));
    assert.equal(has("missed on new cases"), !entry.other_pass.frozen);
    assert.ok(has(entry.other_rows.toLocaleString("en-US") + " different IDs"));
    assert.equal(
      find(".wind-next tbody tr:nth-child(2) td:last-child").textContent,
      entry.other_pass.frozen ? "Pass" : "Miss",
    );
    await click("cancel");
    await click("restart");
    await wait(() => find("#wn-entry"));
    assert.ok(has("Can two readings"));
    assert.deepEqual(errors, []);
    console.log("Verified replay", number, "and", entry.other_rows, "disjoint IDs.");
  } finally {
    w.close();
  }
}
(async () => {
  for (const k of process.argv.includes("--all") ? [1, 2, 3, 4, 5, 6, 7, 8] : [2]) await run(k);
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
