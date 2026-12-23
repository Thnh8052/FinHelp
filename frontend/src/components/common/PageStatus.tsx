import React from "react";
import { useLanguage } from "../../context/LanguageContext";
import "./PageStatus.css";

/** A whole page that is still loading. It appears after a short delay, so a quick load does not flash. */
export const PageLoading: React.FC = () => {
  const { t } = useLanguage();
  return (
    <div className="page-status page-status-loading" role="status">
      <span className="page-status-spinner" aria-hidden />
      <span>{t.common.loading}</span>
    </div>
  );
};

/** What the visitor sees when a page cannot be drawn. It names no component: the browser console keeps the detail. */
const PageError: React.FC = () => {
  const { t } = useLanguage();
  return (
    <div className="page-status" role="alert">
      <h1>{t.common.pageErrorTitle}</h1>
      <p>{t.common.pageErrorText}</p>
      <div className="page-status-actions">
        <button type="button" className="page-status-btn primary" onClick={() => window.location.reload()}>
          {t.common.reloadPage}
        </button>
        <button type="button" className="page-status-btn" onClick={() => window.location.assign("/")}>
          {t.common.homePage}
        </button>
      </div>
    </div>
  );
};

/** React removes the whole page when a component throws; this shows the error screen instead. React offers it for class components only. */
export class AppErrorBoundary extends React.Component<{ children?: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError(_error: unknown) {
    return { failed: true };
  }

  render() {
    return this.state.failed ? <PageError /> : this.props.children;
  }
}
