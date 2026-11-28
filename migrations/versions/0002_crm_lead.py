"""创建线索表 crm_lead：字段、CHECK、三条索引、interaction.lead_id 外键补建。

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
    sa.Column("source", sa.String(20), nullable=False, server_default="other"),
    sa.Column("source_detail", sa.String(200)),
    sa.Column("company_name", sa.String(200), nullable=False),
    sa.Column("contact_name", sa.String(50)),
    sa.Column("mobile", sa.String(16)),
    sa.Column("demand_summary", sa.Text()),
    sa.Column("initial_score", sa.SmallInteger()),
    sa.Column("owner_user_id", sa.Uuid()),
    sa.Column("status", sa.String(20), nullable=False, server_default="new"),
    sa.Column("assigned_at", sa.DateTime(timezone=True)),
    sa.Column("first_contacted_at", sa.DateTime(timezone=True)),
    sa.Column("follow_up_due_at", sa.DateTime(timezone=True)),
    sa.Column("disqualify_reason", sa.String(20)),
    sa.Column("company_id", sa.Uuid()),
    sa.Column("contact_id", sa.Uuid()),
    sa.Column("converted_opportunity_id", sa.Uuid()),
    sa.Column("merged_into_id", sa.Uuid()),
]

CHECKS = [
    sa.CheckConstraint("source IN ('website_form', 'mini_program', 'event', 'referral', 'walk_in', 'partner', 'outbound', 'other')", name="ck_lead_source_enum"),
    sa.CheckConstraint("status IN ('new', 'assigned', 'contacting', 'qualified', 'converted', 'disqualified', 'recycled')", name="ck_lead_status_enum"),
    sa.CheckConstraint("disqualify_reason IS NULL OR disqualify_reason IN ('no_demand', 'unreachable', 'duplicate', 'competitor', 'other')", name="ck_lead_disqualify_enum"),
    sa.CheckConstraint("initial_score IS NULL OR initial_score BETWEEN 0 AND 100", name="ck_lead_initial_score"),
    sa.CheckConstraint("status NOT IN ('assigned', 'contacting', 'qualified', 'converted') OR owner_user_id IS NOT NULL", name="ck_lead_owner_required"),
    sa.CheckConstraint("mobile IS NULL OR (substr(mobile, 1, 1) = '+' AND length(mobile) BETWEEN 7 AND 16)", name="ck_lead_mobile_e164"),
]

IDX = [
    ("ix_lead_org_status_due", ["org_id", "status", "follow_up_due_at"]),
    ("ix_lead_org_owner_status", ["org_id", "owner_user_id", "status"]),
    ("ix_lead_org_mobile", ["org_id", "mobile"]),
]


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table("crm_lead", *COLS, *CHECKS)
    for name, cols in IDX:
        op.create_index(name, "crm_lead", cols)
    with op.batch_alter_table("crm_lead") as batch:
        batch.create_foreign_key("fk_lead_company_id", "crm_company", ["company_id"], ["id"])
        batch.create_foreign_key("fk_lead_contact_id", "crm_contact", ["contact_id"], ["id"])
        batch.create_foreign_key("fk_lead_merged_into_id", "crm_lead", ["merged_into_id"], ["id"])
    # AC4：为 crm_interaction.lead_id 补建外键（ON DELETE SET NULL）
    with op.batch_alter_table("crm_interaction") as batch:
        batch.create_foreign_key("fk_interaction_lead_id", "crm_lead", ["lead_id"], ["id"], ondelete="SET NULL")
    if is_pg:
        op.create_index(
            "ix_lead_company_name_trgm", "crm_lead", ["company_name"],
            postgresql_using="gin", postgresql_ops={"company_name": "gin_trgm_ops"},
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_index("ix_lead_company_name_trgm", table_name="crm_lead")
    with op.batch_alter_table("crm_interaction") as batch:
        batch.drop_constraint("fk_interaction_lead_id", type_="foreignkey")
    with op.batch_alter_table("crm_lead") as batch:
        batch.drop_constraint("fk_lead_merged_into_id", type_="foreignkey")
        batch.drop_constraint("fk_lead_contact_id", type_="foreignkey")
        batch.drop_constraint("fk_lead_company_id", type_="foreignkey")
    for name, _cols in reversed(IDX):
        op.drop_index(name, table_name="crm_lead")
    op.drop_table("crm_lead")
