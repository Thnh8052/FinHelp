import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import { CitationItem } from "../../types/chat";
import { citedFigures } from "../notebook/locateExcerpt";
import { cellTone, isLongHeader, isLongText, isNumericCell } from "./cellTone";
import { normalizeMath } from "./mathText";
import { repairBold } from "./boldText";
import { splitSteps } from "./calcSteps";
import { useLanguage } from "../../context/LanguageContext";
import { renumber } from "../../utils/citationNumbers";
import { CheckIcon, CopyIcon } from "../common/Icons";

// A single $ stays plain text: answers are full of amounts such as "$1,234 and $5,678", which must never be read as a formula.
const REMARK_PLUGINS = [remarkGfm, [remarkMath, { singleDollarTextMath: false }]] as React.ComponentProps<typeof ReactMarkdown>["remarkPlugins"];
const REHYPE_PLUGINS = [[rehypeKatex, { strict: "ignore" }]] as React.ComponentProps<typeof ReactMarkdown>["rehypePlugins"];

// A table header: title, an optional unit in brackets, then citations: "Prior fiscal year (USD million) [2][5]"
const HEADER_TEXT = /^(.*?)\s*(\([^)]*\))?\s*((?:\[\d+\]\s*)*)$/;

interface MarkdownRendererProps {
  content: string;
  citations?: CitationItem[];
  onSelectCitation?: (citation: CitationItem) => void;
  /** The number each [n] of the text is shown with (utils/citationNumbers); without it the text's own numbers are shown. */
  numbering?: Map<number, number>;
  /** Fold the steps of a calculation (calcSteps.ts); the admin pages show the answer whole. */
  foldSteps?: boolean;
  /** The answer is still arriving. */
  writing?: boolean;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({
  content,
  citations = [],
  onSelectCitation,
  numbering,
  foldSteps = false,
  writing = false,
}) => {
  const { t } = useLanguage();
  const [stepsCopied, setStepsCopied] = useState(false);
  // Helper to render text with clickable citation badges [n]
  const renderTextWithCitations = (text: string) => {
    if (!text || typeof text !== "string") return text;

    const parts: React.ReactNode[] = [];
    const citeRegex = /\[(\d+)\]/g;
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = citeRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.substring(lastIndex, match.index));
      }

      const citeNum = parseInt(match[1], 10);
      const targetCitation = citations[citeNum - 1];

      parts.push(
        <button
          key={`cite-${match.index}-${citeNum}`}
          type="button"
          className="inline-citation-pill"
          title={
            targetCitation
              ? t.workspace.citationOpen.replace("{page}", String(targetCitation.page))
              : t.workspace.citationUnknown.replace("{n}", String(citeNum))
          }
          onClick={(e) => {
            e.stopPropagation();
            if (targetCitation && onSelectCitation) {
              onSelectCitation({ ...targetCitation, figures: citedFigures(content, citeNum) });
            }
          }}
        >
          {numbering?.get(citeNum) ?? citeNum}
        </button>
      );

      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < text.length) {
      parts.push(text.substring(lastIndex));
    }

    return parts.length > 0 ? parts : text;
  };

  // Process children of inline elements to replace [n] text nodes with citation pills
  const processChildren = (children: React.ReactNode): React.ReactNode => {
    return React.Children.map(children, (child) => {
      if (typeof child === "string") {
        return renderTextWithCitations(child);
      }
      return child;
    });
  };

  // A header "Prior fiscal year (USD million) [2][5]" is shown as the title with its citations, and the unit on a small line below,
  // so a long header does not break into four lines of capitals with the citation badges stacked
  const renderHeader = (children: React.ReactNode): React.ReactNode => {
    const parts = React.Children.toArray(children);
    if (!parts.every((p) => typeof p === "string")) return processChildren(children);
    const m = HEADER_TEXT.exec((parts as string[]).join("").trim());
    if (!m || !m[1]) return processChildren(children);
    return (
      <>
        <span className="th-title">{m[1]}</span>
        {m[3] && processChildren(m[3].trim())}
        {m[2] && <span className="th-unit">{m[2]}</span>}
      </>
    );
  };

  // Helper to extract plain text string from React children for content classification
  const getPlainText = (node: React.ReactNode): string => {
    if (!node) return "";
    if (typeof node === "string" || typeof node === "number") return String(node);
    if (Array.isArray(node)) return node.map(getPlainText).join("");
    if (React.isValidElement(node) && (node.props as { children?: React.ReactNode })?.children) {
      return getPlainText((node.props as { children?: React.ReactNode }).children);
    }
    return "";
  };

  // Preprocess: ensure Markdown tables have blank lines before and after so remark-gfm parses them reliably
  const normalizeMarkdown = (raw: string): string => {
    if (!raw) return "";
    let normalized = repairBold(normalizeMath(raw)).replace(/([^\n|])\n(\|[^\n]+\|)/g, "$1\n\n$2");
    normalized = normalized.replace(/(\|[^\n]+\|)\n([^\n|])/g, "$1\n\n$2");
    return normalized;
  };

  const draw = (text: string) => (
      <ReactMarkdown
        remarkPlugins={REMARK_PLUGINS}
        rehypePlugins={REHYPE_PLUGINS}
        // An answer is built from uploaded files: text hidden in a PDF must never make the browser load an outside image or offer an outside link
        disallowedElements={["img"]}
        components={{
          a: ({ children }) => <>{children}</>,
          table: ({ children }) => (
            <div className="table-responsive-container">
              <table className="financial-markdown-table">{children}</table>
            </div>
          ),
          thead: ({ children }) => <thead className="financial-thead">{children}</thead>,
          tbody: ({ children }) => <tbody className="financial-tbody">{children}</tbody>,
          tr: ({ children }) => <tr className="financial-tr">{children}</tr>,
          th: ({ children, style }) => (
            <th className={isLongHeader(HEADER_TEXT.exec(getPlainText(children).trim())?.[1] ?? "") ? "financial-th th-long" : "financial-th"} style={style}>
              {renderHeader(children)}
            </th>
          ),
          td: ({ children, style }) => {
            const plainText = getPlainText(children).trim();
            const tone = cellTone(plainText);

            let cellClass = "financial-td";
            if (isNumericCell(plainText)) cellClass += " cell-num"; // figures stay on one line with their citation; names and sentences wrap
            if (isLongText(plainText)) cellClass += " cell-long";
            if (tone) cellClass += tone === "empty" ? " cell-empty" : ` delta-${tone}`; // only a signed figure is coloured (cellTone.ts)

            return (
              <td className={cellClass} style={style}>
                {processChildren(children)}
              </td>
            );
          },
          strong: ({ children }) => (
            <strong className="markdown-highlight-bold">{processChildren(children)}</strong>
          ),
          p: ({ children }) => {
            const rawText = getPlainText(children).trim();
            // Special styling if paragraph is a verification note: ⚠️
            if (rawText.startsWith("⚠️")) {
              return (
                <div className="markdown-callout-warning">
                  {processChildren(children)}
                </div>
              );
            }
            // Footnote / table note styling: starts with *Note:, Note:, *Ghi chú:, Ghi chú:
            if (
              rawText.startsWith("*Note:") ||
              rawText.startsWith("Note:") ||
              rawText.startsWith("*Ghi chú:") ||
              rawText.startsWith("Ghi chú:") ||
              rawText.startsWith("*Lưu ý:")
            ) {
              return (
                <p className="markdown-table-footnote">
                  {processChildren(children)}
                </p>
              );
            }
            return <p className="markdown-paragraph">{processChildren(children)}</p>;
          },
          ul: ({ children }) => <ul className="markdown-unordered-list">{children}</ul>,
          ol: ({ children }) => <ol className="markdown-ordered-list">{children}</ol>,
          li: ({ children }) => (
            <li className="markdown-list-item">{processChildren(children)}</li>
          ),
          code: ({ children, className }) => {
            return <code className={`markdown-inline-code ${className || ""}`}>{children}</code>;
          },
          blockquote: ({ children }) => (
            <blockquote className="markdown-blockquote">{children}</blockquote>
          ),
        }}
      >
        {normalizeMarkdown(text)}
      </ReactMarkdown>
  );

  const split = foldSteps ? splitSteps(content, writing) : null;
  if (!split) return <div className="markdown-prose">{draw(content)}</div>;

  const copySteps = () => {
    void navigator.clipboard.writeText(numbering ? renumber(split.steps, numbering) : split.steps);
    setStepsCopied(true);
    setTimeout(() => setStepsCopied(false), 2000);
  };
  return (
    <div className="markdown-prose">
      {draw(split.before)}
      <details className="calc-steps">
        <summary>
          {t.workspace.calcSteps}
          <span className="calc-steps-sources">{renderTextWithCitations([...new Set(split.steps.match(/\[\d+\]/g))].join(""))}</span>
        </summary>
        <div className="calc-steps-body">
          {draw(split.steps)}
          <button type="button" className="chat-action-btn" onClick={copySteps}>
            {stepsCopied ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
            <span>{stepsCopied ? t.common.copied : t.workspace.calcStepsCopy}</span>
          </button>
        </div>
      </details>
      {draw(split.after)}
    </div>
  );
};

