"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { ChatHistory } from "@/components/ChatHistory";
import { DocumentViewer } from "@/components/DocumentViewer";
import { Button, ErrorText, inputClass } from "@/components/ui";
import { api, chatStream, type Chat, type ChatSource } from "@/lib/api";

type Message = {
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[] | null;
  createdAt: string;
};

/** "10:42 AM" for today, "Nov 28, 10:42 AM" for earlier days. */
function formatTime(iso: string) {
  const d = new Date(iso);
  const time = d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (d.toDateString() === new Date().toDateString()) return time;
  return `${d.toLocaleDateString(undefined, { month: "short", day: "numeric" })}, ${time}`;
}

export default function ChatPage() {
  const confirm = useConfirm();
  const [chats, setChats] = useState<Chat[]>([]);
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [viewing, setViewing] = useState<ChatSource | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const loadChats = useCallback(() => {
    api.listChats().then(setChats).catch((e) => setError(e.message));
  }, []);

  useEffect(loadChats, [loadChats]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  async function openChat(id: string) {
    setError(null);
    try {
      const chat = await api.getChat(id);
      setChatId(chat.id);
      setMessages(
        chat.messages.map((m) => ({
          role: m.role,
          content: m.content,
          sources: m.sources,
          createdAt: m.created_at,
        })),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not open chat");
    }
  }

  async function deleteChat(chat: Chat) {
    if (!(await confirm({ title: "Delete chat?", message: `"${chat.title}" will be deleted. This can't be undone.` })))
      return;
    setError(null);
    try {
      await api.deleteChat(chat.id);
      if (chat.id === chatId) newChat();
      loadChats();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete chat");
    }
  }

  function newChat() {
    setChatId(null);
    setMessages([]);
    setViewing(null);
    setError(null);
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;

    const now = new Date().toISOString();
    setMessages((ms) => [
      ...ms,
      { role: "user", content: question, createdAt: now },
      { role: "assistant", content: "", createdAt: now },
    ]);
    setInput("");
    setError(null);
    setBusy(true);
    try {
      let id = chatId;
      if (!id) {
        id = (await api.createChat()).id;
        setChatId(id);
      }
      for await (const ev of chatStream(id, question)) {
        if (ev.event === "token") {
          setMessages((ms) => {
            const last = ms[ms.length - 1];
            return [...ms.slice(0, -1), { ...last, content: last.content + ev.data.text }];
          });
        } else if (ev.event === "sources") {
          setMessages((ms) => [...ms.slice(0, -1), { ...ms[ms.length - 1], sources: ev.data }]);
        } else if (ev.event === "error") {
          setError(ev.data.detail);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setBusy(false);
      loadChats();
    }
  }

  return (
    <div className="flex h-[calc(100dvh-9rem)] gap-4">
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <div className="flex items-center gap-2">
          <h1 className="min-w-0 flex-1 truncate text-xl font-semibold">
            {chats.find((c) => c.id === chatId)?.title ?? "Ask AI"}
          </h1>
          <ChatHistory
            chats={chats}
            activeId={chatId}
            disabled={busy}
            onOpen={openChat}
            onDelete={deleteChat}
          />
          <Button variant="secondary" onClick={newChat} disabled={busy}>
            + New chat
          </Button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto rounded-lg border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex flex-col gap-1 ${m.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-lg px-3 py-2 text-sm whitespace-pre-wrap ${
                  m.role === "user" ? "bg-indigo-600 text-white" : "bg-neutral-100 dark:bg-neutral-800"
                }`}
              >
                {m.content || "…"}
              </div>
              {m.sources && m.sources.length > 0 && (
                <div className="flex max-w-[85%] flex-wrap gap-1">
                  {m.sources.map((s) => (
                    <button
                      key={s.document_id}
                      onClick={() => setViewing(s)}
                      className="rounded-full border border-neutral-300 px-2 py-0.5 text-xs text-neutral-600 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-800"
                    >
                      {s.title}
                    </button>
                  ))}
                </div>
              )}
              <span className="text-xs text-neutral-400">{formatTime(m.createdAt)}</span>
            </div>
          ))}
          <div ref={endRef} />
        </div>

        <ErrorText error={error} />

        <form onSubmit={send} className="flex gap-2">
          <input
            className={inputClass}
            placeholder="Type your question…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <Button type="submit" disabled={busy || !input.trim()}>
            Send
          </Button>
        </form>
      </div>

      {viewing && (
        <DocumentViewer
          docId={viewing.document_id}
          title={viewing.title}
          passages={viewing.passages}
          onClose={() => setViewing(null)}
        />
      )}
    </div>
  );
}
