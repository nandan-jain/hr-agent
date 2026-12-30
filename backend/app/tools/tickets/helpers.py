from uuid import UUID

from app.schemas import TicketRead


def describe_ticket(t: TicketRead, user_id: UUID) -> str:
    return (
        f'"{t.title}", raised {t.created_at:%d %b %Y} '
        + ("by them" if t.creator.id == user_id else f"by {t.creator.full_name}")
        + f": {t.status}, "
        + (f"assigned to {t.assignee.full_name}" if t.assignee else "not assigned yet")
    )
