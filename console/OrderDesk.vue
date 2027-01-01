<script setup lang="ts">
import {zone,region,pendingRegion,regionBlocked,reviewBusy,reviewProblem,refreshRegion,settingsIntent,settingsBusy} from './region'
import {primeReceipts,restoreHostedOrder,receiptChange,saveOnce,outstanding,checkReceipt,closeMissing} from './receipts'
import type {Ticket} from './receiptMatch'
import {computed, onMounted, onBeforeUnmount, ref, watch} from 'vue'
import {can,principal} from './identity'
import {claims,displayId,initialCase,keyOf,preview} from './orderCases'
import type {OrderId} from './orders'
import StepLine from './StepLine.vue'
import MiniScale from './MiniScale.vue'
import {code, journey, stamp, labels, scenarios, money, right, price, get, errors, type Input, type Listing, type Order, type Summary} from './orders'
import OrderDetail from './OrderDetail.vue'
import OrderForm from './OrderForm.vue'
import type {Desk} from './workbench'
import type {Lab} from './session'
import {ui,language} from './locale'
import OrderProof from './OrderProof.vue'

const props=defineProps<{desk:Desk,lab:Lab}>()
const evidence=ref(false)
const empty=()=>({q:'',shop:'',scenario:'',state:'',begin:'',end:''})
const view=ref<'SIM'|'DESK'>('SIM'),filters=ref(empty()),applied=ref(empty())
const summary=ref<Summary>(),list=ref<Listing>(),selected=ref<Order>()
const busy=ref(false),failure=ref(''),success=ref(''),working=ref(''),show=ref(false),pending=ref<'orders'|'dossier'>()
const ready=ref(false),blocked=ref(false)
const noWrite=computed(()=>!!settingsIntent.value||settingsBusy.value||!ready.value||blocked.value||!!pending.value||!!pendingRegion.value||reviewBusy.value||!!reviewProblem.value)
const en=computed(()=>language.value==='en')
let originalOrder:Ticket|undefined
function observe(){
 try{
   pending.value=originalOrder||outstanding('orders')?'orders':outstanding('dossier')?'dossier':undefined
   blocked.value=false
 }catch{blocked.value=true}
}
watch(receiptChange,observe,{flush:'sync'})
let alive=true
const seed=ref(773),day=ref(''),more=ref(false),open=ref(false),generation=ref(false)
const simulated=computed(()=>view.value==='SIM')
const pages=computed(()=>list.value?Math.ceil(list.value.total/list.value.size):0)
const cid=ref(''),proofLocked=ref(false)
watch([pending,blocked,proofLocked],()=>{regionBlocked.value=!!pending.value||blocked.value||proofLocked.value},{flush:'sync'})
const active=computed(()=>selected.value&&claims(view.value,selected.value)?.get(cid.value))
const entries=computed(()=>list.value?.items.map(row=>{
 if(!simulated.value)return row
 const owner=selected.value?.id===row.id?selected.value:undefined
 return preview(row,owner,owner?active.value:undefined,view.value)
}))
const child=ref<{mayLeave:()=>boolean}>()
const basket=ref<{mayLeave:()=>boolean}>()
const mayLeave=()=>!proofLocked.value&&(child.value?.mayLeave()??true)
let sequence=0
function clearSelection(){
 sequence++;selected.value=undefined;cid.value='';evidence.value=false;proofLocked.value=false
}
watch([principal,()=>props.desk],()=>{
 originalOrder=undefined
 clearSelection();summary.value=undefined;list.value=undefined
},{deep:true,flush:'sync'})
onBeforeUnmount(()=>{sequence++;alive=false;if(principal.value)regionBlocked.value=!!pending.value||blocked.value})
function choose(id:string){
 const item=selected.value&&claims(view.value,selected.value)?.get(id)
 cid.value=item&&item.state!=='CANCELLED'?id:''
}
async function read<T>(path:string,params?:Record<string,string>){
 const current=region.value
 const record=await get<T&{region_revision?:number}>(path,params)
 if(record.region_revision!==undefined&&record.region_revision!==current.revision){
   void refreshRegion()
   throw Error('STALE_REGION')
 }
 if(current!==region.value)throw Error('STALE_REGION')
 return record
}
async function readOrder(id:OrderId,token:number,hint?:OrderId|null,preserve=false){
 const source=view.value
 if(!keyOf(source,id))throw Error('ORDER_CHANGED')
 const order=await read<Order>('detail',{source,id:String(id)})
 if(token!==sequence||source!==view.value)return
 if(order?.id!==id||!Array.isArray(order.cases)||order.cases.some(c=>!c||typeof c!=='object'))throw Error('ORDER_CHANGED')
 const keep=preserve&&selected.value?.id===order.id
 selected.value=order
 if(keep)choose(cid.value)
 else cid.value=initialCase(source,order,hint)
}
function fail(e:unknown){
 const reason=e instanceof Error?e.message:''
 failure.value=reason==='STALE_REGION'?(en.value?'Warehouse settings changed. Review settings, then refresh orders.':'仓库设置已变更，请核对设置并刷新订单。'):errors[reason.split(' ')[0]]||'无法完成请求，请检查连接并刷新。'
 return reason.includes('HTTP ')
}
function reset(){clearSelection();show.value=false;more.value=false;open.value=false;filters.value=empty();applied.value=empty()}
async function load(page:number,focus?:OrderId,claim?:OrderId,token=++sequence) {
 const opts=simulated.value?{...applied.value,q:stored(applied.value.q)}:{q:applied.value.q}
 const found=await read<Listing>('list',{source:view.value,page:String(page),...opts})
 if(token!==sequence)return
 list.value=found
 const id=focus??found.items[0]?.id
 if(id===undefined){clearSelection();return}
 const row=found.items.find(r=>r.id===id)
 await readOrder(id,token,claim??row?.case_id,claim==null)
}
async function sync(page=1,focus?:OrderId,claim?:OrderId){
 const token=++sequence
 const data=await read<Summary>('summary')
 if(token!==sequence)return
 summary.value=data
 if(!day.value)day.value=summary.value.day
 if(simulated.value&&!summary.value.ready){list.value=undefined;clearSelection();return}
 await load(page,focus,claim,token)
}
async function run(f:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;failure.value='';success.value=''
 try{await f()}catch(e){fail(e)}finally{busy.value=false;working.value=''}
}
function refresh(internal=false){
 if(internal!==true&&!mayLeave())return
 const id=selected.value?.id
 void run(async()=>{
   try{await sync(list.value?.page||1,id)}
   catch(e){if((e as Error).message!=='STALE_REGION'){clearSelection();list.value=undefined}throw e}
 })
}
function source(v:'SIM'|'DESK'){
 if(busy.value||pending.value||!mayLeave()||basket.value?.mayLeave()===false)return
 reset();view.value=v;list.value=undefined;void run(()=>sync())
}
function query(page=1,submit=false){
 if(busy.value||!mayLeave())return
 open.value=false;clearSelection();list.value=undefined
 if(submit)applied.value={...filters.value}
 void run(()=>load(page))
}
function select(id:OrderId,claim?:OrderId){
 if(busy.value||!mayLeave())return
 void run(async()=>{
   const same=selected.value?.id===id
   if(!same)clearSelection()
   evidence.value=false
   try{await readOrder(id,++sequence,claim??list.value?.items.find(r=>r.id===id)?.case_id,same&&claim==null)}
   catch(e){clearSelection();throw e}
   open.value=!!selected.value
 })
}
const gap=(n:number)=>n?(n<0?'少 ':'多 ')+Math.abs(n).toLocaleString(region.value.locale)+' g':'重量一致'
// The simulated shops and products are written in Chinese. Their English comes from the catalog, whole names only.
const known=(name?:string)=>String(ui(name||'',false))
function shopName(id:number){return known(summary.value?.shops?.find(s=>s.id===id)?.name)}
// In English people type "Fuji". The ledger keeps the Chinese names, so it is asked for every product that fits.
function stored(q:string){
 const names=summary.value?.skus?.map(s=>s.name).filter(n=>known(n)!==n&&known(n).toLowerCase().includes(q.toLowerCase()))
 return q&&names?.length?[...new Set(names)].join('|'):q
}
function toggleBasket(){
 if(!show.value||basket.value?.mayLeave()!==false)show.value=!show.value
}
function submit(input:{action:string,[k:string]:unknown}){
 if(noWrite.value||busy.value||!simulated.value||proofLocked.value)return
 if(input.action==='create'&&!mayLeave())return
 if(input.action!=='create'&&basket.value?.mayLeave()===false)return
 const command={...input,region_revision:region.value.revision,command_id:crypto.randomUUID()}
 void commit('orders',command)
}
function commit(area:'orders'|'dossier',command?:Input){
 if(busy.value||(!command&&pending.value!==area))return
 const owner=principal.value
 return run(async()=>{
   working.value=command?.action||''
   regionBlocked.value=true
   try{
    const own=originalOrder
    const result=command?await saveOnce(area,command,props.lab.recovery,t=>{originalOrder=t}):
      await checkReceipt(area,props.lab.recovery,own)
    if(!alive||owner!==principal.value)return
    originalOrder=undefined
    observe()
    // A shared receipt can belong to another tab. A read-only check must
    // not navigate away from this tab's basket or open evidence editor.
    const keepEditor=!command&&(evidence.value||(!own&&show.value))
    if(area==='dossier'){
      success.value=en.value?'Original evidence action confirmed. Review the updated record.':'原证据操作已核实，请查看更新后的记录。'
      if(!keepEditor)await sync(list.value?.page||1,selected.value?.id)
      return
    }
    const oid=typeof result.oid==='number'?result.oid:undefined
    const action=result.action
    success.value=(result.replayed?'已核对原提交，未重复执行。':'')+labels[action]+'成功'+(oid?' · '+code(oid):'')
    if(keepEditor)return
    reset();view.value='SIM'
    if(action!=='create'&&action!=='generate'&&oid){
      filters.value={...empty(),q:code(oid)}
      applied.value={...filters.value}
    }
    open.value=!!oid
    list.value=undefined
    await sync(1,oid,result.cid??undefined)
   }catch(e){
    if(!alive||owner!==principal.value)return
    observe()
    const reason=(e as Error).message
    if(reason.startsWith('STALE_REGION'))await refreshRegion()
    if(reason==='RECEIPT_LOCAL')blocked.value=true
    if(reason.startsWith('RECOVERY_BUSY')){
      try{await restoreHostedOrder();observe()}catch{blocked.value=true}
    }
    if(pending.value){
      failure.value=en.value?'No confirmation yet. Check the original action before continuing.':'尚未确认，请先核对原操作。'
    }else if(reason.startsWith('STALE_REGION')){
      failure.value=en.value?'Warehouse settings changed. Review your draft before saving.':'仓库设置已变更，请复核草稿再保存。'
    }else fail(e)
   }finally{
    if(alive&&owner===principal.value)regionBlocked.value=!!pending.value||blocked.value||proofLocked.value
   }
 })
}
function retirePending(){
 const area=pending.value
 if(!area||busy.value)return
 void run(async()=>{
  try{
   if(await closeMissing(area,en.value,props.lab.recovery,originalOrder)){
    originalOrder=undefined
    success.value=en.value?'Unsent request closed. Review the draft before submitting.':'未入账请求已关闭，提交前请核对草稿。'
   }
  }catch{
   failure.value=en.value?'Could not close this request. Check the original action.':'无法关闭此请求，请核对原操作。'
  }finally{
   if(alive){observe();regionBlocked.value=!!pending.value||blocked.value||proofLocked.value}
  }
 })
}
function warnOnClose(event:BeforeUnloadEvent){
 if(props.lab.recovery&&(pending.value||show.value)){event.preventDefault();event.returnValue=true}
}
onBeforeUnmount(()=>window.removeEventListener('beforeunload',warnOnClose))
onMounted(async()=>{
 window.addEventListener('beforeunload',warnOnClose)
 try{
  await primeReceipts()
  if(!alive)return
  if(props.lab.recovery)await restoreHostedOrder()
  observe()
  ready.value=true
 }
 catch{blocked.value=true}
 if(alive)refresh()
})
</script>

<template>
<section class="trade" data-testid="orders" :aria-busy="busy||(!ready&&!blocked)">
 <header class="trade-head">
  <div class="trade-tabs" aria-label="订单来源">
   <button :disabled="busy" :aria-pressed="simulated" data-testid="trade-sim" @click="source('SIM')">模拟经营</button>
   <button :disabled="busy" :aria-pressed="!simulated" data-testid="trade-desk" @click="source('DESK')">工位订单 {{summary?.desk??''}}</button>
  </div>
  <button :disabled="busy||proofLocked" @click="refresh()" data-testid="trade-refresh">刷新</button>
  <button v-if="simulated&&summary?.ready&&right('service')" :disabled="busy||!!pending" @click="toggleBasket" data-testid="trade-new" class="primary">{{show?'收起表单':'模拟下单'}}</button>
 </header>
 <p v-if="failure" class="bad" role="alert">{{failure}}</p>
 <p v-if="success" class="good" role="status" data-testid="trade-ok">{{success}}</p>
 <p v-if="blocked" role="alert" class="bad" data-verbatim>{{en?'Cannot verify saved actions on this device. Keep this profile and contact a supervisor.':'无法检查本机待核对操作，请保留当前环境并联系主管。'}}</p>
 <p v-if="pending&&!busy&&!(evidence&&proofLocked)" class="bad" role="alert" data-verbatim>
   {{en?'Confirmation pending. Do not submit again.':'提交结果待核对，请勿重复提交。'}}
   <button @click="commit(pending)" data-testid="trade-retry">{{en?'Check original action':'核对原操作'}}</button>
   <button @click="retirePending" data-testid="trade-close">{{en?'Close unsent request':'关闭未入账请求'}}</button>
 </p>
 <p v-if="busy" role="status" class="progress">{{working==='generate'?'正在生成并校验 180 天经营数据，请等待完成后再操作工位。':'正在核对订单…'}}</p>
 <template v-if="summary">
  <div v-if="simulated&&!summary.ready" class="init">
   <h2>准备模拟经营数据</h2>
   <p>5 家虚拟店铺，200 个商品规格，3 万名客户与 30 名模拟员工。系统将一次性生成 **10 万笔订单、1 万笔售后**，**保留原有工位记录**。</p>
   <form v-if="can('manage')" @submit.prevent="submit({action:'generate',seed,end_day:day})">
    <label>历史截止日期<input v-model="day" type="date" min="2020-01-01" :max="summary.day" required></label>
    <label>样本种子<input v-model.number="seed" type="number" min="1" max="999999" required></label>
    <label class="consent"><input type="checkbox" v-model="generation" data-testid="trade-accept" required>已确认工位空闲，仅写入当前演练库</label>
    <button class="primary" data-testid="trade-generate" :disabled="busy||!generation||noWrite">生成 10 万笔订单</button>
   </form>
   <p v-else>请联系**仓库主管首次生成数据**，或切换到工位订单。</p>
  </div>
  <template v-else>
   <div v-if="simulated" class="trade-meta" data-testid="trade-count">
    <b>{{summary.orders.toLocaleString(region.locale)}} 笔订单</b>
    <span>{{summary.cases.toLocaleString(region.locale)}} 笔售后</span>
    <button class="plain" :class="{due:summary.pending}" :disabled="busy" @click="filters={...empty(),state:'PENDING'};query(1,true)">{{summary.pending.toLocaleString(region.locale)}} 笔待处理</button>
    <details><summary>经营概况</summary>
     <p>截至 {{summary.end_day}} 的 180 天历史，种子 {{summary.seed}}。后续手动单独立追加。包含 {{summary.skus.length}} 个 SKU、{{summary.buyers}} 名客户、{{summary.staff}} 名模拟员工。</p>
     <div v-for="s in summary.shops" :key="s.id">{{known(s.name)}}　{{`${s.orders.toLocaleString(region.locale)} 单`}}　{{price(s.cents,summary.currency)}}</div>
     <details v-if="summary.audit"><summary>最近操作</summary>
      <p v-for="(ev,i) in summary.audit" :key="i">{{stamp(ev.stamp)}}　{{ev.actor}}　{{labels[ev.action]}} {{ev.oid?code(ev.oid):''}}</p>
     </details>
    </details>
   </div>
   <p v-else>当前账号所属店铺的工位订单。**只读查询**，物流单号**仅显示尾号**。未采集的金额和重量留空。</p>
   <OrderForm ref="basket" v-if="show&&simulated" :summary="summary" :disabled="busy||noWrite" @create="submit"/>
   <form class="trade-search" @submit.prevent="query(1,true)">
    <input type="search" v-model.trim="filters.q" aria-label="按单号或商品查找" data-testid="trade-q" maxlength="100" :placeholder="simulated?'单号、回执、采集编号、SKU、批次或品名':'订单号、外部单号、运单号、退货号或回执'">
    <template v-if="simulated">
     <select v-model="filters.shop" aria-label="店铺" data-testid="trade-shop"><option value="">全部店铺</option><option v-for="s in summary.shops" :key="s.id" :value="String(s.id)">{{known(s.name)}}</option></select>
     <select v-model="filters.state" aria-label="订单进度" data-testid="trade-state"><option value="">全部进度</option><option v-for="s in ['WAIT','SHIPPED','SIGNED','AFTER','PENDING','MANUAL']" :key="s" :value="s">{{labels[s]}}</option></select>
     <select v-model="filters.scenario" data-testid="trade-scenario" aria-label="售后场景"><option value="">全部场景</option><option v-for="(name,key) in scenarios" :key="key" :value="key">{{name}}</option></select>
     <button type="button" :aria-expanded="more" @click="more=!more">日期{{filters.begin||filters.end?' ✓':''}}</button>
    </template>
    <button class="primary" :disabled="busy" data-testid="trade-find">查单</button>
    <button class="plain" type="button" :disabled="busy" data-testid="trade-reset" @click="filters=empty();query(1,true)">清空</button>
    <div v-if="more&&simulated" class="range"><label>下单自<input type="date" v-model="filters.begin" :max="filters.end"></label>
      <label>至<input type="date" v-model="filters.end" :min="filters.begin"></label></div>
   </form>
   <div v-if="list" class="trade-split" :class="{opened:open&&selected}">
    <div class="register">
     <div class="pager">
      <b data-testid="trade-total">{{`${list.total.toLocaleString(region.locale)} 笔`}}</b>
      <span v-if="pages">{{list.page}} / {{pages}}</span>
      <button :disabled="busy||list.page===1" @click="query(list.page-1)" data-testid="trade-prev">上一页</button>
      <button :disabled="busy||list.page>=pages" @click="query(list.page+1)" data-testid="trade-next">下一页</button>
     </div>
     <div class="entries" data-testid="trade-list">
      <p v-if="!list.total" class="empty">{{simulated?'没有符合条件的订单。请检查筛选条件或编号。':'没有匹配的工位记录。'}} </p>
      <button v-for="row in entries" :key="row.id" :aria-pressed="row.id===selected?.id" :disabled="busy||proofLocked" class="entry" @click="select(row.id)">
       <span><b class="number">{{displayId(view,row.id,'MO-')}}</b><b v-if="simulated&&money()" class="number">{{price(row.cents,list.currency)}}</b></span>
       <small v-if="row.case_id!=null" class="number" data-testid="trade-preview-case">{{displayId(view,row.case_id,'MA-')}}</small>
       <span v-if="simulated">{{known(row.product)}} · 共 {{row.units}} 件<span v-if="row.out_g!=null&&row.back_g!=null" class="tilt" :class="{warn:row.out_g!==row.back_g}"><MiniScale :out="row.out_g" :back="row.back_g"/>{{gap(row.back_g-row.out_g)}}</span></span>
       <span v-if="simulated"><StepLine small :steps="journey(row,row.stage?{stage:row.stage,kind:row.kind}:undefined)"/><strong :class="{warn:!!row.reason&&row.stage!=='REVIEWED'||row.state==='WAIT'}">{{scenarios[row.reason||'']||labels[row.state]}}</strong></span>
       <span><small>{{simulated?shopName(row.shop):'工位订单'}}</small> <small>{{stamp(row.ordered)}}</small></span>
      </button>
     </div>
    </div>
    <div class="document" v-if="selected">
     <button class="mobile-back" @click="open=false" data-testid="trade-back">返回列表</button>
     <div class="dossier-tabs" aria-label="查看订单内容">
       <button type="button" data-testid="order-info" :aria-pressed="!evidence" :disabled="busy||proofLocked" @click="evidence&&mayLeave()&&(evidence=false)">订单明细</button>
       <button type="button" data-testid="order-evidence" :aria-pressed="evidence" :disabled="busy||!!pending" @click="if(!evidence&&mayLeave()){evidence=true;open=true}">原片与售后证据</button>
     </div>
     <OrderProof v-if="evidence" ref="child" :key="view+selected.id" :source="view" :desk="desk" :order="selected" :lab="lab"
       :cid="cid" :disabled="busy||noWrite" @choose="choose" @changed="refresh(true)" @locked="proofLocked=$event"/>
     <OrderDetail v-else ref="child" :key="view+String(selected.id)+':'+selected.revision" :cid="cid" @choose="choose" :simulated="simulated" :order="selected"
       :disabled="busy||noWrite" :shop="simulated?shopName(selected.shop):String(ui('SHOP-A'))" @act="submit" @jump="select"/>
    </div>
   </div>
  </template>
 </template>
 <p class="notice">仅供隔离演练，复核**不会触发真实退款**。 <small data-testid="trade-region" data-verbatim>{{summary?.currency||region.currency}} · {{zone}}</small></p>
</section>
</template>
<style src="./orders.css"></style>
