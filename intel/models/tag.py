import sqlalchemy as sa

from .base import Base, CommonMixin
from ..enums import TagDimension


class IntelTag(CommonMixin, Base):
    """情报标签表 intel_tags（工单 #2173）。code 全局唯一；dimension 五档枚举。"""

    __tablename__ = "intel_tags"

    code = sa.Column(sa.String(64), nullable=False)
    name = sa.Column(sa.String(100), nullable=False)
    dimension = sa.Column(sa.String(20), nullable=False)
    parent_id = sa.Column(sa.Uuid)
    crm_tag_code = sa.Column(sa.String(64))

    __table_args__ = (
        sa.CheckConstraint(f"dimension IN {TagDimension.sql_list()}", name="ck_tag_dimension_enum"),
        sa.Index("uq_tag_code", "code", unique=True),
    )
