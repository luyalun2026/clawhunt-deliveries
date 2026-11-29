"""活动报名域三表 + events 桩表：统一字段、部分唯一索引、CHECK、唯一约束。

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

ACTIVE_WHERE = sa.text(
    "status IN ('pending_review','confirmed','waitlisted') AND deleted_at IS NULL"
)


def upgrade() -> None:
    # events 最小桩表（活动管理侧工单未合入；对接点见 README）
    op.create_table(
        "events",
        *COMMON,
        sa.Column("title", sa.String(200), nullable=False),
    )
    op.create_table(
        "event_signups",
        *COMMON,
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending_review"),
        sa.Column("waitlist_seq", sa.Integer()),
        sa.Column("form_snapshot", sa.JSON()),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_by", sa.Uuid()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancel_reason", sa.Text()),
        sa.Column("promoted_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('pending_review','confirmed','waitlisted','rejected','cancelled')",
            name="ck_signup_status_enum",
        ),
        sa.CheckConstraint("waitlist_seq IS NULL OR waitlist_seq >= 1", name="ck_signup_waitlist_seq"),
    )
    op.create_index(
        "uq_signup_active_member", "event_signups", ["event_id", "member_id"], unique=True,
        sqlite_where=ACTIVE_WHERE, postgresql_where=ACTIVE_WHERE,
    )
    op.create_index("ix_signup_event_status_seq", "event_signups", ["event_id", "status", "waitlist_seq"])
    with op.batch_alter_table("event_signups") as batch:
        batch.create_foreign_key("fk_signup_event_id", "events", ["event_id"], ["id"])

    op.create_table(
        "event_tickets",
        *COMMON,
        sa.Column("signup_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_no", sa.String(12), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("signup_id", name="uq_ticket_signup_id"),
        sa.UniqueConstraint("ticket_no", name="uq_ticket_ticket_no"),
    )
    with op.batch_alter_table("event_tickets") as batch:
        batch.create_foreign_key("fk_ticket_signup_id", "event_signups", ["signup_id"], ["id"])

    op.create_table(
        "event_checkins",
        *COMMON,
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("signup_id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("operator_id", sa.Uuid()),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("device_note", sa.String(200)),
        sa.CheckConstraint("method IN ('qr','manual')", name="ck_checkin_method_enum"),
        sa.UniqueConstraint("signup_id", name="uq_checkin_signup_id"),
    )
    op.create_index("ix_checkin_event_id", "event_checkins", ["event_id"])
    with op.batch_alter_table("event_checkins") as batch:
        batch.create_foreign_key("fk_checkin_event_id", "events", ["event_id"], ["id"])
        batch.create_foreign_key("fk_checkin_signup_id", "event_signups", ["signup_id"], ["id"])
        batch.create_foreign_key("fk_checkin_ticket_id", "event_tickets", ["ticket_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("event_checkins") as batch:
        batch.drop_constraint("fk_checkin_ticket_id", type_="foreignkey")
        batch.drop_constraint("fk_checkin_signup_id", type_="foreignkey")
        batch.drop_constraint("fk_checkin_event_id", type_="foreignkey")
        batch.drop_constraint("uq_checkin_signup_id", type_="unique")
    op.drop_index("ix_checkin_event_id", table_name="event_checkins")
    op.drop_table("event_checkins")

    with op.batch_alter_table("event_tickets") as batch:
        batch.drop_constraint("fk_ticket_signup_id", type_="foreignkey")
        batch.drop_constraint("uq_ticket_signup_id", type_="unique")
        batch.drop_constraint("uq_ticket_ticket_no", type_="unique")
    op.drop_table("event_tickets")

    with op.batch_alter_table("event_signups") as batch:
        batch.drop_constraint("fk_signup_event_id", type_="foreignkey")
    op.drop_index("ix_signup_event_status_seq", table_name="event_signups")
    op.drop_index("uq_signup_active_member", table_name="event_signups")
    op.drop_table("event_signups")

    op.drop_table("events")
