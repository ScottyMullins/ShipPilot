<script setup lang="ts">
import {ref,computed,onMounted,onUnmounted} from 'vue'
import {principal,can} from './identity'
import {request} from './session'
import {hosted} from './workbench'
import InspectionPanel from './InspectionPanel.vue'
import LanguagePicker from './LanguagePicker.vue'
import OnlineStatus from './OnlineStatus.vue'
import {region,siteStamp} from './region'
import {base,binary,blank,encode,fail,fault,label,labels,query,save,scope,stage,t,
  type Capacity,type Access,type Claim,type List,type Order,type Original,type Preview} from './business'

const confirmClear=()=>{if(leave()&&window.confirm(t('Only clear after checking the record with your supervisor. Continue?','请先和主管核对记录。确认移除本机提醒？')))remember('')}
const decision=ref(''),draft=ref('')
function mark(group:string){
  draft.value=group
  dirty.value=true
}
function other(group:string){return !!draft.value&&draft.value!==group}
function exclude(file:Original){
  if(!leave())return
  const reason=window.prompt(t('Why exclude this file? Its original and history will be retained.','请填写排除原因。原件和操作记录会保留。'))
  if(reason?.trim())void run(()=>change('exclude',{id:file.id,reason:reason.trim()}))
}
const emit=defineEmits<{exit:[],logout:[]}>()
const owner=principal.value!,manager=can('manage'),desk=manager||can('service')
const access=ref<Access>(),selected=ref<string[]>([]),settings=ref(false),enabled=ref(false)
const exact=ref(false),capacity=ref<Capacity>(),unknown=ref(false)
const space=(n:number)=>new Intl.NumberFormat(region.value.locale,{maximumFractionDigits:1}).format(n/1048576)+' MiB'
const warnings=computed<Record<string,string>>(()=>({
  OFFLINE:t('Storage offline','存储离线'),CAPACITY:t('Storage running low','存储余量不足'),
  QUEUE:t('Originals waiting for verification','原件等待核验'),STAGING:t('Upload disk running low','上传暂存空间不足'),
  BACKUP:t('Check the latest backup','请检查最新备份')
}))
const list=ref<List>(),search=ref(''),order=ref<Order>(),id=ref(''),tab=ref<'list'|'create'|'edit'|'import'>('list')
const busy=ref(false),problem=ref(''),notice=ref(''),dirty=ref(false),progress=ref(-1)
const form=ref(blank()),preview=ref<Preview>(),offset=ref(0),note=ref(''),newClaim=ref(''),batchReason=ref('')
const weight=ref({gross_g:'',tare_g:'0',other_g:'0'})
const inspectionDirty=ref(false)
const showing=ref(''),video=ref(false),checksum=ref(''),pending=ref('')
const claim=computed<Claim|undefined>(()=>id.value&&order.value&&Object.hasOwn(order.value.claims,id.value)?order.value.claims[id.value]:id.value?undefined:order.value?.shipment_review)
const leg=computed(()=>claim.value?.intake??order.value?.ship)
const open=computed(()=>order.value&&(id.value?claim.value?.state==='RECEIVING':order.value.state==='PACKING'))
const capture=computed(()=>open.value&&(manager||can(id.value?'returns':'shipping')))
const original=computed(()=>manager||can('originals')||can(id.value?'returns':'shipping'))
const editable=computed(()=>desk&&order.value?.state==='PACKING'&&!order.value.ship.media.length&&!order.value.ship.weight)
const net=computed(()=>Number(weight.value.gross_g)-Number(weight.value.tare_g)-Number(weight.value.other_g))
const money=(n:number,c:string)=>new Intl.NumberFormat(region.value.locale,{style:'currency',currency:c}).format(n/100)
const controller=new AbortController()
let sheet:{kind:string,content:string}|undefined,paused=false,watcher=0
function check(){
  if(controller.signal.aborted||principal.value!==owner)throw fail('BIZ_ACCESS_CHANGED')
}
function hide(){
  if(showing.value)URL.revokeObjectURL(showing.value)
  showing.value=''
}
function clear(){
  inspectionDirty.value=false
  hide()
  draft.value='';dirty.value=false
  decision.value=note.value=newClaim.value=batchReason.value=checksum.value=''
  weight.value={gross_g:'',tare_g:'0',other_g:'0'}
  sheet=undefined;preview.value=undefined;offset.value=0
  form.value=blank()
}
function close(){
  clear()
  access.value=list.value=order.value=undefined
  exact.value=false;capacity.value=undefined;unknown.value=false
  settings.value=false;id.value=search.value='';tab.value='list'
}
function leave(){
  return !busy.value&&(!(dirty.value||inspectionDirty.value)||window.confirm(t('Discard unsaved fields?','放弃未保存的输入？')))
}
function report(error:unknown){
  const e=error as {code?:string,status?:number}
  if(e.status===403||e.code==='BIZ_ACCESS_CHANGED')close()
  problem.value=fault(e.code)
}
async function run(op:()=>Promise<void>,discard=false){
  if(busy.value||(discard&&!leave()))return
  problem.value=notice.value=''
  busy.value=true
  try{check();await op()}catch(e){report(e)}
  finally{busy.value=false;progress.value=-1}
}
const api=(path:string,data?:unknown,key?:string)=>{
  check()
  return request(base+path,scope(access.value?.revision??0),data,key)
}
function pendingKey(){return 'sp.business.receipt.'+(owner.site_id?owner.site_id+'.':'')+owner.username}
function remember(key:string){
  pending.value=key
  try{if(key)sessionStorage.setItem(pendingKey(),key);else sessionStorage.removeItem(pendingKey())}catch{/* Memory only */}
}
async function lookup(){
  const record=await api('receipt?'+query({command:pending.value}))
  if(record.status==='confirmed'){
    remember('')
    notice.value=t('Confirmed by server.','服务器已确认。')
    return record.result
  }
  throw fail('BIZ_STORAGE')
}
async function send(action:string,value:unknown){
  if(pending.value&&action!=='configure')throw fail('BIZ_STORAGE')
  const command=crypto.randomUUID()
  if(action!=='configure')remember(command)
  try{
    const result=await api('command',{action,command,value},command)
    if(action!=='configure')remember('')
    check()
    notice.value=label(action)+' · '+t('Saved','已保存')
    return result
  }catch(error){
    if(action==='configure')throw error
    const e=error as {status?:number}
    if(e.status&&e.status<500){remember('');throw error}
    return lookup()
  }
}
async function metrics(){
  if(!manager||!owner.site_id||!access.value?.authorized)return
  const prior=access.value
  try{
    const data:Capacity=await api('storage')
    check()
    if(prior===access.value){capacity.value=data;unknown.value=false}
  }catch(e){
    if(prior!==access.value)return
    capacity.value=undefined;unknown.value=true
    if((e as {status?:number}).status===403)report(e)
  }
}
function retain(op:'freeze'|'unfreeze'|'propose'|'approve'|'cancel'){
  const doc=order.value, record=doc?.storage
  if(!doc||!record||busy.value||dirty.value||pending.value)return
  const caption=label(op==='approve'?'vote':op==='cancel'?'revoke':op)
  const why=window.prompt([caption,doc.order_no,t('Enter a reason (1–250 characters)','请填写原因（1 至 250 个字符）')].join(' · '))?.trim()
  if(!why)return
  if(why.length>250){problem.value=t('Reason exceeds 250 characters.','原因不能超过 250 个字符。');return}
  if(op==='approve'&&!window.confirm(doc.order_no+' · '+t('The second independent approval permanently retires all originals on this order. Continue?','第二名独立主管批准后，将永久停用并清理该订单的全部原件。继续吗？')))return
  void run(async()=>{
    await send('retention',{ref:doc.order_no,operation:op,revision:doc.revision,version:record.version,reason:why})
    await read(doc.order_no,id.value)
  })
}
async function browse(page=1){
  const result=await api('orders?'+query({q:search.value,page:String(page),...(exact.value&&search.value.trim()?{exact:'1'}:{})}))
  clear();order.value=undefined;id.value='';tab.value='list';list.value=result
  await metrics()
}
async function init(){
  const data:Access=await api('access')
  close()
  access.value=data;enabled.value=data.enabled
  selected.value=[...new Set([...(data.members||[]).filter(u=>data.candidates?.includes(u)),owner.username])]
  settings.value=data.owner&&!data.authorized
  if(data.authorized){
    try{pending.value=sessionStorage.getItem(pendingKey())||pending.value}catch{/* Memory only */}
    await browse()
  }
}
async function configure(){
  if(!window.confirm(enabled.value?t('Allow selected staff to save business records?','允许所选人员写入正式业务数据？'):t('Close business access and keep all records?','关闭正式业务入口并保留全部记录？')))return
  await send('configure',{enabled:enabled.value,members:selected.value,revision:access.value!.revision})
  await init()
}
async function read(ref:string,cid=''){
  const next:Order=await api('order?'+query({ref}))
  clear()
  order.value=next
  id.value=Object.hasOwn(next.claims,cid)?cid:''
  tab.value='list'
}
function choose(cid:string){
  if(!leave())return
  clear();id.value=cid;problem.value=notice.value=''
}
function start(mode:'create'|'edit'|'import'){
  if(!leave())return
  clear();tab.value=mode;notice.value=problem.value=''
  if(mode==='edit'){
    const d=order.value!.details,l=d.lines[0]
    form.value={order_no:order.value!.order_no,product:l.product,sku:l.sku,quantity:String(l.quantity),
      unit_g:String(l.unit_g),unit_price:String(l.price_hundredths!/100),currency:d.currency!,tracking_no:d.tracking_no,carrier:d.carrier}
  }
}
function template(){
  save(new Blob(['\uFEFF'+Object.keys(blank()).join(',')+'\r\n'],{type:'text/csv;charset=utf-8'}),'ShipPilot-orders.csv')
}
function fileFrom(e:Event){
  const el=e.target as HTMLInputElement,file=el.files?.[0]
  el.value=''
  return file
}
function load(e:Event){
  const file=fileFrom(e)
  if(!file)return
  void run(async()=>{
    clear()
    if(!/\.(csv|xlsx)$/i.test(file.name)||file.size>4194304||!file.size)throw fail('BIZ_FILE')
    const input={kind:file.name.toLowerCase().endsWith('.csv')?'csv':'xlsx',content:await encode(file)}
    preview.value=await api('preview',input);sheet=input
  })
}
async function create(){
  const result=tab.value==='import'?await send('import',{...sheet,sha256:preview.value!.sha256}):await send('create',{...form.value})
  clear();search.value=''
  if(result.ref)await read(result.ref)
  else await browse()
  notice.value=t('Orders saved','已保存订单')+' · '+result.count+' · '+result.batch
}
async function change(action:string,value:unknown,cid=id.value){
  const d=order.value!
  if(['seal','approve','withdraw','cancel','undo'].includes(action)&&!window.confirm(label(action)+' · '+d.order_no+(cid?' / '+cid:'')+'?'))return
  const result=await send(action,action==='undo'?{batch:d.source.batch,reason:value}:{ref:d.order_no,claim:cid,revision:d.revision,value})
  clear()
  if(action==='undo')await browse()
  else await read(d.order_no,result.claim)
}
function upload(e:Event){
  const file=fileFrom(e)
  if(!file)return
  void run(async()=>{
    const d=order.value!,cid=id.value,rev=access.value!.revision
    paused=false;progress.value=0
    const uid=await stage(file,d,cid,rev,n=>progress.value=n,()=>{
      check()
      if(paused)throw fail('BIZ_PAUSED')
      if(order.value!==d||id.value!==cid||access.value?.revision!==rev)throw fail('BIZ_ACCESS_CHANGED')
    })
    progress.value=-1
    try{await change('attach',uid,cid)}
    catch(e){
      if(['BIZ_DIGEST','BIZ_MEDIA'].includes((e as {code?:string}).code||''))
        await api('abandon',{upload:uid}).catch(()=>{})
      throw e
    }
  },true)
}
async function download(f?:Original,view=false){
  hide()
  const d=order.value!,params={ref:d.order_no,claim:id.value,revision:String(d.revision)}
  const path=f?'original?'+query({...params,id:f.id}):'archive?'+query(params)
  const result=await binary(path,access.value!.revision,controller.signal,f?.sha256)
  check()
  if(view&&f){
    video.value=['mp4','mov'].includes(f.kind)
    showing.value=URL.createObjectURL(result.file)
  }else{
    if(!f)checksum.value=result.checksum
    save(result.file,f?f.id+'.'+f.kind:'ShipPilot-'+result.checksum.slice(0,16)+'.zip')
  }
  notice.value=t('SHA-256 verified','SHA-256 校验通过')
}
function before(e:BeforeUnloadEvent){if(dirty.value||inspectionDirty.value||busy.value){e.preventDefault();e.returnValue=true}}
async function recheck(){
  if(!access.value||busy.value||document.hidden)return
  const prev=access.value
  try{
    const next:Access=await api('access')
    if(prev===access.value&&!order.value&&!settings.value&&tab.value==='list')await metrics()
    if(prev===access.value&&(prev.revision!==next.revision||prev.authorized!==next.authorized))report(fail('BIZ_ACCESS_CHANGED'))
  }catch(e){if((e as {status?:number}).status===403)report(e)}
}
onMounted(()=>{
  void run(init)
  window.addEventListener('beforeunload',before)
  watcher=window.setInterval(recheck,30000)
  document.addEventListener('visibilitychange',recheck)
})
onUnmounted(()=>{
  controller.abort();hide();window.clearInterval(watcher)
  window.removeEventListener('beforeunload',before);document.removeEventListener('visibilitychange',recheck)
})
</script>
<template>
<div class="biz" data-verbatim data-testid="business-desk">
  <header>
    <strong>ShipPilot</strong><b class="mode">{{t('Business','正式业务')}}</b>
    <span v-if="owner.site_id" data-testid="business-tenant" style="overflow-wrap:anywhere">{{owner.tenant}} / {{owner.shop}} / {{owner.warehouse}}</span>
    <OnlineStatus v-if="hosted" business/>
    <span v-else data-testid="business-local">{{t('Local workspace','本机工作台')}}</span>
    <LanguagePicker/>
    <button v-if="access?.owner&&access.authorized" @click="leave()&&run(async()=>{const show=!settings;await init();settings=show||!access?.authorized})" data-testid="biz-settings">{{t('Access','访问设置')}}</button>
    <button :disabled="busy" @click="leave()&&emit('exit')" data-testid="biz-exit">{{owner.site_id?t('My account','我的账号'):t('Back to practice','返回演练')}}</button>
    <button data-session-exit :disabled="busy" @click="leave()&&emit('logout')">{{t('Sign out','退出登录')}}</button>
  </header>
  <main>
    <div class="row">
      <div><small>{{region.warehouse||owner.warehouse}} · {{owner.username}} · {{region.time_zone}}</small>
        <h1>{{settings?t('Business access','正式业务授权'):tab==='list'?order?.order_no||t('Business orders','正式订单'):label(tab)}}</h1>
      </div>
      <button v-if="!access||!access.authorized" :disabled="busy" @click="run(init,true)">{{t('Refresh access','刷新权限')}}</button>
      <button v-else-if="settings||order||tab!=='list'" :disabled="busy" data-testid="biz-list" @click="run(async()=>{await browse();settings=false},true)">{{t('All orders','全部订单')}}</button>
    </div>
    <div class="message" v-if="problem||notice||busy||pending">
      <strong v-if="problem" role="alert">{{problem}}</strong>
      <span role="status">{{busy?t('Working…','处理中…'):notice}}</span>
      <div class="row" v-if="progress>=0"><progress :value="progress" max="100"/>{{progress}}%
        <button @click="paused=true">{{t('Pause','暂停')}}</button>
      </div>
      <div v-if="pending&&!busy&&access?.authorized" class="row">
        {{t('Unconfirmed receipt','待核对回执')}} <code>{{pending}}</code>
        <button @click="run(async()=>{await lookup();await browse()})">{{t('Check receipt','查询回执')}}</button>
        <button @click="confirmClear">{{t('Clear reminder','移除提醒')}}</button>
      </div>
    </div>
    <fieldset :disabled="busy" :aria-busy="busy">
      <section v-if="access&&settings&&access.owner">
        <h2>{{t('Separate order and evidence records','独立订单与证据库')}}</h2>
        <p>{{t('Practice records never appear here. Only select staff authorized to handle actual records. Turning access off retains the records.','演练数据不会进入此处。请仅勾选获准处理实际业务的人员。关闭入口后仍保留记录。')}}</p>
        <label class="inline"><input type="checkbox" data-testid="biz-enable" v-model="enabled" @change="dirty=true">{{t('Enable business operations','允许正式业务操作')}}</label>
        <div class="grid">
          <label v-for="person in access.candidates" :key="person" class="inline">
            <input type="checkbox" name="staff" :value="person" :disabled="person===owner.username" v-model="selected" @change="dirty=true">{{person}}
          </label>
        </div>
        <p>{{t('Role and account changes may require renewed access. Never use a shared login.','账号和岗位变更后可能需要重新授权。请勿共用账号。')}}</p>
        <button class="primary" data-testid="biz-configure" @click="run(configure)">{{t('Save access','保存授权')}}</button>
      </section>
      <section v-else-if="access&&!access.authorized">
        <h2>{{access.enabled?t('Access required','需要授权'):t('Business mode is closed','正式业务尚未开放')}}</h2>
        <p>{{owner.site_id?t('Ask the designated supervisor to grant access.','请联系指定主管授权。'):t('Ask your supervisor for access. Use practice for training.','请联系主管授权。培训请返回演练区。')}}</p>
      </section>
      <template v-else-if="access?.authorized">
        <template v-if="tab==='list'&&!order">
          <InspectionPanel v-if="hosted&&(manager||can('risk'))" :key="access.revision" claim="" :api="api" :send="send"
            @denied="report" @open="(ref,claim)=>run(()=>read(ref,claim),true)"/>
          <p role="status" v-if="unknown">{{t('Storage status unavailable. Check again before uploading.','暂时无法查看存储状态。上传前请重新检查。')}}</p>
          <details v-if="capacity?.enabled" data-testid="vault-status">
            <summary>{{t('Original storage','原件存储')}} · {{space(capacity.used)}} / {{space(capacity.quota)}} · {{capacity.backend.toUpperCase()}}
              <strong role="status" v-for="a in capacity.alerts" :key="a"> · {{warnings[a]||a}}</strong>
            </summary>
            <progress :value="capacity.used+capacity.reserved" :max="capacity.quota" :aria-label="t('Storage used','已用空间')"/>
            <p>{{t('Reserved for uploads','上传已预留')}} {{space(capacity.reserved)}} · {{t('Available','可用')}} {{space(capacity.available)}}
              · {{capacity.days_left==null?t('No recent growth','近期无增量'):t('Estimated days left at the last 7-day rate','按近七天增量预计剩余天数')+' '+capacity.days_left}}</p>
            <p>{{t('Pending','待处理')}} {{capacity.pending}} · {{t('Failed','失败')}} {{capacity.failed}} · {{t('Last automatic backup','上次自动备份')}} {{capacity.last_backup?siteStamp(capacity.last_backup):'—'}}</p>
            <p>{{capacity.retention_days?t('Minimum retention (days)','最短保留天数')+' '+capacity.retention_days:t('Deletion is off','清理已关闭')}}</p>
            <button @click="run(metrics)">{{t('Refresh status','刷新状态')}}</button>
          </details>
          <form class="row" @submit.prevent="run(()=>browse())">
            <input type="search" name="query" v-model="search" maxlength="80" :placeholder="t('Order, tracking or exact return ID','订单号、运单号或完整退货号')" :aria-label="t('Find an order','查询订单')">
            <label><input type="checkbox" v-model="exact" data-testid="exact-order">{{t('Exact order ID','精确匹配订单号')}}</label>
            <button data-testid="biz-search">{{t('Search','查询')}}</button>
            <button type="button" v-if="desk" @click="start('create')" data-testid="biz-create">{{label('create')}}</button>
            <button type="button" class="primary" v-if="desk" @click="start('import')" data-testid="biz-import">{{label('import')}}</button>
          </form>
          <section v-if="list">
            <div class="row"><h2>{{t('Orders','订单')}} · {{list.total}}</h2>
              <button :disabled="list.page<=1" @click="run(()=>browse(list!.page-1))">{{t('Previous','上一页')}}</button>
              <span>{{list.page}}</span>
              <button :disabled="list.page*30>=list.total" @click="run(()=>browse(list!.page+1))">{{t('Next','下一页')}}</button>
            </div>
            <p v-if="!list.total">{{t('No matching business orders. Training records stay in practice.','没有匹配的正式订单。训练记录仅在演练区显示。')}}</p>
            <button v-for="item in list.items" class="item" :key="item.ref" :data-order="item.ref" @click="run(()=>read(item.ref))">
              <b>{{item.ref}}</b><span>{{item.tracking_no||'—'}}</span><span>{{label(item.state)}}</span><small>{{siteStamp(item.at)}}</small>
            </button>
          </section>
        </template>
        <section v-else-if="tab==='create'||tab==='edit'">
          <form @input="dirty=true" @submit.prevent="run(()=>tab==='edit'?change('edit',{...form}):create())">
            <div class="grid">
              <label v-for="(text,k) of labels()" :key="k">{{text}}
                <select v-if="k==='currency'" v-model="form.currency" required name="currency">
                  <option v-for="currency in region.currencies" :key="currency" :value="currency">{{currency}}</option>
                </select>
                <input v-else :name="k" v-model="form[k]" :readonly="tab==='edit'&&k==='order_no'" :required="!['tracking_no','carrier'].includes(k)"
                  :inputmode="k==='unit_price'?'decimal':['unit_g','quantity'].includes(k)?'numeric':'text'" maxlength="160">
              </label>
            </div>
            <p>{{t('Use the batch importer for an order with multiple products.','一单多种商品请使用批量导入。')}}</p>
            <button class="primary" data-testid="biz-save">{{t('Save order','保存订单')}}</button>
          </form>
        </section>
        <section v-else-if="tab==='import'">
          <h2>{{t('Check a spreadsheet','预检表格')}}</h2>
          <p>{{t('UTF-8 CSV or single-sheet XLSX, up to 4 MiB and 5,000 product rows. Store IDs as text. Use one row per SKU and whole grams. No formulas.','支持 UTF-8 CSV 或单表 XLSX，最大 4 MiB、5,000 行。编号请用文本格式，每个商品编码一行，重量填整数克，不含公式。')}}</p>
          <div class="row"><button @click="template">{{t('CSV template','下载 CSV 模板')}}</button>
            <label class="file-pick">{{t('Choose CSV or Excel','选择 CSV 或 Excel 文件')}}
              <input type="file" name="sheet" accept=".csv,.xlsx" :aria-label="t('Order file','订单文件')" @change="load">
            </label>
          </div>
          <template v-if="preview">
            <h3>{{preview.rows}} {{t('lines','行')}} · {{preview.orders.length}} {{t('orders','笔订单')}} · {{preview.errors.length}} {{t('errors','处错误')}}</h3>
            <code>{{preview.sha256}}</code>
            <div v-if="preview.errors.length" role="alert">
              <p>{{t('Nothing saved. Correct all rows before importing.','尚未写入。请修正所有错误后重新预检。')}}</p>
              <div class="scroll"><div v-for="e in preview.errors" :key="e.row+'-'+e.field">{{t('Row','行')}} {{e.row}} · {{label(e.field)}}</div></div>
            </div>
            <template v-else>
              <div class="row">
                <button :disabled="!offset" @click="offset-=20">{{t('Previous','上一页')}}</button>
                <button :disabled="offset+20>=preview.orders.length" @click="offset+=20">{{t('Next','下一页')}}</button>
                <button class="primary" data-testid="biz-commit" @click="run(create)">{{t('Confirm entire batch','确认整批导入')}}</button>
              </div>
              <details v-for="entry in preview.orders.slice(offset,offset+20)" :key="entry.order_no">
                <summary>{{entry.order_no}} · {{entry.lines.length}} SKU · {{entry.expected_g}} g · {{money(entry.total!,entry.currency!)}}</summary>
                <div>{{entry.tracking_no}} {{entry.carrier}}</div>
                <p v-for="l in entry.lines" :key="l.sku">{{l.sku}} · {{l.product}} × {{l.quantity}} · {{l.unit_g}} g · {{money(l.price_hundredths!,entry.currency!)}}</p>
              </details>
            </template>
          </template>
        </section>
        <template v-else-if="order&&leg">
          <div class="row">
            <span class="state">{{label(order.state)}} · r{{order.revision}}</span>
            <span>{{order.details.carrier}} {{order.details.tracking_no}}</span>
            <button v-if="dirty" @click="leave()&&clear()">{{t('Discard input','放弃输入')}}</button>
            <button data-testid="biz-refresh" @click="run(()=>read(order!.order_no,id),true)">{{t('Refresh order','刷新订单')}}</button>
            <button v-if="editable&&order.details.lines.length===1" @click="start('edit')">{{label('edit')}}</button>
          </div>
          <p v-if="order.expired" role="status">{{fault('VAULT_EXPIRED')}}</p>
          <section v-else-if="order.storage" data-testid="vault-policy">
            <b>{{order.storage.frozen?t('Originals on hold','原件已冻结'):t('Original retention','原件保留策略')}}</b>
            <span v-if="order.storage.frozen"> · {{order.storage.reason}}</span>
            <span v-else> · {{order.storage.retention_days?t('Minimum days','最短保留天数')+' '+order.storage.retention_days:t('Deletion is off','清理已关闭')}}</span>
            <p v-if="order.storage.request">{{t('Delete all originals','申请删除所有原件')}} · {{order.storage.request.user}} · {{order.storage.request.reason}}
               · {{t('Independent approvals','独立批准')}} {{order.storage.request.approvers.length}} / 2</p>
            <fieldset :disabled="busy||dirty||!!pending" class="row">
              <legend>{{t('Changes require a reason. A hold cancels a pending request.','变更须注明原因。冻结会撤销待审批申请。')}}</legend>
              <button v-if="manager&&can('approve')" data-testid="vault-hold" @click="retain(order.storage.frozen?'unfreeze':'freeze')">{{label(order.storage.frozen?'unfreeze':'freeze')}}</button>
              <template v-if="order.storage.request">
                <button v-if="manager&&can('approve')" @click="retain('cancel')">{{label('revoke')}}</button>
                <button v-if="manager&&can('approve')&&order.storage.request.user!==owner.username&&!order.storage.request.approvers.includes(owner.username)" @click="retain('approve')">{{label('vote')}}</button>
              </template>
              <button v-else-if="order.storage.retention_days&&!order.storage.frozen&&order.state==='SHIPPED'" @click="retain('propose')">{{label('propose')}}</button>
            </fieldset>
          </section>
          <div class="split">
            <div>
              <section>
                <div class="row"><h2>{{t('Contents','商品明细')}}</h2><b>{{order.details.expected_g}} g</b>
                  <b v-if="order.details.currency">{{money(order.details.total!,order.details.currency)}}</b>
                </div>
                <div v-for="l in order.details.lines" :key="l.sku" class="line">
                  <b>{{l.product}} × {{l.quantity}}</b><small>{{l.sku}} · {{l.unit_g}} g <span v-if="order.details.currency"> · {{money(l.price_hundredths!,order.details.currency)}}</span></small>
                </div>
                <small>{{order.source.method}} · {{order.source.by}} · {{siteStamp(order.source.at)}}</small>
                <details>
                  <summary>{{t('Source and batch','来源与批次')}}</summary>
                  <code>{{order.source.batch}}</code>
                  <p v-if="order.source.file_sha256">SHA-256 <code>{{order.source.file_sha256}}</code> · {{t('Row','行')}} {{order.source.row}}</p>
                  <form v-if="editable&&!other('cancel')" @input="mark('cancel')" @submit.prevent>
                    <label>{{t('Reason for cancellation','作废原因')}}<input v-model="batchReason" maxlength="250"></label>
                    <button :disabled="!batchReason.trim()" @click="run(()=>change('cancel',batchReason))">{{label('cancel')}}</button>
                    <button v-if="order.source.file_sha256&&manager" :disabled="!batchReason.trim()" @click="run(()=>change('undo',batchReason))">{{label('undo')}}</button>
                  </form>
                </details>
              </section>
              <section v-if="order.state==='SHIPPED'">
                <h2>{{t('Shipment and returns','发货与退货')}}</h2>
                <button class="pick" :aria-pressed="!id" @click="choose('')">{{t('Shipment','发货记录')}}</button>
                <button v-for="c in order.claims" class="pick" :key="c.claim_no" :data-claim="c.claim_no" :aria-pressed="c.claim_no===id" @click="choose(c.claim_no)">
                  {{c.claim_no}} · {{label(c.state)}}
                </button>
                <form v-if="!order.expired&&desk&&!other('claim')" @input="mark('claim')" @submit.prevent="run(()=>change('claim',note,newClaim.trim()))">
                  <label>{{t('New return ID','新退货单号')}}<input name="claim" v-model="newClaim" maxlength="80" required></label>
                  <label>{{t('Return reason','退货原因')}}<input name="reason" v-model="note" maxlength="250" required></label>
                  <button data-testid="biz-claim" :disabled="!note.trim()||!newClaim.trim()">{{label('claim')}}</button>
                </form>
              </section>
              <section v-if="order.excluded?.length">
                <details><summary>{{t('Excluded originals','已排除原件')}} · {{order.excluded.length}}</summary>
                  <p v-for="e in order.excluded" :key="e.file.id">{{e.file.claim_no||t('Shipment','发货记录')}} · {{e.by}} · {{e.reason}}<code>{{e.file.sha256}}</code></p>
                </details>
              </section>
              <section v-if="order.history">
                <details><summary>{{t('Audit history','操作记录')}} · {{order.history.length}}</summary>
                  <div class="scroll">
                    <p v-for="e in order.history" :key="e.revision">r{{e.revision}} · {{label(e.action)}} {{e.claim}}<br>
                      <small>{{e.by}} · {{siteStamp(e.at)}}</small><br>{{e.reason}}</p>
                  </div>
                </details>
              </section>
            </div>
            <div :key="order.order_no+'|'+id+'|'+order.revision">
              <section>
                <div class="row"><h2>{{id?id:t('Shipment','发货记录')}}</h2><b v-if="claim">{{label(claim.state)}}</b></div>
                <p v-if="claim?.reason">{{claim.reason}}</p>
                <h3>{{label('weight')}}</h3>
                <template v-if="leg.weight">
                  <div class="measure" data-testid="biz-net">{{leg.weight.net_g}} g
                    <small> {{leg.weight.gross_g}} − {{leg.weight.tare_g}} − {{leg.weight.other_g}}</small>
                  </div>
                  <small>{{leg.weight.by}} · {{siteStamp(leg.weight.at)}}</small>
                  <p v-if="id&&order.ship.weight">{{t('Return minus shipment','退货与发货净重差')}} · {{leg.weight.net_g-order.ship.weight.net_g}} g</p>
                </template>
                <form v-if="capture&&!other('weight')" @input="mark('weight')" @submit.prevent="run(()=>change('weight',{...weight}))">
                  <div class="grid weights">
                    <label>{{t('Gross (g)','毛重（克）')}}<input inputmode="numeric" name="gross" v-model="weight.gross_g" maxlength="9" pattern="[0-9]+" required></label>
                    <label>{{t('Packaging (g)','包装（克）')}}<input inputmode="numeric" name="tare" v-model="weight.tare_g" maxlength="9" pattern="[0-9]+" required></label>
                    <label>{{t('Other (g)','其他扣重（克）')}}<input inputmode="numeric" name="other" v-model="weight.other_g" maxlength="9" pattern="[0-9]+" required></label>
                  </div>
                  <div class="row"><b>{{t('Net','净重')}} · {{net>0?net:'—'}} g</b>
                    <button :disabled="!(net>0)" data-testid="biz-weight">{{t('Save weight','保存称重')}}</button>
                  </div>
                </form>
                <h3>{{t('Original files','原始文件')}} · {{leg.media.length}}</h3>
                <template v-if="capture">
                  <p>{{t('Use authorized, unedited files only. JPEG / PNG ≤16 MiB, MP4 / MOV ≤'+(order.videoLimitMiB??128)+' MiB and 15 min. Up to 32 files and 256 MiB per record. Select the same file to resume within 24 hours.','仅限已获授权的未编辑文件。JPEG / PNG ≤16 MiB，MP4 / MOV ≤'+(order.videoLimitMiB??128)+' MiB 且不超过 15 分钟。每次发货或退货最多 32 个文件、256 MiB。24 小时内重新选择原文件可续传。')}}</p>
                  <label class="file-pick">{{t('Choose a photo or video','选择照片或视频')}}
                    <input :disabled="dirty" type="file" name="original" accept=".jpg,.jpeg,.png,.mp4,.mov" :aria-label="label('attach')" @change="upload">
                  </label>
                </template>
                <div v-for="f in leg.media" class="line" :key="f.id">
                  <b>{{f.kind.toUpperCase()}} · {{f.width}} × {{f.height}} · {{f.bytes.toLocaleString()}} B</b>
                  <small>{{f.by}} · {{siteStamp(f.at)}}</small><code>{{f.sha256}}</code>
                  <div v-if="original&&!order.expired" class="row">
                    <button @click="run(()=>download(f,true))">{{t('Preview','预览')}}</button>
                    <button @click="run(()=>download(f))">{{t('Save original','下载原件')}}</button>
                    <button v-if="capture&&manager" @click="exclude(f)">{{label('exclude')}}</button>
                  </div>
                </div>
                <template v-if="showing">
                  <video v-if="video" controls playsinline :src="showing"/>
                  <img v-else :src="showing" :alt="t('Uploaded original','上传原件')">
                  <button @click="hide">{{t('Close preview','关闭预览')}}</button>
                </template>
                <p v-if="leg.sealed">{{t('Sealed','已封存')}} · {{leg.sealed.by}} · {{siteStamp(leg.sealed.at)}}</p>
                <button v-if="capture" class="primary" data-testid="biz-seal" :disabled="!leg.media.length||!leg.weight||dirty" @click="run(()=>change('seal',null))">{{label('seal')}}</button>
              </section>
              <InspectionPanel v-if="hosted&&!order.expired&&(manager||can('risk'))" :order="order" :claim="id"
                :key="JSON.stringify([access.revision,order.order_no,id,order.revision])" :api="api" :send="send"
                @dirty="v=>inspectionDirty=v" @denied="report"/>
              <section v-if="claim&&claim.state!=='RECEIVING'">
                <h2>{{t('Evidence review','证据复核')}}</h2>
                <div v-for="entry in [claim.review,claim.request,claim.returned,claim.withdrawn].filter(Boolean)" :key="entry!.at" class="line">
                  {{entry!.note}} <small>{{entry!.by}} · {{siteStamp(entry!.at)}}</small>
                </div>
                <div v-if="claim.archive">
                  <p>{{t('Operator-supplied files and manual weights. The signature verifies integrity, not capture conditions.','原件由人员上传，重量由人工填写。签名验证完整性，无法证明拍摄条件。')}}</p>
                  <label>{{t('Signing key fingerprint','签名公钥指纹')}}<code>{{claim.archive.fingerprint}}</code></label>
                  <label>{{t('Manifest SHA-256','清单 SHA-256')}}<code>{{claim.archive.sha256}}</code></label>
                  <button v-if="manager&&can('approve')" class="primary" data-testid="biz-export" @click="run(()=>download())">{{t('Verify and download ZIP','核验并下载 ZIP')}}</button>
                  <label v-if="checksum">ZIP SHA-256<code data-testid="biz-digest">{{checksum}}</code></label>
                </div>
                <form v-if="!order.expired&&!other('decision')&&(manager||can('risk')&&claim.state==='REVIEW'||desk&&claim.state==='REVIEWED')" @input="mark('decision')" @submit.prevent>
                  <label>{{t('Record your decision and reason','填写处理意见和依据')}}<textarea name="decision" v-model="decision" maxlength="500" rows="3"/></label>
                  <div class="row">
                    <button v-if="claim.state==='REVIEW'&&(manager||can('risk'))" :disabled="!decision.trim()" data-testid="biz-review" @click="run(()=>change('review',decision))">{{label('review')}}</button>
                    <button v-if="desk&&claim.state==='REVIEWED'" :disabled="!decision.trim()" data-testid="biz-request" @click="run(()=>change('request',decision))">{{label('request')}}</button>
                    <template v-if="manager&&can('approve')">
                      <button v-if="claim.state==='REQUESTED'" :disabled="!decision.trim()||claim.request?.by===owner.username" data-testid="biz-approve" @click="run(()=>change('approve',decision))">{{label('approve')}}</button>
                      <button v-if="['REQUESTED','REVIEWED'].includes(claim.state)" :disabled="!decision.trim()" @click="run(()=>change('return',decision))">{{label('return')}}</button>
                      <button v-if="claim.archive" :disabled="!decision.trim()" @click="run(()=>change('withdraw',decision))">{{label('withdraw')}}</button>
                    </template>
                    <p v-if="claim.request?.by===owner.username">{{t('A different supervisor must approve this request.','须由另一名主管批准本申请。')}}</p>
                  </div>
                </form>
              </section>
            </div>
          </div>
        </template>
      </template>
    </fieldset>
  </main>
</div>
</template>
<style scoped src="./business.css"></style>
