"""AC1：同一 TOTP 码第二次提交返回 401（防重放）。"""
import pytest

from iam import service
from iam.service import seed_totp_code_for_test


@pytest.fixture()
def env(session):
    """开启 TOTP + 恢复码 + 可用 challenge，返回 (user_id, secret)。"""
    user = "user-0001"
    secret, _codes = service.enable_totp_and_recovery(session, user, "MFRGGZDFMZTWQ2LK")
    ch = service.issue_challenge(session, user)
    return user, secret, ch.id


def test_same_code_second_submit_rejected(session, env):
    _, secret, chid = env
    code = seed_totp_code_for_test(secret)
    resp, reason = service.verify_totp(session, chid, code)
    assert resp is not None and reason == "ok"

    ch2 = service.issue_challenge(session, "user-0001")
    resp2, reason2 = service.verify_totp(session, ch2.id, code)
    assert resp2 is None
    assert reason2 == "replay"

    # 事件记录：totp_success 一条、totp_fail(replay) 一条
    from sqlalchemy import select
    from iam.models import AuthEvent
    evs = session.scalars(select(AuthEvent).order_by(AuthEvent.at)).all()
    types = [e.event_type for e in evs]
    assert types.count("totp_success") >= 1
    assert "totp_fail" in types


def test_new_code_in_next_step_ok(session, env):
    """重放被拒后，下一时间步的新码仍可正常登录。"""
    _, secret, chid = env
    code = seed_totp_code_for_test(secret)
    resp, reason = service.verify_totp(session, chid, code)
    assert resp is not None

    code2 = seed_totp_code_for_test(secret, step_offset=1)
    ch2 = service.issue_challenge(session, "user-0001")
    resp2, reason2 = service.verify_totp(session, ch2.id, code2)
    assert resp2 is not None and reason2 == "ok"
    assert resp2["amr"] == ["pwd", "otp"]
