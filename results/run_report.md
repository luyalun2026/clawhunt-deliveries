# k6 压测运行报告（数字全部由结果文件自动提取）

- 生成时间：2026-11-29T11:54:50
- k6 版本：v2.4.0（本地实测）
- 被测：scripts/stub_server.py（测试环境桩，500 条虚构会员、20 页数据）

## Run 1：QUICK 剖面（50 VU → 150 VU，阈值判定逻辑与全量剖面完全一致）

| 指标 | 值 | 阈值 | 判定 |
|---|---|---|---|
| 请求总数 | 56675 | — | — |
| P95 | 42.6 ms | < 1000 ms | 通过 |
| 错误率 | 0 | < 0.005 | 通过 |
| checks 通过率 | 1 | — | — |

结果文件：results/summary_run1.json（--summary-export）、results/k6_run1_stdout.txt。

## Run 2：阈值不达标演示（延迟桩 1200ms → P95 越限 → 非零退出码）

- k6 进程退出码：**99**（abortOnFail 生效，提前终止）
- 演示 P95：1239.8 ms（> 1000ms 越限）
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
