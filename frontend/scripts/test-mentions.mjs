// Needs Node 22.18 or newer: it imports the TypeScript module as it is (type stripping), no build step.
// The list shown when "@" is typed in the question box (src/components/chat/mentions.ts): the selected sources, and first a row "@all" that tags them all
// (docs/OLD_VER/Version_3/fail_cases.md S4). No browser, no backend.
//
//   node scripts/test-mentions.mjs
import assert from "node:assert/strict";
import { ALL, mentionMatches, picked } from "../src/components/chat/mentions.ts";

let failed = 0;
const check = (name, fn) => {
  try {
    fn();
    console.log("PASS ", name);
  } catch (e) {
    failed++;
    console.log("FAIL ", name, "\n      ", e.message.split("\n")[0]);
  }
};

const opts = [{ document_id: "d1", label: "3M FY2022" }, { document_id: "d2", label: "Apple FY2023" }, { document_id: "d3", label: "Amazon FY2023" }];
const ids = (list) => list.map((o) => o.document_id);
const allLabel = "all selected sources";

check("a bare @ lists @all first, then every source", () => {
  assert.deepEqual(ids(mentionMatches("", opts, [], allLabel)), [ALL, "d1", "d2", "d3"]);
});
check("@a: @all and the sources whose name has the letters", () => {
  assert.deepEqual(ids(mentionMatches("a", opts, [], allLabel)), [ALL, "d2", "d3"]);
});
check("@al and @ALL still offer @all", () => {
  assert.equal(mentionMatches("al", opts, [], allLabel)[0].document_id, ALL);
  assert.equal(mentionMatches("ALL", opts, [], allLabel)[0].document_id, ALL);
});
check("@apple: no @all, only Apple", () => {
  assert.deepEqual(ids(mentionMatches("apple", opts, [], allLabel)), ["d2"]);
});
check("one source selected: no @all (it would tag the same one)", () => {
  assert.deepEqual(ids(mentionMatches("", opts.slice(0, 1), [], allLabel)), ["d1"]);
});
check("every source already tagged: no @all and nothing else", () => {
  assert.deepEqual(mentionMatches("", opts, ["d1", "d2", "d3"], allLabel), []);
});
check("some tagged: @all still offered while two or more remain, tagged ones not listed", () => {
  assert.deepEqual(ids(mentionMatches("", opts, ["d1"], allLabel)), [ALL, "d2", "d3"]);
});
check("@all row shows the label it is given", () => {
  assert.equal(mentionMatches("", opts, [], allLabel)[0].label, "all — all selected sources");
});
check("picking @all tags every source, in their order, keeping those already tagged once", () => {
  assert.deepEqual(picked(["d2"], ALL, opts), ["d2", "d1", "d3"]);
});
check("picking one source adds it", () => {
  assert.deepEqual(picked(["d2"], "d3", opts), ["d2", "d3"]);
});

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
