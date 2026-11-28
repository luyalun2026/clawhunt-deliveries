"""crm_opportunity 占位模型（stub）。

合同表 #2779 需要 opportunity_id 外键，商机表迁移属其他工单（参考 #2771）。
此处按统一技术约定定义最小占位结构（公共字段 + name），真实表迁移合入后由该工单
替换，README 写明对接点。
"""

import sqlalchemy as sa

from .base import Base, CommonMixin


class CrmOpportunity(CommonMixin, Base):
    __tablename__ = "crm_opportunity"

    name = sa.Column(sa.String(100), nullable=False)
    owner_user_id = sa.Column(sa.Uuid)
