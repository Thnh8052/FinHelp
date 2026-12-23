// Faults that stop a visitor on any page (interface check 22/12): a sign-up page that could not scroll, answer lists without their bullets and numbers,
// and a page that went blank on a display error or while it loaded. The component is bundled with the esbuild that comes with Vite. No browser, no backend.
//
//   node scripts/test-page-basics.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { build } from "esbuild";

let failed = 0;
const check = async (name, fn) => {
  try {
    await fn();
    console.log("PASS ", name);
  } catch (e) {
    failed++;
    console.log("FAIL ", name, "\n      ", e.message.split("\n")[0]);
  }
};
const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
/** The declarations of the first rule whose selector list holds exactly this selector. */
const rule = (css, selector) => {
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (m[1].split(",").some((s) => s.trim() === selector)) return m[2];
  }
  return "";
};

await check("the sign-in, sign-up and reset pages scroll on their own (html and body do not)", () => {
  const r = rule(read("features/auth/auth-pages.css"), ".auth-page-wrapper");
  assert.match(r, /(^|[\s;])height:\s*100%/, "needs a fixed height to scroll inside");
  assert.match(r, /overflow-y:\s*auto/);
  assert.doesNotMatch(r, /align-items:\s*center/, "centring this way hides the top of a card taller than the window");
});

await check("an answer's lists show bullets and numbers (Tailwind's reset removes them)", () => {
  const css = read("components/chat/chat.css");
  const ownRule = (sel, value) => assert.ok([...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].some((m) => m[1].trim() === sel && new RegExp(`list-style(-type)?:\\s*${value}`).test(m[2])), `${sel} needs list-style ${value}`);
  ownRule(".markdown-unordered-list", "disc");
  ownRule(".markdown-ordered-list", "decimal");
});

await check("no page waits as a blank screen", () => {
  const app = read("App.tsx");
  assert.doesNotMatch(app, /fallback=\{null\}/);
  assert.doesNotMatch(app, /return null/);
});

const load = async () => {
  const out = await build({
    stdin: { contents: `export * from "./src/components/common/PageStatus"; export { translations } from "./src/locales"; export { renderToStaticMarkup } from "react-dom/server"; export { createElement } from "react"; export { LanguageProvider } from "./src/context/LanguageContext";`, resolveDir: process.cwd(), loader: "ts" },
    bundle: true, write: false, format: "cjs", platform: "node", jsx: "automatic", loader: { ".css": "empty" }, logLevel: "silent",
  });
  const mod = { exports: {} };
  new Function("module", "exports", "require", out.outputFiles[0].text)(mod, mod.exports, createRequire(import.meta.url));
  return mod.exports;
};

for (const lang of ["en", "vi"]) {
  await check(`a display error shows a message and two ways out, with no technical detail (${lang})`, async () => {
    const m = await load();
    globalThis.window = { ...globalThis };
    globalThis.localStorage = { getItem: () => lang, setItem: () => {} };
    const c = m.translations[lang].common;
    assert.ok(c.pageErrorTitle && c.pageErrorText && c.reloadPage, "the texts are missing");
    const state = m.AppErrorBoundary.getDerivedStateFromError(new Error("TypeError in ChatContainer"));
    const Broken = class extends m.AppErrorBoundary { state = state; };
    const html = m.renderToStaticMarkup(m.createElement(m.LanguageProvider, null, m.createElement(Broken, null, "the page")));
    for (const s of [c.pageErrorTitle, c.pageErrorText, c.reloadPage, c.homePage]) assert.ok(html.includes(s), `"${s}" is not shown`);
    assert.match(html, /role="alert"/);
    assert.doesNotMatch(html, /TypeError|ChatContainer|the page</);
  });
  await check(`loading is announced and visible (${lang})`, async () => {
    const m = await load();
    globalThis.window = { ...globalThis };
    globalThis.localStorage = { getItem: () => lang, setItem: () => {} };
    const html = m.renderToStaticMarkup(m.createElement(m.LanguageProvider, null, m.createElement(m.PageLoading)));
    assert.match(html, /role="status"/);
    assert.ok(html.includes(m.translations[lang].common.loading));
  });
}

await check("the whole app sits inside the error screen", () => {
  assert.match(read("App.tsx"), /<AppErrorBoundary>\s*<AppRoutes \/>\s*<\/AppErrorBoundary>/);
});

process.exit(failed ? 1 : 0);
