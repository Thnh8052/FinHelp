// The steps of a calculation, found in the text of an answer so the page can fold them. Tested by scripts/test-calc-steps.mjs.
const LABEL = /^(?:#+\s*)?\**\s*(?:calculations?|cách tính)\s*(?:\([^)\n]*\))?\s*(?:\**\s*[:：]\s*\**|\**\s*$)\s*/i;
const LIST_ITEM = /^\s*(?:[-*•]|\d+[.)])(?:\s|$)/;
const WORKED = /[=≈]/;
/** Bold is a result only right after its equals sign (its closing stars may still be on the way); bold anywhere else is the answer speaking. */
const boldOutsideResult = (line: string) => /\*\*/.test(line.replace(/([=≈]\s*)\*\*[^*]*(?:\*\*|\*?$)/g, "$1"));
const isStep = (line: string) => (LIST_ITEM.test(line) || (WORKED.test(line) && !/^\s*(?:[|#]|⚠)/.test(line))) && !boldOutsideResult(line);

const NUMBER = /\d[\d,]*(?:\.\d+)?/g;
const numbers = (text: string) => text.match(NUMBER) ?? [];
const plain = (n: string) => n.replace(/,/g, "");
/** The figure, or the same figure rounded: 0.7982 is said by 0.80. A whole number is no rounding of a decimal: 71 says nothing about 71.6. */
const saidBy = (n: string, view: string[]) =>
  view.some((v) => {
    const decimals = plain(v).split(".")[1]?.length ?? 0;
    return plain(v) === plain(n) || (decimals > 0 && Number(plain(n)).toFixed(decimals) === plain(v));
  });

export interface SplitAnswer {
  /** Up to the label and its formula. */
  before: string;
  steps: string;
  after: string;
}

/** null when there is nothing to fold. `writing`: the answer is still arriving, so its conclusion may not be there yet. */
export function splitSteps(text: string, writing = false): SplitAnswer | null {
  const lines = text.split("\n");
  const label = lines.findIndex((l) => LABEL.test(l));
  if (label < 0) return null;
  const next = (from: number) => {
    let i = from;
    while (i < lines.length && !lines[i].trim()) i++;
    return i;
  };
  let start = next(label + 1);
  // A label alone on its line: the formula is the line below it
  if (!lines[label].replace(LABEL, "").trim() && start < lines.length && !LIST_ITEM.test(lines[start])) start = next(start + 1);
  let end = start;
  for (let i = start; i < lines.length; i = next(end)) {
    if (lines[i].trim() === "$$") {
      const close = lines.indexOf("$$", i + 1);
      if (close < 0 && !writing) break;
      end = close < 0 ? lines.length : close + 1;
    } else if (isStep(lines[i])) end = i + 1;
    else {
      if (LIST_ITEM.test(lines[i]) && i === end) while (end > start && LIST_ITEM.test(lines[end - 1])) end--; // a list is folded whole or not at all
      break;
    }
  }
  if (end === start) return null;
  const part = (from: number, to: number) => lines.slice(from, to).join("\n").trim();
  const split = { before: part(0, start), steps: part(start, end), after: part(end, lines.length) };
  if (!split.after && !writing) return null;
  // A result that the visible text does not say, and no later step uses, stays in view
  const inView = numbers(`${split.before}\n${split.after}`);
  const rows = split.steps.split("\n");
  const results = rows.map((row) => [...row.split(WORKED).slice(-1).filter((r) => r !== row).flatMap((r) => numbers(r).slice(0, 1)), ...[...row.matchAll(/\*\*([^*]+)\*\*/g)].flatMap((m) => numbers(m[1]))]);
  return writing || results.every((found, i) => found.every((n) => saidBy(n, inView) || saidBy(n, numbers(rows.slice(i + 1).join("\n"))))) ? split : null;
}
