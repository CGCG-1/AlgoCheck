const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright')
const assert = require('node:assert/strict')
const base = 'http://127.0.0.1:8000/'
;(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.BROWSER_EXECUTABLE || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  })
  try {
    const page = await browser.newPage({ reducedMotion: 'reduce' })
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    const jobs = await (await page.request.get(base + 'api/jobs')).json()
    const failed = jobs.find(
      (r) =>
        r.status === 'needs_review' &&
        r.metrics.repair_rounds === 2 &&
        r.metrics.final_passed < r.metrics.final_total,
    )
    assert(failed, '需要有两轮修复后仍未通过的历史记录')
    const aborted = jobs.find((r) => r.status === 'error' && r.provider === 'live')
    if (aborted) {
      await page.goto(base + '?job=' + aborted.id)
      await page.getByRole('tab', { name: '代码', exact: true }).click()
      assert.equal(await page.getByText(/等待程序生成/).count(), 0)
    }
    for (const colorScheme of ['dark', 'light']) {
      await page.emulateMedia({ colorScheme })
      for (const width of [360, 768, 1366]) {
        await page.setViewportSize({ width, height: 900 })
        const check = async (label) => {
          const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
          console.log(colorScheme, width, label, overflow)
          assert(overflow <= 1)
        }
        await page.goto(base + '?page=history')
        const status = page.getByLabel('按状态筛选')
        await status.selectOption('needs_review')
        await check('history')
        await page.getByLabel('搜索运行记录').fill(failed.id.slice(0, 8))
        const rows = page.locator('tbody tr')
        await rows.first().waitFor()
        assert.equal(await rows.count(), 1)
        await rows.first().click()
        await page.locator('.review-line').waitFor()
        assert.equal(await page.locator('.output-stack .text-mint').count(), 0)
        await check('overview')
        await page.getByRole('button', { name: '查看失败用例' }).click()
        const m = failed.metrics
        const total = m.final_total - m.final_passed + m.holdout_total - m.holdout_passed
        assert.equal(await rows.count(), total)
        await check('tests')
        await rows.first().click()
        await page.getByRole('dialog').waitFor()
        await page.keyboard.press('Escape')
        await page.getByRole('tab', { name: '代码改动' }).click()
        await page.getByLabel('查看修复轮次').selectOption('0')
        await page.locator('.diff-content .code-block').waitFor()
        await check('diff')
        await page.getByRole('button', { name: '项目说明', exact: true }).click()
        await page.waitForURL('**/?page=guide')
        await page.reload()
        await page.locator('button[aria-label="项目说明"][aria-current=page]').waitFor()
        await check('guide')
      }
    }
    assert.deepEqual(errors, [])
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
