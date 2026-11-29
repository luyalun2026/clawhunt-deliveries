# -*- coding: utf-8 -*-
"""虚构测试数据工厂：会员企业、联系人、员工账号、楼层与房源、价格规则。

- Faker zh_CN + random.Random(seed) + 受控 uuid 生成器，同一 seed 两次生成 diff 为空。
- build_* 只生成字典；create_* 调用接口落库（client 参数注入，桩或真实接口）。
- count 批量参数与 overrides 覆盖；所有记录带 run_id 标签。
"""
from __future__ import annotations

import os
import random
import uuid

from faker import Faker

DEFAULT_SEED = 20261129
RUN_PREFIX = "run"

_industry_dict = [
    "智能制造", "现代服务", "生物医药", "数字经济", "绿色低碳",
    "文化创意", "现代农业", "新材料", "高端装备", "集成电路",
]

# 虚构号段（现网未分配/reserved 语义，不与真实号段重叠；README 有说明）
FICTIONAL_PREFIXES = ("190", "192")

STAFF_ROLES = (
    "招商顾问", "运营主管", "会所负责人", "会员经理", "前台", "财务", "管理员",
)

ROOM_TYPES = {
    "private_office": {"label": "独立办公室", "has_workstations": True, "count_rentable": True},
    "open_desk": {"label": "开放工位区", "has_workstations": True, "count_rentable": True},
    "shared_space": {"label": "共享空间", "has_workstations": False, "count_rentable": False},
}


class Factory:
    """同一实例内顺序确定；跨实例同 seed 结果一致。"""

    def __init__(self, seed: int | None = None):
        self.seed = int(seed if seed is not None else os.environ.get("E2E_FACTORY_SEED", DEFAULT_SEED))
        self._rng = random.Random(self.seed)
        self._fake = Faker("zh_CN")
        self._fake.seed_instance(self.seed)
        self._uuid_rng = random.Random(self.seed + 1)
        self._seq = 0
        self.run_id = f"{RUN_PREFIX}-{self.seed}"

    # ---- 受控工具 ----
    def _uuid(self) -> str:
        """受控 uuid4（同 seed 可复现）。"""
        b = self._uuid_rng.getrandbits(128).to_bytes(16, "big")
        return str(uuid.UUID(bytes=b, version=4))

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _apply(self, data: dict, overrides: dict | None) -> dict:
        if overrides:
            data.update(overrides)
        data.setdefault("run_id", self.run_id)
        return data

    # ---- 会员企业 ----
    def build_company(self, overrides: dict | None = None) -> dict:
        from .uscc import make_uscc

        n = self._next_seq()
        word = self._fake.word()
        industry = self._rng.choice(_industry_dict)
        data = {
            "name": f"示例{word}{self._rng.choice(['科技', '贸易', '制造', '物流', '咨询', '文化'])}有限公司（虚构）",
            "uscc": make_uscc(self._rng),
            "industry": industry,
            "lifecycle_status": self._rng.choice(["prospect", "signing", "active", "at_risk", "churned"]),
            "seq": n,
        }
        return self._apply(data, overrides)

    def build_companies(self, count: int = 1, overrides: dict | None = None) -> list[dict]:
        return [self.build_company(dict(overrides or {})) for _ in range(count)]

    # ---- 联系人 ----
    def build_contact(self, overrides: dict | None = None) -> dict:
        n = self._next_seq()
        phone = self._rng.choice(FICTIONAL_PREFIXES) + "".join(self._rng.choice("0123456789") for _ in range(8))
        data = {
            "name": f"测试{self._rng.choice('甲乙丙丁戊')}%02d" % n,
            "phone": phone,
            "title": self._rng.choice(["总经理", "采购总监", "办公室主任", "市场经理", "行政专员"]),
            "is_decision_maker": self._rng.random() < 0.3,
        }
        return self._apply(data, overrides)

    # ---- 员工账号（7 类） ----
    def build_staff_account(self, role: str | None = None, overrides: dict | None = None) -> dict:
        n = self._next_seq()
        role = role or STAFF_ROLES[n % len(STAFF_ROLES)]
        data = {
            "username": f"staff_{self._rng.choice('abc')}%03d" % n,
            "display_name": f"{self._rng.choice('王李张刘陈杨周吴')}{role[:2]}（虚构）",
            "role": role,
        }
        return self._apply(data, overrides)

    def build_staff_team(self, overrides: dict | None = None) -> list[dict]:
        """7 类岗位各 1 个账号。"""
        return [self.build_staff_account(role=role, overrides=dict(overrides or {})) for role in STAFF_ROLES]

    # ---- 楼层与房源 ----
    def build_floor(self, floor_no: int | None = None, overrides: dict | None = None) -> dict:
        n = floor_no if floor_no is not None else self._next_seq() % 20 + 1
        rooms = []
        for _ in range(self._rng.randint(2, 5)):
            rtype = self._rng.choice(list(ROOM_TYPES))
            spec = ROOM_TYPES[rtype]
            rooms.append({
                "room_type": rtype,
                "label": spec["label"],
                "workstation_count": self._rng.randint(2, 12) if spec["has_workstations"] else 0,
                "count_rentable": spec["count_rentable"],
            })
        data = {"floor_no": n, "rooms": rooms}
        return self._apply(data, overrides)

    # ---- 价格规则样例 ----
    def build_pricing_rule(self, overrides: dict | None = None) -> dict:
        data = {
            "membership_tier": self._rng.choice(["standard", "gold", "platinum"]),
            "space_type": self._rng.choice(list(ROOM_TYPES)),
            "term_months": self._rng.choice([3, 6, 12, 24]),
            "payment_method": self._rng.choice(["monthly", "quarterly", "yearly"]),
            "amount_cents": self._rng.randrange(50_000, 2_000_000),  # 整数分
        }
        return self._apply(data, overrides)

    @staticmethod
    def validate_pricing_rule(rule: dict) -> bool:
        amt = rule.get("amount_cents")
        return isinstance(amt, int) and amt >= 0

    # ---- create_*（接口落库；client 注入） ----
    def create_company(self, client, overrides: dict | None = None) -> dict:
        payload = self.build_company(overrides)
        resp = client.post("/api/crm/companies", json=payload)
        payload["server_id"] = resp.json().get("id")
        return payload

    def create_staff_and_login(self, client, account: dict) -> dict:
        resp = client.post("/api/iam/staff", json=account)
        account["server_id"] = resp.json().get("id")
        login = client.post("/stub/login", json={"username": account["username"]})
        account["token"] = login.json().get("token")
        return account


def sample_enterprises(seed: int | None = None, count: int = 100) -> dict:
    """样例输出：100 家企业 + 联系人 + 房源 + 价格规则，写 JSON 用。"""
    f = Factory(seed)
    companies = []
    for c in f.build_companies(count):
        c["contacts"] = [f.build_contact() for _ in range(f._rng.randint(1, 3))]
        c["floors"] = [f.build_floor() for _ in range(f._rng.randint(1, 2))]
        c["pricing_rules"] = [f.build_pricing_rule() for _ in range(f._rng.randint(1, 2))]
        companies.append(c)
    return {"seed": f.seed, "run_id": f.run_id, "count": len(companies), "companies": companies}
