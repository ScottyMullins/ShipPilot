const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto')
const {chromium}=require('playwright')
const url=process.env.TRADE_URL, users=JSON.parse(process.env.TRADE_USERS)
const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
const id=(p,key)=>p.getByTestId(key)
const field=(p,key)=>p.locator('[name="'+key+'"]')
const file=name=>path.join(process.env.TEST_FILES,name)
const notes=[],errors=[]
function check(name,value){
 assert.ok(value,name);assert.ok(!notes.includes(name));notes.push(name);console.log('PASS',name)
}
async function main(){
 const local=process.argv[2]==='--local'
 const browser=await chromium.launch({headless:true,args:local?[]:['--ignore-certificate-errors-spki-list='+process.env.TEST_PIN],
   ...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 async function ready(p){
   await p.locator('.biz fieldset:enabled').waitFor({state:'attached'})
   const error=await p.locator('.biz [role=alert]').allTextContents()
   if(error.length)throw Error('Unexpected business alert '+error[0].slice(0,100))
 }
 async function click(p,key){
   await id(p,'biz-'+key).click();await ready(p)
 }
 async function layout(p,stage){
   for(const width of [1360,768,360,320]){
     await p.setViewportSize({width,height:920})
     check(stage+'-'+width,await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
   }
   await p.setViewportSize({width:1360,height:930})
 }
 async function open(role){
   const p=await browser.newPage({acceptDownloads:true,locale:'en-US'})
   p.setDefaultTimeout(16000)
   p.on('pageerror',e=>errors.push(e.name))
   p.on('dialog',d=>d.accept())
   p.on('request',req=>{const u=new URL(req.url());if(/^https?:/.test(u.protocol)&&u.origin!==url)errors.push('external')})
   const direct=role==='returns'
   await p.goto(url+(direct?'/?business=1':'/?desk='+role),{waitUntil:'domcontentloaded'})
   await id(p,'iam-username').fill(users[role].username)
   await id(p,'iam-password').fill(users[role].password)
   await id(p,'iam-submit').click()
   if(!direct)await id(p,'business-entry').click()
   await ready(p)
   check((local?'local-enter-':'enter-')+role,await id(p,'business-desk').isVisible())
   return p
 }
 async function select(p,cid=false){
   await p.locator('[data-order="00012"]').click();await ready(p)
   if(cid)await p.locator('[data-claim="C1"]').click()
 }
 async function capture(p,media,gross,net){
   await field(p,'gross').fill(gross);await field(p,'tare').fill('50')
   if(media==='item.png'){
     await p.evaluate(()=>{
       const fetch=window.fetch.bind(window)
       window.fetch=async(...args)=>{
         const res=await fetch(...args)
         if(res.ok&&new URL(res.url).pathname==='/business/v1/command'){
           window.fetch=fetch
           window.dropped=1
           throw TypeError('Synthetic lost receipt')
         }
         return res
       }
     })
     await click(p,'weight')
     check('lost-response-confirmed',await p.evaluate(()=>window.dropped===1)&&await id(p,'biz-net').isVisible())
   }else await click(p,'weight')
   check(media+'-net',(await id(p,'biz-net').innerText()).includes(net+' g'))
   check(media+'-incomplete',await id(p,'biz-seal').isDisabled())
   await field(p,'original').setInputFiles(file(media));await ready(p)
   check(media+'-original',await id(p,'biz-seal').isEnabled())
   await p.getByRole('button',{name:'Preview',exact:true}).click();await ready(p)
   check(media+'-preview',await p.locator('.biz img,.biz video').isVisible())
   await click(p,'seal')
 }
 try{
   const m=await open('manage')
   if(local){
     check('local-status-en',await id(m,'business-local').innerText()==='Local workspace'&&!await id(m,'online-status').count())
     await m.locator('[data-testid=language] [lang=zh-CN]').click()
     check('local-status-zh',await id(m,'business-local').innerText()==='本机工作台'&&!await id(m,'online-status').count())
     await m.locator('[data-session-exit]').click()
     await id(m,'iam-login').waitFor()
     check('local-logout',!await id(m,'business-desk').count()&&errors.length===0)
     fs.writeFileSync(path.join(process.env.TRADE_REPORT,'local.json'),JSON.stringify(notes,null,2))
     return
   }
   check('closed-default',!(await id(m,'biz-enable').isChecked()))
   await layout(m,'settings')
   await m.locator('[data-testid=language] [lang=zh-CN]').click()
   check('localized',await m.locator('h1').innerText()==='正式业务授权')
   check('business-status-zh',await id(m,'online-status').locator('span').last().innerText()==='已联网')
   await m.locator('[data-testid=language] [lang=en]').click()
   await id(m,'biz-enable').check()
   for(const role of ['shipping','returns','service','risk'])await m.locator('[name=staff][value="'+users[role].username+'"]').check()
   await click(m,'configure')
   check('business-status-en',await id(m,'online-status').locator('span').last().innerText()==='Online')
   check('no-practice-orders',await m.locator('[data-order]').count()===0)
   for(const kind of ['csv','xlsx']){
     await click(m,'import')
     await field(m,'sheet').setInputFiles(file('sheet.'+kind));await ready(m)
     check('preview-'+kind,await id(m,'biz-commit').isVisible())
     if(kind==='xlsx')await layout(m,'sheet')
     await click(m,'commit')
     check('saved-'+kind,await m.locator('h1').innerText()===(kind==='csv'?'BATCH2':'00012'))
     await click(m,'list')
   }
   const s=await open('shipping')
   check('shipping-no-import',!await id(s,'biz-import').count())
   await select(s);await capture(s,'item.png','470','420')
   const a=await open('service')
   await select(a);await field(a,'claim').fill('C1');await field(a,'reason').fill('Check quantity')
   await click(a,'claim')
   const r=await open('returns')
   await select(r,true);await capture(r,'receipt.mp4','265','215')
   const v=await open('risk')
   await select(v,true);await field(v,'decision').fill('Compare seals');await click(v,'review')
   await click(a,'refresh');await field(a,'decision').fill('Request approval');await click(a,'request')
   await select(m,true);await field(m,'decision').fill('Reviewed');await click(m,'approve')
   check('direct-browser-entry',await id(r,'business-desk').isVisible())
   check('approved',await id(m,'biz-export').isVisible())
   await layout(m,'archive')
   const download=m.waitForEvent('download')
   await click(m,'export')
   const disk=await (await download).path()
   check('verified-download',crypto.createHash('sha256').update(fs.readFileSync(disk)).digest('hex')===await id(m,'biz-digest').innerText())
   await click(m,'settings');await id(m,'biz-enable').uncheck();await click(m,'configure')
   await id(s,'biz-refresh').click();await s.locator('.biz [role=alert]').waitFor()
   check('revoked-view-cleared',!await id(s,'biz-net').count())
   await id(m,'biz-exit').click()
   check('practice-reopened',await id(m,'business-entry').isVisible())
   check('no-external-traffic-or-js-errors',errors.length===0)
   fs.writeFileSync(path.join(process.env.TRADE_REPORT,'business.json'),JSON.stringify(notes,null,2))
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.name, String(e.message).split('\n')[0].slice(0,120));process.exitCode=1})
