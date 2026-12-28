from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from langchain.tools import ToolRuntime, tool
from pydantic import Field

from app.constants import LEAVES_MANAGE
from app.orm import session_scope
from app.schemas import LeaveReview, LeaveStatus
from app.services import leaves as leave_service
from app.tools.context import ToolContext
from app.tools.leaves.helpers import NO_MANAGE, describe_leave


class ReviewLeaveArgs(LeaveReview):
    leave_id: UUID = Field(description="The leave_id from list_leave_requests")


@tool(args_schema=ReviewLeaveArgs)
def review_leave(
    runtime: ToolRuntime[ToolContext],
    leave_id: UUID,
    status: Literal[LeaveStatus.approved, LeaveStatus.rejected],
) -> str:
    """For managers: approve or reject an employee's pending leave request. Get the leave_id
    from list_leave_requests first."""
    user = runtime.context.user
    if LEAVES_MANAGE not in user.permissions:
        return NO_MANAGE
    try:
        with session_scope():
            leave = leave_service.review_leave(leave_id, LeaveReview(status=status), user)
    except HTTPException as e:
        return f"Leave not reviewed: {e.detail}"
    return f"Leave reviewed: {leave.user.full_name}: {describe_leave(leave)}"
