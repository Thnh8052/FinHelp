/**
 * The list shown when "@" is typed in the question box: the selected sources not tagged yet, and first "@all", which tags them all
 * (docs/OLD_VER/Version_3/fail_cases.md S4: every tagged source is searched with the question, as the "search all sources" button does).
 * Pure functions, tested by scripts/test-mentions.mjs. Type-only syntax, so node can run this file as it is.
 */
import type { MentionOption } from "../../types/chat";

export const ALL = "@all";

export function mentionMatches(query: string, options: MentionOption[], tagged: string[], allLabel: string): MentionOption[] {
  const q = query.toLowerCase();
  const left = options.filter((o) => !tagged.includes(o.document_id));
  const named = left.filter((o) => o.label.toLowerCase().includes(q));
  return left.length > 1 && "all".startsWith(q) ? [{ document_id: ALL, label: `all — ${allLabel}` }, ...named] : named;
}

/** The tags after one row of the list is picked. */
export function picked(tagged: string[], id: string, options: MentionOption[]): string[] {
  const add = id === ALL ? options.map((o) => o.document_id) : [id];
  return [...tagged, ...add.filter((d) => !tagged.includes(d))];
}
