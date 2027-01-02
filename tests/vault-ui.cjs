const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const config=JSON.parse(fs.readFileSync(0,'utf8'))
async function run(){
  const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
  const browser=await chromium.launch({headless:true,args:['--ignore-certificate-errors-spki-list='+config.pin],
    ...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
  try{
    const errors=[]
    const page=await browser.newPage({locale:'en-US',viewport:{width:360,height:850}})
    page.setDefaultTimeout(14000)
    page.on('pageerror',e=>errors.push(e.name))
    page.on('request',req=>{
      const u=new URL(req.url())
      if(/^https?:/.test(u.protocol)&&u.origin!==config.url)errors.push('external')
      if(/^\/(mobile|orders|advice|samples)\//.test(u.pathname))errors.push('practice')
    })
    page.on('response',res=>{if(res.status()>=400)console.log('HTTP',res.status(),new URL(res.url()).pathname)})
    const id=name=>page.getByTestId(name)
    async function login(person,otp){
      await id('iam-username').fill(person.name)
      await id('iam-password').fill(person.password)
      if(otp)await id('iam-otp').fill(otp)
      await id('iam-submit').click()
    }
    await page.goto(config.url)
    await id('iam-otp').waitFor()
    assert.match(await page.locator('body').innerText(),/Authenticator code/)
    assert.doesNotMatch(await page.locator('body').innerText(),/WH1|ALPHA|SHOP-A/)
    await login(config.actor)
    await id('iam-error').waitFor()
    assert.equal(await id('business-desk').count(),0)
    await login(config.actor,config.otp)
    await id('biz-settings').waitFor()
    await id('vault-status').locator('summary').click()
    assert.match(await id('vault-status').innerText(),/Deletion is off/)
    await id('exact-order').check()
    await page.locator('[name="query"]').fill('NOTE-10')
    await id('biz-search').click()
    await page.locator('[data-order="NOTE-10"]').click()
    assert.match(await id('vault-policy').innerText(),/Deletion is off/)
    page.on('dialog',dialog=>dialog.accept('Check disputed delivery'))
    await id('vault-hold').click()
    await page.getByText('Originals on hold',{exact:true}).waitFor()
    assert.match(await id('vault-policy').innerText(),/Check disputed delivery/)
    for(const width of [320,360,768,1360]){
      await page.setViewportSize({width,height:860})
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+width)
    }
    await id('vault-hold').click()
    await page.getByText('Original retention',{exact:true}).waitFor()
    assert.equal(await id('vault-policy').getByText('Request deletion').count(),0)
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
}
run().catch(e=>{console.error(e.stack);process.exitCode=1})
