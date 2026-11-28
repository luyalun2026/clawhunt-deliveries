"""占位 stub：crm_company / crm_opportunity / crm_membership（真实表迁移属其他工单）。

Revision ID: 0001
Revises:
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

COMMON = [
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("org_id", sa.Uuid(), nullable=False),
    sa.Column("site_id", sa.Uuid()),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("created_by", sa.Uuid()),
    sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("deleted_at", sa.DateTime(timezone=True)),
]


def upgrade() -> None:
    op.create_table(
        "crm_company", *COMMON,
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("credit_code", sa.String(32)),
    )
    op.create_table(
        "crm_opportunity", *COMMON,
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("owner_user_id", sa.Uuid()),
    )
    op.create_table(
        "crm_membership", *COMMON,
        sa.Column("contract_id", sa.Uuid()),
        sa.Column("company_id", sa.Uuid()),
        sa.Column("tier", sa.String(20)),
    )


def downgrade() -> None:
    op.drop_table("crm_membership")
    op.drop_table("crm_opportunity")
    op.drop_table("crm_company")
