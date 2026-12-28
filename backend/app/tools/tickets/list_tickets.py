from typing import Literal

from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.constants import STATUS_RESULTS_LIMIT
from app.orm import session_scope
from app.schemas import TicketStatus
from app.services import tickets as ticket_service
from app.tools.context import ToolContext
from app.tools.tickets.helpers import describe_ticket


class ListTicketsArgs(BaseModel):
    which: Literal["raised", "assigned", "both"] = Field(
        default="both",
        description="'raised' for tickets they raised, 'assigned' for tickets assigned to them "
        "(IT support), 'both' when the question isn't clear",
    )
    status: TicketStatus | None = Field(default=None, description="Only tickets with this status")


@tool(args_schema=ListTicketsArgs)
def list_tickets(
    runtime: ToolRuntime[ToolContext],
    which: Literal["raised", "assigned", "both"] = "both",
    status: TicketStatus | None = None,
) -> str:
    """IT tickets the employee raised and/or that are assigned to them, with status and
    assignee, newest first. The ticket_id is only for calling get_ticket; never show it to
    the employee."""
    user = runtime.context.user
    with session_scope():  # the request's DB session is closed by now
        tickets = ticket_service.list_tickets(user)
    raised = which in ("raised", "both")
    assigned = which in ("assigned", "both")
    tickets = [
        t
        for t in tickets
        if (
            (raised and t.creator.id == user.id)
            or (assigned and t.assignee is not None and t.assignee.id == user.id)
        )
        and (status is None or t.status == status)
    ]
    if not tickets:
        return "No IT tickets found."
    return "\n".join(
        f"- [ticket_id: {t.id}] {describe_ticket(t, user.id)}"
        for t in tickets[:STATUS_RESULTS_LIMIT]
    )
