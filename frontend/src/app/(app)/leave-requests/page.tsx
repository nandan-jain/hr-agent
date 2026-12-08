"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { formatDay, LeaveStatusBadge } from "@/components/leaves";
import { Badge, Button, ErrorText, inputClass } from "@/components/ui";
import { api, type Leave } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LeaveRequestsPage() {
  const { user: me, can } = useAuth();
  const canManage = can("leaves:manage");
  const router = useRouter();
  const [leaves, setLeaves] = useState<Leave[] | null>(null);
  const [status, setStatus] = useState("pending");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!canManage) router.replace("/chat");
  }, [canManage, router]);

  const load = useCallback(() => {
    api.listLeaveRequests(status).then(setLeaves).catch((e) => setError(e.message));
  }, [status]);

  useEffect(() => {
    if (canManage) load();
  }, [load, canManage]);

  async function review(l: Leave, decision: "approved" | "rejected") {
    setError(null);
    try {
      await api.reviewLeave(l.id, decision);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed");
    }
  }

  if (!canManage) return null;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-semibold">Leave requests</h1>
        <select className={`${inputClass} ml-auto max-w-40`} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="cancelled">Cancelled</option>
          <option value="">All</option>
        </select>
      </div>

      <ErrorText error={error} />

      <div className="overflow-x-auto rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <table className="w-full text-sm">
          <thead className="border-b border-neutral-200 text-left text-neutral-500 dark:border-neutral-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Employee</th>
              <th className="px-4 py-2.5 font-medium">Type</th>
              <th className="px-4 py-2.5 font-medium">Dates</th>
              <th className="px-4 py-2.5 font-medium">Days</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="hidden px-4 py-2.5 font-medium md:table-cell">Reason</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 dark:divide-neutral-800">
            {leaves?.map((l) => (
              <tr key={l.id}>
                <td className="px-4 py-2.5 font-medium whitespace-nowrap">{l.user.full_name}</td>
                <td className="px-4 py-2.5">
                  <Badge tone="indigo">{l.leave_type}</Badge>
                </td>
                <td className="px-4 py-2.5 whitespace-nowrap">
                  {formatDay(l.start_date)} – {formatDay(l.end_date)}
                </td>
                <td className="px-4 py-2.5">{l.days}</td>
                <td className="px-4 py-2.5">
                  <LeaveStatusBadge status={l.status} />
                </td>
                <td className="hidden px-4 py-2.5 text-neutral-600 md:table-cell dark:text-neutral-400">
                  {l.reason ?? "—"}
                </td>
                <td className="px-4 py-2.5">
                  {l.status === "pending" && l.user.id !== me?.id && (
                    <div className="flex justify-end gap-1">
                      <Button variant="ghost" className="text-green-700" onClick={() => review(l, "approved")}>
                        Approve
                      </Button>
                      <Button variant="ghost" className="text-red-600" onClick={() => review(l, "rejected")}>
                        Reject
                      </Button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
            {leaves?.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-neutral-500">
                  No leave requests.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
