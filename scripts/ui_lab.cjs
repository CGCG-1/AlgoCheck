const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright')
const assert = require('node:assert/strict')
;(async () => {
  const base = 'http://127.0.0.1:8000'
  const browser = await chromium.launch({
    headless: true,
    executablePath:
      process.env.BROWSER_EXECUTABLE || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  const button = (name) => page.getByRole('button', { name, exact: true })
  const check = async (name) => {
    for (const width of [1440, 1024, 768, 390]) {
      await page.setViewportSize({ width, height: 1000 })
      await page.waitForTimeout(540)
      if (width === 1440 || width === 390)
        await page.screenshot({ path: 'tmp/ui/' + name + width + '.png', fullPage: true })
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      console.log(name, width, overflow)
      assert.equal(overflow, 0)
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
  }
  await page.goto(base)
  await button('运行示例').waitFor()
  await check('home')
  await page.getByLabel('保留负号').check()
  assert.equal(await page.locator('.math .miss').count(), 0)
  await page.getByLabel('保留负号').uncheck()
  assert.equal(await page.locator('.math .miss').count(), 1)
  await page.getByLabel('代码版本').selectOption('shared')
  await page.locator('.setup-panel select').first().selectOption('subarray')
  assert.equal(await page.getByLabel('代码版本').inputValue(), 'bad')
  await page.locator('.setup-panel select').first().selectOption('pairs')
  await button('预览题目').click()
  await button('开始测试').waitFor()
  await button('返回').click()
  if (process.env.ALGOCHECK_RUN_LAB) {
    await button('运行示例').click()
    await page.locator('.flow-map .live').waitFor()
    await page.locator('.relations .wrong').first().waitFor({ timeout: 90000 })
    await button('回放协作').waitFor({ timeout: 120000 })
    assert((await page.locator('.verdict').textContent()).includes('测试通过'))
    console.log('Shared challenge and live progress passed')
  }
  await button('实验中心').click()
  if (process.env.ALGOCHECK_RUN_LAB) {
    await button('运行对比实验').click()
    await page.locator('.progress').waitFor()
    await page.locator('.chart-head span').filter({ hasText: '已完成' }).waitFor({ timeout: 120000 })
    console.log('Started experiment and received final metrics')
  }
  await page.locator('.matrix[aria-pressed=true]').waitFor()
  await check('lab')
  await page.locator('button.matrix[aria-expanded=true]').click()
  assert.equal(await page.locator('.explainer').count(), 0)
  await page.locator('button.matrix').first().click()
  await page.locator('button.matrix[aria-expanded=true] + .explainer').waitFor()
  for (const fmt of ['CSV', 'JSON']) {
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('link', { name: fmt }).click(),
    ])
    assert((await download.path()) !== null)
  }
  await button('历史任务对照').click()
  const jobs = await (await page.request.get(base + '/api/jobs')).json()
  if (jobs.filter((r) => r.status === 'passed').length > 1) {
    await page.locator('.compare-table').waitFor()
    await check('comparison')
  }
  const job = jobs.find((r) => r.metrics?.relation_initial_failed && r.metrics?.repair_rounds === 2)
  assert(job, 'Run the shared fault challenge first')
  await page.goto(base + '/?job=' + job.id)
  await page.locator('.relations .proof').waitFor()
  assert.equal(await page.locator('.relations .wrong').count(), 2)
  await check('shared')
  await page.locator('.timeline button.bad').first().click()
  await page.getByRole('dialog').waitFor()
  await page.keyboard.press('Escape')
  await page.getByRole('dialog').waitFor({ state: 'hidden' })
  await page.getByLabel('按角色筛选运行日志').selectOption('relation')
  assert((await page.locator('.event-item').count()) > 0)
  await page.getByLabel('按角色筛选运行日志').selectOption('')
  await button('首次异常').click()
  assert((await page.locator('.flash').innerText()).includes('0 → 1'))
  await page.waitForTimeout(350)
  await page.locator('.flow-map').screenshot({ path: 'tmp/ui/moment.png' })
  await button('独立复检').click()
  await button('回放协作').click()
  await button('回放速度').click()
  await page.waitForTimeout(760)
  await button('暂停').click()
  assert(Number(await page.getByLabel('协作事件进度').inputValue()) >= 2)
  await page.getByLabel('协作事件进度').fill('1')
  assert.equal(await page.locator('.event-item').count(), 1)
  await page.locator('.graph button').first().click()
  await page.locator('.rounds button').last().click()
  assert.equal(await page.locator('.relations .wrong').count(), 0)
  await page.getByRole('tab', { name: /测试用例/ }).click()
  await page.locator('.filter-chips button', { hasText: '变形测试' }).click()
  await page.locator('tbody tr').first().click()
  await page.locator('.modal .proof').waitFor()
  assert.deepEqual(errors, [])
  await browser.close()
  console.log('Lab UI passed')
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
