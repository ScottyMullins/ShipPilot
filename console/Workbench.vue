<script setup lang="ts">
import {siteStamp,zone,region} from './region'
import LanguagePicker from "./LanguagePicker.vue"
import OnlineStatus from './OnlineStatus.vue'
import {pageTitle,ui,language} from "./locale"
import {deferred} from "./deferred"
import {computed,ref,onMounted,onUnmounted,watch} from 'vue'
import {request,type Lab} from './session'
import {learn,names} from './names'
import {desks,available,go,network,openMap,route,MAP,type Desk} from './workbench'
import {clearLine,readLine,stripOf,type Tab} from './line'
import LineStrip from './LineStrip.vue'
import LineMap from './LineMap.vue'
const HostingDesk=deferred(()=>import('./HostingDesk.vue'))
const SampleDesk=deferred(()=>import('./SampleDesk.vue'))
const OrderDesk=deferred(()=>import('./OrderDesk.vue'))
const FloorDesk=deferred(()=>import('./FloorDesk.vue'))
const ChainDesk=deferred(()=>import('./ChainDesk.vue'))
const CaseDesk=deferred(()=>import('./CaseDesk.vue'))
const ManageDesk=deferred(()=>import('./ManageDesk.vue'))
const TrialDesk=deferred(()=>import('./TrialDesk.vue'))
import FaultNotice from './FaultNotice.vue'
const StampDesk=deferred(()=>import('./StampDesk.vue'))
const Binding=deferred(()=>import('./Binding.vue'))
import Handoffs from './Handoffs.vue'

import {can,secure,principal} from './identity'
const Appeal=deferred(()=>import('./Appeal.vue'))
const SiteHealth=deferred(()=>import('./SiteHealth.vue'))
const props=defineProps<{lab:Lab,system?:Record<string,string>}>()
const emit=defineEmits<{engineer:[],logout:[],account:[panel?:string]}>()
const desk=computed(()=>route.value?.desk||'shipping')
const panel=computed(()=>route.value?.panel||'capture')
const current=computed(()=>desks[desk.value])
const home=computed(()=>panel.value===MAP)
const pageName=computed(()=>home.value?'线路图':available(desk.value)[panel.value])
const tabs=computed(()=>stripOf(desk.value,panel.value))
// Each line has one colour, and it also marks the main actions on that line's pages.
const tone=computed(()=>home.value?'out':network.find(l=>l.stops.some(([d,p])=>p===panel.value&&(d===desk.value||p==='orders'||p==='samples')))?.tone)
const dialog=ref<HTMLDialogElement>(),help=ref(false),opened=ref(false)
const pending=ref<number>(),connection=ref(''),moment=ref(new Date())
const tips:Record<Desk,string>={
 shipping:'先核对面单与包裹，再检查双路录像和称重。封存后在「封存签收」核对回执，缺回执时保留原件，按原单补传。',
 returns:'先核对退件单号和外包装，再拆箱复称。记录差异后封存，在「交接与验货」核查实物。单号不符时暂存并交主管。',
 service:'先核对订单、申请类型和数量，再核对处理期限及所缺材料。提交结果不明时先查原单，避免重复受理。',
 risk:'逐笔核对证据归属、版本和缺件。遇到错绑先暂停材料外发，保留原件并通知主管。风险提示需要人工复核。',
 manage:'开班先核对两台工位、磁盘、待签收记录和未结告警。交班前封存在途作业，核对接班账号并等待对方签收。'
}
const offline=ref(!navigator.onLine)
function linkState(){offline.value=!navigator.onLine;if(!offline.value&&!opened.value)void update()}
let serial=0,ticks=0,renew=0
const visitId=ref(0)
function pick(tab:Tab){
 const [d,p]=tab.go!
 if(d===desk.value)change(p)
 else go(d,p)
}
function change(p:string){
 const changeKind=desk.value==='service'&&(p==='intake'||panel.value==='intake')
 go(desk.value,p,changeKind?undefined:route.value?.focusId)
}
function remember(id:string){
 if(!route.value||!['risk','service'].includes(desk.value)||panel.value==='intake')return
 route.value.focusId=id
 history.replaceState({focusId:id},'')
}
function show(tips=false){
 ++serial
 help.value=tips
 opened.value=true
 dialog.value?.showModal()
}
function jump(d:Desk,p:string,id?:string){
 dialog.value?.close()
 visitId.value++
 go(d,p,id)
}
// The tip opens over the page, so it closes as soon as the person moves on.
function closeTip(e:Event){(e.currentTarget as HTMLDetailsElement).open=false}
function leaveTip(e:FocusEvent){if(document.hasFocus()&&!(e.currentTarget as Node).contains(e.relatedTarget as Node|null))closeTip(e)}
async function update(){
 const n=++serial
 void readLine(props.lab)
 if(home.value||!can(desk.value)||opened.value)return
 try{
   const data=await request('/workbench/handoffs?desk='+desk.value+'&brief=1',props.lab.auth[current.value.actor])
   if(n===serial){pending.value=data.pending;connection.value=''}
 }catch(e){
   if(n===serial){pending.value=undefined;connection.value='交接状态暂不可用，请打开交接单重试。'}
 }
}
async function renewIdentity(){
 try{
   const refreshed:Lab=await request('/lab/state')
   learn(refreshed.names)
   for(const actor in props.lab.auth)Object.assign(props.lab.auth[actor],refreshed.auth[actor])
   await update()
 }catch{connection.value='会话更新失败，请核对启动窗口并刷新。'}
}
watch([desk,panel],()=>{
  pageTitle(home.value?'线路图 · 发货留证':pageName.value+' · '+current.value.name+' · 发货留证')
  if(dialog.value?.open)dialog.value.close()
},{immediate:true})
watch([desk,home],()=>{
  connection.value=''
  pending.value=undefined
  void update()
},{immediate:true})
watch(panel,()=>{void readLine(props.lab)})
onMounted(()=>{
  window.addEventListener('online',linkState)
  window.addEventListener('offline',linkState)
  ticks=window.setInterval(()=>{moment.value=new Date();if(!document.hidden&&!opened.value)update()},30000)
  renew=window.setInterval(renewIdentity,4*60000)
})
onUnmounted(()=>{serial++;clearLine();window.removeEventListener('online',linkState);window.removeEventListener('offline',linkState); window.clearInterval(ticks);window.clearInterval(renew)})
</script>

<template>
<div class="work-shell" :class="{'trade-open':panel==='orders'}" :data-tone="tone" data-testid="workbench">
  <header class="strip">
    <button class="mark" data-testid="wb-map" :aria-current="home?'page':undefined" aria-label="线路图" title="线路图" @click="openMap()">
      <svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true"><path d="M4 7h13a5.8 5.8 0 0 1 0 11.6h-6" stroke="var(--out)" stroke-width="4.4" stroke-linecap="round"/><circle cx="6.4" cy="18.6" r="4" fill="white" stroke="var(--back)" stroke-width="3.4"/></svg>
      <span>发货留证</span>
    </button>
    <div class="place"><b>WH1 仓</b><span class="store">{{panel==='orders'?'订单中心':'SHOP-A'}}</span></div>
    <OnlineStatus v-if="lab.hosted"/>
    <div v-else class="badge">{{panel==='chain'?'隔离试运行':'模拟环境'}}</div>
    <div class="time" v-if="!secure">{{siteStamp(moment,'time')}} {{zone}}</div>
    <LanguagePicker/>
    <button v-if="can(desk)&&!home" class="inbox" data-testid="wb-inbox" @click="show()">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 14l3-9h12l3 9v6H3zM3 14h5l2 3h4l2-3h5"/></svg>交接单
      <b v-if="pending" data-testid="wb-count">{{pending}}</b>
    </button>
    <template v-if="secure">
      <button data-testid="iam-profile" @click="emit('account')">我的账号</button>
      <button data-session-exit data-testid="iam-logout" @click="$emit('logout')">退出登录</button>
    </template>
    <template v-else>
      <button class="wide" data-testid="wb-guide" @click="show(true)">演练指南</button>
      <button class="wide" data-testid="wb-engineer" @click="$emit('engineer')">工程联调台</button>
      <button class="narrow" aria-label="演练指南与工程联调台" @click="show(true)">
        <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 3l-1 1v1m0 3v.1"/></svg>
      </button>
    </template>
  </header>
  <div v-if="secure && region.warehouse && !names.WH1" class="site-region" data-testid="region-site" data-verbatim>
    <span>{{language==='en'?'Simulated site':'模拟场地'}}</span>
    <span>{{region.warehouse}} · {{region.factory}}</span>
    <span>{{region.country}} · {{zone}}</span>
  </div>
  <LineStrip v-if="!home" :tabs="tabs" label="线路" @pick="pick"/>
    <main class="work-main">
      <LineMap v-if="home" :system="system||{}" @open="jump" @account="p=>emit('account',p)"/>
      <template v-else>
      <div class="mast">
        <h1>{{pageName}}</h1>
        <span class="person">{{principal?.display||current.user}}<code v-if="desk==='shipping'||desk==='returns'">{{ui(current.actor)}}</code></span>
        <details v-if="can(desk)" :key="desk+panel" class="shift-tip" data-testid="wh-help" @keydown.esc="closeTip" @focusout="leaveTip">
          <summary>{{current.short}}岗操作提示</summary>
          <div class="tip-text" tabindex="-1">
            <p v-if="panel==='orders'">模拟经营与原有工位记录分开显示。发货前核对明细和批次，退货时从毛重中**扣除包装及夹杂物**。发现异常请**交人工核查**。</p>
            <p v-else-if="panel==='chain'">**只使用隔离编号**。交班前逐单核对工位、拍摄内容和回执。待传原片要**留在采集机上**，异常包裹单独暂存。</p>
            <p v-else>{{tips[desk]}}</p>
            <p>交接单只转交核对任务。未收到回执时**先查原单**，再决定是否补办。</p>
          </div>
        </details>
      </div>
      <p v-if="offline" role="alert" class="warning" data-testid="wh-offline">浏览器报告**网络已断开**。请核对待传与签收记录，**保留原件**。</p>
      <p v-if="connection"  role="alert" class="warning">{{connection}}</p>
      <FaultNotice v-if="secure&&lab.faults&&(can('service')||can('risk')||can('approve'))&&(desk==='service'||desk==='risk')" :desk="desk" :panel="panel"/>
      <div class="work-body" :key="visitId" :data-work="desk+'-'+panel">
        <HostingDesk v-if="lab.hosted&&desk==='manage'&&panel==='hosting'" />
          <SampleDesk v-else-if="panel==='samples'&&lab.chain" :key="desk"/>
        <OrderDesk v-else-if="panel==='orders'&&secure&&lab.storage" :key="desk" :desk="desk" :lab="lab"/>
        <ChainDesk v-else-if="panel==='chain'&&secure&&lab.chain&&(desk==='shipping'||desk==='returns'||desk==='manage')" :key="desk" :lab="lab" :desk="desk"/>
        <TrialDesk v-else-if="panel==='trial'&&secure&&lab.trial" :key="desk" :desk="desk"/>
        <StampDesk v-else-if="desk==='manage'&&panel==='stamp'&&secure&&lab.storage&&lab.faults&&can('approve')"/>
        <FloorDesk v-else-if="desk==='shipping'||desk==='returns'" :key="desk" :lab="lab" :desk="desk" :panel="panel" :focus-id="route?.focusId" @panel="change"/>
        <div v-else-if="desk==='risk'&&panel==='binding'" class="bind"><p>认领和改绑由主管办理。请核对原件、受影响的案件和导出材料，**审批须由另一位主管完成**。</p><Binding/></div>
        <div class="bind" v-else-if="secure&&panel==='appeal'"><Appeal :focus-id="route?.focusId"/></div>
        <SiteHealth v-else-if="panel==='stations'&&!can('manage')"/>
        <CaseDesk @focus-case="remember" v-else-if="desk==='service'||desk==='risk'" :key="desk" :lab="lab" :desk="desk" :panel="panel" :focus-id="route?.focusId" @panel="change"/>
        <ManageDesk v-else :lab="lab" :panel="panel" @open="jump"/>
      </div>
      </template>
      <footer v-if="panel==='chain'">仅用于隔离试运行。请勿录入个人信息或拍摄真实面单，离开工位前请退出登录。</footer>
      <footer v-else-if="lab.hosted">业务记录与原件保存在服务器。设备及订单均为模拟数据，请勿录入个人信息。</footer>
      <footer v-else-if="lab.storage">业务记录与原件保存在本机。设备及订单为模拟数据，请勿录入个人信息。</footer>
      <footer v-else>模拟订单与设备仅供本机演练。关闭启动程序后清空业务数据，请勿录入个人信息。</footer>
    </main>
  <dialog ref="dialog" class="drawer" aria-labelledby="drawer-title" @close="opened=false;update()">
    <div class="drawer-head"><h2 id="drawer-title">{{help?'演练指南':current.short+'交接单'}}</h2><button aria-label="关闭侧栏" data-testid="wb-close" @click="dialog?.close()">×</button></div>
    <template v-if="help">
      <p>这个会话可切换模拟身份，适合在同一台电脑上演练交接。**请保留启动窗口**。</p>
      <ol class="guide">
        <li><b>发货装箱</b>　载入样例订单，用 OUT-0081 拍摄、称量，再封存并取得签收凭证。</li>
        <li><b>售后受理</b>　为同一笔订单登记退货退款申请。打开交接单，把该申请交给退货岗。</li>
        <li><b>收件验货</b>　接收交接单，扫描 IN-9016，完成拆箱复称、封存、交接与人工检查。</li>
        <li><b>风控复核</b>　核对适用的规则、缺件和图像线索，记录人工判断。回到售后岗整理申诉材料。</li>
        <li><b>主管检查</b>　查看本店运行数据、岗位权限、异常处置和审计结果。</li>
      </ol>
      <button class="solid narrow" @click="$emit('engineer')">打开工程联调台</button>
    </template>
    <Handoffs v-else-if="opened" :key="desk" :desk="desk" :lab="lab" @open="jump" @count="n=>{pending=n;connection=''}" />
  </dialog>
</div>
</template>
<style scoped src="./workbench.css"></style>

<style scoped>
.mast{position:relative}
.shift-tip{border:0;padding:0;font-size:13px}
.shift-tip summary{display:flex;align-items:center;gap:6px;padding:4px 8px;border-radius:6px;color:var(--teal);font-weight:600;list-style:none}
.shift-tip summary::-webkit-details-marker{display:none}
.shift-tip summary::before{content:"?";display:grid;place-items:center;width:18px;height:18px;border:1.5px solid;border-radius:50%;font-size:12px;line-height:1}
.shift-tip summary:hover,.shift-tip[open] summary{background:var(--teal-bg)}
.tip-text{position:absolute;z-index:5;top:calc(100% + 4px);left:0;width:min(640px,100%);padding:12px 16px;background:white;border:1px solid var(--control);border-radius:10px;box-shadow:0 8px 24px #122f3b26}
.tip-text:focus{outline:none}
@media(max-width:560px){.shift-tip summary{gap:0;padding:4px;font-size:0}}
.tip-text p{margin:0}.tip-text p+p{margin-top:6px}
</style>
