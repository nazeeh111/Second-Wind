// Run the actual shipped JavaScript against the offline reader and the Python desktop bridge.
// jsdom supplies the DOM in a process with no web server. Native file / window panels are excluded.
const { JSDOM, VirtualConsole } = require("jsdom");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { spawn } = require("node:child_process");
const { createInterface } = require("node:readline");
const { once } = require("node:events");
const ROOT = path.resolve(__dirname, "..");
const workspace = path.join(ROOT, ".work");
fs.mkdirSync(workspace, { recursive: true });
const scratch = fs.mkdtempSync(path.join(workspace, "interface-"));
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(condition, label, ms = 25000) {
  const end = Date.now() + ms;
  do {
    if (condition()) return;
    await delay(20);
  } while (Date.now() < end);
  throw Error("Timed out on " + label);
}
function cleanScratch(root) {
  for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
    const name = path.join(root, entry.name);
    if (entry.isDirectory()) cleanScratch(name);
    else fs.unlinkSync(name);
  }
  try {
    fs.rmdirSync(root);
  } catch (e) {
    if (!["EPERM", "EACCES", "ENOTEMPTY"].includes(e.code)) throw e;
  }
}
function backend() {
  const process_ = spawn("python3", ["-B", "-u", "-m", "secondwind.desktop", scratch], {
    cwd: ROOT,
    stdio: ["pipe", "pipe", "inherit"],
  });
  const waits = [];
  createInterface({ input: process_.stdout }).on("line", (line) => waits.shift()?.(line));
  let requests = 0;
  return {
    process_,
    async postMessage(m) {
      requests++;
      if (m.url === "save") {
        this.saved = m.text;
        return "saved";
      }
      return new Promise((resolve) => {
        waits.push(resolve);
        process_.stdin.write(JSON.stringify(m) + "\n");
      });
    },
    busy() {
      return waits.length > 0;
    },
    calls() {
      return requests;
    },
    async stop() {
      process_.stdin.end();
      await once(process_, "exit");
    },
  };
}
async function fixture(bridge) {
  const html = bridge
    ? JSON.parse(await bridge.postMessage({ url: "document" })).value
    : fs.readFileSync(path.join(ROOT, "Second Wind.html"), "utf8");
  const errors = [];
  const console_ = new VirtualConsole();
  console_.on("jsdomError", (error) => errors.push(error.message));
  const dom = new JSDOM(html, {
    runScripts: "dangerously",
    url: "about:blank",
    virtualConsole: console_,
    beforeParse(w) {
      if (bridge) w.webkit = { messageHandlers: { secondwind: bridge } };
      w.scrollTo = () => {};
      w.HTMLDialogElement.prototype.showModal = function () {
        this.open = true;
      };
      w.HTMLDialogElement.prototype.close = function () {
        this.open = false;
      };
    },
  });
  const w = dom.window,
    d = w.document;
  const one = (q) => {
    const e = d.querySelector(q);
    assert.ok(
      e,
      q + " missing on " + d.querySelector("h1")?.textContent + " " + d.querySelector("#notice").textContent,
    );
    return e;
  };
  const has = (s) => one("#view").textContent.includes(s);
  const act = (a, id) => '[data-act="' + a + '"]' + (id !== undefined ? '[data-id="' + id + '"]' : "");
  const settle = async () => {
    await delay(5);
    await until(() => !bridge?.busy(), "app reply");
    await delay(10);
    const message = d.querySelector("dialog[open] #error")?.textContent;
    if (message) throw Error(message);
    assert.deepEqual(errors, []);
  };
  const click = async (a, id, root = "") => {
    one(root + " " + act(a, id)).click();
    await settle();
  };
  const set = (q, value, event = "change") => {
    const e = one(q);
    e.value = String(value);
    e.dispatchEvent(new w.Event(event, { bubbles: true }));
    return e;
  };
  const enter = (name, value, root = "#dialog") => set(root + ' [name="' + name + '"]', value);
  const submit = async () => {
    one('dialog[open] [type="submit"]').click();
    await settle();
  };
  await until(() => d.body.dataset.ready, "ready");
  function publicScreen(suffix = "") {
    if (!process.env.WRITE_FIXTURE || bridge) return;
    const samplePath = path.resolve(process.env.WRITE_FIXTURE + suffix);
    if (!samplePath.startsWith(workspace + path.sep)) throw Error("Keep the public fixture in .work");
    const copy = d.body.cloneNode(true);
    for (const el of [...copy.querySelectorAll("script,dialog,iframe,link,form,object,embed")]) el.remove();
    for (const e of copy.querySelectorAll("[href],[src]")) {
      e.removeAttribute("href");
      if (e.hasAttribute("src")) e.replaceWith(d.createTextNode("≈"));
    }
    const style = fs
      .readFileSync(path.join(ROOT, "secondwind/static/style.css"), "utf8")
      .replace(/^@font-face[^\n]+\n/, "");
    fs.writeFileSync(
      samplePath,
      "<!doctype html><meta charset=utf-8><style>" + style + "</style>" + copy.outerHTML,
    );
  }
  publicScreen();
  return { dom, w, d, one, has, act, settle, click, set, enter, submit, publicScreen };
}
async function checkReader(f, desktop) {
  const { one, click, has, enter, submit, set, settle } = f;
  assert.ok(has("Measure stars with gamma-ray telescopes"));
  await click("remove", "veritas-readout");
  assert.ok(has("Partly supported") && has("A previous result no longer has all its support"));
  await click("restore");
  await click("nav", "pairs");
  assert.ok(has("Both required") && has("16 B better"));
  await click("nav", "priority");
  assert.ok(has("76 of 80") && has("1 of 80"));
  await click("cohort", "later");
  assert.ok(has("80 of 90") && has("29 of 90"));
  set("#yearFit", "by_interaction");
  await settle();
  assert.ok(has("89 of 90") && has("22 of 90"));
  await click("yearSummary");
  assert.ok(one("dialog").textContent.includes("It then found 86 cases"));
  await click("close");
  await click("nav", "lab");
  assert.ok(has("The first combination fits"));
  await click("lab", "blocked");
  assert.ok(has("No tested pair fits"));
  await click("nav", "notebook");
  await click("agenda");
  assert.ok(one("dialog").textContent.includes("3 projects · 2 readings"));
  await click("close");
  await click("case", "solar", "#nav");
  assert.ok(has("power retention") || has("Power retention"));
  if (!desktop) return;
  set("#space", "private");
  await settle();
  await click("nav", "lab");
  await click("exampleRun");
  assert.ok(has("No tested pair fits"));
  await click("saveRun");
  assert.ok(has("Test failed"));
  await click("nav", "lab");
  await click("enable", "positions");
  await click("enable", "scale");

  const finish = Date.now() + 65000;
  let status;
  do {
    const view = JSON.parse(await desktop.postMessage({ url: "/api/state" })).value;
    status = view.ideas.find((r) => r.idea.packet)?.status;
    if (status === "passed") break;
    await delay(300);
  } while (Date.now() < finish);
  assert.equal(status, "passed");
  await click("nav", "notebook");
  await click("capture", "idea");
  enter("title", "A receiver lost phase");
  enter("field", "Astronomy");
  enter("observation", "The timing jitter across receivers exceeded 1 ms.");
  await submit();
  assert.ok(has("A receiver lost phase"));
}
(async () => {
  for (const local of [false, true]) {
    const bridge = local ? backend() : null;
    let view;
    try {
      view = await fixture(bridge);
      await checkReader(view, bridge);
      await require("./estimates.cjs")(view, bridge);
      await require("./screen_ui.cjs")(view, bridge);
      console.log(local ? "Desktop bridge passed" : "Standalone notebook passed");
    } catch (error) {
      console.error(view?.one("#view")?.textContent.slice(0, 310));
      throw error;
    } finally {
      view?.dom.window.close();
      if (bridge) await bridge.stop();
    }
  }
})()
  .finally(() => cleanScratch(scratch))
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
