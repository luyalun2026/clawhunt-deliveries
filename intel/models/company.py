"""crm_company 占位模型（stub）。

intel_item_matches.member_company_id 需指向会员 CRM 企业表，企业表迁移属其他工单
（参考 #2761）。此处按统一技术约定定义最小占位结构（公共字段 + name），真实表
迁移合入后由该工单替换，README 写明对接点。
"""

import sqlalchemy as sa

from .base import Base, CommonMixin


class CrmCompany(CommonMixin, Base):
    __tablename__ = "crm_company"

    name = sa.Column(sa.String(120), nullable=False)
    credit_code = sa.Column(sa.String(32))
