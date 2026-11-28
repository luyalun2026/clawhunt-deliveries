from .base import Base, CommonMixin
from .company import CrmCompany  # 占位 stub（真实表迁移属其他工单）
from .item import IntelItem, JSON_V
from .tag import IntelTag
from .item_tag import IntelItemTag
from .match import IntelItemMatch

__all__ = ["Base", "CommonMixin", "CrmCompany", "IntelItem", "IntelTag", "IntelItemTag",
           "IntelItemMatch", "JSON_V"]
