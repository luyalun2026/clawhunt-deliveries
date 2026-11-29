"""AC2/AC3/AC4：部分唯一索引、签到唯一、form_snapshot 键集、边界用例。"""
import uuid

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from crm.models import EventCheckin, EventSignup, EventStub, EventTicket

ORG = uuid.uuid4()
SITE = uuid.uuid4()
EVENT = uuid.uuid4()
MEMBER = uuid.uuid4()
COMPANY = uuid.uuid4()


@pytest.fixture(autouse=True)
def _seed_event(migrated_engine):
    """PRAGMA foreign_keys=ON：先造 events 桩父行再测报名域。"""
    with migrated_engine.begin() as conn:
        conn.execute(
            insert(EventStub).values(id=EVENT, org_id=ORG, site_id=SITE, title="示例活动（虚构）")
        )
    yield
    # 下一个测试使用全新 migrated_engine（tmp_path 独立），无需清理



def _add(engine, model, **kw):
    with engine.begin() as conn:
        conn.execute(insert(model).values(org_id=ORG, site_id=SITE, **kw))


def _signup(status="confirmed", member=MEMBER, event=EVENT, seq=None):
    return dict(
        event_id=event, member_id=member, company_id=COMPANY,
        status=status, waitlist_seq=seq,
        form_snapshot={"name": "测试甲", "company": "示例甲科技有限公司（虚构）", "role": "厂长"},
    )


class TestAC2PartialUnique:
    def test_second_confirmed_rejected(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventSignup, **_signup("confirmed"))

    def test_cancelled_then_reapply_ok(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        with migrated_engine.begin() as conn:
            conn.execute(
                EventSignup.__table__.update()
                .where(EventSignup.__table__.c.member_id == MEMBER)
                .values(status="cancelled", cancelled_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc))
            )
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        from sqlalchemy import func, select
        with migrated_engine.connect() as conn:
            n = conn.execute(
                select(func.count()).select_from(EventSignup.__table__)
                .where(EventSignup.__table__.c.member_id == MEMBER)
            ).scalar()
        assert n == 2

    def test_waitlisted_also_blocks(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("waitlisted", seq=1))
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventSignup, **_signup("confirmed"))

    def test_rejected_does_not_block(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("rejected"))
        _add(migrated_engine, EventSignup, **_signup("confirmed"))

    def test_other_member_or_event_ok(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        _add(migrated_engine, EventSignup, **_signup("confirmed", member=uuid.uuid4()))
        other_event = uuid.uuid4()
        with migrated_engine.begin() as conn:
            conn.execute(
                insert(EventStub).values(id=other_event, org_id=ORG, site_id=SITE, title="另一场（虚构）")
            )
        _add(migrated_engine, EventSignup, **_signup("confirmed", event=other_event))

    def test_soft_deleted_releases_slot(self, migrated_engine):
        import datetime
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        with migrated_engine.begin() as conn:
            conn.execute(
                EventSignup.__table__.update()
                .where(EventSignup.__table__.c.member_id == MEMBER)
                .values(deleted_at=datetime.datetime.now(datetime.timezone.utc))
            )
        _add(migrated_engine, EventSignup, **_signup("confirmed"))


class TestAC3CheckinUnique:
    def _ticket_and_signup(self, engine):
        _add(engine, EventSignup, **_signup("confirmed"))
        sid = engine.execute if False else None
        with engine.connect() as conn:
            from sqlalchemy import select
            sid = conn.execute(
                select(EventSignup.__table__.c.id).where(EventSignup.__table__.c.member_id == MEMBER)
            ).scalar_one()
        _add(engine, EventTicket, signup_id=sid, ticket_no="ABCDEF123456", token_version=1)
        return sid

    def test_second_checkin_rejected(self, migrated_engine):
        sid = self._ticket_and_signup(migrated_engine)
        with migrated_engine.connect() as conn:
            from sqlalchemy import select
            tid = conn.execute(select(EventTicket.__table__.c.id)).scalar_one()
        _add(migrated_engine, EventCheckin,
             event_id=EVENT, signup_id=sid, ticket_id=tid, method="qr")
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventCheckin,
                 event_id=EVENT, signup_id=sid, ticket_id=tid, method="manual")

    def test_method_check(self, migrated_engine):
        sid = self._ticket_and_signup(migrated_engine)
        with migrated_engine.connect() as conn:
            from sqlalchemy import select
            tid = conn.execute(select(EventTicket.__table__.c.id)).scalar_one()
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventCheckin,
                 event_id=EVENT, signup_id=uuid.uuid4(), ticket_id=tid, method="sms")


class TestAC4Snapshot:
    def test_snapshot_no_contact_keys(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        with migrated_engine.connect() as conn:
            from sqlalchemy import select
            snap = conn.execute(
                select(EventSignup.__table__.c.form_snapshot)
            ).scalar_one()
        assert isinstance(snap, dict)
        assert not ({"phone", "email", "wechat"} & set(snap.keys()))


class TestBoundary:
    def test_ticket_no_unique(self, migrated_engine):
        _add(migrated_engine, EventSignup, **_signup("confirmed"))
        _add(migrated_engine, EventSignup, **_signup("confirmed", member=uuid.uuid4()))
        with migrated_engine.connect() as conn:
            from sqlalchemy import select
            sids = conn.execute(select(EventSignup.__table__.c.id)).scalars().all()
        _add(migrated_engine, EventTicket, signup_id=sids[0], ticket_no="ZZZZZZ999999", token_version=1)
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventTicket, signup_id=sids[1], ticket_no="ZZZZZZ999999", token_version=1)

    def test_ticket_no_length_schema(self, migrated_engine):
        """SQLite 不强制 varchar 长度：改为断言列类型 String(12)（长度约束在应用层+PG DDL）。"""
        from sqlalchemy import inspect as sa_inspect
        col = {c["name"]: c for c in sa_inspect(migrated_engine).get_columns("event_tickets")}["ticket_no"]
        assert col["type"].__class__.__name__ == "VARCHAR"
        assert col["type"].length == 12

    def test_status_check(self, migrated_engine):
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventSignup, **_signup("accepted"))

    def test_waitlist_seq_positive(self, migrated_engine):
        with pytest.raises(IntegrityError):
            _add(migrated_engine, EventSignup, **_signup("waitlisted", seq=0))

    def test_promotion_backfill(self, migrated_engine):
        import datetime
        _add(migrated_engine, EventSignup, **_signup("waitlisted", seq=1))
        promoted = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=datetime.timezone.utc)
        with migrated_engine.begin() as conn:
            conn.execute(
                EventSignup.__table__.update()
                .values(status="confirmed", promoted_at=promoted, waitlist_seq=None)
            )
        with migrated_engine.connect() as conn:
            from sqlalchemy import select
            row = conn.execute(
                select(EventSignup.__table__.c.status, EventSignup.__table__.c.promoted_at)
            ).one()
        assert row[0] == "confirmed" and row[1] is not None
