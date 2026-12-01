from uuid import UUID

from fastapi import APIRouter, status

from app.schemas import PermissionRead, RoleCreate, RoleRead, RoleUpdate
from app.security import CurrentUser, require
from app.services import roles as role_service

router = APIRouter(tags=["roles"])
can_manage = require("roles:manage")


@router.get("/permissions", response_model=list[PermissionRead])
def list_permissions(_: CurrentUser):
    """Permissions are defined by the code (each endpoint checks one), so this list is read-only."""
    return role_service.list_permissions()


@router.get("/roles", response_model=list[RoleRead])
def list_roles(_: CurrentUser):
    return role_service.list_roles()


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleCreate, _=can_manage):
    return role_service.create_role(body)


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: UUID, _: CurrentUser):
    return role_service.get_role(role_id)


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: UUID, body: RoleUpdate, _=can_manage):
    return role_service.update_role(role_id, body)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: UUID, _=can_manage):
    role_service.delete_role(role_id)
