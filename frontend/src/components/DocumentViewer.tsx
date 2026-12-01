"use client";

import { useEffect, useRef, useState } from "react";
import { Button, ErrorText } from "@/components/ui";
import { api, type SourcePassage } from "@/lib/api";

type Range = [number, number];

/** Where each passage sits in the text: its saved offset, or a search if the file changed. */
function findRanges(text: string, passages: SourcePassage[]): Range[] {
  const ranges: Range[] = [];
  for (const p of passages) {
    const start = text.slice(p.start, p.start + p.text.length) === p.text ? p.start : text.indexOf(p.text);
    if (start === -1) continue;
    ranges.push([start, start + p.text.length]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const merged: Range[] = [];
  for (const r of ranges) {
    const last = merged[merged.length - 1];
    if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
    else merged.push([...r]);
  }
  return merged;
}

export function DocumentViewer({
  docId,
  title,
  passages = [],
  onClose,
}: {
  docId: string;
  title: string;
  passages?: SourcePassage[];
  onClose: () => void;
}) {
  // Result of the last load, tagged with its document so a new docId shows "Loading…"
  const [loaded, setLoaded] = useState<{ docId: string; text?: string; error?: string } | null>(
    null,
  );
  const firstMark = useRef<HTMLElement>(null);

  useEffect(() => {
    api
      .getDocText(docId)
      .then((d) => setLoaded({ docId, text: d.text }))
      .catch((e) =>
        setLoaded({ docId, error: e instanceof Error ? e.message : "Could not load document" }),
      );
  }, [docId]);

  const current = loaded?.docId === docId ? loaded : null;
  const text = current?.text ?? null;
  const error = current?.error ?? null;

  const ranges = text === null ? [] : findRanges(text, passages);

  useEffect(() => {
    firstMark.current?.scrollIntoView({ block: "center" });
  }, [text, passages]);

  const parts: React.ReactNode[] = [];
  if (text !== null) {
    let pos = 0;
    ranges.forEach(([start, end], i) => {
      parts.push(text.slice(pos, start));
      parts.push(
        <mark
          key={start}
          ref={i === 0 ? firstMark : undefined}
          className="rounded bg-yellow-200 text-inherit dark:bg-yellow-700/60"
        >
          {text.slice(start, end)}
        </mark>,
      );
      pos = end;
    });
    parts.push(text.slice(pos));
  }

  return (
    <aside className="fixed inset-y-0 right-0 z-40 flex w-full max-w-xl flex-col border-l border-neutral-200 bg-white shadow-xl dark:border-neutral-800 dark:bg-neutral-900">
      <div className="flex items-center gap-2 border-b border-neutral-200 px-4 py-3 dark:border-neutral-800">
        <h2 className="min-w-0 flex-1 truncate font-semibold">{title}</h2>
        <Button variant="ghost" onClick={onClose} aria-label="Close document">
          ✕
        </Button>
      </div>
      <div className="flex-1 overflow-y-auto p-4">
        <ErrorText error={error} />
        {text === null && !error && <p className="text-sm text-neutral-500">Loading…</p>}
        {text !== null && (
          <pre className="font-sans text-sm leading-relaxed whitespace-pre-wrap">{parts}</pre>
        )}
      </div>
    </aside>
  );
}
