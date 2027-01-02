const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const cfg=JSON.parse(fs.readFileSync(0,'utf8'))
async function run(){
  const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
  const browser=await chromium.launch({headless:true,args:['--ignore-certificate-errors-spki-list='+cfg.pin],
    ...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
  let sends=0
  const errors=[]
  try{
    async function login(actor){
      const page=await browser.newPage({locale:'en-US',viewport:{width:390,height:860}})
      page.setDefaultTimeout(18000)
      page.on('pageerror',e=>errors.push(e.name))
      page.on('dialog',d=>d.accept())
      page.on('request',req=>{
        const url=new URL(req.url())
        if(/^https?:/.test(url.protocol)&&url.origin!==cfg.url)errors.push('external')
        if(/^\/(mobile|advice|samples|orders)\//.test(url.pathname))errors.push('wrong mode')
        if(url.pathname==='/business/v1/command'){
          const b=req.postDataJSON()
          if(b.action==='inspect-send'){
            sends++
            if(JSON.stringify(b).includes('base64'))errors.push('unexpected bytes')
          }
        }
      })
      page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname])})
      const id=name=>page.getByTestId(name)
      await page.goto(cfg.url)
      await id('iam-username').fill(actor.name)
      await id('iam-password').fill(actor.password)
      if(actor.otp)await id('iam-otp').fill(actor.otp)
      await id('iam-submit').click()
      await id('inspect-toggle').click()
      return {page,id}
    }
    const checkLayout=async page=>{
      for (const width of [320,390,768,1360]){
        await page.setViewportSize({width,height:860})
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow at '+width)
      }
    }
    const {page,id}=await login(cfg.manager)
    await id('inspect-enable').waitFor()
    assert.match(await id('inspect-panel').innerText(),/Cloud checks are off/)
    await id('inspect-limit').fill('12')
    await id('inspect-enable').click()
    await id('inspect-panel').getByText('Disable',{exact:true}).waitFor()
    await page.locator('[data-order="ALPHA-27"]').click()
    await id('inspect-toggle').click()
    await id('inspect-add').first().click()
    await id('inspect-add').last().click()
    await id('inspect-preview').click()
    await id('inspect-ready').waitFor()
    assert.equal(await id('inspect-ready').locator('img').count(),2)
    assert.ok(await id('inspect-send').isDisabled())
    await id('inspect-private').check()
    assert.ok(await id('inspect-send').isDisabled())
    await id('inspect-confirm').check()
    await id('inspect-panel').locator('.area input').nth(2).fill('95')
    await id('inspect-ready').waitFor({state:'hidden'})
    await id('inspect-preview').click()
    await id('inspect-ready').waitFor()
    assert.ok(!await id('inspect-private').isChecked())
    await checkLayout(page)
    await page.getByRole('button',{name:'中文',exact:true}).click()
    await id('inspect-panel').getByText('图像核对',{exact:true}).waitFor()
    await id('inspect-private').check()
    await id('inspect-confirm').check()
    await id('inspect-send').click()
    await id('inspect-view').waitFor()
    assert.equal(await id('inspect-start-review').count(),0)
    await checkLayout(page)
    const reviewer=await login(cfg.risk)
    const panel=reviewer.id('inspect-panel')
    await panel.locator('.joblink').first().click()
    await reviewer.id('inspect-toggle').click()
    assert.ok(await reviewer.id('inspect-start-review').isDisabled())
    await reviewer.id('inspect-view').click()
    await panel.locator('img').first().waitFor()
    assert.equal(await panel.locator('img').count(),2)
    assert.equal(await reviewer.id('inspect-add').count(),0)
    await reviewer.id('inspect-start-review').click()
    await reviewer.id('inspect-verdict').selectOption('AGREE')
    await reviewer.id('inspect-note').fill('Visual evidence checked')
    await reviewer.id('inspect-review').click()
    await panel.getByText(/Visual evidence checked/).waitFor()
    await checkLayout(reviewer.page)
    assert.equal(sends,1)
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
}
run().catch(e=>{console.error(e.stack);process.exitCode=1})
