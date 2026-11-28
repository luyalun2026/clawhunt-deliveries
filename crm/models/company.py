import re

import sqlalchemy as sa

from .base import Base, CommonMixin
from ..enums import LifecycleStatus, StaffSize

# GB/T 4754-2017：门类字母（A-T）+ 大类两位数字，如 I65
_INDUSTRY_RE = re.compile(r"^[A-T][0-9]{2}$")
_USCC_RE = re.compile(r"^[0-9A-HJ-NPQRTUWXY]{18}$")


def valid_industry_code(code: str | None) -> bool:
    return code is None or bool(_INDUSTRY_RE.match(code))


def valid_uscc(code: str | None) -> bool:
    return code is None or bool(_USCC_RE.match(code))


class CrmCompany(CommonMixin, Base):
    """企业表 crm_company（工单 #2761，CRM 其余对象的外键根）。

    约束要点：
    - 部分唯一索引 (org_id, uscc)：仅未删除且 uscc 非空的记录参与唯一；
    - health_score CHECK 0-100；枚举字段 varchar + CHECK（便于后续加值）；
    - name 上 PG 端 GIN 三元组索引（pg_trgm），供 ILIKE 模糊搜索；
    - industry_code / uscc 精确格式校验在应用层（本模块提供校验函数），
      PG16 端另有 industry_code 正则 CHECK（见 pg_ddl.sql）。
    """

    __tablename__ = "crm_company"

    name = sa.Column(sa.String(200), nullable=False)
    short_name = sa.Column(sa.String(50))
    uscc = sa.Column(sa.String(18))
    industry_code = sa.Column(sa.String(8))
    lifecycle_status = sa.Column(sa.String(20), nullable=False, default=LifecycleStatus.PROSPECT.value)
    lifecycle_changed_at = sa.Column(sa.DateTime(timezone=True))
    health_score = sa.Column(sa.SmallInteger)
    health_score_at = sa.Column(sa.DateTime(timezone=True))
    staff_size = sa.Column(sa.String(10))
    owner_user_id = sa.Column(sa.Uuid)  # IAM 用户 id，不建跨模块外键
    merged_into_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_company.id", name="fk_company_merged_into_id", use_alter=True))

    __table_args__ = (
        sa.CheckConstraint(
            f"lifecycle_status IN {LifecycleStatus.sql_list()}",
            name="ck_company_lifecycle_enum",
        ),
        sa.CheckConstraint(
            "health_score IS NULL OR health_score BETWEEN 0 AND 100",
            name="ck_company_health_score",
        ),
        sa.CheckConstraint(
            f"staff_size IS NULL OR staff_size IN {StaffSize.sql_list()}",
            name="ck_company_staff_enum",
        ),
        sa.CheckConstraint(
            "industry_code IS NULL OR length(industry_code) <= 8",
            name="ck_company_industry_len",
        ),
        sa.Index(
            "uq_company_org_uscc", "org_id", "uscc", unique=True,
            sqlite_where=sa.text("deleted_at IS NULL AND uscc IS NOT NULL"),
            postgresql_where=sa.text("deleted_at IS NULL AND uscc IS NOT NULL"),
        ),
        sa.Index("ix_company_org_site_lifecycle", "org_id", "site_id", "lifecycle_status"),
        sa.Index("ix_company_org_owner", "org_id", "owner_user_id"),
    )
