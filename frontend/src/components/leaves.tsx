import { Badge } from "@/components/ui";
import type { LeaveStatus } from "@/lib/api";

const STATUS_TONE = { pending: "neutral", approved: "green", rejected: "red", cancelled: "neutral" } as const;

export function formatDay(s: string) {
  return new Date(`${s}T00:00:00`).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function LeaveStatusBadge({ status }: { status: LeaveStatus }) {
  return <Badge tone={STATUS_TONE[status]}>{status}</Badge>;
}
