// Messages and "answering" marks kept per chat, so an answer that is still being written belongs to the chat it was asked in
// even when the reader has opened another one. Pure functions, tested by scripts/test-chat-store.mjs.
import type { AskMode, ChatMessage, ChatStage } from "../types/chat";

export type MessagesByChat = Record<string, ChatMessage[]>;
/** The chats whose answer is being written, each with its stage. */
export type StageByChat = Record<string, ChatStage>;

const NONE: ChatMessage[] = [];

export const messagesOf = (all: MessagesByChat, chatId: string): ChatMessage[] => all[chatId] ?? NONE;

export const putMessages = (all: MessagesByChat, chatId: string, update: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])): MessagesByChat => ({
  ...all,
  [chatId]: typeof update === "function" ? update(messagesOf(all, chatId)) : update,
});

/** Written by this page only (useChat): the server gives a stored message its own id. */
const isLocal = (m: ChatMessage): boolean => /^msg_(user|asst|err)_/.test(m.message_id);

/** Where the failed questions at the end of a list start: each one and the note under it, which the server never stored. */
const unsavedFrom = (messages: ChatMessage[]): number => {
  let at = messages.length;
  while (at >= 2 && messages[at - 1].message_id.startsWith("msg_err_") && messages[at - 2].role === "user" && isLocal(messages[at - 2])) at -= 2;
  return at;
};

/** The server's newest answer is one this page does not know, and it answers `question`: it was finished after the page lost sight of it. */
export const storedMeanwhile = (known: ChatMessage[], fromServer: ChatMessage[], question: string): boolean => {
  const [asked, answer] = fromServer.slice(-2);
  return answer?.role === "assistant" && asked.role === "user" && asked.content.trim() === question.trim() && !known.some((m) => m.message_id === answer.message_id);
};

/** The server's messages of a chat, with what only this page has: a question that failed, or an answer that finished while the list was on its way. */
const withLocal = (shown: ChatMessage[], fromServer: ChatMessage[]): ChatMessage[] => {
  const last = shown[shown.length - 1];
  if (last?.role === "assistant" && !isLocal(last) && !fromServer.some((m) => m.message_id === last.message_id)) return shown;
  const from = unsavedFrom(shown);
  const failed = shown.slice(from);
  const kept = failed.filter((_, i) => !storedMeanwhile(shown.slice(0, from), fromServer, failed[i - (i % 2)].content));
  return kept.length ? [...fromServer, ...kept] : fromServer;
};

/**
 * A chat was opened and the server sent its messages. Two kinds of chats keep their list besides it, because the list on screen is the only
 * place where their last messages exist: a chat whose answer is still being written (question and answer are stored together, at the end) and
 * a chat that ends in a failed question. Every other chat is shown from the server again the next time it is opened.
 */
export const loadedMessages = (all: MessagesByChat, chatId: string, fromServer: ChatMessage[], answering: StageByChat): MessagesByChat => {
  const kept: MessagesByChat = {};
  for (const id of Object.keys(all)) if (id in answering || unsavedFrom(all[id]) < all[id].length) kept[id] = all[id];
  return { ...kept, [chatId]: chatId in answering ? messagesOf(all, chatId) : withLocal(messagesOf(all, chatId), fromServer) };
};

/** D7: a page of older messages goes before the ones a chat shows (one already shown is not repeated). Only for a chat whose list is kept. */
export const olderMessages = (all: MessagesByChat, chatId: string, older: ChatMessage[]): MessagesByChat => {
  if (!(chatId in all)) return all;
  const shown = new Set(all[chatId].map((m) => m.message_id));
  return { ...all, [chatId]: [...older.filter((m) => !shown.has(m.message_id)), ...all[chatId]] };
};

/** The message_index to ask for the page before (the oldest message shown); null when the oldest one was never stored with a position. */
export const pageCursor = (messages: Pick<ChatMessage, "message_id" | "message_index">[]): number | null =>
  typeof messages[0]?.message_index === "number" ? messages[0].message_index : null;

/** How many messages a page holds: even, so a page never splits a question from its answer (they are stored together). */
export const MESSAGE_PAGE = 30;

/** A full page whose oldest message is not the chat's first: there may be older ones. */
export const hasOlderPage = (page: Pick<ChatMessage, "message_id" | "message_index">[], size: number): boolean =>
  page.length >= size && (pageCursor(page) ?? 0) > 0;

export const startAnswering = (st: StageByChat, chatId: string): StageByChat => ({ ...st, [chatId]: "understanding" });

/** A stage event of an answer that already finished is ignored: it must not bring the chat back to "answering". */
export const moveStage = (st: StageByChat, chatId: string, stage: ChatStage): StageByChat => (chatId in st ? { ...st, [chatId]: stage } : st);

export const doneAnswering = (st: StageByChat, chatId: string): StageByChat => {
  const { [chatId]: _done, ...rest } = st;
  return rest;
};

/** "Try again" under "the system is busy": the failed question and its error note leave the list, the question is then sent again as new. */
export const withoutFailed = (messages: ChatMessage[], noteId: string): ChatMessage[] => {
  const at = messages.findIndex((m) => m.message_id === noteId);
  if (at < 0) return messages;
  const from = at > 0 && messages[at - 1].role === "user" ? at - 1 : at;
  return [...messages.slice(0, from), ...messages.slice(at + 1)];
};

/** What "Try again" sends: the failed question as it was sent, a click (search deeper, ask again...) as the same click on the same answer
 * (the server kept no trace of a failed click, so it allows it again). */
export const resendOf = (note: ChatMessage): [string, string[] | undefined, string | undefined, AskMode | undefined] =>
  [note.query ?? "", note.failed?.mentions, note.failed?.retryOf, note.failed?.mode];
