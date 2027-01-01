'use strict'
// The built editor, two synthetic claims on one order, no persisted test writes.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const url=new URL(process.env.TRADE_URL).origin
assert.equal(new URL(url).hostname,'127.0.0.1')
async function main(){
 const chrome=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'
 const browser=await chromium.launch({headless:true,...(fs.existsSync(chrome)?{executablePath:chrome}:{})})
 const failures=[]
 try{
  for(const kind of ['selector','host','stale-input','stale-change','revisit','control','stale-plain',
                     'stale-open-end','stale-open-change','stale-open-blur','stale-selection']){
   const context=await browser.newContext({locale:'en-US',serviceWorkers:'block'})
   try{
    await context.addCookies(Object.entries(JSON.parse(process.env.TRADE_SESSION)).map(([name,value])=>({name,value,url})))
    const page=await context.newPage(),sent=[],errors=[]
    page.setDefaultTimeout(8000)
    page.on('dialog',d=>d.accept())
    page.on('pageerror',e=>errors.push(e.name))
    await page.route('**/*',r=>{
      const req=r.request(),u=new URL(req.url())
      if(u.origin!==url)return r.abort()
      if(req.method()==='POST'&&u.pathname==='/dossier/actions'){
        const {oid,cid,note}=req.postDataJSON()
        sent.push([String(oid),cid,note])
        return r.abort()
      }
      return r.continue()
    })
    const id=k=>page.getByTestId(k),select=id('proof-case'),field=id('proof-note'),save=id('proof-submit')
    const idle=()=>page.locator('[data-testid=orders][aria-busy=false]').waitFor()
    await page.goto(url+'/?desk=manage&panel=orders')
    await idle()
    await id('trade-q').fill('MO-00000410')
    await id('trade-find').click()
    await idle()
    await id('trade-case-select').selectOption('31')
    await id('order-evidence').click()
    await field.waitFor()
    assert.equal(await select.inputValue(),'31')
    const before=await field.elementHandle()
    await field.fill('note of 31 ')
    if(kind==='selector'||kind==='host'){
      const ime=await context.newCDPSession(page)
      await ime.send('Input.imeSetComposition',{text:'ka',selectionStart:2,selectionEnd:2})
      assert.ok(await select.isDisabled()&&await save.isDisabled())
      if(kind==='selector'){
        await select.evaluate(s=>{s.value='32';s.dispatchEvent(new Event('change',{bubbles:true}))})
        assert.equal(await select.inputValue(),'31')
        assert.equal(sent.length,0)
        continue
      }
      // Exercise a parent transition independently of the locked selector.
      // No component state or compiled handlers are replaced. This models a
      // host update, not a demonstrated user route around the selector.
      await page.evaluate(()=>{
        function find(v){
          if(v?.component?.props?.cid==='31'&&v.component.props.source==='SIM'&&v.component.props.order?.id===410&&v.props?.onChoose)return v.component
          if(v?.component)return find(v.component.subTree)
          if(Array.isArray(v?.children))for(const node of v.children){const match=find(node);if(match)return match}
        }
        const editor=find(document.querySelector('#app')._vnode)
        if(!editor)throw Error('editor fixture missing')
        editor.emit('choose','32')
      })
    }else await select.selectOption('32')
    assert.equal(await select.inputValue(),'32')
    assert.ok(!await before.evaluate(f=>f.isConnected))
    const later=kind.startsWith('stale')||kind==='revisit'
    if(later){
      if(kind==='revisit')await select.selectOption('31')
      const open=kind.startsWith('stale-open-'),selected=kind==='stale-selection'
      await field.fill(open?'draft two ':selected?'let it go on':'independent draft')
      const keys=await context.newCDPSession(page)
      const compose=text=>keys.send('Input.imeSetComposition',{text,selectionStart:text.length,selectionEnd:text.length})
      if(open){
        await field.press('End')
        await compose('n')
        await compose('ne')
      }
      if(selected){
        await field.press('End')
        for(let i=0;i<3;i++)await field.press('ArrowLeft')
        for(let i=0;i<2;i++)await field.press('Shift+ArrowLeft')
      }
      await before.evaluate((f,kind)=>{
        if(kind.startsWith('stale-open-')||kind==='stale-selection'){
          const what=kind.split('-').at(-1)
          f.dispatchEvent(what==='end'?new CompositionEvent('compositionend',{bubbles:true,data:'ka'}):
            what==='change'?new Event('change',{bubbles:true}):new FocusEvent('blur'))
          return
        }
        if(kind==='stale-plain'){
          f.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:'a'}))
          return
        }
        f.value='note of 31 ka'
        if(kind==='stale-change'){
          f.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}))
          f.dispatchEvent(new Event('change',{bubbles:true}))
        }else f.dispatchEvent(new InputEvent('input',{bubbles:true,data:'ka',inputType:'insertText'}))
        f.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:'ka'}))
        f.dispatchEvent(new Event('blur'))
      },kind)
      if(open){
        assert.equal(await field.inputValue(),'draft two ne')
        assert.ok(await save.isDisabled()&&await select.isDisabled())
        await save.evaluate(n=>n.click())
        assert.equal(sent.length,0)
        await keys.send('Input.insertText',{text:'new'})
      }
      if(selected){
        await compose('g')
        await compose('')
      }
    }
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
    const shown=await field.inputValue()
    const enabled=await save.isEnabled()
    if(enabled){
      const req=page.waitForRequest(r=>r.method()==='POST'&&new URL(r.url()).pathname==='/dossier/actions',{timeout:3000}).catch(()=>null)
      await save.click()
      await req
      await page.waitForTimeout(50)
    }else await save.evaluate(b=>b.click())
    const expected=kind.startsWith('stale-open-')?'draft two new':kind==='stale-selection'?'let it go on':later?'independent draft':''
    assert.deepEqual([shown,sent,errors],[expected,later?[['410',kind==='revisit'?'31':'32',expected]]:[],[]],kind)
    assert.equal(enabled,later,kind)
   }catch(e){failures.push(kind);console.log('FAIL ED-01',kind,e.message.slice(0,230))}
   finally{await context.close()}
  }
 }finally{await browser.close()}
 assert.deepEqual(failures,[])
 console.log('PASS ED-01 locked selector, host transition, retired fields, return visit and completed control')
}
main().catch(e=>{console.error(e.name);process.exitCode=1})
