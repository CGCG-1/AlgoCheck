/* Opt-in real ECNU + Docker test through the local web UI. Each case uses model quota. */
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const base = 'http://127.0.0.1:8000'
const root = 'tmp/ecnu'
const example = {
  pairs: [
    'array_k',
    'dual',
    '排序和双指针。给定 n 个整数和整数 K，求满足 i<j 且 a[i]+a[j]≤K 的下标对数，输出一个整数。第一行 n K，第二行数组。1≤n≤100，-10≤a[i]≤20，-10≤K≤40。样例输入第一行 5 5，第二行 1 2 3 4 5，输出 4。',
  ],
  subarray: [
    'array',
    'shrink',
    '最大连续子数组和。输入第一行一个整数 n，第二行 n 个整数。选一个非空连续子数组，求最大的元素和并输出该整数。1≤n≤100，-10≤a[i]≤20。允许所有元素为负。\n样例输入\n5\n-2 3 -1 4 -5\n样例输出\n6',
  ],
  unique: [
    'string',
    'single',
    '无重复字符的最长连续子串。输入一行字符串，只含 a、b、c，长度 1 至 100。输出不含重复字符的最长连续子串长度，只输出一个整数。\n样例输入\nabba\n样例输出\n2',
  ],
  revise: ['array', 'dual', ''],
}
function oracle(key, raw) {
  if (key === 'unique') {
    const s = raw.trim()
    let best = 0
    for (let i = 0; i < s.length; i++) {
      const seen = new Set()
      for (let j = i; j < s.length && !seen.has(s[j]); j++) {
        seen.add(s[j])
        best = Math.max(best, seen.size)
      }
    }
    return best
  }
  const [n, ...a] = raw.trim().split(/\s+/).map(Number)
  if (key === 'pairs') {
    const k = a.shift()
    assert.equal(a.length, n)
    let cnt = 0
    for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) cnt += Number(a[i] + a[j] <= k)
    return cnt
  }
  assert.equal(a.length, n)
  let ans = -Infinity
  for (let i = 0; i < n; i++) {
    let sum = 0
    for (let j = i; j < n; j++) ans = Math.max(ans, (sum += a[j]))
  }
  return ans
}
async function run(browser, key, parent) {
  const [kind, strategy, statement] = example[key]
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } })
  const button = (name) => page.getByRole('button', { name, exact: true })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.name))
  page.setDefaultTimeout(15000)
  const get = async (path) => (await page.request.get(base + '/api/' + path)).json()
  const health = await get('health')
  assert(health.docker.ready && health.model_configured)
  assert.equal(health.model, 'ecnu-plus')
  for (const list of ['jobs', 'experiments'])
    assert(!(await get(list)).some((j) => ['queued', 'running'].includes(j.status)), 'busy')
  const bad = (await get('presets')).find((r) => r.id === 'subarray').faulty_code
  await page.goto(base + (parent ? '/?job=' + parent : ''))
  async function post(path, name) {
    const [r] = await Promise.all([
      page.waitForResponse((r) => r.url() === base + '/api/' + path && r.request().method() === 'POST', {
        timeout: 210000,
      }),
      button(name).click(),
    ])
    if (!r.ok()) {
      const payload = await r.json().catch(() => ({}))
      throw Error(
        path +
          ' ' +
          r.status() +
          ' ' +
          (typeof payload.detail === 'string' ? payload.detail : 'invalid request'),
      )
    }
    return r.json()
  }
  let draft
  const config = page.locator('.setup-panel')
  if (parent) {
    draft = await post('jobs/' + parent + '/revise', '修订并复检')
    assert.equal(draft.parent_job_id, parent)
    const original = await get('jobs/' + parent)
    assert.equal(await config.locator('.code-input').inputValue(), original.candidate)
    await config.locator('.code-input').fill(bad)
    await config.getByRole('switch', { name: /自动修复/ }).uncheck()
  } else {
    if (key !== 'pairs') await button('检查已有题目').click()
    await button('学校模型').click()
    if (key === 'pairs') await config.locator('input[placeholder*="前缀和"]').fill(statement)
    else {
      await config.locator('textarea').first().fill(statement)
      if (key === 'subarray') await config.locator('.code-input').fill(bad)
    }
    draft = await post('drafts', key === 'pairs' ? '生成题目' : '解析题面')
  }
  console.log(key, 'draft', draft.id, draft.problem.input_kind, draft.draft_usage)
  assert.equal(draft.provider, 'live')
  assert.equal(draft.problem.input_kind, kind)
  assert(draft.problem.supported)
  for (const ex of draft.problem.examples)
    assert.equal(Number(ex.output), oracle(key, ex.input), 'incorrect sample')
  if (parent) {
    const ex = page.locator('.draft-panel .example-grid').first()
    await ex.locator('textarea').first().fill('3\n-2 -1 -3\n')
    await ex.locator('textarea').last().fill('-1')
  }
  const settings = config.locator('details.advanced')
  if (!(await settings.evaluate((el) => el.open))) await settings.locator('summary').click()
  await settings.locator('input').last().fill('10')
  await settings.locator('select').selectOption(strategy)
  if (!parent) await page.getByLabel('启用变形测试').check()
  const { id } = await post('jobs', '开始测试')
  console.log(key, 'job', id)
  let d, last
  const deadline = Date.now() + 420000
  do {
    await page.waitForTimeout(1250)
    d = await get('jobs/' + id)
    const stage = d.stage + ' ' + d.events.at(-1)?.agent
    if (stage !== last) {
      console.log(key, stage)
      last = stage
    }
  } while (['queued', 'running'].includes(d.status) && Date.now() < deadline)
  const m = d.metrics
  console.log(JSON.stringify({ key, id, status: d.status, error: d.error, metrics: m }))
  assert(!['running', 'queued', 'error', 'interrupted'].includes(d.status))
  assert.equal(d.provider, 'live')
  assert.equal(d.strategy, strategy)
  assert.equal(d.relation_profile, parent ? 'off' : key)
  assert(m.llm.calls > 0)
  assert(m.holdout_total > 0)
  await page.locator('.verdict.' + d.status).waitFor()
  assert.equal(await page.locator('.timeline button').count(), d.tests.length)
  await page.screenshot({ path: root + '/' + key + '.png', fullPage: true })
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: '导出题包' }).click(),
  ])
  await download.saveAs(root + '/' + id + '.zip')
  if (d.repairs.length) {
    await page.getByRole('tab', { name: /代码改动/ }).click()
    await page.locator('.diff-content .code-block').waitFor()
  }
  await page.getByRole('tab', { name: /测试用例/ }).click()
  await page.locator('.filter-chips button', { hasText: '独立复检' }).click()
  assert.equal(await page.locator('tbody tr').count(), m.holdout_total)
  const outputs = { reference: 0, candidate: 0 }
  let checked = 0
  const seen = new Set()
  for (const t of d.tests) {
    if (t.phase !== '独立复检') {
      seen.add(t.input)
      if (t.relation) seen.add(t.relation.source)
      if (t.round !== m.repair_rounds) continue
    } else assert(!seen.has(t.input))
    for (const [raw, results] of [
      [t.input, t],
      ...(t.relation ? [[t.relation.source, t.relation.before]] : []),
    ]) {
      const ans = oracle(key, raw)
      checked++
      for (const role of ['reference', 'candidate']) {
        if (results[role].status !== 'ok' || Number(results[role].stdout) !== ans) outputs[role]++
      }
    }
  }
  console.log(key, 'independent oracle', checked, outputs)
  assert.equal(outputs.reference, 0)
  if (parent) {
    assert.equal(d.status, 'needs_review')
    assert.equal(d.parent_job_id, parent)
    assert.equal(d.candidate, bad)
    assert.equal(d.repairs.length, 0)
    assert(d.diagnosis && outputs.candidate > 0)
  } else {
    assert.equal(d.status, 'passed')
    assert.equal(outputs.candidate, 0)
    assert(m.relation_total > 0)
    if (key === 'subarray') {
      assert(
        d.shrinks.length > 1 && d.repairs.length > 0 && d.original_candidate === bad && d.candidate !== bad,
      )
    }
  }
  assert.deepEqual(errors, [])
  console.log('PASS', key, id)
  await page.close()
}
;(async () => {
  if (process.env.ALGOCHECK_LIVE_TESTS !== '1')
    throw Error('Opt in using ALGOCHECK_LIVE_TESTS=1 to consume ECNU model quota')
  fs.mkdirSync(root, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath:
      process.env.BROWSER_EXECUTABLE || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  })
  try {
    const key = process.argv[2]
    assert(Object.hasOwn(example, key))
    if (key === 'revise') assert(/^[a-f0-9]{32}$/.test(process.argv[3]))
    await run(browser, key, key === 'revise' ? process.argv[3] : null)
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e.message.slice(0, 450))
  process.exit(1)
})
