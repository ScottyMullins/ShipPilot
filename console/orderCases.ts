import type {Claim,Item,Order,OrderId} from './orders'
import type {RecordState} from './dossier'

export type Source='SIM'|'DESK'

// Simulation IDs are database integers. Workplace IDs are opaque, including
// leading zeroes. A dossier serialises both as strings at its API boundary.
export function keyOf(source:Source,id:unknown):string {
 if(source==='SIM')return typeof id==='number'&&Number.isInteger(id)&&id>0&&id<=99999999?String(id):''
 // Never trim or remove characters to turn an ambiguous ID into a real one.
 if(source!=='DESK'||typeof id!=='string'||!id||id.length>128)return ''
 // Never alias opaque identifiers by silently rewriting them.
 if(id.normalize('NFC')!==id||id.startsWith(' ')||id.endsWith(' ')||id.includes('  '))return ''
 return /[\p{Z}\p{C}\p{Default_Ignorable_Code_Point}\u2800]/u.test(id.replaceAll(' ',''))?'':id
}
export function displayId(source:Source,id:OrderId,prefix:'MO-'|'MA-'){
 const key=keyOf(source,id)
 if(!key)return '—'
 if(source==='DESK')return key
 return prefix==='MO-'||prefix==='MA-'?prefix+key.padStart(8,'0'):'—'
}
export function physical(c?:{kind?:string}){return c?.kind==='RETURN'||c?.kind==='RETURN_REFUND'}
export function claims(source:Source,order:Order){
 if(!keyOf(source,order?.id)||!Array.isArray(order.cases))return
 const indexed=new Map<string,Claim>()
 for(const c of order.cases){
  const key=keyOf(source,c?.id)
  if(!key||indexed.has(key)||(!physical(c)&&c.kind!=='REFUND'&&c.kind!=='REFUND_ONLY'))return
  indexed.set(key,c)
 }
 return indexed
}
// Cancelled cases remain visible in the history but cannot be selected.
export function activeClaim(source:Source,order:Order,key:string){
 const claim=claims(source,order)?.get(key)
 return claim?.state==='CANCELLED'?undefined:claim
}
export function initialCase(source:Source,order:Order,hint?:OrderId|null){
 const key=keyOf(source,hint)
 return key&&activeClaim(source,order,key)?key:''
}
export function matchesDossier(source:Source,order:Order,state:RecordState){
 const index=claims(source,order)
 if(!index||state?.source!==source||state.oid!==keyOf(source,order.id)||
    !Number.isSafeInteger(order.revision)||order.revision<1||state.revision!==order.revision||
    !Array.isArray(state.cases)||state.cases.length!==index.size)return false
 for(const item of state.cases){
  const claim=index.get(item?.cid)
  if(!claim||item.physical!==physical(claim))return false
  index.delete(item.cid)
 }
 return index.size===0
}
function reading(value:number|null|undefined){
 return typeof value==='number'&&Number.isSafeInteger(value)&&value>=0?value:null
}
export function preview(row:Item,order?:Order,selection?:Claim,source:Source=typeof row?.id==='string'?'DESK':'SIM'):Item {
 // The list can carry a different case. Only these fields describe the order itself.
 const {id,ordered,shop,product,units,state,manual,cents}=row??{}
 const result:Item={id,ordered,shop,product,units,state,manual,cents,back_g:null}
 if(!keyOf(source,id))return result
 if(order?.id===id){
  // Even an identical key from another order or an earlier snapshot is insufficient.
  const selected=activeClaim(source,order,keyOf(source,selection?.id))
  result.out_g=reading(order.net)
  if(!selected||selected!==selection)return result
  return {...result,case_id:selected.id,kind:selected.kind,stage:selected.state,reason:selected.scenario,
   back_g:reading(selected&&physical(selected)?selected.net:null)}
 }
 result.out_g=reading(row.out_g)
 if(!keyOf(source,row.case_id))return result
 // Without the matching loaded order we cannot authenticate a choice, even
 // when both orders happen to have a return with the same case number.
 if(selection!=null)return result
 return {...result,case_id:row.case_id,kind:row.kind,stage:row.stage,reason:row.reason,
  back_g:row.stage!=='CANCELLED'&&physical(row)?reading(row.back_g):null}
}
