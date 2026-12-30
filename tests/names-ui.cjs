const chinesePage = require('./chinese-ui.cjs')
// Own names from the first setup to the audit page. Real server and sign-ins, simulated orders and devices.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')

const OWNER = 'Names-owner-pass-2!', TEMP = 'Names-temporary-3!', PASS = 'Names-person-pass-4!'
// Two of these look like codes and one is a word with an English version. All of them must survive as typed.
const first = {'WH1':'华东仓','SHOP-A':'发货','ST-03':'1 号打包台','ST-04':'ST-04 备用台','RC-02':'拆包台','RC-03':'RC'}

async function run(){
  const url = process.env.NAMES_URL, output = process.env.NAMES_REPORT
  assert.equal(new URL(url).hostname,'127.0.0.1')
  const chrome = process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
  const browser = await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
  const notes = [], errors = []
  const check = (key,value) => {
    assert.ok(value,key)
    assert.ok(!notes.includes(key),key)
    notes.push(key)
    console.log('PASS',key)
  }
  let page
  const id = name => page.getByTestId(name)
  const shot = name => page.screenshot({path:path.join(output,name+'.png'),fullPage:true,animations:'disabled',mask:[page.locator('input[type=password]')]})
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth<=innerWidth+1)
  const widths = async (key,list=[1360,768,360]) => {
    for (const width of list) {
      await page.setViewportSize({width,height:920})
      check(key+'-'+width,await fits())
      if (width!==768) await shot(key+'-'+width)
    }
    await page.setViewportSize({width:1360,height:920})
  }
  const open = async () => {
    const context = await browser.newContext({locale:'zh-CN',viewport:{width:1360,height:920},acceptDownloads:true})
    page = await chinesePage(context)
    page.setDefaultTimeout(25000)
    page.on('pageerror',e => errors.push(e.message.slice(0,150)))
  }
  const enter = async (name,password) => {
    await id('iam-username').fill(name)
    await id('iam-password').fill(password)
    await id('iam-submit').click()
  }
  const sign = async names => {for (const code in names) await id('name-'+code).fill(names[code])}
  try {
    // The first setup asks for the names, and a mistake there must not create the account yet.
    await open()
    await page.goto(url)
    await id('iam-bootstrap').fill(process.env.NAMES_SETUP)
    await id('iam-username').fill('owner')
    await id('iam-display').fill('账号管理员')
    await id('iam-password').fill(OWNER)
    await id('iam-confirm').fill(OWNER)
    check('setup-names-optional',!await id('name-WH1').isVisible())
    await shot('setup-folded')
    await id('iam-names').locator('summary').click()
    await sign({...first,'RC-02':'拆包/台'})
    await widths('setup-form')
    await id('iam-submit').click()
    check('setup-names-reason',(await id('iam-error').innerText()).includes('退货工位'))
    check('setup-names-focus',await id('name-RC-02').evaluate(e => e===document.activeElement))
    await sign(first)
    await id('iam-submit').click()
    await id('identity-shell').waitFor()
    const place = () => page.locator('.place').innerText()
    check('setup-header',(await place()).includes('华东仓')&&(await place()).includes('发货')&&!(await place()).includes('WH1'))
    const make = async (username,roles) => {
      const r = await page.request.post(url+'/identity/create',{headers:{'X-Workbench':'1','X-User':'owner'},
        data:{username,display:username,roles,password:TEMP,expires_at:null,reason:'名称走查'}})
      assert.ok(r.ok(),await r.text())
    }
    await make('chief1',['SUPERVISOR'])
    await make('packer1',['PACKER'])
    await id('iam-logout').click()
    await id('iam-login').waitFor()
    check('sign-in-page',(await page.locator('.location').innerText()).includes('华东仓'))
    const join = async name => {
      await enter(name,TEMP)
      await id('iam-new').waitFor()
      await id('iam-password').fill(TEMP)
      await id('iam-new').fill(PASS)
      await id('iam-confirm').fill(PASS)
      await id('iam-submit').click()
      await id('workbench').waitFor()
    }

    // Every page of a supervisor shows the names.
    await join('chief1')
    await id('line-map').waitFor()
    await shot('map')
    check('map-header',(await place()).includes('华东仓'))
    const visit = async panel => {
      await page.goto(url+'/?desk=manage&panel='+panel)
      await page.locator('[data-testid=management][aria-busy=false]').waitFor()
    }
    await visit('overview')
    const shift = await id('wh-shift').innerText()
    check('overview-stations',shift.includes('1 号打包台')&&shift.includes('拆包台')&&!/ST-03|RC-02/.test(shift))
    await shot('overview')
    const [csv] = await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'下载运营报表'}).click()])
    const report = fs.readFileSync(await csv.path(),'utf8')
    check('report-names',report.includes('"1 号打包台 ST-03"')&&report.includes('"发货 SHOP-A"'))
    await visit('stations')
    const names = id('site-names')
    check('sign-shows-both',(await names.innerText()).includes('1 号打包台')&&(await names.innerText()).includes('ST-03')
      &&await id('name-RC-03').innerText()==='RC')
    await widths('stations')
    await id('fleet-toggle').click()
    await id('fleet-site-ST-04').waitFor()
    check('own-code-in-a-name',(await id('fleet-site-ST-04').innerText()).startsWith('ST-04 备用台\n')
      &&(await id('fleet-site-RC-03').innerText()).startsWith('RC\n'))
    await shot('fleet')

    // An alarm on the map names the station, and the page behind it does too.
    await page.goto(url+'/?desk=manage&panel=control')
    await id('shift-control').waitFor()
    await id('shift-control').getByRole('button',{name:'暂停本工位新单'}).click()
    await page.getByText('已记录').waitFor()
    check('alarm-page',(await id('shift-control').innerText()).includes('1 号打包台'))
    await page.goto(url+'/?desk=map')
    const alarm = page.locator('[data-waiting="ST-03"]').first()
    await alarm.waitFor()
    check('alarm-on-the-map',(await alarm.innerText()).includes('1 号打包台')&&!(await alarm.innerText()).includes('ST-03'))
    await shot('alarm')
    await visit('stations')

    // One way to change them, with a reason for every refusal.
    check('one-way-in',await page.locator('[data-testid=names-edit]').count()===1)
    await id('names-edit').click()
    await sign({'ST-03':'拆包台'})
    await id('names-save').click()
    check('refuse-twice',(await id('names-error').innerText()).includes('重复'))
    await sign({'ST-03':'很长很长很长很长很长很长很长很长的名称'})
    await id('names-save').click()
    await page.waitForFunction(() => document.querySelector('[data-testid=names-error]')?.innerText.includes('太长'))
    check('refuse-long',true)
    await widths('edit')
    await sign({'WH1':'杭州余杭前置仓储中心一号库房甲','ST-03':'靠门的一号发货打包工作台','ST-04':''})
    await id('names-save').click()
    await id('names-edit').waitFor()
    await page.locator('[data-testid=management][aria-busy=false]').waitFor()
    check('changed-at-once',(await place()).includes('杭州余杭前置仓储中心一号库房甲')&&await id('name-ST-04').innerText()==='ST-04')
    await widths('changed',[1360,1024,768,360])
    await visit('audit')
    const lines = await id('renamed').allInnerTexts()
    check('audit-old-and-new',lines.some(t => t.includes('ST-03')&&t.includes('1 号打包台 → 靠门的一号发货打包工作台'))
      &&lines.some(t => t.includes('ST-04 备用台 → ST-04')))
    check('audit-person',(await id('management-audit').innerText()).includes('chief1')&&(await id('management-audit').innerText()).includes('owner'))
    await shot('audit')
    const search = page.locator('[data-testid=management-audit] input[type=search]')
    await search.fill('靠门的一号')
    check('audit-found-by-name',await id('renamed').count()===3)
    await search.fill('没有这个名称')
    check('audit-search-filters',!await id('renamed').count())

    // English changes the words around the names, never the names.
    await visit('stations')
    await id('language').getByRole('button',{name:'English'}).click()
    const english = await id('site-names').innerText()
    check('english-words',english.includes('Warehouse, store and station names')&&english.includes('Spare shipping station'))
    check('english-keeps-names',english.includes('靠门的一号发货打包工作台')&&(await place()).includes('杭州余杭前置仓储中心一号库房甲')
      &&(await place()).includes('发货'))
    await shot('english')
    await id('language').getByRole('button',{name:'中文'}).click()
    await id('iam-logout').click()
    await id('iam-login').waitFor()

    // The person at the station sees the new name and nothing to change it with.
    await join('packer1')
    await page.goto(url+'/?desk=shipping&panel=capture')
    await id('floor-capture').waitFor()
    check('packer-station',(await page.locator('.person').innerText()).includes('靠门的一号发货打包工作台')
      &&(await id('floor-capture').innerText()).includes('靠门的一号发货打包工作台')&&!await page.locator('[data-testid=names-edit]').count())
    await widths('packer')
    check('no-browser-errors',!errors.length)
    fs.writeFileSync(path.join(output,'checks.json'),JSON.stringify({passed:true,simulated:true,notes},null,2))
  } catch (error) {
    await shot('failure').catch(() => {})
    console.error('NamesError: last='+(notes.at(-1)||'start')+' errors='+JSON.stringify(errors))
    throw error
  } finally {await browser.close()}
}
run().catch(e => {console.error(e.message);process.exitCode=1})
