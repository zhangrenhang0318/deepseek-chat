// 端到端测试：使用本机 Chrome（playwright-core，无需下载浏览器）
// 运行：cd tests/e2e && pnpm install && node run.mjs
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const BASE = process.env.E2E_BASE_URL || 'http://localhost:5173';
const SHOTS = process.env.E2E_SCREENSHOT_DIR || '';

const username = `e2e_${Date.now().toString(36)}`;
const password = 'secret123';

const steps = [];
function ok(name) {
  steps.push(name);
  console.log(`  PASS  ${name}`);
}

async function waitForDone(page, timeout = 120000) {
  await page.locator('.msg-row.assistant .msg-actions').last().waitFor({ timeout });
}

const browser = await chromium.launch({ channel: 'chrome', headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const consoleErrors = [];
page.on('console', (msg) => {
  if (msg.type() === 'error') consoleErrors.push(msg.text());
});

try {
  // 1. 注册
  await page.goto(BASE);
  await page.locator('.auth-tab', { hasText: '注册' }).click();
  await page.fill('input[name="username"]', username);
  await page.fill('input[name="password"]', password);
  await page.click('button.auth-submit');
  await page.locator('.welcome h1').waitFor({ timeout: 15000 });
  ok('注册并自动登录，进入聊天页');

  // 2. 深度思考 + Markdown 流式渲染
  await page.locator('.toggle-chip', { hasText: '深度思考' }).click();
  await page.fill('textarea.composer-input', '用一句话解释什么是 SSE，并给一个 Python 代码示例');
  await page.press('textarea.composer-input', 'Enter');
  await page.locator('.msg-row.assistant .thinking-block').first().waitFor({ timeout: 60000 });
  ok('深度思考区域实时出现');
  await waitForDone(page);
  const thinkingLen = await page.locator('.thinking-body').first().evaluate((el) => el.textContent.length);
  assert.ok(thinkingLen > 0, '思考内容应非空');
  const codeBlocks = await page.locator('.markdown-body pre code').count();
  assert.ok(codeBlocks > 0, '应渲染出代码块');
  const convTitle = await page.locator('.conv-item.active .conv-title').textContent();
  assert.ok(convTitle.includes('SSE'), '会话标题应自动生成');
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/e2e-thinking.png` });
  ok('SSE 流式输出 + 深度思考 + Markdown 代码高亮 + 自动标题');

  // 3. 模型下拉包含 Flash 与 V4 Pro
  const options = await page.locator('select.model-select option').allTextContents();
  assert.deepEqual(options, ['DeepSeek-V4.1-Flash', 'DeepSeek-V4-Pro']);
  ok('模型切换下拉包含 Flash 与 V4 Pro');

  // 4. 新建会话 + 联网搜索
  await page.click('.new-chat-btn');
  await page.locator('.welcome h1').waitFor();
  await page.locator('.toggle-chip', { hasText: '深度思考' }).click(); // 关闭深度思考
  await page.locator('.toggle-chip', { hasText: '联网搜索' }).click();
  await page.fill('textarea.composer-input', '请搜索 DeepSeek V4.1 Flash 最近有什么更新，简要总结');
  await page.press('textarea.composer-input', 'Enter');
  await waitForDone(page, 180000);
  const sources = await page.locator('.msg-sources li').count();
  assert.ok(sources > 0, '联网搜索应展示参考来源');
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/e2e-search.png` });
  ok(`联网搜索（参考来源 ${sources} 条）`);

  // 5. 重命名会话
  const activeItem = page.locator('.conv-item.active');
  await activeItem.hover();
  await activeItem.locator('.conv-action[title="重命名"]').click();
  await page.fill('.conv-rename-input', 'E2E 重命名测试');
  await page.press('.conv-rename-input', 'Enter');
  await page.locator('.conv-item.active .conv-title', { hasText: 'E2E 重命名测试' }).waitFor();
  ok('会话重命名');

  // 6. 刷新后登录态与历史保留
  await page.reload();
  await page.locator('.conv-item', { hasText: 'E2E 重命名测试' }).waitFor({ timeout: 15000 });
  await page.locator('.conv-item', { hasText: 'E2E 重命名测试' }).click();
  await page.locator('.msg-row.assistant').first().waitFor();
  assert.equal(await page.locator('.msg-row').count(), 2);
  ok('刷新后保持登录且历史消息仍在');

  // 7. 删除会话
  await page.locator('.conv-item.active').hover();
  await page.locator('.conv-item.active .conv-action[title="删除"]').click();
  await page.click('.modal-card .btn-danger');
  await page.locator('.conv-item', { hasText: 'E2E 重命名测试' }).waitFor({ state: 'detached' });
  ok('删除会话');

  // 8. 退出登录 + 登录
  await page.click('.logout-btn');
  await page.locator('.auth-card').waitFor();
  await page.fill('input[name="username"]', username);
  await page.fill('input[name="password"]', password);
  await page.click('button.auth-submit');
  await page.locator('.welcome h1').waitFor({ timeout: 15000 });
  ok('退出登录并重新登录');

  assert.deepEqual(consoleErrors, [], `控制台不应有错误：${consoleErrors.join(' | ')}`);
  ok('浏览器控制台无错误');

  console.log(`\nE2E 全部通过（${steps.length} 项）`);
} finally {
  await browser.close();
}
