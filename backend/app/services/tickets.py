from uuid import UUID

from fastapi import HTTPException, status

from app.models import Ticket, User
from app.orm import Q
from app.schemas import (
    TicketAssign,
    TicketCreate,
    TicketRead,
    TicketStatus,
    TicketStatusUpdate,
    UploaderRead,
)

MANAGE = "tickets:manage"
IT_ROLE = "it_support"  # only users with this role can be assigned tickets
CLOSED = (TicketStatus.resolved, TicketStatus.cancelled)


def _ensure_not_closed(ticket: Ticket) -> None:
    if ticket.status in CLOSED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Ticket is already {ticket.status}")


def _get_ticket_or_404(ticket_id: UUID, user: User) -> Ticket:
    qs = Ticket.objects.filter(id=ticket_id)
    if MANAGE not in user.permissions:
        qs = qs.filter(Q(created_by=user.id) | Q(assigned_to=user.id))
    ticket = qs.first()
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    return ticket


def list_tickets(user: User) -> list[TicketRead]:
    """Ticket managers see all tickets; others see the ones they raised or are assigned."""
    qs = Ticket.objects.order_by("-created_at", "-id")
    if MANAGE not in user.permissions:
        qs = qs.filter(Q(created_by=user.id) | Q(assigned_to=user.id))
    return [TicketRead.model_validate(t) for t in qs]


def get_ticket(ticket_id: UUID, user: User) -> TicketRead:
    return TicketRead.model_validate(_get_ticket_or_404(ticket_id, user))


def create_ticket(body: TicketCreate, user: User) -> TicketRead:
    ticket = Ticket.objects.create(
        title=body.title, description=body.description, created_by=user.id
    )
    return TicketRead.model_validate(ticket)


def list_assignees() -> list[UploaderRead]:
    users = User.objects.filter(is_active=True, role__name=IT_ROLE).order_by("full_name")
    return [UploaderRead.model_validate(u) for u in users]


def assign_ticket(ticket_id: UUID, body: TicketAssign, user: User) -> TicketRead:
    ticket = _get_ticket_or_404(ticket_id, user)
    _ensure_not_closed(ticket)
    if not User.objects.filter(id=body.assignee_id, is_active=True, role__name=IT_ROLE).exists():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Tickets can only be assigned to active IT support users"
        )
    ticket.assigned_to = body.assignee_id
    return TicketRead.model_validate(ticket.save())


def update_status(ticket_id: UUID, body: TicketStatusUpdate, user: User) -> TicketRead:
    """The assignee (or a ticket manager) moves the ticket to in progress or resolved."""
    ticket = _get_ticket_or_404(ticket_id, user)
    if ticket.assigned_to != user.id and MANAGE not in user.permissions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the assignee can update the status")
    _ensure_not_closed(ticket)
    if ticket.assigned_to is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Assign the ticket first")
    ticket.status = body.status
    return TicketRead.model_validate(ticket.save())


def cancel_ticket(ticket_id: UUID, user: User) -> TicketRead:
    ticket = _get_ticket_or_404(ticket_id, user)
    if ticket.created_by != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the person who raised it can cancel")
    _ensure_not_closed(ticket)
    ticket.status = TicketStatus.cancelled
    return TicketRead.model_validate(ticket.save())
