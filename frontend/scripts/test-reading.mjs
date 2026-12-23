// Reading comfort and wording (plan of 22/12, last phase): the size and the line length of an answer, one font request, no blue headline, plain words.
// No browser, no backend.
//
//   node scripts/test-reading.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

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
const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rules = (css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1].split(",").map((s) => s.trim()), body: m[2] }));
const body = (css, selector) => rules(css).filter((r) => r.selectors.includes(selector)).map((r) => r.body).join(";");

check("the text of an answer is 15px and stops near 80 characters; a table keeps the whole width; the admin pages keep their size", () => {
  const css = read("src/components/chat/chat.css");
  const inAnswer = ".chat-message-bubble.assistant ";
  for (const part of [".markdown-prose", ".markdown-list-item"]) assert.match(body(css, inAnswer + part), /font-size: 15px/, part);
  for (const part of [".markdown-paragraph", ".markdown-unordered-list", ".markdown-ordered-list"]) assert.match(body(css, inAnswer + part), /max-width: \d+px/, part);
  assert.doesNotMatch(body(css, ".table-responsive-container") + body(css, inAnswer + ".table-responsive-container"), /max-width/);
  assert.match(body(css, ".markdown-prose"), /font-size: 13\.5px/, "the shared size, used by the admin pages");
});

check("the fonts are asked for once, and only the two in use", () => {
  const html = read("index.html");
  assert.doesNotMatch(read("src/index.css"), /@import url/);
  assert.equal(html.match(/fonts\.googleapis\.com\/css2/g).length, 1);
  assert.deepEqual([...html.matchAll(/family=([\w+]+)/g)].map((m) => m[1]), ["Inter", "Plus+Jakarta+Sans"]);
});

check("the headline is one colour, and the sample source is marked in yellow like a real one", () => {
  assert.doesNotMatch(read("src/features/landing/landing-sections.css") + read("src/features/landing/LandingPage.tsx"), /lp-hero-accent/);
  const mark = body(read("src/features/landing/landing-sections.css"), ".lp-pv-row.mark");
  assert.match(mark, /--highlight-ink/);
  assert.doesNotMatch(mark, /--accent/);
});

check("on a phone the features heading does not touch the line under it", () => {
  assert.match(read("src/features/landing/landing-sections.css"), /@media[^{]*\{(?:[^{}]*\{[^{}]*\})*?\s*\.lp-cap-head \.lp-sub \{[^}]*margin-top: 10px/);
});

check("English says \"report\", not \"filing\" (Form 10-K filings is the real name)", () => {
  const left = [...read("src/locales/en.ts").matchAll(/^\s*(\w+): "([^"]*)"/gm)].filter(([, , text]) => /filing/i.test(text.replace("Form 10-K filings", "")));
  assert.deepEqual(left.map((m) => m[1]), []);
});

check("the reports drawer uses no technical word", () => {
  for (const lang of ["en", "vi"]) assert.doesNotMatch(/securityNote: "([^"]*)"/.exec(read(`src/locales/${lang}.ts`))[1], /sandbox/i, lang);
});

check("both languages have the same landing lines, none left empty", () => {
  const lines = (lang) => [.../\n  landing: \{([^]*?)\n  \},/.exec(read(`src/locales/${lang}.ts`))[1].matchAll(/^\s*(\w+): "([^"]*)"/gm)];
  assert.deepEqual(lines("en").map((m) => m[1]), lines("vi").map((m) => m[1]));
  for (const [, key, text] of [...lines("en"), ...lines("vi")]) assert.ok(text.trim(), key);
});

if (failed) {
  console.error(`\n${failed} FAILED`);
  process.exit(1);
}
