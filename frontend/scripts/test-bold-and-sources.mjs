// Broken bold is repaired and only the excerpts an answer cites are listed as its sources: node scripts/test-bold-and-sources.mjs
import assert from "node:assert/strict";

import { repairBold } from "../src/components/chat/boldText.ts";
import { byDocument, shownSources } from "../src/utils/citationNumbers.ts";

// an opening ** while a bold is open: the outer pair goes, the figure inside keeps its bold
assert.equal(repairBold("**A was the highest, at 603.86, compared with **570.52** in FY2017. It cannot be named.**"),
  "A was the highest, at 603.86, compared with **570.52** in FY2017. It cannot be named.");
assert.equal(repairBold("**In 2018 it invested 1,586, of which **$1,477 million** (**93.1%** of the total) was capital."),
  "In 2018 it invested 1,586, of which **$1,477 million** (**93.1%** of the total) was capital.");
// right bold stays as it is, in text, lists and table cells
for (const ok of ["Costco: **3.12%** and **Walmart** 5.59%.", "- **Yes.** It rose by **38,432 (146.3%)**.", "| **Total** | **1,250.5** [1] |", "no bold", "**Whole line.**", 'its **"strong start"** and more', 'is **"—"** for 2022, **"x"**.'])
  assert.equal(repairBold(ok), ok);
// each table cell on its own; a power is no bold; formulas are left alone
assert.equal(repairBold("| **Total | 5 | **6** |"), "| Total | 5 | **6** |");
assert.equal(repairBold("(1.05**3 - 1)"), "(1.05**3 - 1)");
assert.equal(repairBold("$$\na ** b\n$$"), "$$\na ** b\n$$");
// a bold that runs over a line break inside one paragraph is right
assert.equal(repairBold("**one\ntwo** three"), "**one\ntwo** three");

const cite = (document_id, page, cited) => ({ citation_id: `${document_id}${page}`, document_id, page, ...(cited === undefined ? {} : { cited }) });
const index = (list) => list.map((x) => x.index);
// the server's own flag decides
assert.deepEqual(index(shownSources("5 [1]", [cite("a", 1, true), cite("a", 2, false)])), [1]);
// without the flag (parts of a split question, old messages) the text decides
assert.deepEqual(index(shownSources("5 [2]", [cite("a", 1), cite("a", 2), cite("b", 3)])), [2]);
// a text that cites nothing keeps the list as it was
assert.deepEqual(index(shownSources("summary", [cite("a", 1), cite("b", 2)])), [1, 2]);

// one line per report, reports and pages in the order of their shown numbers
const numbering = new Map([[1, 2], [2, 1], [3, 3]]);
const groups = byDocument(shownSources("[2] [1] [3]", [cite("a", 9), cite("b", 4), cite("b", 7)]), numbering);
assert.deepEqual(groups.map((g) => [g.documentId, index(g.sources)]), [["b", [2, 3]], ["a", [1]]]);
console.log("bold and sources: ok");
