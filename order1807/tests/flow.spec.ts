import { expect, test, type Page } from '@playwright/test';

type Step = 'consent' | 'profile' | 'policy' | 'station' | 'booking' | 'result';

async function go(page: Page, target: Step) {
  await page.goto('/?source_channel=wechat-group');
  await page.getByTestId('start-btn').click();
  await expect(page.getByTestId('consent-title')).toBeVisible();
  if (target === 'consent') return;
  await page.getByTestId('consent-checkbox').check();
  await page.getByTestId('agree-btn').click();
  await expect(page.getByTestId('profile-title')).toBeVisible();
  if (target === 'profile') return;
  await page.getByTestId('profile-submit').click();
  await expect(page.getByTestId('policy-title')).toBeVisible();
  if (target === 'policy') return;
  await page.getByTestId('policy-input').fill('预约如何改期');
  await page.getByTestId('policy-ask').click();
  await expect(page.getByTestId('policy-answer')).toBeVisible();
  await page.getByTestId('policy-next').click();
  await expect(page.getByTestId('station-title')).toBeVisible();
  if (target === 'station') return;
  await page.getByTestId('select-ST-WH-001').click();
  await expect(page.getByTestId('booking-title')).toBeVisible();
  if (target === 'booking') return;
  await page.getByTestId('book-btn').click();
  await expect(page.getByTestId('result-title')).toBeVisible();
}

test('AC2-1 入口渠道透传', async ({ page }) => {
  await page.goto('/?source_channel=wechat-group');
  await expect(page.getByTestId('source-channel')).toHaveText('wechat-group');
  await expect(page.getByTestId('entry-title')).toBeVisible();
});

test('AC3-1 未勾选同意无法开始', async ({ page }) => {
  await page.goto('/?source_channel=wechat-group');
  await page.getByTestId('start-btn').click();
  await expect(page.getByTestId('agree-btn')).toBeDisabled();
  await expect(page.getByTestId('consent-title')).toBeVisible();
});

test('AC3-2 不同意出口可用', async ({ page }) => {
  await go(page, 'consent');
  await page.getByTestId('decline-btn').click();
  await expect(page.getByTestId('phone-exit')).toContainText('400-000-0000');
});

test('AC3-3 同意版本与时间按契约上送', async ({ page }) => {
  await go(page, 'profile');
  const saved = await page.evaluate(() => localStorage.getItem('order1807_state'));
  const state = JSON.parse(saved || '{}');
  expect(state.consent.version).toMatch(/^v1\./);
  expect(state.consent.agreed_at).toMatch(/^\d{4}-\d{2}-\d{2}T/);
  expect(state.consent.accepted).toBe(true);
});

test('AC2-2 七项报名提交并显示脱敏令牌', async ({ page }) => {
  await go(page, 'profile');
  await page.getByTestId('profile-submit').click();
  const saved = await page.evaluate(() => localStorage.getItem('order1807_state') || '');
  const state = JSON.parse(saved);
  expect(state.profile.name_token).toMatch(/^name_/);
  expect(state.profile.phone_token).toMatch(/^phone_/);
  expect(saved).not.toContain('测试用户');
  expect(saved).not.toContain('13800000000');
});

test('AC2-3 政策问答带出处', async ({ page }) => {
  await go(page, 'policy');
  await page.getByTestId('policy-input').fill('预约如何改期');
  await page.getByTestId('policy-ask').click();
  await expect(page.getByTestId('policy-answer')).toBeVisible();
  await expect(page.getByTestId('citation').first()).toContainText('出处');
});

test('AC2-4 站点含距离、在招人数与可约时段', async ({ page }) => {
  await go(page, 'station');
  await expect(page.getByTestId('distance-ST-WH-001')).toContainText('km');
  await expect(page.getByTestId('openings-ST-WH-001')).toContainText('在招');
  await expect(page.getByTestId('station-ST-WH-001')).toContainText('10:00');
});

test('AC2-5 预约结果码与改约/取消入口', async ({ page }) => {
  await go(page, 'result');
  await expect(page.getByTestId('result-code')).toHaveText('R1234');
  await expect(page.getByTestId('reschedule-btn')).toBeVisible();
  await expect(page.getByTestId('cancel-btn')).toBeVisible();
});

test('AC4 AI 身份标识每屏可见', async ({ page }) => {
  const steps: Step[] = ['consent', 'profile', 'policy', 'station', 'booking', 'result'];
  await go(page, 'consent');
  await expect(page.getByTestId('ai-badge')).toBeVisible();
  for (const step of steps.slice(1)) {
    if (step === 'profile') {
      await page.getByTestId('consent-checkbox').check();
      await page.getByTestId('agree-btn').click();
    } else if (step === 'policy') {
      await page.getByTestId('profile-submit').click();
    } else if (step === 'station') {
      await page.getByTestId('policy-next').click();
    } else if (step === 'booking') {
      await page.getByTestId('select-ST-WH-001').click();
    } else if (step === 'result') {
      await page.getByTestId('book-btn').click();
    }
    await expect(page.getByTestId('ai-badge')).toBeVisible();
  }
  await page.getByTestId('open-me').click();
  await expect(page.getByTestId('ai-badge')).toBeVisible();
  await page.getByTestId('logout-btn').click();
  await expect(page.getByTestId('ai-badge')).toBeVisible();
});

test('AC5-1 个人信息自助四项可用', async ({ page }) => {
  await go(page, 'result');
  await page.getByTestId('open-me').click();
  await page.getByTestId('me-view').click();
  await expect(page.getByTestId('me-notice')).toBeVisible();
  const download = page.waitForEvent('download');
  await page.getByTestId('me-export').click();
  expect((await download).suggestedFilename()).toBe('my-profile.json');
  await page.getByTestId('me-correct').click();
  await expect(page.getByTestId('me-notice')).toContainText('已更正');
  await page.getByTestId('me-delete').click();
  await expect(page.getByTestId('me-notice')).toContainText('已删除');
});

test('AC5-2 撤回授权后本地缓存与会话双清', async ({ page }) => {
  await go(page, 'result');
  await page.getByTestId('logout-btn').click();
  await expect(page.getByTestId('withdrawn-notice')).toBeVisible();
  const counts = await page.evaluate(() => [localStorage.length, sessionStorage.length]);
  expect(counts).toEqual([0, 0]);
});

test('AC8 主流程一条命令全绿（综合断言）', async ({ page }) => {
  await go(page, 'result');
  await expect(page.getByTestId('result-code')).toHaveText('R1234');
  await page.reload();
  await expect(page.getByTestId('result-code')).toHaveText('R1234');
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.waitForTimeout(300);
  expect(errors).toEqual([]);
});
