<script setup lang="ts">
import {region,wholeUnits,carrierName} from './region'
import {computed,ref} from 'vue'
import {code,journey,sku,labels,stamp,scenarios,clues,price,right,type Order,type OrderId} from './orders'
import {claims,displayId,keyOf,physical} from './orderCases'
import Rich from './Rich.vue'
import Scale from './Scale.vue'
import SiteName from './SiteName.vue'
import StepLine from './StepLine.vue'
import WeightParts from './WeightParts.vue'
import {ui,language} from './locale'
const props=defineProps<{order:Order,simulated:boolean,shop?:string,disabled:boolean,cid:string}>()
const emit=defineEmits<{act:[v:{action:string,[k:string]:unknown}],jump:[id:number,cid:OrderId],choose:[cid:string]}>()
const source=props.simulated?'SIM':'DESK'
const en=computed(()=>language.value==='en')
const selected=computed(()=>claims(source,props.order)?.get(props.cid))
const unresolved=computed(()=>!!props.order.cases.length&&!selected.value)
const blocked=computed(()=>props.disabled||unresolved.value)
const carrier=ref(region.value.carriers[0])
const carrierValid=computed(()=>region.value.carriers.includes(carrier.value))
const carrierEdited=ref(false)
const scenario=ref('ONLY'),amount=ref(''),gross=ref<number>(),wrap=ref<number>(),other=ref(0),condition=ref('待核实')
const net=computed(()=>gross.value===undefined||wrap.value===undefined?undefined:gross.value-wrap.value-other.value)
function mayLeave(){
 const dirty=amount.value||scenario.value!=='ONLY'||gross.value!=null||wrap.value!=null||other.value!==0||condition.value!=='待核实'||carrierEdited.value
 return !dirty||window.confirm(en.value?'Discard your unsaved changes to this order?':'放弃这笔订单未保存的修改？')
}
defineExpose({mayLeave})
function pick(event:Event){
 const input=event.target as HTMLSelectElement
 if(props.disabled||!mayLeave()){input.value=props.cid;return}
 gross.value=wrap.value=undefined;other.value=0;condition.value='待核实'
 emit('choose',input.value)
}
function act(action:string,fields:Record<string,unknown>={}){
 if(!props.simulated||blocked.value||('cid' in fields&&fields.cid!==selected.value?.id))return
 emit('act',{action,oid:props.order.id,revision:props.order.revision,...fields})
}
function receive(cid:OrderId){act('receive',{cid,gross:gross.value,wrap:wrap.value,condition:condition.value,other:other.value})}
const whole=computed(()=>wholeUnits(props.order.currency||region.value.currency))
const comma=computed(()=>new Intl.NumberFormat(region.value.locale).format(1.5).includes(','))
const pattern=computed(()=>whole.value?'[0-9]{1,9}':'[0-9]{1,7}([.,][0-9]{1,2})?')
function claim(){
 if(!new RegExp('^'+pattern.value+'$').test(amount.value))return
 const [a,b='']=amount.value.split(/[.,]/)
 act('claim',{scenario:scenario.value,cents:Number(a)*100+Number(b.padEnd(2,'0'))})
}
const returned=computed(()=>selected.value&&physical(selected.value)?selected.value.net:null)
const scaleLabel=computed(()=>{
 const name=displayId(source,selected.value!.id,'MA-')
 const diff=returned.value!-props.order.net
 return name+' · '+props.order.net+' g → '+returned.value+' g · Δ '+(diff>0?'+':'')+diff+' g'
})
const total=computed(()=>props.order.lines.reduce((n,l)=>n+l.quantity*l.grams,0))
</script>
<template>
<article data-testid="trade-detail">
 <header><div><small>{{shop}} · {{stamp(order.ordered)}}</small>
  <h2 data-testid="trade-code">{{displayId(source,order.id,'MO-')}}</h2></div>
  <strong class="state" :class="{warn:simulated&&order.state==='WAIT'}">{{simulated?labels[order.state]:'工位记录 · 只读'}}</strong>
 </header>
 <label v-if="order.cases.length&&claims(source,order)" class="pick-case">
  {{en?'Service case':'售后单'}}
  <select data-testid="trade-case-select" :value="cid" :disabled="disabled" @change="pick">
   <option v-if="!selected" value="" disabled>{{en?'Select a case':'选择售后单'}}</option>
   <option v-for="item in order.cases" :key="item.id" :value="keyOf(source,item.id)" :disabled="item.state==='CANCELLED'">
    {{displayId(source,item.id,'MA-')}} · {{item.state==='CANCELLED'?(en?'Cancelled':'已取消'):physical(item)?(en?'Return':'实物退回'):(en?'Refund only':'仅退款')}}
   </option>
  </select>
 </label>
 <p v-if="unresolved" role="alert" data-testid="trade-unresolved">{{en?'Case not confirmed. Check the order and select an active case.':'售后归属待核对。请核对订单并选择有效售后单。'}}</p>
 <template v-if="!simulated">
  <h3>包裹明细</h3>
  <p v-if="!order.lines.length">尚未登记包裹</p>
  <p v-for="(line,i) in order.lines" :key="i"><span>{{line.carrier&&carrierName(line.carrier)}}</span> · 尾号 {{line.tail}} · {{line.name}} {{line.sku}} × {{line.quantity}}　{{line.batch}}</p>
  <h3>退货和留证</h3>
  <p v-if="!order.cases.length&&!order.evidence?.length">暂无关联的退货单或留证。</p>
  <p v-if="selected">{{selected.id}} · {{selected.kind}} · {{selected.state}}</p>
  <h3 v-if="order.evidence?.length">{{en?'Order shipping evidence':'订单发货原片'}}</h3>
  <p v-for="(item,i) in order.evidence" :key="i"><SiteName :code="item.station"/> · {{item.integrity}} · {{item.completeness}}</p>
 </template>
 <template v-else>
  <StepLine class="journey" :steps="journey(order,selected?{stage:selected.state,kind:selected.kind,opened:selected.opened,arrived:selected.arrived,reviewed:selected.reviewed}:undefined)"/>
  <Scale v-if="returned!=null&&order.net!=null" :key="cid" data-testid="trade-weight" role="group" :aria-label="scaleLabel" :out="order.net" :back="returned" out-title="发货净重" back-title="退回净重"/>
  <p v-else-if="selected&&physical(selected)" role="status">{{en?'Weight unavailable. Check the intake record.':'重量未知，请核对收件记录。'}}</p>
  <div class="ticket">
   <div v-for="line in order.lines" :key="line.sku">
    <span><b>{{ui(line.name,false)}}</b>　{{line.grams}} g × {{line.quantity}} 件</span>
    <strong>{{price(line.cents===undefined?undefined:line.cents*line.quantity,order.currency)}}</strong>
    <small>{{sku(line.sku)}} · {{line.origin}} · 批次 {{line.batch}}</small>
   </div>
   <div><b>商品规格合计 {{total.toLocaleString(region.locale)}} g</b><strong>{{price(order.cents,order.currency)}}</strong></div>
  </div>
  <div v-if="order.buyer"><small>虚拟客户 {{code(order.buyer,'MC-')}} · {{order.region}}</small></div>
  <section class="route-log">
   <h3>发货与物流</h3>
   <template v-if="order.sent">
    <p><span>{{carrierName(order.carrier)}}</span>　<b data-testid="trade-tracking">{{order.tracking}}</b></p>
    <WeightParts title="出库毛重" :goods="order.net" :parts="[{title:'包装',g:order.wrap},{title:'冰袋',g:order.ice}]"/>
    <p><small>打包员 {{order.packer}}　{{order.signed?'签收 '+stamp(order.signed):'运输中'}}</small></p>
   </template>
   <p v-else>**尚未发货**。模拟发货将按商品规格计算包装和冰袋重量。</p>
   <div v-if="right('shipping')&&order.state==='WAIT'" class="dispatch">
    <label>承运商
     <select v-model="carrier" data-testid="trade-carrier" :disabled="blocked" @change="carrierEdited=true">
      <option v-if="!carrierValid" :value="carrier" disabled>{{carrierName(carrier)}} · {{en?'Choose another carrier':'请另选承运商'}}</option>
      <option v-for="code in region.carriers" :key="code" :value="code" data-verbatim>{{carrierName(code)}}</option>
     </select>
    </label>
    <button class="primary" :disabled="blocked||!carrierValid" data-testid="trade-dispatch" @click="act('dispatch',{carrier})">模拟发货</button>
   </div>
   <button v-if="right('shipping')&&order.state==='SHIPPED'" class="primary" :disabled="blocked" data-testid="trade-sign" @click="act('sign')">模拟签收</button>
  </section>
  <section v-for="c in selected?[selected]:[]" :key="c.id" class="claim" data-testid="trade-case">
   <header><h3>{{scenarios[c.scenario]}} · {{price(c.cents,order.currency)|| (c.kind==='RETURN'?'退货退款':'仅退款')}}</h3><b :class="{warn:c.state!=='REVIEWED'}">{{labels[c.state]}}</b></header>
   <small>{{displayId(source,c.id,'MA-')}} · {{stamp(c.opened)}} · {{c.agent}}</small>
   <template v-if="physical(c)&&c.arrived">
    <WeightParts v-if="c.net!=null" title="退回毛重" :goods="c.net" :parts="[{title:'包装',g:c.wrap},{title:'夹杂物',g:c.other,odd:true}]"/>
    <p><b>{{c.condition}}</b>　<small>{{c.tracking}} · {{stamp(c.arrived)}} · {{c.receiver}}</small></p>
   </template>
   <p v-else-if="c.kind==='REFUND'">仅退款申请，无实物退回。</p>
   <p class="advice"><Rich :text="clues[c.scenario]"/></p>
   <form v-if="c.state==='OPEN'&&c.kind==='RETURN'&&right('returns')" @submit.prevent="receive(c.id)">
    <fieldset :disabled="disabled">
     <label>退回毛重 (g)<input type="number" data-testid="trade-gross" min="1" max="2000000" required v-model.number="gross"></label>
     <label>包装 (g)<input type="number" data-testid="trade-wrap" min="1" :max="gross" required v-model.number="wrap"></label>
     <label>夹杂物 (g)<input type="number" data-testid="trade-other" min="0" :max="(gross||0)-(wrap||0)" required v-model.number="other"></label>
     <label>实物状态<select v-model="condition" data-testid="trade-condition"><option v-for="v in ['待核实','完好','压伤','疑似换品','缺件','夹杂物']" :key="v">{{v}}</option></select></label>
     <b v-if="net!==undefined" data-testid="trade-net">{{net>=0?'退回净重 '+net+' g':'扣减超过毛重'}}</b>
     <button class="primary" data-testid="trade-receive" :disabled="net===undefined||net<0">确认模拟收件</button>
    </fieldset>
   </form>
   <p v-else-if="c.reviewed">模拟复核完成 · {{stamp(c.reviewed)}} · {{c.reviewer}}</p>
   <button v-else-if="(c.kind==='REFUND'||c.state==='RECEIVED')&&right('risk')" :disabled="disabled" data-testid="trade-review" @click="act('review',{cid:c.id})">记录已复核</button>
  </section>
  <details v-if="order.history?.length" class="previous">
   <summary>该客户的其他申请（最近 {{order.history.length}} 笔）</summary>
   <button v-for="c in order.history" :key="c.id" :disabled="disabled" @click="emit('jump',c.oid,c.id)">{{code(c.oid)}} · {{scenarios[c.scenario]}} · {{price(c.cents,order.currency)}}</button>
  </details>
  <details v-if="order.state==='SIGNED'&&right('service')&&order.remaining>0" class="new-claim">
   <summary data-testid="trade-after">登记模拟售后 · 可申请 {{price(order.remaining,order.currency)}}</summary>
   <form @submit.prevent="claim">
    <fieldset :disabled="blocked">
     <label>售后场景<select v-model="scenario" data-testid="trade-reason"><option v-for="(v,k) in scenarios" :key="k" :value="k">{{v}}</option></select></label>
     <label>申请金额 ({{order.currency||region.currency}})<input type="text" :inputmode="whole?'numeric':'decimal'" :pattern="pattern" maxlength="10" :placeholder="whole?'0':comma?'0,00':'0.00'" required v-model.trim="amount" data-testid="trade-amount"></label>
     <button class="primary" :disabled="!(Number(amount.replace(',','.'))>0)" data-testid="trade-claim">登记申请</button>
    </fieldset>
   </form>
  </details>
  <details v-if="order.events?.length"><summary>人工操作记录</summary>
   <p v-for="(ev,i) in order.events" :key="i">{{stamp(ev.stamp)}}　{{ev.actor}}　{{labels[ev.action]}}</p>
  </details>
 </template>
</article>
</template>
<style scoped>
.pick-case{display:grid;gap:6px;margin:12px 0}.pick-case select{min-width:0;max-width:100%}
.dispatch{display:flex;align-items:end;gap:12px;flex-wrap:wrap}
.dispatch label{display:grid;min-width:0;gap:4px}
.dispatch select{max-width:100%;min-width:0}
</style>
