from .base import Base, CommonMixin
from .company import CrmCompany  # 占位 stub（真实表迁移属其他工单）
from .contact import CrmContact  # 占位 stub
from .interaction import CrmInteraction  # 占位 stub
from .lead import CrmLead

__all__ = ["Base", "CommonMixin", "CrmCompany", "CrmContact", "CrmInteraction", "CrmLead"]
