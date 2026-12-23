/** Bold markers a model left broken: a second ** opening while the first is still open ("**A was 603.86, compared with **570.52** in FY2017.**") made
 * whole sentences bold and showed stray stars (2 of 368 answers read on 23/12). The outer pair goes, the inner one stays: it marks the figure.
 * Works paragraph by paragraph, and cell by cell in a table; a power ("1.05**3") and $$ formulas are left alone. */
function repairPiece(text: string): string {
  const drop: number[] = [];
  let open = -1;
  for (const m of text.matchAll(/\*\*/g)) {
    const before = text[m.index - 1] ?? " ";
    const after = text[m.index + 2] ?? " ";
    if (/\w/.test(before) && /\w/.test(after)) continue; // 1.05**3
    const opens = /[\s(“"']/.test(before) && !/[\s.,;:!?)”]/.test(after);
    if (!opens && open >= 0 && !/\s/.test(before)) open = -1; // closes the open one
    else if (/\s/.test(after)) drop.push(m.index); // closes nothing
    else {
      if (open >= 0) drop.push(open);
      open = m.index;
    }
  }
  if (open >= 0) drop.push(open);
  return drop.sort((a, b) => b - a).reduce((s, i) => s.slice(0, i) + s.slice(i + 2), text);
}

export function repairBold(text: string): string {
  if (!text.includes("**")) return text;
  return text
    .split(/(\$\$[\s\S]*?\$\$|\n\s*\n|\n(?=\s*(?:\||[-*+]\s|\d+\.\s))|(?<=\|)\n)/)
    .map((part) => (part.startsWith("$$") ? part : /^\s*\|/.test(part) ? part.split("|").map(repairPiece).join("|") : repairPiece(part)))
    .join("");
}
