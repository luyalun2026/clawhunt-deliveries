"""FastAPI 路由层测试（AC3：两接口同口径同值；AC4：缓存失效）。
依赖 fastapi + httpx（任务统一技术约定）；未安装则跳过，离线口径测试不受影响。
"""
import unittest

try:
    from fastapi.testclient import TestClient
    _HAVE_FASTAPI = True
except ImportError:  # 纯标准库离线环境下跳过
    _HAVE_FASTAPI = False

if _HAVE_FASTAPI:
    from finance_api import app


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi/httpx 未安装，跳过路由层测试")
class TestFinanceApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_report_endpoint_matches_metrics(self):
        """AC3：指标接口与报表接口同一期间的数值完全一致。"""
        r1 = self.client.get("/api/finance/reports/collections",
                             params={"period": "2026-06", "group_by": "month"})
        r2 = self.client.get("/api/finance/metrics", params={"period": "2026-06"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        rep = r1.json()["data"]["totals"]
        met = r2.json()["data"]
        for k in ("receivable", "received", "overdue_amount", "overdue_count"):
            self.assertEqual(rep[k], met[k])
        self.assertAlmostEqual(rep["collection_rate"], met["collection_rate"])

    def test_report_group_by_validation(self):
        r = self.client.get("/api/finance/reports/collections",
                            params={"period": "2026-06", "group_by": "evil"})
        self.assertEqual(r.status_code, 422)
        r = self.client.get("/api/finance/reports/collections",
                            params={"period": "2026-6"})
        self.assertEqual(r.status_code, 422)

    def test_rep_scope_filters_data(self):
        """招商顾问只能查本人数据（X-Rep-Id 桩）。"""
        r_all = self.client.get("/api/finance/reports/collections",
                                params={"period": "2026-06", "group_by": "sales_rep"})
        r_rep = self.client.get("/api/finance/reports/collections",
                                params={"period": "2026-06", "group_by": "month"},
                                headers={"X-Rep-Id": "rep-01"})
        self.assertEqual(r_all.status_code, 200)
        self.assertEqual(r_rep.status_code, 200)
        total_all = r_all.json()["data"]["totals"]["receivable"]
        total_rep = r_rep.json()["data"]["totals"]["receivable"]
        self.assertLess(total_rep, total_all)

    def test_xlsx_export_endpoint(self):
        r = self.client.get("/api/finance/reports/collections/export.xlsx",
                            params={"period": "2026-06"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"PK"))  # OOXML = zip 容器

    def test_writeoff_invalidates_metrics_cache(self):
        """AC4：核销后再次查询指标，缓存失效（数值更新由离线测试覆盖）。"""
        from finance_collections import load_data, record_writeoff
        _i, writeoffs = load_data()
        record_writeoff(writeoffs, "i09", 10000, "2026-06-20")
        r = self.client.get("/api/finance/metrics", params={"period": "2026-06"})
        self.assertFalse(r.json()["from_cache"])


if __name__ == "__main__":
    unittest.main()
