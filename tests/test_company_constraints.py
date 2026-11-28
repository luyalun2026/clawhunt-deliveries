"""#2761 约束测试（AC 逐条 + 边界加固）。全部虚构数据。"""
import uuid

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crm.models.company import CrmCompany, valid_industry_code, valid_uscc

ORG1 = uuid.uuid4()
ORG2 = uuid.uuid4()


def _base(**kw):
    p = dict(org_id=ORG1, name="星桥科技（虚构）")
    p.update(kw)
    return CrmCompany(**p)


def test_ac1_roundtrip_columns(migrated_engine):
    insp = inspect(migrated_engine)
    cols = {c["name"] for c in insp.get_columns("crm_company")}
    assert {"id", "org_id", "site_id", "created_at", "created_by", "updated_at", "deleted_at",
            "name", "short_name", "uscc", "industry_code", "lifecycle_status",
            "lifecycle_changed_at", "health_score", "health_score_at", "staff_size",
            "owner_user_id", "merged_into_id"} <= cols


class TestAC2UsccPartialUnique:
    def test_same_org_duplicate_uscc_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(uscc="91330106MA2ABC123X"))
            s.commit()
            s.add(_base(name="另一家（虚构）", uscc="91330106MA2ABC123X"))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_soft_deleted_releases_slot(self, migrated_engine):
        from datetime import datetime, timezone
        with Session(migrated_engine) as s:
            a = _base(uscc="91330106MA2ABC123X")
            s.add(a)
            s.commit()
            a.deleted_at = datetime.now(timezone.utc)
            s.commit()
            s.add(_base(name="复用方（虚构）", uscc="91330106MA2ABC123X"))
            s.commit()

    def test_cross_org_same_uscc_allowed(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(org_id=ORG1, uscc="91330106MA2ABC456Y"))
            s.add(_base(org_id=ORG2, uscc="91330106MA2ABC456Y"))
            s.commit()

    def test_null_uscc_not_constrained(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(name="A（虚构）", uscc=None))
            s.add(_base(name="B（虚构）", uscc=None))
            s.commit()


class TestAC3Checks:
    def test_health_score_bounds(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(health_score=101))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(health_score=-1))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(health_score=0))
            s.add(_base(health_score=100))
            s.commit()

    def test_lifecycle_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(lifecycle_status="frozen"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            for v in ("prospect", "signing", "active", "at_risk", "churned"):
                s.add(_base(name=f"L-{v}", lifecycle_status=v))
            s.commit()

    def test_staff_size_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(staff_size="s3_10"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_base(staff_size="s500_plus"))
            s.commit()


class TestAC4GinTrgm:
    def test_pg_explain_hits_gin(self, migrated_engine):
        if migrated_engine.dialect.name != "postgresql":
            pytest.skip("GIN trgm EXPLAIN 需 PG16：设置 PG_DSN 后本用例实跑（复现命令见 README）")
        with migrated_engine.connect() as conn:
            conn.execute(text("SELECT setseed(0.5)"))
            row = conn.execute(text(
                "EXPLAIN (COSTS OFF) SELECT * FROM crm_company WHERE name ILIKE '%示例%'"
            )).fetchall()
            plan = "\n".join(str(r[0]) for r in row)
            assert "ix_company_name_trgm" in plan, plan


class TestEdgeCases:
    def test_merged_into_self_reference(self, migrated_engine):
        with Session(migrated_engine) as s:
            a = _base(name="保留方（虚构）")
            s.add(a)
            s.commit()
            b = _base(name="被合并方（虚构）", merged_into_id=a.id)
            s.add(b)
            s.commit()
            assert b.merged_into_id == a.id

    def test_merged_into_missing_target_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_base(name="悬空合并（虚构）", merged_into_id=uuid.uuid4()))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_app_layer_validators(self):
        assert valid_industry_code("I65") is True
        assert valid_industry_code("99") is False
        assert valid_industry_code("I657") is False
        assert valid_industry_code(None) is True
        assert valid_uscc("91330106MA2ABC123X") is True
        assert valid_uscc("91330106MA2ABC123") is False

    def test_default_lifecycle_prospect(self, migrated_engine):
        with Session(migrated_engine) as s:
            c = _base()
            s.add(c)
            s.commit()
            assert c.lifecycle_status == "prospect"
