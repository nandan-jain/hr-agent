"""leave and ticket status

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08 13:00:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERMISSION = ("leaves:manage", "View, approve and reject everyone's leaves")


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('leave_requests', sa.Column('status', sa.String(length=16), server_default='pending', nullable=False))
    op.add_column('leave_requests', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('tickets', sa.Column('status', sa.String(length=16), server_default='open', nullable=False))

    conn = op.get_bind()
    perm_id = uuid.uuid7()
    op.bulk_insert(
        sa.table("permissions", sa.column("id", sa.Uuid()), sa.column("code"), sa.column("description")),
        [{"id": perm_id, "code": PERMISSION[0], "description": PERMISSION[1]}],
    )
    admin_id = conn.scalar(sa.text("SELECT id FROM roles WHERE name = 'admin'"))
    if admin_id is not None:
        op.bulk_insert(
            sa.table("role_permissions", sa.column("role_id", sa.Uuid()), sa.column("permission_id", sa.Uuid())),
            [{"role_id": admin_id, "permission_id": perm_id}],
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(sa.text("DELETE FROM permissions WHERE code = :c").bindparams(c=PERMISSION[0]))
    op.drop_column('tickets', 'status')
    op.drop_column('leave_requests', 'updated_at')
    op.drop_column('leave_requests', 'status')
