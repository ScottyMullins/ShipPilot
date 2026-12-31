<script setup lang="ts">
import {language} from './locale'
import {siteStamp,zone,region} from './region'
import {computed,onMounted,onUnmounted,ref} from 'vue'
import {request} from './session'
import {principal} from './identity'
import RecognitionReport, {type Quality} from './RecognitionReport.vue'
type Report={
 connectivity?:Record<string,{probes:number,successful:number,last:string|null,p95_ms:number|null,state:string}>
 quality:Quality
 release:string,domain:string,at:string,started:string,requests:number,denied:number,errors:number,restricted:boolean
 backup:{ok:boolean,last:string|null,copies:number,free:number,interval:number}
 ai:{enabled:boolean,model:string,effort:string,used:number,limit:number,day:string,billing_zone?:string,
    calls:number,quality_calls:number,tokens:number,in_tokens:number,out_tokens:number,estimated:number|null,
    held:number|null,unknown:number,pending:number,failures:number,currency:string|null,
    month_limit:number|null,blocked:boolean,warning:boolean}
}
const data=ref<Report>(),busy=ref(false),error=ref(''),notice=ref(''),confirm=ref(false)
const ai=computed(()=>data.value?.ai)
const amount=(n:number|null)=>n===null?'未配置单价':(n/1000000).toLocaleString(region.value.locale,{minimumFractionDigits:2,maximumFractionDigits:6})+' '+ai.value?.currency
const stamp=(iso:string|null)=>iso?siteStamp(iso):'暂无记录'
const remaining=computed(()=>ai.value?Math.max(0,ai.value.limit-ai.value.used):0)
async function load(backup=false){
 if(busy.value||(backup&&!confirm.value))return
 busy.value=true;error.value='';notice.value=''
 try{
   data.value=await request('/hosting/state',{},backup?{action:'backup'}:undefined)
   if(backup)notice.value='手动备份已完成，请核对保留份数及备份记录。'
 }catch(e){
   const msg=String(e)
   error.value=msg.includes('BACKUP_WAIT')?'五分钟内已申请过手动备份，请先刷新记录。':backup?'未确认备份成功，请刷新后核查服务和磁盘状态。':'读取服务状态失败，请检查网络或重新登录。'
 }finally{busy.value=false;confirm.value=false}
}
let poll=0
onMounted(()=>{void load();poll=window.setInterval(()=>{if(!document.hidden&&!confirm.value)void load()},60000)})
onUnmounted(()=>window.clearInterval(poll))
</script>
<template>
<section class="hosted" data-testid="hosting" :aria-busy="busy">
 <div class="host-title"><div><h2>服务与费用</h2><p v-if="data">{{data.domain}}　版本 {{data.release}}　{{stamp(data.at)}} 更新</p></div>
 <button data-testid="host-refresh" :disabled="busy" @click="load()">刷新</button></div>
 <p v-if="busy" role="status">正在核对服务器记录…</p>
 <p v-if="error" role="alert" class="attention">{{error}}</p>
 <p v-if="notice" role="status" data-testid="host-ok">{{notice}}</p>
 <template v-if="data&&ai">
  <div class="banner" :class="{attention:ai.warning||!data.backup.ok}">
   <strong>{{ai.blocked?'已暂停新的云端请求':ai.warning?'月度预算达到预警值':!data.backup.ok?'自动备份需要检查':'服务在线'}}</strong>
   <span>模拟设备与订单　·　{{data.restricted?'限定访问网段':'按账号和岗位授权'}}　·　{{zone}}</span>
  </div>
  <section v-if="data.connectivity" data-testid="link-health" data-verbatim>
   <h3>{{language==='en'?'Service reachability':'服务可用性'}}</h3>
   <p>{{language==='en'?'Last hour, up to 120 check requests per platform since restart. Only probes reaching this service are counted. No recent probe means unknown.':'本次启动后近一小时每端最多 120 次。只统计到达服务的检查，无近期样本时状态未知。'}}</p>
   <p v-for="(row,key) in data.connectivity" :key="key" :class="{attention:row.state==='warning'}">
    <b>{{key==='ios'?'iOS':key==='windows'?'Windows / Web':'Android'}}</b> ·
    {{row.state==='unknown'?(language==='en'?'Unknown':'未知'):row.state==='ok'?(language==='en'?'Available':'正常'):(language==='en'?'Check service':'需检查')}} ·
    {{row.successful}} / {{row.probes}} · P95 {{row.p95_ms??'—'}} ms · {{stamp(row.last)}}
   </p>
  </section>
  <section>
   <h3>云端识别 <small data-testid="host-model">{{ai.model}} · 极高推理 · {{ai.enabled?'已启用':'未启用'}}</small></h3>
   <p data-testid="host-billing-zone">每日额度和月度费用按计费时区统计 · <b>{{ai.billing_zone||'Asia/Shanghai'}}</b> · {{ai.day}}</p>
   <div class="stats">
    <div><span>今日已受理</span><b data-testid="host-daily">{{ai.used}} / {{ai.limit}}</b><progress :value="ai.used" :max="ai.limit"/><small>剩余 {{remaining}} 次</small></div>
    <div><span>本月发送登记</span><b>{{ai.calls}} 次</b><small>本月自 {{ai.day.slice(0,7)}}-01 起</small></div>
    <div><span>已返回用量</span><b>{{ai.tokens.toLocaleString(region.locale)}}</b><small>输入 {{ai.in_tokens}} · 输出 {{ai.out_tokens}} tokens</small></div>
    <div><span>可核算费用</span><b data-testid="host-fee">{{amount(ai.estimated)}}</b><small v-if="ai.month_limit">月预算 {{amount(ai.month_limit)}}<br>待结算预留 {{amount(ai.held)}}</small><small v-else>仅统计调用次数与已知用量</small></div>
   </div>
   <p data-testid="host-unknown">处理中 {{ai.pending}} 次　失败或中断 {{ai.failures}} 次　尚未计价 {{ai.unknown}} 次</p>
   <p data-testid="host-split">其中合成图验收 {{ai.quality_calls}} 次，岗位识别 {{ai.calls-ai.quality_calls}} 次。两类请求共用每日额度。</p>
   <p>按服务器记录和配置单价估算。缺少用量、单价或结算回执的调用**不计入可核算费用**。实际扣费**以供应商账单为准**。</p>
  </section>
  <RecognitionReport :report="data.quality"/>
  <section>
   <h3>运行与备份 <small data-testid="host-health">{{data.backup.ok?'自动备份正常':'需要核查备份'}} · 每 {{data.backup.interval}} 分钟</small></h3>
   <div class="stats">
    <div><span>最近自动备份</span><b>{{stamp(data.backup.last)}}</b><small>保留 {{data.backup.copies}} 份</small></div>
    <div><span>备份盘可用空间</span><b>{{(data.backup.free/1073741824).toFixed(1)}} GiB</b></div>
    <div><span>本次启动后请求</span><b>{{data.requests}}</b><small>拒绝 {{data.denied}} 次 · 服务错误 {{data.errors}} 次</small></div>
    <div><span>启动时间</span><b>{{stamp(data.started)}}</b></div>
   </div>
   <div class="manual" v-if="principal?.roles.includes('OPS')">
    <label><input type="checkbox" v-model="confirm" data-testid="host-confirm" :disabled="busy">已确认工位空闲，可以创建备份</label>
    <button class="solid" data-testid="host-copy" @click="load(true)" :disabled="!confirm||busy">立即备份</button>
   </div>
  </section>
 </template>
</section>
</template>
<style scoped>
.hosted{min-width:0;overflow-wrap:anywhere;color:var(--ink);line-height:1.55}
.host-title,.banner,.manual,h3{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
h2,h3,p{margin:0}h2{font-size:18px}h3{font-size:16px;margin-bottom:16px}
p,small,.banner span,.stats span{color:var(--sub);font-size:14px;font-weight:400}
p{margin:6px 0}.banner,.attention{margin:14px 0;background:var(--calm-bg);padding:10px 14px;border-radius:6px}
.attention{background:var(--wait-bg);color:var(--wait)}
.host-title{background:white;color:var(--ink);gap:12px}
.host-title p{margin-bottom:0}
.hosted>section{padding:14px 0;border:0;border-radius:0}
.hosted>section+section{border-top:1px solid var(--edge)}
@media(max-width:520px){.host-title>div{flex:1;min-width:164px}.host-title p{font-size:13px}.banner{gap:4px}}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,185px),1fr));gap:14px;margin:14px 0}
.stats div{display:flex;flex-direction:column;gap:5px;min-width:0}
b{font-size:18px;font-variant-numeric:tabular-nums}progress{width:100%;height:8px;accent-color:var(--teal)}
.manual{padding-top:12px}label{font-size:14px}input{accent-color:var(--teal);width:17px;height:17px;vertical-align:middle}
button{font:inherit}
button:disabled{cursor:default}button:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
</style>
