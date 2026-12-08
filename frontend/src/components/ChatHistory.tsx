"use client";

import { useEffect, useRef, useState } from "react";
import { Button, inputClass } from "@/components/ui";
import type { Chat } from "@/lib/api";

const DAY = 24 * 60 * 60 * 1000;

/** Today, Yesterday, Previous 7 days or Older, by when the chat was last used. */
function groupOf(iso: string) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const t = new Date(iso).getTime();
  if (t >= today.getTime()) return "Today";
  if (t >= today.getTime() - DAY) return "Yesterday";
  if (t >= today.getTime() - 7 * DAY) return "Previous 7 days";
  return "Older";
}

export function ChatHistory({
  chats,
  activeId,
  disabled,
  onOpen,
  onDelete,
}: {
  chats: Chat[];
  activeId: string | null;
  disabled?: boolean;
  onOpen: (id: string) => void;
  onDelete: (chat: Chat) => void;
}) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const ref = useRef<HTMLDivElement>(null);

  // Close on outside click or Escape
  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const term = q.trim().toLowerCase();
  const filtered = term ? chats.filter((c) => c.title.toLowerCase().includes(term)) : chats;
  // chats arrive newest first, so groups come out in order
  const groups: { label: string; items: Chat[] }[] = [];
  for (const c of filtered) {
    const label = groupOf(c.updated_at);
    const last = groups[groups.length - 1];
    if (last?.label === label) last.items.push(c);
    else groups.push({ label, items: [c] });
  }

  return (
    <div ref={ref} className="relative">
      <Button variant="secondary" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        History
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </Button>

      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 rounded-lg border border-neutral-200 bg-white shadow-lg dark:border-neutral-800 dark:bg-neutral-900">
          <div className="border-b border-neutral-200 p-2 dark:border-neutral-800">
            <input
              autoFocus
              className={inputClass}
              placeholder="Search chats"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <div className="max-h-80 overflow-y-auto p-1">
            {groups.map((g) => (
              <div key={g.label} className="py-1">
                <div className="px-3 py-1 text-xs font-medium text-neutral-400">{g.label}</div>
                {g.items.map((c) => (
                  <div
                    key={c.id}
                    className={`group flex items-center rounded-md ${
                      c.id === activeId
                        ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                        : "hover:bg-neutral-100 dark:hover:bg-neutral-800"
                    }`}
                  >
                    <button
                      disabled={disabled}
                      onClick={() => {
                        onOpen(c.id);
                        setOpen(false);
                      }}
                      className="min-w-0 flex-1 truncate px-3 py-2 text-left text-sm"
                    >
                      {c.title}
                    </button>
                    <button
                      disabled={disabled}
                      onClick={() => onDelete(c)}
                      title="Delete chat"
                      aria-label={`Delete chat "${c.title}"`}
                      className="px-2 py-2 text-neutral-400 opacity-0 group-hover:opacity-100 hover:text-red-600 focus:opacity-100"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            ))}
            {filtered.length === 0 && (
              <p className="px-3 py-6 text-center text-sm text-neutral-500">
                {term ? "No chats match your search." : "Your chats will appear here."}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
