"""补充：恢复码字符集与格式、auth_events 三类事件落库。"""
import pytest

from iam import totp
from iam import service


def test_recovery_format_charset():
    codes = totp.generate_recovery_codes(10)
    assert len(codes) == 10
    for c in codes:
        assert totp.recovery_code_valid_format(c)
        body = c[:4] + c[5:]
        assert len(body) == 8
        assert not (set("0O1lI") & set(body)), f"易混字符出现: {c}"


def test_recovery_format_rejects():
    for bad in ("abcd-efg0", "abcd_efgh", "abcd-efgi", "abcde-fgh", "ABCD-EFGH"):
        assert not totp.recovery_code_valid_format(bad)


def test_totp_code_format(session):
    secret = totp.b32_encode_secret()
    code = service.seed_totp_code_for_test(secret)
    assert len(code) == 6 and code.isdigit()


def test_auth_events_recorded(session):
    from sqlalchemy import select
    from iam.models import AuthEvent
    user = "user-events"
    secret, _c = service.enable_totp_and_recovery(session, user)
    code = service.seed_totp_code_for_test(secret)
    ch = service.issue_challenge(session, user)
    service.verify_totp(session, ch.id, code)  # totp_success

    ch2 = service.issue_challenge(session, user)
    service.verify_totp(session, ch2.id, code)  # totp_fail (replay)

    ch3 = service.issue_challenge(session, user)
    codes = session.scalars(
        select(__import__("iam").models.UserRecoveryCode).where(
            __import__("iam").models.UserRecoveryCode.user_id == user
        )
    ).all()
    # 恢复码明文不落库，无法从 hash 反查；用 regenerate+立即验证的方式造 recovery_used
    new_codes, _ = service.regenerate_recovery_codes(session, user, service.seed_totp_code_for_test(secret, 1))
    ch4 = service.issue_challenge(session, user)
    service.verify_recovery(session, ch4.id, new_codes[0])  # recovery_used

    types = [e.event_type for e in session.scalars(select(AuthEvent)).all()]
    assert "totp_success" in types
    assert "totp_fail" in types
    assert "recovery_used" in types


def test_recovery_plaintext_not_stored(session):
    """库中只存哈希。"""
    from sqlalchemy import select
    from iam.models import UserRecoveryCode
    user = "user-hash"
    secret2, codes = service.enable_totp_and_recovery(session, user)
    rows = session.scalars(select(UserRecoveryCode).where(UserRecoveryCode.user_id == user)).all()
    assert len(rows) == 10
    hashes = {r.code_hash for r in rows}
    for c in codes:
        assert c not in hashes and f"{c}" != r"{c}"
        assert c.encode().hex() not in hashes
