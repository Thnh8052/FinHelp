// One look everywhere (interface check 22/12): no label in capitals, no typewriter font outside code, report names that use the free room, figures written
// the English way in both languages, small text that can be read on every surface. No browser, no backend.
//
//   node scripts/test-consistency.mjs
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";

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
const src = new URL("../src/", import.meta.url);
const read = (p) => readFileSync(new URL(p, src), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const css = readdirSync(src, { recursive: true }).map((f) => f.replaceAll("\\", "/")).filter((f) => f.endsWith(".css"));
const rules = (text) => [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selector: m[1].trim(), body: m[2] }));
const body = (file, selector) => rules(read(file)).filter((r) => r.selector === selector).map((r) => r.body).join(";");

check("no label is put in capitals, by the styles or in the text (a table heading kept a company name in capitals)", () => {
  for (const file of css) for (const r of rules(read(file))) assert.doesNotMatch(r.body, /text-transform: *uppercase/, `${file} ${r.selector}`);
  for (const lang of ["en", "vi"])
    for (const [, key, text] of read(`locales/${lang}.ts`).matchAll(/(role\w+|notSignedIn): "([^"]+)"/g)) assert.notEqual(text, text.toUpperCase(), `${lang} ${key}`);
});

check("the typewriter font is for code only", () => {
  const code = [".mono", ".markdown-inline-code"];
  for (const file of css)
    for (const r of rules(read(file))) if (/font-family: *var\(--font-mono/.test(r.body)) assert.ok(code.includes(r.selector), `${file} ${r.selector}`);
  assert.doesNotMatch(read("features/admin/OverviewPage.tsx"), /font-mono/, "the ms figures of the overview");
});

check("the report names take the free room of the bar, and +N is never cut", () => {
  assert.match(body("components/chat/chat.css", ".chat-header-sources"), /flex: 1/);
  assert.doesNotMatch(body("components/chat/chat.css", ".chat-sources-tags") + body("components/chat/chat.css", ".chat-source-tag"), /max-width/);
  assert.match(body("components/chat/chat.css", ".chat-source-tag.is-more"), /flex: none/);
  assert.match(read("components/chat/ChatContainer.tsx"), /className="chat-source-tag is-more"/);
});

check("figures are written the English way in Vietnamese too", () => {
  assert.equal(/\d,\d+ ?%/.exec(read("locales/vi.ts"))?.[0], undefined, "a decimal comma in vi.ts");
  const format = /export function useFormat\(\) \{[^]*?\n\}/.exec(read("features/admin/ui.tsx"))[0];
  for (const kind of ["number", "compact", "usd", "seconds"])
    assert.match(new RegExp(`\\n    ${kind}: .*`).exec(format)[0], /(toLocaleString|NumberFormat)\(NUMBERS/, kind);
  assert.match(read("features/admin/ui.tsx"), /const NUMBERS = "en-US"/);
});

check("the menu names the section it goes to", () => assert.match(read("locales/vi.ts"), /\n    trust: "Độ tin cậy"/));

// --- contrast (WCAG: 4.5 to 1 for text of this size) ---
const theme = (name) =>
  Object.fromEntries([...rules(read("index.css")).find((r) => r.selector.endsWith(`[data-theme="${name}"]`)).body.matchAll(/(--[a-z-]+): *([^;]+);/g)].map((m) => [m[1], m[2]]));
const rgba = (c) => (c[0] === "#" ? [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)).concat(1) : c.match(/[\d.]+/g).map(Number));
const over = (top, alpha, under) => [0, 1, 2].map((i) => top[i] * alpha + under[i] * (1 - alpha));
const light = (c) => [0.2126, 0.7152, 0.0722].reduce((sum, k, i) => sum + k * ((c[i] / 255 + 0.055) / 1.055) ** 2.4, 0);
const contrast = (a, b) => (Math.max(light(a), light(b)) + 0.05) / (Math.min(light(a), light(b)) + 0.05);
const token = (value) => /var\((--[a-z-]+)\)/.exec(value)[1];
const prop = (text, name) => new RegExp(`(?:^|[\\s;])${name}: *([^;]+)`).exec(text)[1];

for (const name of ["dark", "light"])
  check(`small text reads on every surface, ${name}`, () => {
    const t = theme(name);
    const at = (token_) => rgba(t[token_]);
    const ok = (label, text, under) => assert.ok(contrast(text, under) >= 4.5, `${label}: ${contrast(text, under).toFixed(2)}`);
    for (const surface of ["--bg-app", "--bg-sidebar", "--bg-card", "--bg-card-hover", "--bg-input", "--bg-elevated", "--bg-sunken"])
      ok(`--text-dim on ${surface}`, at("--text-dim"), at(surface));
    const kbd = body("components/chat/history.css", ".history-search kbd");
    ok("Ctrl K", at(token(prop(kbd, "color"))), over(at("--side-strong"), 0.12, at("--side-bg"))); // 4 % of the field under 8 % of the key
    const tag = body("components/notebook/notebook.css", ".doc-card-tag");
    const fill = at(token(prop(tag, "background-color")));
    ok("the 10-K tag", at(token(prop(tag, "color"))), over(fill, fill[3], at("--bg-elevated")));
    const cost = body("components/chat/chat.css", ".chat-answer-btn.is-prominent .chat-answer-cost");
    ok("the cost in the highlighted button", at(token(prop(cost, "color"))), over(at("--accent-primary"), 0.16, at("--bg-app")));
  });

if (failed) {
  console.error(`\n${failed} FAILED`);
  process.exit(1);
}
