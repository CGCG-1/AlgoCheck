const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const path = require('node:path');
const assert = require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const page=await browser.newPage({viewport:{width:1440,height:1080}});
 const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:8000');
 await page.getByRole('heading',{name:'新建任务'}).waitFor();
 await page.screenshot({path:path.resolve(__dirname,'../docs/preview-home.png'),fullPage:true});
 const runs=await page.evaluate(()=>fetch('/api/jobs').then(r=>r.json()));
 const live=runs.find(r=>r.id.startsWith('8ad7f851')) || runs.find(r=>r.provider==='live'&&r.status==='needs_review');
 assert(live);
 // This is a form regression test. Intercept job submission before simulating
 // a configured machine so no real model or runner is used.
 await page.route('**/api/jobs',route=>route.request().method()==='POST'
   ?route.fulfill({status:409,json:{detail:'测试拦截'}}):route.continue());
 await page.route('**/api/health',route=>route.fulfill({json:{ok:true,model_configured:true,docker:{ready:true}}}));
 await page.goto('http://127.0.0.1:8000/?job='+live.id);
 await page.getByRole('button',{name:'修订并复检'}).waitFor();
 if(live.id.startsWith('8ad7f851')){
   await page.getByRole('heading',{name:'两份程序结果一致，与样例答案冲突'}).waitFor();
   assert.equal((await page.locator('.failure-input pre').textContent()).trim(),'3 0\n-5 3 -2');
   assert.deepEqual(await page.locator('.output-stack strong').allTextContents(),['2','2','3']);
   await page.screenshot({path:path.resolve(__dirname,'../tmp/ui/review-conflict.png'),fullPage:true});
 }
 await page.getByRole('button',{name:'修订并复检'}).click();
 await page.getByRole('button',{name:'开始测试'}).waitFor();
 assert(await page.locator('.draft-panel .example-grid textarea').first().isEditable());
 assert((await page.locator('.code-input').inputValue()).length>0);
 await page.locator('.code-input').fill('print(999)');
 await page.getByRole('button',{name:/自动出题/}).click();
 assert.equal(await page.locator('.draft-panel').count(),0);
 // Mock the API to assert submitted form content without using model quota.
 await page.route('**/api/drafts',async route=>{
   const body=route.request().postDataJSON();
   assert.equal(body.statement,'');
   const result=await page.request.get('http://127.0.0.1:8000/api/presets');
   await route.fulfill({json:{id:'dummy', problem:(await result.json())[0].problem,difficulty:'中等'}});
 });
 await page.getByRole('button',{name:'生成题目',exact:true}).click();
 await page.locator('.draft-panel').waitFor();
 await page.locator('.setup-panel input[placeholder*="前缀和"]').fill('新主题');
 assert.equal(await page.locator('.draft-panel').count(),0);
 await page.getByRole('button',{name:'生成题目',exact:true}).click();
 const submit=page.waitForRequest(r=>r.url().endsWith('/api/jobs')&&r.method()==='POST');
 await page.getByRole('button',{name:'开始测试'}).click();
 assert.equal((await submit).postDataJSON().candidate,'');
 await page.unroute('**/api/jobs');
 await page.unroute('**/api/health');
 console.log('Live result revision preserves code and enables sample editing');
 const demo=runs.find(r=>r.id.startsWith('8ef41422')) || runs.find(r=>r.provider==='demo'&&r.status==='passed'&&r.metrics.repair_rounds);
 await page.goto('http://127.0.0.1:8000/?job='+demo.id);
 await page.getByRole('heading',{name:'已修复的反例'}).waitFor();
 await page.screenshot({path:path.resolve(__dirname,'../docs/preview-result.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:path.resolve(__dirname,'../tmp/ui/review-mobile.png'),fullPage:true});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 assert.deepEqual(errors,[]);
 await browser.close(); console.log('Final visual and revision checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
