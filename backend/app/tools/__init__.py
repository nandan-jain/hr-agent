"""Tools the chat agent can call. Add a tool: write it with its args model in its own file
(shared helpers go in the area's helpers.py), then list it below."""

from app.tools.context import ToolContext
from app.tools.leaves.apply_leave import apply_leave
from app.tools.leaves.cancel_leave import cancel_leave
from app.tools.leaves.leave_status import leave_status
from app.tools.leaves.list_leave_requests import list_leave_requests
from app.tools.leaves.review_leave import review_leave
from app.tools.policies import search_policies
from app.tools.tickets.get_ticket import get_ticket
from app.tools.tickets.list_tickets import list_tickets
from app.tools.tickets.raise_ticket import raise_ticket

TOOLS = [
    search_policies,
    leave_status,
    apply_leave,
    cancel_leave,
    list_leave_requests,
    review_leave,
    list_tickets,
    raise_ticket,
    get_ticket,
]

__all__ = ["TOOLS", "ToolContext"]
