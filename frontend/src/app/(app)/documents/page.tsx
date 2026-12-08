"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { DocumentViewer } from "@/components/DocumentViewer";
import { Badge, Button, ErrorText, Field, inputClass, Modal, Pager } from "@/components/ui";
import { api, formatBytes, formatDate, type Doc, type Page } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const ACCEPT = ".md,.txt";

export default function DocumentsPage() {
  const { can } = useAuth();
  const confirm = useConfirm();
  const canWrite = can("documents:write");
  const [data, setData] = useState<Page<Doc> | null>(null);
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [editing, setEditing] = useState<Doc | null>(null);
  const [viewing, setViewing] = useState<Doc | null>(null);
  const [roles, setRoles] = useState<string[]>([]);

  useEffect(() => {
    if (canWrite) api.listRoles().then((rs) => setRoles(rs.map((r) => r.name))).catch(() => {});
  }, [canWrite]);

  const load = useCallback(() => {
    api.listDocs(q, page).then(setData).catch((e) => setError(e.message));
  }, [q, page]);

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load]);

  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  async function sync() {
    setSyncing(true);
    setError(null);
    setSyncMsg(null);
    try {
      const r = await api.syncDocs();
      setSyncMsg(`Synced ${r.documents} document(s) into ${r.chunks} chunks.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  }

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
        {canWrite && (
          <Button variant="secondary" disabled={syncing} onClick={sync}>
            {syncing ? "Syncing…" : "Sync to vector DB"}
          </Button>
        )}
        {canWrite && <Button onClick={() => setUploadOpen(true)}>Upload</Button>}
      </div>

      <ErrorText error={error} />
      {syncMsg && (
        <p className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-700 dark:bg-green-950/50 dark:text-green-300">
          {syncMsg}
        </p>
      )}

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Title</th>
              {canWrite && <th className="px-4 py-2.5 font-medium">Visible to</th>}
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
                {canWrite && (
                  <td className="px-4 py-2.5">
                    <div className="flex flex-wrap gap-1">
                      {d.roles.map((r) => (
                        <Badge key={r} tone={r === "admin" ? "indigo" : "neutral"}>
                          {r}
                        </Badge>
                      ))}
                    </div>
                  </td>
                )}
                <td className="px-4 py-2.5 whitespace-nowrap">{formatBytes(d.size_bytes)}</td>
                <td className="hidden px-4 py-2.5 md:table-cell">{d.uploader?.full_name ?? "—"}</td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap md:table-cell">
                  {formatDate(d.updated_at)}
                </td>
                <td className="px-4 py-2.5">
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" onClick={() => setViewing(d)}>
                      View
                    </Button>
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
                          onClick={async () => {
                            const ok = await confirm({
                              title: "Delete document?",
                              message: `"${d.title}" will be removed from the library and from chat answers.`,
                            });
                            if (ok) run(() => api.deleteDoc(d.id));
                          }}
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
                <td colSpan={canWrite ? 6 : 5}className="px-4 py-10 text-center text-neutral-500">
                  {q ? "No documents match your search." : "No documents yet."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {data && <Pager page={page} size={data.size} total={data.total} onPage={setPage} />}

      {viewing && (
        <DocumentViewer docId={viewing.id} title={viewing.title} onClose={() => setViewing(null)} />
      )}

      <Modal open={uploadOpen} title="Upload document" onClose={() => setUploadOpen(false)}>
        <UploadForm
          allRoles={roles}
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
            allRoles={roles}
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

function RolePicker({
  allRoles,
  selected,
  onChange,
}: {
  allRoles: string[];
  selected: string[];
  onChange: (roles: string[]) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium text-neutral-700 dark:text-neutral-300">Visible to roles</legend>
      <div className="flex flex-wrap gap-x-4 gap-y-1.5">
        {allRoles.map((r) => (
          <label key={r} className="flex items-center gap-1.5 text-sm">
            <input
              type="checkbox"
              checked={selected.includes(r)}
              onChange={(e) =>
                onChange(e.target.checked ? [...selected, r] : selected.filter((x) => x !== r))
              }
            />
            {r}
          </label>
        ))}
      </div>
      <p className="mt-1 text-xs text-neutral-500">
        Users who can manage documents always see every document.
      </p>
    </fieldset>
  );
}

function UploadForm({ allRoles, onDone }: { allRoles: string[]; onDone: () => void }) {
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    if (roles.length === 0) {
      setError("Pick at least one role");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.uploadDoc(file, roles, title.trim() || undefined);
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
      <RolePicker allRoles={allRoles} selected={roles} onChange={setRoles} />
      <FormActions busy={busy} label="Upload" />
    </form>
  );
}

function EditForm({ doc, allRoles, onDone }: { doc: Doc; allRoles: string[]; onDone: () => void }) {
  const [title, setTitle] = useState(doc.title);
  const [roles, setRoles] = useState<string[]>(doc.roles);
  const fileRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (roles.length === 0) {
      setError("Pick at least one role");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const file = fileRef.current?.files?.[0];
      if (file) await api.replaceDoc(doc.id, file);
      await api.updateDoc(doc.id, { title: title.trim(), roles });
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
      <RolePicker allRoles={allRoles} selected={roles} onChange={setRoles} />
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
