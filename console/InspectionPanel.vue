<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref,watch} from 'vue'
import {type Order,type Original,t,query} from './business'
import {type Choice,type Job,type Preview,type State,word,issue,fee} from './inspection'
import {siteStamp} from './region'

const props=defineProps<{order?:Order,claim:string,api:(path:string,data?:unknown)=>Promise<any>,
  send:(op:string,b:unknown)=>Promise<any>}>()
const emit=defineEmits<{open:[ref:string,claim:string],denied:[error:unknown],dirty:[value:boolean]}>()
const info=ref<State>(), daily=ref(1), pending=ref(false), error=ref(''), notice=ref(''), last=ref('')
const choices=ref<Choice[]>([]), preview=ref<Preview>(), privacy=ref(false), confirm=ref(false)
const viewed=ref(''), images=ref<string[]>([]), reviewer=ref(''), note=ref(''), verdict=ref(''), show=ref(false)
const receipt=ref(''), remaining=ref(0)
let alive=true,timer=0,requestId=0,loading=false
let evidence={receipt:'',expires:0}
const target=()=>({ref:props.order!.order_no,revision:props.order!.revision,claim:props.claim})
const stats=computed(()=>info.value?.spend)
const media=computed(()=>[
  ...(props.order?.ship.media??[]),
  ...(props.claim?props.order?.claims[props.claim]?.intake?.media??[]:[])
])
const active=computed(()=>info.value?.jobs.some(j=>['SENDING','QUEUED'].includes(j.status)))
const waiting=computed(()=>active.value||info.value?.inbox.some(j=>['SENDING','QUEUED'].includes(j.status)))
const canSend=computed(()=>!stats.value?.alerts.some(x=>['AI_COST','AI_BUDGET','AI_DISABLED','INSPECT_WORKER'].includes(x)))
const allowed=computed(()=>info.value?.enabled&&info.value.available&&info.value.can_manage)
const expires=()=>Math.max(0,(preview.value?.permit.expires??0)-Math.floor(Date.now()/1000))
const source=(item:Original)=>t(item.claim_no?'Return':'Shipment',item.claim_no?'退货':'发货')
const what=(f:Original)=>source(f)+' · '+f.kind.toUpperCase()+' · '+f.sha256.slice(0,10)
const file=(id:string)=>media.value.find(v=>v.id===id)!
const positions=computed(()=>[t('Left','左'),t('Top','上'),t('Width','宽'),t('Height','高')])
function clear(){
  preview.value=undefined;privacy.value=false;confirm.value=false
  images.value=[];viewed.value='';remaining.value=0;evidence={receipt:'',expires:0}
}
watch(choices,clear,{deep:true,flush:'sync'})
watch([note,verdict],()=>emit('dirty',!!note.value||!!verdict.value))
function select(f:Original,offset=0.5){
  if(choices.value.length>=4)return
  choices.value.push({id:f.id,ms:f.duration_ms?Math.floor(f.duration_ms*offset):null,crop:[0,0,100,100],masks:[]})
}
function handle(e:unknown){
  if(!alive)return
  const reason=e as {status?:number,code?:string}
  error.value=issue(reason.code)
  if(reason.status===403||reason.status===401||reason.code==='BIZ_ACCESS_CHANGED'){
    info.value=undefined;clear();emit('denied',e)
  }
  if(reason.status===409||reason.status===410)clear()
}
async function update(){
  if(!alive)return
  const id=++requestId
  loading=true
  try{
    const path=props.order?'inspection?'+query({...target(),revision:String(props.order.revision)}):'inspection'
    const next:State=await props.api(path)
    if(!alive||id!==requestId)return
    if(next.revision!==info.value?.revision){daily.value=next.daily??1;clear()}
    if(!next.enabled||!next.available||viewed.value&&!next.jobs.some(j=>j.job===viewed.value&&!j.stale))clear()
    if(reviewer.value&&!next.jobs.some(j=>j.job===reviewer.value&&j.can_review)){
      reviewer.value='';note.value='';verdict.value=''
      error.value=issue('INSPECT_CHANGED')
    }
    info.value=next;last.value=siteStamp(new Date().toISOString())
  }catch(e){if(id===requestId)handle(e)}
  finally{if(id===requestId)loading=false}
}
async function run(fn:()=>Promise<void>){
  if(pending.value||!alive)return
  ++requestId;loading=false;pending.value=true;error.value='';notice.value=''
  try{await fn()}catch(e){handle(e)}
  finally{pending.value=false}
}
async function save(on:boolean){
  if(on&&!window.confirm(t('Enable supervised image sharing for this business roster? Each send still requires approval.','为当前正式人员开启主管授权识别？每次发送仍需确认。')))return
  await props.send('inspect-policy',{enabled:on,daily:on?daily.value:info.value!.daily,revision:info.value!.revision})
  await update()
}
async function prepare(){
  clear()
  const selected=JSON.stringify(choices.value)
  const p:Preview=await props.api('inspect-preview',{...target(),selection:choices.value})
  if(alive&&selected===JSON.stringify(choices.value)){
    preview.value=p;remaining.value=expires()
  }
}
async function submit(){
  if(!preview.value||!confirm.value||!privacy.value||!expires())return
  const {permit,signature}=preview.value
  clear()
  const result=await props.send('inspect-send',{...target(),permit,signature,confirm:true,privacy:true})
  if(!alive)return
  receipt.value=result.job;choices.value=[]
  notice.value=t('Request recorded. Refresh the history if the connection drops.','已登记请求。断网后请刷新查看记录。')
  await update()
}
async function inspect(job:Job){
  clear()
  const data=await props.api('inspect-view',{...target(),job:job.job})
  if(alive){viewed.value=job.job;images.value=data.images;evidence={receipt:data.receipt,expires:data.expires}}
}
async function decide(job:Job){
  if(viewed.value!==job.job||reviewer.value!==job.job)return
  await props.send('inspect-review',{...target(),...evidence,job:job.job,decision:verdict.value,note:note.value.trim()})
  if(!alive)return
  reviewer.value='';verdict.value='';note.value='';clear()
  await update()
}
async function cancel(job:Job){
  await props.send('inspect-cancel',{...target(),revision:job.revision,job:job.job})
  await update()
}
onMounted(()=>{
  void update()
  timer=window.setInterval(()=>{
    remaining.value=expires()
    if(preview.value&&!remaining.value){clear();error.value=issue('INSPECT_EXPIRED')}
    if(viewed.value&&evidence.expires<=Date.now()/1000){clear();error.value=issue('INSPECT_VIEW')}
    if(!document.hidden&&!pending.value&&!loading&&waiting.value)void update()
  },2200)
})
onUnmounted(()=>{alive=false;window.clearInterval(timer);clear()})
</script>
<template>
<section class="inspect" data-testid="inspect-panel">
  <button class="toggle" data-testid="inspect-toggle" :aria-expanded="show" @click="show=!show">
    <span>{{order?t('Visual inspection','图像核对'):t('AI review desk','AI 复核台')}}</span>
    <span v-if="info" class="badge">{{info.enabled?t('On','已启用'):t('Off','已关闭')}}</span>
    <span aria-hidden="true">{{show?'−':'+'}}</span>
  </button>
  <p v-if="!show&&info?.inbox.length">{{t('Recent inspections','最近识别任务')}} · {{info.inbox.length}}</p>
  <div v-if="show">
    <div class="actions"><small>6.3 Astra · {{t('Extra high reasoning requested','请求极高推理等级')}}</small>
      <button :disabled="pending" @click="run(update)">{{t('Refresh','刷新')}}</button></div>
    <p v-if="error" role="alert">{{error}}</p><p v-if="notice" role="status">{{notice}} {{receipt.slice(0,8)}}</p>
    <p v-if="info&&!info.enabled">{{t('Cloud checks are off. A supervisor can enable them on the business order list.','云端识别已关闭，主管可在正式订单列表开启。')}}</p>
    <p v-else-if="info&&!info.available">{{t('Paused. Check holds and site health.','暂不可用，请核对冻结、清理申请及站点健康状态。')}}</p>
    <fieldset :disabled="pending" v-if="info">
      <template v-if="stats">
        <div class="metrics">
          <div><small>{{t('Site calls today','全站今日调用')}}</small><b>{{stats.today}} / {{stats.limit}}</b></div>
          <div><small>{{t('Business calls this month','正式区本月调用')}}</small><b>{{stats.business.calls}}</b></div>
          <div><small>{{t('Business tokens','正式区用量')}}</small><b>{{stats.business.tokens.toLocaleString()}}</b></div>
        </div>
        <div v-if="!order">
          <p>{{stats.day}} · {{stats.billing_zone}} · {{t('Site estimate / monthly cap','全站估算 / 月预算')}} {{fee(stats.estimated,stats.currency)}} / {{fee(stats.month_limit,stats.currency)}}</p>
          <p>{{t('Reserved','预留')}} {{fee(stats.held,stats.currency)}} · {{t('Business estimate','正式区估算')}} {{fee(stats.business.fee,stats.currency)}} · {{t('Failed','失败')}} {{stats.business.failed}}</p>
        </div>
        <p v-for="code in stats.alerts" :key="code" class="warning">{{issue(code)}}</p>
        <div v-if="!order&&info.owner" class="actions">
          <label>{{t('Stop business sends at this many site calls per day','全站每日累计到以下次数后停止正式区发送')}}
            <input type="number" min="1" :max="stats.site_limit" v-model.number="daily" data-testid="inspect-limit">
          </label>
          <button class="go" data-testid="inspect-enable" :disabled="!Number.isInteger(daily)||daily<1||daily>stats.site_limit" @click="run(()=>save(true))">
            {{info.enabled?t('Update limit','保存限额'):t('Enable checks','启用识别')}}</button>
          <button v-if="info.enabled" @click="run(()=>save(false))">{{t('Disable','停用')}}</button>
        </div>
      </template>
      <template v-if="!order">
        <h3>{{t('Recent tasks needing attention','最近待处理的任务')}}</h3>
        <p v-if="!info.inbox.length">{{t('No pending checks.','暂无待核对任务。')}}</p>
        <button class="joblink" v-for="e in info.inbox" :key="e.job" @click="emit('open',e.ref,e.claim)">
          {{e.ref}} · {{e.claim||word('SHIP')}} · {{word(e.status)}} · {{siteStamp(e.at)}}</button>
      </template>
      <template v-else>
        <p>{{t('Advisory only. A different risk reviewer must check the evidence. No refund or archive action is triggered.','仅供辅助判断。须由另一名风控人员核对，不会自动退款或归档。')}}</p>
        <template v-if="allowed&&!active">
          <h3>{{t('Choose up to four views','选择最多四个画面')}} · {{choices.length}} / 4</h3>
          <p v-if="claim">{{t('Include at least one view from each side.','发货和退货至少各选一张。')}}</p>
          <p v-if="!media.length">{{t('Upload an original first.','请先上传原件。')}}</p>
          <div class="actions" v-for="f in media" :key="f.id">
            <span>{{what(f)}}</span>
            <button :disabled="choices.length>=4" data-testid="inspect-add" @click="select(f)">+ {{f.duration_ms?t('Frame','截帧'):t('Photo','照片')}}</button>
            <button v-if="f.duration_ms" :disabled="choices.length>1||f.duration_ms<300" @click="[.1,.5,.9].forEach(x=>select(f,x))">{{t('Three key views','提取前中后三帧')}}</button>
          </div>
          <div v-for="(pick,i) in choices" :key="i+pick.id" class="card">
            <div class="actions"><b>{{i+1}} · {{what(file(pick.id))}}</b>
              <button @click="choices.splice(i,1)">{{t('Remove','移除')}}</button></div>
            <label v-if="pick.ms!==null">{{t('Frame time in milliseconds','截帧时间（毫秒）')}} · 0–{{file(pick.id).duration_ms!-1}}
              <input type="number" min="0" :max="file(pick.id).duration_ms!-1" v-model.number="pick.ms">
            </label>
            <p>{{t('Crop and masks as percentages of the upright source','裁剪与遮挡均按转正后的原图百分比填写')}}</p>
            <div v-for="(rect,n) in [pick.crop,...pick.masks]" :key="n" class="area">
              <span>{{n?t('Mask','遮挡')+' '+n:t('Crop','裁剪')}}</span>
              <label v-for="(name,k) in positions" :key="k">{{name}} %<input type="number" :min="k<2?0:n?1:10" max="100" v-model.number="rect[k]"></label>
              <button v-if="n" @click="pick.masks.splice(n-1,1)">{{t('Remove','移除')}}</button>
            </div>
            <button :disabled="pick.masks.length>=12" @click="pick.masks.push([0,0,30,20])">+ {{t('Mask a sensitive area','添加遮挡区域')}}</button>
          </div>
          <button v-if="choices.length" data-testid="inspect-preview" @click="run(prepare)">{{t('Preview on this server','在本站生成预览')}}</button>
          <div v-if="preview" class="card" data-testid="inspect-ready">
            <p>{{t('Only the JPEGs below go to the provider. Cover faces, addresses, labels and private text. Barcode detection cannot find everything.','仅下列 JPEG 会发送给供应商。请遮盖人脸、地址、面单和敏感文字。条码检测不能发现所有隐私。')}}</p>
            <figure v-for="(src,i) in preview.images" :key="i">
              <img :src="'data:image/jpeg;base64,'+src" :alt="what(file(choices[i].id))">
              <figcaption>{{what(file(choices[i].id))}} · <span v-if="preview.permit.views[i].ms!==null">{{preview.permit.views[i].ms}} ms · </span>{{preview.permit.views[i].sha256.slice(0,12)}}</figcaption>
            </figure>
            <label class="check"><input type="checkbox" v-model="privacy" data-testid="inspect-private">{{t('I checked every view and removed sensitive details.','已逐张核对并移除敏感信息。')}}</label>
            <label class="check"><input type="checkbox" v-model="confirm" data-testid="inspect-confirm">{{t('I authorize this one paid cloud request. Once sent it cannot be recalled.','我授权本次计费云端调用，发送后无法撤回。')}}</label>
            <button class="go" data-testid="inspect-send" :disabled="!privacy||!confirm||!remaining||!canSend" @click="run(submit)">{{t('Send approved views','发送已确认画面')}} · {{remaining}}s</button>
          </div>
        </template>
        <article class="card" v-for="j in info.jobs" :key="j.job" data-testid="inspect-job">
          <div class="actions"><b>{{word(j.status)}} · r{{j.revision}}</b><small>{{j.actor}} · {{siteStamp(j.at)}}</small></div>
          <strong v-if="j.stale">{{t('Historical result. Do not apply to the current revision.','历史记录，不能用于当前版本。')}}</strong>
          <p v-if="j.issue" role="alert">{{issue(j.issue)}}</p>
          <button v-if="info.can_manage&&j.status==='QUEUED'" @click="run(()=>cancel(j))">{{t('Cancel before sending','发送前取消')}}</button>
          <template v-if="j.result">
            <h3>{{t('Review priority','复核优先级')}} · {{word(j.result.band)}} · {{j.result.score??'—'}} / 100</h3>
            <p>{{t('Rule points, not a fraud probability.','规则分值不代表欺诈概率。')}}</p>
            <span class="badge" v-for="(points,code) in j.result.points" :key="code">{{word(code)}} +{{points}}</span>
            <p class="warning" v-for="gap in j.result.gaps" :key="gap">{{word(gap)}}</p>
            <p v-for="d in j.result.differences" :key="d.field+d.source">{{word(d.source)}} · {{word(d.field)}} · {{word(d.before)}} → {{word(d.after)}}</p>
            <div v-for="(f,k) in j.result.frames" :key="k" class="view">
              <b>{{k+1}} · {{j.views[k].side==='SHIP'?word('SHIP'):t('Return','退货')}} {{j.views[k].ms===null?'':j.views[k].ms+' ms'}}</b>
              <p>{{word(f.product)}} × {{f.count??'—'}} · {{word(f.package)}} · {{word(f.quality)}} · {{t('Confidence','置信度')}} {{word(f.confidence)}}</p>
              <p>{{t('Surface and possible damage','表面与疑似异常')}} · {{word(f.mark)}} · {{word(f.zone)}} · {{word(f.defect)}}</p>
              <img v-if="viewed===j.job" :src="'data:image/jpeg;base64,'+images[k]" :alt="t('Submitted view','发送画面')+' '+(k+1)">
            </div>
            <small>{{j.result.elapsed_ms}} ms · {{j.result.tokens??'—'}} tokens · {{j.result.echoed?t('Effort echoed','已回传推理等级'):t('Effort not confirmed by provider','供应商未回传推理等级')}}</small>
            <p><button v-if="!j.stale&&info.available&&info.enabled&&(!reviewer||reviewer===j.job)" @click="run(()=>inspect(j))" data-testid="inspect-view">{{t('Check submitted views','核对发送画面')}}</button></p>
            <template v-if="j.can_review">
              <button v-if="!reviewer" :disabled="viewed!==j.job" @click="reviewer=j.job" data-testid="inspect-start-review">{{t('Record independent review','独立复核')}}</button>
              <form v-if="reviewer===j.job" @submit.prevent="run(()=>decide(j))">
                <label>{{t('Assessment','核对结论')}}<select required v-model="verdict" data-testid="inspect-verdict">
                  <option value="" disabled>{{t('Choose…','请选择')}}</option>
                  <option v-for="v in ['AGREE','DISAGREE','MORE_EVIDENCE']" :key="v" :value="v">{{word(v)}}</option>
                </select></label>
                <label>{{t('Reason without personal details','理由，请勿填写个人信息')}}<textarea required rows="2" maxlength="500" v-model="note" data-testid="inspect-note"/></label>
                <button class="go" type="submit" data-testid="inspect-review" :disabled="!note.trim()||!verdict||viewed!==j.job">{{t('Save review','保存复核')}}</button>
              </form>
            </template>
            <p v-if="j.review">{{j.reviewer}} · {{word(j.review.decision)}} · {{j.review.note}}</p>
          </template>
        </article>
      </template>
    </fieldset>
    <small v-if="last">{{t('Last refreshed','刷新时间')}} · {{last}}</small>
  </div>
</section>
</template>
<style scoped src="./inspection.css"></style>
