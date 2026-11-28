"""crm_contact 占位模型（stub）。

线索表 #2772 需要 contact_id 外键，联系人表迁移属其他工单。此处按统一技术约定
定义最小占位结构（公共字段 + name），真实表迁移合入后由该工单替换，README 写明对接点。
"""

import sqlalchemy as sa

from .base import Base, CommonMixin


class CrmContact(CommonMixin, Base):
    __tablename__ = "crm_contact"

    company_id = sa.Column(sa.Uuid)
    name = sa.Column(sa.String(50), nullable=False)
