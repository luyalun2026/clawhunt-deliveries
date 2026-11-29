import enum
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, CommonMixin


class SignupStatus(str, enum.Enum):
    pending_review = "pending_review"
    confirmed = "confirmed"
    waitlisted = "waitlisted"
    rejected = "rejected"
    cancelled = "cancelled"


class CheckinMethod(str, enum.Enum):
    qr = "qr"
    manual = "manual"


# ---- events 主表桩（活动管理侧工单未合入时提供最小 FK 根；README 记录对接点） ----
class EventStub(CommonMixin, Base):
    """events 最小桩表：活动管理侧迁移合入后删除本类，event_id 外键不变。"""

    __tablename__ = "events"
    title = mapped_column(sa.String(200), nullable=False)


class EventSignup(CommonMixin, Base):
    """活动报名：同一会员对同一活动仅一条有效报名（部分唯一索引约束）。"""

    __tablename__ = "event_signups"

    event_id = mapped_column(sa.Uuid, nullable=False)
    member_id = mapped_column(sa.Uuid, nullable=False)
    company_id = mapped_column(sa.Uuid, nullable=False)
    status = mapped_column(
        sa.String(20), nullable=False, default=SignupStatus.pending_review.value
    )
    waitlist_seq = mapped_column(sa.Integer)
    form_snapshot = mapped_column(sa.JSON)
    review_note = mapped_column(sa.Text)
    reviewed_by = mapped_column(sa.Uuid)
    reviewed_at = mapped_column(sa.DateTime(timezone=True))
    cancelled_at = mapped_column(sa.DateTime(timezone=True))
    cancel_reason = mapped_column(sa.Text)
    promoted_at = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('pending_review','confirmed','waitlisted','rejected','cancelled')",
            name="ck_signup_status_enum",
        ),
        sa.CheckConstraint(
            "waitlist_seq IS NULL OR waitlist_seq >= 1",
            name="ck_signup_waitlist_seq",
        ),
        sa.Index(
            "uq_signup_active_member",
            "event_id", "member_id",
            unique=True,
            sqlite_where=sa.text(
                "status IN ('pending_review','confirmed','waitlisted') AND deleted_at IS NULL"
            ),
            postgresql_where=sa.text(
                "status IN ('pending_review','confirmed','waitlisted') AND deleted_at IS NULL"
            ),
        ),
        sa.Index("ix_signup_event_status_seq", "event_id", "status", "waitlist_seq"),
    )


class EventTicket(CommonMixin, Base):
    """电子票：一报名一票；token_version 供作废重签。"""

    __tablename__ = "event_tickets"

    signup_id = mapped_column(sa.Uuid, nullable=False)
    ticket_no = mapped_column(sa.String(12), nullable=False)
    token_version = mapped_column(sa.Integer, nullable=False, default=1)
    issued_at = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    revoked_at = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.UniqueConstraint("signup_id", name="uq_ticket_signup_id"),
        sa.UniqueConstraint("ticket_no", name="uq_ticket_ticket_no"),
    )


class EventCheckin(CommonMixin, Base):
    """签到：一人一次；method 仅 qr/manual。"""

    __tablename__ = "event_checkins"

    event_id = mapped_column(sa.Uuid, nullable=False)
    signup_id = mapped_column(sa.Uuid, nullable=False)
    ticket_id = mapped_column(sa.Uuid, nullable=False)
    method = mapped_column(sa.String(10), nullable=False)
    operator_id = mapped_column(sa.Uuid)
    checked_in_at = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )
    device_note = mapped_column(sa.String(200))

    __table_args__ = (
        sa.CheckConstraint("method IN ('qr','manual')", name="ck_checkin_method_enum"),
        sa.UniqueConstraint("signup_id", name="uq_checkin_signup_id"),
        sa.Index("ix_checkin_event_id", "event_id"),
    )
