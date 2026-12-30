from langchain.tools import ToolRuntime, tool

from app.constants import TICKETS_RAISE
from app.orm import session_scope
from app.schemas import TicketCreate
from app.services import tickets as ticket_service
from app.tools.context import ToolContext
from app.tools.tickets.helpers import describe_ticket


@tool(args_schema=TicketCreate)
def raise_ticket(runtime: ToolRuntime[ToolContext], title: str, description: str) -> str:
    """Raise an IT ticket for the employee: a short title and a description of the problem."""
    user = runtime.context.user
    if TICKETS_RAISE not in user.permissions:
        return "This employee can't raise IT tickets."
    with session_scope():
        ticket = ticket_service.create_ticket(
            TicketCreate(title=title, description=description), user
        )
    return f"Ticket raised: {describe_ticket(ticket, user.id)}"
