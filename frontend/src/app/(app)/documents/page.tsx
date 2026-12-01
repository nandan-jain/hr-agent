"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button, ErrorText, Field, inputClass, Modal, Pager } from "@/components/ui";
import { api, formatBytes, formatDate, type Doc, type Page } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const ACCEPT = ".md,.txt,.pdf,.docx";

export default function DocumentsPage() {
  const { can } = useAuth();
  const canWrite = can("documents:write");
  const [data, setData] = useState<Page<Doc> | null>(null);
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [editing, setEditing] = useState<Doc | null>(null);

  const load = useCallback(() => {
    api.listDocs(q, page).then(setData).catch((e) => setError(e.message));
  }, [q, page]);

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load]);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">Documents</h1>
        <input
          className={`${inputClass} ml-auto max-w-xs`}
          placeholder="Search…"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
        />
        {canWrite && <Button onClick={() => setUploadOpen(true)}>Upload</Button>}
      </div>

      <ErrorText error={error} />

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Title</th>
              <th className="px-4 py-2.5 font-medium">Size</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Uploaded by</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Updated</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
            {data?.items.map((d) => (
              <tr key={d.id}>
                <td className="px-4 py-2.5">
                  <div className="font-medium">{d.title}</div>
                  <div className="text-xs text-neutral-500">{d.filename}</div>
                </td>
                <td className="px-4 py-2.5 whitespace-nowrap">{formatBytes(d.size_bytes)}</td>
                <td className="hidden px-4 py-2.5 md:table-cell">{d.uploader?.full_name ?? "—"}</td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap md:table-cell">
                  {formatDate(d.updated_at)}
                </td>
                <td className="px-4 py-2.5">
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" onClick={() => run(() => api.downloadDoc(d))}>
                      Download
                    </Button>
                    {canWrite && (
                      <>
                        <Button variant="ghost" onClick={() => setEditing(d)}>
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          className="text-red-600"
                          onClick={() =>
                            confirm(`Delete "${d.title}"?`) && run(() => api.deleteDoc(d.id))
                          }
                        >
                          Delete
                        </Button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {data && data.items.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-neutral-500">
                  {q ? "No documents match your search." : "No documents yet."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {data && <Pager page={page} size={data.size} total={data.total} onPage={setPage} />}

      <Modal open={uploadOpen} title="Upload document" onClose={() => setUploadOpen(false)}>
        <UploadForm
          onDone={() => {
            setUploadOpen(false);
            load();
          }}
        />
      </Modal>

      <Modal open={!!editing} title="Edit document" onClose={() => setEditing(null)}>
        {editing && (
          <EditForm
            doc={editing}
            onDone={() => {
              setEditing(null);
              load();
            }}
          />
        )}
      </Modal>
    </div>
  );
}

function UploadForm({ onDone }: { onDone: () => void }) {
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      await api.uploadDoc(file, title.trim() || undefined);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <ErrorText error={error} />
      <Field label="File">
        <input
          className={inputClass}
          type="file"
          accept={ACCEPT}
          required
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </Field>
      <Field label="Title (optional)">
        <input
          className={inputClass}
          placeholder="Defaults to the file name"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </Field>
      <FormActions busy={busy} label="Upload" />
    </form>
  );
}

function EditForm({ doc, onDone }: { doc: Doc; onDone: () => void }) {
  const [title, setTitle] = useState(doc.title);
  const fileRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const file = fileRef.current?.files?.[0];
      if (file) await api.replaceDoc(doc.id, file);
      if (title.trim() !== doc.title) await api.renameDoc(doc.id, title.trim());
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <ErrorText error={error} />
      <Field label="Title">
        <input className={inputClass} required value={title} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field label={`Replace file (current: ${doc.filename})`}>
        <input ref={fileRef} className={inputClass} type="file" accept={ACCEPT} />
      </Field>
      <FormActions busy={busy} label="Save" />
    </form>
  );
}

function FormActions({ busy, label }: { busy: boolean; label: string }) {
  return (
    <div className="flex justify-end gap-2">
      <Button type="button" variant="secondary" onClick={(e) => e.currentTarget.closest("dialog")?.close()}>
        Cancel
      </Button>
      <Button type="submit" disabled={busy}>
        {busy ? "Saving…" : label}
      </Button>
    </div>
  );
}
