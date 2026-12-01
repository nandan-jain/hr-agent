"use client";

import { useEffect, useRef, useState } from "react";
import { Button, ErrorText, inputClass } from "@/components/ui";
import { chatStream } from "@/lib/api";

type Message = { role: "user" | "assistant"; content: string };

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;

    setMessages((ms) => [...ms, { role: "user", content: question }, { role: "assistant", content: "" }]);
    setInput("");
    setError(null);
    setBusy(true);
    try {
      for await (const ev of chatStream(question)) {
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
    }
  }

  return (
    <div className="flex h-[calc(100dvh-9rem)] flex-col gap-3">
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
  );
}
