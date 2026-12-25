// Runs the page's own code for saved marks against a fake browser store.
import assert from "node:assert";
import {readFileSync} from "node:fs";

const page = readFileSync(new URL("template.html", import.meta.url), "utf8");
const code = page.slice(page.indexOf("const isObj"), page.indexOf("const qty"));
assert(code.includes("function load()") && code.includes("function replaceMarks"));

function open(store) {
  const localStorage = {getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; }};
  return new Function("localStorage", "alert", "setTimeout", "KEY",
    code + "; return {get me() { return me; }, set me(x) { me = x; }, save, clean, replaceMarks, canUndo, kept};")(localStorage, () => {}, () => {}, "k");
}

// Marks from any earlier version load unchanged, also for cards the app no longer lists.
let app = open({k: '{"own":{"5":2,"999":1},"wish":{"6":1},"track":{"7":1.5}}'});
assert.deepEqual(app.me, {own: {5: 2, 999: 1}, wish: {6: 1}, track: {7: 1.5}, top: {}});
assert.deepEqual(open({}).me.own, {});

// Damaged marks are set aside before anything can overwrite them.
for (const bad of ['{"own":{"5":2', "5", '{"own":null}', "[]"]) {
  const store = {k: bad};
  open(store).save();
  assert.equal(store["k-damaged"], bad);
}

// Two wrong backups in a row: undo still goes back to the real marks.
app = open({k: '{"own":{"5":2}}'});
app.replaceMarks(app.clean({own: {1: 1}}));
app.replaceMarks(app.clean({own: {2: 1}}));
assert.equal(app.canUndo(), true);
assert.deepEqual(JSON.parse(app.kept("-before-load")).own, {5: 2});
app.me.own[3] = 1;  // a new mark ends the undo
assert.equal(app.canUndo(), false);

console.log("marks: OK");
