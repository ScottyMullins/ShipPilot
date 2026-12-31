<script setup lang="ts">
import {intent} from './link'
import {principal} from './identity'
import {siteStamp,zone} from './region'
import {computed,reactive,onMounted,onUnmounted,ref} from 'vue'
import {request,type Lab} from './session'
import {desks,unsettled,type Desk} from './workbench'
type Box='incoming'|'sent'|'history'
type Subject={kind:string,ref:string,revision:number,options:Partial<Record<Desk,string>>}
type Slip={id:string,sender:Desk,target:Desk,topic:string,ref:string,kind:string,revision:number,sent:string,received:string|null,state:string}
type Inbox={pending:number,items:Slip[],subjects:Subject[],more:boolean,next_offset:number|null}
const props=defineProps<{lab:Lab,desk:Desk}>()
const emit=defineEmits<{open:[desk:Desk,panel:string,id?:string],count:[count:number]}>()
const boxes:Record<Box,string>={incoming:'待接收',sent:'本岗发出',history:'接收记录'}
const box=ref<Box>('incoming'),data=ref<Inbox>(),busy=ref(false),error=ref(''),message=ref('')
const page=ref(0),offset=ref(0),query=ref(''),applied=ref(''),selected=ref<Subject>()
let live=true
const queue=reactive(unsettled(props.lab))
const retry=computed(()=>queue[props.desk])
const term=ref(''),appliedTerm=ref('')
const auth=()=>props.lab.auth[desks[props.desk].actor]
function visit(s:Slip){
 const panel=props.desk==='returns'?'inspect':props.desk==='service'?(s.kind==='ORDER'?'intake':'docket'):props.desk==='risk'?'triage':'overview'
 emit('open',props.desk,panel,props.desk==='manage'?undefined:s.ref)
}
async function refresh(){
 const fields={desk:props.desk,box:box.value,page:String(page.value),offset:String(offset.value),q:applied.value,ref_filter:appliedTerm.value}
 const result:Inbox=await request('/workbench/handoffs?'+new URLSearchParams(fields),auth())
 if(!live)return
 data.value=result
 emit('count',result.pending)
}
async function job(body?:Record<string,unknown>,reference='',replay=false){
 if(busy.value||(body&&retry.value))return
 busy.value=true;error.value='';message.value='';selected.value=undefined
 const desk=props.desk
 const owner=principal.value
 try{
   if(body)queue[desk]={key:crypto.randomUUID(),body:{...body,desk},ref:reference}
   const op=queue[desk]
   if((body||replay)&&op){
     if(props.lab.recovery)await intent(desk,'stage',op)
     if(principal.value!==owner)throw Error('LOGIN_REQUIRED')
     const res=await request('/workbench/handoffs',auth(),op.body,op.key)
     if(principal.value!==owner)return
     if(!['PENDING','RECEIVED','OUTDATED'].includes(res.state)||!res.id)throw Error('RECEIPT_UNKNOWN')
     if(props.lab.recovery)await intent(desk,'clear',op)
     if(queue[desk]?.key===op.key)delete queue[desk]
     if(!live)return
     if(res.state==='PENDING'){box.value='sent';message.value='已转交，请在发出记录中查看接收状态。'}
     else{box.value='history';message.value=res.state==='OUTDATED'?'原单已变更或关闭，交接已过期。请核对最新版。':'已确认接收，请继续处理。业务状态保持不变。'}
     message.value=op.ref+' · '+message.value
     term.value=appliedTerm.value=op.ref
     page.value=0
   }
   await refresh()
 }catch(e){
   if(principal.value!==owner)return
   data.value=undefined
   const reason=String(e)
   if(props.lab.recovery&&reason.includes('RECOVERY_BUSY'))queue[desk]=await intent(desk,'load')
   else if((body||replay)&&/HTTP 4(00|03|04|09|22)\b/.test(reason)){
     if(queue[desk]&&props.lab.recovery)await intent(desk,'clear',queue[desk])
     delete queue[desk]
   }
   error.value=message.value?'操作已确认，列表未更新。请刷新记录，无需重复提交。':reason.includes('STALE_SUBJECT')?'原单已变更，请刷新后重新选择。':reason.includes('ALREADY_RECEIVED')?'这条交接已由其他窗口接收，请刷新记录。':reason.includes('GATE_CLOSED')?'本店已暂停操作，请联系主管。':retry.value?'未收到完整回执。':'未能确认最新状态。请刷新记录后再操作。'
 }finally{busy.value=false}
}
function filter(termValue:string){
 if(busy.value)return
 term.value=appliedTerm.value=termValue.trim()
 page.value=0
 void job()
}
function send(s:Subject,target:Desk){
 job({action:'SEND',target,ref:s.ref,revision:s.revision},s.ref)
}
onMounted(async()=>{
 const desk=props.desk
 if(props.lab.recovery&&!queue[desk]){
   busy.value=true
   try{queue[desk]=await intent(desk,'load')}catch{error.value='未能确认最新状态。请刷新记录后再操作。'}
   finally{busy.value=false}
 }
 if(live)void job()
})
onUnmounted(()=>live=false)
</script>
<template>
<div class="handoffs">
 <p>只转交核对任务，接收后**仍须办理原单**。 <small>{{zone}}</small></p>
 <div class="links"><button v-for="(title,k) in boxes" :key="k" :disabled="busy" :data-box="k" :aria-pressed="box===k" @click="box=k;filter('')">{{title}}</button>
 <button data-testid="wb-refresh" :disabled="busy" @click="job()">刷新</button></div>
 <section v-if="retry&&!busy" role="alert" class="warning" data-testid="wh-unknown">
  <b>{{retry.ref}} · {{retry.body.action==='SEND'?'发出':'接收'}}结果待确认</b>
  <p>**请勿重新建单**。恢复连接后可**按原请求重试**，系统会返回已有结果，未登记的请求将继续办理。离开本页前请**记下单号**，重新登录后先核对交接记录。</p>
  <button data-testid="wh-replay" @click="job(undefined,'',true)">按原请求查回或补办</button>
 </section>
 <form @submit.prevent="filter(term)"><input v-model="term" aria-label="筛选交接记录" placeholder="按原单号筛选交接记录" :disabled="busy" maxlength="160"><button :disabled="busy">筛选</button><button type="button" v-if="appliedTerm" :disabled="busy" @click="filter('')">清除筛选</button></form>
 <p v-if="appliedTerm">当前筛选单号为 {{appliedTerm}}</p>
 <p v-if="busy"  role="status">正在核对记录…</p>
 <p v-if="error" class="warning" role="alert">{{error}}</p>
 <p v-if="message" class="notice" role="status">{{message}}</p>
 <template v-if="data">
  <p class="empty" v-if="!data.items.length">{{appliedTerm?'未找到符合筛选条件的交接记录。':box==='incoming'?'当前没有待接收的交接单。':'本页没有交接记录。'}}</p>
  <article v-for="s in data.items" :key="s.id" class="slip" :data-slip="s.ref">
    <div class="line"><b>{{s.topic}}</b><small :class="{due:s.state!=='OUTDATED'&&!s.received}">{{s.state==='OUTDATED'?'已过期':s.received?'已接收':'待接收'}}</small></div>
    <code>{{s.ref}} · v{{s.revision}}</code>
    <p>{{desks[s.sender].short}} → {{desks[s.target].short}}　{{siteStamp(s.sent,'compact')}} 发出</p>
    <p v-if="s.received">{{siteStamp(s.received,'compact')}} {{s.state==='OUTDATED'?'核对时已过期':'接收'}}</p>
    <button v-if="box==='incoming'" class="solid" data-testid="wb-receive" :disabled="busy||!!retry" @click="job({action:'RECEIVE',id:s.id},s.ref)">确认接收</button>
    <button v-if="box==='history' && s.state==='RECEIVED'" :disabled="busy" data-testid="wb-visit" @click="visit(s)">{{desk==='manage'?'前往运营总览':s.kind==='ORDER'?'前往售后受理':'查看原单'}}</button>
  </article>
  <div class="links" v-if="page||data.more"><button :disabled="!page||busy" @click="page--;job()">上一页</button><span>{{`第 ${page+1} 页`}}</span><button :disabled="!data.more||busy" @click="page++;job()">下一页</button></div>
  <h3>发起交接</h3>
  <form @submit.prevent="offset=0;applied=query.trim();job()"><input v-model="query" aria-label="交接单号检索" :placeholder="desk==='shipping'?'搜索订单号':'搜索未关闭的售后单号'" maxlength="160"><button :disabled="busy">查找</button></form>
  <p v-if="!data.subjects.length">{{applied?'本页未找到匹配的单据。':desk==='shipping'?'导入订单后可转交核对。':'售后受理后可转交在办案件。'}}</p>
  <div v-for="s in data.subjects" :key="s.ref" class="subject">
    <button class="line" :disabled="busy||!!retry" :data-subject="s.ref" :aria-expanded="selected===s" @click="selected=selected===s?undefined:s">
      <code>{{s.ref}} · v{{s.revision}}</code><span>{{selected===s?'收起':'选择岗位'}}</span></button>
    <div v-if="selected===s" class="targets">
      <button v-for="(topic,d) in s.options" :key="d" :disabled="busy||!!retry" :data-to="d" @click="send(s,d)">交给{{desks[d].short}}岗 · {{topic}}</button>
    </div>
  </div>
  <div class="links" v-if="offset||data.next_offset"><button :disabled="!offset||busy" @click="offset-=20;job()">上一批</button><button :disabled="!data.next_offset||busy" @click="offset+=20;job()">下一批</button></div>
 </template>
</div>
</template>
<style scoped>
.handoffs{overflow-wrap:anywhere}.handoffs input{min-width:0;flex:1 1 155px}.warning button{color:var(--teal)}
.links,form{display:flex;align-items:center;flex-wrap:wrap;gap:5px;margin:15px 0}
.handoffs button{font-size:14px;padding:8px 10px}
.links button{border:0;color:var(--sub)}.links button[aria-pressed=true]{background:var(--teal-bg);color:var(--teal);font-weight:650}
.links button:last-child{margin-left:auto}
.empty{padding:18px 0;border-block:1px solid var(--edge)}
.slip small.due{color:var(--wait)}
.slip{padding:12px 14px;background:var(--calm-bg);margin-bottom:12px;border-radius:6px}
.slip p{margin:2px 0}.slip button{margin-top:7px}
.subject{margin-bottom:8px}
.subject .line{width:100%;flex-wrap:wrap}
.subject span,.targets button{color:var(--teal);font-weight:600}
.targets{padding:6px;display:grid;gap:3px;background:var(--calm-bg)}
.targets button{border:0;text-align:left;background:transparent}.targets button:hover{background:var(--teal-bg)}
</style>
