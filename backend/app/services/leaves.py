from datetime import date
from uuid import UUID

from fastapi import HTTPException, status

from app.models import LeaveRequest, User
from app.schemas import (
    LeaveBalance,
    LeaveCreate,
    LeaveListParams,
    LeaveRead,
    LeaveReview,
    LeaveStatus,
    LeaveType,
)
from app.utils.leaves import ALLOWANCES, leave_year, leave_year_range

# Leaves that hold dates and count against the balance
ACTIVE = [LeaveStatus.pending, LeaveStatus.approved]


def _get_leave_or_404(leave_id: UUID, **filters) -> LeaveRequest:
    leave = LeaveRequest.objects.filter(id=leave_id, **filters).first()
    if leave is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave not found")
    return leave


def _used_days(user_id: UUID, year: int) -> dict[str, int]:
    start, end = leave_year_range(year)
    leaves = LeaveRequest.objects.filter(
        user_id=user_id, status__in=ACTIVE, start_date__gte=start, start_date__lte=end
    )
    used = dict.fromkeys(ALLOWANCES, 0)
    for lv in leaves:
        used[lv.leave_type] += lv.days
    return used


def list_leaves(params: LeaveListParams, user: User) -> list[LeaveRead]:
    qs = LeaveRequest.objects.filter(user_id=user.id).order_by("-start_date", "-id")
    if params.status:
        qs = qs.filter(status=params.status)
    return [LeaveRead.model_validate(lv) for lv in qs]


def list_leave_requests(params: LeaveListParams) -> list[LeaveRead]:
    qs = LeaveRequest.objects.order_by("-created_at", "-id")
    if params.status:
        qs = qs.filter(status=params.status)
    return [LeaveRead.model_validate(lv) for lv in qs]


def get_balances(user: User) -> list[LeaveBalance]:
    used = _used_days(user.id, leave_year(date.today()))
    return [
        LeaveBalance(
            leave_type=t,
            allowance=ALLOWANCES[t],
            used=used[t],
            remaining=max(ALLOWANCES[t] - used[t], 0),
        )
        for t in LeaveType
    ]


def apply_leave(body: LeaveCreate, user: User) -> LeaveRead:
    overlapping = LeaveRequest.objects.filter(
        user_id=user.id,
        status__in=ACTIVE,
        start_date__lte=body.end_date,
        end_date__gte=body.start_date,
    )
    if overlapping.exists():
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have leave on these dates")
    days = (body.end_date - body.start_date).days + 1
    remaining = ALLOWANCES[body.leave_type] - _used_days(user.id, leave_year(body.start_date))[
        body.leave_type
    ]
    if days > remaining:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Not enough {body.leave_type} leave: {max(remaining, 0)} day(s) left, {days} requested",
        )
    leave = LeaveRequest.objects.create(
        user_id=user.id,
        leave_type=body.leave_type,
        start_date=body.start_date,
        end_date=body.end_date,
        reason=body.reason,
    )
    return LeaveRead.model_validate(leave)


def cancel_leave(leave_id: UUID, user: User) -> LeaveRead:
    """Pending leave can always be cancelled; approved leave only before it starts."""
    leave = _get_leave_or_404(leave_id, user_id=user.id)
    can_cancel = leave.status == LeaveStatus.pending or (
        leave.status == LeaveStatus.approved and leave.start_date > date.today()
    )
    if not can_cancel:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"A {leave.status} leave can't be cancelled")
    leave.status = LeaveStatus.cancelled
    return LeaveRead.model_validate(leave.save())


def review_leave(leave_id: UUID, body: LeaveReview, reviewer: User) -> LeaveRead:
    leave = _get_leave_or_404(leave_id)
    if leave.user_id == reviewer.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't review your own leave")
    if leave.status != LeaveStatus.pending:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Leave is already {leave.status}")
    leave.status = body.status
    return LeaveRead.model_validate(leave.save())
