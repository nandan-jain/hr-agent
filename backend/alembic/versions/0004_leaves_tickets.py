"""leaves and IT tickets

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08 12:00:00

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERMISSIONS = {
    "leaves:apply": "Apply for leave and view own leaves",
    "tickets:raise": "Raise IT tickets",
    "tickets:manage": "View all IT tickets and assign them",
}
# Built-in roles that get each new permission
GRANTS = {
    "admin": list(PERMISSIONS),
    "viewer": ["leaves:apply", "tickets:raise"],
}


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('leave_requests',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('leave_type', sa.String(length=32), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_leave_requests_user_id'), 'leave_requests', ['user_id'], unique=False)
    op.create_table('tickets',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('assigned_to', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['assigned_to'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_tickets_assigned_to'), 'tickets', ['assigned_to'], unique=False)
    op.create_index(op.f('ix_tickets_created_by'), 'tickets', ['created_by'], unique=False)
    seed()


def seed() -> None:
    conn = op.get_bind()
    perm_ids = {code: uuid.uuid7() for code in PERMISSIONS}
    op.bulk_insert(
        sa.table("permissions", sa.column("id", sa.Uuid()), sa.column("code"), sa.column("description")),
        [{"id": perm_ids[c], "code": c, "description": d} for c, d in PERMISSIONS.items()],
    )
    rows = []
    for role, codes in GRANTS.items():
        role_id = conn.scalar(sa.text("SELECT id FROM roles WHERE name = :n"), {"n": role})
        if role_id is not None:
            rows += [{"role_id": role_id, "permission_id": perm_ids[c]} for c in codes]
    op.bulk_insert(
        sa.table("role_permissions", sa.column("role_id", sa.Uuid()), sa.column("permission_id", sa.Uuid())),
        rows,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        sa.text("DELETE FROM permissions WHERE code IN :codes").bindparams(
            sa.bindparam("codes", list(PERMISSIONS), expanding=True)
        )
    )
    op.drop_index(op.f('ix_tickets_created_by'), table_name='tickets')
    op.drop_index(op.f('ix_tickets_assigned_to'), table_name='tickets')
    op.drop_table('tickets')
    op.drop_index(op.f('ix_leave_requests_user_id'), table_name='leave_requests')
    op.drop_table('leave_requests')
