"""crm_membership 占位模型（stub）。

工单 #2779 需为本表 contract_id 补建外键。会籍表迁移属其他工单，此处定义
最小占位结构（公共字段 + contract_id 列 + 业务示例列），真实表迁移合入后由该
工单替换，README 写明对接点。
"""

import sqlalchemy as sa

from .base import Base, CommonMixin


class CrmMembership(CommonMixin, Base):
    __tablename__ = "crm_membership"

    contract_id = sa.Column(sa.Uuid)
    company_id = sa.Column(sa.Uuid)
    tier = sa.Column(sa.String(20))
