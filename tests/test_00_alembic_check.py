"""AC1（前半）：alembic check 零漂移——模型元数据与迁移后的库完全一致。"""
import pytest
from alembic import command
from sqlalchemy import inspect


def test_alembic_check_zero_drift(migrated_engine, tmp_path):
    insp = inspect(migrated_engine)
    names = insp.get_table_names()
    for t in ("events", "event_signups", "event_tickets", "event_checkins"):
        assert t in names
    from conftest import make_cfg

    cfg, url = make_cfg(tmp_path / "chk.sqlite")
    command.upgrade(cfg, "head")
    try:
        command.check(cfg)
    finally:
        command.downgrade(cfg, "base")


def test_ac1_roundtrip_columns(migrated_engine):
    insp = inspect(migrated_engine)
    common = {"id", "org_id", "site_id", "created_at", "created_by", "updated_at", "deleted_at"}
    for t in ("events", "event_signups", "event_tickets", "event_checkins"):
        cols = {c["name"] for c in insp.get_columns(t)}
        assert common <= cols, f"{t} 缺统一字段: {common - cols}"
    signup_cols = {c["name"] for c in insp.get_columns("event_signups")}
    for c in ("event_id", "member_id", "company_id", "status", "waitlist_seq",
              "form_snapshot", "review_note", "reviewed_by", "reviewed_at",
              "cancelled_at", "cancel_reason", "promoted_at"):
        assert c in signup_cols
