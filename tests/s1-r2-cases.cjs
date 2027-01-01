// Run the workstation's rules directly. No browser, database or network is needed.
const {test}=require('node:test')
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const {resolve}=require('node:path')
const ts=require('typescript')
const source=readFileSync(resolve(__dirname,'../console/orderCases.ts'),'utf8')
const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}})
const rules={}
require('node:vm').compileFunction(compiled.outputText,['exports'])(rules)
const {keyOf,displayId,claims,initialCase,preview,matchesDossier}=rules

const returned={id:31,kind:'RETURN',net:1500,scenario:'SHORT',state:'RECEIVED'}
const refund={id:32,kind:'REFUND',net:null,scenario:'ONLY',state:'OPEN'}
const order={id:410,net:2500,revision:3,cases:[returned,refund]}
const other={id:415,net:800,revision:1,cases:[{...returned,net:0}]}
const proof={source:'SIM',oid:'410',revision:3,cases:[{cid:'31',physical:true},{cid:'32',physical:false}]}

test('A-9 only the current order can supply its selected case',()=>{
  const foreign=claims('SIM',other).get('31')
  for(const wrong of [foreign,{...returned},{...returned,id:99},{...returned,id:'31'}]){
    const row=preview({id:410,case_id:31,kind:'RETURN',back_g:123},order,wrong)
    assert.equal(row.back_g,null)
    assert.equal(row.case_id,undefined)
    assert.equal(row.reason,undefined)
  }
  assert.equal(preview({id:410},order,returned,'DESK').back_g,null)
  assert.equal(preview({id:410},order,returned,'SIM').back_g,1500)
  assert.equal(preview({id:415},other,foreign).back_g,0)
  const desk={id:'0410',cases:[{id:'0031',kind:'RETURN_REFUND',net:0}]}
  assert.equal(preview({id:'0410'},desk,desk.cases[0],'DESK').back_g,0)
  assert.equal(preview({id:'0410'},desk,{...desk.cases[0]},'DESK').back_g,null)
})

test('A-10 list previews keep only named list fields, never unrelated evidence',()=>{
  const row={id:410,case_id:31,kind:'RETURN',reason:'SHORT',stage:'RECEIVED',back_g:1500,
    cents:12345,shop:2,product:'Test',units:2,state:'SIGNED',ordered:'2026-01-01',manual:false,
    evidence:['old'],files:['old'],delta:-1000,delta_g:-1000,private_note:'old',unknown_future_field:true}
  for(const result of [preview(row,order,refund),preview(row,order),preview(row)]){
    for(const key of ['evidence','files','delta','delta_g','private_note','unknown_future_field']){
      assert.equal(Object.hasOwn(result,key),false,key)
    }
    for(const key of ['id','cents','shop','product','units','state','ordered','manual'])assert.equal(result[key],row[key])
  }
  const changed=preview(row,order,refund)
  assert.deepEqual([changed.case_id,changed.kind,changed.reason,changed.stage,changed.back_g],[32,'REFUND','ONLY','OPEN',null])
  assert.equal(row.back_g,1500)
})

test('A-11 unloaded physical returns preserve actual zero for both ID types',()=>{
  for(const [source,id,case_id] of [['SIM',410,31],['DESK','0410','0031']]){
    for(const kind of ['RETURN_REFUND','RETURN','REFUND','REFUND_ONLY']){
      for(const back_g of [0,1500,null,undefined]){
        const row={id,case_id,kind,back_g}
        const expected=kind.startsWith('RETURN')?back_g??null:null
        assert.equal(preview(row).back_g,expected)
        // A case number alone cannot identify its order. A plain row still
        // has its own reading, including zero, until a choice is supplied.
        assert.equal(preview(row,other,undefined,source).back_g,expected)
        const sibling={id:source==='SIM'?415:'0415',cases:[{id:case_id,kind,net:0}]}
        for(const choice of [sibling.cases[0],{...sibling.cases[0]},other.cases[0]]){
          const result=preview(row,sibling,choice,source)
          assert.equal(result.back_g,null)
          assert.equal(result.case_id,undefined)
          assert.equal(result.kind,undefined)
        }
        assert.equal(preview(row,undefined,undefined,source).back_g,expected)
        assert.equal(preview(row,undefined,undefined,source==='SIM'?'DESK':'SIM').back_g,null)
      }
    }
    for(const wrong of [undefined,null,'',source==='SIM'?'31':31]){
      assert.equal(preview({id,case_id:wrong,kind:'RETURN_REFUND',back_g:0}).back_g,null)
    }
  }
})

test('A-12 losing a selection never infers the only surviving case',()=>{
  const afterRemoval={...order,cases:[refund]}
  assert.equal(initialCase('SIM',afterRemoval),'')
  for(const hint of [null,undefined,0,'',31,'32'])assert.equal(initialCase('SIM',afterRemoval,hint),'')
  assert.equal(initialCase('SIM',afterRemoval,32),'32')
})

test('A-15 two missing or invalid identities or revisions cannot match',()=>{
  for(const revision of [undefined,null,0,-1,3.5,'3',Number.MAX_SAFE_INTEGER+1]){
    assert.equal(matchesDossier('SIM',{...order,revision},{...proof,revision}),false)
  }
  for(const id of [undefined,null,0,'410','',true]){
    for(const oid of [id,''])assert.equal(matchesDossier('SIM',{...order,id},{...proof,oid}),false)
  }
  for(const physical of [undefined,null,'true',1,false]){
    assert.equal(matchesDossier('SIM',order,{...proof,cases:[{cid:'31',physical},proof.cases[1]]}),false)
  }
  const desk={id:'0410',revision:1,cases:[{id:'0031',kind:'RETURN_REFUND'},{id:'31',kind:'REFUND_ONLY'}]}
  const state={source:'DESK',oid:'0410',revision:1,cases:[{cid:'31',physical:false},{cid:'0031',physical:true}]}
  assert.equal(matchesDossier('DESK',desk,state),true)
  assert.equal(matchesDossier('OTHER',desk,{...state,source:'OTHER'}),false)
})

test('A-16 malformed input fails closed without throwing',()=>{
  for(const value of [undefined,null,1,'bad',{},[],{cases:null},{cases:{}},{cases:[null]}]){
    assert.equal(claims('SIM',value),undefined)
    assert.equal(matchesDossier('SIM',value,proof),false)
    assert.equal(matchesDossier('SIM',order,value),false)
    assert.doesNotThrow(()=>preview(value,value,value))
    assert.equal(preview({id:410},value,returned).back_g,null)
  }
  for(const cases of [undefined,null,42,{},'x',[null,refund],[undefined,refund],Array(2)]){
    assert.equal(claims('SIM',{...order,cases}),undefined)
    assert.equal(matchesDossier('SIM',order,{...proof,cases}),false)
  }
  assert.equal(matchesDossier('SIM',{...order,cases:[]},{...proof,cases:[]}),true)
})

test('A-17 ambiguous text IDs are refused without trimming or relabelling',()=>{
  const cases=[{id:'31',kind:'REFUND_ONLY'}]
  for(const id of [' 31','31 ','\u00a031','3\u200b1','31\u202e','3\u20661','31\ufe0f','31\n']){
    assert.equal(keyOf('DESK',id),'')
    assert.equal(claims('DESK',{id:'0410',cases:[...cases,{...cases[0],id}]}),undefined)
  }
  for(const id of ['31','0031','RET-31','单号-31'])assert.equal(keyOf('DESK',id),id)
})

test('A-18 simulated identifiers need an explicit label',()=>{
  assert.equal(displayId('SIM',31),'—')
  assert.equal(displayId('SIM',31,'MA-'),'MA-00000031')
  assert.equal(displayId('SIM',410,'MO-'),'MO-00000410')
  assert.equal(displayId('DESK','0031','MA-'),'0031')
})

test('A-20 cancellation prevents selection and hides readings',()=>{
  const cancelled={...returned,state:'CANCELLED'}
  const changed={...order,cases:[cancelled,refund]}
  assert.equal(initialCase('SIM',changed,31),'')
  assert.equal(initialCase('SIM',changed,32),'32')
  assert.equal(preview({id:410},changed,cancelled).back_g,null)
  assert.equal(preview({id:410,case_id:31,kind:'RETURN',stage:'CANCELLED',back_g:1500}).back_g,null)
})

test('An unloaded row cannot supply a different chosen claim',()=>{
  const row={id:410,case_id:31,kind:'RETURN',back_g:1500}
  for(const claim of [refund,{...returned,id:33},{...returned,state:'CANCELLED'},{...returned,kind:'REFUND_ONLY'}]){
    const late=preview(row,other,claim)
    assert.equal(late.back_g,null)
    assert.equal(late.case_id,undefined)
  }
  assert.equal(preview(row,other,undefined).back_g,1500)
  assert.equal(preview(row,other,other.cases[0]).back_g,null)
  assert.equal(preview({id:415},other,other.cases[0]).back_g,0)
  assert.equal(preview(row,undefined,refund).back_g,null)
  assert.equal(preview(row,undefined,{...returned,state:'CANCELLED'}).back_g,null)
  assert.equal(preview(row,undefined,returned).back_g,null)
  assert.equal(preview(row,order,returned).back_g,1500)
  assert.equal(preview(row).back_g,1500)
})
test('Canonical spelling, visible inner space and blank pattern',()=>{
  for(const id of ['A  B','A\u2800','A\u2800B','e\u0301'])assert.equal(keyOf('DESK',id),'')
  for(const id of ['A B','\u00e9','A-B'])assert.equal(keyOf('DESK',id),id)
})
