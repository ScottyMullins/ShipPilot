// Run negative controls against disposable in-memory copies only.
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const ts=require('typescript')
const vm=require('node:vm')
function load(name,mutation){
  let code=fs.readFileSync(path.resolve(__dirname,'../console/'+name+'.ts'),'utf8')
  if(mutation){
    assert.ok(code.includes(mutation[0]),'observation point changed')
    code=code.replace(...mutation)
  }
  const compiled=ts.transpileModule(code,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}})
  const output={}
  vm.compileFunction(compiled.outputText,['exports','require'])(output,()=>{throw Error('Unexpected import')})
  return output
}
const item={id:410,net:2500,revision:3,cases:[
  {id:31,kind:'RETURN',net:1500},{id:32,kind:'REFUND',net:null},{id:34,kind:'RETURN',net:0}
]}
const proof={source:'SIM',oid:'410',revision:3,cases:[
  {cid:'31',physical:true},{cid:'32',physical:false},{cid:'34',physical:true}
]}
const expected={action:'submit',command_id:'first',fingerprint:'content A'}
const reply={...expected,status:'committed',replayed:true}
function readRows(rules){
  const {claims,preview}=rules
  const index=claims('SIM',item)
  assert.equal(preview({id:410},item,index.get('32')).back_g,null)
  assert.equal(preview({id:410},item,index.get('31')).back_g,1500)
  assert.equal(preview({id:410},item,index.get('34')).back_g,0)
  assert.equal(preview({id:410},item,undefined).back_g,null)
  assert.equal(preview({id:415,back_g:500,kind:'RETURN'},item,index.get('31')).back_g,null)
}
function checks({matchesReceipt}){
  assert.equal(matchesReceipt(expected,reply,true),true)
  for(const change of [{status:'unknown'},{command_id:'earlier'},{action:'approve'},
                       {fingerprint:'content B'},{replayed:false},{replayed:'true'}]){
    assert.equal(matchesReceipt(expected,{...reply,...change},true),false)
  }
}
test('One row owns every reading',()=>readRows(load('orderCases')))
test('A matching label cannot supply missing identity',()=>{
  const {keyOf,initialCase,matchesDossier}=load('orderCases')
  for(const id of [0,'31',31.2,null,true,Number.MAX_VALUE])assert.equal(keyOf('SIM',id),'')
  assert.notEqual(keyOf('DESK','031'),keyOf('DESK','31'))
  assert.equal(initialCase('SIM',item),'')
  assert.equal(initialCase('SIM',item,32),'32')
  assert.equal(initialCase('SIM',{...item,cases:item.cases.slice(0,1)},32),'')
  assert.equal(initialCase('SIM',{...item,cases:[{...item.cases[0],state:'CANCELLED'}]},31),'')
  assert.ok(matchesDossier('SIM',item,{...proof,cases:[...proof.cases].reverse()}))
  for(const fields of [{source:'DESK'},{oid:'415'},{revision:4},{cases:proof.cases.slice(1)},
     {cases:[proof.cases[0],proof.cases[0],proof.cases[2]]}]){
    assert.equal(matchesDossier('SIM',item,{...proof,...fields}),false)
  }
})
test('Late, unknown and non-replayed replies are never confirmation',()=>checks(load('receiptMatch')))
for(const [label,mutation] of [
 ['sibling weight',['selected&&physical(selected)?selected.net:null','order.cases[0].net']],
 ['zero weight missing',['selected.net:null','selected.net||null:null']]
]){
  test('Detect '+label,()=>{
    const changed=load('orderCases',mutation)
    assert.throws(()=>readRows(changed),assert.AssertionError)
    readRows(load('orderCases'))
  })
}
for(const [label,mutation] of [
 ['unknown as committed',["reply?.status==='committed'","true"]],
 ['ignore changed input',['reply.fingerprint===expected.fingerprint','true']],
 ['ignore old reference',['reply.command_id===expected.command_id','true']]
]){
  test('Detect '+label,()=>{
    const changed=load('receiptMatch',mutation)
    assert.throws(()=>checks(changed),assert.AssertionError)
    checks(load('receiptMatch'))
  })
}
