"""it_support role

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08 15:00:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "it_support"
DESCRIPTION = "Handles IT tickets; the only users tickets can be assigned to"
PERMISSIONS = ["documents:read", "leaves:apply", "tickets:raise"]


def upgrade() -> None:
    """Upgrade schema."""
    conn = op.get_bind()
    role_id = uuid.uuid7()
    op.bulk_insert(
        sa.table(
            "roles",
            sa.column("id", sa.Uuid()),
            sa.column("name"),
            sa.column("description"),
            sa.column("is_system", sa.Boolean()),
        ),
        [{"id": role_id, "name": ROLE, "description": DESCRIPTION, "is_system": True}],
    )
    perm_ids = conn.scalars(
        sa.text("SELECT id FROM permissions WHERE code IN :codes").bindparams(
            sa.bindparam("codes", PERMISSIONS, expanding=True)
        )
    ).all()
    op.bulk_insert(
        sa.table("role_permissions", sa.column("role_id", sa.Uuid()), sa.column("permission_id", sa.Uuid())),
        [{"role_id": role_id, "permission_id": p} for p in perm_ids],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Users on this role move to viewer so the role can be removed
    op.execute(
        sa.text(
            "UPDATE users SET role_id = (SELECT id FROM roles WHERE name = 'viewer') "
            "WHERE role_id = (SELECT id FROM roles WHERE name = :r)"
        ).bindparams(r=ROLE)
    )
    op.execute(sa.text("DELETE FROM roles WHERE name = :r").bindparams(r=ROLE))
