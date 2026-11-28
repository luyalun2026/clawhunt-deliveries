from .base import Base, CommonMixin
from .company import CrmCompany  # 占位 stub（真实表迁移属其他工单）
from .membership import CrmMembership  # 占位 stub
from .opportunity import CrmOpportunity  # 占位 stub
from .contract import CrmContract

__all__ = ["Base", "CommonMixin", "CrmCompany", "CrmMembership", "CrmOpportunity", "CrmContract"]
