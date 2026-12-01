"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button, ErrorText, inputClass } from "@/components/ui";
import { api, chatStream, type Chat } from "@/lib/api";

type Message = { role: "user" | "assistant"; content: string };

export default function ChatPage() {
  const [chats, setChats] = useState<Chat[]>([]);
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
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
      setMessages(chat.messages.map(({ role, content }) => ({ role, content })));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not open chat");
    }
  }

  async function deleteChat(chat: Chat) {
    if (!confirm(`Delete "${chat.title}"? This can't be undone.`)) return;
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
    setError(null);
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;

    setMessages((ms) => [...ms, { role: "user", content: question }, { role: "assistant", content: "" }]);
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
      <aside className="flex w-36 shrink-0 flex-col gap-2 sm:w-56">
        <Button variant="secondary" onClick={newChat} disabled={busy}>
          New chat
        </Button>
        <nav className="flex-1 space-y-1 overflow-y-auto">
          {chats.map((c) => (
            <div
              key={c.id}
              className={`flex items-center rounded-md ${
                c.id === chatId
                  ? "bg-neutral-200 dark:bg-neutral-800"
                  : "hover:bg-neutral-100 dark:hover:bg-neutral-900"
              }`}
            >
              <button
                onClick={() => openChat(c.id)}
                disabled={busy}
                className="min-w-0 flex-1 truncate px-3 py-2 text-left text-sm"
              >
                {c.title}
              </button>
              <button
                onClick={() => deleteChat(c)}
                disabled={busy}
                title="Delete chat"
                aria-label={`Delete chat "${c.title}"`}
                className="px-2 py-2 text-neutral-400 hover:text-red-600"
              >
                ×
              </button>
            </div>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <h1 className="text-xl font-semibold">Ask about HR policies</h1>

        <div className="flex-1 space-y-4 overflow-y-auto rounded-lg border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div
                className={`max-w-[85%] rounded-lg px-3 py-2 text-sm whitespace-pre-wrap ${
                  m.role === "user" ? "bg-indigo-600 text-white" : "bg-neutral-100 dark:bg-neutral-800"
                }`}
              >
                {m.content || "…"}
              </div>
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
    </div>
  );
}
