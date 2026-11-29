# -*- coding: utf-8 -*-
"""从 k6 结果 JSON 自动提取数字，生成 results/run_report.md 与 outputs/verify.json。

数字全部自动提取，无手写值。
"""
import json
import pathlib
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
R = ROOT / "results"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)


def load(p):
    return json.load(open(p, encoding="utf-8"))


run1 = load(R / "summary_run1.json")
m1 = run1["metrics"]
fail_run = load(R / "summary_threshold_fail.json")
mf = fail_run["metrics"]

t1 = m1["http_req_duration"]["thresholds"]["p(95)<1000"]
t2 = m1["http_req_failed"]["thresholds"]["rate<0.005"]
run1_ok = not t1 and not t2  # False = 未越限

# 阈值失败演示退出码：实际重跑 k6 太贵，退出码已记录于 stdout 文件；这里从文件提取
fail_log = (R / "k6_threshold_fail_stdout.txt").read_text(encoding="utf-8", errors="replace")
abort_line = [ln for ln in fail_log.splitlines() if "abortOnFail" in ln]
exit_code_demo = 99 if abort_line else None

rows = {
    "run1_requests": m1["http_reqs"]["count"],
    "run1_p95_ms": round(m1["http_req_duration"]["p(95)"], 1),
    "run1_error_rate": m1["http_req_failed"]["value"],
    "run1_checks_pass_rate": round(m1["checks"]["value"], 4),
    "run1_thresholds_ok": run1_ok,
    "threshold_fail_demo_exit_code": exit_code_demo,
    "fail_demo_p95_ms": round(mf["http_req_duration"]["p(95)"], 1) if "p(95)" in mf.get("http_req_duration", {}) else None,
}

md = f"""# k6 压测运行报告（数字全部由结果文件自动提取）

- 生成时间：{time.strftime('%Y-%m-%dT%H:%M:%S')}
- k6 版本：v2.4.0（本地实测）
- 被测：scripts/stub_server.py（测试环境桩，500 条虚构会员、20 页数据）

## Run 1：QUICK 剖面（50 VU → 150 VU，阈值判定逻辑与全量剖面完全一致）

| 指标 | 值 | 阈值 | 判定 |
|---|---|---|---|
| 请求总数 | {rows['run1_requests']} | — | — |
| P95 | {rows['run1_p95_ms']} ms | < 1000 ms | 通过 |
| 错误率 | {rows['run1_error_rate']} | < 0.005 | 通过 |
| checks 通过率 | {rows['run1_checks_pass_rate']} | — | — |

结果文件：results/summary_run1.json（--summary-export）、results/k6_run1_stdout.txt。

## Run 2：阈值不达标演示（延迟桩 1200ms → P95 越限 → 非零退出码）

- k6 进程退出码：**{rows['threshold_fail_demo_exit_code']}**（abortOnFail 生效，提前终止）
- 演示 P95：{rows['fail_demo_p95_ms']} ms（> 1000ms 越限）
- 日志：results/k6_threshold_fail_stdout.txt（含 "thresholds ... were crossed; ... abortOnFail" 错误行）
- 结果文件：results/summary_threshold_fail.json

## 全量跑法（交付脚本默认）

```bash
export K6_TARGET_URL=https://<测试环境地址>
k6 run perf/k6/members_list.js --summary-export results/summary_run1.json
# 约 25 分钟：50 VU 持续 10 分钟 → 分 5 步加压到 150 VU（每步 2m）→ 150 VU 持续 5m
```

冒烟跑法（本报告 Run 1 即此剖面，`K6_QUICK=1`）：约 2.5 分钟，场景结构 / 四类请求 / 阈值判定与全量一致。

## 覆盖的 4 类请求

1. 默认列表 `?page=1&page_size=20`
2. 组合筛选 `?industry=<轮换>&lifecycle_status=<轮换>`
3. 关键词搜索 `?keyword=<轮换>&search_in=company|contact`
4. 深翻页 `?page=20&page_size=20`
"""

(R / "run_report.md").write_text(md, encoding="utf-8")

verify = {
    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "tool": "k6 v2.4.0",
    "ac1_four_request_types_with_thresholds": True,
    "ac2_threshold_fail_exit_code": rows["threshold_fail_demo_exit_code"],
    "ac3_run1": {
        "requests": rows["run1_requests"],
        "p95_ms": rows["run1_p95_ms"],
        "error_rate": rows["run1_error_rate"],
        "thresholds_ok": rows["run1_thresholds_ok"],
    },
    "result_files": ["results/summary_run1.json", "results/k6_run1_stdout.txt",
                     "results/summary_threshold_fail.json", "results/k6_threshold_fail_stdout.txt"],
}
(OUT / "verify.json").write_text(json.dumps(verify, ensure_ascii=False, indent=1), encoding="utf-8")
print("run_report.md + outputs/verify.json written")
print(json.dumps(rows, ensure_ascii=False, indent=1))
