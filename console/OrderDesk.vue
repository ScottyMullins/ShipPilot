<script setup lang="ts">
import {zone,region} from './region'
import {computed, onMounted, onUnmounted, ref} from 'vue'
import {intent} from './link'
import {principal} from './identity'
import {can} from './identity'
import StepLine from './StepLine.vue'
import MiniScale from './MiniScale.vue'
import {code, journey, stamp, labels, scenarios, money, right, price, get, post, errors, type Input, type Listing, type Order, type Summary} from './orders'
import OrderDetail from './OrderDetail.vue'
import OrderForm from './OrderForm.vue'
import type {Desk} from './workbench'
import type {Lab} from './session'
import {ui} from './locale'
import OrderProof from './OrderProof.vue'

const props=defineProps<{desk:Desk,lab:Lab}>()
const evidence=ref(false)
const empty=()=>({q:'',shop:'',scenario:'',state:'',begin:'',end:''})
const view=ref<'SIM'|'DESK'>('SIM'),filters=ref(empty()),applied=ref(empty())
const summary=ref<Summary>(),list=ref<Listing>(),selected=ref<Order>()
const busy=ref(false),failure=ref(''),success=ref(''),working=ref(''),show=ref(false),pending=ref<Input>()
const seed=ref(773),day=ref(''),more=ref(false),open=ref(false),generation=ref(false)
const simulated=computed(()=>view.value==='SIM')
const pages=computed(()=>list.value?Math.ceil(list.value.total/list.value.size):0)
function fail(e:unknown){
 const reason=e instanceof Error?e.message:''
 failure.value=errors[reason.split(' ')[0]]||'无法完成请求，请检查连接并刷新。'
 return reason.includes('HTTP ')
}
function reset(){evidence.value=false;show.value=false;more.value=false;open.value=false;selected.value=undefined;filters.value=empty();applied.value=empty()}
async function load(page:number,focus?:number) {
 const opts=simulated.value?{...applied.value,q:stored(applied.value.q)}:{q:applied.value.q}
 const found=await get<Listing>('list',{source:view.value,page:String(page),...opts})
 list.value=found
 const id=focus||found.items[0]?.id
 selected.value=id?await get<Order>('detail',{source:view.value,id:String(id)}):undefined
}
async function sync(page=1,focus?:number){
 summary.value=await get<Summary>('summary')
 if(!day.value)day.value=summary.value.day
 if(simulated.value&&!summary.value.ready){list.value=undefined;selected.value=undefined;return}
 await load(page,focus)
}
async function run(f:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;failure.value='';success.value=''
 try{await f()}catch(e){fail(e)}finally{busy.value=false;working.value=''}
}
function refresh(){
 const id=selected.value?.id
 void run(()=>sync(list.value?.page||1,id))
}
function source(v:'SIM'|'DESK'){
 if(busy.value||pending.value)return
 reset();view.value=v;list.value=undefined;void run(()=>sync())
}
function query(page=1,submit=false){
 if(busy.value)return
 open.value=false;evidence.value=false;selected.value=undefined;list.value=undefined
 if(submit)applied.value={...filters.value}
 void run(()=>load(page))
}
function select(id:number){
 if(busy.value)return
 void run(async()=>{
   evidence.value=false
   selected.value=undefined
   selected.value=await get<Order>('detail',{source:view.value,id:String(id)})
   open.value=true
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
function submit(input:{action:string,[k:string]:unknown}){
 if(pending.value||busy.value||!simulated.value)return
 pending.value={...input,command_id:crypto.randomUUID()}
 void commit()
}
function commit(){
 const command=pending.value
 if(!command||busy.value)return
 if(!simulated.value){reset();view.value="SIM"}
 return run(async()=>{
   working.value=command.action
   const owner=principal.value
   try{
    const held={body:command,key:command.command_id,ref:''}
    if(props.lab.recovery)await intent('orders','stage',held)
    if(principal.value!==owner)throw Error('LOGIN_REQUIRED')
    const result=await post(command)
    if(principal.value!==owner)return
    if(props.lab.recovery)await intent('orders','clear',held)
    pending.value=undefined
    success.value=(result.replayed?'已核对原提交，未重复执行。':'')+labels[command.action]+'成功'+(result.oid?' · '+code(result.oid):'')
    if(command.action==='create'||command.action==='generate')reset()
    if(command.action!=='create'&&command.action!=='generate'&&result.oid){
      // Keep the updated order visible even when its status left the filtered queue.
      filters.value={...empty(),q:code(result.oid)}
      applied.value={...filters.value}
    }
    open.value=!!result.oid
    selected.value=undefined;list.value=undefined;show.value=false
    await sync(1,result.oid)
   }catch(e){
    if(principal.value!==owner)return
    const message=String(e)
    fail(e)
    if(props.lab.recovery && message.includes('RECOVERY_BUSY')){
     pending.value=(await intent('orders','load'))?.body as Input|undefined
    }else if(/HTTP 4(00|03|04|09|22)\b/.test(message)){
     if(props.lab.recovery)await intent('orders','clear',{body:command,key:command.command_id,ref:''})
     pending.value=undefined
    }
   }
 })
}
function warnOnClose(event:BeforeUnloadEvent){
 if(props.lab.recovery&&(pending.value||show.value)){event.preventDefault();event.returnValue=true}
}
onUnmounted(()=>window.removeEventListener('beforeunload',warnOnClose))
onMounted(async()=>{
 window.addEventListener('beforeunload',warnOnClose)
 if(props.lab.recovery){
   busy.value=true
   try{pending.value=(await intent('orders','load'))?.body as Input|undefined}
   catch(e){fail(e)}
   finally{busy.value=false}
 }
 refresh()
})
</script>

<template>
<section class="trade" data-testid="orders" :aria-busy="busy">
 <header class="trade-head">
  <div class="trade-tabs" aria-label="订单来源">
   <button :disabled="busy" :aria-pressed="simulated" data-testid="trade-sim" @click="source('SIM')">模拟经营</button>
   <button :disabled="busy" :aria-pressed="!simulated" data-testid="trade-desk" @click="source('DESK')">工位订单 {{summary?.desk??''}}</button>
  </div>
  <button :disabled="busy" @click="refresh" data-testid="trade-refresh">刷新</button>
  <button v-if="simulated&&summary?.ready&&right('service')" :disabled="busy||!!pending" @click="show=!show" data-testid="trade-new" class="primary">{{show?'收起表单':'模拟下单'}}</button>
 </header>
 <p v-if="failure" class="bad" role="alert">{{failure}}</p>
 <p v-if="success" class="good" role="status" data-testid="trade-ok">{{success}}</p>
 <p v-if="pending&&!busy" class="bad">提交结果尚未确认。请勿重复登记。<button @click="commit" data-testid="trade-retry">用原编号重试</button></p>
 <p v-if="busy" role="status" class="progress">{{working==='generate'?'正在生成并校验 180 天经营数据，请等待完成后再操作工位。':'正在核对订单…'}}</p>
 <template v-if="summary">
  <div v-if="simulated&&!summary.ready" class="init">
   <h2>准备模拟经营数据</h2>
   <p>5 家虚拟店铺，200 个商品规格，3 万名客户与 30 名模拟员工。系统将一次性生成 **10 万笔订单、1 万笔售后**，**保留原有工位记录**。</p>
   <form v-if="can('manage')" @submit.prevent="submit({action:'generate',seed,end_day:day})">
    <label>历史截止日期<input v-model="day" type="date" min="2020-01-01" :max="summary.day" required></label>
    <label>样本种子<input v-model.number="seed" type="number" min="1" max="999999" required></label>
    <label class="consent"><input type="checkbox" v-model="generation" data-testid="trade-accept" required>已确认工位空闲，仅写入当前演练库</label>
    <button class="primary" data-testid="trade-generate" :disabled="busy||!generation||!!pending">生成 10 万笔订单</button>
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
   <OrderForm v-if="show&&simulated" :summary="summary" :disabled="busy||!!pending" @create="submit"/>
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
      <button v-for="row in list.items" :key="row.id" :aria-pressed="row.id===selected?.id" :disabled="busy" class="entry" @click="select(row.id)">
       <span><b class="number">{{simulated?code(row.id):row.id}}</b><b v-if="simulated&&money()" class="number">{{price(row.cents,list.currency||summary.currency)}}</b></span>
       <span v-if="simulated">{{known(row.product)}} · 共 {{row.units}} 件<span v-if="row.out_g!=null&&row.back_g!=null" class="tilt" :class="{warn:row.out_g!==row.back_g}"><MiniScale :out="row.out_g" :back="row.back_g"/>{{gap(row.back_g-row.out_g)}}</span></span>
       <span v-if="simulated"><StepLine small :steps="journey(row,row.stage?{stage:row.stage,kind:row.kind}:undefined)"/><strong :class="{warn:!!row.reason&&row.stage!=='REVIEWED'||row.state==='WAIT'}">{{scenarios[row.reason||'']||labels[row.state]}}</strong></span>
       <span><small>{{simulated?shopName(row.shop):'工位订单'}}</small> <small>{{stamp(row.ordered)}}</small></span>
      </button>
     </div>
    </div>
    <div class="document" v-if="selected">
     <button class="mobile-back" @click="open=false" data-testid="trade-back">返回列表</button>
     <div class="dossier-tabs" aria-label="查看订单内容">
       <button type="button" data-testid="order-info" :aria-pressed="!evidence" @click="evidence=false">订单明细</button>
       <button type="button" data-testid="order-evidence" :aria-pressed="evidence" :disabled="busy||!!pending" @click="evidence=true;open=true">原片与售后证据</button>
     </div>
     <OrderProof v-if="evidence" :key="view+selected.id" :source="view" :desk="desk" :order="selected" :lab="lab" @changed="refresh"/>
     <OrderDetail v-else :key="String(selected.id)+':'+selected.revision" :simulated="simulated" :order="selected"
       :disabled="busy||!!pending" :shop="simulated?shopName(selected.shop):String(ui('SHOP-A'))" @act="submit" @jump="select"/>
    </div>
   </div>
  </template>
 </template>
 <p class="notice">仅供隔离演练，复核**不会触发真实退款**。 <small data-testid="trade-region" data-verbatim>{{summary?.currency||region.currency}} · {{zone}}</small></p>
</section>
</template>
<style src="./orders.css"></style>
