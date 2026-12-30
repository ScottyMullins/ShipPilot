// Start with an empty profile even when the operating system is Chinese.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
async function run(){
  const url=process.env.TRADE_URL, output=process.env.TRADE_REPORT
  const team=JSON.parse(process.env.TRADE_USERS)
  assert.equal(new URL(url).hostname,'127.0.0.1')
  assert.equal(new URL(url).protocol,'https:')
  const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
  const browser=await chromium.launch({headless:true,args:['--ignore-certificate-errors-spki-list='+process.env.TEST_PIN],...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
  const errors=[],checks=[]
  const check=(key,test)=>{assert.ok(test,key);checks.push(key);console.log('PASS',key)}
  try {
    const page=await browser.newPage({locale:'zh-CN',viewport:{width:1360,height:920}})
    page.on('pageerror',e=>errors.push(e.name))
    page.setDefaultTimeout(15000)
    const id=s=>page.getByTestId(s)
    const text=s=>page.locator(s).first().innerText()
    const language=async lang=>{
      await id('language').locator('[lang="'+lang+'"]').click()
      await page.locator('html[lang="'+lang+'"]').waitFor()
    }
    const record=async key=>{
      await page.waitForTimeout(350)
      if(process.env.SHIP_LOCAL_UI_REVIEW==='1'){
        fs.writeFileSync(path.join(output,key+'.txt'),await page.locator('body').innerText())
        if(['login','users','roles','manage'].includes(key)) await page.screenshot({path:path.join(output,key+'.png')})
      }
    }
    async function fit(name) {
      for(const width of [1360,1024,768,390,320]){
        await page.setViewportSize({width,height:900})
        await page.waitForTimeout(100)
        const ok=await page.evaluate(()=>{
          const rect=document.querySelector('[data-testid=language]').getBoundingClientRect()
          return document.documentElement.scrollWidth<=innerWidth+1 && rect.width>0 && rect.left>=-1 && rect.right<=innerWidth+1
        })
        check(name+'-width-'+width,ok)
      }
      await page.setViewportSize({width:1360,height:920})
    }
    await page.goto(url)
    await id('iam-username').waitFor()
    check('default-english',await text('h1')==='Sign in to ShipPilot' && await page.locator('html').getAttribute('lang')==='en')
    check('english-form',await id('iam-username').getAttribute('placeholder')==='Enter your username' && await id('iam-submit').innerText()==='Sign in')
    await record('login')
    await fit('login')
    await id('iam-username').fill('unsaved')
    await language('zh-CN')
    check('chinese-login',await text('h1')==='登录工作台' && await id('iam-username').inputValue()==='unsaved')
    await page.reload()
    await id('iam-username').waitFor()
    check('saved-chinese',await text('h1')==='登录工作台' && (await page.title()).includes('登录'))
    await language('en')
    await page.reload()
    check('saved-english',await text('h1')==='Sign in to ShipPilot')
    async function login(role){
      await id('iam-username').fill(team[role].username)
      await id('iam-password').fill(team[role].password)
      await id('iam-submit').click()
      await id('iam-logout').waitFor()
    }
    async function logout(){
      await id('iam-logout').click()
      await id('iam-username').waitFor()
    }
    await login('admin')
    await id('iam-find').waitFor()
    for(const [k,name] of Object.entries({users:'Accounts',roles:'Roles & permissions',events:'Security log',profile:'My account'})){
      const tab=page.locator('[data-panel="'+k+'"]')
      await tab.click()
      await record(k)
      check('admin-'+k,await text('h1')===name && await tab.innerText()===name)
      if(k==='users'){
        await fit('accounts')
        await page.getByText('Manage accounts and roles',{exact:false}).first().waitFor()
        await id('iam-find').fill('Warehouse supervisor')
        await page.locator('[data-item="trademanage"]').waitFor()
        assert.equal(await page.locator('[data-item]').count(),1)
        await id('iam-find').fill('')
        await id('iam-filter').selectOption({label:'Active'})
        await id('iam-find').fill('发货留证')
        await language('zh-CN')
        check('unchanged-filter',await id('iam-filter').inputValue()==='正常' && await id('iam-find').inputValue()==='发货留证')
        await language('en')
        check('unchanged-search',await id('iam-find').inputValue()==='发货留证')
      }
    }
    await logout()
    for(const [k,name] of Object.entries({manage:'Overview',shipping:'Scan & pack',returns:'Receive & unpack',service:'Open a case',risk:'Risk review'})){
      await page.goto(url+'/?desk='+k)
      await login(k)
      await id('workbench').waitFor()
      await record(k)
      check('workbench-'+k,await text('h1')===name)
      if(k==='manage'){
        await fit('management')
        for(const label of await page.locator('.panels [data-panel]').all()){
          const panel=await label.getAttribute('data-panel')
          await label.click()
          await record('manage-'+panel)
          check('panel-'+panel,!/\p{Script=Han}/u.test(await label.innerText()))
        }
        // Real pages, not only their names: one order with a return, the overview, the filters and the form.
        await page.locator('.panels [data-panel=orders]').click()
        const find=async q=>{
          await id('trade-q').fill(q)
          await id('trade-find').click()
          await page.locator('[data-testid=orders][aria-busy=false] [data-testid=trade-code]').waitFor()
        }
        await find('MO-00000001')
        await id('trade-new').click()
        await id('trade-create').waitFor()
        check('orders-english',await id('trade-code').innerText()==='MO-00000001'&&!/\p{Script=Han}/u.test(await id('orders').evaluate(e=>e.textContent)))
        await find('fuji')
        const found=await id('trade-list').locator('.entry').allInnerTexts()
        check('orders-search-english',found.length>0&&found.every(row=>row.includes('Red Fuji apple')))
        await language('zh-CN')
        check('chinese-management',await text('h1')===await page.locator('.panels [data-panel][aria-current=page] .label').innerText()&&/\p{Script=Han}/u.test(await text('h1')))
        await language('en')
      }
      await logout()
    }
    check('no-render-errors',errors.length===0)
    fs.writeFileSync(path.join(output,'language-checks.json'),JSON.stringify(checks,null,2))
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
