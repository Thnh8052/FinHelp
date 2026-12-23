// Keyboard and screen reader use of the workspace (interface check 22/12): the three dialogs keep the Tab key inside and give the focus back, a closed
// side panel is out of the Tab order, the question box has a name. No browser, no backend: this reads the sources; the behaviour itself is the browser's.
//
//   node scripts/test-keyboard.mjs
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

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
const read = (p) => (existsSync(new URL(p, src)) ? readFileSync(new URL(p, src), "utf8").replace(/\/\*[\s\S]*?\*\//g, "") : "");
const body = (css, selector) => css.split(`\n${selector} {`)[1]?.split("}")[0] ?? "";

check("one shared dialog, opened as a real modal and closed before it leaves the page (that is what gives the focus back)", () => {
  const dialog = read("components/common/Dialog.tsx");
  assert.match(dialog, /<dialog/);
  assert.match(dialog, /\.showModal\(\)/);
  assert.match(dialog, /return \(\) => \w+\.close\(\)/);
});

for (const file of ["components/auth/AuthModal.tsx", "components/auth/ChangePasswordDialog.tsx", "components/notebook/CatalogForm.tsx"])
  check(`${file.split("/").pop()} uses it`, () => {
    const code = read(file);
    assert.match(code, /<Dialog /);
    assert.doesNotMatch(code, /role="dialog"|aria-modal|"Escape"/, "the browser already does this for a real modal");
  });

check("the admin menu of a small screen is a real modal too, and it closes when the screen gets wide enough for the fixed menu", () => {
  const code = read("features/admin/AdminLayout.tsx");
  assert.match(code, /<Modal /);
  assert.doesNotMatch(code, /role="dialog"|aria-modal/);
  assert.match(code, /matchMedia\("\(min-width: 1024px\)"\)/, "hidden while open, a modal would leave the whole page dead");
});

check("the dialog is laid out only while open: shown before showModal(), a field would take the focus and the opener would be forgotten", () => {
  const css = read("components/auth/auth.css");
  assert.doesNotMatch(body(css, ".modal-backdrop"), /display:/);
  assert.match(body(css, ".modal-backdrop[open]"), /display: flex/);
});

check("a closed side panel is out of the Tab order, and only after it has slid away", () => {
  const css = read("components/layout/layout.css");
  for (const pane of [".split-sources-pane", ".split-pdf-pane"]) {
    assert.match(body(css, `${pane}.closed`), /visibility: hidden/, pane);
    assert.match(body(css, pane), /visibility 0\.24s/, pane);
  }
});

check("the question box has a name in both languages: a placeholder is not one", () => {
  assert.match(read("components/chat/ChatContainer.tsx"), /<textarea[^]*?aria-label=\{t\.workspace\.questionLabel\}[^]*?\/>/);
  for (const lang of ["en", "vi"]) assert.match(read(`locales/${lang}.ts`), /questionLabel: "/, lang);
});

check("a dialog closes on a click that starts and ends outside it: text selected with the mouse and let go outside keeps it open", () => {
  const dialog = read("components/common/Dialog.tsx");
  assert.match(dialog, /onPointerDown=\{\(e\) => \(pressedOutside\.current = e\.target === e\.currentTarget\)\}/);
  assert.match(dialog, /onClick=\{\(e\) => pressedOutside\.current && e\.target === e\.currentTarget && onClose\(\)\}/);
});

check("a chat of the list opens with the keyboard: its name is a button, and the open one is said to be the current one", () => {
  const list = read("components/chat/ChatHistoryList.tsx");
  assert.match(list, /<button\s+type="button"\s+className="history-card-title"/);
  assert.match(list, /aria-current=\{isActive \? "page" : undefined\}/);
  assert.match(body(read("components/chat/history.css"), ".history-card-title:focus-visible"), /outline/);
});

if (failed) {
  console.error(`\n${failed} FAILED`);
  process.exit(1);
}
