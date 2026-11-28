import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base, CommonMixin
from ..enums import ItemStatus, ItemType

# JSONB：PG 端原生，SQLite 端等价 JSON（工单统一技术约定）
JSON_V = sa.JSON().with_variant(JSONB(), "postgresql")


class IntelItem(CommonMixin, Base):
    """情报条目表 intel_items（工单 #2173）。

    约束要点：
    - source_url NOT NULL 且非空串（CHECK）；
    - summary CHECK char 长度 <= 150；
    - item_type / status 枚举 varchar + CHECK；
    - body_sentences 为 JSONB（句子序号与字符起止偏移数组）；
    - dup_group_id + is_primary 表达"首发条目"语义（应用层保证同组至多一条
      is_primary=true，不设跨行断言约束以避免锁表，README 注明）。
    """

    __tablename__ = "intel_items"

    source_id = sa.Column(sa.Uuid)
    raw_page_id = sa.Column(sa.Uuid)
    title = sa.Column(sa.String(300))
    publisher = sa.Column(sa.String(200))
    published_at = sa.Column(sa.Date)
    source_url = sa.Column(sa.String(1000), nullable=False)
    body_text = sa.Column(sa.Text)
    body_sentences = sa.Column(JSON_V)
    body_sha256 = sa.Column(sa.String(64))
    simhash = sa.Column(sa.BigInteger)
    dup_group_id = sa.Column(sa.Uuid)
    is_primary = sa.Column(sa.Boolean, default=False)
    item_type = sa.Column(sa.String(20), nullable=False, default=ItemType.OTHER.value)
    summary = sa.Column(sa.String(300))
    applicable_to = sa.Column(sa.String(300))
    key_conditions = sa.Column(JSON_V)
    deadline = sa.Column(sa.Date)
    deadline_source_text = sa.Column(sa.String(300))
    status = sa.Column(sa.String(30), nullable=False, default=ItemStatus.EXTRACTED.value)
    discard_reason = sa.Column(sa.String(300))
    expired_at = sa.Column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.CheckConstraint(f"item_type IN {ItemType.sql_list()}", name="ck_item_type_enum"),
        sa.CheckConstraint(f"status IN {ItemStatus.sql_list()}", name="ck_item_status_enum"),
        sa.CheckConstraint("source_url <> ''", name="ck_item_source_url_nonempty"),
        sa.CheckConstraint("summary IS NULL OR length(summary) <= 150", name="ck_item_summary_len"),
        sa.Index("ix_item_org_status", "org_id", "status"),
        sa.Index("ix_item_org_dup_group", "org_id", "dup_group_id"),
    )
