import React from "react";
import { useLanguage } from "../../context/LanguageContext";
import { CitationItem } from "../../types/chat";
import "./chat.css";

interface SourceCardProps {
  /** File name of the cited report (unknown once the report is removed from the chat). */
  fileName?: string;
  /** The excerpts cited from it: `index` is the [n] of the answer's text, `shown` the number the reader sees. */
  sources: { cite: CitationItem; index: number; shown: number }[];
  onOpen: (citation: CitationItem, index: number) => void;
}

/** One cited report under an answer, on one line: its name, then a small button per cited page that opens the page in the source preview. */
export const SourceCard: React.FC<SourceCardProps> = ({ fileName, sources, onOpen }) => {
  const { t } = useLanguage();
  // one reason per page, the strongest first (plan 24/11, channel B; an unread picture owner 24/11); pages with the same reason share its line
  const reason = (c: CitationItem) =>
    c.may_be_misread ? t.workspace.misreadNote
    : c.picture_unread ? t.workspace.pictureNote
    : c.read_from_image ? t.workspace.imageNote
    : c.from_figure ? t.workspace.figureNote
    : "";
  const notes = [...new Set(sources.map(({ cite }) => reason(cite)).filter(Boolean))];
  return (
    <div className="source-card">
      {fileName && <span className="source-card-file" title={fileName}>{fileName}</span>}
      {sources.map(({ cite, index, shown }) => (
        <button
          key={index}
          type="button"
          onClick={() => onOpen(cite, index)}
          title={t.workspace.citationTitle.replace("{n}", String(shown)).replace("{page}", String(cite.page))}
          className="source-card-page"
        >
          <b>{shown}</b>
          {t.workspace.pageLabel} {cite.page}
        </button>
      ))}
      {notes.map((note) => (
        <small key={note} className="source-card-note">
          {sources.filter(({ cite }) => reason(cite) === note).map(({ shown }) => `[${shown}]`).join(" ")} {note}
        </small>
      ))}
    </div>
  );
};
