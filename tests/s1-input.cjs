const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')

// Only report static source locations. Assertion details can include note text,
// commands and other data which must stay inside the isolated test process.
function checkpoint(error,index=0){
 const lines=[...String(error.stack).matchAll(/s1-input\.cjs:(\d+):\d+/g)].map(m=>m[1]).slice(0,3)
 console.error('AssertionError: input check '+index+' at lines '+lines.join(','))
}

async function run(){
 const url=process.env.TRADE_URL,team=JSON.parse(process.env.TRADE_USERS)
 assert.equal(new URL(url).hostname,'127.0.0.1')
 const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
 const browser=await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 try{
 const context=await browser.newContext({viewport:{width:1360,height:900},locale:'en-US',timezoneId:'Pacific/Auckland'})
 const page=await context.newPage()
 const id=n=>page.getByTestId(n)
 const idle=()=>page.locator('[data-testid=orders][aria-busy=false]').waitFor()
 const errors=[],calls=[]
 page.on('pageerror',e=>errors.push(e.name))
 let probeLeave=false,declineClosure=false
 page.on('dialog',d=>(probeLeave&&d.type()==='beforeunload'||declineClosure&&d.type()==='confirm')?d.dismiss():d.accept())
 const guarded=()=>page.evaluate(()=>{
   const event=new Event('beforeunload',{cancelable:true})
   window.dispatchEvent(event)
   return event.defaultPrevented
 })
 async function stayOnPage(){
   probeLeave=true
   try{
     const [dialog]=await Promise.all([
       page.waitForEvent('dialog',{timeout:5000}),
       page.evaluate(()=>{window.location.reload()})
     ])
     assert.equal(dialog.type(),'beforeunload')
   }finally{probeLeave=false}
 }
 page.setDefaultTimeout(30000)
 const target=url+'/?desk=service&panel=orders'
 async function login(role='service'){
   const user=team[role]
   await page.goto(url+'/?desk='+role+'&panel=orders')
   await id('iam-username').fill(user.username)
   await id('iam-password').fill(user.password)
   await id('iam-submit').click()
   await idle()
 }
 async function logout(){
   await id('iam-logout').click()
   await id('iam-login').waitFor()
 }
 let drop='after',saved,receiptFault,guarding=false
 await page.route('**/*',async route=>{
   const req=route.request(),path=new URL(req.url()).pathname
   if(new URL(req.url()).origin!==url)return route.abort()
   if(!/^\/(dossier|orders)\/(actions|receipt)$/.test(path))return route.continue()
   const key=req.headers()['idempotency-key']
   calls.push({path,method:req.method(),key})
   if(guarding&&req.method()==='POST')return route.abort('failed')
   if(req.method()==='GET'){
     if(!receiptFault||path!=='/dossier/receipt')return route.continue()
     const result=await route.fetch()
     const actual=await result.json()
     if(result.status()!==200||actual.command_id!==key||actual.replayed!==true)errors.push('invalid readback')
     if(receiptFault==='abort')return route.abort('failed')
     const answer=receiptFault==='empty'?null:receiptFault==='foreign'?{...actual,command_id:first}:{...actual,replayed:false}
     return route.fulfill({response:result,body:JSON.stringify(answer),contentType:'application/json'})
   }
   if(drop==='before')return route.abort()
   saved=req.postDataJSON()
   const answer=await route.fetch()
   if(answer.status()!==200){errors.push('write '+answer.status());return route.fulfill({response:answer})}
   await route.abort('failed')
 })
 await login()
 await id('trade-new').click()
 await id('trade-create').evaluate(el=>{el.click();el.click()})
 await id('trade-retry').waitFor()
 assert.equal(calls.length,1)
 assert.equal(await id('trade-ok').count(),0)
 const first=calls[0].key
 assert.equal(first,saved.command_id)
 await logout()
 await login('manage')
 assert.equal(await id('trade-retry').count(),0)
 await logout()
 await login()
 await id('trade-retry').waitFor()
 await page.goto(target)
 await id('trade-retry').click()
 await id('trade-ok').waitFor()
 await idle()
 assert.deepEqual(calls.slice(1),[{path:'/orders/receipt',method:'GET',key:first}])
 console.log('PASS checkout, lost confirmation, account switch, reload and read-only reconciliation')
 await id('trade-q').fill('MA-00000001')
 await id('trade-find').click()
 await idle()
 await id('order-evidence').click()
 const field=id('proof-note'),save=id('proof-submit')
 await field.waitFor()
 const cdp=await page.context().newCDPSession(page)
 const compose=text=>cdp.send('Input.imeSetComposition',{text,selectionStart:text.length,selectionEnd:text.length})
 const commit=text=>cdp.send('Input.insertText',{text})
 // Send the first candidate after the range has actually been set. A fixed
 // sleep can deliver the command before Playwright even resolves the field.
 async function busyRange(a,b,direction,first){
   const selected=page.waitForEvent('console',{predicate:m=>m.text()==='range-selected'})
   const busy=field.evaluate((f,[a,b,direction])=>{
     f.setSelectionRange(a,b,direction)
     console.debug('range-selected')
     const end=performance.now()+250
     while(performance.now()<end){}
   },[a,b,direction])
   await Promise.all([busy,selected.then(()=>compose(first))])
 }
 const same=await field.elementHandle()
 // An open first word has no committed draft yet. The page must still
 // ask before leaving. Check cancellation separately from a real reload.
 await field.fill('')
 await field.click()
 assert.equal(await guarded(),false,'clean editor blocked navigation')
 await compose('TEMP')
 assert.equal(await guarded(),true,'uncommitted first word lost on page exit')
 await compose('')
 assert.equal(await guarded(),false,'cancelled word still blocked navigation')
 await field.evaluate(f=>{f.value='tool draft before reload'})
 await stayOnPage()
 assert.equal(await field.inputValue(),'tool draft before reload')
 assert.equal(calls.length,2)
 console.log('PASS page exit while composing, after cancel and after a silent edit')
 // Queue input before a busy renderer can report the selection. Cancelling
 // the candidate must not delete the selected portion of the original note.
 for(const [from,to] of [[1,3],[0,4]]){
   await field.fill('ABCD')
   await busyRange(from,to,'backward','ABCD'.slice(from,to))
   await compose('')
   assert.equal(await field.inputValue(),'ABCD','cancelled composition lost the selection')
   assert.equal(calls.length,2)
 }
 console.log('PASS busy partial and whole selection cancellation')
 // A pointer already down when composition ends cannot authorize a write.
 await field.fill('safe')
 await field.press('End')
 await compose('TEMP')
 assert.ok(await save.isDisabled())
 await save.scrollIntoViewIfNeeded()
 const box=await save.boundingBox()
 await page.mouse.click(box.x+box.width/2,box.y+box.height/2)
 await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
 assert.ok(await field.isEnabled()&&calls.length===2,'composition-ending press dispatched')
 await compose('')
 guarding=true
 for (const filler of ['\u3164','\u2800','\u0301','\u200b','\u115f','\uffa0','\ufe0f']){
   await field.fill(filler.repeat(4))
   assert.ok(await save.isDisabled(),'an invisible proof note was allowed')
 }
 await field.fill('ready')
 await field.evaluate(f=>{f.value='replacement by an editing tool'})
 await save.click()
 assert.equal(calls.length,2,'an unseen draft was submitted')
 assert.equal(await field.inputValue(),'replacement by an editing tool')
 await field.fill('start')
 await field.press('End')
 await compose('TEMP')
 await field.evaluate(f=>{f.value='replacement';f.dispatchEvent(new Event('input',{bubbles:true}))})
 await page.keyboard.type(' plus')
 assert.equal(await field.inputValue(),'replacement plus')
 assert.ok(await save.isEnabled(),'a missing composition end still blocks the proof field')
 assert.equal(calls.length,2)
 await field.fill('start')
 await field.press('End')
 await compose('TEMP')
 await field.evaluate(f=>{f.value='silent rewrite'})
 await page.keyboard.type(' and more')
 assert.equal(await field.inputValue(),'silent rewrite and more')
 assert.ok(await save.isEnabled())
 await field.fill('start')
 await field.press('End')
 await compose('TEMP')
 await field.evaluate(f=>{
   f.value+='X'
   f.dispatchEvent(new InputEvent('input',{inputType:'insertText',data:'X',bubbles:true}))
 })
 assert.equal(await field.inputValue(),'startX')
 assert.ok(await save.isEnabled())
 // A different note or an edit followed by undo invalidates the entire gesture.
 for(const undo of [false,true]){
   await field.fill('original')
   await save.scrollIntoViewIfNeeded()
   const r=await save.boundingBox()
   await page.mouse.move(r.x+r.width/2,r.y+r.height/2)
   await page.mouse.down()
   await field.focus()
   await field.press('End')
   await page.keyboard.type('x')
   if(undo)await page.keyboard.press('Backspace')
   await page.mouse.up()
   await page.waitForTimeout(100)
   assert.equal(calls.length,2,'an old gesture submitted an edited note')
   assert.match(await page.locator('.press-feedback').innerText(),/note|说明/i)
   assert.equal(await field.inputValue(),undo?'original':'originalx')
 }
 for(const n of [3,4,240,241]){
   await field.fill('  '+'a'.repeat(n-1)+'🚚'+'  ')
   assert.equal(await save.isEnabled(),n>=4&&n<=240)
 }
 await field.fill('Review ')
 for(const [preedit,result] of [[['n','ni','nihao'],'你好'],[['ni','nihon'],'日本'],[['ㅎ','한','한그'],'한글']]){
   for(const value of preedit){
     await compose(value)
     assert.ok(await save.isDisabled())
     assert.ok(await same.evaluate(e=>e.isConnected&&e===document.activeElement))
   }
   await commit(result)
 }
 const prefix='Review 你好日本한글'
 assert.equal(await field.inputValue(),prefix)
 await compose('unfinished')
 await page.keyboard.press('Enter')
 await compose('')
 await field.blur()
 await field.focus()
 assert.equal(await field.inputValue(),prefix)
 assert.equal(calls.length,2)
 console.log('PASS IME-01, IME-02')
 await field.fill('review ABC done')
 await field.evaluate(el=>el.setSelectionRange(7,10,'backward'))
 assert.equal(await field.evaluate(el=>el.selectionDirection),'backward')
 await commit('XYZ')
 assert.equal(await field.inputValue(),'review XYZ done')
 await page.keyboard.press('Control+z')
 assert.equal(await field.inputValue(),'review ABC done')
 await page.keyboard.press('Control+y')
 assert.equal(await field.inputValue(),'review XYZ done')
 for(const n of [239,240,241,499,500,501]){
   const text='a'.repeat(n-1)+'🚚'
   await field.fill(text)
   assert.equal(await field.inputValue(),text)
   assert.equal(await save.isEnabled(),n<=240)
 }
 console.log('PASS IME-03, IME-04')
 await field.fill(prefix)
 await field.press('End')
 await compose(' cafe')
 await commit(' café')
 const text=prefix+' café'
 assert.equal(await field.inputValue(),text)
 assert.equal(calls.length,2,'unexpected proof request before explicit submission')
 guarding=false
 await save.evaluate(el=>{el.click();el.click()})
 await id('proof-check').waitFor()
 assert.equal(saved.note,text)
 assert.equal(calls.length,3)
 const original=saved.command_id
 const raw=await page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith('review.pending.')))
 assert.equal(raw.length,1)
 assert.ok(!JSON.stringify(raw).includes(text))
 await id('proof-check').focus()
 await stayOnPage()
 assert.equal(await id('proof-check').count(),1)
 assert.deepEqual(await page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith('review.pending.'))),raw)
 assert.equal(calls.length,3)
 console.log('PASS reload cancelled with the same unconfirmed reference')
 assert.ok(await field.isDisabled())
 // Exercise the real read path but drop or change the reply seen by this tab.
 // The enclosing database test requires exactly one stored note after all retries.
 for(const fault of ['empty','foreign','unverified','abort']){
   receiptFault=fault
   const previous=calls.length
   await id('proof-check').click()
   await id('proof-check').waitFor()
   assert.deepEqual(calls.slice(previous),[{path:'/dossier/receipt',method:'GET',key:original}])
   assert.ok(await field.isDisabled()&&await save.isDisabled())
   assert.equal(await field.inputValue(),text)
   assert.match(await id('proof-check').locator('..').innerText(),/unconfirmed|待确认/i)
 }
 receiptFault=undefined
 console.log('PASS unconfirmed checks remain read-only and retryable')
 // Another tab resolves the shared ticket first. The originating page must
 // still be able to verify its own frozen intent without recreating a write.
 const other=await page.context().newPage()
 await other.goto(target)
 await other.getByTestId('trade-retry').click()
 await other.getByTestId('trade-ok').waitFor()
 await other.close()
 assert.equal(await page.evaluate(()=>Object.keys(localStorage).some(k=>k.startsWith('review.pending.'))),false)
 await id('proof-check').click()
 await page.locator('[data-testid=dossier][aria-busy=false]').waitFor()
 assert.equal(await id('proof-check').count(),0)
 assert.equal(await field.inputValue(),'')
 assert.deepEqual(calls.slice(3),Array(5).fill({path:'/dossier/receipt',method:'GET',key:original}))
 // Another tab closes a missing request, then opens a new one. Our editor
 // must keep both drafts and retire only its own original request.
 drop='before'
 const lostDraft='Inspect this draft after closure'
 await field.fill(lostDraft)
 await save.click()
 await id('proof-close').waitFor()
 const missed=calls.at(-1)
 assert.equal(missed.path,'/dossier/actions')
 assert.equal(missed.method,'POST')
 const closer=await context.newPage()
 closer.on('dialog',d=>d.accept())
 await closer.goto(target)
 await closer.getByTestId('trade-close').click()
 await closer.getByTestId('trade-ok').waitFor()
 const tickets=()=>page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith('review.pending.')))
 assert.deepEqual(await tickets(),[])
 await closer.route('**/dossier/actions',route=>route.abort())
 await closer.getByTestId('trade-q').fill('MA-00000001')
 await closer.getByTestId('trade-find').click()
 await closer.locator('[data-testid=orders][aria-busy=false]').waitFor()
 await closer.getByTestId('order-evidence').click()
 await closer.getByTestId('proof-note').fill('A distinct later draft')
 await closer.getByTestId('proof-submit').click()
 await closer.getByTestId('proof-close').waitFor()
 const later=await tickets()
 assert.equal(later.length,1)
 assert.notEqual(JSON.parse(later[0][1]).command_id,missed.key)
 await id('proof-close').click()
 await page.locator('[data-testid=dossier][aria-busy=false]').waitFor()
 assert.equal(await id('proof-check').count(),0,'original editor stuck after closure in another tab')
 assert.equal(await field.inputValue(),lostDraft)
 assert.ok(await field.isEnabled()&&await save.isDisabled())
 assert.deepEqual(await tickets(),later)
 assert.deepEqual(calls.at(-1),{path:'/dossier/receipt',method:'GET',key:missed.key})
 await closer.getByTestId('proof-close').click()
 await closer.getByTestId('proof-close').waitFor({state:'hidden'})
 await page.waitForFunction(()=>document.querySelector('[data-testid=proof-submit]')?.disabled===false)
 assert.deepEqual(await tickets(),[])
 assert.equal(await field.inputValue(),lostDraft)
 await closer.close()
 console.log('PASS closing an earlier proof keeps both drafts and never retires a newer ticket')
 // Observe the request before the simulated delivery failure, then close
 // only that missing request and check the editable note again.
 async function checkProofWrite(mode,expected){
   const displayed=await field.inputValue()
   assert.equal(displayed,expected,mode)
   const start=calls.length
   const request=page.waitForRequest(r=>r.method()==='POST'&&r.url()===url+'/dossier/actions')
   await save.click()
   const posted=(await request).postDataJSON()
   await id('proof-close').waitFor()
   assert.deepEqual([displayed,posted.note,calls.length-start],[expected,expected,1],mode)
   assert.deepEqual([posted.oid,posted.cid,posted.action],[saved.oid,saved.cid,'submit'],mode)
   const closed=page.waitForResponse(r=>r.url()===url+'/dossier/close-missing')
   await id('proof-close').click()
   assert.deepEqual((await (await closed).json()).command_id,posted.command_id)
   await page.locator('[data-testid=dossier][aria-busy=false]').waitFor()
   assert.equal(await id('proof-close').count(),0)
   assert.equal(await field.inputValue(),expected)
   assert.deepEqual(await tickets(),[])
 }
 // Ctrl+A before a second IME session must replace the selection made
 // now, not insert at the position of an earlier unfinished word.
 for(const [mode,expected] of [['all','replacement'],['tool','replacement'],['middle','AreplacementD'],
                                ['cancel','ABCD'],['tool-cancel','EARLIER']]){
   await field.fill('ABCD')
   await field.press('End')
   if(mode.startsWith('tool')){
     await compose('TEMP')
     await field.evaluate(f=>{f.value='EARLIER'})
   }else await field.evaluate((f,mode)=>{
     const at=mode==='middle'?2:4
     f.setSelectionRange(at,at)
     f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
     f.setRangeText('TEMP',at,at,'end')
     f.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data:'TEMP'}))
   },mode)
   if(mode==='middle')await field.evaluate(f=>f.setSelectionRange(1,7,'backward'))
   else await field.press('Control+a')
   await compose('rep')
   if(mode.endsWith('cancel'))await compose('')
   else await commit('replacement')
   await checkProofWrite(mode,expected)
 }
 console.log('PASS a second composition preserves the new range and exact outbound note')
 // The reports "g", "" can represent either a cancelled replacement of
 // a selected "go" or deletion from a caret. Only the latter removes it.
 const originalLine='let it go on'
 for(const mode of ['backward','forward','accepted','caret','busy','lost-end']){
   await field.fill(originalLine)
   await field.press('End')
   if(mode==='busy'){
     await field.fill('ABCD')
     await busyRange(0,4,'backward','A')
     await compose('AB')
     await compose('A')
     await compose('')
     await checkProofWrite(mode,'ABCD')
     continue
   }
   if(mode==='caret'){
     // A known caret is different from an unreported replacement selection.
     for(let i=0;i<3;i++)await field.press('ArrowLeft')
     assert.deepEqual(await field.evaluate(f=>[f.selectionStart,f.selectionEnd]),[9,9])
   }else await field.evaluate((f,pos)=>f.setSelectionRange(pos,pos),mode==='forward'?7:9)
   if(mode==='lost-end'){
     await field.evaluate(f=>{
       f.setSelectionRange(7,9)
       f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
       f.setRangeText('TEMP',7,9,'end')
       f.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data:'TEMP'}))
       f.setSelectionRange(7,11,'backward')
       f.dispatchEvent(new Event('select',{bubbles:true}))
     })
     await compose('g')
   }else if(mode==='caret'){
     await cdp.send('Input.imeSetComposition',{text:'g',selectionStart:1,selectionEnd:1,replacementStart:7,replacementEnd:9})
   }else{
     const key=mode==='forward'?'Shift+ArrowRight':'Shift+ArrowLeft'
     await field.press(key)
     await field.press(key)
     assert.deepEqual(await field.evaluate(f=>[f.selectionStart,f.selectionEnd]),[7,9])
     await compose('g')
   }
   if(mode==='accepted')await commit('stay')
   else await compose('')
   await checkProofWrite(mode,mode==='caret'?'let it  on':mode==='accepted'?'let it stay on':originalLine)
 }
 await field.fill('ok')
 await field.press('Control+a')
 await compose('o')
 await compose('')
 assert.equal(await field.inputValue(),'ok')
 assert.ok(await save.isDisabled())
 console.log('PASS selected short words, caret deletion, busy cancellation and exact outbound notes')
 // A note must agree in the visible field, the submitted body and the
 // recovered editor. Abort only the local synthetic POST, as above.
 const interrupted=()=>page.locator('[data-testid=dossier] [role=alert], [data-testid=proof-interruption]').filter({hasText:/Input was interrupted/}).count()
 const failures=[]
 let editIndex=0
 async function verifyEdit(label,body){
   editIndex++
   try{await body()}
   catch(e){failures.push(label);checkpoint(e,editIndex)}
 }
 const place=async (text,pos)=>{
   await field.fill(text)
   await field.focus()
   await field.evaluate((f,i)=>{f.setSelectionRange(i,i);f.dispatchEvent(new Event('selectionchange',{bubbles:true}))},pos)
 }
 await verifyEdit('busy keyboard selection',async()=>{
   await place(originalLine,9)
   await field.evaluate(f=>{
     f.addEventListener('compositionstart',()=>{
       f.dataset.startedAt=[f.selectionStart,f.selectionEnd].join('-')
     },{capture:true,once:true})
   })
   const busy=page.evaluate(()=>{
     const until=performance.now()+240
     while(performance.now()<until){}
   })
   await page.waitForTimeout(35)
   // Queue the keys before the word, without waiting for a busy page.
   // An early word with no actual selection must fail this control.
   const keys=[]
   for(let i=0;i<2;i++)for(const type of ['rawKeyDown','keyUp']){
     keys.push(cdp.send('Input.dispatchKeyEvent',{type,key:'ArrowLeft',code:'ArrowLeft',
       windowsVirtualKeyCode:37,nativeVirtualKeyCode:37,modifiers:8}))
   }
   await Promise.all([busy,...keys,compose('g')])
   assert.equal(await field.getAttribute('data-started-at'),'7-9')
   await compose('')
   await checkProofWrite('busy keyboard cancellation',originalLine)
 })
 for(const [text,a,b,parts] of [['let it go on',7,9,['g']],['see the box',4,7,['th','t']]]){
   await verifyEdit('ED-02 '+a,async()=>{
     await place(text,b)
     for(let i=a;i<b;i++)await field.press('Shift+ArrowLeft')
     await field.evaluate(f=>{f.blur();f.focus()})
     assert.deepEqual(await field.evaluate(f=>[f.selectionStart,f.selectionEnd]),[a,b])
     for(const s of parts)await compose(s)
     await compose('')
     await checkProofWrite('focus restored',text)
   })
 }
 for(const a of [0,1,2])await verifyEdit('ED-03 '+a,async()=>{
   await place('ABCD',4)
   await busyRange(a,a+2,'none','ABC'[a])
   await compose('')
   await checkProofWrite('delayed partial selection','ABCD')
 })
 for(const kind of ['with-change','without-change','tool','late-end','late-change-end']){
   await verifyEdit('ED-04 '+kind,async()=>{
     await place('ABCD',4)
     await field.evaluate((f,kind)=>{
       f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
       f.setRangeText('TEMP',4,4,'end')
       f.dispatchEvent(new InputEvent('input',{bubbles:true,data:'TEMP',isComposing:true,inputType:'insertCompositionText'}))
       if(kind==='tool')f.value='text of a tool'
       if(kind==='with-change'||kind==='late-change-end')f.dispatchEvent(new Event('change',{bubbles:true}))
       f.dispatchEvent(new FocusEvent('blur'))
       if(kind.startsWith('late'))f.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:'ka'}))
     },kind)
     await page.evaluate(()=>new Promise(resolve=>setTimeout(resolve,0)))
     const expected=kind==='tool'?'text of a tool':kind.startsWith('late')?'ABCDka':'ABCD'
     assert.equal(await field.inputValue(),expected)
     assert.equal(await interrupted(),kind.startsWith('late')?0:1)
     if(kind==='tool'){
       assert.ok(await save.isDisabled())
       assert.equal(await id('proof-draft-previous').textContent(),'ABCD')
       await id('proof-draft-keep').click()
     }
     if(kind==='without-change'){
       await field.press('End')
       await field.press('x')
       assert.equal(await interrupted(),1)
       await page.waitForTimeout(2600)
       await field.press('Backspace')
       assert.equal(await interrupted(),0)
     }
     if(kind==='tool')await page.waitForTimeout(2600)
     await checkProofWrite(kind,expected)
   })
 }
 for(const [word,pos,parts] of [
   ['go',2,['gon','go','g']],['b',1,['b']],['a\u0301',2,['a\u0301']],
   ['\u{1f469}\u200d\u{1f4bb}',5,['\u{1f469}\u200d\u{1f4bb}']],
   ['go',2,['go','g']],['Damaged',7,['Damage','Dama','D']],['Damaged',7,['Damage','Damag','Dam']],
   ['the',2,['te','e']],['go',0,['o']],['cafe\u0301',5,['caf','ca','c']],
   ['g\u{1f44d}\u{1f3fd}',5,['g']]
 ])await verifyEdit('ED-05 '+word+' '+pos+' '+parts.length,async()=>{
   await place('a '+word+' box',pos+2)
   const [first,...rest]=parts
   await cdp.send('Input.imeSetComposition',{text:first,selectionStart:first.length,selectionEnd:first.length,replacementStart:2,replacementEnd:2+word.length})
   for(const s of rest)await compose(s)
   await compose('')
   await checkProofWrite('delete a complete word','a  box')
 })
 await verifyEdit('ED-06 cancel',async()=>{
   await place(originalLine,9)
   await field.press('Shift+ArrowLeft')
   await field.press('Shift+ArrowLeft')
   await compose('x')
   await compose('')
   assert.equal(await interrupted(),0)
   await checkProofWrite('ordinary cancellation',originalLine)
 })
 const unfinished=async leave=>{
   await field.evaluate((f,leave)=>{
     f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
     f.dispatchEvent(new CompositionEvent('compositionupdate',{bubbles:true,data:'TEMP'}))
     f.setRangeText('TEMP',4,4,'end')
     f.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data:'TEMP'}))
     if(leave){f.blur();f.focus()}
   },leave)
   if(leave)await page.waitForFunction(()=>document.querySelector('[data-testid=proof-note]').value==='ABCD')
 }
 for(const [name,from,to,cancel,expected] of [
   ['E3',5,7,false,'text K a tool'],['E4',5,7,true,'text of a tool'],['E5',0,17,false,'K']
 ])await verifyEdit(name,async()=>{
   await place('ABCD',4)
   await unfinished(true)
   await field.evaluate((f,[a,b])=>{f.value=b===17?'ABCDTEMP and more':'text of a tool';f.setSelectionRange(a,b)},[from,to])
   await compose('k')
   if(cancel)await compose('')
   else await commit('K')
   assert.equal(await field.inputValue(),expected)
   if(name==='E5'){
     // One character is valid in the exercise, but too short here.
     assert.ok(await save.isDisabled())
     await field.pressSequentially('eep')
     await checkProofWrite(name,'Keep')
   }else await checkProofWrite(name,expected)
 })
 for(const name of ['E8','E9'])for(const restore of [false,true])await verifyEdit(name+' choice '+restore,async()=>{
   await place('ABCD',4)
   if(name==='E8')await compose('ka')
   else await unfinished(false)
   const start=calls.length
   await field.evaluate(f=>{f.value='text of a tool';f.blur();f.focus()})
   await id('proof-draft-previous').waitFor()
   assert.equal(await field.inputValue(),'text of a tool')
   assert.equal(await id('proof-draft-previous').textContent(),'ABCD')
   assert.ok(await save.isDisabled())
   await save.evaluate(s=>s.click())
   assert.equal(calls.length,start)
   await id(restore?'proof-draft-restore':'proof-draft-keep').click()
   await checkProofWrite(name,restore?'ABCD':'text of a tool')
 })
 assert.deepEqual(failures,[])
 console.log('PASS ED-02 through ED-06, resumed composition, deliberate choices and exact outgoing notes')
 const endProof=calls.length
 await field.fill('Unsaved local text')
 await logout()
 await login('manage')
 assert.ok(!(await page.locator('body').innerText()).includes('Unsaved local text'))
 assert.equal(await page.locator('input').evaluateAll(xs=>xs.some(x=>x.value==='Unsaved local text')),false)
 console.log('PASS IME-05, IME-06 and proof loss')
 drop='before'
 await id('trade-new').click()
 await id('trade-create').click()
 await id('trade-retry').waitFor()
 await id('trade-retry').click()
 await idle()
 await id('trade-retry').waitFor()
 assert.equal(await id('trade-ok').count(),0)
 assert.deepEqual(calls.slice(endProof).map(e=>e.method),['POST','GET'])
 assert.equal(calls[endProof].key,calls[endProof+1].key)
 assert.deepEqual(errors,[])
 console.log('PASS no confirmation before dispatch')
 declineClosure=true
 await id('trade-close').click()
 await idle()
 declineClosure=false
 assert.equal(calls.length,endProof+2)
 assert.ok(await id('trade-new').isDisabled())
 const closure=page.waitForResponse(r=>r.url()===url+'/orders/close-missing')
 await id('trade-close').click()
 const response=await closure
 assert.equal(response.status(),200)
 assert.equal((await response.json()).command_id,calls[endProof].key)
 await idle()
 assert.equal(await id('trade-retry').count(),0)
 assert.ok(await id('trade-new').isEnabled())
 assert.deepEqual(calls.slice(endProof).map(r=>r.method),['POST','GET','GET'])
 assert.deepEqual(errors,[])
 console.log('PASS explicitly retire an unsent order without resubmitting')
 }finally{await browser.close()}
}
run().catch(e=>{checkpoint(e);process.exitCode=1})
