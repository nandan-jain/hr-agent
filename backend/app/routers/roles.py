from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.models import Permission, Role, User
from app.schemas import PermissionRead, RoleCreate, RoleRead, RoleUpdate
from app.security import CurrentUser, DbSession, require

router = APIRouter(tags=["roles"])
can_manage = require("roles:manage")

ADMIN_ROLE = "admin"


def to_read(db: DbSession, role: Role) -> RoleRead:
    count = db.scalar(select(func.count()).where(User.role_id == role.id)) or 0
    return RoleRead(
        id=role.id,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        permissions=sorted(p.code for p in role.permissions),
        user_count=count,
    )


def resolve_permissions(db: DbSession, codes: list[str]) -> list[Permission]:
    perms = db.scalars(select(Permission).where(Permission.code.in_(codes))).all()
    unknown = set(codes) - {p.code for p in perms}
    if unknown:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown permissions: {', '.join(sorted(unknown))}"
        )
    return list(perms)


def get_role_or_404(db: DbSession, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    return role


def ensure_name_free(db: DbSession, name: str, exclude_id: int | None = None) -> None:
    existing = db.scalar(select(Role).where(Role.name == name))
    if existing and existing.id != exclude_id:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Role '{name}' already exists")


@router.get("/permissions", response_model=list[PermissionRead])
def list_permissions(db: DbSession, _: CurrentUser):
    """Permissions are defined by the code (each endpoint checks one), so this list is read-only."""
    return db.scalars(select(Permission).order_by(Permission.code)).all()


@router.get("/roles", response_model=list[RoleRead])
def list_roles(db: DbSession, _: CurrentUser):
    roles = db.scalars(select(Role).order_by(Role.is_system.desc(), Role.name)).all()
    return [to_read(db, r) for r in roles]


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleCreate, db: DbSession, _=can_manage):
    ensure_name_free(db, body.name)
    role = Role(
        name=body.name,
        description=body.description,
        permissions=resolve_permissions(db, body.permissions),
    )
    db.add(role)
    db.commit()
    db.refresh(role)
    return to_read(db, role)


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: int, db: DbSession, _: CurrentUser):
    return to_read(db, get_role_or_404(db, role_id))


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: int, body: RoleUpdate, db: DbSession, _=can_manage):
    role = get_role_or_404(db, role_id)
    if body.name is not None and body.name != role.name:
        if role.is_system:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Built-in roles can't be renamed")
        ensure_name_free(db, body.name, exclude_id=role.id)
        role.name = body.name
    if body.description is not None:
        role.description = body.description
    if body.permissions is not None:
        if role.name == ADMIN_ROLE:
            # Keeps at least one role able to manage users and roles (no lockout)
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "The admin role always has every permission"
            )
        role.permissions = resolve_permissions(db, body.permissions)
    db.commit()
    db.refresh(role)
    return to_read(db, role)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: int, db: DbSession, _=can_manage):
    role = get_role_or_404(db, role_id)
    if role.is_system:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Built-in roles can't be deleted")
    if db.scalar(select(func.count()).where(User.role_id == role.id)):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role is assigned to users; move them to another role first"
        )
    db.delete(role)
    db.commit()
