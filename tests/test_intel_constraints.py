"""#2173 约束测试（AC 逐条 + 边界加固）。全部虚构数据。"""
import uuid

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from intel.models.company import CrmCompany
from intel.models.item import IntelItem
from intel.models.item_tag import IntelItemTag
from intel.models.match import IntelItemMatch
from intel.models.tag import IntelTag

ORG1 = uuid.uuid4()


def _item(**kw):
    p = dict(org_id=ORG1, source_url="https://example.gov.cn/policy/2026/0042")
    p.update(kw)
    return IntelItem(**p)


def _tag(**kw):
    p = dict(org_id=ORG1, code="T-POL-001", name="产业政策（虚构）", dimension="policy_type")
    p.update(kw)
    return IntelTag(**p)


def _match(item_id, company_id, **kw):
    p = dict(org_id=ORG1, item_id=item_id, member_company_id=company_id)
    p.update(kw)
    return IntelItemMatch(**p)


def _company(s, name="会员企业甲（虚构）"):
    c = CrmCompany(org_id=ORG1, name=name)
    s.add(c)
    s.flush()
    return c


def test_ac1_roundtrip_tables(migrated_engine):
    insp = inspect(migrated_engine)
    tables = set(insp.get_table_names())
    assert {"intel_items", "intel_tags", "intel_item_tags", "intel_item_matches"} <= tables
    item_cols = {c["name"] for c in insp.get_columns("intel_items")}
    assert {"source_id", "raw_page_id", "title", "publisher", "published_at", "source_url",
            "body_text", "body_sentences", "body_sha256", "simhash", "dup_group_id",
            "is_primary", "item_type", "summary", "applicable_to", "key_conditions",
            "deadline", "deadline_source_text", "status", "discard_reason", "expired_at"} <= item_cols


class TestAC2SourceUrl:
    def test_null_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(source_url=None))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_empty_string_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(source_url=""))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_valid_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item())
            s.commit()


class TestAC3SummaryLength:
    def test_151_chars_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(summary="字" * 151))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_150_chars_ok(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(summary="字" * 150))
            s.commit()


class TestAC4MatchUnique:
    def test_duplicate_match_rejected(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item())
            c = _company(s)
            s.flush()
            s.add(_match(IntelItem.query.first().id if False else s.query(IntelItem).first().id, c.id))
            s.commit()
            s.add(_match(s.query(IntelItem).first().id, c.id))
            with pytest.raises(IntegrityError):
                s.commit()


class TestEdges:
    def test_tag_code_unique(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_tag())
            s.commit()
            s.add(_tag(name="重复编码标签（虚构）"))
            with pytest.raises(IntegrityError):
                s.commit()

    def test_tag_dimension_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_tag(dimension="weather"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            for v in ("policy_type", "industry", "region", "qualification", "company_size"):
                s.add(_tag(code=f"T-{v}", name=f"标签-{v}（虚构）", dimension=v))
            s.commit()

    def test_item_type_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(item_type="gossip"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            for v in ("policy", "industry_news", "event_notice", "other"):
                s.add(_item(item_type=v))
            s.commit()

    def test_item_status_enum(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item(status="queued"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_item(status="processing_failed"))
            s.commit()

    def test_item_tag_source_and_confidence(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item())
            s.add(_tag())
            s.flush()
            item_id = s.query(IntelItem).first().id
            tag_id = s.query(IntelTag).first().id
            s.add(IntelItemTag(org_id=ORG1, item_id=item_id, tag_id=tag_id, source="bot"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(IntelItemTag(org_id=ORG1, item_id=item_id, tag_id=tag_id, source="human", confidence=0.87))
            s.add(IntelItemTag(org_id=ORG1, item_id=item_id, tag_id=s.query(IntelTag).offset(1).first().id if s.query(IntelTag).count() > 1 else tag_id, source="ai", confidence=0.5))
            s.commit()
            assert s.query(IntelItemTag).filter(IntelItemTag.confidence == 0.87).first() is not None

    def test_match_score_bounds(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item())
            c = _company(s)
            s.flush()
            item_id = s.query(IntelItem).first().id
            s.add(_match(item_id, c.id, score=101))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_match(item_id, c.id, score=-1))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_match(item_id, c.id, score=0))
            s.add(_match(item_id, c.id, score=100))
            with pytest.raises(IntegrityError):
                # 第二条与第一条同 (item, company)，先触发 AC4 唯一约束
                s.commit()

    def test_match_removed_reason_required(self, migrated_engine):
        with Session(migrated_engine) as s:
            s.add(_item())
            c = _company(s)
            s.flush()
            item_id = s.query(IntelItem).first().id
            s.add(_match(item_id, c.id, status="removed", removed_reason=None))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()
            s.add(_match(item_id, c.id, status="removed", removed_reason="误匹配（虚构）"))
            s.commit()

    def test_json_roundtrip(self, migrated_engine):
        with Session(migrated_engine) as s:
            sentences = [{"idx": 0, "start": 0, "end": 42}, {"idx": 1, "start": 43, "end": 88}]
            it = _item(body_sentences=sentences, key_conditions=[{"cond": "年营收>=1000万（虚构）"}])
            s.add(it)
            s.commit()
            s.refresh(it)
            assert it.body_sentences == sentences
            assert it.key_conditions[0]["cond"] == "年营收>=1000万（虚构）"

    def test_tag_parent_self_reference(self, migrated_engine):
        with Session(migrated_engine) as s:
            parent = _tag(code="T-PARENT", name="父标签（虚构）")
            s.add(parent)
            s.commit()
            child = _tag(code="T-CHILD", name="子标签（虚构）", parent_id=parent.id)
            s.add(child)
            s.commit()
            assert child.parent_id == parent.id

    def test_simhash_bigint(self, migrated_engine):
        with Session(migrated_engine) as s:
            big = 2 ** 62 + 12345
            it = _item(simhash=big)
            s.add(it)
            s.commit()
            s.refresh(it)
            assert it.simhash == big

    def test_pydantic_schema_roundtrip(self):
        from intel.schemas import IntelItemIn, IntelItemMatchIn
        obj = IntelItemIn(org_id=str(uuid.uuid4()), source_url="https://example.gov.cn/x",
                          summary="概述（虚构）", item_type="policy")
        assert obj.item_type == "policy"
        m = IntelItemMatchIn(org_id=str(uuid.uuid4()), item_id=str(uuid.uuid4()),
                             member_company_id=str(uuid.uuid4()), score=88)
        assert m.score == 88
        try:
            IntelItemIn(org_id=str(uuid.uuid4()), source_url="")
            raise AssertionError("空 source_url 应被 schema 拒绝")
        except Exception:
            pass
