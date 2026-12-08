from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.models import User
from app.schemas import LeaveBalance, LeaveCreate, LeaveListParams, LeaveRead, LeaveReview
from app.security import can_apply_leave, can_manage_leaves
from app.services import leaves as leave_service

router = APIRouter(prefix="/leaves", tags=["leaves"])


@router.get("", response_model=list[LeaveRead])
def list_leaves(params: Annotated[LeaveListParams, Query()], user: User = can_apply_leave):
    """The current user's leaves, latest first."""
    return leave_service.list_leaves(params, user)


@router.post("", response_model=LeaveRead, status_code=status.HTTP_201_CREATED)
def apply_leave(body: LeaveCreate, user: User = can_apply_leave):
    return leave_service.apply_leave(body, user)


@router.get("/balances", response_model=list[LeaveBalance])
def get_balances(user: User = can_apply_leave):
    """The current user's balance per leave type for the current leave year (April to March)."""
    return leave_service.get_balances(user)


@router.get("/requests", response_model=list[LeaveRead])
def list_leave_requests(params: Annotated[LeaveListParams, Query()], _: User = can_manage_leaves):
    """Every employee's leaves, for approvers."""
    return leave_service.list_leave_requests(params)


@router.post("/{leave_id}/cancel", response_model=LeaveRead)
def cancel_leave(leave_id: UUID, user: User = can_apply_leave):
    return leave_service.cancel_leave(leave_id, user)


@router.put("/{leave_id}/status", response_model=LeaveRead)
def review_leave(leave_id: UUID, body: LeaveReview, user: User = can_manage_leaves):
    """Approve or reject a pending leave."""
    return leave_service.review_leave(leave_id, body, user)
