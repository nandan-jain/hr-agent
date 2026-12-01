"""role management

Revision ID: 9b5a53511e31
Revises: cf7fd198cf62
Create Date: 2026-12-01 13:43:30.958939

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9b5a53511e31'
down_revision: Union[str, Sequence[str], None] = 'cf7fd198cf62'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('roles', sa.Column('description', sa.String(length=255), nullable=True))
    op.add_column(
        'roles', sa.Column('is_system', sa.Boolean(), server_default=sa.false(), nullable=False)
    )

    conn = op.get_bind()
    conn.execute(sa.text(
        "UPDATE roles SET is_system = true, description = CASE name "
        "WHEN 'admin' THEN 'Full access to documents, users and roles' "
        "WHEN 'viewer' THEN 'Can view and download documents' END "
        "WHERE name IN ('admin', 'viewer')"
    ))
    perm_id = conn.execute(
        sa.text(
            "INSERT INTO permissions (code, description) "
            "VALUES ('roles:manage', 'Create, edit and delete roles') RETURNING id"
        )
    ).scalar_one()
    conn.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_id) "
            "SELECT id, :p FROM roles WHERE name = 'admin'"
        ),
        {"p": perm_id},
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM permissions WHERE code = 'roles:manage'")
    op.drop_column('roles', 'is_system')
    op.drop_column('roles', 'description')
