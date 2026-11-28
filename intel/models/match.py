import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base, CommonMixin
from ..enums import MatchStatus

JSON_V = sa.JSON().with_variant(JSONB(), "postgresql")


class IntelItemMatch(CommonMixin, Base):
    """情报条目-会员匹配表 intel_item_matches（工单 #2173）。

    约束要点：
    - (item_id, member_company_id) 唯一（AC4：同一 item 与同一会员企业不重复）；
    - score CHECK 0-100；status 三档枚举；removed 时 removed_reason 必填（CHECK）。
    """

    __tablename__ = "intel_item_matches"

    item_id = sa.Column(sa.Uuid, nullable=False)
    member_company_id = sa.Column(sa.Uuid, nullable=False)
    score = sa.Column(sa.SmallInteger)
    matched_tags = sa.Column(JSON_V)
    manager_id = sa.Column(sa.Uuid)
    status = sa.Column(sa.String(20), nullable=False, default=MatchStatus.SUGGESTED.value)
    removed_reason = sa.Column(sa.String(300))

    __table_args__ = (
        sa.CheckConstraint(f"status IN {MatchStatus.sql_list()}", name="ck_match_status_enum"),
        sa.CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="ck_match_score"),
        sa.CheckConstraint("status <> 'removed' OR removed_reason IS NOT NULL", name="ck_match_removed_reason"),
        sa.Index("uq_match_item_company", "item_id", "member_company_id", unique=True),
        sa.Index("ix_match_org_item", "org_id", "item_id"),
        sa.Index("ix_match_org_manager_status", "org_id", "manager_id", "status"),
    )
