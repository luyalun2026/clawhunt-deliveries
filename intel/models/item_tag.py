import sqlalchemy as sa

from .base import Base, CommonMixin
from ..enums import TagSource


class IntelItemTag(CommonMixin, Base):
    """情报条目-标签关联表 intel_item_tags（工单 #2173）。

    source 区分 ai / human；confidence CHECK 0-1。
    """

    __tablename__ = "intel_item_tags"

    item_id = sa.Column(sa.Uuid, nullable=False)
    tag_id = sa.Column(sa.Uuid, nullable=False)
    source = sa.Column(sa.String(10), nullable=False, default=TagSource.AI.value)
    confidence = sa.Column(sa.Float)  # 0-1 浮点（需求语义）

    __table_args__ = (
        sa.CheckConstraint(f"source IN {TagSource.sql_list()}", name="ck_item_tag_source_enum"),
        sa.CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="ck_item_tag_confidence"),
        sa.Index("uq_item_tag_pair", "item_id", "tag_id", "source", unique=True),
        sa.Index("ix_item_tag_org_item", "org_id", "item_id"),
    )
