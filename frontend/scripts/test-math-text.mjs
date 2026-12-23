// Needs Node 22.18 or newer: it imports the TypeScript module as it is (type stripping), no build step.
// Formulas in an answer (src/components/chat/mathText.ts), drawn by the same libraries as the page: amounts in dollars and percentages inside a
// formula must be shown, never raw LaTeX and never a number without its "%". No browser, no backend.
//
//   node scripts/test-math-text.mjs
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { normalizeMath } from "../src/components/chat/mathText.ts";

let failed = 0;
const check = (name, fn) => {
  try {
    fn();
    console.log("PASS ", name);
  } catch (e) {
    failed++;
    console.log("FAIL ", name, "\n      ", e.message.split("\n").slice(0, 4).join(" "));
  }
};
/** What the reader sees: the text of the page, the formulas as drawn (KaTeX's own source copy left out). */
const shown = (text) => {
  const html = renderToStaticMarkup(createElement(ReactMarkdown, { remarkPlugins: [remarkGfm, [remarkMath, { singleDollarTextMath: false }]], rehypePlugins: [[rehypeKatex, { strict: "ignore" }]], children: normalizeMath(text) }));
  return { formulas: html.split('class="katex"').length - 1, error: html.includes("katex-error"),
    text: html.replace(/<span class="katex-mathml">[\s\S]*?<\/math><\/span>/g, "").replace(/<[^>]+>/g, "").replace(/[\u200b\s]+/g, " ").trim() };
};

check("a percentage inside a formula keeps its sign, escaped or not, and what follows it", () => {
  for (const text of ["\\(\\frac{10}{200} = 5% + 1\\)", "\\(\\frac{10}{200} = 5\\% + 1\\)", "$$\\frac{10}{200} = 5% + 1$$", "\\[\\frac{10}{200} = 5% + 1\\]", "$\\frac{10}{200} = 5% + 1$"]) {
    const s = shown(text);
    assert.equal(s.formulas, 1, text);
    assert.match(s.text, /5%\+?/, text);
    assert.match(s.text, /1$/, `${text} -> ${s.text}`);
  }
});
check("an amount in dollars inside a formula is drawn, not left as LaTeX", () => {
  for (const text of ["$\\frac{\\$1,250.5}{\\$100} = 12.5$", "\\(\\frac{\\$1,250.5}{\\$100} = 12.5\\)", "$\\text{Total} = 5 \\times \\$20 = \\$100\\$$"]) {
    const s = shown(text);
    assert.equal(s.formulas, 1, text);
    assert.equal(s.error, false, text);
    assert.doesNotMatch(s.text, /\\/, s.text);
    assert.match(s.text, /\$/, s.text);
  }
});
check("amounts and percentages outside a formula are plain text, untouched", () => {
  for (const text of ["Revenue rose from $1,234 to $5,678, up 12% [1].", "It cost \\$5 and then 10%.", "| A | $5 |\n|---|---|\n| 12% | $6 |"]) assert.equal(normalizeMath(text), text);
  assert.equal(shown("Revenue rose from $1,234 to $5,678, up 12% [1].").formulas, 0);
});
check("code is not a formula", () => assert.equal(normalizeMath("`$$5% x$$`"), "`$$5% x$$`"));

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
