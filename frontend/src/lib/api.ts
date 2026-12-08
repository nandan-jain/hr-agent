export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "rag_token";

export type Role = string;

export type Permission = { code: string; description: string | null };

export type RoleInfo = {
  id: string;
  name: string;
  description: string | null;
  is_system: boolean;
  permissions: string[];
  user_count: number;
};

export type RoleInput = { name: string; description: string; permissions: string[] };

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  permissions: string[];
  is_active: boolean;
  created_at: string;
};

export type Doc = {
  id: string;
  title: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  uploader: { id: string; full_name: string } | null;
  roles: string[];
  created_at: string;
  updated_at: string;
};

export type SyncResult = { documents: number; chunks: number };

export type Chat = { id: string; title: string; created_at: string; updated_at: string };
export type SourcePassage = { start: number; text: string };
export type ChatSource = { document_id: string; title: string; passages: SourcePassage[] };
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: ChatSource[] | null;
  created_at: string;
};
export type DocumentText = { id: string; title: string; text: string };
export type ChatDetail = Chat & { messages: ChatMessage[] };

export type ChatEvent =
  | { event: "token"; data: { text: string } }
  | { event: "sources"; data: ChatSource[] }
  | { event: "error"; data: { detail: string } };

export type UserRef = { id: string; full_name: string };
export type LeaveType = "casual" | "sick" | "earned" | "unpaid";
export type LeaveStatus = "pending" | "approved" | "rejected" | "cancelled";
export type Leave = {
  id: string;
  user: UserRef;
  leave_type: LeaveType;
  status: LeaveStatus;
  start_date: string;
  end_date: string;
  days: number;
  reason: string | null;
  created_at: string;
};
export type LeaveBalance = { leave_type: LeaveType; allowance: number; used: number; remaining: number };
export type LeaveInput = { leave_type: LeaveType; start_date: string; end_date: string; reason: string };

export type TicketStatus = "open" | "in_progress" | "resolved" | "cancelled";
export type Ticket = {
  id: string;
  status: TicketStatus;
  title: string;
  description: string;
  creator: UserRef;
  assignee: UserRef | null;
  created_at: string;
  updated_at: string;
};

export type Page<T> = { items: T[]; total: number; page: number; size: number };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {}
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_URL}/v1${path}`, { ...init, headers });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      message =
        typeof body.detail === "string"
          ? body.detail
          : (body.detail?.[0]?.msg ?? message);
    } catch {}
    if (res.status === 401) window.dispatchEvent(new Event("auth:expired"));
    throw new ApiError(res.status, message);
  }
  return res;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request(path, init);
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  login: (email: string, password: string) =>
    json<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => json<User>("/auth/me"),

  listUsers: (q = "", page = 1) =>
    json<Page<User>>(`/users?${new URLSearchParams({ q, page: String(page) })}`),
  createUser: (body: { email: string; full_name: string; password: string; role: Role }) =>
    json<User>("/users", { method: "POST", body: JSON.stringify(body) }),
  updateUser: (
    id: string,
    body: Partial<{ full_name: string; password: string; role: Role; is_active: boolean }>,
  ) => json<User>(`/users/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteUser: (id: string) => json<void>(`/users/${id}`, { method: "DELETE" }),

  listPermissions: () => json<Permission[]>("/permissions"),
  listRoles: () => json<RoleInfo[]>("/roles"),
  createRole: (body: RoleInput) =>
    json<RoleInfo>("/roles", { method: "POST", body: JSON.stringify(body) }),
  updateRole: (id: string, body: Partial<RoleInput>) =>
    json<RoleInfo>(`/roles/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteRole: (id: string) => json<void>(`/roles/${id}`, { method: "DELETE" }),

  listDocs: (q = "", page = 1) =>
    json<Page<Doc>>(`/documents?${new URLSearchParams({ q, page: String(page) })}`),
  uploadDoc: (file: File, roles: string[], title?: string) => {
    const form = new FormData();
    form.append("file", file);
    roles.forEach((r) => form.append("roles", r));
    if (title) form.append("title", title);
    return json<Doc>("/documents", { method: "POST", body: form });
  },
  updateDoc: (id: string, body: { title?: string; roles?: string[] }) =>
    json<Doc>(`/documents/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  replaceDoc: (id: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return json<Doc>(`/documents/${id}`, { method: "PUT", body: form });
  },
  syncDocs: () => json<SyncResult>("/documents/sync", { method: "POST" }),

  listChats: () => json<Chat[]>("/chats"),
  createChat: () => json<Chat>("/chats", { method: "POST" }),
  getChat: (id: string) => json<ChatDetail>(`/chats/${id}`),
  deleteChat: (id: string) => json<void>(`/chats/${id}`, { method: "DELETE" }),
  deleteDoc: (id: string) => json<void>(`/documents/${id}`, { method: "DELETE" }),
  getDocText: (id: string) => json<DocumentText>(`/documents/${id}/text`),
  listLeaves: () => json<Leave[]>("/leaves"),
  applyLeave: (body: LeaveInput) =>
    json<Leave>("/leaves", { method: "POST", body: JSON.stringify(body) }),

  leaveBalances: () => json<LeaveBalance[]>("/leaves/balances"),
  listLeaveRequests: (status = "") =>
    json<Leave[]>(`/leaves/requests?${new URLSearchParams(status ? { status } : {})}`),
  cancelLeave: (id: string) => json<Leave>(`/leaves/${id}/cancel`, { method: "POST" }),
  reviewLeave: (id: string, status: "approved" | "rejected") =>
    json<Leave>(`/leaves/${id}/status`, { method: "PUT", body: JSON.stringify({ status }) }),

  listTickets: () => json<Ticket[]>("/tickets"),
  createTicket: (body: { title: string; description: string }) =>
    json<Ticket>("/tickets", { method: "POST", body: JSON.stringify(body) }),
  listAssignees: () => json<UserRef[]>("/tickets/assignees"),
  assignTicket: (id: string, assignee_id: string) =>
    json<Ticket>(`/tickets/${id}/assignee`, { method: "PUT", body: JSON.stringify({ assignee_id }) }),
  updateTicketStatus: (id: string, status: "in_progress" | "resolved") =>
    json<Ticket>(`/tickets/${id}/status`, { method: "PUT", body: JSON.stringify({ status }) }),
  cancelTicket: (id: string) => json<Ticket>(`/tickets/${id}/cancel`, { method: "POST" }),
  downloadDoc: async (doc: Doc) => {
    const res = await request(`/documents/${doc.id}/download`);
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = doc.filename;
    a.click();
    URL.revokeObjectURL(url);
  },
};

/** Streams a chat answer, yielding Server-Sent Events as they arrive. */
export async function* chatStream(chatId: string, message: string): AsyncGenerator<ChatEvent> {
  const res = await request(`/chats/${chatId}/stream`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
  const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value.replace(/\r\n/g, "\n");
    let end;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      }
      if (data.length) yield { event, data: JSON.parse(data.join("\n")) } as ChatEvent;
    }
  }
}

export function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function formatDate(s: string) {
  return new Date(s).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
