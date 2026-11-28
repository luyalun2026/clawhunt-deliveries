import sqlalchemy as sa

from .base import Base, CommonMixin
from ..enums import DisqualifyReason, LeadSource, LeadStatus

# 状态进入 assigned/contacting/qualified/converted 后负责人必填
_STATUS_NEEDS_OWNER = LeadStatus.ASSIGNED, LeadStatus.CONTACTING, LeadStatus.QUALIFIED, LeadStatus.CONVERTED
_NEEDS_OWNER_SQL = "(" + ", ".join(f"'{m.value}'" for m in _STATUS_NEEDS_OWNER) + ")"


class CrmLead(CommonMixin, Base):
    """线索表 crm_lead（工单 #2772）。

    约束要点：
    - initial_score CHECK 0-100；
    - 状态为 assigned/contacting/qualified/converted 时 owner_user_id 必填（CHECK）；
    - mobile 近似 E.164（首字符 + 且长度 7-16，SQLite/PG 双方言 CHECK）；
    - converted_opportunity_id 只建列，外键由商机表迁移补建（对接点见 README）；
    - 本迁移同时为 crm_interaction.lead_id 补建外键（ON DELETE SET NULL）。
    """

    __tablename__ = "crm_lead"

    source = sa.Column(sa.String(20), nullable=False, default=LeadSource.OTHER.value)
    source_detail = sa.Column(sa.String(200))
    company_name = sa.Column(sa.String(200), nullable=False)
    contact_name = sa.Column(sa.String(50))
    mobile = sa.Column(sa.String(16))
    demand_summary = sa.Column(sa.Text)
    initial_score = sa.Column(sa.SmallInteger)
    owner_user_id = sa.Column(sa.Uuid)
    status = sa.Column(sa.String(20), nullable=False, default=LeadStatus.NEW.value)
    assigned_at = sa.Column(sa.DateTime(timezone=True))
    first_contacted_at = sa.Column(sa.DateTime(timezone=True))
    follow_up_due_at = sa.Column(sa.DateTime(timezone=True))
    disqualify_reason = sa.Column(sa.String(20))
    company_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_company.id", name="fk_lead_company_id"))
    contact_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_contact.id", name="fk_lead_contact_id"))
    converted_opportunity_id = sa.Column(sa.Uuid)  # 外键由 crm_opportunity 迁移补建
    merged_into_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_lead.id", name="fk_lead_merged_into_id", use_alter=True))

    __table_args__ = (
        sa.CheckConstraint(f"source IN {LeadSource.sql_list()}", name="ck_lead_source_enum"),
        sa.CheckConstraint(f"status IN {LeadStatus.sql_list()}", name="ck_lead_status_enum"),
        sa.CheckConstraint(f"disqualify_reason IS NULL OR disqualify_reason IN {DisqualifyReason.sql_list()}", name="ck_lead_disqualify_enum"),
        sa.CheckConstraint("initial_score IS NULL OR initial_score BETWEEN 0 AND 100", name="ck_lead_initial_score"),
        sa.CheckConstraint(
            f"status NOT IN {_NEEDS_OWNER_SQL} OR owner_user_id IS NOT NULL",
            name="ck_lead_owner_required",
        ),
        sa.CheckConstraint(
            "mobile IS NULL OR (substr(mobile, 1, 1) = '+' AND length(mobile) BETWEEN 7 AND 16)",
            name="ck_lead_mobile_e164",
        ),
        sa.Index("ix_lead_org_status_due", "org_id", "status", "follow_up_due_at"),
        sa.Index("ix_lead_org_owner_status", "org_id", "owner_user_id", "status"),
        sa.Index("ix_lead_org_mobile", "org_id", "mobile"),
    )
