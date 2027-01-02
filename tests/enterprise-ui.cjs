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
    assert.match(await id('business-tenant').innerText(),/ALPHA \/ SHOP-A \/ WEST/)
    assert.doesNotMatch(await id('biz-exit').innerText(),/practice/i)
    for(const width of [320,360,768,1360]){
      await page.setViewportSize({width,height:860})
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+width)
    }
    await id('biz-exit').click()
    await id('identity-shell').waitFor()
    await id('iam-logout').click()
    await id('iam-login').waitFor()
    assert.equal(await id('iam-otp').inputValue(),'')
    await login(config.worker)
    await id('business-tenant').waitFor()
    assert.equal(await id('biz-settings').count(),0)
    await page.reload()
    await id('business-tenant').waitFor()
    await page.locator('.biz fieldset:enabled').waitFor({state:'attached'})
    await page.locator('[data-session-exit]').click()
    await id('iam-login').waitFor()
    assert.deepEqual(errors,[])
    console.log('Customer sign-in, access, profile, refresh and logout passed')
  } finally {await browser.close()}
}
run().catch(e=>{console.error(e.stack);process.exitCode=1})
