/** The numbers an answer's citations are shown with. The model writes [n] with n the position of the excerpt it was sent, so an answer that uses two
 * of nine excerpts says [1] and [5] and its source list jumped from 1 to 5 (production check 20/11). Here they are shown as 1, 2, 3 in the order
 * the text meets them; the excerpt behind each number, and the figures looked up for the PDF, still use the original number. */
const CITE = /\[(\d+)\]/g;

/** original number -> shown number: every [n] of the text in order of first appearance, then the cited excerpts the text never names (so each card has
 * a number, and no two excerpts share one). */
export function displayNumbers(content: string, cited: number[]): Map<number, number> {
  const numbers = new Map<number, number>();
  const add = (n: number) => {
    if (!numbers.has(n)) numbers.set(n, numbers.size + 1);
  };
  for (const m of content.matchAll(CITE)) add(parseInt(m[1], 10));
  for (const n of cited) add(n);
  return numbers;
}

/** The text with every [n] rewritten to its shown number (one pass, so 1 -> 2 is never read again as 2 -> 3). */
export function renumber(content: string, numbers: Map<number, number>): string {
  return content.replace(CITE, (all, n: string) => {
    const shown = numbers.get(parseInt(n, 10));
    return shown === undefined ? all : `[${shown}]`;
  });
}

interface Source {
  document_id: string;
  cited?: boolean | null;
}

/** The excerpts listed under an answer, each with its [n] in the text: the ones the server marks as cited. Where it sends no mark (the parts of a split
 * question, an answer about the previous sources) the text decides; a text that cites nothing keeps the whole list. */
export function shownSources<T extends Source>(content: string, citations: T[]): { cite: T; index: number }[] {
  const all = citations.map((cite, i) => ({ cite, index: i + 1 }));
  const inText = new Set([...content.matchAll(CITE)].map((m) => parseInt(m[1], 10)));
  const cites = all.some(({ index }) => inText.has(index));
  return all.filter(({ cite, index }) => cite.cited ?? (!cites || inText.has(index)));
}

/** The same sources, one group per report, reports and pages in the order of their shown numbers. */
export function byDocument<T extends Source>(sources: { cite: T; index: number }[], numbering: Map<number, number>) {
  const shown = (index: number) => numbering.get(index) ?? index;
  const groups = new Map<string, { cite: T; index: number }[]>();
  for (const s of [...sources].sort((a, b) => shown(a.index) - shown(b.index))) groups.set(s.cite.document_id, [...(groups.get(s.cite.document_id) ?? []), s]);
  return [...groups].map(([documentId, list]) => ({ documentId, sources: list }));
}
