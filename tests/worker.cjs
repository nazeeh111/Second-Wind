"use strict";
// Execute the exact worker source from the browser bundle in a real thread.
// The adapter supplies only browser messaging and a local blob lookup.
const { Worker } = require("node:worker_threads");
const { once } = require("node:events");
const fs = require("node:fs"),
  path = require("node:path");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const E = require("../secondwind/static/early.js");
const workerFile = path.resolve(__dirname, "../secondwind/static/early.js");
const s = fs.readFileSync(workerFile, "utf8");
const values = new Map();
const api = vm.createContext({
  URL: {
    createObjectURL: (v) => {
      values.set("local", v);
      return "local";
    },
    revokeObjectURL: (k) => values.delete(k),
  },
  Blob,
  Worker: class Capture {
    constructor(k) {
      this.payload = values.get(k);
    }
  },
});
vm.runInContext(s, api);
async function run() {
  const src = await api.WindScreen.background().payload.text();
  assert.equal(values.size, 0);
  const wrapper =
    "const {parentPort}=require('node:worker_threads');globalThis.postMessage=t=>parentPort.postMessage(t);parentPort.on('message',data=>onmessage({data}));\n";
  const worker = new Worker(wrapper + src, { eval: true });
  const trial = E.parse(
    "id,group,observed,budget,cost,Camera,Laser\nA7,Warm,50,1,1,54,25..55\nB2,Cold,10,1,3,8,11..13\n",
  );
  const large = E.parse(
    "id,observed,budget,Old,New\n" +
      Array.from({ length: 20000 }, (_, i) => "r" + i + "," + i + ",0," + (i + 1) + ",?").join("\n"),
  );
  try {
    let serial = 0;
    for (const [table, index] of [
      [trial, null],
      [trial, 1],
      [trial, [0, 1]],
      [trial, "design"],
      [trial, [1, 1]],
      [large, null],
    ]) {
      const id = ++serial;
      const receive = once(worker, "message");
      worker.postMessage({ id, table, index });
      const [msg] = await receive;
      assert.equal(msg.id, id);
      if (String(index) === "1,1") {
        assert.match(msg.error, /different/);
        continue;
      }
      assert.equal(msg.error, undefined);
      if (table === large) {
        assert.equal(msg.result.state, "open");
        assert.equal(msg.result.order.length, 20000);
        assert.equal(msg.result.effort.pass.count, 20000);
        assert.equal(msg.result.q.guaranteed.kind, "unbounded");
      } else {
        assert.deepEqual(
          msg.result,
          index === "design"
            ? E.design(table)
            : Array.isArray(index)
              ? E.region(table, index)
              : E.analyze(table, index),
        );
      }
    }
    console.log("The isolated worker matched all routes and returned a 20,000-case plan.");
  } finally {
    await worker.terminate();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
