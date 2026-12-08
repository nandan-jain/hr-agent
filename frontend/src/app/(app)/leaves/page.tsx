"use client";

import { useCallback, useEffect, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { Badge, Button, ErrorText, Field, inputClass, Modal } from "@/components/ui";
import { formatDay, LeaveStatusBadge } from "@/components/leaves";
import { api, type Leave, type LeaveBalance, type LeaveType } from "@/lib/api";

const TYPES: LeaveType[] = ["casual", "sick", "earned", "unpaid"];

function todayISO() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function canCancel(l: Leave) {
  return l.status === "pending" || (l.status === "approved" && l.start_date > todayISO());
}

export default function LeavesPage() {
  const confirm = useConfirm();
  const [leaves, setLeaves] = useState<Leave[] | null>(null);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);

  const load = useCallback(() => {
    api.listLeaves().then(setLeaves).catch((e) => setError(e.message));
    api.leaveBalances().then(setBalances).catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);

  async function cancel(l: Leave) {
    const ok = await confirm({
      title: "Cancel leave?",
      message: `Your ${l.leave_type} leave from ${formatDay(l.start_date)} will be cancelled.`,
      confirmLabel: "Cancel leave",
    });
    if (!ok) return;
    setError(null);
    try {
      await api.cancelLeave(l.id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cancel failed");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-semibold">My leaves</h1>
        <Button className="ml-auto" onClick={() => setApplying(true)}>
          Apply for leave
        </Button>
      </div>

      <ErrorText error={error} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {balances.map((b) => (
          <div
            key={b.leave_type}
            className="rounded-lg border border-neutral-200 bg-white p-3 dark:border-neutral-800 dark:bg-neutral-900"
          >
            <div className="text-xs font-medium text-neutral-500 capitalize">{b.leave_type}</div>
            <div className="text-2xl font-semibold">{b.remaining}</div>
            <div className="text-xs text-neutral-500">
              of {b.allowance} left · {b.used} used
            </div>
          </div>
        ))}
      </div>

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Type</th>
              <th className="px-4 py-2.5 font-medium">From</th>
              <th className="px-4 py-2.5 font-medium">To</th>
              <th className="px-4 py-2.5 font-medium">Days</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Reason</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
            {leaves?.map((l) => (
              <tr key={l.id}>
                <td className="px-4 py-2.5">
                  <Badge tone="indigo">{l.leave_type}</Badge>
                </td>
                <td className="px-4 py-2.5 whitespace-nowrap">{formatDay(l.start_date)}</td>
                <td className="px-4 py-2.5 whitespace-nowrap">{formatDay(l.end_date)}</td>
                <td className="px-4 py-2.5">{l.days}</td>
                <td className="px-4 py-2.5">
                  <LeaveStatusBadge status={l.status} />
                </td>
                <td className="hidden px-4 py-2.5 text-neutral-600 md:table-cell dark:text-neutral-400">
                  {l.reason ?? "—"}
                </td>
                <td className="px-4 py-2.5 text-right">
                  {canCancel(l) && (
                    <Button variant="ghost" className="text-red-600" onClick={() => cancel(l)}>
                      Cancel
                    </Button>
                  )}
                </td>
              </tr>
            ))}
            {leaves?.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-neutral-500">
                  No leaves applied yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Modal open={applying} title="Apply for leave" onClose={() => setApplying(false)}>
        <LeaveForm
          onDone={() => {
            setApplying(false);
            load();
          }}
        />
      </Modal>
    </div>
  );
}

function LeaveForm({ onDone }: { onDone: () => void }) {
  const [leaveType, setLeaveType] = useState<LeaveType>("casual");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.applyLeave({ leave_type: leaveType, start_date: start, end_date: end, reason });
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Apply failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <ErrorText error={error} />
      <Field label="Leave type">
        <select className={inputClass} value={leaveType} onChange={(e) => setLeaveType(e.target.value as LeaveType)}>
          {TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="From">
          <input className={inputClass} type="date" required value={start} onChange={(e) => setStart(e.target.value)} />
        </Field>
        <Field label="To">
          <input
            className={inputClass}
            type="date"
            required
            min={start}
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </Field>
      </div>
      <Field label="Reason (optional)">
        <textarea className={inputClass} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
      </Field>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" onClick={(e) => e.currentTarget.closest("dialog")?.close()}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          {busy ? "Applying…" : "Apply"}
        </Button>
      </div>
    </form>
  );
}
