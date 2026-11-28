"""#2772 约束测试（AC 逐条 + 边界加固）。全部虚构数据。"""
import uuid

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crm.models.lead import CrmLead

ORG1 = uuid.uuid4()


def _base(**kw):
    p = dict(org_id=ORG1, source="website_form", company_name="云梯信息（虚构）", status="new")
    p.update(kw)
    return CrmLead(**p)


def test_ac1_roundtrip_columns(migrated_engine):
    insp = inspect(migrated_engine)
    cols = {c["name"] for c in insp.get_columns("crm_lead")}
    assert {"source", "source_detail", "company_name", "contact_name", "mobile",
            "demand_summary", "initial_score", "owner_user_id", "status", "assigned_at",
            "first_contacted_at", "follow_up_due_at", "disqualify_reason", "company_id",
            "contact_id", "converted_opportunity_id", "merged_into_id"} <= cols


class TestAC2OwnerRequired:
    def test_assigned_without_owner_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="assigned", owner_user_id=None))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_assigned_with_owner_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="assigned", owner_user_id=uuid.uuid4(), assigned_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc)))
            s.commit()

    def test_new_without_owner_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="new", owner_user_id=None))
            s.commit()


class TestAC3InitialScore:
    def test_out_of_range_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(initial_score=-1))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(initial_score=101))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(initial_score=0))
            s.add(_base(initial_score=100))
            s.commit()


class TestAC4InteractionFk:
    def _fk_present(self, engine):
        from sqlalchemy import inspect as _insp
        if engine.dialect.name == "postgresql":
            fks = {f["constrained_columns"][0]: f for f in _insp(engine).get_foreign_keys("crm_interaction")}
            return fks.get("lead_id") is not None and fks["lead_id"].get("referred_table") == "crm_lead"
        with engine.connect() as conn:
            rows = conn.execute(text("PRAGMA foreign_key_list(crm_interaction)")).fetchall()
        m = {r[3]: r[2] for r in rows}
        return m.get("lead_id") == "crm_lead"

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
    def test_source_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(source="carrier_pigeon"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            for v in ("website_form", "mini_program", "event", "referral", "walk_in", "partner", "outbound", "other"):
                s.add(_base(company_name=f"S-{v}", source=v))
            s.commit()

    def test_status_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="frozen"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

    def test_disqualify_reason_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(status="disqualified", disqualify_reason="duplicate", owner_user_id=uuid.uuid4()))
            s.commit()
            s.rollback()
            s.add(_base(status="disqualified", disqualify_reason="ghost"))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_mobile_e164(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(mobile="13800138000"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(mobile="+8613800138000"))
            s.commit()

    def test_converted_opportunity_id_no_fk(self, migrated_engine):
        insp = inspect(migrated_engine)
        cols = {c["name"] for c in insp.get_columns("crm_lead")}
        assert "converted_opportunity_id" in cols
        fks = insp.get_foreign_keys("crm_lead")
        assert all("converted_opportunity_id" not in f.get("constrained_columns", []) for f in fks)

    def test_merged_into_self_reference(self, migrated_engine):
        with Session(migrated_engine) as s:
            a = _base(company_name="保留线索（虚构）")
            s.add(a)
            s.commit()
            b = _base(company_name="重复线索（虚构）", merged_into_id=a.id)
            s.add(b)
            s.commit()
            assert b.merged_into_id == a.id

    def test_default_status_new(self, migrated_engine):
        with Session(migrated_engine) as s:
            c = _base()
            s.add(c)
            s.commit()
            assert c.status == "new"
