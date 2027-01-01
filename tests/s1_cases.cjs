// Real isolated account and the built workstation. Only subsequent reads are
// perturbed to model independent changes between two refreshes.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')

async function run(){
 const url=new URL(process.env.TRADE_URL).origin
 assert.equal(new URL(url).hostname,'127.0.0.1')
 const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
 const browser=await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 try{
  const page=await browser.newPage({locale:'en-US',viewport:{width:1360,height:920}})
  const errors=[]
  page.on('pageerror',error=>errors.push(error.message))
  await page.context().addCookies(Object.entries(JSON.parse(process.env.TRADE_SESSION)).map(([name,value])=>({name,value,url})))
  page.setDefaultTimeout(15000)
  const id=name=>page.getByTestId(name)
  const check=(name,ok)=>{assert.ok(ok,name);console.log('PASS',name)}
  const idle=()=>page.locator('[data-testid=orders][aria-busy=false]').waitFor()
  const loaded=()=>page.locator('[data-testid=dossier][aria-busy=false]').waitFor()
  const search=async q=>{
   await id('trade-q').fill(q)
   await id('trade-find').click()
   await idle()
  }
  await page.goto(url+'/?desk=manage&panel=orders')
  await search('MO-00000410')
  const detail=id('trade-case-select'),proof=id('proof-case')
  check('latest-refund',await detail.inputValue()==='32'&&!await id('trade-weight').count())
  await detail.selectOption('31')
  const weight=id('trade-weight')
  check('return-net',(await weight.innerText()).includes('1,500 g'))
  check('accessible-difference',(await weight.getAttribute('aria-label')).includes('MA-00000031 · 2500 g → 1500 g · Δ -1000 g'))
  check('same-preview',(await id('trade-list').innerText()).includes('MA-00000031')&&await id('trade-list').locator('.mini-scale').count()===1)
  await id('order-evidence').click()
  await loaded()
  check('case-retained-in-proof',await proof.inputValue()==='31')
  await proof.selectOption('32')
  check('refund-removes-preview',!await id('trade-list').locator('.mini-scale').count())
  const note=id('proof-note')
  // A tool can replace an unfinished word without a compositionend. A shared
  // first letter does not mean the user wants the original selection back.
  for(const [kind,from,to,expected] of [
   ['replace',0,8,'new line'],['plain',0,8,'new line'],['partial',0,3,'new line'],
   ['all',8,8,'new line'],['delete-all',0,8,''],['backspace',8,8,'OLD NOTE'],
   ['middle',4,4,'OLD NOTE'],['forward',0,0,'OLD NOTE'],['selected',8,8,'OLD NOTE']
  ]){
   await note.fill('OLD NOTE')
   await note.evaluate((f,{kind,from,to})=>{
    f.setSelectionRange(from,to)
    f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
    f.setRangeText('n',from,to,'end')
    f.dispatchEvent(new InputEvent('input',{bubbles:true,data:'n',isComposing:true,inputType:'insertCompositionText'}))
    if(kind==='forward')f.setSelectionRange(0,0)
    if(kind==='selected')f.setSelectionRange(from,from+1)
    if(['all','delete-all','replace','plain','partial'].includes(kind))f.select()
    if(['replace','plain','partial'].includes(kind)){
     f.value='new line'
     f.dispatchEvent(kind==='plain'?new Event('input',{bubbles:true}):
      new InputEvent('input',{bubbles:true,inputType:'insertReplacementText',data:'new line'}))
    }
   },{kind,from,to})
   if(kind==='all')await page.keyboard.type('new line')
   if(kind==='forward')await note.press('Delete')
   if(['backspace','delete-all','middle','selected'].includes(kind))await note.press('Backspace')
   check('interrupted-'+kind,await note.inputValue()===expected)
   if(kind==='plain'){
    check('ambiguous-replacement-guard',await id('proof-submit').isDisabled()&&
      await id('proof-draft-previous').textContent()==='OLD NOTE')
    await id('proof-draft-keep').click()
   }
   check('interrupted-review-'+kind,await note.inputValue()===expected&&await id('proof-submit').isEnabled()===!!expected)
   if(['backspace','middle','forward','selected'].includes(kind)){
    let opened=0
    page.once('dialog',d=>{opened++;return d.dismiss()})
    await id('proof-refresh').click()
    check('interrupted-next-click-'+kind,opened===1&&await note.inputValue()===expected)
   }
  }
  // The first new action belongs to the current selection, including ranges
  // spanning both sides of a provisional word. No compositionend is delivered.
  for(const [kind,from,to,key,expected] of [
   ['home',0,0,'x','xABCD'],['middle-at',2,2,'x','ABxCD'],['partial-range',1,3,'x','AxD'],
   ['forward-at-home',0,0,'Delete','BCD'],['back-word',8,8,'Control+Backspace','ABCD'],
   ['remove-range',1,3,'Delete','AD']
  ]){
   await note.fill('ABCD')
   await note.evaluate((f,[from,to])=>{
    f.setSelectionRange(4,4)
    f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
    f.setRangeText('TEMP',4,4,'end')
    f.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data:'TEMP'}))
    f.setSelectionRange(from,to)
   },[from,to])
   await note.press(key)
   check('selection-after-interruption-'+kind,await note.inputValue()===expected)
  }
  // Deliver no selectionchange between selecting the word and composing.
  for(const [kind,parts,expected] of [
   ['cancel',['TEMP',''],'ABCD'],['cancel-prefix',['B',''],'ABCD'],['escape',['B',''],'ABCD']
  ]){
   await note.fill('ABCD')
   await note.evaluate((f,{kind,parts})=>{
    f.setSelectionRange(4,4)
    f.dispatchEvent(new Event('selectionchange'))
    f.setSelectionRange(1,3)
    f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true,data:'BC'}))
    for(const data of parts){
     if(!data&&kind==='escape')f.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
     f.value='A'+data+'D'
     f.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data}))
    }
    f.dispatchEvent(new CompositionEvent('compositionend',{data:'',bubbles:true}))
   },{kind,parts})
   check('delayed-selection-'+kind,await note.inputValue()===expected)
  }
  // A real Delete key on exactly the same selection still removes it.
  await note.fill('ABCD')
  await note.evaluate(f=>f.setSelectionRange(1,3))
  await note.press('Delete')
  check('explicit-delete-partial-word',await note.inputValue()==='AD')
  // Replace the visible note as an editing tool can, without an input event.
  // A different control changes the same view before the next submit.
  const opinion=id('proof-decision')
  const silent=text=>note.evaluate((el,v)=>{el.value=v},text)
  const repaint=async next=>{
   await opinion.selectOption(next)
   await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
  }
  await note.fill('previous draft')
  await silent('tool revision')
  await repaint('MORE')
  check('tool-edit-survives-opinion',await note.inputValue()==='tool revision')
  check('tool-review-before-submit',await id('proof-submit').isDisabled()&&await id('proof-judge').isDisabled())
  check('tool-alternative-preserved',(await id('proof-draft-previous').innerText()).includes('previous draft'))
  await id('proof-draft-keep').click()
  check('tool-choice-no-submit',await note.inputValue()==='tool revision'&&await id('proof-submit').isEnabled()&&await note.evaluate(e=>e===document.activeElement))
  await silent('second rewrite')
  await repaint('')
  await silent('third rewrite')
  await id('proof-draft-restore').click()
  check('tool-changed-during-review',await note.inputValue()==='third rewrite'&&await id('proof-draft-restore').isVisible())
  await id('proof-draft-restore').click()
  check('tool-restore-prior',await note.inputValue()==='tool revision'&&await note.evaluate(e=>e===document.activeElement))
  await silent('')
  await repaint('MORE')
  check('tool-deletion-can-recover',await note.inputValue()===''&&await id('proof-draft-restore').isVisible())
  await id('proof-draft-restore').click()
  await repaint('')
  check('tool-deletion-restored',await note.inputValue()==='tool revision')
  await note.fill('')
  await silent('from empty')
  await repaint('MORE')
  check('tool-previous-blank',await id('proof-draft-previous').isVisible()&&await id('proof-submit').isDisabled())
  await id('proof-draft-restore').click()
  check('tool-return-empty',(await note.inputValue())===''&&await id('proof-submit').isDisabled())
  await note.fill('case 32 only')
  await silent('silent case 32')
  await repaint('')
  page.once('dialog',d=>d.dismiss())
  await proof.selectOption('31')
  check('tool-cancel-change',await proof.inputValue()==='32'&&await note.inputValue()==='silent case 32'&&await id('proof-draft-keep').isVisible())
  const retired=await id('proof-draft-restore').elementHandle()
  page.once('dialog',d=>d.accept())
  await proof.selectOption('31')
  await retired.evaluate(el=>el.click())
  check('tool-no-transfer',!await id('proof-draft-restore').count()&&await note.inputValue()===''&&await proof.inputValue()==='31')
  await proof.selectOption('32')
  check('tool-no-resurrection',await note.inputValue()===''&&!await id('proof-draft-restore').count())
  const photo=id('proof-image')
  const sample={name:'practice.png',mimeType:'image/png',buffer:Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64')}
  for(const restore of [false,true]){
   await note.fill('previous draft')
   await silent('replacement with attachment')
   await photo.setInputFiles(sample)
   await loaded()
   const action=id(restore?'proof-draft-restore':'proof-draft-keep')
   await action.waitFor()
   check('tool-photo-guard-'+restore,await note.inputValue()==='replacement with attachment'&&
     await id('proof-submit').isDisabled()&&await id('proof-draft-previous').textContent()==='previous draft')
   await action.click()
   check('tool-photo-choice-'+restore,await note.inputValue()===(restore?'previous draft':'replacement with attachment')&&
     await id('proof-submit').isEnabled()&&await photo.evaluate(f=>f.files?.length===1))
   await photo.setInputFiles([])
  }
  await note.fill('')
  await note.focus()
  await note.dispatchEvent('compositionstart',{data:'draft'})
  await note.evaluate(el=>{
   el.value='pending'
   el.dispatchEvent(new InputEvent('input',{isComposing:true,bubbles:true}))
  })
  check('composition-lock',await proof.isDisabled()&&await id('proof-submit').isDisabled())
  await note.dispatchEvent('compositionend',{data:'pending'})
  await note.blur()
  check('composition-ended',await note.inputValue()==='pending'&&await proof.isEnabled())
  await note.focus()
  await note.dispatchEvent('compositionstart',{data:'candidate'})
  await note.evaluate(el=>{
   el.value='unconfirmed'
   el.dispatchEvent(new InputEvent('input',{isComposing:true,bubbles:true}))
  })
  await note.blur()
  check('blur-without-confirmation',await note.inputValue()==='pending'&&await proof.isEnabled())
  page.once('dialog',dialog=>dialog.dismiss())
  await page.locator('[data-panel=overview]').first().click()
  check('panel-change-cancelled',await note.isVisible()&&await note.inputValue()==='pending')
  page.once('dialog',dialog=>dialog.dismiss())
  await id('iam-profile').click()
  check('profile-change-cancelled',await note.isVisible()&&await note.inputValue()==='pending')
  page.once('dialog',dialog=>dialog.dismiss())
  await proof.selectOption('31')
  check('draft-preserved-on-cancel',await proof.inputValue()==='32'&&await note.inputValue()==='pending')
  page.once('dialog',dialog=>dialog.accept())
  await proof.selectOption('31')
  check('confirmed-draft-clear',await proof.inputValue()==='31'&&!await note.inputValue())
  await id('order-info').click()
  check('reverse-retained',await detail.inputValue()==='31')
  let mode='reorder'
  // The repeated case number must also be the one supplied by the listing.
  // A lost hint must never turn into an implicit choice on a one-case order.
  await page.route('**/orders/list?**',async route=>{
   const response=await route.fetch()
   const listing=await response.json()
   if(mode==='same-id'||mode==='no-hint'){
    for(const item of listing.items)if(item.id===415)item.case_id=mode==='same-id'?31:null
   }
   await route.fulfill({response,json:listing})
  })
  await page.route('**/orders/detail?**',async route=>{
   const response=await route.fetch()
   const order=await response.json()
   if(order.id===410){
    if(mode==='reorder')order.cases.reverse()
    if(mode==='delete')order.cases=order.cases.filter(c=>c.id!==31)
    if(mode==='zero')order.cases.find(c=>c.id===31).net=0
    if(mode==='duplicate')order.cases.push(order.cases[0])
    if(mode==='wrong-type')order.cases[0].id='31'
    if(mode==='cancel')order.cases[0].state='CANCELLED'
    if(mode==='unknown')order.cases[0].net=null
    if(mode==='wrong-order')order.id=415
   }
   if(order.id===415&&(mode==='same-id'||mode==='no-hint')){
    order.cases=[{id:31,kind:'REFUND',scenario:'ONLY',state:'OPEN',net:null}]
   }
   await route.fulfill({response,json:order})
  })
  const refresh=async change=>{mode=change;await id('trade-refresh').click();await idle()}
  await refresh('reorder')
  check('reorder-retained',await detail.inputValue()==='31'&&await weight.isVisible())
  await refresh('zero')
  check('actual-zero',(await weight.getAttribute('aria-label')).includes('→ 0 g'))
  await refresh('unknown')
  check('unknown-remains-unknown',!await weight.count()&&!await id('trade-list').locator('.mini-scale').count())
  await refresh('delete')
  check('missing-not-first',await detail.inputValue()===''&&!await weight.count()&&!await id('trade-review').count())
  mode='no-hint'
  await search('415')
  assert.equal(await detail.inputValue(),'')
  await search('410')
  mode='same-id'
  await search('415')
  check('same-case-different-order',await detail.inputValue()==='31'&&!await weight.count()&&await id('trade-code').innerText()==='MO-00000415')
  await search('410')
  check('reopen-uses-server',await detail.inputValue()==='32')
  for(const change of ['duplicate','wrong-type','cancel']){
   mode='reorder'
   await search('MA-00000031')
   check('explicit-search-'+change,await detail.inputValue()==='31')
   await refresh(change)
   check('blocked-'+change,await id('trade-unresolved').isVisible()&&!await weight.count()&&!await id('trade-review').count())
  }
  await refresh('wrong-order')
  check('wrong-order-refused',!await id('trade-detail').count())
  check('no-render-errors',errors.length===0)
 }finally{await browser.close()}
}
run().catch(error=>{console.error(error.message);process.exitCode=1})
