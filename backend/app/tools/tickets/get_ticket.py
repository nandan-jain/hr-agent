from uuid import UUID

from fastapi import HTTPException
from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.orm import session_scope
from app.services import tickets as ticket_service
from app.tools.context import ToolContext
from app.tools.tickets.helpers import describe_ticket


class GetTicketArgs(BaseModel):
    ticket_id: UUID = Field(description="The ticket_id from list_tickets")


@tool(args_schema=GetTicketArgs)
def get_ticket(runtime: ToolRuntime[ToolContext], ticket_id: UUID) -> str:
    """One IT ticket with its full description. Get the ticket_id from list_tickets first."""
    user = runtime.context.user
    try:
        with session_scope():
            ticket = ticket_service.get_ticket(ticket_id, user)
    except HTTPException as e:
        return f"Can't show the ticket: {e.detail}"
    return (
        f"{describe_ticket(ticket, user.id)}\nLast updated: {ticket.updated_at:%d %b %Y}\n"
        f"Description: {ticket.description}"
    )
