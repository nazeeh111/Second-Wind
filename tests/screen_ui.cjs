"use strict";
// DOM interaction with the actual local files. No network, OS dialogs or WebKit needed.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM, VirtualConsole } = require("jsdom");
const { webcrypto } = require("node:crypto");
const { pathToFileURL } = require("node:url");
const root = path.resolve(__dirname, "..");
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function ready(check, label) {
  const end = Date.now() + 25000;
  do {
    if (check()) return;
    await pause(16);
  } while (Date.now() < end);
  throw Error("Timeout on " + label);
}
function capture(doc, name) {
  // Only the authored example is captured. Never serialize a loaded private table.
  if (!process.env.SCREEN_FIXTURE) return;
  const target = path.resolve(process.env.SCREEN_FIXTURE + name + ".html");
  assert.ok(target.startsWith(path.join(root, ".work") + path.sep));
  const body = doc.body.cloneNode(true);
  assert.ok(body.textContent.includes("Worked example") || body.textContent.includes("Review columns"));
  body.querySelectorAll("script,object,embed,link,iframe,dialog").forEach((node) => node.remove());
  for (const e of body.querySelectorAll("img"))
    e.outerHTML = fs.readFileSync(path.join(root, "secondwind/static/mark.svg"), "utf8");
  for (const el of body.querySelectorAll("input,select")) {
    const src = el.id && doc.getElementById(el.id);
    if (src) el.setAttribute("value", src.value);
    if (el.nodeName === "SELECT") el.options[el.selectedIndex].setAttribute("selected", "");
  }
  const styles = ["style.css", "next.css"]
    .map((name) =>
      fs
        .readFileSync(path.join(root, "secondwind/static", name), "utf8")
        .replace(/^@font-face[^\n]+\n/, ""),
    )
    .join("\n");
  fs.writeFileSync(
    target,
    '<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>Second Wind</title><style>' +
      styles +
      "</style></head>" +
      body.outerHTML +
      "</html>",
  );
}
function controls(w) {
  const d = w.document;
  const one = (q) => {
    const el = d.querySelector(q);
    assert.ok(el, q + " absent · " + d.body.textContent.slice(0, 550));
    return el;
  };
  const has = (s) => one(".wind-next").textContent.includes(s);
  const click = async (a) => {
    one('[data-do="' + a + '"]').click();
    await pause(10);
  };
  const push = (q, v, type = "input") => {
    const el = one(q);
    el.value = v;
    el.dispatchEvent(new w.Event(type, { bubbles: true }));
  };
  const send = async () => {
    one('.wind-next [type="submit"]').click();
    await pause(22);
  };
  const when = async (q) => ready(() => d.querySelector(q), q);
  return { d, one, has, click, push, send, when };
}
async function verifyInNotebook(f, bridge) {
  const { d, one, has, click, push, send, when } = controls(f.dom.window);
  if (bridge && one("#space").value !== "private") {
    push("#space", "private", "change");
    await f.settle();
  }
  await f.click("nav", "next");
  await when("#wn-entry");
  assert.ok(has("39 to 49"));
  one('[data-v="50"]').click();
  await ready(() => has("Next, measure B2"), "decision after 50");
  await f.click("nav", "notebook");
  await f.click("nav", "next");
  assert.equal(one("#wn-entry").value, "50");
  if (!bridge) return;
  await click("ask");
  await f.settle();
  assert.ok(bridge.saved.startsWith("id,Laser,panel\nA7,,"));
  await click("new");
  push('[name="source"]', f.dom.window.WindDesk.demo);
  await send();
  push('[name="study"]', "Bench 3");
  await send();
  await when("#wn-entry");
  await click("archive");
  await send();
  await f.settle();
  await when('[data-act="continueStudy"]');
  assert.ok(d.querySelector("#view").textContent.includes("Next reading"));
  await f.click("continueStudy");
  await when("#wn-entry");
  push("#wn-entry", "48");
  await send();
  await when(".wn-formula");
  await click("proof");
  await f.settle();
  assert.equal(JSON.parse(bridge.saved).state, "reopened");
  await click("archive");
  await send();
  await f.settle();
  await when('[data-act="continueStudy"]');
  assert.ok(one("#view").textContent.includes("1/2"));
  const status = JSON.parse(await bridge.postMessage({ url: "/api/state" })).value;
  const study = status.ideas.find((r) => r.idea.title === "Bench 3 · Laser");
  assert.equal(study.status, "passed");
  assert.ok(study.screen_id);
  await f.click("continueStudy");
  await when(".wn-formula");
  assert.ok(has("3 cost units left unspent"));
  await click("follow");
  push(
    "[name=source]",
    "id,group,observed,budget,cost,Camera,Laser\nB8,Warm,50,1,1,54,49\nA3,Cold,10,1,3,7,11\n",
  );
  await send();
  await when('[data-do="saveCheck"]');
  await click("saveCheck");
  await f.settle();
  await when('[data-act="continueStudy"]');
  assert.ok(one("#view").textContent.includes("The unchanged recipe missed a limit"));
  const next = JSON.parse(await bridge.postMessage({ url: "/api/state" })).value;
  const update = next.ideas.find((r) => r.idea.id === study.idea.id);
  assert.equal(update.replications.length, 1);
  assert.equal(update.replications[0].passed, false);
  assert.equal(update.status, "passed");
}
module.exports = verifyInNotebook;
async function standalone() {
  const faults = [],
    vc = new VirtualConsole();
  vc.on("jsdomError", (e) => faults.push(e.message));
  const html = fs.readFileSync(path.join(root, "Start.html"), "utf8");
  const downloads = new Map();
  // Load exactly the local scripts advertised by the checked-in entry point.
  const dom = new JSDOM(html, {
    url: pathToFileURL(path.join(root, "Start.html")).href,
    runScripts: "outside-only",
    virtualConsole: vc,
  });
  const w = dom.window;
  try {
    Object.defineProperty(w, "crypto", { value: webcrypto });
    w.TextEncoder = TextEncoder;
    w.Blob = Blob;
    const blobs = new Map();
    w.URL.revokeObjectURL = (key) => blobs.delete(key);
    let issued = 0;
    w.URL.createObjectURL = (blob) => {
      const key = "blob:receipt-" + issued++;
      blobs.set(key, blob);
      return key;
    };
    w.HTMLAnchorElement.prototype.click = function () {
      downloads.set(this.download, blobs.get(this.href));
    };
    for (const script of w.document.scripts) {
      const src = script.getAttribute("src");
      assert.match(src, /^secondwind\/static\/[a-z]+\.js$/);
      w.eval(fs.readFileSync(path.join(root, src), "utf8"));
    }
    const { d, one, has, click, push, send, when } = controls(w);
    await when("#wn-entry");
    assert.ok(has("39 to 49") && has("Below 29 or above 51"));
    capture(d, "start");
    await click("design");
    await when('[data-do="saveQuote"]');
    assert.ok(has("Lowest possible cost") && has("A7 = 46"));
    capture(d, "cost");
    await click("saveQuote");
    await ready(() => downloads.has("study.proof.json"), "design proof");
    assert.equal(JSON.parse(await downloads.get("study.proof.json").text()).format, "second-wind/design/1");
    downloads.clear();
    await click("sendQuote");
    await ready(() => downloads.has("study.readings.csv"), "send quote");
    assert.match(await downloads.get("study.readings.csv").text(), /A7,,/);
    downloads.clear();
    await click("inspectQuote");
    await when("#wn-entry");
    await click("pair");
    await when("#wn-coord0");
    push("#wn-coord0", "50");
    push("#wn-coord1", "12");
    assert.ok(has("A fixed blend works") && has("11 to 12 on B2"));
    capture(d, "pair");
    push("#wn-coord1", "12.000001");
    assert.ok(has("No blend can pass"));
    assert.ok(has("A7 + B2 ≤ 62"));
    push("#wn-coord1", "15");
    assert.ok(has("Keep B2"));
    await click("pairAsk");
    await ready(() => downloads.has("study.readings.csv"), "paired request");
    assert.match(await downloads.get("study.readings.csv").text(), /B2,,/);
    downloads.clear();
    await click("pairProof");
    await ready(() => downloads.has("study.proof.json"), "map certificate");
    assert.equal(JSON.parse(await downloads.get("study.proof.json").text()).format, "second-wind/region/1");
    downloads.clear();
    await click("cancel");
    await when("#wn-entry");
    assert.equal(one("#wn-entry").value, "");
    await click("ask");
    await ready(() => downloads.has("study.readings.csv") || one("[data-message]").textContent, "request");
    assert.ok(
      downloads.get("study.readings.csv"),
      one("[data-message]").textContent + JSON.stringify([...downloads.keys()]),
    );
    const req = await downloads.get("study.readings.csv").text();
    assert.match(req, /^id,Laser,panel\nA7,,[a-f0-9]{64}\n$/);
    one('[data-v="50"]').click();
    await ready(() => has("Next, measure B2"), "conditional suggestion");
    assert.ok(has("11 to 12"));
    capture(d, "preview");
    await click("csv");
    assert.equal(await downloads.get("study.screen.csv").text(), w.WindDesk.demo);
    await click("proof");
    await ready(() => downloads.has("study.proof.json"), "proof");
    const proofText = await downloads.get("study.proof.json").text();
    assert.equal(JSON.parse(proofText).state, "open");
    await click("verify");
    push("[name=pasted]", proofText);
    await send();
    await ready(() => has("Proof verified"), "offline verification");
    assert.ok(has("39 to 49"));
    push("[name=pasted]", proofText.replace("39000000", "40000000"));
    await send();
    assert.ok(!has("Proof verified") && one("[data-message]").textContent);
    await click("cancel");
    await when("#wn-entry");
    push("#wn-entry", "50");
    await send();
    await when("#wn-entry");
    assert.ok(has("Laser on B2"));
    push("#wn-entry", "12.000001");
    await send();
    await when(".wn-formula");
    assert.ok(has("No blend"));
    await click("undo");
    await when("#wn-entry");
    await click("undo");
    await when("#wn-entry");
    push("#wn-entry", "58");
    await send();
    assert.ok(has("contradicts"));
    assert.ok(has("Laser on A7"));
    await click("reply");
    push("[name=source]", req.replace("A7,,", "A7,48,f"));
    await send();
    assert.ok(has("another set"));
    push("[name=source]", req.replace("A7,,", "A7,48,"));
    await send();
    assert.ok(has("Confirm 1 change"));
    await send();
    await when(".wn-formula");
    assert.ok(has("1/2") && has("3 cost units left unspent"));
    capture(d, "win");
    await click("follow");
    push("[name=source]", w.WindDesk.demo.replace("25..55", "48").replace("11..13", "12"));
    await send();
    assert.ok(has("different IDs"));
    await click("laterDemo");
    await send();
    assert.ok(has("recipe missed") && has("Passed alone · Laser"));
    await click("cancel");
    await when(".wn-formula");
    await click("reply");
    push("[name=source]", req.replace("A7,,", "A7,48,"));
    await send();
    assert.ok(has("already in this study"));
    await click("cancel");
    await when(".wn-formula");
    await click("reset");
    await when("#wn-entry");
    await click("select");
    await when("#wn-entry");
    assert.ok(has("Laser on B2"));
    await click("preferred");
    await when("#wn-entry");
    assert.ok(has("Laser on A7"));
    push("input[type=range]", "100000");
    assert.equal(one("#wn-entry").value, "55");
    await ready(() => has("No blend works"), "right end of scale");
    push("input[type=range]", "0");
    assert.equal(one("#wn-entry").value, "25");
    await click("new");
    await click("sample");
    await send();
    capture(d, "map");
    await click("edit");
    const bad = '<img src=x onerror="alert(1)">';
    const other =
      "Specimen\tBatch\tReadout\tBudget\tThermistor\tProbe\tComments\nP1\tWarm\t50\t1\t54\t25..55\tignored\nP2\tCold\t10\t1\t8\t11..13\tignored\n";
    push("[name=source]", other.replace("Comments", bad.replaceAll('"', "")));
    await send();
    assert.equal(d.querySelectorAll(".wind-next img").length, 0);
    const menu = one('[aria-label="Role of Readout"]');
    menu.value = "observed";
    menu.dispatchEvent(new w.Event("change", { bubbles: true }));
    await send();
    await when("#wn-entry");
    assert.ok(has("Probe on P1") && has("39 to 49"));
    await click("new");
    push("[name=source]", "measured;Meter\n10;14\n20;24");
    await send();
    await send();
    assert.ok(has("case ID column"));
    one("[name=numbered]").checked = true;
    push("[name=flat]", "1");
    push("[name=arrival]", "Meter II");
    await send();
    await when("#wn-entry");
    assert.ok(has("Meter II on Row-1"));
    await click("new");
    const raw =
      "id,observed,reference,Baseline,Incoming\n" +
      Array.from({ length: 32 }, (_, i) => "r" + i + "," + i + "," + (i + 1) + ",7,?").join("\n");
    push("[name=source]", raw);
    await send();
    await send();
    await when("[data-find]");
    assert.ok(has("spans only 0"));
    await click("more");
    assert.ok(has("9–16"));
    push("[data-find]", "r30");
    assert.ok(has("r30"));
    push("[data-find]", "absent");
    assert.ok(has("No matching"));
    assert.deepEqual(faults, []);
    console.log(
      "Column review, previews, undo, exports, replies, unbounded inputs and diagnostics passed.",
    );
  } finally {
    dom.window.close();
  }
}
if (require.main === module)
  standalone().catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
