// Faults the new look brought in (interface check 22/12): text shrunk by the 14px root size, empty secret fields that look filled in, Vietnamese headings
// set so tight that the accents touch, a start title that differs between the two languages, a start panel out of line with the question box.
// No browser, no backend.
//
//   node scripts/test-type-and-forms.mjs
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
const files = readdirSync(src, { recursive: true }).map((f) => f.replaceAll("\\", "/"));
const rules = (css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1].trim(), body: m[2] }));
const px = (body, prop) => Number(new RegExp(`(?:^|[\\s;])${prop}:\\s*([0-9.]+)px`).exec(body)?.[1]);

check("Tailwind's small text sizes are set in px: at the 14px root, text-xs came out at 10.5px", () => {
  const theme = rules(read("index.css")).find((r) => r.selectors.endsWith("@theme inline")).body;
  assert.ok(px(theme, "--text-xs") >= 12, "--text-xs must be 12px or more");
  assert.ok(px(theme, "--text-sm") > px(theme, "--text-xs"), "--text-sm must stay larger than --text-xs");
});

check("an empty password or code field looks empty", () => {
  for (const f of files.filter((f) => f.endsWith(".tsx"))) {
    assert.doesNotMatch(read(f), /placeholder\s*=\s*\{?["'](•+|\d+)["']/, f);
  }
});

check("every tight heading is loosened in Vietnamese", () => {
  const loose = rules(read("index.css")).filter((r) => r.selectors.includes('[lang="vi"]'));
  for (const f of files.filter((f) => f.endsWith(".css"))) {
    for (const r of rules(read(f))) {
      const em = Number(/letter-spacing:\s*(-[0-9.]+)em/.exec(r.body)?.[1]);
      if (!(em <= -0.02) || r.selectors.includes('[lang="vi"]') || r.selectors === ".history-brand-home") continue; // that one is the name FinHelp
      const vi = loose.find((l) => new RegExp(`\\${r.selectors}(?![\\w-])`).test(l.selectors));
      assert.ok(vi, `${r.selectors} (${f}) has no Vietnamese spacing`);
      assert.ok(Number(/letter-spacing:\s*(-?[0-9.]+)em/.exec(vi.body)[1]) > em, `${r.selectors} is not looser`);
    }
  }
});

check("the start title says the same thing in both languages", () => {
  const title = (lang) => /\bstart: \{[\s\S]*?\btitle: "([^"]+)"/.exec(read(`locales/${lang}.ts`))[1];
  assert.equal(title("en"), "Start analyzing from your financial reports.");
  assert.equal(title("vi"), "Bắt đầu phân tích từ báo cáo tài chính của bạn.");
});

check("the start panel is as wide as the question box and the messages", () => {
  const width = (f, sel) => px(rules(read(f)).find((r) => r.selectors === sel).body, "max-width");
  const box = width("components/chat/chat.css", ".chat-input-column");
  assert.equal(width("components/chat/start.css", ".start-screen"), box);
  assert.equal(width("components/chat/chat.css", ".chat-messages-column"), box);
});

process.exit(failed ? 1 : 0);
