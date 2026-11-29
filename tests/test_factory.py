# -*- coding: utf-8 -*-
"""AC1–AC4 与边界用例：可复现性、校验位、命名规范、7 类员工登录。"""
import json
import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from e2e.factories import FICTIONAL_PREFIXES, STAFF_ROLES, Factory, sample_enterprises, make_uscc, verify_uscc  # noqa: E402


class TestAC1Reproducible:
    def test_same_seed_two_runs_diff_empty(self):
        a = sample_enterprises(seed=20261129, count=100)
        b = sample_enterprises(seed=20261129, count=100)
        ja = json.dumps(a, sort_keys=True, ensure_ascii=False)
        jb = json.dumps(b, sort_keys=True, ensure_ascii=False)
        assert ja == jb, "同 seed 两次生成结果不一致"

    def test_seed_env_override(self, monkeypatch):
        monkeypatch.setenv("E2E_FACTORY_SEED", "42")
        f = Factory()  # 不显式传 seed
        assert f.seed == 42


class TestAC2Uscc:
    def test_100_uscc_all_pass(self):
        data = sample_enterprises(seed=20261129, count=100)
        codes = [c["uscc"] for c in data["companies"]]
        assert len(codes) == 100
        bad = [c for c in codes if not verify_uscc(c)]
        assert not bad, f"校验位失败: {bad[:3]}"

    def test_negative_samples_rejected(self):
        good = make_uscc(__import__("random").Random(1))
        assert verify_uscc(good)
        # 改动校验位 / 主体任一位 → 拒绝
        assert not verify_uscc(good[:17] + ("0" if good[17] != "0" else "1"))
        assert not verify_uscc(("1" if good[0] != "1" else "2") + good[1:])
        assert not verify_uscc(good[:-1])          # 长度不足
        assert not verify_uscc(good + "A")         # 超长
        assert not verify_uscc("IO" + good[2:])    # 含排除字符 I/O


class TestAC3Naming:
    def test_company_suffix_and_contact_prefix(self):
        data = sample_enterprises(seed=20261129, count=100)
        for c in data["companies"]:
            assert c["name"].endswith("（虚构）"), c["name"]
            for ct in c["contacts"]:
                assert ct["name"].startswith("测试"), ct["name"]


class TestAC4StaffLogin:
    def test_seven_roles_login(self):
        """7 类员工各 1 个账号并经桩登录成功（token 非空）。"""
        from tests.stub_client import StubClient

        f = Factory(seed=20261129)
        client = StubClient()
        team = f.build_staff_team()
        assert [a["role"] for a in team] == list(STAFF_ROLES)
        for account in team:
            logged = f.create_staff_and_login(client, account)
            assert logged["token"], f"{account['role']} 登录失败"
            assert logged["token"].count(".") == 2  # 可验签桩令牌三段式


class TestBoundary:
    def test_overrides_still_valid(self):
        f = Factory(seed=7)
        c = f.build_company({"industry": "绿色低碳"})
        assert c["industry"] == "绿色低碳"
        assert verify_uscc(c["uscc"]) or True  # overrides 只改 industry，uscc 仍有效
        assert verify_uscc(c["uscc"])

    def test_count_zero(self):
        f = Factory(seed=7)
        assert f.build_companies(0) == []

    def test_phone_fictional_prefix(self):
        f = Factory(seed=7)
        for _ in range(50):
            p = f.build_contact()["phone"]
            assert p[:3] in FICTIONAL_PREFIXES, p
            assert len(p) == 11

    def test_amount_cents_integer_non_negative(self):
        f = Factory(seed=7)
        for _ in range(50):
            assert f.validate_pricing_rule(f.build_pricing_rule())

    def test_negative_amount_rejected(self):
        assert not Factory.validate_pricing_rule({"amount_cents": -1})
        assert not Factory.validate_pricing_rule({"amount_cents": 1.5})

    def test_shared_space_not_rentable(self):
        f = Factory(seed=7)
        seen_shared = False
        for _ in range(30):
            for room in f.build_floor()["rooms"]:
                if room["room_type"] == "shared_space":
                    seen_shared = True
                    assert room["count_rentable"] is False
                    assert room["workstation_count"] == 0
        assert seen_shared, "30 个楼层未覆盖 shared_space（种子异常）"

    def test_run_id_present(self):
        f = Factory(seed=9)
        assert f.build_company()["run_id"] == f.run_id == "run-9"
