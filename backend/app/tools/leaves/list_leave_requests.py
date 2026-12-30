from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.constants import LEAVES_MANAGE, STATUS_RESULTS_LIMIT
from app.orm import session_scope
from app.schemas import LeaveListParams, LeaveStatus
from app.services import leaves as leave_service
from app.tools.context import ToolContext
from app.tools.leaves.helpers import NO_MANAGE, describe_leave


class ListLeaveRequestsArgs(BaseModel):
    status: LeaveStatus | None = Field(
        default=None,
        description="Only requests with this status, e.g. 'pending' for those awaiting review",
    )


@tool(args_schema=ListLeaveRequestsArgs)
def list_leave_requests(
    runtime: ToolRuntime[ToolContext], status: LeaveStatus | None = None
) -> str:
    """For managers: all employees' leave requests. The leave_id is only for calling
    review_leave; never show it to the employee."""
    if LEAVES_MANAGE not in runtime.context.user.permissions:
        return NO_MANAGE
    with session_scope():
        leaves = leave_service.list_leave_requests(LeaveListParams(status=status))
    if not leaves:
        return "No leave requests found."
    shown = leaves[:STATUS_RESULTS_LIMIT]
    return f"Leave requests, newest first ({len(shown)} of {len(leaves)}):\n" + "\n".join(
        f"- [leave_id: {lv.id}] {lv.user.full_name}: {describe_leave(lv)}" for lv in shown
    )
