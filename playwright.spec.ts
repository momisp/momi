import { test, expect, type Locator, type Page } from '@playwright/test';

const BASE_URL = 'http://192.168.0.85:81/login?redirect=%252Findex';

/** 测试环境账号：优先读环境变量，未配置时使用占位账号（联调时改为有效 OA 账号） */
const LOGIN_USER = process.env.OA_LOGIN_USER ?? 'admin';
const LOGIN_PASS = process.env.OA_LOGIN_PASSWORD ?? 'admin123';

test.use({
  baseURL: BASE_URL,
  locale: 'zh-CN',
});

async function fillLoginForm(page: Page) {
  const loginForm = page.locator('#loginForm');
  await expect(loginForm).toBeVisible({ timeout: 30_000 });

  const account = page
    .locator('#account')
    .or(loginForm.getByRole('textbox').first())
    .or(loginForm.locator('input:not([type="password"])').first());
  const password = page
    .locator('#password')
    .or(loginForm.locator('input[type="password"]'));

  await account.fill(LOGIN_USER);
  await password.fill(LOGIN_PASS);
}

async function loginToWorkbench(page: Page) {
  await page.goto(BASE_URL);
  await fillLoginForm(page);
  await page.getByRole('button', { name: '登 录' }).click();
  await expect(page.getByText('工作台', { exact: true })).toBeVisible({
    timeout: 60_000,
  });
}

async function selectBizVersion(page: Page, label: string) {
  const verChip = page.locator('#verChip');
  if (await verChip.isVisible().catch(() => false)) {
    await verChip.click();
    await page.getByText(label, { exact: true }).click();
    return;
  }
  await page.getByText(label, { exact: true }).first().click();
}

async function openUserRankingFromHome(page: Page) {
  await page.getByText('用户排行', { exact: true }).first().click();
  await expect(page.getByText('玩家账号').first()).toBeVisible({
    timeout: 30_000,
  });
}

function rankingSearchButton(page: Page): Locator {
  return page
    .getByRole('button', { name: '搜索' })
    .or(page.getByRole('button', { name: '搜 索' }))
    .first();
}

test.describe('蜂巢 V2 用户排行 · 冒烟主路径', () => {
  test('打开入口页展示登录表单', async ({ page }) => {
    await page.goto(BASE_URL);
    await expect(page.locator('#loginForm')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole('button', { name: '登 录' })).toBeVisible();
  });

  test('登录后进入工作台侧栏', async ({ page }) => {
    await loginToWorkbench(page);
    await expect(page.getByText('工作台', { exact: true })).toBeVisible();
    await expect(page.getByText('消息', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('通讯录', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('快捷键', { exact: true }).first()).toBeVisible();
  });

  test('侧栏切换消息与通讯录主区有内容', async ({ page }) => {
    await loginToWorkbench(page);
    await page.getByText('消息', { exact: true }).first().click();
    await expect(page.locator('body')).toContainText(/./);
    await page.getByText('通讯录', { exact: true }).first().click();
    await expect(page.locator('body')).toContainText(/./);
  });

  test('切换 V2 用户排行后常用区出现三入口', async ({ page }) => {
    await loginToWorkbench(page);
    await selectBizVersion(page, 'V2 用户排行');
    await expect(page.getByText('用户排行', { exact: true }).first()).toBeVisible({
      timeout: 15_000,
    });
    await expect(
      page.getByText('游戏申请设置', { exact: true }).first(),
    ).toBeVisible();
    await expect(page.getByText('公司架构', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('龙翔币回收', { exact: true })).toHaveCount(0);
  });

  test('常用区打开用户排行展示筛选与列表', async ({ page }) => {
    await loginToWorkbench(page);
    await selectBizVersion(page, 'V2 用户排行');
    await openUserRankingFromHome(page);
    await expect(page.getByText('所属平台').first()).toBeVisible();
    await expect(rankingSearchButton(page)).toBeVisible();
    await expect(page.getByText('清空', { exact: true }).first()).toBeVisible();
  });

  test('用户排行点搜索后列表区域仍可见', async ({ page }) => {
    await loginToWorkbench(page);
    await selectBizVersion(page, 'V2 用户排行');
    await openUserRankingFromHome(page);
    await rankingSearchButton(page).click();
    await expect(page.locator('table').first()).toBeVisible({ timeout: 15_000 });
  });

  test('用户排行展开行后可打开付费记录弹窗', async ({ page }) => {
    await loginToWorkbench(page);
    await selectBizVersion(page, 'V2 用户排行');
    await openUserRankingFromHome(page);
    await rankingSearchButton(page).click();

    const expand = page.getByText('展开', { exact: true }).first();
    if (await expand.isVisible().catch(() => false)) {
      await expand.click();
    }

    const payDetail = page
      .getByText('付费记录·查看明细', { exact: true })
      .first()
      .or(page.getByText('查看明细', { exact: true }).first());
    await expect(payDetail).toBeVisible({ timeout: 15_000 });
    await payDetail.click();

    const dialog = page.getByRole('dialog').first();
    await expect(dialog).toBeVisible({ timeout: 15_000 });
    await expect(dialog.getByText('序', { exact: true }).first()).toBeVisible();
  });

  test('常用区打开公司架构默认账号管理', async ({ page }) => {
    await loginToWorkbench(page);
    await selectBizVersion(page, 'V2 用户排行');
    await page.getByText('公司架构', { exact: true }).first().click();
    await expect(page.getByText('账号管理', { exact: true }).first()).toBeVisible({
      timeout: 30_000,
    });
    await expect(page.getByText('请输入姓名').first()).toBeVisible();
  });
});