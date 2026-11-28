import sqlalchemy as sa

from .base import Base, CommonMixin
from ..enums import ContractStatus, EsignStatus


class CrmContract(CommonMixin, Base):
    """合同表 crm_contract（工单 #2779）。

    约束要点：
    - 部分唯一索引 (org_id, contract_no)：仅未删除记录参与唯一，软删除后编号可复用；
    - amount_fen > 0（bigint 分）；end_date >= start_date（容忍 NULL）；
    - 状态联动 CHECK：status='active' 时 esign_status 必须为 'signed'；
    - 甲乙方字段为签署时快照，企业改名不回写（注释约定，无触发器）；
    - 本迁移同时为 crm_membership.contract_id 补建外键。
    """

    __tablename__ = "crm_contract"

    contract_no = sa.Column(sa.String(32), nullable=False)
    company_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_company.id", name="fk_contract_company_id"), nullable=False)
    opportunity_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_opportunity.id", name="fk_contract_opportunity_id"))
    party_a_name = sa.Column(sa.String(200))
    party_a_uscc = sa.Column(sa.String(18))
    party_b_name = sa.Column(sa.String(200))
    party_b_uscc = sa.Column(sa.String(18))
    amount_fen = sa.Column(sa.BigInteger, nullable=False)
    currency = sa.Column(sa.String(3), nullable=False, default="CNY")
    sign_date = sa.Column(sa.Date)
    start_date = sa.Column(sa.Date)
    end_date = sa.Column(sa.Date)
    status = sa.Column(sa.String(20), nullable=False, default=ContractStatus.DRAFT.value)
    esign_status = sa.Column(sa.String(20), nullable=False, default=EsignStatus.NOT_STARTED.value)
    esign_flow_id = sa.Column(sa.String(64))
    file_key = sa.Column(sa.String(255))
    terminated_at = sa.Column(sa.DateTime(timezone=True))
    terminate_reason = sa.Column(sa.String(200))
    merged_into_id = sa.Column(sa.Uuid, sa.ForeignKey("crm_contract.id", name="fk_contract_merged_into_id", use_alter=True))

    __table_args__ = (
        sa.CheckConstraint(f"status IN {ContractStatus.sql_list()}", name="ck_contract_status_enum"),
        sa.CheckConstraint(f"esign_status IN {EsignStatus.sql_list()}", name="ck_contract_esign_enum"),
        sa.CheckConstraint("amount_fen > 0", name="ck_contract_amount_positive"),
        sa.CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_contract_date_order"),
        sa.CheckConstraint("status <> 'active' OR esign_status = 'signed'", name="ck_contract_active_signed"),
        sa.CheckConstraint("currency = 'CNY'", name="ck_contract_currency_cny"),
        sa.CheckConstraint("esign_flow_id IS NULL OR length(esign_flow_id) <= 64", name="ck_contract_esign_flow_len"),
        sa.Index(
            "uq_contract_org_no", "org_id", "contract_no", unique=True,
            sqlite_where=sa.text("deleted_at IS NULL"),
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
        sa.Index("ix_contract_org_company", "org_id", "company_id"),
        sa.Index("ix_contract_org_status_end", "org_id", "status", "end_date"),
        sa.Index("ix_contract_org_esign", "org_id", "esign_status"),
    )
