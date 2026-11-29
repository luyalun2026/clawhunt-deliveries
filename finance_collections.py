# -*- coding: utf-8 -*-
"""
【S4-FIN-015】会员空间平台 · 回款报表与驾驶舱回款指标接口（交付包主程序）

设计要点（为什么这么做）：
- 报表接口与指标接口必须「同一组口径函数」，禁止各算一套 —— 本文件把全部口径
  集中在 compute_criteria()（及它派生的五个指标），两个入口只做分组/包装，
  从结构上杜绝「两套算法数值不一致」这类缺陷。
- 金额一律以「分」存整数（项目统一技术约定），全程不做浮点金额；回款率用
  Fraction 精确表示，仅在输出层转小数，避免 0.61 这类精度漂移污染验收比对。
- 纯 Python 标准库（交付规格第 2 条）：Redis 缓存用内存字典模拟（TTL 与失效
  语义一致），真实 Redis 只需替换 CacheStore，README 写明对接点。
- xlsx 导出用 zipfile 手写最小 OOXML，不引入 openpyxl，同样满足「导出 xlsx」。

CLI 子命令：
  python finance_collections.py build                              # 生成 30 分期 + 20 核销样例数据
  python finance_collections.py run --period 2026-06 --group-by sales_rep
  python finance_collections.py verify                             # 跑全量测试并写 outputs/verification-run.txt
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import unittest
import zipfile
import xml.etree.ElementTree as ET
import hashlib
import threading
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "outputs"
CONFIG_DIR = ROOT / "configs"

CACHE_TTL_SECONDS = 600  # 指标缓存 10 分钟（与 Redis 对接点语义一致）
_PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")  # period 只允许 YYYY-MM


def _validate_inputs(installments, period, rep_scope):
    """缓存 key 的输入全部先校验（period 格式、顾问范围必须真实存在），
    拒绝任意字符串进入缓存命名空间 —— 防止 key 污染/碰撞。"""
    if not _PERIOD_RE.match(period or ""):
        raise ValueError("period 必须为 YYYY-MM 格式")
    if rep_scope is not None and rep_scope not in {it["sales_rep"] for it in installments}:
        raise ValueError("rep_scope 必须是数据中已存在的招商顾问名")

# ---------------------------------------------------------------------------
# 数据模型（dict 结构，键名与统一技术约定的业务字段对齐）
# 分期 installment: {id, org_id, sales_rep, floor, fee_type, amount(分),
#                    due_date, status: open|paid|waived|cancelled, is_deposit}
# 核销 writeoff:    {id, installment_id, amount(分), date(核销日期)}
# ---------------------------------------------------------------------------

def build_sample_data():
    """构造 30 条分期 + 20 条核销（完全确定性，无随机数 —— 交付规格第 4 条）。

    数据设计（手算期望表见 configs/expected.json）：
    - 期间 2026-06：i1-i9、i19、i24 到期在 6 月（正常应收）
    - i10 waived / i11 cancelled / i12 押金 —— 验证不计入回款率
    - i20-i23 到期在 3~5 月 —— 构成 6 月末的账龄分布
    - w19/w20 为 7 月核销 —— 验证不影响 6 月口径
    """
    inst = [
        # (id, sales_rep, floor, fee_type, amount, due, status, deposit)
        ("i01", "张顾问", "A", "会员费",   100000, "2026-06-05", "paid",      False),
        ("i02", "张顾问", "A", "工位费",    80000, "2026-06-10", "paid",      False),
        ("i03", "李顾问", "B", "会议室",    60000, "2026-06-12", "paid",      False),
        ("i04", "李顾问", "B", "增值服务",  50000, "2026-06-15", "paid",      False),
        ("i05", "王顾问", "C", "会员费",    70000, "2026-06-20", "paid",      False),
        ("i06", "赵顾问", "C", "工位费",    90000, "2026-06-08", "open",      False),
        ("i07", "赵顾问", "A", "会议室",    45000, "2026-06-18", "open",      False),
        ("i08", "赵顾问", "A", "会员费",    30000, "2026-06-10", "open",      False),
        ("i09", "张顾问", "B", "工位费",    35000, "2026-06-25", "open",      False),
        ("i10", "李顾问", "C", "会员费",    20000, "2026-06-15", "waived",    False),
        ("i11", "王顾问", "A", "会议室",    15000, "2026-06-16", "cancelled", False),
        ("i12", "赵顾问", "B", "押金",      25000, "2026-06-20", "paid",      True),
        ("i13", "张顾问", "A", "会员费",    55000, "2026-07-05", "paid",      False),
        ("i14", "李顾问", "B", "工位费",    65000, "2026-07-15", "paid",      False),
        ("i15", "王顾问", "C", "会议室",    75000, "2026-08-01", "open",      False),
        ("i16", "赵顾问", "A", "增值服务",  40000, "2026-07-10", "paid",      False),
        ("i17", "张顾问", "C", "会员费",    48000, "2026-07-20", "paid",      False),
        ("i18", "李顾问", "A", "工位费",    52000, "2026-07-25", "open",      False),
        ("i19", "王顾问", "B", "会员费",    18000, "2026-06-02", "open",      False),
        ("i20", "赵顾问", "C", "工位费",    22000, "2026-05-25", "open",      False),
        ("i21", "张顾问", "A", "会议室",    26000, "2026-05-10", "open",      False),
        ("i22", "李顾问", "B", "增值服务",  14000, "2026-04-15", "open",      False),
        ("i23", "赵顾问", "A", "会员费",    33000, "2026-03-20", "open",      False),
        ("i24", "王顾问", "C", "工位费",    12000, "2026-06-29", "open",      False),
        ("i25", "李顾问", "C", "增值服务",  26000, "2026-07-08", "paid",      False),
        ("i26", "王顾问", "A", "会员费",    29000, "2026-07-12", "paid",      False),
        ("i27", "赵顾问", "B", "工位费",    31000, "2026-07-18", "open",      False),
        ("i28", "张顾问", "C", "会议室",    27000, "2026-07-22", "paid",      False),
        ("i29", "李顾问", "A", "会员费",    23000, "2026-07-26", "open",      False),
        ("i30", "王顾问", "B", "增值服务",  28000, "2026-07-30", "paid",      False),
    ]
    installments = [
        {"id": i, "org_id": "org-demo", "sales_rep": rep, "floor": fl,
         "fee_type": ft, "amount": amt, "due_date": due, "status": st,
         "is_deposit": dep}
        for (i, rep, fl, ft, amt, due, st, dep) in inst
    ]
    wo = [
        # (id, installment, amount, date) —— 全部核销日期与金额均确定
        ("w01", "i01", 100000, "2026-06-10"),
        ("w02", "i02",  80000, "2026-06-15"),
        ("w03", "i03",  60000, "2026-06-18"),
        ("w04", "i04",  50000, "2026-06-20"),
        ("w05", "i05",  70000, "2026-06-25"),
        ("w06", "i06",  40000, "2026-06-15"),
        ("w07", "i07",  25000, "2026-06-22"),
        ("w08", "i12",  25000, "2026-06-28"),
        ("w09", "i17",  48000, "2026-07-22"),
        ("w10", "i13",  55000, "2026-07-06"),
        ("w11", "i14",  65000, "2026-07-15"),
        ("w12", "i16",  40000, "2026-07-10"),
        ("w13", "i25",  26000, "2026-07-08"),
        ("w14", "i26",  29000, "2026-07-12"),
        ("w15", "i28",  27000, "2026-07-22"),
        ("w16", "i15",  30000, "2026-07-20"),
        ("w17", "i27",  10000, "2026-07-18"),
        ("w18", "i30",  28000, "2026-07-30"),
        ("w19", "i06",  10000, "2026-07-05"),   # 7 月核销，不影响 6 月口径
        ("w20", "i08",   5000, "2026-07-02"),   # 同上
    ]
    writeoffs = [{"id": w, "installment_id": p, "amount": a, "date": d}
                 for (w, p, a, d) in wo]
    return installments, writeoffs


def load_data():
    inst_path = DATA_DIR / "installments.json"
    wo_path = DATA_DIR / "writeoffs.json"
    if not inst_path.exists():
        run_build()
    return (json.loads(inst_path.read_text(encoding="utf-8")),
            json.loads(wo_path.read_text(encoding="utf-8")))


def run_build():
    DATA_DIR.mkdir(exist_ok=True)
    installments, writeoffs = build_sample_data()
    assert len(installments) == 30 and len(writeoffs) == 20
    (DATA_DIR / "installments.json").write_text(
        json.dumps(installments, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA_DIR / "writeoffs.json").write_text(
        json.dumps(writeoffs, ensure_ascii=False, indent=1), encoding="utf-8")
    return installments, writeoffs


# ---------------------------------------------------------------------------
# 口径函数（唯一实现；报表与指标接口都从这里取数 —— 禁止两套算法）
# ---------------------------------------------------------------------------

def period_bounds(period):
    """'YYYY-MM' → (first_day, last_day)。"""
    y, m = int(period[:4]), int(period[5:7])
    first = dt.date(y, m, 1)
    last = dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)
    return first, last


def _paid_amount_by(inst_id, writeoffs, upto=None):
    """某分期的累计核销额（可截止某日）。"""
    total = 0
    for w in writeoffs:
        if w["installment_id"] != inst_id:
            continue
        if upto and w["date"] > upto:
            continue
        total += w["amount"]
    return total


def compute_criteria(installments, writeoffs, period):
    """统一口径（README「口径库」逐条对应本函数）：
    - 应收       = 到期日在期间内的分期金额之和（waived/cancelled 不计入；押金单列不计入）
    - 实收       = 期间内的核销金额（按核销日期，含押金核销）
    - 当期回款率 = 期间内到期且在期末前结清的金额 ÷ 期间应收（押金不参与分子分母）
    - 逾期       = 期末时点 status=open 且到期日早于期末的分期（不含押金/waived/cancelled）
    - 账龄       = 逾期分期按「期末 - 到期日」分桶：1-30 / 31-60 / 61-90 / 90 天以上
    """
    first, last = period_bounds(period)
    # 实收按「分期归属」过滤：只统计属于当前集合内分期的核销
    # （全量集合=全部核销；分组/顾问范围集合=该范围分期的核销），
    # 保证分组行实收合计 = 汇总实收，口径不漂移。
    inst_ids = {it["id"] for it in installments}
    receivable = 0
    settled_in_period = 0
    deposit_due = 0
    overdue_amount = 0
    overdue_count = 0
    aging = {"1-30": 0, "31-60": 0, "61-90": 0, "90+": 0}
    aging_count = {"1-30": 0, "31-60": 0, "61-90": 0, "90+": 0}
    received = sum(w["amount"] for w in writeoffs
                   if w["installment_id"] in inst_ids
                   and first.isoformat() <= w["date"] <= last.isoformat())
    buckets = [("1-30", 1, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("90+", 91, 10**9)]

    for it in installments:
        due = it["due_date"]
        in_period = first.isoformat() <= due <= last.isoformat()
        if it["is_deposit"]:
            if in_period and it["status"] != "cancelled":
                deposit_due += it["amount"]
            continue  # 押金单列，不进应收/回款率/逾期
        if it["status"] in ("waived", "cancelled"):
            continue  # 不计入应收
        if in_period:
            receivable += it["amount"]
            paid = _paid_amount_by(it["id"], writeoffs, upto=last.isoformat())
            if paid >= it["amount"]:
                settled_in_period += it["amount"]
        if it["status"] == "open" and due < last.isoformat():
            # 期末时点的逾期：只计「截止期末」的核销（7 月核销不影响 6 月口径）
            paid_all = _paid_amount_by(it["id"], writeoffs, upto=last.isoformat())
            remain = it["amount"] - paid_all
            if remain > 0:
                overdue_amount += remain
                overdue_count += 1
                days = (last - dt.date.fromisoformat(due)).days
                for name, lo, hi in buckets:
                    if lo <= days <= hi:
                        aging[name] += remain; aging_count[name] += 1
                        break
    rate = Fraction(settled_in_period, receivable) if receivable else Fraction(0)
    return {
        "period": period,
        "receivable": receivable,          # 应收（分）
        "received": received,              # 实收（分）
        "collection_rate": rate,           # 当期回款率（精确分数）
        "settled_in_period": settled_in_period,
        "overdue_amount": overdue_amount,  # 逾期金额（分）
        "overdue_count": overdue_count,    # 逾期笔数
        "aging_amount": aging,
        "aging_count": aging_count,
        "deposit_due": deposit_due,        # 押金单列（分）
    }


def group_by_key(installments, writeoffs, period, key_field):
    """报表分组：与指标共用 compute_criteria 的口径，仅换分组维度。
    分组行内的五项指标同样来自 compute_criteria（按组过滤后重算）。"""
    rows = []
    # 分组键含押金分期（押金单列为独立行，其核销计入该行实收，保证行合计=汇总）；
    # waived/cancelled 无核销、不计应收，不产生分组行。
    keys = sorted({it[key_field] for it in installments
                   if it["status"] not in ("waived", "cancelled")})
    for k in keys:
        sub_i = [it for it in installments if it[key_field] == k]
        c = compute_criteria(sub_i, writeoffs, period)
        rows.append({key_field: k, "receivable": c["receivable"],
                     "received": c["received"],
                     "collection_rate": float(c["collection_rate"]),
                     "overdue_amount": c["overdue_amount"],
                     "overdue_count": c["overdue_count"]})
    return rows


def _scope_installments(installments, rep_scope=None, org_id=None):
    """数据范围过滤（S2-IAM 对接点）：招商顾问只能查本人数据。
    真实部署由 IAM 中间件注入 current_rep/org_id 后在此入口收窄集合；
    口径函数本身不动。"""
    rows = installments
    if org_id:
        rows = [it for it in rows if it.get("org_id") == org_id]
    if rep_scope:
        rows = [it for it in rows if it["sales_rep"] == rep_scope]
    return rows


def compute_report(installments, writeoffs, period, group_by="month", rep_scope=None):
    scoped = _scope_installments(installments, rep_scope=rep_scope)
    c = compute_criteria(scoped, writeoffs, period)
    if group_by == "month":
        # month 行与指标接口 compute_metrics_cached 同 key 集合（AC3：两接口同一期间数值完全一致）
        rows = [{"month": period, **{k: (float(v) if k == "collection_rate" else v)
                 for k, v in c.items()
                 if k in ("receivable", "received", "collection_rate",
                          "overdue_amount", "overdue_count",
                          "deposit_due", "aging_amount", "aging_count")}}]
    else:
        rows = group_by_key(scoped, writeoffs, period, group_by)
    return {
        "period": period,
        "group_by": group_by,
        "totals": {
            "receivable": c["receivable"], "received": c["received"],
            "collection_rate": float(c["collection_rate"]),
            "overdue_amount": c["overdue_amount"],
            "overdue_count": c["overdue_count"],
            "deposit_due": c["deposit_due"],
            "aging_amount": c["aging_amount"], "aging_count": c["aging_count"],
        },
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# 缓存：默认内存实现（离线测试零依赖）；设 REDIS_URL 环境变量即切换真实 Redis
# （redis-py），两者语义一致：TTL 10 分钟 + 核销主动失效。见 make_cache()。
# ---------------------------------------------------------------------------

CACHE_MAX_ENTRIES = 256  # 防止唯一签名无限增长（超出按最旧淘汰）


class CacheStore:
    """内存缓存（Redis 语义等价）：get/set(带 TTL)/invalidate_all，
    线程安全（Lock 保护），容量有界（超限淘汰最旧条目）。"""
    def __init__(self, max_entries=CACHE_MAX_ENTRIES):
        self._store = {}
        self._now = 0.0  # 可注入时钟，便于测试
        self._lock = threading.Lock()
        self._max = max_entries

    def _tick(self):
        import time
        self._now = time.time()

    def get(self, key):
        with self._lock:
            self._tick()
            item = self._store.get(key)
            if not item:
                return None
            value, ts = item
            if self._now - ts > CACHE_TTL_SECONDS:
                del self._store[key]
                return None
            return value

    def set(self, key, value):
        with self._lock:
            self._tick()
            self._store[key] = (value, self._now)
            if len(self._store) > self._max:  # 容量有界：先清过期，仍超限淘汰最旧
                for k in [k for k, (v, ts) in self._store.items()
                          if self._now - ts > CACHE_TTL_SECONDS]:
                    del self._store[k]
                while len(self._store) > self._max:
                    del self._store[min(self._store, key=lambda k: self._store[k][1])]

    def invalidate_all(self):
        with self._lock:
            self._store.clear()


class RedisCache:
    """真实 Redis 适配器（redis-py）：语义与 CacheStore 严格一致。
    设 REDIS_URL 即由 make_cache() 启用；失效用 SCAN 只删本应用键。"""
    PREFIX = "metrics:"

    def __init__(self, url):
        import redis  # pip install redis
        self._r = redis.Redis.from_url(url, decode_responses=True)

    def get(self, key):
        import json as _json
        raw = self._r.get(self.PREFIX + key)
        return None if raw is None else _json.loads(raw)

    def set(self, key, value):
        import json as _json
        self._r.setex(self.PREFIX + key, CACHE_TTL_SECONDS, _json.dumps(value))

    def invalidate_all(self):
        self._r.delete(*self._r.scan_iter(match=self.PREFIX + "*"))


def make_cache():
    """REDIS_URL 已设 → RedisCache（真实 Redis，TTL 600s）；否则内存 CacheStore。"""
    import os
    url = os.environ.get("REDIS_URL")
    if url:
        try:
            return RedisCache(url)
        except ImportError:
            pass  # 未装 redis-py：退回内存实现（语义一致）
    return CacheStore()


_CACHE = make_cache()
_compute_lock = threading.Lock()  # compute_metrics_cached 双检锁（消除并发重复计算竞态）


def record_writeoff(writeoffs, installment_id, amount, date, writeoff_id=None):
    """核销入账 → 主动失效指标缓存（口径：核销或状态变化时主动失效）。
    ID 取既有最大序号 +1（非列表长度），避免预置核销导致 ID 碰撞覆盖。"""
    if writeoff_id is None:
        nums = [int(w["id"][1:]) for w in writeoffs
                if w["id"].startswith("w") and w["id"][1:].isdigit()]
        writeoff_id = "w%03d" % (max(nums, default=0) + 1)
    writeoffs.append({"id": writeoff_id, "installment_id": installment_id,
                      "amount": amount, "date": date})
    _CACHE.invalidate_all()
    return writeoff_id


def compute_metrics_cached(installments, writeoffs, period, rep_scope=None):
    """指标接口入口：结果缓存 10 分钟，核销后由 record_writeoff 主动失效。
    缓存 key 含 org_id + period + 顾问范围 + 核销签名（笔数:金额和）——
    组织/顾问隔离之外，key 本身随核销内容变化：即使调用方绕过
    record_writeoff 直接改 writeoffs，缓存也不会返回旧值（双重保险）。
    并发安全：双检锁——未命中后在 _compute_lock 内复检再计算写入，
    同一 key 并发请求只有一次真实计算（消除重复计算竞态）。"""
    _validate_inputs(installments, period, rep_scope)
    scoped = _scope_installments(installments, rep_scope=rep_scope)
    # 缓存 key 的 org 段取 scoped 全部 org_id 的签名（非首行），
    # 多 org 数据混入也不会撞 key。
    org_key = hashlib.sha1(repr(sorted({str(it.get("org_id")) for it in scoped})).encode()).hexdigest()[:8]
    wo_sig = hashlib.sha1(repr(sorted((w["id"], w["installment_id"], int(w["amount"]), w["date"]) for w in writeoffs)).encode()).hexdigest()[:12]
    key = "metrics:%s:%s:%s:%s" % (org_key, period, rep_scope or "all", wo_sig)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached, True
    with _compute_lock:
        cached = _CACHE.get(key)  # 双检：等锁期间可能已被并发请求写入
        if cached is not None:
            return cached, True
        c = compute_criteria(scoped, writeoffs, period)
        result = {
            "period": period,
            "receivable": c["receivable"], "received": c["received"],
            "collection_rate": float(c["collection_rate"]),
            "overdue_amount": c["overdue_amount"], "overdue_count": c["overdue_count"],
            "deposit_due": c["deposit_due"],
            "aging_amount": c["aging_amount"], "aging_count": c["aging_count"],
        }
        _CACHE.set(key, result)
    return result, False


# ---------------------------------------------------------------------------
# xlsx 最小导出（纯标准库：zip + OOXML 内联字符串）
# ---------------------------------------------------------------------------

def _xlsx_col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def write_xlsx(path, header, rows):
    """rows: 二维列表（str 或 int/float）。生成最小可用 xlsx。"""
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="' + ns + '"><sheets><sheet name="report" sheetId="1" r:id="rId1" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/></sheets></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
              '</Relationships>')
    cell_xml = []
    all_rows = [header] + rows
    for ri, row in enumerate(all_rows, start=1):
        cells = []
        for ci, val in enumerate(row, start=1):
            ref = "%s%d" % (_xlsx_col(ci), ri)
            if isinstance(val, (int, float)):
                cells.append('<c r="%s" t="n"><v>%s</v></c>' % (ref, val))
            else:
                cells.append('<c r="%s" t="inlineStr" s="1"><is><t xml:space="preserve">%s</t></is></c>'
                             % (ref, str(val).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")))
        cell_xml.append('<row r="%d">%s</row>' % (ri, "".join(cells)))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="' + ns + '"><sheetData>' + "".join(cell_xml) + '</sheetData></worksheet>')
    OUT_DIR.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return path


def export_report_xlsx(report, path):
    """导出报表（含汇总与分组行）为 xlsx。"""
    t = report["totals"]
    header = ["维度值", "应收(分)", "实收(分)", "当期回款率", "逾期金额(分)", "逾期笔数"]
    rows = [["汇总(%s)" % report["period"], t["receivable"], t["received"],
             round(t["collection_rate"], 4), t["overdue_amount"], t["overdue_count"]]]
    for r in report["rows"]:
        k = list(r.values())[0]
        rows.append([k, r["receivable"], r["received"],
                     round(r["collection_rate"], 4), r["overdue_amount"], r["overdue_count"]])
    rows.append(["押金单列(不计回款率)", t["deposit_due"], "", "", "", ""])
    for bucket, amt in t["aging_amount"].items():
        rows.append(["账龄%s" % bucket, amt, "", "", t["aging_count"][bucket], ""])
    return write_xlsx(path, header, rows)


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def run_report(period, group_by, export_xlsx):
    installments, writeoffs = load_data()
    report = compute_report(installments, writeoffs, period, group_by)
    metrics, was_cached = compute_metrics_cached(installments, writeoffs, period)
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT_DIR / "metrics.json").write_text(
        json.dumps({"metrics": metrics, "cache_hit": was_cached},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    xlsx_path = None
    if export_xlsx:
        xlsx_path = export_report_xlsx(report, OUT_DIR / ("report-%s.xlsx" % period))
    return report, metrics, xlsx_path


def main():
    ap = argparse.ArgumentParser(description="回款报表与驾驶舱回款指标接口（CLI 版）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="生成样例数据（30 分期 + 20 核销）")
    p_run = sub.add_parser("run", help="计算报表与指标")
    p_run.add_argument("--period", default="2026-06", help="期间 YYYY-MM")
    p_run.add_argument("--group-by", default="month",
                       choices=["month", "sales_rep", "floor", "fee_type"])
    p_run.add_argument("--export-xlsx", action="store_true", help="导出 xlsx")
    p_verify = sub.add_parser("verify", help="跑全量测试并写验证记录")
    args = ap.parse_args()

    if args.cmd == "build":
        i, w = run_build()
        print("build: %d installments, %d writeoffs -> data/" % (len(i), len(w)))
    elif args.cmd == "run":
        report, metrics, xlsx = run_report(args.period, args.group_by, args.export_xlsx)
        print(json.dumps({"totals": report["totals"], "rows": report["rows"]},
                         ensure_ascii=False, indent=1))
        print("metrics:", json.dumps(metrics, ensure_ascii=False))
        if xlsx:
            print("xlsx:", xlsx)
    elif args.cmd == "verify":
        OUT_DIR.mkdir(exist_ok=True)
        import contextlib
        buf = io.StringIO()
        loader = unittest.defaultTestLoader
        suite = loader.discover(str(ROOT), pattern="test_finance_collections.py")
        runner = unittest.TextTestRunner(stream=buf, verbosity=2)
        result = runner.run(suite)
        summary = "Ran %d tests\n%s" % (result.testsRun,
                                        "OK" if result.wasSuccessful() else "FAILED")
        text = buf.getvalue() + "\n" + summary + "\n"
        (OUT_DIR / "verification-run.txt").write_text(text, encoding="utf-8")
        print(text)
        raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
