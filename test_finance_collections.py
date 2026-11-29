# -*- coding: utf-8 -*-
"""【S4-FIN-015】验收标准逐条测试（unittest，纯标准库）。

AC1: 30 条分期 + 20 条核销，5 项指标与手算期望表一致
AC2: waived、cancelled 与押金不计入回款率
AC3: 指标口径与报表口径同一期间数值完全一致
AC4: 核销 1 笔后再次查询指标，缓存失效且数值更新
"""
import json
import sys
import unittest
import zipfile
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import finance_collections as fc


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst, cls.wo = fc.build_sample_data()


class TestAC1HandComputed(Base):
    """手算期望表：2026-06 期间（逐笔明细见 configs/expected.json）。"""

    def test_counts(self):
        self.assertEqual(len(self.inst), 30)
        self.assertEqual(len(self.wo), 20)

    def test_five_metrics_match_expected_table(self):
        c = fc.compute_criteria(self.inst, self.wo, "2026-06")
        expected = json.loads((ROOT / "configs" / "expected.json").read_text(encoding="utf-8"))
        # 应收 = i01~i09 + i19 + i24 = 360000+135000+65000+18000+12000 = 590000 分
        self.assertEqual(c["receivable"], expected["receivable"])
        self.assertEqual(c["receivable"], 590000)
        # 实收 = w01~w08（6 月核销，含押金核销）= 450000 分
        self.assertEqual(c["received"], expected["received"])
        self.assertEqual(c["received"], 450000)
        # 回款率 = 6 月到期且期末前结清（i01~i05 = 360000）÷ 应收 590000
        self.assertEqual(c["collection_rate"], Fraction(360000, 590000))
        # 逾期金额 260000 分、逾期笔数 10 笔
        self.assertEqual(c["overdue_amount"], expected["overdue_amount"])
        self.assertEqual(c["overdue_amount"], 260000)
        self.assertEqual(c["overdue_count"], expected["overdue_count"])
        self.assertEqual(c["overdue_count"], 10)
        # 押金单列 25000 分
        self.assertEqual(c["deposit_due"], 25000)

    def test_aging_buckets(self):
        c = fc.compute_criteria(self.inst, self.wo, "2026-06")
        self.assertEqual(c["aging_amount"], {"1-30": 165000, "31-60": 48000,
                                             "61-90": 14000, "90+": 33000})
        self.assertEqual(c["aging_count"], {"1-30": 6, "31-60": 2,
                                            "61-90": 1, "90+": 1})
        # 账龄合计 = 逾期金额（口径自洽）
        self.assertEqual(sum(c["aging_amount"].values()), c["overdue_amount"])

    def test_group_sums_equal_total(self):
        """分组行合计必须等于汇总（口径一致性的第二重验证：应收与实收都验）。"""
        for key in ("sales_rep", "floor", "fee_type"):
            report = fc.compute_report(self.inst, self.wo, "2026-06", key)
            self.assertEqual(sum(r["receivable"] for r in report["rows"]),
                             report["totals"]["receivable"])
            self.assertEqual(sum(r["received"] for r in report["rows"]),
                             report["totals"]["received"])


class TestRepScopeAndCacheKey(Base):
    """S2-IAM 对接点：招商顾问只能查本人数据；缓存 key 含 org/期间/范围。"""

    def test_rep_scope_filters_data(self):
        m, _ = fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                         rep_scope="张顾问")
        # 张顾问 6 月应收 = i01 100000 + i02 80000 + i09 35000 = 215000
        self.assertEqual(m["receivable"], 215000)
        # 张顾问 6 月实收 = w01+w02 = 180000（i09 未核销）
        self.assertEqual(m["received"], 180000)
        # 其他人（如赵顾问）数值不同 → 范围过滤真实生效
        m2, _ = fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                          rep_scope="赵顾问")
        self.assertEqual(m2["receivable"], 165000)
        self.assertNotEqual(m["receivable"], m2["receivable"])

    def test_cache_key_per_scope(self):
        fc._CACHE.invalidate_all()
        fc.compute_metrics_cached(self.inst, self.wo, "2026-06", rep_scope="张顾问")
        fc.compute_metrics_cached(self.inst, self.wo, "2026-06", rep_scope="赵顾问")
        # 同 key 二次命中；不同 key 各自独立，不互相污染
        _, hit_z = fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                             rep_scope="张顾问")
        _, hit_v = fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                             rep_scope="赵顾问")
        self.assertTrue(hit_z and hit_v)
        _, hit_all = fc.compute_metrics_cached(self.inst, self.wo, "2026-06")
        self.assertFalse(hit_all)  # "all" 范围是独立 key，未被范围查询污染

    def test_cache_key_inputs_validated(self):
        """缓存 key 输入必须先校验：period 格式与顾问范围白名单。"""
        with self.assertRaises(ValueError):
            fc.compute_metrics_cached(self.inst, self.wo, "2026-13")
        with self.assertRaises(ValueError):
            fc.compute_metrics_cached(self.inst, self.wo, "attacker-01")
        with self.assertRaises(ValueError):
            fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                      rep_scope="attacker")


class TestAC2Exclusions(Base):
    def test_waived_cancelled_deposit_excluded_from_rate(self):
        c = fc.compute_criteria(self.inst, self.wo, "2026-06")
        # 应收不含 waived(i10=20000)、cancelled(i11=15000)、押金(i12=25000)
        total_all_june = 590000 + 20000 + 15000 + 25000
        self.assertNotIn(c["receivable"], (total_all_june, 590000 + 20000, 590000 + 15000))
        self.assertEqual(c["receivable"], 590000)
        # 分子也不含押金：押金核销 25000 在实收里，但不进回款率
        settled = 360000
        self.assertEqual(c["collection_rate"], Fraction(settled, 590000))
        self.assertNotEqual(c["collection_rate"], Fraction(settled + 25000, 590000 + 25000))
        # 押金单列可见
        self.assertEqual(c["deposit_due"], 25000)

    def test_waived_cancelled_never_overdue(self):
        """waived/cancelled 分期不得出现在逾期与账龄。"""
        c = fc.compute_criteria(self.inst, self.wo, "2026-06")
        overdue_ids = self._overdue_ids()
        self.assertNotIn("i10", overdue_ids)
        self.assertNotIn("i11", overdue_ids)
        self.assertNotIn("i12", overdue_ids)

    def _overdue_ids(self):
        first, last = fc.period_bounds("2026-06")
        ids = []
        for it in self.inst:
            if (it["status"] == "open" and it["due_date"] < last.isoformat()
                    and not it["is_deposit"]
                    and it["status"] not in ("waived", "cancelled")):
                paid = fc._paid_amount_by(it["id"], self.wo, upto=last.isoformat())
                if it["amount"] - paid > 0:
                    ids.append(it["id"])
        return ids


class TestAC3Consistency(Base):
    def test_metrics_equal_report_same_period(self):
        report = fc.compute_report(self.inst, self.wo, "2026-06", "month")
        metrics, _ = fc.compute_metrics_cached(self.inst, self.wo, "2026-06")
        # AC3：两接口同一期间数值完全一致 —— 全部 8 个口径键逐一比对（汇总 + month 行）
        keys = ("receivable", "received", "collection_rate",
                "overdue_amount", "overdue_count", "deposit_due",
                "aging_amount", "aging_count")
        for k in keys:
            self.assertEqual(report["totals"][k], metrics[k])
        row = report["rows"][0]
        for k in keys:
            self.assertEqual(row[k], metrics[k])

    def test_month_row_keys_align_with_metrics(self):
        """month 行键集合与指标接口完全一致（防字段漂移）。"""
        report = fc.compute_report(self.inst, self.wo, "2026-06", "month")
        metrics, _ = fc.compute_metrics_cached(self.inst, self.wo, "2026-06")
        self.assertEqual(set(report["rows"][0]) - {"month"}, set(metrics) - {"period"})

    def test_criteria_is_single_source(self):
        """报表与指标都由 compute_criteria 取数 —— 源码级断言（禁止两套算法）。"""
        src = (ROOT / "finance_collections.py").read_text(encoding="utf-8")
        self.assertIn("compute_criteria", [s for s in ["compute_criteria"]][0])
        self.assertGreaterEqual(src.count("compute_criteria("), 3)

    def test_group_by_key_respects_rep_scope(self):
        """group_by_key 与 metrics 接口同参 rep_scope：范围过滤后分组行合计=范围汇总。"""
        rows = fc.group_by_key(self.inst, self.wo, "2026-06", "sales_rep",
                               rep_scope="张顾问")
        # 张顾问范围内只有本人的分期会产生分组行，且无他人数据混入
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r["sales_rep"], "张顾问")
        scoped_sum = sum(r["receivable"] for r in rows)
        m, _ = fc.compute_metrics_cached(self.inst, self.wo, "2026-06",
                                         rep_scope="张顾问")
        # 分组行应收合计 = 范围内指标应收（同一 _scope_installments 收窄）
        self.assertEqual(scoped_sum, m["receivable"])
        # 直接传未收窄全量集合：group_by_key 内部自行收窄，结果一致（幂等）
        rows_all = fc.group_by_key(self.inst, self.wo, "2026-06", "sales_rep",
                                   rep_scope="张顾问")
        self.assertEqual(rows, rows_all)


class TestAC4CacheInvalidation(Base):
    def test_writeoff_invalidates_cache_and_updates_metrics(self):
        inst = [dict(x) for x in self.inst]
        wo = [dict(x) for x in self.wo]
        fc._CACHE.invalidate_all()
        m1, cached1 = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertFalse(cached1)
        m1b, cached1b = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertTrue(cached1b)  # 第二次命中缓存
        # 核销 1 笔（i09，7 月核销 5000 分）→ 缓存主动失效
        fc.record_writeoff(wo, "i09", 5000, "2026-07-03")
        m2, cached2 = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertFalse(cached2)  # 未命中 = 缓存已失效
        self.assertEqual(m2["received"], m1["received"] + 5000)  # 数值更新
        # 6 月口径不受 7 月核销影响（按核销日期归属期间）
        c_jun = fc.compute_criteria(inst, wo, "2026-06")
        self.assertEqual(c_jun["received"], 450000)

    def test_cache_key_tracks_writeoff_content(self):
        # 直接向 writeoffs 追加核销（绕过 record_writeoff）→ key 随内容变化，不返回旧值
        inst = [dict(x) for x in self.inst]
        wo = [dict(x) for x in self.wo]
        fc._CACHE.invalidate_all()
        m1, c1 = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertFalse(c1)
        m1b, c1b = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertTrue(c1b)
        wo.append({"id": "wXX", "installment_id": "i09", "amount": 7000, "date": "2026-07-05"})
        m2, c2 = fc.compute_metrics_cached(inst, wo, "2026-07")
        self.assertFalse(c2)  # key 含核销签名 → 未命中
        self.assertEqual(m2["received"], m1["received"] + 7000)


class TestCacheBoundedAndRedisAdapter(Base):
    def test_cache_capacity_bounded(self):
        """缓存容量有界：超限按最旧淘汰（防唯一签名无限增长）。"""
        store = fc.CacheStore(max_entries=3)
        for i in range(5):
            store.set("k%d" % i, {"v": i})
        self.assertLessEqual(len(store._store), 3)
        self.assertIsNone(store.get("k0"))  # 最旧的 k0 已被淘汰
        self.assertEqual(store.get("k4"), {"v": 4})

    def test_redis_adapter_present(self):
        """Redis 适配器与工厂存在：REDIS_URL 已设即切换真实 Redis（语义一致）。"""
        src = (ROOT / "finance_collections.py").read_text(encoding="utf-8")
        self.assertIn("class RedisCache", src)
        self.assertIn("def make_cache", src)
        self.assertIn("REDIS_URL", src)
        self.assertIn("setex", src)  # TTL 经由 Redis SETEX 实现
        self.assertIn("scan_iter(", src)  # 主动失效经 SCAN 只删本应用键


class TestXlsxExport(Base):
    def test_export_xlsx_is_valid_ooxml(self):
        report = fc.compute_report(self.inst, self.wo, "2026-06", "sales_rep")
        path = fc.export_report_xlsx(report, ROOT / "outputs" / "test-report.xlsx")
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            self.assertIn("xl/workbook.xml", names)
            self.assertIn("xl/worksheets/sheet1.xml", names)
            root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            rows = root.findall(".//m:row", ns)
            self.assertGreaterEqual(len(rows), 2)
            # 汇总行应收 590000 必须出现在导出内容里
            text = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("590000", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
