from uuid import UUID

from fastapi import HTTPException
from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.constants import LEAVES_APPLY
from app.orm import session_scope
from app.services import leaves as leave_service
from app.tools.context import ToolContext
from app.tools.leaves.helpers import NO_APPLY, describe_leave


class CancelLeaveArgs(BaseModel):
    leave_id: UUID = Field(description="The leave_id from leave_status")


@tool(args_schema=CancelLeaveArgs)
def cancel_leave(runtime: ToolRuntime[ToolContext], leave_id: UUID) -> str:
    """Cancel one of the employee's own leaves. Get the leave_id from leave_status first."""
    user = runtime.context.user
    if LEAVES_APPLY not in user.permissions:
        return NO_APPLY
    try:
        with session_scope():
            leave = leave_service.cancel_leave(leave_id, user)
    except HTTPException as e:
        return f"Leave not cancelled: {e.detail}"
    return f"Leave cancelled: {describe_leave(leave)}"
