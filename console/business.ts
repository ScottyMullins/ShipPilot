import {language} from './locale'
import {client,principal,invalidate} from './identity'
import {request} from './session'
import {region} from './region'

export const t=(en:string,zh:string)=>language.value==='en'?en:zh
export const base='/business/v1/'
export type Access={enabled:boolean,authorized:boolean,owner:boolean,revision:number,members?:string[],candidates?:string[]}
export type List={total:number,page:number,items:{ref:string,revision:number,state:string,tracking_no:string,at:string}[]}
export type Stamp={at:string,by:string}
export type Original=Stamp & {id:string,kind:string,bytes:number,sha256:string,claim_no:string,width:number,height:number,duration_ms?:number}
export type Weight=Stamp & {gross_g:number,tare_g:number,other_g:number,net_g:number}
export type Leg={weight:Weight|null,media:Original[],sealed:Stamp|null}
type Note=Stamp & {note:string}
export type Claim={claim_no:string,state:string,reason?:string,intake?:Leg,review?:Note,request?:Note,returned?:Note,withdrawn?:Note,
  archive?:{fingerprint:string,sha256:string}}
export type Item={order_no:string,tracking_no:string,carrier:string,currency?:string,total?:number,expected_g:number,
  lines:{product:string,sku:string,quantity:number,unit_g:number,price_hundredths?:number}[]}
export type Capacity={enabled:boolean,backend:string,used:number,reserved:number,quota:number,available:number,
  days_left:number|null,retention_days:number,pending:number,failed:number,last_backup:string|null,alerts:string[]}
export type Order={videoLimitMiB?:number,expired?:boolean,storage?:{version:number,frozen:boolean,closed:boolean,reason:string,retention_days:number,
  request?:{reason:string,user:string,approvers:string[]}},order_no:string,revision:number,state:string,details:Omit<Item,'order_no'>,ship:Leg,shipment_review?:Claim,claims:Record<string,Claim>,
  source:Stamp & {batch:string,method:string,file_sha256?:string,row?:number},
  excluded?:(Stamp & {file:Original,reason:string})[],history?:(Stamp & {action:string,revision:number,claim:string,reason:string})[]}
export type Preview={orders:Item[],rows:number,sha256:string,errors:{field:string,row:number}[]}
export const blank=()=>({order_no:'',sku:'',product:'',quantity:'1',unit_g:'',unit_price:'',currency:region.value.currency,tracking_no:'',carrier:''})
export const labels=()=>({
  order_no:t('Order ID','订单号'),sku:t('SKU','商品编码'),product:t('Product','商品名称'),quantity:t('Quantity','数量'),
  unit_g:t('Unit weight (g)','单重（克）'),unit_price:t('Unit price','单价'),currency:t('Currency','币种'),
  tracking_no:t('Tracking ID (optional)','运单号（可选）'),carrier:t('Carrier (optional)','承运商（可选）')
})
export function label(key:string){
  const words:Record<string,string>={
    PACKING:t('Packing','待发货'),SHIPPED:t('Shipped','已发货'),CANCELLED:t('Cancelled','已作废'),
    RECEIVING:t('Receiving','待收货'),REVIEW:t('Awaiting review','待复核'),REVIEWED:t('Reviewed','已复核'),
    REQUESTED:t('Approval pending','待批准'),APPROVED:t('Archived','已归档'),
    'inspect-policy':t('AI sharing policy','识别授权设置'),'inspect-send':t('Inspection request','识别请求'),
    'inspect-cancel':t('Cancel request','取消识别'),'inspect-review':t('Independent review','独立复核'),
    exclude:t('Exclude original','排除错传原件'),
    edit:t('Edit order','编辑订单'),cancel:t('Cancel order','作废订单'),weight:t('Manual weight','人工称重'),
    seal:t('Seal record','封存记录'),claim:t('Open return','新建退货'),attach:t('Upload original','上传原件'),
    review:t('Record review','提交复核'),request:t('Request archive','申请归档'),approve:t('Approve archive','批准归档'),
    return:t('Send back','退回复核'),withdraw:t('Withdraw archive','撤回归档'),create:t('Create order','新建订单'),
    retention:t('Retention policy','保留策略'),freeze:t('Place hold','冻结原件'),unfreeze:t('Release hold','解除冻结'),
    propose:t('Request deletion','申请删除原件'),vote:t('Approve deletion','批准删除'),revoke:t('Cancel request','撤回申请'),
    import:t('Import orders','导入订单'),undo:t('Cancel batch','撤销整批'),duplicate_order:t('Order already exists','订单号已存在'),
    order_conflict:t('Conflicting order fields','同单信息不一致'),duplicate_sku:t('Repeated SKU','商品编码重复'),
    columns:t('Extra columns','多余列'),line_limit:t('Over 100 lines','超过 100 个商品行'),total:t('Total out of range','合计超限'),
    ...labels()
  }
  return Object.hasOwn(words,key)?words[key]:key
}
export function fault(code?:string){
  const messages:Record<string,string>={
    VAULT_EXPIRED:t('Originals retired. The audit history remains available.','原件已停用，可查看操作记录。'),
    VAULT_HELD:t('Deletion is disabled or a hold is active.','清理未开启或原件已冻结。'),
    VAULT_RETAINED:t('Retention applies. Legacy originals are protected.','原件仍受保留策略保护，旧版原件永久保留。'),
    VAULT_OPEN:t('Resolve all shipment and return reviews first.','请先完成发货和全部退货单的复核。'),
    VAULT_QUOTA:t('Storage quota reached. Contact your supervisor.','存储配额不足，请联系主管。'),
    VAULT_SPACE:t('Disk reserve reached. No new uploads can start.','剩余空间已到安全下限，无法新建上传。'),
    VAULT_READ:t('Originals are unavailable. Contact a supervisor.','原件暂不可用，请联系主管。'),
    VAULT_INVALID:t('Storage verification failed. Stop and contact an administrator.','存储校验失败，请暂停操作并联系管理员。'),
    BIZ_BUSY:t('A backup is in progress. Retry when it finishes.','备份进行中，请稍后重试。'),
    BIZ_ACCESS_CHANGED:t('Access changed. Reopen Business.','授权已变更，请重新进入正式业务。'),
    BIZ_DENIED:t('Access denied. Check your role with a supervisor.','无权操作，请联系主管核对岗位。'),
    BIZ_STATE:t('This record cannot be changed now. Reload it and check the stage.','当前记录不可修改，请刷新核对进度。'),
    BIZ_STALE:t('A newer revision exists. Reload the order before continuing.','订单已有新版本，请先刷新。'),
    BIZ_HEADER:t('Use the template headers without extra columns.','请按模板填写表头，勿增加列。'),
    BIZ_FILE:t('Check file type, values and size. Use UTF-8 CSV or one plain XLSX sheet.','请检查文件格式、内容和大小。请用 UTF-8 CSV 或单工作表 XLSX。'),
    BIZ_ROWS:t('Split the file into batches of up to 5,000 rows.','请拆分为每批不超过 5,000 行。'),
    BIZ_EMPTY:t('The sheet has no order rows.','表格没有订单行。'),
    BIZ_RECHECK:t('Orders or the file changed. Preview the batch again.','订单或文件已变更，请重新预览。'),
    BIZ_INCOMPLETE:t('Record a weight and at least one original first.','请先记录重量，上传至少一份原件。'),
    BIZ_DUPLICATE:t('This order or original is already recorded.','订单或原件已存在。'),
    BIZ_MEDIA:t('Unreadable or unsupported media. Check the source file.','无法读取或不支持此格式，请检查原件。'),
    BIZ_SIZE:t('File type or size exceeds the stated limits.','文件类型或大小超出限制。'),
    BIZ_PART_CONFLICT:t('A part differs. Select the source file again.','文件分片不一致，请重新选择原文件。'),
    BIZ_WEIGHT:t('Gross weight must exceed all deductions.','毛重必须大于全部扣重。'),
    BIZ_HOLD:t('The administrator paused this operation.','管理员已暂停此操作。'),
    BIZ_QUOTA:t('Too many unfinished uploads. Resume one or wait for expiry.','未完成的上传过多，请续传或等待过期。'),
    BIZ_DIGEST:t('Integrity check failed. Do not use this file.','完整性校验失败，请勿使用此文件。'),
    BIZ_STORAGE:t('Storage unavailable. Check receipts before retrying.','存储暂不可用，重试前请核对回执。'),
    BIZ_PAUSED:t('Paused. Choose the same file within 24 hours on this revision to resume.','已暂停。请在 24 小时内于同一版本重新选择原文件续传。')
  }
  if(!code)return t('Connection interrupted. Reload to confirm the last change.','连接中断，请刷新确认最后一次变更。')
  if(Object.hasOwn(labels(),code))return t('Check ','请检查')+label(code)
  return messages[code]||t('Check the fields and reload if needed. ','请检查输入，必要时刷新。')+code
}
export const scope=(revision:number)=>({'X-Business-Mode':'BUSINESS','X-Business-Scope':String(revision)})
export const query=(data:Record<string,string>)=>new URLSearchParams(data).toString()
export const fail=(code:string)=>Object.assign(Error(code),{code})
export async function sha(file:Blob){
  const hash=await crypto.subtle.digest('SHA-256',await file.arrayBuffer())
  return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
}
export function encode(file:Blob){
  return new Promise<string>((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(fail('BIZ_FILE'))
    reader.onload=()=>resolve(String(reader.result).split(',')[1])
    reader.readAsDataURL(file)
  })
}
export function save(file:Blob,name:string){
  const url=URL.createObjectURL(file),link=document.createElement('a')
  link.href=url;link.download=name
  document.body.append(link);link.click();link.remove()
  setTimeout(()=>URL.revokeObjectURL(url),60000)
}
export async function binary(path:string,revision:number,signal:AbortSignal,expected?:string){
  const user=principal.value
  const res=await fetch(base+path,{headers:{...scope(revision),...client()},cache:'no-store',redirect:'error',
    signal:AbortSignal.any([signal,AbortSignal.timeout(300000)])})
  if(!res.ok){
    if(res.status===401&&user===principal.value)invalidate()
    throw fail((await res.json().catch(()=>({}))).code||'BIZ_STATE')
  }
  const file=await res.blob()
  const checksum=await sha(file)
  if(checksum!==res.headers.get('X-Content-SHA256')||(expected&&checksum!==expected))throw fail('BIZ_DIGEST')
  if(signal.aborted||user!==principal.value)throw fail('BIZ_ACCESS_CHANGED')
  return {file,checksum}
}
export async function stage(file:File,order:Order,claim:string,revision:number,progress:(n:number)=>void,check:()=>void){
  const match=/\.(jpg|jpeg|png|mp4|mov)$/i.exec(file.name)
  if(!match||!file.size)throw fail('BIZ_MEDIA')
  const kind=match[1].toLowerCase().replace('jpeg','jpg')
  if(file.size>1024**2*(['jpg','png'].includes(kind)?16:(order.videoLimitMiB??128)))throw fail('BIZ_SIZE')
  const sha256=await sha(file)
  check()
  const {upload,parts,chunk}:{upload:string,parts:number[],chunk:number}=await request(base+'begin',scope(revision),
    {ref:order.order_no,revision:order.revision,claim,kind,bytes:file.size,sha256})
  for(let part=0;part*chunk<file.size;part++){
    check()
    if(!parts.includes(part)){
      const content=await encode(file.slice(part*chunk,(part+1)*chunk))
      check()
      try{await request(base+'part',scope(revision),{upload,part,content})}
      catch(e){
        if((e as {code?:string}).code==='BIZ_PART_CONFLICT'){
          check()
          await request(base+'abandon',scope(revision),{upload}).catch(()=>{})
        }
        throw e
      }
    }
    progress(Math.min(100,Math.floor((part+1)*chunk/file.size*100)))
  }
  check()
  return upload
}
