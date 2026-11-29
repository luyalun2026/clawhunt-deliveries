"""AC4：同一 challenge 第 6 次尝试返回 401 且 challenge 已作废。"""
import pytest

from iam import service
from iam.service import seed_totp_code_for_test


@pytest.fixture()
def env(session):
    user = "user-ac4"
    secret, _codes = service.enable_totp_and_recovery(session, user, "MFRGGZDFMZTWQ2LK")
    ch = service.issue_challenge(session, user)
    return user, secret, ch.id


def test_sixth_attempt_voids_challenge(session, env):
    user, secret, chid = env
    good_code = seed_totp_code_for_test(secret)

    # 4 次错误尝试（challenge 仍可用）
    for i in range(4):
        resp, reason = service.verify_totp(session, chid, "00000" + str(i))
        assert resp is None

    # 第 5 次尝试给正确码：正常通过（次数上限为"超过 5 次"即第 6 次起拒绝）
    resp, reason = service.verify_totp(session, chid, good_code)
    assert resp is not None, reason

    # 新 challenge 验证"第 6 次"路径：5 次错误后 challenge 作废
    ch2 = service.issue_challenge(session, user)
    for i in range(5):
        resp, _ = service.verify_totp(session, ch2.id, "00000" + str(i))
    resp6, reason6 = service.verify_totp(session, ch2.id, good_code)
    assert resp6 is None
    assert reason6 == "challenge_invalid"  # challenge 已作废

    from sqlalchemy import select
    from iam.models import Challenge
    ch_row = session.scalars(select(Challenge).where(Challenge.id == ch2.id)).one()
    assert ch_row.voided == 1 and ch_row.attempts >= 5

    # 账号失败计数已累计
    from iam.models import AccountFailCount
    fails = session.get(AccountFailCount, user)
    assert fails is not None and fails.fails >= 5


def test_expired_challenge_rejected(session, env):
    from freezegun import freeze_time
    user, secret, _ = env
    with freeze_time("2026-11-29 12:00:00"):
        ch = service.issue_challenge(session, user)
        code = seed_totp_code_for_test(secret)
    with freeze_time("2026-11-29 12:05:00"):  # TTL 120s 已过
        resp, reason = service.verify_totp(session, ch.id, code)
    assert resp is None and reason == "challenge_invalid"


def test_bad_format_code(session, env):
    """格式非法码返回 401 并计入尝试（与错误码同等处理，README 有说明）。"""
    user, secret, _ = env
    ch = service.issue_challenge(session, user)
    resp, reason = service.verify_totp(session, ch.id, "12ab")
    assert resp is None and reason == "bad_code"
    from iam.models import AccountFailCount
    fails = session.get(AccountFailCount, user)
    assert fails is not None and fails.fails == 1
