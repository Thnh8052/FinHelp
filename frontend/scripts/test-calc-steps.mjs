// Needs Node 22.18 or newer: it imports the TypeScript module as it is (type stripping), no build step.
// The steps of a calculation (src/components/chat/calcSteps.ts) are folded in an answer; the formula, the table, the conclusion and every result stay in view.
// No browser, no backend.
//
//   node scripts/test-calc-steps.mjs
import assert from "node:assert/strict";
import { splitSteps } from "../src/components/chat/calcSteps.ts";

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
const END = "\n\nThe ratio is **0.83**.";

check("the formula stays, the steps go, the conclusion stays (English and Vietnamese)", () => {
  const en = splitSteps(`**Calculation:** Ratio = cash flow ÷ current liabilities\n\n- Cash flow = 2,912 [1]\n- Liabilities: 3,527 [5]\n- 2,912 ÷ 3,527 = 0.83${END}`);
  assert.equal(en.before, "**Calculation:** Ratio = cash flow ÷ current liabilities");
  assert.match(en.steps, /^- Cash flow[\s\S]*= 0\.83$/);
  assert.equal(en.after, "The ratio is **0.83**.");
  const vi = splitSteps("Cách tính\nThay đổi = mới − cũ\n- Doanh thu: 8% − 6% = 2 điểm\n\nPepsiCo nâng dự báo thêm **2 điểm**.");
  assert.equal(vi.before, "Cách tính\nThay đổi = mới − cũ");
  assert.equal(vi.steps, "- Doanh thu: 8% − 6% = 2 điểm");
});
check("steps written as lines with an equals sign, and a formula block, are steps too", () => {
  const s = splitSteps(`**Calculation**\n\nRatio = a ÷ b\n\nIncome = 1,439 [1]\nInterest = 594 [1]\n\n$$\n\\frac{1439}{594} = 2.42\n$$\n\nThe ratio is **2.42**.`);
  assert.match(s.steps, /^Income[\s\S]*\$\$$/);
  assert.equal(s.after, "The ratio is **2.42**.");
});
check("one line of formula and then a table: nothing to fold", () => {
  assert.equal(splitSteps(`**Calculation:** Margin = a ÷ b\n\n| A | B |\n|---|---|\n| 1 | 2 |${END}`), null);
  assert.equal(splitSteps(`**Calculation**\n\nMargin = a ÷ b, in USD millions.\n\n| A |\n|---|\n| 1 |${END}`), null);
});
check("a table, a heading, a warning or plain text ends the steps", () => {
  const tail = ["| A |\n|---|\n| 1 |", "## Notes\n- x = 1", "⚠️ x = 1", "Fixed costs are not included."];
  for (const t of tail) assert.equal(splitSteps(`Calculation: r = a ÷ b\n\n- 1 ÷ 2 = 0.83\n\n${t}${END}`).after.startsWith(t), true, t);
});
check("a list that is the answer itself is never folded", () => {
  assert.equal(splitSteps("**Calculation:** share = a ÷ b\n\n- **Boeing**: 2.8%\n- **Lockheed**: 2.5%"), null);
});
check("a result said nowhere else stays in view", () => {
  assert.equal(splitSteps("Low capital use: **5.1%**.\n\n**Calculation:**\n- 1 ÷ 2 = **5.1%**\n- 3 ÷ 4 = **19.8%**\n\nThe business is asset light."), null);
  assert.ok(splitSteps("Low capital use: **5.1%**.\n\n**Calculation:**\n- 1 ÷ 2 = **5.1%**\n\nThe business is asset light."));
});
check("the last result counts too, bold or not; the same figure rounded is enough", () => {
  assert.equal(splitSteps("Calculation: r = a ÷ b\n\n- 1 ÷ 2 = 71.6%\n\nThe gain is shown **in millions**."), null);
  assert.ok(splitSteps("Calculation: r = a ÷ b\n\n- 7,616 ÷ 9,542 = 0.7982\n\nThe ratio is **0.80**."));
  assert.equal(splitSteps("Calculation: r = a ÷ b\n\n- 1 ÷ 2 = 71.6%\n\nIt was 2 in **71** cases."), null);
});
check("every result of the steps is in view or used by a later step", () => {
  assert.equal(splitSteps("Calculation: share = segment ÷ total\n\n- Express: 3 ÷ 6 = 49.5%\n- Ground: 2 ÷ 6 = 32.3%\n\nGround has the smaller share, **32.3%**."), null);
  assert.ok(splitSteps("Calculation: turnover = cost ÷ average\n\n- Average = (8 + 6) ÷ 2 = 7,110.5 million\n- Turnover = 24,576 ÷ 7,110.5 = 3.46\n\nThe turnover is **3.46**."));
});
check("a list is folded whole or not at all", () => {
  assert.equal(splitSteps("**Calculation:** growth = (b − a) ÷ a\n\n- Cards, 2022: 76.7\n- Cards, 2021: 71.4\n- Growth: **7.4 %**\n\n**Yes.** Retention stayed high."), null);
});
check("steps with nothing after them are folded only while the answer is being written", () => {
  const text = "Calculation: r = a ÷ b\n\n- 1 ÷ 2 = 0.5";
  assert.equal(splitSteps(text), null);
  assert.equal(splitSteps(text, true).steps, "- 1 ÷ 2 = 0.5");
});
check("while the answer is being written the fold does not come and go, and no step shows outside it", () => {
  const text = "**Calculation:** Capital = assets − liabilities\n\n- Assets: 57,517 [4]\n- Liabilities: 45,101 [4]\n- 57,517 − 45,101 = **$12,416 million**\n\nYes. Capital was **$12,416 million**.";
  const from = text.indexOf("- Assets") + 1;
  for (let n = from; n <= text.length; n++) {
    const s = splitSteps(text.slice(0, n), true);
    assert.ok(s, `no fold after "${text.slice(n - 12, n)}"`);
    if (n < text.indexOf("Yes.")) assert.equal(s.after, "", `outside the fold: ${s.after}`);
  }
});
check("no calculation, or the word inside a sentence: the answer is left alone", () => {
  for (const t of ["", "Revenue was **5** [1].", "The calculation = 1 + 1 is easy.\n\n- a = 1\n\nEnd **1**."]) assert.equal(splitSteps(t), null, t);
});
check("no word of the answer is lost", () => {
  const text = `Two dates differ.\n\n**Calculation:** r = a ÷ b\n\n- 1 ÷ 2 = 0.83\n\n${END.trim()}`;
  const s = splitSteps(text);
  assert.equal([s.before, s.steps, s.after].join("\n\n"), text);
});

console.log(failed ? `\n${failed} FAILED` : "\nall passed");
process.exit(failed ? 1 : 0);
