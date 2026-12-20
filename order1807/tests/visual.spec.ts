import { expect, test, type Page } from '@playwright/test';
import fs from 'node:fs';

const configs = [
  { name: '375', width: 375, height: 812, font: 16 },
  { name: '390', width: 390, height: 844, font: 16 },
  { name: '414', width: 414, height: 896, font: 16 },
  { name: '150', width: 390, height: 844, font: 24 },
];

async function shot(page: Page, config: (typeof configs)[number], step: string) {
  const path = `evidence/screenshots/${config.name}-${step}.png`;
  await page.screenshot({ path, fullPage: true });
  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, `${config.name}/${step} horizontal overflow`).toBeLessThanOrEqual(1);
}

test('AC6 四组配置 × 七屏截图（28 张）', async ({ browser }) => {
  fs.mkdirSync('evidence/screenshots', { recursive: true });
  for (const config of configs) {
    const context = await browser.newContext({
      viewport: { width: config.width, height: config.height },
    });
    const page = await context.newPage();
    await page.goto('/?source_channel=wechat-group');
    await page.addStyleTag({ content: `html{font-size:${config.font}px}` });

    await shot(page, config, 'entry');
    await page.getByTestId('start-btn').click();
    await shot(page, config, 'consent');
    await page.getByTestId('consent-checkbox').check();
    await page.getByTestId('agree-btn').click();
    await shot(page, config, 'profile');
    await page.getByTestId('profile-submit').click();
    await shot(page, config, 'policy');
    await page.getByTestId('policy-input').fill('预约如何改期');
    await page.getByTestId('policy-ask').click();
    await page.getByTestId('policy-next').click();
    await shot(page, config, 'station');
    await page.getByTestId('select-ST-WH-001').click();
    await shot(page, config, 'booking');
    await page.getByTestId('book-btn').click();
    await shot(page, config, 'result');
    await context.close();
  }
  const files = fs.readdirSync('evidence/screenshots').filter((f) => f.endsWith('.png'));
  expect(files.length).toBe(28);
});

test.describe('AC7 断网恢复', () => {
  test('断网 10 秒后恢复，会话与进度不丢失', async ({ browser, baseURL }) => {
    fs.mkdirSync('evidence/video', { recursive: true });
    const context = await browser.newContext({
      viewport: { width: 390, height: 844 },
      recordVideo: { dir: 'evidence/video', size: { width: 390, height: 844 } },
    });
    const page = await context.newPage();
    await page.goto(`${baseURL}/?source_channel=wechat-group`);
    await page.getByTestId('start-btn').click();
    await page.getByTestId('consent-checkbox').check();
    await page.getByTestId('agree-btn').click();
    await page.getByTestId('profile-submit').click();
    await page.getByTestId('policy-input').fill('预约如何改期');
    await page.getByTestId('policy-ask').click();
    await expect(page.getByTestId('citation')).toHaveCount(2);

    await context.setOffline(true);
    await page.waitForTimeout(10_000);
    await context.setOffline(false);
    await page.reload();

    await expect(page.getByTestId('policy-answer')).toBeVisible();
    await expect(page.getByTestId('citation')).toHaveCount(2);
    const state = JSON.parse(await page.evaluate(() => localStorage.getItem('order1807_state') || '{}'));
    expect(state.sessionId).toMatch(/^s_/);
    expect(state.consent.accepted).toBe(true);
    const video = page.video();
    await context.close();
    if (video) await video.saveAs('evidence/video/offline-recovery.webm');
    expect(fs.existsSync('evidence/video/offline-recovery.webm')).toBe(true);
  });
});
