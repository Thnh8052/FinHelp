import React, { useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useLanguage } from "../../context/LanguageContext";
import { LanguageToggle } from "../common/LanguageToggle";
import { ThemeToggle } from "../common/ThemeToggle";
import { UserDropdown } from "../auth/UserDropdown";
import { ChangePasswordDialog } from "../auth/ChangePasswordDialog";
import { ChevronRightIcon, MenuIcon, UserIcon } from "../common/Icons";
import "./layout.css";

interface NavbarProps {
  notebookTitle: string;
  isSidebarOpen?: boolean;
  onToggleSidebar?: () => void;
  onOpenAuthModal: () => void;
}

/** The top bar of the work area: sidebar button, "Workspace › chat title", theme, language, account. */
export const Navbar: React.FC<NavbarProps> = ({
  notebookTitle,
  isSidebarOpen = true,
  onToggleSidebar,
  onOpenAuthModal,
}) => {
  const { user } = useAuth();
  const { t } = useLanguage();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);
  const chipRef = useRef<HTMLDivElement>(null);

  // Get initials for avatar (e.g. "VT" for Vũ Thành)
  const getInitials = (name?: string | null) => {
    if (!name) return "U";
    const parts = name.trim().split(" ");
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  };

  const isAdmin = user?.role === "admin";
  const title = notebookTitle || t.nav.defaultTitle;

  return (
    <header className="navbar">
      <div className="navbar-crumb-box">
        {onToggleSidebar && (
          <button
            type="button"
            id="btn-toggle-sidebar"
            onClick={onToggleSidebar}
            className={`navbar-sidebar-btn ${isSidebarOpen ? "active" : ""}`}
            title={t.nav.toggleSidebar}
            aria-label={t.nav.toggleSidebar}
            aria-expanded={isSidebarOpen}
          >
            <MenuIcon size={16} />
          </button>
        )}
        <div className="navbar-crumb">
          <span className="navbar-crumb-root">{t.nav.breadcrumbRoot}</span>
          <ChevronRightIcon size={14} />
          <h1 className="navbar-crumb-title" title={title}>{title}</h1>
        </div>
        {!user && <span className="navbar-session-note">{t.nav.sessionOnly}</span>}
      </div>

      <div className="navbar-actions">
        <ThemeToggle />
        <LanguageToggle size="sm" />

        {user ? (
          <div
            ref={chipRef}
            onClick={() => setDropdownOpen(!dropdownOpen)}
            className="navbar-user-chip"
            title={user.full_name || user.username}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") setDropdownOpen(!dropdownOpen);
            }}
          >
            <div className={`navbar-avatar ${isAdmin ? "admin" : ""}`}>
              {getInitials(user.full_name || user.username)}
            </div>
            <span className="navbar-username">
              {user.full_name ? user.full_name.split(" - ")[0] : user.username}
            </span>
            <span className={`navbar-role-badge ${isAdmin ? "admin" : ""}`}>
              {isAdmin ? t.nav.roleAdmin : t.nav.roleUser}
            </span>
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenAuthModal}
            className="navbar-login-btn"
            aria-label={t.common.signIn}
            title={t.common.signIn}
          >
            <UserIcon size={13} />
            <span>{t.common.signIn}</span>
          </button>
        )}

        {/* Dropdown Popover */}
        <UserDropdown
          isOpen={dropdownOpen}
          onClose={() => setDropdownOpen(false)}
          onOpenAuthModal={onOpenAuthModal}
          onChangePassword={() => {
            chipRef.current?.focus(); // the menu item is gone when the dialog closes: the focus comes back here
            setPasswordOpen(true);
          }}
        />
        <ChangePasswordDialog isOpen={passwordOpen} onClose={() => setPasswordOpen(false)} />
      </div>
    </header>
  );
};
