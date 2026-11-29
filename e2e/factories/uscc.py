# -*- coding: utf-8 -*-
"""统一社会信用代码（GB 32100-2017）：生成 + 校验位验证。

字符集：数字与大写英文字母（不含 I、O、S、V、Z），共 30 个字符。
第 18 位为校验码：前 17 位按加权因子求和 mod 31 定位。
"""
CHARS = "0123456789ABCDEFGHJKLMNPQRTUWXY"
_WEIGHTS = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28]


def verify_uscc(uscc: str) -> bool:
    """校验 18 位统一社会信用代码的格式与校验位。"""
    if not isinstance(uscc, str) or len(uscc) != 18:
        return False
    if any(ch not in CHARS for ch in uscc):
        return False
    total = sum(CHARS.index(ch) * w for ch, w in zip(uscc[:17], _WEIGHTS))
    check = (31 - total % 31) % 31
    return CHARS[check] == uscc[17]


def make_uscc(rng) -> str:
    """生成一个通过校验位的虚构统一社会信用代码。"""
    body = "".join(rng.choice(CHARS) for _ in range(17))
    total = sum(CHARS.index(ch) * w for ch, w in zip(body, _WEIGHTS))
    check = (31 - total % 31) % 31
    return body + CHARS[check]
