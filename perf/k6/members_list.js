/**
 * #2963 · k6 压测：工作台会员列表接口（默认列表 / 组合筛选 / 关键词搜索 / 深翻页）
 *
 * 环境变量：
 *   K6_TARGET_URL   被测地址（必填，缺失时 fail fast）
 *   K6_API_TOKEN    Bearer 令牌（可选；桩服务不校验）
 *   K6_TEST_KEYWORDS 逗号分隔的自定义关键词（可选）
 *
 * 场景：50 VU 持续 10 分钟；随后分 5 步加压到 150 VU（每步 2m）+ 150 VU 持续 5m。
 * 阈值：P95 < 1s、错误率 < 0.5%，不达标时 k6 以非零退出码结束（abortOnFail）。
 */
import http from 'k6/http';
import { check, sleep } from 'k6';

const TARGET = __ENV.K6_TARGET_URL || '';
if (!TARGET) {
  throw new Error('K6_TARGET_URL 未设置：请从环境变量提供被测地址（见 README）');
}
const TOKEN = __ENV.K6_API_TOKEN || '';
const KEYWORDS = (__ENV.K6_TEST_KEYWORDS || '示例甲科技,测试乙贸易,测试丙制造,示例丁物流,测试戊咨询')
  .split(',')
  .map((s) => s.trim())
  .filter(Boolean);
const INDUSTRIES = ['I65', 'F51', 'C38', 'G54', 'L72'];
const LIFECYCLES = ['prospect', 'signing', 'active', 'at_risk', 'churned'];

const QUICK = __ENV.K6_QUICK === '1';

export const options = {
  scenarios: {
    baseline_50vu: {
      executor: 'ramping-vus',
      startVUs: 50,
      stages: [QUICK ? { duration: '40s', target: 50 } : { duration: '10m', target: 50 }],
      gracefulStop: '20s',
    },
    ramp_to_150: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: QUICK
        ? [
            { duration: '15s', target: 60 },
            { duration: '15s', target: 100 },
            { duration: '15s', target: 150 },
            { duration: '45s', target: 150 },
          ]
        : [
            { duration: '2m', target: 30 },
            { duration: '2m', target: 60 },
            { duration: '2m', target: 90 },
            { duration: '2m', target: 120 },
            { duration: '2m', target: 150 },
            { duration: '5m', target: 150 },
          ],
      startTime: QUICK ? '45s' : '10m30s',
      gracefulStop: '20s',
    },
  },
  thresholds: {
    http_req_duration: [{ threshold: 'p(95)<1000', abortOnFail: true }],
    http_req_failed: [{ threshold: 'rate<0.005', abortOnFail: true }],
  },
};

function params() {
  const headers = { 'Content-Type': 'application/json' };
  if (TOKEN) headers.Authorization = `Bearer ${TOKEN}`;
  return { headers };
}

function hit(name, url) {
  const res = http.get(url, params());
  check(res, {
    [`${name} status 200`]: (r) => r.status === 200,
    [`${name} 回包含 list/total`]: (r) => {
      try {
        const body = r.json();
        return Array.isArray(body.list) && typeof body.total === 'number';
      } catch (e) {
        return false;
      }
    },
    [`${name} 响应 <1s`]: (r) => r.timings.duration < 1000,
  });
  return res;
}

export default function () {
  const i = __ITER;
  // 1. 默认列表
  hit('list_default', `${TARGET}/api/crm/members?page=1&page_size=20`);
  // 2. 行业 × 生命周期 组合筛选
  const ind = INDUSTRIES[i % INDUSTRIES.length];
  const lc = LIFECYCLES[i % LIFECYCLES.length];
  hit('filter_combo', `${TARGET}/api/crm/members?industry=${ind}&lifecycle_status=${lc}&page=1&page_size=20`);
  // 3. 关键词搜索（企业名 / 联系人姓名各半）
  const kw = KEYWORDS[i % KEYWORDS.length];
  hit('search_company', `${TARGET}/api/crm/members?keyword=${encodeURIComponent(kw)}&search_in=company&page=1&page_size=20`);
  hit('search_contact', `${TARGET}/api/crm/members?keyword=${encodeURIComponent(kw)}&search_in=contact&page=1&page_size=20`);
  // 4. 深翻页到第 20 页
  hit('page_deep', `${TARGET}/api/crm/members?page=20&page_size=20`);
  sleep(1);
}

export function handleSummary(data) {
  return {
    'results/summary_stdout.txt': JSON.stringify(data, null, 2),
  };
}
