import {shallowRef,watch} from 'vue'
import {principal,pollingAllowed,snapshotSignal} from './identity'
import {request} from './session'
import {intent} from './link'
import {matchesReceipt,type Receipt,type Ticket} from './receiptMatch'
import type {Input} from './orders'

type Area='orders'|'dossier'|'region'
type Owner=typeof principal.value
const workspace=shallowRef<{owner:Owner,prefix:string}>()
export const receiptChange=shallowRef(0)
watch(principal,()=>{workspace.value=undefined},{flush:'sync'})
window.addEventListener('storage',e=>{
  if(workspace.value&&(!e.key||e.key.startsWith(workspace.value.prefix)))receiptChange.value++
})

// Only finite JSON and integer quantities are in these command contracts.
// Sort object properties by UTF-16 order to match the ledger's canonical digest.
function canonical(value:unknown):string {
  if(Array.isArray(value))return '['+value.map(canonical).join(',')+']'
  if(value&&typeof value==='object'){
    const row=value as Record<string,unknown>
    return '{'+Object.keys(row).sort().map(k=>JSON.stringify(k)+':'+canonical(row[k])).join(',')+'}'
  }
  return JSON.stringify(value)
}
async function fingerprint(value:unknown) {
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(value)))
  return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')
}
function authorized(owner:Owner,signal:AbortSignal){
  if(!owner||owner!==principal.value||signal.aborted||!pollingAllowed())throw Error('LOGIN_REQUIRED')
}
export async function primeReceipts(){
  const user=principal.value,signal=snapshotSignal()
  if(!user)return
  const id=await fingerprint([user.tenant,user.shop,user.warehouse,user.username])
  authorized(user,signal)
  workspace.value={owner:user,prefix:'review.pending.'+id+'.'}
}
function slot(area:Area) {
  const current=workspace.value
  if(!current||current.owner!==principal.value)throw Error('RECEIPT_LOCAL')
  return current.prefix+area
}
export function outstanding(area:Area):Ticket|undefined {
  if(!workspace.value||workspace.value.owner!==principal.value)return
  try{
    const raw=localStorage.getItem(slot(area))
    if(raw===null)return
    const data=JSON.parse(raw)
    if(typeof data?.command_id==='string'&&typeof data.fingerprint==='string'&&typeof data.action==='string'&&
       /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(data.command_id)&&/^[a-f0-9]{64}$/.test(data?.fingerprint)&&
       /^[a-z]{1,20}$/.test(data?.action))return data
  }catch{/* Report missing access or damaged state without deleting it. */}
  throw Error('RECEIPT_LOCAL')
}
async function clear(area:Area,ticket:Ticket){
  // Share the reservation lock. A late response must not remove a newer
  // ticket written by another tab between getItem and removeItem.
  const owner=principal.value,signal=snapshotSignal()
  if(!navigator.locks)throw Error('RECEIPT_LOCAL')
  await navigator.locks.request(slot('orders'),()=>{
    authorized(owner,signal)
    const current=outstanding(area)
    if(current?.command_id===ticket.command_id&&current.fingerprint===ticket.fingerprint){
      localStorage.removeItem(slot(area))
      receiptChange.value++
    }
  })
}
// Restore only a lookup reference, even for 2.3 snapshots without a region
// revision. Rebuilding the body with new defaults would change its digest.
export async function restoreHostedOrder(){
  const owner=principal.value,signal=snapshotSignal()
  const saved=await intent('orders','load')
  authorized(owner,signal)
  if(!saved)return
  const {key,body}=saved
  if(!key||body?.command_id!==key||typeof body.action!=='string'||!navigator.locks)throw Error('RECEIPT_LOCAL')
  const ticket={command_id:key,action:body.action,fingerprint:await fingerprint(body)}
  authorized(owner,signal)
  await navigator.locks.request(slot('orders'),()=>{
    authorized(owner,signal)
    const current=outstanding('orders')
    if(current){
      if(current.command_id!==key||current.fingerprint!==ticket.fingerprint||current.action!==ticket.action)
        throw Error('RECEIPT_LOCAL')
      return
    }
    localStorage.setItem(slot('orders'),JSON.stringify(ticket))
    if(outstanding('orders')?.command_id!==key)throw Error('RECEIPT_LOCAL')
    receiptChange.value++
  })
}
function rejected(e:unknown){
  const {status,code}=e as {status?:number,code?:string}
  return !!code&&[400,403,404,409,413,415,422].includes(status||0)&&
    /^(ORDER_|DOSSIER_|REGION_|STALE_REGION|STATION_|RECONCILIATION_|SWITCH_|PENDING_CHANGE|SAME_OPERATOR|FIELDS)/.test(code)&&
    !/(STORAGE|CONFLICT)$/.test(code)
}
// An empty local slot can still have an outstanding hosted backup. A newer
// command belongs to another editor. The service checks the key again.
async function clearHosted(ticket:Ticket){
  const current=outstanding('orders')
  if(!current||current.command_id===ticket.command_id&&current.fingerprint===ticket.fingerprint)
    await intent('orders','clear',{key:ticket.command_id,body:{},ref:''})
}
type Track=(ticket?:Ticket)=>void
async function exchange(area:Area,ticket:Ticket,body?:Record<string,unknown>,proof?:Input,hosted=false,track?:Track):Promise<Receipt> {
  const owner=principal.value,signal=snapshotSignal()
  authorized(owner,signal)
  const headers={'Idempotency-Key':ticket.command_id,'X-Operation-Digest':ticket.fingerprint}
  const remote=hosted&&area==='orders'
  const held={key:ticket.command_id,body:body??{},ref:''}
  async function settle(){
    if(remote)await clearHosted(ticket)
    authorized(owner,signal)
    await clear(area,ticket)
    authorized(owner,signal)
    track?.()
  }
  if(remote&&body){
    try{await intent('orders','stage',held)}
    catch(error){
      authorized(owner,signal)
      // Staging never executes a business operation. A competing ticket
      // belongs to another tab and must be loaded, never removed remotely.
      await clear(area,ticket)
      throw error
    }
    authorized(owner,signal)
  }
  let reply:Receipt
  // The originating editor keeps a private reference until it receives
  // its own result. Another tab settling shared storage cannot unlock it.
  if(body)track?.(ticket)
  try{
    const path=area==='region'?'/region':'/'+area+(body?'/actions':'/receipt')
    reply=await request(path,headers,body,ticket.command_id)
  }catch(error){
    authorized(owner,signal)
    if(body&&rejected(error))await settle()
    throw error
  }
  authorized(owner,signal)
  if(!matchesReceipt(ticket,reply,!body))throw Error('RECEIPT_UNKNOWN')
  if(area==='region'&&(!Number.isSafeInteger(reply.revision)||Number(reply.revision)<0||
     (body&&reply.revision!==Number(body.revision)+1)))throw Error('RECEIPT_UNKNOWN')
  if(area==='orders'){
    if(ticket.action==='generate'){
      if(reply.volume!==100000||!Number.isSafeInteger(reply.seed)||!reply.end_day||
         (body&&(reply.seed!==body.seed||reply.end_day!==body.end_day)))throw Error('RECEIPT_UNKNOWN')
    }else if(!Number.isSafeInteger(reply.oid)||Number(reply.oid)<=0||!Number.isSafeInteger(reply.revision)||
       Number(reply.revision)<1||(body&&ticket.action!=='create'&&reply.oid!==body.oid))throw Error('RECEIPT_UNKNOWN')
  }
  if(area==='dossier'&&(!Number.isSafeInteger(reply.version)||Number(reply.version)<1))throw Error('RECEIPT_UNKNOWN')
  if(proof&&(reply.source!==proof.source||reply.oid!==proof.oid||reply.cid!==proof.cid||
      reply.version!==Number(proof.version)+1))throw Error('RECEIPT_UNKNOWN')
  await settle()
  return reply
}
export async function saveOnce(area:Area,cmd:Input,hosted=false,track?:Track):Promise<Receipt>{
  // Take the exact wire snapshot before any await. Never persist notes or photos.
  const input:Input=JSON.parse(JSON.stringify(cmd))
  const {command_id,action,...fields}=input
  const body=area==='region'?fields:input
  const owner=principal.value,signal=snapshotSignal()
  // Regional preferences use the existing command_log envelope, unlike order events.
  const basis=area==='region'?{operation:'setWarehouseRegion',version:'1.1',input:body}:body
  const ticket={command_id,action,fingerprint:await fingerprint(basis)}
  authorized(owner,signal)
  if(area==='region'){
    // A tab can outlive an upgrade or rollback. A legacy settings endpoint
    // would accept the write but can never return a matching confirmation.
    const headers={'Idempotency-Key':command_id,'X-Operation-Digest':ticket.fingerprint}
    const probe=await request('/region',headers)
    authorized(owner,signal)
    if(probe?.status!=='unconfirmed')throw Error('RECEIPT_UNSUPPORTED')
  }
  const location=slot(area)
  const reserve=()=>{
    authorized(owner,signal)
    if(outstanding('orders')||outstanding('dossier')||outstanding('region'))throw Error('RECEIPT_UNKNOWN')
    try {
      localStorage.setItem(location,JSON.stringify(ticket))
      if(outstanding(area)?.command_id!==ticket.command_id)throw Error()
    }catch{throw Error('RECEIPT_LOCAL')}
    receiptChange.value++
  }
  if(!navigator.locks)throw Error('RECEIPT_LOCAL')
  await navigator.locks.request(slot('orders'),reserve)
  return exchange(area,ticket,body,area==='dossier'?input:undefined,hosted,track)
}
// A second tab may have verified and removed the shared ticket already.
// Query this page's frozen proof directly. Never substitute a newer ticket.
export async function checkOriginalProof(cmd:Input){
  const owner=principal.value,signal=snapshotSignal()
  if(!cmd||typeof cmd.action!=='string'||!cmd.action.trim()||typeof cmd.command_id!=='string'||!cmd.command_id.trim()||
     !['SIM','DESK'].includes(String(cmd.source))||typeof cmd.oid!=='string'||!cmd.oid.trim()||
     typeof cmd.cid!=='string'||!Number.isSafeInteger(cmd.version)||Number(cmd.version)<0||
     !Number.isSafeInteger(cmd.revision)||Number(cmd.revision)<1)throw Error('RECEIPT_UNKNOWN')
  const body:Input=JSON.parse(JSON.stringify(cmd))
  const mark=await fingerprint(body)
  authorized(owner,signal)
  const ticket={action:body.action,command_id:body.command_id,fingerprint:mark}
  return exchange('dossier',ticket,undefined,body)
}
export async function checkReceipt(area:Area,hosted=false,original?:Ticket){
  const ticket=original??outstanding(area)
  if(!ticket)throw Error('RECEIPT_UNKNOWN')
  return exchange(area,ticket,undefined,undefined,hosted)
}

// Only a server-side closure serialized with the original write may retire
// an unconfirmed ticket. A timeout or a negative GET alone proves nothing.
export async function closeMissing(area:Area,en:boolean,hosted=false,original?:Ticket){
  const owner=principal.value,signal=snapshotSignal(),ticket=original??outstanding(area)
  if(!ticket)throw Error('RECEIPT_UNKNOWN')
  if(!window.confirm(en?
    'Close this request only if it never reached the ledger? Saved records will stay unchanged. A late submission with this ID will be refused.':
    '仅在原请求未入账时关闭它？已保存的记录不会改变，迟到的同编号请求将被拒绝。'))return false
  authorized(owner,signal)
  const headers={'Idempotency-Key':ticket.command_id,'X-Operation-Digest':ticket.fingerprint}
  const path=area==='region'?'/region':'/'+area
  const read=await request(area==='region'?path:path+'/receipt',headers)
  authorized(owner,signal)
  const current=outstanding(area)
  if(read?.status!=='unconfirmed'||(!original&&current?.command_id!==ticket.command_id)||
     (current?.command_id===ticket.command_id&&current.fingerprint!==ticket.fingerprint))
    throw Error('RECEIPT_UNKNOWN')
  const response=await request(area==='region'?path:path+'/close-missing',headers,{close_missing:true},ticket.command_id)
  authorized(owner,signal)
  if(response?.status!=='closed'||response.command_id!==ticket.command_id||response.fingerprint!==ticket.fingerprint)
    throw Error('RECEIPT_UNKNOWN')
  if(hosted&&area==='orders')await clearHosted(ticket)
  authorized(owner,signal)
  await clear(area,ticket)
  authorized(owner,signal)
  return true
}
