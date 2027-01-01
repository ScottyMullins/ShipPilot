// Two independent authenticated profiles and a second supervisor tab on loopback.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const catalog=require('../config/regions.json')
const id=(page,name)=>page.getByTestId(name)
const region=(page,name)=>id(page,'region-'+name)
const errors=[]
const writes=[]
const check=(name,test)=>{assert.ok(test,name);console.log('PASS',name)}

async function run(){
  const url=process.env.TRADE_URL
  assert.equal(new URL(url).hostname,'127.0.0.1')
  const users=JSON.parse(process.env.TRADE_USERS)
  const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
  const browser=await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
  const observe=page=>{
    page.setDefaultTimeout(60000)
    page.on('pageerror',err=>errors.push(err.name))
    page.on('request',request=>{
      const path=new URL(request.url()).pathname
      if(request.method()==='POST'&&['/region','/orders/actions'].includes(path))
        writes.push({path,body:request.postDataJSON(),key:request.headers()['idempotency-key']})
    })
  }
  const address=desk=>url+'/?desk='+desk+'&panel='+(desk==='manage'?'stations':'orders')
  async function enter(desk){
    const context=await browser.newContext({timezoneId:'Pacific/Auckland',viewport:{width:1360,height:900}})
    const page=await context.newPage()
    observe(page)
    await page.goto(address(desk),{waitUntil:'domcontentloaded'})
    await id(page,'iam-username').fill(users[desk].username)
    await id(page,'iam-password').fill(users[desk].password)
    await id(page,'iam-submit').click()
    await id(page,desk==='manage'?'region-country':'trade-new').waitFor()
    return page
  }
  async function compare(page){
    await page.evaluate(()=>window.dispatchEvent(new Event('online')))
    await region(page,'diff').click()
    await region(page,'apply').waitFor()
  }
  async function apply(page,keyboard=false){
    if(keyboard)await region(page,'apply').press('Enter')
    else await region(page,'apply').click()
    await region(page,'review').waitFor({state:'hidden'})
    await region(page,'announcement').filter({hasText:/Regional settings applied/}).waitFor({state:'attached'})
    const target=region(page,'site')
    assert.equal(await target.evaluate(el=>el===document.activeElement),keyboard)
    const announcement=await region(page,'announcement').textContent()
    assert.ok(announcement.trim().endsWith((await target.innerText()).trim().split(' · ').pop()))
  }
  try{
    const manager=await enter('manage'), staff=await enter('service')
    const second=await manager.context().newPage()
    observe(second)
    await second.goto(address('manage'))
    await region(second,'factory').fill('Draft 42')
    await id(staff,'trade-new').click()
    await id(staff,'trade-buyer').fill('17')
    await id(staff,'trade-add').click()
    await id(staff,'trade-product-1').selectOption({index:23})
    const basket=await id(staff,'trade-product-1').inputValue()
    await region(manager,'country').selectOption('KR')
    const full='Warehouse '+'L'.repeat(70)
    await region(manager,'warehouse').fill(full)
    await region(manager,'factory').fill('서울 물류센터')
    // A tab kept open across a rollback must not send an unconfirmable write.
    await manager.route('**/region',route=>route.request().headers()['x-operation-digest']?
      route.fulfill({json:{country:'US',revision:0}}):route.continue())
    await region(manager,'save').click()
    await region(manager,'error').waitFor()
    assert.match(await region(manager,'error').innerText(),/No change was sent/)
    assert.equal(writes.length,0)
    assert.equal(await region(manager,'retry').count(),0)
    assert.equal(await region(manager,'factory').inputValue(),'서울 물류센터')
    await manager.unroute('**/region')
    // The update commits. Only the transport reply is lost.
    await manager.route('**/region',async route=>{
      if(route.request().method()!=='POST')return route.continue()
      const original=await route.fetch()
      assert.equal(original.status(),200)
      await route.fulfill({status:503,body:'Unavailable'})
    })
    await region(manager,'save').click()
    await region(manager,'error').waitFor()
    check('uncertain settings cannot be resubmitted as a new command',await region(manager,'reset').isDisabled())
    await region(second,'retry').waitFor()
    check('a second tab sees the pending confirmation',await region(second,'save').count()===0)
    const cache=await manager.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('review.pending.')).map(k=>JSON.parse(localStorage.getItem(k))))
    check('no private draft in storage',cache.length===1&&Object.keys(cache[0]).sort().join(',')==='action,command_id,fingerprint')
    await manager.unroute('**/region')
    await manager.reload()
    await region(manager,'retry').waitFor()
    await manager.route('**/region',route=>route.request().headers()['x-operation-digest']?
      route.fulfill({json:{status:'unconfirmed'}}):route.continue())
    await region(manager,'retry').click()
    await region(manager,'error').waitFor()
    check('unknown result stays blocked across reload',await region(manager,'retry').isVisible()&&writes.length===1)
    await manager.unroute('**/region')
    const lookup=manager.waitForResponse(r=>r.request().method()==='GET'&&!!r.request().headers()['x-operation-digest'])
    await region(manager,'retry').click()
    await region(manager,'status').waitFor()
    check('settings receipt recovered by GET only',(await lookup).status()===200&&writes.length===1&&!!writes[0].key)
    await compare(second)
    check('draft survives detection',await region(second,'factory').inputValue()==='Draft 42'&&await region(second,'save').isDisabled())
    await apply(second,true)
    check('draft survives deliberate application',await region(second,'factory').inputValue()==='Draft 42'&&
      await region(second,'warehouse').inputValue()===full&&await region(second,'country').inputValue()==='KR')
    await compare(staff)
    const delta=await region(staff,'review').innerText()
    check('old and new visible',delta.includes('America/Los_Angeles')&&delta.includes('Asia/Seoul')&&delta.includes('서울 물류센터'))
    check('draft cannot commit until review',await id(staff,'trade-create').isDisabled())
    for(const width of [320,640,1360]){
      await staff.setViewportSize({width,height:900})
      const overflow=await staff.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1?[]:
        [...document.querySelectorAll('.work-shell *')].filter(el=>el.getBoundingClientRect().right>innerWidth+1)
          .slice(0,12).map(el=>[el.tagName,el.className,el.getBoundingClientRect().right]))
      assert.deepEqual(overflow,[],'review fits '+width+' '+JSON.stringify(overflow))
      check('review fits '+width,!overflow.length)
    }
    await region(manager,'country').selectOption('FR')
    await region(manager,'save').click()
    await region(manager,'status').waitFor()
    // A second version supersedes the one displayed before the first click.
    if(await region(staff,'apply').isVisible())await region(staff,'apply').click()
    await region(staff,'apply').waitFor({state:'hidden'})
    check('new revision requires fresh review',(await region(staff,'site').innerText()).includes('America/Los_Angeles'))
    await region(staff,'diff').click()
    check('newest region shown',(await region(staff,'review').innerText()).includes('Europe/Paris'))
    await apply(staff)
    check('basket kept',await id(staff,'trade-buyer').inputValue()==='17'&&await id(staff,'trade-product-1').inputValue()===basket)
    for(const preset of catalog.presets){
      if(preset.country==='FR'||preset.country==='KR')continue
      await region(manager,'country').selectOption(preset.country)
      await region(manager,'save').click()
      await region(manager,'status').waitFor()
      await compare(staff)
      await apply(staff)
      check('apply '+preset.country,(await region(staff,'site').innerText()).includes(preset.time_zone)&&
        (await id(staff,'trade-region').innerText()).includes('USD')&&await id(staff,'trade-buyer').inputValue()==='17')
    }
    await id(staff,'trade-create').click()
    await id(staff,'trade-ok').waitFor()
    const orders=writes.filter(w=>w.path==='/orders/actions')
    check('single submit at latest revision',orders.length===1&&orders[0].body.region_revision===catalog.presets.length)
    await id(manager,'names-edit').click()
    await id(manager,'name-WH1').fill('West Hub')
    await id(manager,'names-save').click()
    await id(manager,'names-edit').waitFor()
    const label=await region(manager,'site').innerText()
    check('alias cannot hide warehouse zone',label.includes('West Hub')&&label.includes(catalog.presets.at(-1).time_zone))
    const orderTab=await manager.context().newPage()
    observe(orderTab)
    await orderTab.goto(url+'/?desk=manage&panel=orders')
    const draftTab=await manager.context().newPage()
    observe(draftTab)
    await draftTab.goto(url+'/?desk=manage&panel=orders')
    await id(draftTab,'trade-new').click()
    await id(draftTab,'trade-buyer').fill('21')
    await id(draftTab,'trade-q').fill('MA-00000001')
    await id(draftTab,'trade-find').click()
    await draftTab.locator('[data-testid=orders][aria-busy=false]').waitFor()
    await id(draftTab,'order-evidence').click()
    await id(draftTab,'proof-note').fill('Keep this separate draft')
    await id(orderTab,'trade-new').click()
    await orderTab.route('**/orders/actions',async route=>{
      const original=await route.fetch()
      assert.equal(original.status(),200)
      await route.fulfill({status:503,body:'Unavailable'})
    })
    await id(orderTab,'trade-create').click()
    await id(orderTab,'trade-retry').waitFor()
    await region(manager,'await-order').waitFor()
    await manager.reload()
    await region(manager,'await-order').waitFor()
    check('pending order prevents a settings save after reload',!await region(manager,'save').count())
    await id(draftTab,'trade-retry').click()
    await id(draftTab,'trade-ok').waitFor()
    await draftTab.locator('[data-testid=orders][aria-busy=false]').waitFor()
    check('checking another tab keeps edits',await id(draftTab,'trade-buyer').count()===1&&
      await id(draftTab,'trade-buyer').inputValue()==='21'&&await id(draftTab,'proof-note').count()===1&&
      await id(draftTab,'proof-note').inputValue()==='Keep this separate draft')
    await region(manager,'save').waitFor()
    check('origin blocks duplicate after remote check',await id(orderTab,'trade-create').isDisabled()&&
      await id(orderTab,'trade-retry').isVisible())
    await id(orderTab,'trade-retry').click()
    await id(orderTab,'trade-ok').waitFor()
    await region(manager,'save').waitFor()
    check('receipt unlocks the other tab with no resubmission',writes.filter(w=>w.path==='/orders/actions').length===2)
    check('browser errors absent',errors.length===0)
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
