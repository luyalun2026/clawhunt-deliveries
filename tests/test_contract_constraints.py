"""#2779 约束测试（AC 逐条 + 边界加固）。全部虚构数据。"""
import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crm.models.contract import CrmContract

ORG1 = uuid.uuid4()
C1 = uuid.uuid4()


def _base(**kw):
    p = dict(org_id=ORG1, contract_no="HT-2026-0001（虚构）", company_id=C1,
             amount_fen=1280000, party_a_name="甲方企业（虚构）", party_b_name="乙方企业（虚构）")
    p.update(kw)
    return CrmContract(**p)


def test_ac1_roundtrip_columns(migrated_engine):
    insp = inspect(migrated_engine)
    cols = {c["name"] for c in insp.get_columns("crm_contract")}
    assert {"contract_no", "company_id", "opportunity_id", "party_a_name", "party_a_uscc",
            "party_b_name", "party_b_uscc", "amount_fen", "currency", "sign_date",
            "start_date", "end_date", "status", "esign_status", "esign_flow_id",
            "file_key", "terminated_at", "terminate_reason", "merged_into_id"} <= cols


class TestAC2ContractNoPartialUnique:
    def test_same_org_duplicate_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base())
            s.commit()
            s.add(_base(company_id=uuid.uuid4()))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_cross_org_same_no_allowed(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(org_id=uuid.uuid4()))
            s.commit()

    def test_soft_deleted_releases_no(self, migrated_engine):
        with Session(migrated_engine) as s:
            a = _base()
            s.add(a)
            s.commit()
            a.deleted_at = datetime.now(timezone.utc)
            s.commit()
            s.add(_base(company_id=uuid.uuid4()))
            s.commit()


class TestAC3ActiveRequiresSigned:
    def test_active_with_pending_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="active", esign_status="pending"))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_active_with_signed_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="active", esign_status="signed", sign_date=date.today()))
            s.commit()

    def test_draft_with_not_started_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base())
            s.commit()


class TestAC4MembershipFk:
    def _fk_present(self, engine):
        from sqlalchemy import inspect as _insp
        if engine.dialect.name == "postgresql":
            fks = {f["constrained_columns"][0]: f for f in _insp(engine).get_foreign_keys("crm_membership")}
            return fks.get("contract_id") is not None and fks["contract_id"].get("referred_table") == "crm_contract"
        with engine.connect() as conn:
            rows = conn.execute(text("PRAGMA foreign_key_list(crm_membership)")).fetchall()
        m = {r[3]: r[2] for r in rows}
        return m.get("contract_id") == "crm_contract"

    def test_fk_exists_after_upgrade(self, migrated_engine):
        assert self._fk_present(migrated_engine)

    def test_fk_removed_after_downgrade(self, tmp_path):
        from conftest import make_cfg
        from alembic import command
        from sqlalchemy import create_engine

        cfg, url = make_cfg(tmp_path / "fk.sqlite")
        engine = create_engine(url)
        command.upgrade(cfg, "head")
        assert self._fk_present(engine)
        command.downgrade(cfg, "base")
        assert not self._fk_present(engine)
        command.upgrade(cfg, "head")
        engine.dispose()


class TestEdgeCases:
    def test_amount_positive(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(amount_fen=0))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(amount_fen=-1))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(amount_fen=1))
            s.commit()

    def test_date_order(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(start_date=date(2026, 12, 1), end_date=date(2026, 11, 30)))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(start_date=date(2026, 11, 30), end_date=date(2026, 11, 30)))
            s.commit()

    def test_status_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="frozen"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

    def test_esign_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(esign_status="countersigned"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            for v in ("not_started", "pending", "partially_signed", "signed", "rejected", "expired", "revoked"):
                s.add(_base(contract_no=f"HT-{v}（虚构）", esign_status=v))
            s.commit()

    def test_currency_fixed_cny(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(currency="USD"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

    def test_esign_flow_id_length(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(esign_flow_id="F" * 65))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(esign_flow_id="F" * 64))
            s.commit()

    def test_merged_into_self_reference(self, migrated_engine):
        with Session(migrated_engine) as s:
            a = _base()
            s.add(a)
            s.commit()
            b = _base(contract_no="HT-2026-0002（虚构）", merged_into_id=a.id)
            s.add(b)
            s.commit()
            assert b.merged_into_id == a.id

    def test_snapshot_fields_not_fk_enforced_names(self, migrated_engine):
        # 甲乙方为签署时快照（名称+信用代码文本），改名不回写：无触发器，仅注释约定
        with Session(migrated_engine) as s:
            c = _base()
            s.add(c)
            s.commit()
            c.party_a_name = "甲方改名后（虚构）"
            s.commit()
            assert c.party_a_name == "甲方改名后（虚构）"

    def test_default_status_and_esign(self, migrated_engine):
        with Session(migrated_engine) as s:
            c = _base()
            s.add(c)
            s.commit()
            assert c.status == "draft"
            assert c.esign_status == "not_started"
            assert c.currency == "CNY"
