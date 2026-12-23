import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, FileText, MessageSquare, Search, ShieldCheck, User } from "lucide-react";
import { useLanguage } from "../../context/LanguageContext";
import { Notebook } from "../../types/notebook";
import { CheckIcon, CloseIcon, PencilIcon, PlusIcon, TrashIcon } from "../common/Icons";
import { FinHelpLogo } from "../common/FinHelpLogo";
import "./chat.css";
import "./history.css";

interface ChatHistoryListProps {
  notebooks: Notebook[];
  activeNotebookId: string | null;
  onSelectNotebook: (notebookId: string) => void;
  onNewChat: () => void;
  onRenameNotebook: (notebookId: string, title: string) => Promise<boolean>;
  onDeleteNotebook: (notebookId: string) => void;
  onNavigateHome?: () => void;
  /** "Document library" toggles the Sources drawer (where the uploaded reports are managed). */
  onOpenLibrary: () => void;
  onCloseLibrary?: () => void;
  isSourcesOpen?: boolean;
  onOpenAuth: () => void;
  isGuest?: boolean;
}

/**
 * The sidebar: brand, new analysis, search, menu, the chats (each notebook is one chat) and, for a guest, the sign-in card.
 */
export const ChatHistoryList: React.FC<ChatHistoryListProps> = ({
  notebooks,
  activeNotebookId,
  onSelectNotebook,
  onNewChat,
  onRenameNotebook,
  onDeleteNotebook,
  onNavigateHome,
  onOpenLibrary,
  onCloseLibrary,
  isSourcesOpen = false,
  onOpenAuth,
  isGuest = false,
}) => {
  const { t } = useLanguage();
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const cancelled = useRef(false);  // Escape unmounts the input, which some browsers report as a blur: that must not save
  const searchRef = useRef<HTMLInputElement>(null);
  const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/i.test(navigator.userAgent);

  // Ctrl/Cmd+K jumps to the search field, but only while it can be seen (a collapsed sidebar must not swallow the browser's shortcut)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const input = searchRef.current;
      if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== "k" || !input) return;
      if (getComputedStyle(input).visibility === "hidden") return;
      e.preventDefault();
      input.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const saveRename = async (session: Notebook) => {
    const title = draft.trim();
    const id = session.notebook_id;
    setRenamingId(null);  // an empty or unchanged name keeps the old one
    if (cancelled.current) return;
    if (title && title !== session.title) await onRenameNotebook(id, title);
  };

  const filteredNotebooks = notebooks.filter((s) =>
    (s.title || "").toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="history-container">
      <button type="button" className="history-brand-home" onClick={onNavigateHome} title={t.nav.returnHome} aria-label={t.nav.returnHome}>
        <FinHelpLogo size="sm" showText={false} />
        FinHelp
      </button>
      <div className="history-brand-sub">{t.sidebar.brandSub}</div>

      <button type="button" onClick={onNewChat} className="history-new-btn" title={t.sidebar.newSessionTitle}>
        <PlusIcon size={16} />
        <span>{t.sidebar.newAnalysis}</span>
      </button>

      <label className="history-search">
        <Search size={16} aria-hidden />
        <input
          ref={searchRef}
          type="search"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder={t.sidebar.searchPlaceholder}
          aria-label={t.sidebar.searchPlaceholder}
          className="history-search-input"
        />
        <kbd aria-hidden>{isMac ? "⌘ K" : "Ctrl K"}</kbd>
      </label>

      <div className="history-section-title">{t.sidebar.navWorkspace}</div>
      <button
        type="button"
        className={`history-nav ${!isSourcesOpen ? "active" : ""}`}
        aria-current={!isSourcesOpen ? "page" : undefined}
        onClick={() => isSourcesOpen && onCloseLibrary?.()}
      >
        <MessageSquare size={16} aria-hidden />
        {t.sidebar.navAnalyses}
      </button>
      <button
        type="button"
        className={`history-nav ${isSourcesOpen ? "active" : ""}`}
        aria-pressed={isSourcesOpen}
        onClick={onOpenLibrary}
      >
        <FileText size={16} aria-hidden />
        {t.sidebar.navLibrary}
      </button>

      <div className="history-section-title">{t.sidebar.historyTitle}</div>

      <div className="history-list scrollbar-slim">
        {filteredNotebooks.length === 0 ? (
          <div className="history-empty">
            {searchTerm
              ? t.sidebar.noSessionsMatch
              : t.sidebar.noSessionsYet}
          </div>
        ) : (
          filteredNotebooks.map((session) => {
            const isActive = session.notebook_id === activeNotebookId;
            const isHovered = hoveredId === session.notebook_id;
            const fallbackTitle = isGuest ? t.workspace.guestTrialSession : t.sidebar.untitledSession;
            const displayTitle = session.title || fallbackTitle;

            return (
              <div
                key={session.notebook_id}
                onClick={() => onSelectNotebook(session.notebook_id)}
                onMouseEnter={() => setHoveredId(session.notebook_id)}
                onMouseLeave={() => setHoveredId(null)}
                // with the keyboard the rename and delete buttons show up like under the mouse
                onFocus={() => setHoveredId(session.notebook_id)}
                onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setHoveredId(null)}
                className={`history-card ${isActive ? "active" : ""}`}
              >
                <div className="history-card-inner">
                  <div className="history-card-main">
                    <div className="history-card-info">
                      {renamingId === session.notebook_id ? (
                        <input
                          className="history-rename-input"
                          value={draft}
                          maxLength={120}
                          autoFocus
                          aria-label={t.hub.renameLabel}
                          onClick={(e) => e.stopPropagation()}
                          onFocus={(e) => e.target.select()}
                          onChange={(e) => setDraft(e.target.value)}
                          onBlur={() => void saveRename(session)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") e.currentTarget.blur();
                            if (e.key === "Escape") {
                              cancelled.current = true;
                              setRenamingId(null);
                            }
                          }}
                        />
                      ) : (
                        <button
                          type="button"
                          className="history-card-title" // its click is the card's
                          aria-current={isActive ? "page" : undefined}
                          title={displayTitle}
                        >
                          {displayTitle}
                        </button>
                      )}
                      <p className="history-card-sub">
                        <span>{((session.document_count ?? 0) === 1 ? t.hub.fileOne : t.hub.fileMany).replace("{n}", String(session.document_count ?? 0))}</span>
                        <span>•</span>
                        {(session.processing_count ?? 0) > 0 ? (
                          <span className="history-card-processing">
                            <span className="chat-processing-spinner" aria-hidden="true" />
                            {t.hub.processing}
                          </span>
                        ) : (
                          <span className={isActive ? "status-active" : "status-saved"}>
                            {isActive ? t.sidebar.statusActive : t.sidebar.statusSaved}
                          </span>
                        )}
                      </p>
                    </div>
                  </div>

                  {/* Delete: removes the chat with all its files, so it asks first */}
                  {confirmingId === session.notebook_id ? (
                    <div className="history-card-confirm" onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        aria-label={`${t.common.delete}: ${session.title || t.sidebar.untitledSession}`}
                        title={t.hub.deleteWarning}
                        className="history-card-confirm-yes"
                        onClick={() => {
                          setConfirmingId(null);
                          onDeleteNotebook(session.notebook_id);
                        }}
                      >
                        <CheckIcon size={12} />
                      </button>
                      <button
                        type="button"
                        aria-label={t.common.cancel}
                        title={t.common.cancel}
                        className="history-card-confirm-no"
                        onClick={() => setConfirmingId(null)}
                        autoFocus
                      >
                        <CloseIcon size={12} />
                      </button>
                    </div>
                  ) : (
                    (isHovered || isActive) && !isGuest && renamingId !== session.notebook_id && (
                      <>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            cancelled.current = false;
                            setDraft(session.title);
                            setRenamingId(session.notebook_id);
                          }}
                          title={t.hub.rename}
                          aria-label={`${t.hub.rename}: ${session.title || t.sidebar.untitledSession}`}
                          className="history-card-del-btn history-card-rename-btn"
                        >
                          <PencilIcon size={12} />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setConfirmingId(session.notebook_id);
                          }}
                          title={(session.processing_count ?? 0) > 0 ? t.hub.deleteBlocked : t.sidebar.deleteSession}
                          aria-label={`${t.common.delete}: ${session.title || t.sidebar.untitledSession}`}
                          className="history-card-del-btn"
                          disabled={(session.processing_count ?? 0) > 0}
                        >
                          <TrashIcon size={12} />
                        </button>
                      </>
                    )
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {isGuest && (
        <>
          <div className="history-guest-card">
            <ShieldCheck size={16} aria-hidden />
            <span className="history-guest-title">{t.sidebar.guestBannerTitle}</span>
            {t.sidebar.guestBannerDesc}
            <br />
            <button type="button" className="history-guest-link" onClick={onOpenAuth}>
              {t.sidebar.guestCta}
              <ArrowRight size={14} aria-hidden />
            </button>
          </div>
          <div className="history-me">
            <User size={22} aria-hidden />
            <div>
              <span className="history-me-name">{t.sidebar.guestName}</span>
              <span className="history-me-plan">{t.sidebar.guestPlan}</span>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
