import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useLanguage } from "../context/LanguageContext";
import { useAuth } from "../context/AuthContext";
import { ApiError, errorText } from "../services/api";
import { chatService } from "../services/chat";
import { documentService } from "../services/documents";
import { emptyOrNewNotebook, guestNotebook, notebookService } from "../services/notebooks";
import { Notebook, isDocProcessing } from "../types/notebook";
import { useChat } from "./useChat";
import { MESSAGE_PAGE } from "./chatStore";
import { useDocuments } from "./useDocuments";
import { useToast } from "./useToast";

const REFRESH_WHILE_PROCESSING_MS = 5000;

/** Whether the open chat can be shown: an empty chat, one still loading and one that could not be loaded must not look the same. */
export type OpenState = "loading" | "ready" | "failed";

/** Một bước tải có thể hỏng mà không chặn các bước sau (null khi hỏng). */
const attempt = <T,>(p: Promise<T>): Promise<T | null> => p.catch(() => null);

/**
 * Không gian làm việc của một sổ tay (mỗi sổ tay là một đoạn chat).
 * Người dùng đăng nhập: sổ tay nằm trên URL (/app/:notebookId). Khách: một sổ tay riêng do backend cấp, mã lưu trong trình duyệt.
 */
export function useWorkspace(onLoginRequired: () => void) {
  const { isAuthenticated, isLoading: isAuthLoading, user, guestQuota } = useAuth();
  const { t } = useLanguage();
  const { toast, showToast, closeToast } = useToast();
  const { notebookId: routeNotebookId } = useParams();
  const navigate = useNavigate();
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [notebookId, setNotebookId] = useState("");
  const [openState, setOpenState] = useState<OpenState>("loading");
  const [openAttempt, setOpenAttempt] = useState(0);
  const retryOpen = () => setOpenAttempt((n) => n + 1);
  const shownFor = useRef<string | null>(null);  // whose chats are on screen: a user id, "" for a guest, null before the first load
  // Documents per notebook = sources per question; the backend's numbers (/auth/me, /auth/guest-quota), never a copy of them
  const maxSources = (isAuthenticated ? user?.quota.max_upload_documents : guestQuota?.max_upload_documents) ?? 1;

  // An untitled chat comes back with an empty title: it is named here, in the interface's language
  const notebookTitle = notebooks.find((n) => n.notebook_id === notebookId)?.title || (isAuthenticated ? t.sidebar.untitledSession : t.workspace.guestTrialSession);
  const maxFileSizeMb = user?.quota.max_file_size_mb ?? guestQuota?.max_file_size_mb ?? 5;

  const docs = useDocuments(notebookId, maxSources, maxFileSizeMb, showToast, onLoginRequired);
  const chat = useChat({
    notebookId,
    selectedDocIds: docs.selectedDocIds,
    maxSources,
    showToast,
    onLoginRequired,
    onTitle: (id, title) => setNotebooks((prev) => prev.map((n) => (n.notebook_id === id ? { ...n, title } : n))),
  });

  // While any chat still processes files, refresh the list so its spinner clears (and the delete button returns) without a reload
  const isProcessing = isAuthenticated && (notebooks.some((n) => n.processing_count) || docs.documents.some(isDocProcessing));
  useEffect(() => {
    if (!isProcessing) return;
    const timer = setInterval(() => void attempt(notebookService.list()).then((list) => list && setNotebooks(list)), REFRESH_WHILE_PROCESSING_MS);
    return () => clearInterval(timer);
  }, [isProcessing]);

  /** The chat's name is marked in the list at once; its files and messages follow (openNotebook). */
  const showNotebook = (id: string) => {
    if (id === notebookId) return;
    setNotebookId(id);
    docs.reset();  // the messages need no reset: each chat has its own list, the open one is shown
  };

  /** `live`: false once another chat was asked for; what comes back after that is dropped. */
  const openNotebook = async (id: string, live: () => boolean) => {
    showNotebook(id);
    const [documents, messages] = await Promise.all([documentService.list(id), chatService.getMessages(id, { limit: MESSAGE_PAGE })]);  // the newest page (D7)
    if (!live()) return;
    docs.load(documents);
    chat.showMessages(id, messages);
    setOpenState("ready");
  };

  const selectNotebook = (id: string) => {
    if (id !== (isAuthenticated ? routeNotebookId : notebookId)) navigate(`/app/${id}`);
    else if (openState === "failed") retryOpen();
  };

  const newChat = async () => {
    if (!isAuthenticated) {
      showToast(t.toasts.signInToCreate, "warning", t.toasts.signInNow, onLoginRequired);
      return;
    }
    try {
      navigate(`/app/${(await emptyOrNewNotebook()).notebook_id}`);
    } catch (err) {
      showToast(err instanceof ApiError ? errorText(err, t, t.toasts.sessionCreateFailed) : t.toasts.sessionCreateConnection, "error");
    }
  };

  const renameNotebook = async (id: string, title: string): Promise<boolean> => {
    try {
      await notebookService.rename(id, title);
      setNotebooks((prev) => prev.map((n) => (n.notebook_id === id ? { ...n, title } : n)));
      return true;
    } catch (err) {
      showToast(err instanceof ApiError ? errorText(err, t, t.toasts.sessionRenameFailed) : t.toasts.sessionRenameConnection, "error");
      return false;
    }
  };

  const deleteNotebook = async (id: string) => {
    try {
      await notebookService.remove(id);
      showToast(t.toasts.sessionDeleted, "info");
      if (id === notebookId) navigate("/app");
      else setNotebooks((prev) => prev.filter((n) => n.notebook_id !== id));
    } catch (err) {
      showToast(err instanceof ApiError ? errorText(err, t, t.toasts.sessionDeleteFailed) : t.toasts.sessionDeleteConnection, "error");
    }
  };

  useEffect(() => {
    if (isAuthLoading) return;  // until the token is checked a member looks like a guest and would open a guest notebook
    let current = true;
    const live = () => current;

    // Signed in, signed out or another account: nothing of the reader before stays on screen, also when the load below fails
    const reader = isAuthenticated ? user?.user_id ?? "" : "";
    const sameReader = shownFor.current === reader;
    if (shownFor.current !== null && !sameReader) {
      setNotebooks([]);
      setNotebookId("");
      docs.reset();
      chat.reset();
    }
    shownFor.current = reader;
    // the same chat read again (after signing in again): it stays on screen meanwhile
    if (!(sameReader && openState === "ready" && notebookId && (!isAuthenticated || routeNotebookId === notebookId))) setOpenState("loading");

    const loadMemberData = async () => {
      if (routeNotebookId) showNotebook(routeNotebookId);
      const list = await notebookService.list();
      if (!live()) return;
      setNotebooks(list);
      if (!routeNotebookId) {  // /app: continue the latest chat (the list is newest first), or start the first one
        const latest = list[0] ?? (await emptyOrNewNotebook());
        if (live()) navigate(`/app/${latest.notebook_id}`, { replace: true });
        return;
      }
      if (list.some((n) => n.notebook_id === routeNotebookId)) {
        await openNotebook(routeNotebookId, live);
      } else {
        showToast(t.toasts.sessionMissing, "warning");
        navigate("/app", { replace: true });
      }
    };

    const loadGuestData = async () => {
      if (routeNotebookId) {  // the id of a guest notebook is its key: it never goes in the URL
        navigate("/app", { replace: true });
        return;
      }
      const notebook = await guestNotebook();
      if (!live()) return;
      if (!notebook) {
        setOpenState("failed");
        return;
      }
      setNotebooks([notebook]);
      await openNotebook(notebook.notebook_id, live);
    };

    const load = isAuthenticated ? loadMemberData : loadGuestData;
    load().catch((err) => {
      if (!live()) return;
      setOpenState("failed");
      if (err instanceof ApiError && err.status === 429) showToast(errorText(err, t, t.errors.too_many_attempts), "warning");
      else console.warn("Unable to load workspace data:", err);
    });
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated, isAuthLoading, user?.user_id, routeNotebookId, openAttempt]);

  return {
    toast, showToast, closeToast, notebookTitle, isAuthenticated, maxSources, maxFileSizeMb, docs, chat,
    openState, retryOpen, notebooks, notebookId, selectNotebook, newChat, renameNotebook, deleteNotebook,
  };
}
