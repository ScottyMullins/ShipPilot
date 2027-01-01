// Exercise the real receipt client with simulated tabs, storage and transport.
const assert=require('node:assert/strict')
const {test}=require('node:test')
const {webcrypto}=require('node:crypto')
const fs=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const ts=require('typescript')
const vue=require('vue')

function load(name,imports={},globals={}){
  const file=path.join(__dirname,'../console/'+name+'.ts')
  const {outputText}=ts.transpileModule(fs.readFileSync(file,'utf8'),{
    compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}
  })
  const api={}
  vm.compileFunction(outputText,['require','exports',...Object.keys(globals)],{filename:file})(
    id=>imports[id],api,...Object.values(globals))
  return api
}
const matcher=load('receiptMatch')
const {matchesReceipt}=matcher
const ticket={command_id:'11111111-1111-4111-8111-111111111111',action:'submit',fingerprint:'a'.repeat(64)}
const replay={...ticket,status:'committed',replayed:true}

test('Matching blank fields do not identify a command',()=>{
  assert.equal(matchesReceipt({},{status:'committed',replayed:true},true),false)
  for(const key of Object.keys(ticket)){
    for(const value of [undefined,null,'',' \t ',false,1,[]]){
      assert.equal(matchesReceipt({...ticket,[key]:value},{...replay,[key]:value},true),false,key)
    }
  }
})

test('Missing ticket or response returns false',()=>{
  for(const value of [null,undefined]){
    assert.equal(matchesReceipt(value,replay,true),false)
    assert.equal(matchesReceipt(ticket,value,true),false)
  }
})

test('A direct submission and a replay require an explicit mode',()=>{
  const first={...replay,replayed:false}
  assert.ok(matchesReceipt(ticket,first,false))
  assert.ok(matchesReceipt(ticket,replay,false))
  assert.ok(matchesReceipt(ticket,replay,true))
  assert.equal(matchesReceipt(ticket,first,true),false)
  assert.equal(matchesReceipt(ticket,first),false)
  for(const mode of [null,undefined,0,1,'','false',{}]){
    assert.equal(matchesReceipt(ticket,first,mode),false)
    assert.equal(matchesReceipt(ticket,replay,mode),false)
  }
})

const input={action:'submit',command_id:ticket.command_id,source:'SIM',oid:'410',cid:'31',
  version:3,revision:7,region_revision:0,note:'first note',image:''}
function tabs(){
  const shared=new Map(),calls=[]
  const localStorage={
    getItem:key=>shared.get(key)??null,
    setItem:(key,value)=>shared.set(key,value),
    removeItem:key=>shared.delete(key)
  }
  const network={calls,shared}
  async function request(path,headers,body){
    calls.push({path,headers,body})
    if(body!==undefined)throw Error('LOST_RESPONSE')
    return network.reply
  }
  network.open=async()=>{
    const principal=vue.shallowRef({tenant:'T',shop:'S',warehouse:'W',username:'test'})
    const api=load('receipts',{
      vue,'./session':{request},'./receiptMatch':matcher,
      './identity':{principal,pollingAllowed:()=>!!principal.value,snapshotSignal:()=>new AbortController().signal}
    },{window:{addEventListener(){}},localStorage,crypto:webcrypto,navigator:{locks:{request:(_,fn)=>fn()}}})
    await api.primeReceipts()
    return api
  }
  return network
}

test('Another tab can clear the shared pointer without losing the original read-only check',async()=>{
  const network=tabs(),first=await network.open(),second=await network.open()
  await assert.rejects(first.saveOnce('dossier',input),/LOST_RESPONSE/)
  const original=first.outstanding('dossier')
  assert.deepEqual(Object.keys(original).sort(),['action','command_id','fingerprint'])
  const receipt={...original,status:'committed',replayed:true,version:4,source:'SIM',oid:'410',cid:'31'}
  network.reply=receipt
  await second.checkReceipt('dossier')
  assert.equal(first.outstanding('dossier'),undefined)
  const draft={...input}
  const checking=first.checkOriginalProof(draft)
  draft.note='later edit'
  assert.deepEqual(await checking,receipt)

  const next={...input,command_id:'22222222-2222-4222-8222-222222222222',version:4,note:'second note'}
  await assert.rejects(second.saveOnce('dossier',next),/LOST_RESPONSE/)
  const newer=second.outstanding('dossier')
  for(const change of [newer,{replayed:false},{status:'unconfirmed'},{action:'judge'},{version:5},
    {source:'DESK'},{oid:'411'},{cid:'32'},{fingerprint:'b'.repeat(64)}]){
    network.reply={...receipt,...change}
    await assert.rejects(first.checkOriginalProof(input),/RECEIPT_UNKNOWN/)
    assert.deepEqual(second.outstanding('dossier'),newer)
  }
  network.reply=receipt
  assert.deepEqual(await first.checkOriginalProof(input),receipt)
  assert.deepEqual(second.outstanding('dossier'),newer)
  const writes=network.calls.filter(c=>c.body!==undefined)
  assert.deepEqual(writes.map(c=>c.body),[input,next])
  for(const read of network.calls.filter(c=>c.body===undefined)){
    assert.equal(read.path,'/dossier/receipt')
    assert.deepEqual(read.headers,writes[0].headers)
  }
})

test('An incomplete original proof cannot fall back to the newest ticket',async()=>{
  const network=tabs(),tab=await network.open()
  await assert.rejects(tab.saveOnce('dossier',input),/LOST_RESPONSE/)
  const original=tab.outstanding('dossier')
  for(const key of ['action','command_id','oid','cid','version','source']){
    const proof={...input}
    delete proof[key]
    await assert.rejects(tab.checkOriginalProof(proof),/RECEIPT_UNKNOWN/)
  }
  assert.equal(network.calls.length,1)
  assert.deepEqual(tab.outstanding('dossier'),original)
})

test('A malformed shared ticket cannot be coerced into a lookup',async()=>{
  const network=tabs(),tab=await network.open()
  await assert.rejects(tab.saveOnce('dossier',input),/LOST_RESPONSE/)
  const [key]=network.shared.keys()
  for(const change of [{action:undefined},{action:null},{action:['submit']},
    {fingerprint:[ticket.fingerprint]},{command_id:[ticket.command_id]}]){
    network.shared.set(key,JSON.stringify({...ticket,...change}))
    await assert.rejects(tab.checkReceipt('dossier'),/RECEIPT_LOCAL/)
  }
  assert.equal(network.calls.length,1)
})
