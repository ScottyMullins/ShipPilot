// Two separate browser profiles. HTTPS is restricted to the one-use test certificate and loopback.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')

async function run(){
 const url=process.env.TRADE_URL, output=process.env.TRADE_REPORT
 assert.equal(new URL(url).hostname,'127.0.0.1')
 assert.equal(new URL(url).protocol,'https:')
 const users=JSON.parse(process.env.TRADE_USERS)
 const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
 const browser=await chromium.launch({headless:true,args:['--ignore-certificate-errors-spki-list='+process.env.TEST_PIN],
    ...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 const notes=[],external=[],errors=[],writes=[],pages=[]
 function check(key,result){
   assert.ok(result,key);assert.ok(!notes.includes(key));notes.push(key);console.log('PASS',key)
 }
 const id=(page,name)=>page.getByTestId(name)
 const ai=(page,name)=>id(page,'ai-'+name)
 async function connected(page,state){
   await page.locator('[data-testid=online-status][data-state='+state+']').waitFor()
 }
 async function layout(page,name){
   for(const width of [1360,768,360,320]){
     await page.setViewportSize({width,height:930})
     const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
     check(name+'-'+width,overflow<=1&&await id(page,'online-status').isVisible())
   }
   await page.setViewportSize({width:1360,height:930})
 }
 async function open(page){
   await page.locator('[data-testid=orders][aria-busy=false]').waitFor()
   await id(page,'trade-q').fill('MO-00000001')
   await id(page,'trade-find').click()
   await page.locator('[data-testid=orders][aria-busy=false]').waitFor()
   await id(page,'order-evidence').click()
   await page.locator('[data-testid=dossier][aria-busy=false]').waitFor()
   await ai(page,'open').click()
   await ai(page,'body').waitFor()
 }
 async function station(role){
   const page=await browser.newPage({locale:'en-US',viewport:{width:1360,height:930}})
   pages.push(page)
   page.on('pageerror',e=>errors.push(e.name))
   page.on('request',req=>{
     const u=new URL(req.url())
     if(['http:','https:'].includes(u.protocol)&&u.origin!==url)external.push(u.hostname)
     if(req.method()==='POST'&&u.pathname==='/advice/actions')writes.push(req)
   })
   page.setDefaultTimeout(35000)
   await page.goto(url+'/?desk='+role+'&panel=orders',{waitUntil:'domcontentloaded'})
   await connected(page,'up')
   check(role+'-english',(await id(page,'online-status').innerText()).includes('Online'))
   await id(page,'iam-username').fill(users[role].username)
   if(role==='manage'){
     await layout(page,'login')
     await page.locator('[data-testid=language] [lang=zh-CN]').click()
     check('chinese-status',(await id(page,'online-status').innerText()).includes('已联网'))
     await page.context().setOffline(true)
     await connected(page,'down')
     check('offline-warning',(await id(page,'online-status').innerText()).includes('保存结果'))
     await page.context().setOffline(false)
     await connected(page,'up')
     check('no-automatic-login',await id(page,'iam-username').inputValue()===users[role].username)
     await page.locator('[data-testid=language] [lang=en]').click()
   }
   await id(page,'iam-password').fill(users[role].password)
   await id(page,'iam-submit').click()
   await id(page,'iam-logout').waitFor()
   await connected(page,'up')
   await open(page)
   check(role+'-shared-weight',(await ai(page,'weight').innerText()).includes('1000'))
   return page
 }
 try{
   const manager=await station('manage'),risk=await station('risk')
   const recovered = await manager.evaluate(async username => {
     const headers={'X-Workbench':'1','X-User':username}
     const key=crypto.randomUUID()
     async function request(path,body){
       const reply=await fetch(path,{method:body?'POST':'GET',cache:'no-store',headers:body?
         {...headers,'Idempotency-Key':crypto.randomUUID(),'Content-Type':'application/json'}:headers,
         body:body?JSON.stringify(body):undefined})
       const value=await reply.json()
       if(!reply.ok)throw Error('Recovery check '+reply.status+' '+value.code)
       return value
     }
     const path='/hosting/recovery', slot='orders'
     const stage={op:'stage',slot,key,ref:'',body:{command_id:key,action:'sign',oid:1,revision:1}}
     await request(path,stage)
     const again=await request(path,stage)
     const current=await request(path+'?slot=orders')
     await request(path,{op:'clear',slot,key})
     const empty=await request(path+'?slot=orders')
     const health=await request('/hosting/state')
     return [again.pending?.key===key&&current.pending?.body.command_id===key,
       empty.pending===null,health.connectivity?.windows?.successful>0]
   },users.manage.username)
   check('same-command-restored',recovered[0])
   check('receipt-clears-intent',recovered[1])
   check('service-probes',recovered[2])
   check('supervisor-cloud',await ai(manager,'online').isVisible()&&!await ai(manager,'mode').count())
   check('risk-review-only',await ai(risk,'review-only').isVisible()&&!await ai(risk,'start').count())
   check('no-simulation',!await ai(manager,'demo').count()&&!await ai(risk,'demo').count())
   await ai(manager,'add').click()
   await ai(manager,'image').waitFor()
   check('preview-only',(await ai(manager,'image').getAttribute('src')).startsWith('blob:')&&!writes.length)
   check('consent-required',!await ai(manager,'consent').isChecked()&&await ai(manager,'start').isDisabled())
   await ai(manager,'consent').check()
   await ai(manager,'remove').click()
   check('consent-cleared',!await ai(manager,'consent').isChecked())
   await ai(manager,'add').click()
   await ai(manager,'image').waitFor()
   await ai(manager,'consent').check()
   const [reply]=await Promise.all([
     manager.waitForResponse(r=>new URL(r.url()).pathname==='/advice/actions'),
     ai(manager,'start').click()
   ])
   check('accepted',reply.status()===202)
   const request=writes[0],payload=request.postDataJSON()
   check('server-only',payload.mode==='CLOUD'&&payload.confirm&&payload.hashes.length===1&&
     request.headers()['idempotency-key']===payload.command_id&&!/base64|authorization|https:|astra\.invalid/i.test(request.postData()))
   await ai(manager,'frame').waitFor()
   await ai(manager,'unavailable').waitFor()
   check('quota-manual',!await ai(manager,'start').count()&&!await ai(manager,'demo').count())
   await ai(risk,'refresh').click()
   await ai(risk,'frame').waitFor()
   check('same-job',await ai(risk,'jobs').inputValue()===payload.command_id)
   await layout(risk,'review')
   await ai(risk,'opinion').selectOption('CORRECT')
   const note='Check the second angle before deciding.'
   await ai(risk,'note').fill(note)
   await risk.context().setOffline(true)
   await connected(risk,'down')
   await risk.context().setOffline(false)
   await connected(risk,'up')
   check('draft-retained',await ai(risk,'note').inputValue()===note&&writes.length===1)
   await ai(risk,'save').click()
   await ai(risk,'reviewed').waitFor()
   await manager.reload({waitUntil:'domcontentloaded'})
   await open(manager)
   await ai(manager,'reviewed').waitFor()
   check('feedback-persists',(await ai(manager,'reviewed').innerText()).includes(note))
   check('no-repeat',writes.length===2&&writes[1].postDataJSON().action==='feedback')
   // A working interface may still be unable to reach the site. Keep that warning across views.
   const outage=route=>route.fulfill({status:503,body:'Unavailable'})
   await manager.route('**/identity/status',outage)
   await manager.evaluate(()=>window.dispatchEvent(new Event('online')))
   await connected(manager,'down')
   await id(manager,'iam-profile').click()
   await id(manager,'identity-shell').waitFor()
   await connected(manager,'down')
   check('outage-stays-visible',await id(manager,'online-check').isVisible())
   await manager.unroute('**/identity/status',outage)
   await id(manager,'online-check').click()
   await connected(manager,'up')
   check('read-only-recovery',writes.length===2)
   // Deliver the write once but replace the response with an incomplete JSON envelope.
   await manager.goto(url+'/?desk=manage&panel=orders',{waitUntil:'domcontentloaded'})
   await manager.locator('[data-testid=orders][aria-busy=false]').waitFor()
   await id(manager,'trade-new').click()
   await id(manager,'trade-buyer').fill('1')
   const countOrders=()=>manager.evaluate(async username=>{
     const response=await fetch('/orders/summary',{headers:{'X-Workbench':'1','X-User':username},cache:'no-store'})
     return (await response.json()).orders
   },users.manage.username)
   const before=await countOrders()
   const receipts=[]
   manager.on('request',req=>{
     if(req.method()==='POST'&&new URL(req.url()).pathname==='/orders/actions')receipts.push({key:req.headers()['idempotency-key'],digest:req.headers()['x-operation-digest'],body:req.postDataJSON()})
   })
   await manager.evaluate(()=>{
     const original=window.fetch.bind(window)
     window.fetch=async(input,init)=>{
       const response=await original(input,init)
       if(input==='/orders/actions'&&response.ok){
         const json=await response.json()
         if(json.replayed===false&&json.oid)window.committedOid=json.oid
         return new Response('{}',{status:200,headers:{'Content-Type':'application/json'}})
       }
       return response
     }
   })
   await id(manager,'trade-create').click()
   await manager.locator('[data-testid=orders][aria-busy=false]').waitFor()
   const oid=await manager.evaluate(()=>window.committedOid)
   check('partial-receipt-held',oid>0&&await id(manager,'trade-retry').isVisible()&&receipts.length===1)
   // A new browser profile has no local receipt. Recover from the hosted slot.
   const ticket=await manager.evaluate(()=>{
     const key=Object.keys(localStorage).find(k=>k.startsWith('review.pending.')&&k.endsWith('.orders'))
     if(!key)return null
     const value=JSON.parse(localStorage.getItem(key))
     localStorage.removeItem(key)
     return value
   })
   assert.deepEqual(ticket,{action:'create',command_id:receipts[0].key,fingerprint:receipts[0].digest})
   await manager.reload({waitUntil:'domcontentloaded'})
   await id(manager,'trade-retry').waitFor()
   check('restart-no-resubmit',receipts.length===1&&await id(manager,'trade-new').isDisabled())
   const replay=manager.waitForResponse(r=>r.url()===url+'/orders/receipt'&&r.request().method()==='GET')
   await id(manager,'trade-retry').click()
   const answer=await replay
   const result=await answer.json()
   await id(manager,'trade-ok').waitFor()
   assert.equal(receipts.length,1)
   assert.equal(receipts[0].key,receipts[0].body.command_id)
   assert.equal(answer.request().headers()['idempotency-key'],receipts[0].key)
   assert.equal(answer.request().headers()['x-operation-digest'],receipts[0].digest)
   assert.equal(result.command_id,receipts[0].key)
   assert.equal(result.fingerprint,receipts[0].digest)
   assert.equal(result.status,'committed')
   assert.equal(result.action,'create')
   assert.equal(result.replayed,true)
   assert.equal(result.oid,oid)
   assert.equal(await countOrders(),before+1)
   check('exactly-one-order',true)
   await manager.goto(url+'/?desk=manage&panel=stations',{waitUntil:'domcontentloaded'})
   const setting=name=>id(manager,'region-'+name)
   await setting('panel').waitFor()
   check('region-default',await setting('zone').inputValue()==='America/Los_Angeles' &&
     await setting('currency').inputValue()==='USD' && await setting('locale').inputValue()==='en-US')
   const examples={
     GB:['GBP','en-GB','Europe/London'],CA:['CAD','en-CA','America/Toronto'],AU:['AUD','en-AU','Australia/Sydney'],
     JP:['JPY','ja-JP','Asia/Tokyo'],SG:['SGD','en-SG','Asia/Singapore'],FR:['EUR','fr-FR','Europe/Paris'],
     DE:['EUR','de-DE','Europe/Berlin'],CN:['CNY','zh-CN','Asia/Shanghai'],RU:['RUB','ru-RU','Europe/Moscow'],
     KR:['KRW','ko-KR','Asia/Seoul'],HK:['HKD','zh-HK','Asia/Hong_Kong'],US:['USD','en-US','America/Los_Angeles']
   }
   for(const [key,[currency,locale,zone]] of Object.entries(examples)){
     await setting('country').selectOption(key)
     check('region-'+key, await setting('currency').inputValue()===currency &&
       await setting('locale').inputValue()===locale && await setting('zone').inputValue()===zone &&
       (await setting('warehouse').inputValue()).length>2 && (await setting('factory').inputValue()).length>2 &&
       (await setting('preview').innerText()).length>5 && (await setting('panel').locator('h2').innerText())==='Regional settings')
   }
   const usCodes=(await setting('platforms').inputValue()).split(/[,\s]+/)
   check('region-marketplaces',['AMAZON','EBAY','WALMART','SAMS_CLUB'].every(c=>usCodes.includes(c)))
   await setting('carriers').fill('UPS, UPS')
   check('region-invalid',await setting('save').isDisabled()&&await setting('invalid').isVisible())
   await setting('country').selectOption('DE')
   await setting('warehouse').fill('Munich Central')
   await setting('save').click()
   await setting('status').waitFor()
   await manager.reload({waitUntil:'domcontentloaded'})
   await setting('panel').waitFor()
   check('region-reload',await setting('warehouse').inputValue()==='Munich Central'&&await setting('zone').inputValue()==='Europe/Berlin')
   await manager.locator('[data-testid=language] [lang=zh-CN]').first().click()
   check('region-zh',(await setting('panel').locator('h2').innerText())==='区域设置'&&await setting('currency').inputValue()==='EUR')
   await manager.locator('[data-testid=language] [lang=en]').first().click()
   await layout(manager,'region')
   await id(manager,'iam-logout').click()
   await id(manager,'iam-login').waitFor()
   await connected(manager,'up')
   check('independent-sign-out',await id(risk,'iam-logout').isVisible()&&!await ai(manager,'frame').count())
   check('same-origin',external.length===0)
   check('no-browser-errors',errors.length===0)
   fs.writeFileSync(path.join(output,'checks.json'),JSON.stringify({notes,simulated:true,provider:'stub'},null,2))
 }catch(e){
   for(const [n,page] of pages.entries()){
     await page.screenshot({path:path.join(output,'failure-'+n+'.png'),mask:[page.locator('input')]}).catch(()=>{})
   }
   throw e
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.message);process.exitCode=1})
