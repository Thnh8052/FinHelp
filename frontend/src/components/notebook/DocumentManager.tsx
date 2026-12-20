import React, { useState } from "react";
import { useLanguage } from "../../context/LanguageContext";
import { usePdfDrop } from "../../hooks/usePdfDrop";
import { processingErrorText } from "../../services/api";
import { DocumentRecord, isDocProcessing, isDocFailed } from "../../types/notebook";
import { pageRuns } from "./pageRuns";
import {
  FileTextIcon,
  UploadCloudIcon,
  CloseIcon,
  TrashIcon,
  InfoCircleIcon,
  CheckIcon,
  IconLock,
} from "../common/Icons";
import "./notebook.css";

interface DocumentManagerProps {
  documents: DocumentRecord[];
  activeDocId: string | null;
  selectedDocIds: string[];
  onSelectDoc: (docId: string) => void;
  onToggleDoc: (docId: string) => void;
  onToggleAllDocs?: (selectAll: boolean) => void;
  onOpenDocPdf?: (doc: DocumentRecord) => void;
  /** Opens the original PDF at one page (the pages to check). */
  onOpenDocPage?: (doc: DocumentRecord, page: number) => void;
  onUploadFiles: (files: File[]) => void;
  onDeleteDocument: (docId: string) => Promise<boolean> | void;
  onEditCatalog?: (docId: string) => void;
  onClose?: () => void;
  isUploading: boolean;
  isDeleting: boolean;
  maxSources: number;
  maxFileSizeMb: number;
}

export const DocumentManager: React.FC<DocumentManagerProps> = ({
  documents,
  activeDocId,
  selectedDocIds,
  onSelectDoc: _onSelectDoc,
  onToggleDoc,
  onToggleAllDocs,
  onOpenDocPdf,
  onOpenDocPage,
  onUploadFiles,
  onDeleteDocument,
  onEditCatalog,
  onClose,
  isUploading,
  isDeleting,
  maxSources,
  maxFileSizeMb,
}) => {
  const { t } = useLanguage();
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null);
  // Đang gửi tệp hoặc còn tài liệu đang xử lý: chưa nhận thêm tệp
  const isBusy = isUploading || documents.some(isDocProcessing);
  const { isDragging, inputRef: fileInputRef, dropHandlers, onInputChange: handleFileInputChange, openPicker } = usePdfDrop(onUploadFiles, isBusy);
  const selectableCount = documents.filter((d) => d.status === "ready").length;

  const allSelected =
    selectableCount > 0 && selectedDocIds.length === selectableCount;

  const handleMasterCheckbox = () => {
    if (onToggleAllDocs) {
      onToggleAllDocs(!allSelected);
    } else {
      // Fallback toggle từng file nếu không có onToggleAllDocs
      documents.forEach((d) => {
        if (allSelected) {
          if (selectedDocIds.includes(d.document_id)) onToggleDoc(d.document_id);
        } else {
          if (!selectedDocIds.includes(d.document_id)) onToggleDoc(d.document_id);
        }
      });
    }
  };

  const formatFileSize = (bytes?: number) => {
    if (!bytes) return "0 MB";
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="doc-drawer-container">
      {/* 1. Header Panel */}
      <div className="doc-drawer-header">
        <div className="doc-drawer-title-box">
          <FileTextIcon size={15} color="var(--accent-primary)" />
          <span className="doc-drawer-title">{t.sourcesDrawer.title}</span>
          <span className="doc-drawer-badge">{documents.length} {t.sourcesDrawer.filesCount}</span>
        </div>

        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="doc-drawer-close-btn"
            title={t.sourcesDrawer.closeDrawer}
            aria-label={t.sourcesDrawer.closeDrawer}
          >
            <CloseIcon size={13} />
          </button>
        )}
      </div>

      {/* 2. Drag & Dropzone */}
      <div className="doc-drawer-dropzone-wrap">
        <div
          className={`doc-drawer-dropzone ${isDragging ? "dragging" : ""} ${
            isBusy ? "uploading" : ""
          }`}
          {...dropHandlers}
          onClick={(e) => {
            if (e.target === fileInputRef.current) return;
            openPicker();
          }}
          role="button"
          tabIndex={0}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf"
            disabled={isBusy}
            onChange={handleFileInputChange}
            className="hidden-file-input"
          />

          <div className="doc-dropzone-icon">
            <UploadCloudIcon size={18} color="var(--accent-primary)" />
          </div>
          <p className="doc-dropzone-text">
            {isBusy ? t.workspace.placeholderProcessing : t.sourcesDrawer.dropzoneIdle}
          </p>
          <p className="doc-dropzone-subtext">
            {(maxSources === 1 ? t.sourcesDrawer.dropzoneSubtextOne : t.sourcesDrawer.dropzoneSubtext)
              .replace("{docs}", String(maxSources))
              .replace("{mb}", String(maxFileSizeMb))}
          </p>
        </div>
      </div>

      {/* 3. Controls & Select All */}
      <div className="doc-drawer-controls">
        <label className="doc-master-checkbox-label">
          <input
            type="checkbox"
            checked={allSelected}
            onChange={handleMasterCheckbox}
            disabled={isBusy || selectableCount === 0}
            className="doc-checkbox"
          />
          <span>{t.sourcesDrawer.selectAll}</span>
        </label>
        <span className="doc-active-counter">
          {selectedDocIds.length}/{selectableCount} {t.sourcesDrawer.activeCounter}
        </span>
      </div>

      {/* 4. Document Cards List */}
      <div className="doc-drawer-list scrollbar-slim">
        {documents.length === 0 ? (
          <div className="doc-drawer-empty">
            <p>{t.sourcesDrawer.noReportsYet}</p>
            <p className="sub">{t.sourcesDrawer.dragAndDropPrompt}</p>
          </div>
        ) : (
          documents.map((doc) => {
            const isSelected = selectedDocIds.includes(doc.document_id);
            const isProcessing = isDocProcessing(doc);
            const isFailed = isDocFailed(doc);
            const isActive = doc.document_id === activeDocId;

            return (
              <div
                key={doc.document_id}
                className={`doc-card-item ${isActive ? "active" : ""} ${
                  isSelected ? "selected" : ""
                }`}
              >
                <div className="doc-card-body">
                  <input
                    type="checkbox"
                    checked={isSelected}
                    disabled={isProcessing || isFailed}
                    onChange={() => onToggleDoc(doc.document_id)}
                    className="doc-checkbox"
                    title={isSelected ? t.sourcesDrawer.excludeFromAnalysis : t.sourcesDrawer.includeInAnalysis}
                    aria-label={`${isSelected ? t.sourcesDrawer.excludeFromAnalysis : t.sourcesDrawer.includeInAnalysis}: ${doc.file_name}`}
                  />

                  <div className="doc-card-details">
                    <div className="doc-card-top-row">
                      <span className="doc-card-name" title={doc.file_name}>
                        {doc.file_name}
                      </span>
                      {/* A ready report shows what the catalog says it is (10-K, earnings release...); not yet catalogued: no label */}
                      {(() => {
                        const tag = doc.status === "pending"
                          ? doc.queue_ahead ? t.sourcesDrawer.queuedAhead.replace("{n}", String(doc.queue_ahead)) : t.sourcesDrawer.queued
                          : isProcessing
                          ? t.sourcesDrawer.processingDots
                          : isFailed
                          ? t.sourcesDrawer.failedBadge
                          : doc.metadata?.report_type;
                        return tag ? <span className="doc-card-tag">{tag}</span> : null;
                      })()}
                    </div>

                    <div className="doc-card-meta">
                      {doc.page_count ? <span>{t.sourcesDrawer.pagesCount.replace("{n}", String(doc.page_count))}</span> : null}
                      {doc.page_count ? <span>•</span> : null}
                      <span>{formatFileSize(doc.file_size_bytes)}</span>
                      {doc.status === "ready" && (
                        <>
                          <span>•</span>
                          <span className="doc-status-ok">{t.sourcesDrawer.statusReady}</span>
                        </>
                      )}
                    </div>

                    {isFailed && doc.error_message && <p className="doc-card-error">{processingErrorText(doc.error_message, t)}</p>}
                    {doc.tables_may_be_inaccurate && (
                      <p className="doc-card-error">
                        {t.sourcesDrawer.tablesWarning}
                      </p>
                    )}
                    {/* Pages found at upload that the reader should check against the original: one click opens the page */}
                    {doc.status === "ready" && !doc.tables_may_be_inaccurate && ([
                      [doc.pages_to_check, t.sourcesDrawer.pagesToCheck],
                      [doc.pages_unread, t.sourcesDrawer.pagesUnread],
                      [doc.pages_pictures_unread, t.sourcesDrawer.picturesUnread],
                    ] as const).map(([pages, label]) => {
                      const { runs, more } = pageRuns(pages);
                      if (!runs.length) return null;
                      return (
                        <p key={label} className="doc-card-error doc-card-pages">
                          {label}{" "}
                          {runs.map((run) => (
                            <button
                              key={run.first}
                              type="button"
                              className="doc-page-link"
                              disabled={!onOpenDocPage}
                              onClick={() => onOpenDocPage?.(doc, run.first)}
                              title={t.sourcesDrawer.openPage.replace("{page}", String(run.first))}
                            >
                              {run.first === run.last ? run.first : `${run.first}–${run.last}`}
                            </button>
                          ))}
                          {more > 0 && <span> {t.sourcesDrawer.morePages.replace("{n}", String(more))}</span>}
                        </p>
                      );
                    })}

                    {/* Action Bar: nothing while the file is being processed; a failed file can only be deleted */}
                    {!isProcessing && <div className="doc-card-actions">
                      {!isFailed && onOpenDocPdf && (
                        <button
                          type="button"
                          onClick={() => onOpenDocPdf(doc)}
                          className="doc-btn-open-pdf"
                          title={t.sourcesDrawer.openInReader}
                        >
                          <FileTextIcon size={12} color="var(--accent-text)" />
                          <span>{t.sourcesDrawer.viewPdf}</span>
                        </button>
                      )}

                      <div className="doc-card-subactions">
                        {!isFailed && onEditCatalog && (
                          <button
                            type="button"
                            onClick={() => onEditCatalog(doc.document_id)}
                            className="doc-subaction-btn"
                            title={t.sourcesDrawer.viewMetadata}
                          >
                            <InfoCircleIcon size={12} />
                            <span>{t.sourcesDrawer.details}</span>
                          </button>
                        )}

                        {!isFailed && <span className="doc-subaction-sep">|</span>}

                        {deleteTargetId === doc.document_id ? (
                          <div className="doc-delete-confirm-box">
                            <span className="doc-delete-text">{t.sourcesDrawer.deletePrompt}</span>
                            <button
                              type="button"
                              onClick={() => {
                                onDeleteDocument(doc.document_id);
                                setDeleteTargetId(null);
                              }}
                              disabled={isDeleting}
                              className="doc-confirm-yes"
                              title={t.sourcesDrawer.confirmDelete}
                            >
                              <CheckIcon size={12} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeleteTargetId(null)}
                              className="doc-confirm-no"
                              title={t.common.cancel}
                            >
                              <CloseIcon size={12} />
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setDeleteTargetId(doc.document_id)}
                            className="doc-subaction-btn delete"
                            title={t.sourcesDrawer.deleteFromSession}
                          >
                            <TrashIcon size={12} />
                            <span>{t.common.delete}</span>
                          </button>
                        )}
                      </div>
                    </div>}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* 5. Footer Panel */}
      <div className="doc-drawer-footer">
        <IconLock size={12} />
        <span>{t.sourcesDrawer.securityNote}</span>
      </div>
    </div>
  );
};
