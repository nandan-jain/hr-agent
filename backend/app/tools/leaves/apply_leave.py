from datetime import date

from fastapi import HTTPException
from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field, ValidationError

from app.constants import LEAVES_APPLY
from app.orm import session_scope
from app.schemas import LeaveCreate, LeaveType
from app.services import leaves as leave_service
from app.tools.context import ToolContext
from app.tools.leaves.helpers import NO_APPLY, describe_leave


class ApplyLeaveArgs(BaseModel):
    """Only the field types; LeaveCreate checks the rules inside the tool, because LangChain
    drops the message of errors that aren't about one field (e.g. end date before start date)."""

    leave_type: LeaveType
    start_date: date = Field(description="First day of leave, YYYY-MM-DD")
    end_date: date = Field(
        description="Last day of leave (included), YYYY-MM-DD; same as start_date for one day"
    )
    reason: str | None = Field(default=None, description="Only if the employee gave one")


@tool(args_schema=ApplyLeaveArgs)
def apply_leave(
    runtime: ToolRuntime[ToolContext],
    leave_type: LeaveType,
    start_date: date,
    end_date: date,
    reason: str | None = None,
) -> str:
    """Apply for leave for the employee."""
    user = runtime.context.user
    if LEAVES_APPLY not in user.permissions:
        return NO_APPLY
    try:
        body = LeaveCreate(
            leave_type=leave_type, start_date=start_date, end_date=end_date, reason=reason
        )
        with session_scope():
            leave = leave_service.apply_leave(body, user)
    except ValidationError as e:
        return "Leave not applied: " + "; ".join(err["msg"] for err in e.errors())
    except HTTPException as e:
        return f"Leave not applied: {e.detail}"
    return f"Leave applied: {describe_leave(leave)}"
