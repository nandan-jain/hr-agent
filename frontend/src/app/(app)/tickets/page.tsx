"use client";

import { useCallback, useEffect, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { Badge, Button, ErrorText, Field, inputClass, Modal } from "@/components/ui";
import { api, formatDate, type Ticket, type UserRef } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STATUS_TONE = { open: "neutral", in_progress: "indigo", resolved: "green", cancelled: "red" } as const;
const isClosed = (t: Ticket) => t.status === "resolved" || t.status === "cancelled";

export default function TicketsPage() {
  const { user: me, can } = useAuth();
  const confirm = useConfirm();
  const canRaise = can("tickets:raise");
  const canManage = can("tickets:manage");
  const [tickets, setTickets] = useState<Ticket[] | null>(null);
  const [assignees, setAssignees] = useState<UserRef[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [raising, setRaising] = useState(false);

  const load = useCallback(() => {
    api.listTickets().then(setTickets).catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  useEffect(() => {
    if (canManage) api.listAssignees().then(setAssignees).catch(() => {});
  }, [canManage]);

  async function run(t: Ticket, action: () => Promise<Ticket>) {
    setError(null);
    try {
      const updated = await action();
      setTickets((ts) => ts?.map((x) => (x.id === t.id ? updated : x)) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed");
    }
  }

  const assign = (t: Ticket, assigneeId: string) => run(t, () => api.assignTicket(t.id, assigneeId));
  const setStatus = (t: Ticket, status: "in_progress" | "resolved") =>
    run(t, () => api.updateTicketStatus(t.id, status));
  const cancel = async (t: Ticket) => {
    const ok = await confirm({
      title: "Cancel ticket?",
      message: `"${t.title}" will be cancelled.`,
      confirmLabel: "Cancel ticket",
    });
    if (ok) run(t, () => api.cancelTicket(t.id));
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-semibold">IT tickets</h1>
        {canRaise && (
          <Button className="ml-auto" onClick={() => setRaising(true)}>
            Raise ticket
          </Button>
        )}
      </div>

      <ErrorText error={error} />

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Ticket</th>
              <th className="px-4 py-2.5 font-medium">Raised by</th>
              <th className="px-4 py-2.5 font-medium">Assigned to</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Created</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
            {tickets?.map((t) => (
              <tr key={t.id} className="align-top">
                <td className="px-4 py-2.5">
                  <div className="font-medium">{t.title}</div>
                  <div className="text-xs whitespace-pre-wrap text-neutral-500">{t.description}</div>
                </td>
                <td className="px-4 py-2.5 whitespace-nowrap">{t.creator.full_name}</td>
                <td className="px-4 py-2.5">
                  {canManage && !isClosed(t) ? (
                    <select
                      className={`${inputClass} min-w-40`}
                      value={t.assignee?.id ?? ""}
                      onChange={(e) => assign(t, e.target.value)}
                    >
                      <option value="" disabled>
                        {assignees.length ? "Unassigned" : "No IT support users"}
                      </option>
                      {assignees.map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.full_name}
                        </option>
                      ))}
                    </select>
                  ) : t.assignee ? (
                    t.assignee.full_name
                  ) : (
                    <Badge>unassigned</Badge>
                  )}
                </td>
                <td className="px-4 py-2.5">
                  <Badge tone={STATUS_TONE[t.status]}>{t.status.replace("_", " ")}</Badge>
                </td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap md:table-cell">{formatDate(t.created_at)}</td>
                <td className="px-4 py-2.5">
                  <div className="flex justify-end gap-1">
                    {!isClosed(t) && t.assignee && (t.assignee.id === me?.id || canManage) && (
                      <>
                        {t.status === "open" && (
                          <Button variant="ghost" onClick={() => setStatus(t, "in_progress")}>
                            Start
                          </Button>
                        )}
                        <Button variant="ghost" className="text-green-700" onClick={() => setStatus(t, "resolved")}>
                          Resolve
                        </Button>
                      </>
                    )}
                    {!isClosed(t) && t.creator.id === me?.id && (
                      <Button variant="ghost" className="text-red-600" onClick={() => cancel(t)}>
                        Cancel
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {tickets?.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-neutral-500">
                  No tickets yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Modal open={raising} title="Raise IT ticket" onClose={() => setRaising(false)}>
        <TicketForm
          onDone={() => {
            setRaising(false);
            load();
          }}
        />
      </Modal>
    </div>
  );
}

function TicketForm({ onDone }: { onDone: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createTicket({ title, description });
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submit failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <ErrorText error={error} />
      <Field label="Title">
        <input className={inputClass} required maxLength={255} value={title} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field label="Description">
        <textarea
          className={inputClass}
          rows={4}
          required
          maxLength={4000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </Field>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={(e) => e.currentTarget.closest("dialog")?.close()}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          {busy ? "Submitting…" : "Submit"}
        </Button>
      </div>
    </form>
  );
}
