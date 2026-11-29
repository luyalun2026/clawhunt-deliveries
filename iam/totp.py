import base64
import hashlib
import hmac
import secrets
import struct
import time
import uuid

# 恢复码字符集：字母数字并去掉易混淆的 0、O、1、l、I
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
TOTP_STEP = 30
TOTP_WINDOW = 1  # 允许 ±1 个时间步（±30 秒）偏差


def b32_encode_secret(raw: bytes | None = None) -> str:
    raw = raw or secrets.token_bytes(20)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _hotp(secret_b32: str, step: int) -> str:
    key = base64.b32decode(secret_b32 + "=" * ((8 - len(secret_b32) % 8) % 8))
    msg = struct.pack(">Q", step)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000
    return f"{code:06d}"


def current_step(now: float | None = None) -> int:
    return int((now if now is not None else time.time()) // TOTP_STEP)


def verify_totp_code(secret_b32: str, code: str, now: float | None = None) -> int | None:
    """校验 6 位 TOTP，允许 ±TOTP_WINDOW 步偏差。

    返回命中的时间步；不命中返回 None。格式非法同样返回 None。
    """
    if not isinstance(code, str) or len(code) != 6 or not code.isdigit():
        return None
    base = current_step(now)
    for delta in (0, -TOTP_WINDOW, TOTP_WINDOW):
        step = base + delta
        if hmac.compare_digest(_hotp(secret_b32, step), code):
            return step
    return None


def generate_recovery_codes(n: int = 10) -> list[str]:
    """生成 n 个恢复码：xxxx-xxxx，字符集不含 0/O/1/l/I。"""
    codes = []
    for _ in range(n):
        body = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(8))
        codes.append(f"{body[:4]}-{body[4:]}")
    return codes


def recovery_code_valid_format(code: str) -> bool:
    if len(code) != 9 or code[4] != "-":
        return False
    return all(ch in RECOVERY_ALPHABET for ch in code[:4] + code[5:])


def new_challenge_id() -> str:
    return str(uuid.uuid4())
