"""创建企业表 crm_company：字段、部分唯一索引、CHECK、GIN 三元组索引。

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

COLS = [
    sa.Column("id", sa.Uuid(), primary_key=True),
    sa.Column("org_id", sa.Uuid(), nullable=False),
    sa.Column("site_id", sa.Uuid()),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("created_by", sa.Uuid()),
    sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("deleted_at", sa.DateTime(timezone=True)),
    sa.Column("name", sa.String(200), nullable=False),
    sa.Column("short_name", sa.String(50)),
    sa.Column("uscc", sa.String(18)),
    sa.Column("industry_code", sa.String(8)),
    sa.Column("lifecycle_status", sa.String(20), nullable=False, server_default="prospect"),
    sa.Column("lifecycle_changed_at", sa.DateTime(timezone=True)),
    sa.Column("health_score", sa.SmallInteger()),
    sa.Column("health_score_at", sa.DateTime(timezone=True)),
    sa.Column("staff_size", sa.String(10)),
    sa.Column("owner_user_id", sa.Uuid()),
    sa.Column("merged_into_id", sa.Uuid()),
]

CHECKS = [
    sa.CheckConstraint("lifecycle_status IN ('prospect', 'signing', 'active', 'at_risk', 'churned')", name="ck_company_lifecycle_enum"),
    sa.CheckConstraint("health_score IS NULL OR health_score BETWEEN 0 AND 100", name="ck_company_health_score"),
    sa.CheckConstraint("staff_size IS NULL OR staff_size IN ('s1_20', 's21_50', 's51_200', 's201_500', 's500_plus')", name="ck_company_staff_enum"),
    sa.CheckConstraint("industry_code IS NULL OR length(industry_code) <= 8", name="ck_company_industry_len"),
]

UP_WHERE_USCC = sa.text("deleted_at IS NULL AND uscc IS NOT NULL")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        # pg_trgm 扩展：downgrade 不删除（策略见 README）
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table("crm_company", *COLS, *CHECKS)
    op.create_index(
        "uq_company_org_uscc", "crm_company", ["org_id", "uscc"], unique=True,
        sqlite_where=UP_WHERE_USCC, postgresql_where=UP_WHERE_USCC,
    )
    op.create_index("ix_company_org_site_lifecycle", "crm_company", ["org_id", "site_id", "lifecycle_status"])
    op.create_index("ix_company_org_owner", "crm_company", ["org_id", "owner_user_id"])
    with op.batch_alter_table("crm_company") as batch:
        batch.create_foreign_key("fk_company_merged_into_id", "crm_company", ["merged_into_id"], ["id"])
    if is_pg:
        op.create_index(
            "ix_company_name_trgm", "crm_company", ["name"],
            postgresql_using="gin", postgresql_ops={"name": "gin_trgm_ops"},
        )
        # 精确行业代码格式（GB/T 4754-2017 门类字母 + 大类两位数字）
        op.create_check_constraint("ck_company_industry_fmt", "crm_company", "industry_code ~ '^[A-T][0-9]{2}$'")


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.drop_index("ix_company_name_trgm", table_name="crm_company")
        op.drop_constraint("ck_company_industry_fmt", "crm_company", type_="check")
    with op.batch_alter_table("crm_company") as batch:
        batch.drop_constraint("fk_company_merged_into_id", type_="foreignkey")
    op.drop_index("ix_company_org_owner", table_name="crm_company")
    op.drop_index("ix_company_org_site_lifecycle", table_name="crm_company")
    op.drop_index("uq_company_org_uscc", table_name="crm_company")
    op.drop_table("crm_company")
    # 注：pg_trgm 扩展按工单要求不随 downgrade 删除
