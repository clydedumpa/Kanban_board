import type { BoardData } from "@/lib/kanban";
import type { BoardAssistantMessage } from "@/components/BoardAssistantSidebar";

type SessionResponse = {
  authenticated: boolean;
  username: string | null;
};

export type ConversationMessage = {
  role: "user" | "assistant";
  content: string;
};

export type BoardAssistantResponse = {
  assistantMessage: string;
  board: BoardData;
  boardUpdated: boolean;
  model: string;
};

type RequestOptions = RequestInit & {
  detailFallback?: string;
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function requestJson<T>(
  input: string,
  options: RequestOptions = {}
): Promise<T> {
  const { detailFallback = "Request failed.", headers, ...init } = options;
  const response = await fetch(input, {
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...headers,
    },
    ...init,
  });

  const hasJsonBody = response.headers.get("content-type")?.includes("application/json");
  const payload = hasJsonBody ? await response.json() : null;

  if (!response.ok) {
    const message =
      typeof payload === "object" &&
      payload !== null &&
      "detail" in payload &&
      typeof payload.detail === "string"
        ? payload.detail
        : detailFallback;
    throw new ApiError(message, response.status);
  }

  return payload as T;
}

export const api = {
  getSession: () =>
    requestJson<SessionResponse>("/api/session", {
      method: "GET",
      detailFallback: "Unable to load session.",
    }),
  login: (username: string, password: string) =>
    requestJson<SessionResponse>("/api/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
      detailFallback: "Sign-in failed.",
    }),
  register: (username: string, password: string) =>
    requestJson<SessionResponse>("/api/register", {
      method: "POST",
      body: JSON.stringify({ username, password }),
      detailFallback: "Account creation failed.",
    }),
  logout: () =>
    requestJson<SessionResponse>("/api/logout", {
      method: "POST",
      body: JSON.stringify({}),
      detailFallback: "Logout failed.",
    }),
  getBoard: () =>
    requestJson<BoardData>("/api/board", {
      method: "GET",
      detailFallback: "Unable to load board.",
    }),
  renameColumn: (columnId: string, title: string) =>
    requestJson<BoardData>(`/api/board/columns/${columnId}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
      detailFallback: "Unable to rename column.",
    }),
  createCard: (columnId: string, title: string, details: string) =>
    requestJson<BoardData>("/api/board/cards", {
      method: "POST",
      body: JSON.stringify({
        column_id: columnId,
        title,
        details,
      }),
      detailFallback: "Unable to create card.",
    }),
  updateCard: (cardId: string, title: string, details: string) =>
    requestJson<BoardData>(`/api/board/cards/${cardId}`, {
      method: "PATCH",
      body: JSON.stringify({ title, details }),
      detailFallback: "Unable to update card.",
    }),
  deleteCard: (cardId: string) =>
    requestJson<BoardData>(`/api/board/cards/${cardId}`, {
      method: "DELETE",
      body: JSON.stringify({}),
      detailFallback: "Unable to delete card.",
    }),
  moveCard: (cardId: string, overId: string) =>
    requestJson<BoardData>(`/api/board/cards/${cardId}/move`, {
      method: "POST",
      body: JSON.stringify({ overId }),
      detailFallback: "Unable to move card.",
    }),
  boardAssistant: (message: string, history: ConversationMessage[]) =>
    requestJson<BoardAssistantResponse>("/api/ai/board-assistant", {
      method: "POST",
      body: JSON.stringify({ message, history }),
      detailFallback: "Unable to complete the AI request.",
    }),
  getConversation: () =>
    requestJson<BoardAssistantMessage[]>("/api/conversation", {
      method: "GET",
      detailFallback: "Unable to load conversation.",
    }).then((res) => {
      // The backend wraps messages in { messages: [...] }
      const raw = res as unknown as { messages: BoardAssistantMessage[] };
      return Array.isArray(raw?.messages) ? raw.messages : [];
    }),
  saveConversation: (messages: BoardAssistantMessage[]) =>
    requestJson<{ ok: boolean }>("/api/conversation", {
      method: "POST",
      body: JSON.stringify({ messages }),
      detailFallback: "Unable to save conversation.",
    }),
};
