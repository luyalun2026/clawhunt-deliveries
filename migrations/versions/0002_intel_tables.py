"""创建情报加工侧四表：intel_tags / intel_items / intel_item_tags / intel_item_matches。

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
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


def _json():
    return sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    # 1) 标签表（无外部依赖）
    op.create_table(
        "intel_tags", *COMMON,
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("dimension", sa.String(20), nullable=False),
        sa.Column("parent_id", sa.Uuid()),
        sa.Column("crm_tag_code", sa.String(64)),
        sa.CheckConstraint("dimension IN ('policy_type', 'industry', 'region', 'qualification', 'company_size')", name="ck_tag_dimension_enum"),
    )
    op.create_index("uq_tag_code", "intel_tags", ["code"], unique=True)

    # 2) 情报条目表
    op.create_table(
        "intel_items", *COMMON,
        sa.Column("source_id", sa.Uuid()),
        sa.Column("raw_page_id", sa.Uuid()),
        sa.Column("title", sa.String(300)),
        sa.Column("publisher", sa.String(200)),
        sa.Column("published_at", sa.Date()),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("body_text", sa.Text()),
        sa.Column("body_sentences", _json()),
        sa.Column("body_sha256", sa.String(64)),
        sa.Column("simhash", sa.BigInteger()),
        sa.Column("dup_group_id", sa.Uuid()),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.false()),
        sa.Column("item_type", sa.String(20), nullable=False, server_default="other"),
        sa.Column("summary", sa.String(300)),
        sa.Column("applicable_to", sa.String(300)),
        sa.Column("key_conditions", _json()),
        sa.Column("deadline", sa.Date()),
        sa.Column("deadline_source_text", sa.String(300)),
        sa.Column("status", sa.String(30), nullable=False, server_default="extracted"),
        sa.Column("discard_reason", sa.String(300)),
        sa.Column("expired_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("item_type IN ('policy', 'industry_news', 'event_notice', 'other')", name="ck_item_type_enum"),
        sa.CheckConstraint("status IN ('extracted', 'tagged', 'summarized', 'in_check', 'checked', 'approved', 'published', 'rejected', 'expired', 'discarded', 'processing_failed')", name="ck_item_status_enum"),
        sa.CheckConstraint("source_url <> ''", name="ck_item_source_url_nonempty"),
        sa.CheckConstraint("summary IS NULL OR length(summary) <= 150", name="ck_item_summary_len"),
    )
    op.create_index("ix_item_org_status", "intel_items", ["org_id", "status"])
    op.create_index("ix_item_org_dup_group", "intel_items", ["org_id", "dup_group_id"])

    # 3) 条目-标签关联表
    op.create_table(
        "intel_item_tags", *COMMON,
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(10), nullable=False, server_default="ai"),
        sa.Column("confidence", sa.Float()),
        sa.CheckConstraint("source IN ('ai', 'human')", name="ck_item_tag_source_enum"),
        sa.CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="ck_item_tag_confidence"),
    )
    op.create_index("uq_item_tag_pair", "intel_item_tags", ["item_id", "tag_id", "source"], unique=True)
    op.create_index("ix_item_tag_org_item", "intel_item_tags", ["org_id", "item_id"])

    # 4) 条目-会员匹配表
    op.create_table(
        "intel_item_matches", *COMMON,
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("member_company_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.SmallInteger()),
        sa.Column("matched_tags", _json()),
        sa.Column("manager_id", sa.Uuid()),
        sa.Column("status", sa.String(20), nullable=False, server_default="suggested"),
        sa.Column("removed_reason", sa.String(300)),
        sa.CheckConstraint("status IN ('suggested', 'confirmed', 'removed')", name="ck_match_status_enum"),
        sa.CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="ck_match_score"),
        sa.CheckConstraint("status <> 'removed' OR removed_reason IS NOT NULL", name="ck_match_removed_reason"),
    )
    op.create_index("uq_match_item_company", "intel_item_matches", ["item_id", "member_company_id"], unique=True)
    op.create_index("ix_match_org_item", "intel_item_matches", ["org_id", "item_id"])
    op.create_index("ix_match_org_manager_status", "intel_item_matches", ["org_id", "manager_id", "status"])

    # 外键（batch：SQLite/PG 双方言一致）
    with op.batch_alter_table("intel_items") as batch:
        pass
    with op.batch_alter_table("intel_item_tags") as batch:
        batch.create_foreign_key("fk_item_tag_item", "intel_items", ["item_id"], ["id"])
        batch.create_foreign_key("fk_item_tag_tag", "intel_tags", ["tag_id"], ["id"])
    with op.batch_alter_table("intel_item_matches") as batch:
        batch.create_foreign_key("fk_match_item", "intel_items", ["item_id"], ["id"])
        batch.create_foreign_key("fk_match_company", "crm_company", ["member_company_id"], ["id"])
    with op.batch_alter_table("intel_tags") as batch:
        batch.create_foreign_key("fk_tag_parent", "intel_tags", ["parent_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("intel_tags") as batch:
        batch.drop_constraint("fk_tag_parent", type_="foreignkey")
    with op.batch_alter_table("intel_item_matches") as batch:
        batch.drop_constraint("fk_match_company", type_="foreignkey")
        batch.drop_constraint("fk_match_item", type_="foreignkey")
    with op.batch_alter_table("intel_item_tags") as batch:
        batch.drop_constraint("fk_item_tag_tag", type_="foreignkey")
        batch.drop_constraint("fk_item_tag_item", type_="foreignkey")
    op.drop_index("ix_match_org_manager_status", table_name="intel_item_matches")
    op.drop_index("ix_match_org_item", table_name="intel_item_matches")
    op.drop_index("uq_match_item_company", table_name="intel_item_matches")
    op.drop_table("intel_item_matches")
    op.drop_index("ix_item_tag_org_item", table_name="intel_item_tags")
    op.drop_index("uq_item_tag_pair", table_name="intel_item_tags")
    op.drop_table("intel_item_tags")
    op.drop_index("ix_item_org_dup_group", table_name="intel_items")
    op.drop_index("ix_item_org_status", table_name="intel_items")
    op.drop_table("intel_items")
    op.drop_index("uq_tag_code", table_name="intel_tags")
    op.drop_table("intel_tags")
