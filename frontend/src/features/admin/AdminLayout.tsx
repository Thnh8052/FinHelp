import React, { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate, useOutletContext, useSearchParams } from "react-router-dom";
import { ArrowLeft, Coins, FileText, LayoutDashboard, ListChecks, LogOut, Menu, MessagesSquare, RefreshCw, ShieldCheck, Users, X } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useLanguage } from "../../context/LanguageContext";
import { apiRequest, errorText } from "../../services/api";
import { Modal } from "../../components/common/Dialog";
import { LanguageToggle } from "../../components/common/LanguageToggle";
import { ThemeToggle } from "../../components/common/ThemeToggle";
import { FinHelpLogo } from "../../components/common/FinHelpLogo";
import type { AdminOverview } from "./types";
import { Segmented, fill, useFormat } from "./ui";

const WINDOWS = ["7", "14", "30", "90"] as const;
type WindowDays = (typeof WINDOWS)[number];

export interface AdminContext {
  data: AdminOverview | null;
  loading: boolean;
  days: number; // the window chosen in the header
  user: string; // the user filter: a user id, "guests", or "" for everyone
  reload: () => void; // reads the overview again (the review page calls it after a verdict, for the badge)
}

export const useAdminData = () => useOutletContext<AdminContext>();

type NavKey = "overview" | "documents" | "audit" | "review" | "tokens" | "users";
const NAV: { key: NavKey; to: string; icon: LucideIcon }[] = [
  { key: "overview", to: "/admin", icon: LayoutDashboard },
  { key: "documents", to: "/admin/documents", icon: FileText },
  { key: "audit", to: "/admin/audit", icon: MessagesSquare },
  { key: "review", to: "/admin/review", icon: ListChecks },
  { key: "tokens", to: "/admin/tokens", icon: Coins },
  { key: "users", to: "/admin/users", icon: Users },
];

export const AdminLayout: React.FC = () => {
  const { t } = useLanguage();
  const p = t.adminPanel;
  const fmt = useFormat();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [days, setDays] = useState<WindowDays>("14");
  const [data, setData] = useState<AdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [params, setParams] = useSearchParams();
  const userFilter = params.get("user") ?? ""; // in the address, so it stays when the admin moves between pages

  const asked = useRef(0); // only the newest request may draw: a slow answer for the window before must not land under the new one
  const shownFor = useRef("");
  const users = useRef<AdminOverview["users"]>([]); // the filter keeps its names while no numbers can be shown
  if (data) users.current = data.users;
  const load = useCallback(async () => {
    const mine = ++asked.current;
    const path = `/auth/admin/overview?days=${days}${userFilter ? `&user=${encodeURIComponent(userFilter)}` : ""}`;
    setLoading(true);
    setError(null);
    try {
      const overview = await apiRequest<AdminOverview>(path);
      if (mine !== asked.current) return;
      setData(overview);
      shownFor.current = path;
    } catch (err) {
      if (mine !== asked.current) return;
      if (shownFor.current !== path) setData(null); // the numbers on screen belong to another window or user
      setError(errorText(err, t, p.loadFailed));
    } finally {
      if (mine === asked.current) setLoading(false);
    }
  }, [days, userFilter, t, p.loadFailed]);

  useEffect(() => {
    load();
  }, [days, userFilter]); // eslint-disable-line react-hooks/exhaustive-deps -- reload on a new window or user, not on a language change

  useEffect(() => setMenuOpen(false), [location.pathname]);
  useEffect(() => {
    if (!menuOpen) return;
    // a wide screen shows the fixed menu and hides this one: left open but hidden, it would block the whole page
    const wide = window.matchMedia("(min-width: 1024px)");
    const close = () => setMenuOpen(false);
    wide.addEventListener("change", close);
    return () => wide.removeEventListener("change", close);
  }, [menuOpen]);

  const current = NAV.find((n) => (n.to === "/admin" ? location.pathname === "/admin" : location.pathname.startsWith(n.to))) ?? NAV[0];
  const badges: Partial<Record<NavKey, number>> = {
    documents: data ? data.totals.documents.processing + data.totals.documents.failed : 0,
    audit: data?.totals.flagged_total ?? 0,
    review: data?.review_open ?? 0,
  };
  const chooseUser = (value: string) =>
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      if (value) next.set("user", value);
      else next.delete("user");
      return next;
    });

  /** In the phone drawer the close button takes the place of the Admin tag. Uses navy sidebar tokens in both themes, matching Workspace. */
  const sidebar = (inDrawer: boolean) => (
    <nav aria-label={p.nav.label} className="flex h-full flex-col bg-side-bg text-side-fg">
      <div className="flex h-16 items-center justify-between gap-2 border-b border-side-border px-4">
        <button
          type="button"
          onClick={() => navigate("/")}
          aria-label={t.common.homePage}
          className="inline-flex items-center gap-2.5 rounded-lg bg-transparent p-0 text-side-strong transition-opacity hover:opacity-90"
        >
          <FinHelpLogo size="sm" showText={false} />
          <span className="font-heading text-[18px] font-bold tracking-tight">FinHelp</span>
        </button>
        {inDrawer ? (
          <button
            type="button"
            data-autofocus
            onClick={() => setMenuOpen(false)}
            aria-label={p.nav.closeMenu}
            className="flex size-9 items-center justify-center rounded-md text-side-muted hover:bg-side-hover hover:text-side-strong"
          >
            <X size={18} aria-hidden />
          </button>
        ) : (
        <span className="inline-flex items-center gap-1 rounded-md border border-side-border bg-side-active px-2 py-0.5 text-xs font-medium text-side-fg">
          <ShieldCheck size={12} aria-hidden />
          Admin
        </span>
        )}
      </div>
      <ul className="flex flex-1 flex-col gap-1 p-3">
        {NAV.map(({ key, to, icon: Icon }) => (
          <li key={key}>
            <NavLink
              to={{ pathname: to, search: location.search }}
              end={to === "/admin"}
              className={({ isActive }) =>
                `group flex h-10 items-center gap-3 rounded-lg px-3 text-[13.5px] font-medium transition-colors ${
                  isActive ? "bg-side-active text-side-strong font-semibold" : "text-side-fg hover:bg-side-hover hover:text-side-strong"
                }`
              }
            >
              <Icon size={17} aria-hidden className="shrink-0" />
              <span className="flex-1 truncate">{p.nav[key]}</span>
              {!!badges[key] && (
                <span
                  className="rounded-full bg-accent px-1.5 text-xs font-semibold tabular-nums text-on-accent"
                  aria-label={fill(p.nav.needsAttention, { n: badges[key]! })}
                >
                  {badges[key]}
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="flex flex-col gap-1 border-t border-side-border p-3">
        <button
          type="button"
          onClick={() => navigate("/app")}
          className="flex h-10 items-center gap-3 rounded-lg px-3 text-[13.5px] font-medium text-side-fg transition-colors hover:bg-side-hover hover:text-side-strong"
        >
          <ArrowLeft size={17} aria-hidden />
          {p.nav.backToChat}
        </button>
        <div className="mt-1 flex items-center gap-3 rounded-lg bg-side-card px-3 py-2.5">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-bold uppercase text-on-accent">
            {(user?.username ?? "A").slice(0, 1)}
          </span>
          <div className="min-w-0 flex-1 leading-tight">
            <div className="truncate text-[13px] font-semibold text-side-strong">{user?.full_name || user?.username}</div>
            <div className="truncate text-xs text-side-muted">{user?.email}</div>
          </div>
          <button
            type="button"
            onClick={async () => {
              await logout();
              navigate("/");
            }}
            aria-label={t.common.signOut}
            title={t.common.signOut}
            className="flex size-8 items-center justify-center rounded-md text-side-muted hover:bg-side-hover hover:text-side-danger"
          >
            <LogOut size={15} aria-hidden />
          </button>
        </div>
      </div>
    </nav>
  );

  return (
    <div className="flex h-full bg-app text-fg">
      <aside className="hidden w-64 shrink-0 border-r border-side-border bg-side-bg lg:block">{sidebar(false)}</aside>

      {menuOpen && (
        <Modal label={p.nav.label} onClose={() => setMenuOpen(false)}
               className="h-full max-h-none w-full max-w-none overflow-hidden bg-scrim text-fg backdrop:bg-transparent lg:hidden">
          <aside className="relative h-full w-72 max-w-[85vw] border-r border-side-border bg-side-bg">{sidebar(true)}</aside>
        </Modal>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-16 flex-wrap items-center gap-3 border-b border-line bg-panel/60 px-4 py-3 sm:px-6">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label={p.nav.openMenu}
            className="flex size-9 items-center justify-center rounded-lg border border-line text-muted hover:text-fg lg:hidden"
          >
            <Menu size={18} aria-hidden />
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="font-heading truncate text-lg font-bold tracking-tight text-fg">{p.nav[current.key]}</h1>
            <p className="truncate text-[13px] text-muted">{p.subtitles[current.key]}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex h-9 items-center gap-2 rounded-lg border border-line-strong bg-panel px-2.5 text-[13px] text-fg-2">
              <Users size={14} aria-hidden className="text-muted" />
              <span className="sr-only">{p.userFilter}</span>
              <select
                value={userFilter}
                onChange={(e) => chooseUser(e.target.value)}
                className="max-w-40 truncate bg-panel text-fg outline-none"
              >
                <option value="">{p.userAll}</option>
                <option value="guests">{p.userGuests}</option>
                {users.current.map((u) => (
                  <option key={u.user_id} value={u.user_id}>
                    {u.username}
                  </option>
                ))}
              </select>
            </label>
            <Segmented
              label={p.window}
              value={days}
              onChange={setDays}
              options={WINDOWS.map((d) => ({ value: d, label: fill(p.lastDays, { n: d }) }))}
            />
            <button
              type="button"
              onClick={load}
              disabled={loading}
              className="inline-flex h-9 items-center gap-2 rounded-lg border border-line-strong px-3 text-[13px] font-medium text-fg-2 transition-colors hover:bg-hover hover:text-fg"
            >
              <RefreshCw size={14} aria-hidden className={loading ? "animate-spin" : ""} />
              <span className="hidden sm:inline">{p.refresh}</span>
            </button>
            <ThemeToggle />
            <LanguageToggle size="sm" />
          </div>
        </header>

        <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-6" aria-busy={loading}>
          <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
            {error && (
              <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-negative/30 bg-negative-soft px-4 py-3 text-sm text-negative-text">
                {error}
                <button type="button" onClick={load} className="rounded-md border border-negative/40 px-3 py-1 text-xs font-medium hover:bg-negative-soft">
                  {t.common.retry}
                </button>
              </div>
            )}
            <Outlet context={{ data, loading, days: Number(days), user: userFilter, reload: load } satisfies AdminContext} />
            {data && (
              <p className="text-right text-xs text-dim">{fill(p.updatedAt, { time: fmt.dateTime(data.generated_at) })}</p>
            )}
          </div>
        </main>
      </div>
    </div>
  );
};
