"""创建合同表 crm_contract：字段、CHECK、部分唯一索引、membership.contract_id 外键补建。

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

COLS = [
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("org_id", sa.Uuid(), nullable=False),
    sa.Column("site_id", sa.Uuid()),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("created_by", sa.Uuid()),
    sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("deleted_at", sa.DateTime(timezone=True)),
    sa.Column("contract_no", sa.String(32), nullable=False),
    sa.Column("company_id", sa.Uuid(), nullable=False),
    sa.Column("opportunity_id", sa.Uuid()),
    sa.Column("party_a_name", sa.String(200)),
    sa.Column("party_a_uscc", sa.String(18)),
    sa.Column("party_b_name", sa.String(200)),
    sa.Column("party_b_uscc", sa.String(18)),
    sa.Column("amount_fen", sa.BigInteger(), nullable=False),
    sa.Column("currency", sa.String(3), nullable=False, server_default="CNY"),
    sa.Column("sign_date", sa.Date()),
    sa.Column("start_date", sa.Date()),
    sa.Column("end_date", sa.Date()),
    sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
    sa.Column("esign_status", sa.String(20), nullable=False, server_default="not_started"),
    sa.Column("esign_flow_id", sa.String(64)),
    sa.Column("file_key", sa.String(255)),
    sa.Column("terminated_at", sa.DateTime(timezone=True)),
    sa.Column("terminate_reason", sa.String(200)),
    sa.Column("merged_into_id", sa.Uuid()),
]

CHECKS = [
    sa.CheckConstraint("status IN ('draft', 'active', 'expired', 'terminated')", name="ck_contract_status_enum"),
    sa.CheckConstraint("esign_status IN ('not_started', 'pending', 'partially_signed', 'signed', 'rejected', 'expired', 'revoked')", name="ck_contract_esign_enum"),
    sa.CheckConstraint("amount_fen > 0", name="ck_contract_amount_positive"),
    sa.CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_contract_date_order"),
    sa.CheckConstraint("status <> 'active' OR esign_status = 'signed'", name="ck_contract_active_signed"),
    sa.CheckConstraint("currency = 'CNY'", name="ck_contract_currency_cny"),
    sa.CheckConstraint("esign_flow_id IS NULL OR length(esign_flow_id) <= 64", name="ck_contract_esign_flow_len"),
]

UP_WHERE_ALIVE = sa.text("deleted_at IS NULL")

IDX = [
    ("ix_contract_org_company", ["org_id", "company_id"]),
    ("ix_contract_org_status_end", ["org_id", "status", "end_date"]),
    ("ix_contract_org_esign", ["org_id", "esign_status"]),
]


def upgrade() -> None:
    op.create_table("crm_contract", *COLS, *CHECKS)
    op.create_index(
        "uq_contract_org_no", "crm_contract", ["org_id", "contract_no"], unique=True,
        sqlite_where=UP_WHERE_ALIVE, postgresql_where=UP_WHERE_ALIVE,
    )
    for name, cols in IDX:
        op.create_index(name, "crm_contract", cols)
    with op.batch_alter_table("crm_contract") as batch:
        batch.create_foreign_key("fk_contract_company_id", "crm_company", ["company_id"], ["id"])
        batch.create_foreign_key("fk_contract_opportunity_id", "crm_opportunity", ["opportunity_id"], ["id"])
        batch.create_foreign_key("fk_contract_merged_into_id", "crm_contract", ["merged_into_id"], ["id"])
    # AC4：为 crm_membership.contract_id 补建外键
    with op.batch_alter_table("crm_membership") as batch:
        batch.create_foreign_key("fk_membership_contract_id", "crm_contract", ["contract_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("crm_membership") as batch:
        batch.drop_constraint("fk_membership_contract_id", type_="foreignkey")
    with op.batch_alter_table("crm_contract") as batch:
        batch.drop_constraint("fk_contract_merged_into_id", type_="foreignkey")
        batch.drop_constraint("fk_contract_opportunity_id", type_="foreignkey")
        batch.drop_constraint("fk_contract_company_id", type_="foreignkey")
    for name, _cols in reversed(IDX):
        op.drop_index(name, table_name="crm_contract")
    op.drop_index("uq_contract_org_no", table_name="crm_contract")
    op.drop_table("crm_contract")
