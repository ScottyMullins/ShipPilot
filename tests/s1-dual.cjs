'use strict'
const {chromium}=require('playwright'),assert=require('node:assert/strict')
const fs=require('node:fs')
const url=new URL(process.env.TRADE_URL).origin
assert.equal(new URL(url).hostname,'127.0.0.1')
async function run(){
 const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
 const browser=await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 try{
  const c=await browser.newContext({locale:'en-US',serviceWorkers:'block'})
  await c.addCookies(Object.entries(JSON.parse(process.env.TRADE_SESSION)).map(([name,value])=>({name,value,url})))
  const p=await c.newPage(),sent=[],errors=[]
  p.setDefaultTimeout(8000)
  p.on('dialog',d=>d.accept())
  p.on('pageerror',e=>errors.push(e.name))
  await p.route('**/*',route=>{
   const req=route.request(),u=new URL(req.url())
   if(u.origin!==url)return route.abort()
   if(req.method()==='POST'&&u.pathname==='/dossier/actions'){
    const {oid,cid,note,action}=req.postDataJSON()
    sent.push([String(oid),cid,note,action])
    return route.abort()
   }
   return route.continue()
  })
  const id=k=>p.getByTestId(k),f=id('proof-note'),b=p.locator('.capture-task details input'),save=id('proof-submit')
  const idle=()=>p.locator('[data-testid=orders][aria-busy=false]').waitFor()
  const ime=await c.newCDPSession(p)
  const compose=text=>ime.send('Input.imeSetComposition',{text,selectionStart:text.length,selectionEnd:text.length})
  await p.goto(url+'/?desk=shipping&panel=orders')
  await idle()
  await id('trade-q').fill('MO-00000410')
  await id('trade-find').click()
  await idle()
  await id('trade-case-select').selectOption('31')
  await id('order-evidence').click()
  await f.waitFor()
  await p.locator('.capture-task summary').click()
  await b.waitFor()
  assert.ok(await f.isEnabled()&&await b.isEnabled())
  assert.equal(await id('proof-case').inputValue(),'31')
  const check=async(text)=>assert.deepEqual([await f.inputValue(),await b.inputValue(),sent.length],[text,text,0])
  for(const event of ['compositionend','change','blur']){
    await f.fill('ABCD')
    if(event==='compositionend')await f.evaluate(n=>{
      n.setSelectionRange(4,4)
      n.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
      n.setRangeText('ka',4,4,'end')
      n.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,inputType:'insertCompositionText',data:'ka'}))
    })
    await b.focus()
    await b.press('End')
    await compose('n')
    assert.ok(await save.isDisabled())
    await f.evaluate((n,event)=>n.dispatchEvent(event==='compositionend'?new CompositionEvent(event,{data:'ka',bubbles:true}):new Event(event,{bubbles:true})),event)
    assert.ok(await save.isDisabled()&&await id('proof-case').isDisabled())
    assert.equal(await id('proof-draft-previous').count(),0)
    await save.evaluate(n=>n.click())
    assert.equal(sent.length,0)
    await compose('ne')
    await ime.send('Input.insertText',{text:'new'})
    await check('ABCDnew')
  }
  await b.fill('let it go on')
  await b.press('Home')
  for(let i=0;i<7;i++)await b.press('ArrowRight')
  for(let i=0;i<2;i++)await b.press('Shift+ArrowRight')
  await f.evaluate(n=>n.dispatchEvent(new FocusEvent('blur')))
  await compose('g');await compose('')
  await check('let it go on')
  // Editing tools can target the inactive field in the middle of a word.
  // Check both directions and make sure the choice gates both write paths.
  for(const [tool,current] of [[b,f],[f,b]]){
   for(const mode of ['silent','reported','blur','cancel','abandoned']){
    await f.fill('ABCD')
    await current.focus()
    await current.press('End')
    if(mode==='abandoned')await current.evaluate(n=>{
      n.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
      n.setRangeText('n',4,4,'end')
      n.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,data:'n'}))
    })
    else await compose('n')
    await tool.evaluate((n,report)=>{
      n.value='text of a tool'
      if(report)n.dispatchEvent(new Event('input',{bubbles:true}))
    },mode==='reported')
    if(mode==='blur'||mode==='abandoned')await current.blur()
    else if(mode==='cancel')await compose('')
    else await ime.send('Input.insertText',{text:'new'})
    const previous=id('proof-draft-previous')
    await previous.waitFor({timeout:2000})
    assert.equal(await previous.textContent(),'text of a tool')
    const release=p.locator('.capture-task details button.danger')
    assert.ok(await save.isDisabled()&&await release.isDisabled())
    await save.evaluate(n=>n.click())
    await release.evaluate(n=>n.click())
    if(mode==='reported'||mode==='silent')await check('ABCDnew')
    if(mode==='abandoned'||mode==='cancel')await check('ABCD')
    const keep=mode==='reported'
    await id(keep?'proof-draft-keep':'proof-draft-restore').click()
    await check(keep?'ABCDnew':'text of a tool')
   }
  }
  for(const [button,expected] of [['restore','ABCD'],['use-extra','a third text'],['keep','a second textx']]){
    await f.fill('ABCD')
    await b.evaluate(n=>n.value='a second text')
    await save.click()
    assert.equal(await id('proof-draft-previous').textContent(),'ABCD')
    await f.evaluate(n=>n.value='a third text')
    await b.focus()
    await b.press('End')
    await b.press('x')
    assert.equal(await id('proof-draft-previous').textContent(),'ABCD')
    assert.equal(await id('proof-draft-extra').textContent(),'a third text')
    assert.ok(await save.isDisabled())
    await id('proof-draft-'+button).click()
    await check(expected)
  }
  // The opposite input can change without a notification. Typing into
  // either field must preserve that unreported version until a decision.
  for(const [tool,current,restore] of [[b,f,true],[f,b,false]]){
    await f.fill('ABCD')
    await tool.evaluate(n=>n.value='text of a tool')
    await current.focus()
    await current.press('End')
    await current.press('x')
    await current.press('y')
    await check('ABCDxy')
    assert.equal(await id('proof-draft-previous').textContent(),'text of a tool')
    const release=p.locator('.capture-task details button.danger')
    assert.ok(await save.isDisabled()&&await release.isDisabled())
    await save.evaluate(n=>n.click())
    await release.evaluate(n=>n.click())
    assert.equal(sent.length,0)
    await id(restore?'proof-draft-restore':'proof-draft-keep').click()
    await check(restore?'text of a tool':'ABCDxy')
  }
  await save.click()
  await id('proof-close').waitFor()
  assert.deepEqual(sent,[['410','31','ABCDxy','submit']])
  assert.deepEqual(errors,[])
  console.log('PASS dual input ownership, interrupted edits, previous text and one intercepted request')
 }finally{await browser.close()}
}
run().catch(e=>{const line=String(e.stack).match(/s1-dual\.cjs:(\d+)/)?.[1];console.error('AssertionError: dual input at line '+line);process.exitCode=1})
