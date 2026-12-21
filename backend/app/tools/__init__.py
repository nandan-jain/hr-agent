"""Tools the chat agent can call. Add a tool: write it in its area's file, list it below."""

from app.tools.context import ToolContext
from app.tools.leaves import leave_status
from app.tools.policies import search_policies
from app.tools.tickets import ticket_status

TOOLS = [search_policies, leave_status, ticket_status]

__all__ = ["TOOLS", "ToolContext"]
