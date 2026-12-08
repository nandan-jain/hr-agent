from uuid import UUID

from fastapi import APIRouter, status

from app.models import User
from app.schemas import TicketAssign, TicketCreate, TicketRead, TicketStatusUpdate, UploaderRead
from app.security import authenticated, can_manage_tickets, can_raise_tickets
from app.services import tickets as ticket_service

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=list[TicketRead])
def list_tickets(user: User = authenticated):
    """All tickets for ticket managers; otherwise the ones you raised or are assigned."""
    return ticket_service.list_tickets(user)


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(body: TicketCreate, user: User = can_raise_tickets):
    return ticket_service.create_ticket(body, user)


@router.get("/assignees", response_model=list[UploaderRead])
def list_assignees(_: User = can_manage_tickets):
    """Active IT support users a ticket can be assigned to."""
    return ticket_service.list_assignees()


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: UUID, user: User = authenticated):
    return ticket_service.get_ticket(ticket_id, user)


@router.put("/{ticket_id}/assignee", response_model=TicketRead)
def assign_ticket(ticket_id: UUID, body: TicketAssign, user: User = can_manage_tickets):
    return ticket_service.assign_ticket(ticket_id, body, user)


@router.put("/{ticket_id}/status", response_model=TicketRead)
def update_status(ticket_id: UUID, body: TicketStatusUpdate, user: User = authenticated):
    """Assignee moves the ticket to `in_progress` or `resolved`."""
    return ticket_service.update_status(ticket_id, body, user)


@router.post("/{ticket_id}/cancel", response_model=TicketRead)
def cancel_ticket(ticket_id: UUID, user: User = authenticated):
    """The person who raised the ticket cancels it (unless it's resolved)."""
    return ticket_service.cancel_ticket(ticket_id, user)
