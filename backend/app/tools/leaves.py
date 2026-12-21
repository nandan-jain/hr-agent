from typing import Literal

from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.constants import LEAVES_APPLY, STATUS_RESULTS_LIMIT
from app.orm import session_scope
from app.schemas import LeaveListParams, LeaveStatus
from app.services import leaves as leave_service
from app.tools.context import ToolContext


class LeaveStatusArgs(BaseModel):
    show: Literal["requests", "balance", "both"] = Field(
        default="both",
        description="'requests' for their leave requests and status, 'balance' for days left "
        "per leave type, 'both' when the question isn't clear",
    )
    status: LeaveStatus | None = Field(
        default=None, description="Only requests with this status (for 'requests' / 'both')"
    )


@tool(args_schema=LeaveStatusArgs)
def leave_status(
    runtime: ToolRuntime[ToolContext],
    show: Literal["requests", "balance", "both"] = "both",
    status: LeaveStatus | None = None,
) -> str:
    """The employee's own leave requests (dates, status) and/or leave balance (days left
    per leave type this leave year)."""
    user = runtime.context.user
    if LEAVES_APPLY not in user.permissions:
        return "This employee can't apply for leave."
    parts = []
    with session_scope():  # the request's DB session is closed by now
        if show in ("requests", "both"):
            leaves = leave_service.list_leaves(LeaveListParams(status=status), user)
            lines = [
                f"- {lv.leave_type} leave, {lv.start_date:%d %b %Y} to {lv.end_date:%d %b %Y} "
                f"({lv.days} day(s)): {lv.status}" + (f". Reason: {lv.reason}" if lv.reason else "")
                for lv in leaves[:STATUS_RESULTS_LIMIT]
            ]
            parts.append("Leave requests, newest first:\n" + ("\n".join(lines) or "None"))
        if show in ("balance", "both"):
            lines = [
                f"- {b.leave_type}: {b.remaining} of {b.allowance} days left "
                f"({b.used} approved or pending)"
                for b in leave_service.get_balances(user)
            ]
            parts.append("Leave balance this leave year:\n" + "\n".join(lines))
    return "\n\n".join(parts)
