"""AC3：恢复码一次性、regenerate 后旧码全部失效、recovery_codes_low 阈值。"""
import pytest

from iam import service
from iam.service import seed_totp_code_for_test


@pytest.fixture()
def env(session):
    user = "user-ac3"
    secret, codes = service.enable_totp_and_recovery(session, user, "MFRGGZDFMZTWQ2LK")
    ch = service.issue_challenge(session, user)
    return user, codes, ch.id


def test_recovery_used_once(session, env):
    user, codes, chid = env
    code = codes[0]
    resp, reason = service.verify_recovery(session, chid, code)
    assert resp is not None and reason == "ok"
    assert resp["amr"] == ["pwd", "recovery"]
    assert resp["recovery_codes_low"] is False

    ch2 = service.issue_challenge(session, user)
    resp2, reason2 = service.verify_recovery(session, ch2.id, code)
    assert resp2 is None and reason2 == "bad_code"


def test_regenerate_invalidates_all_old_codes(session, env):
    user, codes, _ = env
    from iam.models import UserTotp
    secret_row = session.get(UserTotp, user)
    totp_code = seed_totp_code_for_test(secret_row.secret_b32)
    new_codes, reason = service.regenerate_recovery_codes(session, user, totp_code)
    assert new_codes is not None and reason == "ok"
    assert len(new_codes) == 10

    for old in codes:
        ch = service.issue_challenge(session, user)
        resp, r = service.verify_recovery(session, ch.id, old)
        assert resp is None and r == "bad_code"

    ch2 = service.issue_challenge(session, user)
    resp, r = service.verify_recovery(session, ch2.id, new_codes[0])
    assert resp is not None


def test_regenerate_requires_current_totp(session, env):
    user, codes, _ = env
    new_codes, reason = service.regenerate_recovery_codes(session, user, "000000")
    assert new_codes is None and reason == "bad_code"
    # 旧码仍可用
    ch = service.issue_challenge(session, user)
    resp, _ = service.verify_recovery(session, ch.id, codes[0])
    assert resp is not None


def test_recovery_codes_low_flag(session, env):
    user, codes, _ = env
    for c in codes[:7]:
        ch = service.issue_challenge(session, user)
        resp, _ = service.verify_recovery(session, ch.id, c)
        assert resp is not None
        left = resp["remaining_recovery_codes"]
        if left < 3:
            assert resp["recovery_codes_low"] is True
        else:
            assert resp["recovery_codes_low"] is False
    # 用掉第 8 个：剩 2 < 3 → low
    ch = service.issue_challenge(session, user)
    resp, _ = service.verify_recovery(session, ch.id, codes[7])
    assert resp["remaining_recovery_codes"] == 2
    assert resp["recovery_codes_low"] is True
