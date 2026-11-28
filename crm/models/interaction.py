"""crm_interaction 占位模型（stub）。

工单 #2772 需为本表 lead_id 补建外键（ON DELETE SET NULL）。互动记录表迁移
属其他工单，此处定义最小占位结构（公共字段 + lead_id 列 + 业务示例列），
真实表迁移合入后由该工单替换，README 写明对接点。
"""

import sqlalchemy as sa

from .base import Base, CommonMixin


class CrmInteraction(CommonMixin, Base):
    __tablename__ = "crm_interaction"

    lead_id = sa.Column(sa.Uuid)
    occurred_at = sa.Column(sa.DateTime(timezone=True))
    content = sa.Column(sa.Text)
