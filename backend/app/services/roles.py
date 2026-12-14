from uuid import UUID

from fastapi import HTTPException, status

from app.constants import ADMIN_ROLE
from app.models import Permission, Role, User
from app.schemas import PermissionRead, RoleCreate, RoleRead, RoleUpdate

def _to_read(role: Role) -> RoleRead:
    return RoleRead(
        id=role.id,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        permissions=sorted(p.code for p in role.permissions),
        user_count=User.objects.filter(role_id=role.id).count(),
    )


def _resolve_permissions(codes: list[str]) -> list[Permission]:
    perms = Permission.objects.filter(code__in=codes).all()
    unknown = set(codes) - {p.code for p in perms}
    if unknown:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown permissions: {', '.join(sorted(unknown))}"
        )
    return perms


def _get_role_or_404(role_id: UUID) -> Role:
    role = Role.objects.filter(id=role_id).first()
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    return role


def _ensure_name_free(name: str, exclude_id: UUID | None = None) -> None:
    qs = Role.objects.filter(name=name)
    if exclude_id is not None:
        qs = qs.exclude(id=exclude_id)
    if qs.exists():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Role '{name}' already exists")


def list_permissions() -> list[PermissionRead]:
    return [PermissionRead.model_validate(p) for p in Permission.objects.order_by("code")]


def list_roles() -> list[RoleRead]:
    return [_to_read(r) for r in Role.objects.order_by("-is_system", "name")]


def get_role(role_id: UUID) -> RoleRead:
    return _to_read(_get_role_or_404(role_id))


def create_role(body: RoleCreate) -> RoleRead:
    _ensure_name_free(body.name)
    role = Role.objects.create(
        name=body.name,
        description=body.description,
        permissions=_resolve_permissions(body.permissions),
    )
    return _to_read(role)


def update_role(role_id: UUID, body: RoleUpdate) -> RoleRead:
    role = _get_role_or_404(role_id)
    if body.name is not None and body.name != role.name:
        if role.is_system:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Built-in roles can't be renamed")
        _ensure_name_free(body.name, exclude_id=role.id)
        role.name = body.name
    if body.description is not None:
        role.description = body.description
    if body.permissions is not None:
        if role.name == ADMIN_ROLE:
            # Keeps at least one role able to manage users and roles (no lockout)
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "The admin role always has every permission"
            )
        role.permissions = _resolve_permissions(body.permissions)
    return _to_read(role.save())


def delete_role(role_id: UUID) -> None:
    role = _get_role_or_404(role_id)
    if role.is_system:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Built-in roles can't be deleted")
    if User.objects.filter(role_id=role.id).exists():
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role is assigned to users; move them to another role first"
        )
    role.delete()
