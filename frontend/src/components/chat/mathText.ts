// The ways an answer writes a formula, brought to the one the page draws ($$...$$). Tested by scripts/test-math-text.mjs.
const LOOKS_LIKE_MATH = /\\[a-zA-Z]|[=^]/;
/** A formula that ends in "\$" keeps a space before the closing $$: three signs in a row would close nothing. */
const inlineMath = (body: string) => {
  const formula = body.trim();
  return `$$${formula}${formula.endsWith("$") ? " " : ""}$$`;
};
const blockMath = (body: string) => `\n\n$$\n${body.trim()}\n$$\n\n`;

/** An unescaped % starts a comment in LaTeX: the sign and all that follows it would vanish from the formula. Code is left as it is. */
const escapePercent = (text: string): string =>
  text.replace(/```[\s\S]*?```|`[^`\n]*`|\$\$[\s\S]+?\$\$/g, (part) => (part.startsWith("`") ? part : part.replace(/(?<!\\)%/g, "\\%")));

/** Bring the other ways of writing a formula to $$...$$; `\[1\]` and plain amounts have no LaTeX command or operator and are left alone.
 * Between single $ signs, "\$" is an amount inside the formula, not its end. */
export const normalizeMath = (text: string): string =>
  escapePercent(
    text
      .replace(/\\\[([\s\S]+?)\\\]/g, (all, body: string) => (LOOKS_LIKE_MATH.test(body) ? blockMath(body) : all))
      .replace(/\\\(([\s\S]+?)\\\)/g, (all, body: string) => (LOOKS_LIKE_MATH.test(body) ? inlineMath(body) : all))
      .replace(/(?<![$\w\\])\$(?!\$)(?=(?:\\\$|[^$\n])*?\\[a-zA-Z])((?:\\[^\n]|[^$\n\\])+)\$(?!\$)/g, (_all, body: string) => inlineMath(body)),
  );
