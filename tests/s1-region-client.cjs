// Exercise the real regional state machine without a browser or a running service.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const ts = require('typescript')
const {shallowRef} = require('vue')
const {test} = require('node:test')
const catalog = require('../config/regions.json')
const principal = shallowRef({name:'operator'})
const ticket = shallowRef(false)
let fetchRegion
const dependencies = {
  vue:require('vue'),
  './identity':{principal,pollingAllowed:()=>!!principal.value},
  './receipts':{receiptChange:shallowRef(0),outstanding:area=>ticket.value===area},
  './session':{request:async route=>{
    assert.equal(route,'/region')
    return await fetchRegion()
  }}
}
const file = path.join(__dirname,'../console/region.ts')
const {outputText} = ts.transpileModule(fs.readFileSync(file,'utf8'), {
  compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}
})
const state = {}
vm.compileFunction(outputText,['require','exports'],{filename:file})(id=>dependencies[id],state)
const zones = catalog.presets.map(p=>p.time_zone)
const currencies = catalog.presets.map(p=>p.currency)
function config(country,revision=0){
  const p = catalog.presets.find(p=>p.country===country)
  return {...catalog,...p,revision,zones,currencies,warehouse:p.warehouses[0],factory:p.factories[0]}
}
const stamp = '2026-07-01T03:00:00Z'
for(const preset of catalog.presets){
  test('Display and round trip in '+preset.country,()=>{
    state.setRegion(config(preset.country))
    const local = state.siteMinute(stamp)
    assert.equal(state.instant(local), Date.parse(stamp))
    assert.equal(state.siteStamp(stamp),new Intl.DateTimeFormat(preset.locale,{
      dateStyle:'short',timeStyle:'medium',timeZone:preset.time_zone
    }).format(new Date(stamp)))
    const fixed = {US:'2026-06-30T20:00',JP:'2026-07-01T12:00',DE:'2026-07-01T05:00'}
    if(fixed[preset.country])assert.equal(local,fixed[preset.country])
  })
}

test('Reject a nonexistent or repeated minute and invalid wall dates',()=>{
  state.setRegion(config('US'))
  for(const local of ['2026-03-08T02:30','2026-11-01T01:30','2026-02-29T01:00','2024-04-31T12:00','2024-12-31T24:00']){
    assert.ok(Number.isNaN(state.instant(local)),local)
  }
  for(const local of ['2024-02-29T23:59','2025-01-01T00:00','2026-03-08T01:59','2026-03-08T03:00','2026-11-01T02:00']){
    assert.equal(state.siteMinute(state.instant(local)),local)
  }
})

test('Keep hidden amounts, zero, fractional historic amounts and currencies distinct',()=>{
  state.setRegion(config('US'))
  assert.match(state.price(0,'USD'),/USD\s+0\.00/)
  assert.equal(state.price(100),'')
  for(const code of [undefined,null,'',' ','usd','ZZZ','US$','USD ',['USD'],false]){
    assert.equal(state.price(100,code),'')
  }
  for(const cents of [undefined,null,true,false,'','0',1.5,NaN,Infinity,Number.MAX_SAFE_INTEGER+1]){
    assert.equal(state.price(cents,'USD'),'')
  }
  assert.match(state.price(-1,'USD'),/-USD\s+0\.01$/)
  assert.match(state.price(Number.MAX_SAFE_INTEGER,'USD'),/USD\s+90,071,992,547,409\.91$/)
  assert.match(state.price(Number.MIN_SAFE_INTEGER,'USD'),/-USD\s+90,071,992,547,409\.91$/)
  assert.match(state.price(Number.MAX_SAFE_INTEGER-1,'USD','de-DE'),/90\.071\.992\.547\.409,90\s+USD$/)
  assert.equal(state.region.value.locale,'en-US')
  for(const code of ['JPY','KRW']){
    assert.match(state.price(0,code),new RegExp(code+'\\s+0$'))
    assert.match(state.price(100,code),new RegExp(code+'\\s+1$'))
    assert.match(state.price(101,code),new RegExp(code+'\\s+1\\.01$'))
    assert.match(state.price(Number.MAX_SAFE_INTEGER,code),/90,071,992,547,409\.91$/)
    assert.ok(!state.wholeUnits('USD')&&state.wholeUnits(code))
  }
  for(const country of ['DE','FR']){
    state.setRegion(config(country))
    assert.match(state.price(199,'USD'),/1,99\s+USD/)
    assert.match(state.price(1,'EUR'),/0,01\s+EUR/)
  }
})

test('Keep the reviewed version until both receipts and changes are confirmed',async()=>{
  state.setRegion(config('US'))
  let latest = config('DE',1)
  fetchRegion = async()=>latest
  state.regionBlocked.value=true
  await state.refreshRegion()
  await state.acceptRegion()
  assert.equal(state.region.value.country,'US')
  assert.equal(state.pendingRegion.value.country,'DE')
  state.regionBlocked.value=false
  for(const area of ['region','orders','dossier']){
    ticket.value=area
    await state.acceptRegion()
    assert.equal(state.region.value.country,'US')
  }
  ticket.value=false
  latest=config('JP',2)
  await state.acceptRegion()
  assert.equal(state.region.value.country,'US')
  assert.equal(state.pendingRegion.value.country,'JP')
  await state.acceptRegion()
  assert.equal(state.region.value.country,'JP')
  assert.equal(state.pendingRegion.value,undefined)

  // An approval attempted during an unresolved action cannot carry over to
  // either the new proposal or a delayed copy of the one first reviewed.
  state.setRegion(config('US',1))
  latest=config('DE',2)
  await state.refreshRegion()
  ticket.value='dossier'
  await state.acceptRegion()
  assert.equal(state.region.value.revision,1)
  latest=config('JP',3)
  await state.refreshRegion()
  assert.equal(state.pendingRegion.value.revision,3)
  ticket.value=false
  latest=config('DE',2)
  await state.refreshRegion()
  assert.equal(state.region.value.revision,1)
  assert.equal(state.pendingRegion.value.revision,3)
  state.setRegion(config('JP',2))

  // A delayed replica cannot roll back either the live region or an open review.
  latest=config('DE',1)
  await state.refreshRegion()
  assert.equal(state.pendingRegion.value,undefined)
  assert.equal(state.region.value.revision,2)
  latest=config('FR',4)
  await state.refreshRegion()
  const proposed=state.pendingRegion.value
  assert.equal(proposed.revision,4)
  for(const revision of [3,2,1]){
    latest=config('DE',revision)
    await state.refreshRegion()
    assert.equal(state.pendingRegion.value,proposed)
    await state.acceptRegion()
    assert.equal(state.region.value.revision,2)
    assert.equal(state.pendingRegion.value,proposed)
  }
  latest=config('FR',4)
  await state.refreshRegion()
  await state.acceptRegion()
  assert.equal(state.region.value.revision,4)
  assert.equal(state.pendingRegion.value,undefined)
})

test('Disconnection, unsupported time zone and sign-out do not apply a late reply',async()=>{
  state.setRegion(config('US'))
  fetchRegion=async()=>{throw Error('offline')}
  await state.refreshRegion()
  assert.equal(state.reviewProblem.value,'offline')
  const unsupported='Test/NotAvailable'
  fetchRegion=async()=>({...config('DE',1),time_zone:unsupported,zones:[...zones,unsupported]})
  await state.refreshRegion()
  assert.equal(state.reviewProblem.value,'zone')
  assert.equal(state.region.value.country,'US')
  let finish, calls=0
  fetchRegion=()=>new Promise(resolve=>{calls++;finish=resolve})
  const before=state.refreshRegion(), duplicate=state.refreshRegion()
  assert.equal(calls,1)
  principal.value=undefined
  state.setRegion()
  finish(config('DE',1))
  await Promise.all([before,duplicate])
  assert.equal(state.pendingRegion.value,undefined)
  assert.equal(state.region.value.warehouse,'')
  assert.equal(state.reviewProblem.value,'')
})
