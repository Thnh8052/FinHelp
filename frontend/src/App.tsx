import React, { Suspense, lazy, useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, useNavigate, Navigate } from "react-router-dom";
import { LandingPage } from "./features/landing/LandingPage";
import { Workspace } from "./features/workspace/Workspace";
import { LoginPage } from "./features/auth/LoginPage";
import { RegisterPage } from "./features/auth/RegisterPage";
import { ResetPasswordPage } from "./features/auth/ResetPasswordPage";
import { AppErrorBoundary, PageLoading } from "./components/common/PageStatus";
import { AuthModal } from "./components/auth/AuthModal";
import { useAuth } from "./context/AuthContext";
import { waitsForSession } from "./context/sessionGate";
import "./App.css";

const AdminRoutes = lazy(() => import("./features/admin/AdminRoutes"));

/** /app và /app/:notebookId: một giao diện chat cho cả thành viên (nhiều đoạn chat) lẫn khách (một đoạn chat dùng thử). */
const AppHome: React.FC<{ onNavigateHome: () => void }> = ({ onNavigateHome }) => {
  const { user, hasSession, checkingSession } = useAuth();
  // The session is still being checked. Not while a sign-in runs: the sign-in box stays to show a wrong password, also after a first check
  // that failed on the network or the server, which keeps the session flag with no user (auth flow test 19/11, sessionGate.ts)
  if (waitsForSession({ hasSession, user, checkingSession })) return <PageLoading />;
  return <Workspace onNavigateHome={onNavigateHome} />;
};

/** /admin is for the admin role only: a visitor goes to sign in, a member to the chat. The backend refuses every admin request anyway. */
const AdminRoute: React.FC = () => {
  const { user, hasSession, isLoading, sessionEnded, leaveEndedSession } = useAuth();
  useEffect(() => {
    if (sessionEnded) leaveEndedSession(); // no admin page works without a session: to the sign-in page
  }, [sessionEnded]); // eslint-disable-line react-hooks/exhaustive-deps -- once, when it ends
  if (hasSession && !user && isLoading) return <PageLoading />; // the session is still being checked
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "admin") return <Navigate to="/app" replace />;
  return (
    <Suspense fallback={<PageLoading />}>
      <AdminRoutes />
    </Suspense>
  );
};

const AppRoutes: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const isAuthenticated = !!user;

  const handleOpenAuth = (_mode: "login" | "register") => {
    setAuthModalOpen(true);
  };

  const handleEnterApp = () => {
    navigate("/app");
  };

  const handleNavigateHome = () => {
    navigate("/");
  };

  return (
    <>
      <Routes>
        {/* Landing Page (Official FinHelp Overview) */}
        <Route
          path="/"
          element={
            <LandingPage
              onEnterApp={handleEnterApp}
              onOpenAuth={handleOpenAuth}
              isAuthenticated={isAuthenticated}
            />
          }
        />

        {/* Workspace 4-Zone Workstation (Financial Report Intelligence) */}
        <Route path="/app/:notebookId?" element={<AppHome onNavigateHome={handleNavigateHome} />} />

        {/* Admin console (role admin) */}
        <Route path="/admin/*" element={<AdminRoute />} />

        {/* Dedicated Standalone Auth Pages (Email verification / Direct URL) */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/forgot-password" element={<ResetPasswordPage />} />

        {/* Redirect non-matching routes to root */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      {/* Global Auth Modal for Landing Page */}
      <AuthModal isOpen={authModalOpen} onClose={() => setAuthModalOpen(false)} />
    </>
  );
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AppErrorBoundary>
        <AppRoutes />
      </AppErrorBoundary>
    </BrowserRouter>
  );
};

export default App;
