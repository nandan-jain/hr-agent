from uuid import UUID

from fastapi import APIRouter, status

from app.models import User
from app.schemas import PermissionRead, RoleCreate, RoleRead, RoleUpdate
from app.security import authenticated, can_manage_roles
from app.services import roles as role_service

router = APIRouter(tags=["roles"])


@router.get("/permissions", response_model=list[PermissionRead])
def list_permissions(_: User = authenticated):
    """Permissions are defined by the code (each endpoint checks one), so this list is read-only."""
    return role_service.list_permissions()


@router.get("/roles", response_model=list[RoleRead])
def list_roles(_: User = authenticated):
    return role_service.list_roles()


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleCreate, _: User = can_manage_roles):
    return role_service.create_role(body)


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: UUID, _: User = authenticated):
    return role_service.get_role(role_id)


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: UUID, body: RoleUpdate, _: User = can_manage_roles):
    return role_service.update_role(role_id, body)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: UUID, _: User = can_manage_roles):
    role_service.delete_role(role_id)
